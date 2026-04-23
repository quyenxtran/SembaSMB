from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pyomo.environ import value

from .smb_config import SMBConfig, SMBInputs


@dataclass(frozen=True)
class ZonePrecipitationOutputs:
    zone_precip_points: pd.DataFrame
    zone_precip_time: pd.DataFrame
    zone_precip_summary: pd.DataFrame


POINT_COLUMNS = [
    'case',
    'cycle',
    'time_norm',
    'time_abs',
    'zone',
    'column',
    'x_norm',
    'salt_gL',
    'water_gL',
    'meoh_gL',
    'meoh_wt_pct',
    'z_meoh',
    'c_star_gL',
    'supersaturation_index',
    'precip_flag',
]
TIME_COLUMNS = [
    'case',
    'cycle',
    'time_norm',
    'time_abs',
    'zone',
    'max_S',
    'mean_S',
    'exceedance_fraction',
    'max_meoh_wt_pct',
]
SUMMARY_COLUMNS = [
    'case',
    'zone',
    'column',
    'max_S',
    'time_at_max_S',
    'exceedance_fraction',
    'max_meoh_wt_pct',
    'precipitating',
]


def surrogate_c_star_gL(z_meoh: float, solvent_gL: float, temperature_c: float = 25.0) -> float:
    """Report-driven Na2SO4 solubility surrogate.

    The deep research note uses:
        C* = 0.19 * exp(-5 z_meoh) * exp(0.015 * (T - 25))
    in kg Na2SO4 / kg salt-free solvent.
    Multiplying by the local salt-free solvent mass concentration gives g/L.
    """

    solvent_gL = max(float(solvent_gL), 0.0)
    z_meoh = min(max(float(z_meoh), 0.0), 1.0)
    ratio = 0.19 * np.exp(-5.0 * z_meoh) * np.exp(0.015 * (float(temperature_c) - 25.0))
    return float(ratio * solvent_gL)


def _empty_outputs() -> ZonePrecipitationOutputs:
    return ZonePrecipitationOutputs(
        zone_precip_points=pd.DataFrame(columns=POINT_COLUMNS),
        zone_precip_time=pd.DataFrame(columns=TIME_COLUMNS),
        zone_precip_summary=pd.DataFrame(columns=SUMMARY_COLUMNS),
    )


def _column_zone_map(inputs: SMBInputs) -> dict[int, int]:
    zone_map: dict[int, int] = {}
    col_idx = 1
    for zone_idx, zone_cols in enumerate(inputs.nc, start=1):
        for _ in range(zone_cols):
            zone_map[col_idx] = zone_idx
            col_idx += 1
    return zone_map


def _resolve_target_zones(inputs: SMBInputs, target_zones: Optional[Sequence[int]]) -> tuple[int, ...]:
    zone_map = _column_zone_map(inputs)
    valid_zones = tuple(sorted(set(zone_map.values())))
    if target_zones is None:
        return valid_zones
    zones = tuple(int(zone) for zone in target_zones)
    if not zones:
        raise ValueError('target_zones cannot be empty')
    invalid = sorted(set(zones).difference(valid_zones))
    if invalid:
        raise ValueError(f'Invalid target_zones={invalid}; valid zones are {list(valid_zones)}')
    return zones


def _extract_concentration(m, col: int, comp_idx: int, t, x) -> float:
    return float(value(m.C[col, comp_idx, t, x]))


def summarize_zone_precipitation(
    points_df: pd.DataFrame,
    time_column: str = 'time_abs',
) -> pd.DataFrame:
    if points_df.empty:
        return pd.DataFrame(columns=SUMMARY_COLUMNS)
    if time_column not in points_df.columns:
        raise ValueError(f"points_df must include '{time_column}'")

    rows = []
    grouped = points_df.groupby(['case', 'zone', 'column'], as_index=False)
    for (_, _, _), subset in grouped:
        peak_row = subset.loc[subset['supersaturation_index'].idxmax()]
        rows.append(
            {
                'case': str(peak_row['case']),
                'zone': int(peak_row['zone']),
                'column': int(peak_row['column']),
                'max_S': float(peak_row['supersaturation_index']),
                'time_at_max_S': float(peak_row[time_column]),
                'exceedance_fraction': float(pd.to_numeric(subset['precip_flag'], errors='coerce').fillna(0.0).mean()),
                'max_meoh_wt_pct': float(pd.to_numeric(subset['meoh_wt_pct'], errors='coerce').max()),
                'precipitating': bool(pd.to_numeric(subset['precip_flag'], errors='coerce').fillna(0.0).any()),
            }
        )

    return (
        pd.DataFrame(rows, columns=SUMMARY_COLUMNS)
        .sort_values(['case', 'max_S', 'zone', 'column'], ascending=[True, False, True, True])
        .reset_index(drop=True)
    )


def analyze_css_zone_precipitation(
    m,
    inputs: SMBInputs,
    config: Optional[SMBConfig] = None,
    case_name: Optional[str] = None,
    threshold_wt_pct: Optional[float] = None,
    target_zones: Optional[Sequence[int]] = None,
    analysis_temperature_c: Optional[float] = None,
    feed_salt_gL_context: Optional[float] = None,
) -> ZonePrecipitationOutputs:
    if inputs.salt_idx is None:
        raise ValueError('Salt precipitation analysis requires enable_salt_tracer=True')
    if inputs.water_idx is None or inputs.meoh_idx is None:
        raise ValueError("Precipitation analysis requires 'Water' and 'MeOH' components")

    case_name = case_name or inputs.run_name or 'case'
    threshold_wt_pct = float(
        threshold_wt_pct
        if threshold_wt_pct is not None
        else (config.precip_threshold_wt_pct if config is not None else 30.0)
    )
    target_zones = _resolve_target_zones(
        inputs,
        target_zones if target_zones is not None else (config.precip_target_zones if config is not None else None),
    )
    analysis_temperature_c = float(
        analysis_temperature_c
        if analysis_temperature_c is not None
        else (config.analysis_temperature_c if config is not None else 25.0)
    )
    if feed_salt_gL_context is not None and config is None:
        threshold_wt_pct = float(threshold_wt_pct)

    zone_map = _column_zone_map(inputs)
    t_points = list(m.t)
    x_points = list(m.x)
    tstep = float(value(m.tstep) if hasattr(m, 'tstep') else inputs.tstep)
    rows: list[dict[str, object]] = []

    for t in t_points:
        time_norm = float(t)
        time_abs = time_norm * tstep
        for col in range(1, inputs.ncols + 1):
            zone = zone_map[col]
            if zone not in target_zones:
                continue
            for x in x_points:
                x_norm = float(x)
                salt_gL = 1000.0 * _extract_concentration(m, col, inputs.salt_idx, t, x)
                water_gL = 1000.0 * _extract_concentration(m, col, inputs.water_idx, t, x)
                meoh_gL = 1000.0 * _extract_concentration(m, col, inputs.meoh_idx, t, x)
                total_gL = sum(
                    1000.0 * _extract_concentration(m, col, comp_idx, t, x)
                    for comp_idx in range(1, inputs.ncomp + 1)
                )
                solvent_gL = max(water_gL + meoh_gL, 0.0)
                z_meoh = 0.0 if solvent_gL <= 0.0 else meoh_gL / solvent_gL
                meoh_wt_pct = 0.0 if total_gL <= 0.0 else 100.0 * meoh_gL / total_gL
                c_star_gL = surrogate_c_star_gL(
                    z_meoh=z_meoh,
                    solvent_gL=solvent_gL,
                    temperature_c=analysis_temperature_c,
                )
                supersaturation_index = 0.0 if c_star_gL <= 0.0 else salt_gL / c_star_gL
                precip_flag = bool(supersaturation_index > 1.0)

                rows.append(
                    {
                        'case': case_name,
                        'cycle': 1,
                        'time_norm': time_norm,
                        'time_abs': time_abs,
                        'zone': zone,
                        'column': col,
                        'x_norm': x_norm,
                        'salt_gL': salt_gL,
                        'water_gL': water_gL,
                        'meoh_gL': meoh_gL,
                        'meoh_wt_pct': meoh_wt_pct,
                        'z_meoh': z_meoh,
                        'c_star_gL': c_star_gL,
                        'supersaturation_index': supersaturation_index,
                        'precip_flag': precip_flag,
                        'precip_threshold_wt_pct': threshold_wt_pct,
                    }
                )

    if not rows:
        return _empty_outputs()

    points_df = pd.DataFrame(rows)
    points_df = points_df.loc[:, POINT_COLUMNS + ['precip_threshold_wt_pct']]

    time_df = (
        points_df.groupby(['case', 'cycle', 'time_norm', 'time_abs', 'zone'], as_index=False)
        .agg(
            max_S=('supersaturation_index', 'max'),
            mean_S=('supersaturation_index', 'mean'),
            exceedance_fraction=('precip_flag', 'mean'),
            max_meoh_wt_pct=('meoh_wt_pct', 'max'),
        )
        .sort_values(['case', 'cycle', 'zone', 'time_norm'])
        .reset_index(drop=True)
    )
    time_df = time_df.loc[:, TIME_COLUMNS]

    summary_df = summarize_zone_precipitation(points_df, time_column='time_abs')
    return ZonePrecipitationOutputs(
        zone_precip_points=points_df.loc[:, POINT_COLUMNS],
        zone_precip_time=time_df,
        zone_precip_summary=summary_df.loc[:, SUMMARY_COLUMNS],
    )


def _finalize_plot(fig, show: bool = True, save_path: Optional[Path | str] = None):
    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=300, bbox_inches='tight')
    if show:
        plt.show()
    else:
        plt.close(fig)


def plot_zone_precipitation_max_meoh(
    zone_precip_time: pd.DataFrame,
    threshold_wt_pct: float = 30.0,
    title: Optional[str] = None,
    show: bool = True,
    save_path: Optional[Path | str] = None,
):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    if zone_precip_time.empty:
        ax.set_title(title or 'Zone precipitation risk - max MeOH wt%')
        ax.set_xlabel('Time in cycle')
        ax.set_ylabel('Max MeOH wt%')
        _finalize_plot(fig, show=show, save_path=save_path)
        return fig

    for zone, subset in zone_precip_time.groupby('zone'):
        subset = subset.sort_values('time_abs')
        ax.plot(subset['time_abs'], subset['max_meoh_wt_pct'], marker='o', linewidth=1.6, label=f'Zone {zone}')

    ax.axhline(
        float(threshold_wt_pct),
        color='tab:red',
        linestyle='--',
        linewidth=1.2,
        label=f'Threshold {threshold_wt_pct:.1f} wt%',
    )
    ax.set_xlabel('Time')
    ax.set_ylabel('Max MeOH wt%')
    ax.set_ylim(0.0, max(100.0, float(zone_precip_time['max_meoh_wt_pct'].max()) * 1.05))
    ax.set_title(title or 'Zone precipitation risk - max MeOH wt%')
    ax.legend(loc='best')
    ax.grid(True, alpha=0.3)
    _finalize_plot(fig, show=show, save_path=save_path)
    return fig


def plot_zone_precipitation_exceedance_fraction(
    zone_precip_time: pd.DataFrame,
    title: Optional[str] = None,
    show: bool = True,
    save_path: Optional[Path | str] = None,
):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    if zone_precip_time.empty:
        ax.set_title(title or 'Zone precipitation risk - exceedance fraction')
        ax.set_xlabel('Time in cycle')
        ax.set_ylabel('Exceedance fraction')
        _finalize_plot(fig, show=show, save_path=save_path)
        return fig

    for zone, subset in zone_precip_time.groupby('zone'):
        subset = subset.sort_values('time_abs')
        ax.plot(subset['time_abs'], subset['exceedance_fraction'], marker='o', linewidth=1.6, label=f'Zone {zone}')

    ax.set_xlabel('Time')
    ax.set_ylabel('Exceedance fraction')
    ax.set_ylim(0.0, 1.05)
    ax.set_title(title or 'Zone precipitation risk - exceedance fraction')
    ax.legend(loc='best')
    ax.grid(True, alpha=0.3)
    _finalize_plot(fig, show=show, save_path=save_path)
    return fig


def plot_case_column_heatmap(
    zone_precip_points: pd.DataFrame,
    value_col: str,
    title: Optional[str] = None,
    cmap: str = 'viridis',
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
    show: bool = True,
    save_path: Optional[Path | str] = None,
):
    fig, ax = plt.subplots(figsize=(12, 4.8))
    if zone_precip_points.empty:
        ax.set_title(title or value_col)
        ax.set_xlabel('Column position')
        ax.set_ylabel('Time in cycle')
        _finalize_plot(fig, show=show, save_path=save_path)
        return fig

    plot_df = zone_precip_points.copy()
    plot_df['x_abs'] = (plot_df['column'].astype(float) - 1.0) + plot_df['x_norm'].astype(float)
    heatmap = (
        plot_df.groupby(['time_norm', 'x_abs'], as_index=False)[value_col]
        .mean()
        .pivot(index='time_norm', columns='x_abs', values=value_col)
        .sort_index()
    )
    img = ax.imshow(
        heatmap.to_numpy(),
        aspect='auto',
        origin='lower',
        cmap=cmap,
        vmin=vmin,
        vmax=vmax,
        extent=[
            float(heatmap.columns.min()),
            float(heatmap.columns.max()),
            float(heatmap.index.min()),
            float(heatmap.index.max()),
        ],
    )
    ax.set_xlabel('Column position (column index + x_norm)')
    ax.set_ylabel('Time norm')
    ax.set_title(title or value_col)
    colorbar = fig.colorbar(img, ax=ax)
    colorbar.set_label(value_col)
    _finalize_plot(fig, show=show, save_path=save_path)
    return fig


def plot_case_pair_zone_column_comparison(
    zone_precip_summary: pd.DataFrame,
    case_order: Optional[Sequence[str]] = None,
    title: Optional[str] = None,
    top_n: int = 8,
    show: bool = True,
    save_path: Optional[Path | str] = None,
):
    cases = list(case_order or zone_precip_summary['case'].dropna().astype(str).unique())
    n_cases = max(1, len(cases))
    fig, axes = plt.subplots(1, n_cases, figsize=(7.0 * n_cases, 5.0), sharey=True)
    axes = np.atleast_1d(axes)

    if zone_precip_summary.empty:
        for ax in axes:
            ax.set_xlabel('Peak supersaturation index')
        axes[0].set_ylabel('Zone-column')
        fig.suptitle(title or 'Case precipitation hot spots')
        _finalize_plot(fig, show=show, save_path=save_path)
        return fig

    max_global = float(zone_precip_summary['max_S'].max())
    for ax, case in zip(axes, cases):
        subset = zone_precip_summary[zone_precip_summary['case'].astype(str) == str(case)].copy()
        subset['zone_column'] = subset.apply(lambda row: f"Z{int(row['zone'])}-C{int(row['column'])}", axis=1)
        subset = subset.sort_values('max_S', ascending=False).head(int(top_n)).sort_values('max_S', ascending=True)
        ax.barh(subset['zone_column'], subset['max_S'], color='tab:blue')
        ax.set_xlim(0.0, max(1.05, max_global * 1.05))
        ax.set_title(f'Case {case}')
        ax.set_xlabel('Peak supersaturation index')
        ax.grid(True, axis='x', alpha=0.25)
    axes[0].set_ylabel('Zone-column')
    fig.suptitle(title or 'Case precipitation hot spots')
    fig.tight_layout()
    _finalize_plot(fig, show=show, save_path=save_path)
    return fig


def _obsidian_embed(path: Path, vault_root: Path) -> str:
    rel_path = path.relative_to(vault_root).as_posix()
    return f'![[{rel_path}]]'


def _markdown_table(df: pd.DataFrame, columns: Sequence[str], max_rows: Optional[int] = None) -> str:
    if df.empty:
        return '_No rows_'
    subset = df.loc[:, list(columns)].copy()
    if max_rows is not None:
        subset = subset.head(int(max_rows))
    rows = [list(subset.columns)]
    rows.extend(subset.astype(object).where(pd.notna(subset), '').values.tolist())

    def _fmt(value: object) -> str:
        if isinstance(value, float):
            return f'{value:.6g}'
        if isinstance(value, bool):
            return 'True' if value else 'False'
        return str(value)

    lines = []
    header = '| ' + ' | '.join(_fmt(item) for item in rows[0]) + ' |'
    separator = '| ' + ' | '.join('---' for _ in rows[0]) + ' |'
    lines.append(header)
    lines.append(separator)
    for row in rows[1:]:
        lines.append('| ' + ' | '.join(_fmt(item) for item in row) + ' |')
    return '\n'.join(lines)


def _format_case_list(case_order: Sequence[str]) -> str:
    cases = [f"`{str(case_id)}`" for case_id in case_order]
    if not cases:
        return "the modeled cases"
    if len(cases) == 1:
        return cases[0]
    if len(cases) == 2:
        return f"{cases[0]} and {cases[1]}"
    return f"{', '.join(cases[:-1])}, and {cases[-1]}"


def _comparison_slug(case_order: Sequence[str]) -> str:
    safe_parts = []
    for case_id in case_order:
        safe = ''.join(ch if str(ch).isalnum() or ch in ('-', '_') else '_' for ch in str(case_id))
        safe_parts.append(safe or 'case')
    return '_vs_'.join(safe_parts) if safe_parts else 'comparison'


def build_case_pair_precipitation_note(
    report_title: str,
    deep_research_note: str,
    case_summary_df: pd.DataFrame,
    ranked_hotspots_df: pd.DataFrame,
    embed_paths: Mapping[str, Path],
    vault_root: Path,
    case_order: Optional[Sequence[str]] = None,
) -> str:
    embeds = {name: _obsidian_embed(path, vault_root) for name, path in embed_paths.items()}
    case_order = list(
        case_order
        or case_summary_df.get('case', pd.Series(dtype=str)).dropna().astype(str).tolist()
        or ranked_hotspots_df.get('case', pd.Series(dtype=str)).dropna().astype(str).unique().tolist()
    )
    case_phrase = _format_case_list(case_order)
    comparison_label = ' vs '.join(case_order) if case_order else 'Case comparison'
    if not case_summary_df.empty and (pd.to_numeric(case_summary_df['peak_max_S'], errors='coerce') <= 1.0).all():
        trend_callout = [
            "> [!warning]",
            "> The current surrogate keeps all modeled cases below the precipitation threshold (`supersaturation_index <= 1`).",
            "> This means the model does **not** yet reproduce the observed precipitation split, so treat the result as a thermodynamic/transport model gap rather than a contradiction in the experiments.",
        ]
    else:
        trend_callout = [
            "> [!success]",
            "> The current surrogate separates the cases strongly enough to flag at least one precipitation-risk hot spot.",
        ]
    figure_lines = [
        "## Figures",
        "",
    ]
    for case_id in case_order:
        figure_lines.extend(
            [
                f"### Case {case_id}",
                embeds.get(f'{case_id}_supersaturation_heatmap', ''),
                "",
                embeds.get(f'{case_id}_meoh_heatmap', ''),
                "",
            ]
        )
    figure_lines.extend(
        [
            f"### {comparison_label}",
            embeds.get('case_pair_hotspots', ''),
            "",
        ]
    )
    return "\n".join(
        [
            "---",
            f"title: {report_title}",
            "tags:",
            "  - smb",
            "  - precipitation",
            "  - kraton",
            "status: draft",
            "aliases:",
            f"  - {report_title}",
            "---",
            "",
            f"# {report_title}",
            "",
            f"Related research: [[{deep_research_note}]]",
            "",
            "> [!summary]",
            f"> This note compares {case_phrase} with an explicit `Na2SO4` tracer inside the SMB columns.",
            "> `C*` is a provisional report-driven surrogate, so disagreement with lab behavior should be treated as a model gap, not a data error.",
            "",
            *trend_callout,
            "",
            "## Case Summary",
            "",
            _markdown_table(
                case_summary_df,
                [
                    'case',
                    'peak_zone',
                    'peak_column',
                    'peak_max_S',
                    'peak_time_at_max_S',
                    'peak_exceedance_fraction',
                    'peak_max_meoh_wt_pct',
                ],
            ),
            "",
            "## Ranked Hot Spots",
            "",
            _markdown_table(
                ranked_hotspots_df,
                [
                    'case',
                    'zone',
                    'column',
                    'max_S',
                    'time_at_max_S',
                    'exceedance_fraction',
                    'max_meoh_wt_pct',
                    'precipitating',
                ],
                max_rows=12,
            ),
            "",
            "## Where Does Salt Precipitate Inside The Columns?",
            "",
            "- `Na2SO4` risk localizes where `supersaturation_index = salt_gL / C*` exceeds `1.0`.",
            "- Compare the supersaturation heatmaps with the MeOH wt% heatmaps to distinguish solvent-driven risk from tracer accumulation.",
            "- Use the hotspot panel to identify which zone-column segments separate the modeled cases.",
            "",
            *figure_lines,
            "## Model Notes",
            "",
            "- `C*` follows the research-note surrogate `0.19 * exp(-5 z_meoh) * exp(0.015 * (T - 25))` in kg/kg salt-free solvent.",
            "- This v1 workflow screens in-column precipitation risk. It does not model nucleation, crystal growth, or downstream slurry handling.",
            "",
        ]
    )


def export_case_pair_precipitation_analysis(
    case_results: Sequence[Mapping[str, object]],
    output_root: Path | str,
    report_note_path: Path | str,
    deep_research_note: str = 'salt-precipitation-deep-research-report',
    vault_root: Optional[Path | str] = None,
    report_title: str = 'Kraton Column Salt Precipitation Report',
    top_hotspots: int = 12,
) -> dict[str, ZonePrecipitationOutputs]:
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    report_note_path = Path(report_note_path)
    if vault_root is None:
        vault_root = Path.cwd()
    vault_root = Path(vault_root)
    case_order = [str(case_record['case_id']) for case_record in case_results]
    comparison_label = ' vs '.join(case_order) if case_order else 'Case comparison'
    comparison_slug = _comparison_slug(case_order)

    case_outputs: dict[str, ZonePrecipitationOutputs] = {}
    all_summary_frames: list[pd.DataFrame] = []
    embed_paths: dict[str, Path] = {}

    for case_record in case_results:
        case_id = str(case_record['case_id'])
        result = case_record['result']
        config: SMBConfig = result['config']
        inputs: SMBInputs = result['inputs']
        model = result['model']

        outputs = analyze_css_zone_precipitation(
            model,
            inputs,
            config=config,
            case_name=case_id,
            threshold_wt_pct=config.precip_threshold_wt_pct,
            target_zones=config.precip_target_zones,
            analysis_temperature_c=config.analysis_temperature_c,
        )
        case_outputs[case_id] = outputs
        all_summary_frames.append(outputs.zone_precip_summary)

    global_max_s = max(
        [float(outputs.zone_precip_points['supersaturation_index'].max()) for outputs in case_outputs.values() if not outputs.zone_precip_points.empty]
        or [1.0]
    )
    global_max_meoh = max(
        [float(outputs.zone_precip_points['meoh_wt_pct'].max()) for outputs in case_outputs.values() if not outputs.zone_precip_points.empty]
        or [100.0]
    )

    summary_rows: list[dict[str, object]] = []
    for case_id, outputs in case_outputs.items():
        case_dir = output_root / case_id
        case_dir.mkdir(parents=True, exist_ok=True)
        outputs.zone_precip_points.to_csv(case_dir / f'{case_id}_zone_precip_points.csv', index=False)
        outputs.zone_precip_time.to_csv(case_dir / f'{case_id}_zone_precip_time.csv', index=False)
        outputs.zone_precip_summary.to_csv(case_dir / f'{case_id}_zone_precip_summary.csv', index=False)

        fig_s_path = case_dir / f'{case_id}_supersaturation_heatmap.png'
        fig_m_path = case_dir / f'{case_id}_meoh_heatmap.png'
        plot_case_column_heatmap(
            outputs.zone_precip_points,
            value_col='supersaturation_index',
            title=f'Case {case_id} - supersaturation/activity index',
            cmap='magma',
            vmin=0.0,
            vmax=global_max_s,
            show=False,
            save_path=fig_s_path,
        )
        plot_case_column_heatmap(
            outputs.zone_precip_points,
            value_col='meoh_wt_pct',
            title=f'Case {case_id} - MeOH wt%',
            cmap='viridis',
            vmin=0.0,
            vmax=max(100.0, global_max_meoh),
            show=False,
            save_path=fig_m_path,
        )
        embed_paths[f'{case_id}_supersaturation_heatmap'] = fig_s_path
        embed_paths[f'{case_id}_meoh_heatmap'] = fig_m_path

        if not outputs.zone_precip_summary.empty:
            peak = outputs.zone_precip_summary.sort_values('max_S', ascending=False).iloc[0]
            summary_rows.append(
                {
                    'case': case_id,
                    'peak_zone': int(peak['zone']),
                    'peak_column': int(peak['column']),
                    'peak_max_S': float(peak['max_S']),
                    'peak_time_at_max_S': float(peak['time_at_max_S']),
                    'peak_exceedance_fraction': float(peak['exceedance_fraction']),
                    'peak_max_meoh_wt_pct': float(peak['max_meoh_wt_pct']),
                }
            )

    comparison_dir = output_root / 'comparison'
    comparison_dir.mkdir(parents=True, exist_ok=True)
    comparison_summary = (
        pd.concat(all_summary_frames, ignore_index=True).sort_values(['case', 'max_S'], ascending=[True, False]).reset_index(drop=True)
        if all_summary_frames
        else pd.DataFrame(columns=SUMMARY_COLUMNS)
    )
    comparison_summary.to_csv(comparison_dir / f'{comparison_slug}_zone_precip_summary.csv', index=False)

    case_summary_df = pd.DataFrame(summary_rows).sort_values('case').reset_index(drop=True)
    ranked_hotspots_df = comparison_summary.sort_values(['max_S', 'case'], ascending=[False, True]).reset_index(drop=True)
    ranked_hotspots_df.to_csv(comparison_dir / f'{comparison_slug}_ranked_hotspots.csv', index=False)

    pair_plot_path = comparison_dir / f'{comparison_slug}_hotspot_comparison.png'
    plot_case_pair_zone_column_comparison(
        ranked_hotspots_df,
        case_order=case_order,
        title=f'{comparison_label} precipitation hot spots',
        top_n=top_hotspots,
        show=False,
        save_path=pair_plot_path,
    )
    embed_paths['case_pair_hotspots'] = pair_plot_path

    note_text = build_case_pair_precipitation_note(
        report_title=report_title,
        deep_research_note=deep_research_note,
        case_summary_df=case_summary_df,
        ranked_hotspots_df=ranked_hotspots_df,
        embed_paths=embed_paths,
        vault_root=vault_root,
        case_order=case_order,
    )
    report_note_path.parent.mkdir(parents=True, exist_ok=True)
    report_note_path.write_text(note_text, encoding='utf-8')

    return case_outputs
