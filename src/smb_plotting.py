import os
import numpy as np
import matplotlib.pyplot as plt
from pyomo.environ import value

from .smb_config import SMBConfig, SMBInputs


def _component_colors(ncomp: int):
    palette = list(plt.cm.tab10.colors) + list(plt.cm.Set2.colors)
    return [palette[idx % len(palette)] for idx in range(ncomp)]


def extract_profiles(m, inputs: SMBInputs, time_index=None):
    if time_index is None:
        time_index = m.t.at(-1)

    c = len(m.x)
    x = np.zeros(c * inputs.ncols)
    c_num = np.zeros((inputs.ncomp, c * inputs.ncols))


    for j in range(inputs.ncomp):
        count = 0   
        for i in range(inputs.ncols):
            for l in range(c):
                c_num[j, count] = value(m.C[i + 1, j + 1, time_index, m.x.at(l + 1)])
                x[count] = count
                count += 1

    return x, c_num


def _profile_title(config: SMBConfig, inputs: SMBInputs) -> str:
    title_prefix = ''
    if inputs.run_name:
        title_prefix = f"{inputs.run_name} - "
    title_string = f"{title_prefix}SMB "
    for comp in inputs.comps:
        title_string += f"{comp}/"
    tmb_string = ' ('
    for n in inputs.nc:
        tmb_string += f"{n}-"

    title_string = title_string[:-1]
    tmb_string = tmb_string[:-1]

    return title_string + tmb_string


def _plot_profile_axes(ax, m, x, y, config: SMBConfig, inputs: SMBInputs, ylabel: str, ylim, mode: str, title: str):
    colors = _component_colors(inputs.ncomp)
    for j in range(inputs.ncomp):
        ax.plot(x, y[j], c=colors[j])

    _set_spatial_axis(ax, count=len(x), config=config, inputs=inputs, ylabel=ylabel, ylim=ylim, mode=mode)
    ax.set_title(title + f") D/F = {value(m.UD / m.UF):.3f}")
    ax.legend(inputs.comps, loc='upper center', bbox_to_anchor=(0.5, -0.26), ncol=2)


def _set_spatial_axis(ax, count: int, config: SMBConfig, inputs: SMBInputs, ylabel: str, ylim, mode: str):
    ax.set_xticks(
        np.linspace(0, count, 9),
        [str(int(i)) for i in np.linspace(0, config.L * inputs.ncols, 9)],
    )
    ax.set_ylabel(ylabel)
    ax.set_xlabel('SMB Length (cm)')
    ax.set_ylim(ylim)
    _annotate_section_markers(ax, inputs, count, mode=mode)


def _annotate_section_markers(ax, inputs: SMBInputs, count: int, mode: str):
    s = ['D', 'E', 'F', 'R']
    a = ['->', '<-', '->', '<-']
    nc_string = [0, inputs.nc[0], inputs.nc[0] + inputs.nc[1], inputs.nc[0] + inputs.nc[1] + inputs.nc[2]]

    for i in range(len(s)):
        ax.annotate(
            s[i],
            xy=((nc_string[i]) / inputs.ncols * count, 0),
            xytext=((nc_string[i]) / inputs.ncols * count, 20 if mode == 'wt%' else 100),
            horizontalalignment='center',
            arrowprops=dict(arrowstyle=a[i], lw=1),
            fontsize=14,
        )


def _extract_outlet_time_series(m, inputs: SMBInputs):
    col_ex = inputs.nc[0]
    x_out = m.x.at(-1)
    t_points = list(m.t)
    time_norm = np.array([float(t) for t in t_points], dtype=float)
    time_abs = time_norm * float(inputs.tstep)
    c_num = np.zeros((inputs.ncomp, len(t_points)))

    for j in range(inputs.ncomp):
        for idx, t in enumerate(t_points):
            c_num[j, idx] = value(m.C[col_ex, j + 1, t, x_out])

    return time_abs, c_num


def _plot_extract_outlet_panel(ax, m, inputs: SMBInputs, mode: str, ylabel: str, ylim):
    time_abs, c_num = _extract_outlet_time_series(m, inputs)
    colors = _component_colors(inputs.ncomp)

    if mode == 'wt%':
        totals = np.maximum(np.sum(c_num, axis=0), 1e-12)
        y = c_num / totals * 100.0
    else:
        y = c_num * 1000.0

    for j in range(inputs.ncomp):
        ax.plot(time_abs, y[j], c=colors[j], label=inputs.comps[j])

    ax.set_xlabel('Time in cycle (min)')
    ax.set_ylabel(ylabel)
    ax.set_ylim(ylim)
    ax.set_title('Extract outlet CSS profile')
    ax.grid(True, alpha=0.3)
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.26), ncol=2)


def _plot_precipitation_heatmap_panel(
    fig,
    ax,
    zone_precip_points,
    value_col: str,
    title: str,
    cmap: str,
    colorbar_label: str,
):
    if zone_precip_points.empty:
        ax.set_title(title)
        ax.set_xlabel('Column position (column index + x_norm)')
        ax.set_ylabel('Time norm')
        ax.text(0.5, 0.5, 'No precipitation analysis data', ha='center', va='center', transform=ax.transAxes)
        return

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
        extent=[
            float(heatmap.columns.min()),
            float(heatmap.columns.max()),
            float(heatmap.index.min()),
            float(heatmap.index.max()),
        ],
    )
    ax.set_xlabel('Column position (column index + x_norm)')
    ax.set_ylabel('Time norm')
    ax.set_title(title)
    colorbar = fig.colorbar(img, ax=ax, fraction=0.046, pad=0.04)
    colorbar.set_label(colorbar_label)


def _format_sigfigs(value, sigfigs: int) -> str:
    try:
        return f"{float(value):.{sigfigs}g}"
    except (TypeError, ValueError):
        return str(value)


def _flow_info_text(m, config: SMBConfig, inputs: SMBInputs) -> str:
    u_f = value(m.UF) if hasattr(m, "UF") else inputs.u_f
    u_d = value(m.UD) if hasattr(m, "UD") else inputs.u_d
    u_e = value(m.UE) if hasattr(m, "UE") else inputs.u_e
    u_r = value(m.UR) if hasattr(m, "UR") else inputs.u_r
    q_f = u_f * inputs.area * inputs.eb
    q_d = u_d * inputs.area * inputs.eb
    q_e = u_e * inputs.area * inputs.eb
    q_r = u_r * inputs.area * inputs.eb
    return (
        "Flows: "
        f"Fdes={_format_sigfigs(q_d, 3)}, "
        f"Fex={_format_sigfigs(q_e, 3)}, "
        f"Ffeed={_format_sigfigs(q_f, 3)}, "
        f"Fraf={_format_sigfigs(q_r, 3)},"
        f"tstep={_format_sigfigs(inputs.tstep, 2)},"
        
        # f"Frec={_format_sigfigs(q_d + , 2)}"
    )


def _metrics_lines(metrics: dict) -> list:
    ordered_keys = [
        'Frec',
        'productivity_ex_ga_ma',
        'purity_ex_meoh_free',
        'purity_ex_overall',
        'recovery_ex',
        'recovery_ex_GA',
        'recovery_ex_MA',
        'recovery_raff',
        'recovery_raff_GA',
        'recovery_raff_MA',

    ]
    parts = []
    for key in ordered_keys:
        if key in metrics:
            try:
                val = float(metrics[key])
                parts.append(f"{key}={_format_sigfigs(val, 3)}")
            except (TypeError, ValueError):
                parts.append(f"{key}={metrics[key]}")
    if not parts:
        return []
    split_idx = (len(parts) + 1) // 2
    line1 = " ".join(parts[:split_idx])
    line2_parts = parts[split_idx:]
    if not line2_parts:
        return [line1]
    line2 = " ".join(line2_parts)
    return [line1, line2]


def _safe_run_name(run_name: str) -> str:
    safe = ''.join(ch if ch.isalnum() or ch in ('-', '_') else '_' for ch in run_name.strip())
    return safe or "run"


def plot_profiles(
    m,
    config: SMBConfig,
    inputs: SMBInputs,
    mode: str = 'wt%',
    show_time_endpoints: bool = True,
    save_dir: str = "reports",
    metrics: dict = None,
):
    x, c_num = extract_profiles(m, inputs)

    if mode == 'wt%':
        y = c_num / np.sum(c_num, axis=0) * 100.0
        ylabel = 'wt%'
        ylim = (0, 100)
        # print(y)
        
    elif mode == 'g/L':
        y = c_num * 1000.0
        ylabel = 'g/L'
        ylim = (0, 1000)
    else:
        raise ValueError("mode must be 'wt%' or 'g/L'")

    # Plot final time profile
    title_base = _profile_title(config, inputs)
    include_precipitation_panels = inputs.salt_idx is not None and show_time_endpoints
    if show_time_endpoints and include_precipitation_panels:
        fig, axes = plt.subplots(3, 2, figsize=(16, 12))
        axes = np.asarray(axes).reshape(-1)
    elif show_time_endpoints:
        fig, axes = plt.subplots(1, 3, figsize=(18, 5))
        axes = np.asarray(axes).reshape(-1)
    else:
        fig, ax_single = plt.subplots(1, 1, figsize=(7, 5))
        axes = np.array([ax_single])

    ax = axes[0]
    _plot_profile_axes(ax, m, x, y, config, inputs, ylabel, ylim, mode, title_base)
    if mode == 'wt%':
        ax.axhline(40, color='r', linestyle='--')

    if not show_time_endpoints:
        fig.tight_layout()
        if save_dir:
            os.makedirs(save_dir, exist_ok=True)
            run_label = _safe_run_name(inputs.run_name) if inputs.run_name else "run"
            filename = f"{run_label}_{mode}.png"
            fig.savefig(os.path.join(save_dir, filename), dpi=300, bbox_inches='tight')
        plt.show()
        return
    # Plot time endpoint profiles
    x0, c0 = extract_profiles(m, inputs, time_index=m.t.at(1)) # initial time
    x1, c1 = extract_profiles(m, inputs, time_index=m.t.at(-1)) # final time

    if mode == 'wt%':
        y0 = c0 / np.sum(c0, axis=0) * 100.0
        y1 = c1 / np.sum(c1, axis=0) * 100.0
    else:
        y0 = c0 * 1000.0
        y1 = c1 * 1000.0

    ax = axes[1]
    colors = _component_colors(inputs.ncomp)
    for j in range(inputs.ncomp):
        ax.plot(x0, y0[j], c=colors[j], linestyle='-', label=f"{inputs.comps[j]} (t=0)")
        ax.plot(x1, y1[j], c=colors[j], linestyle='--', label=f"{inputs.comps[j]} (t=t_step)")

    count0 = len(x0)
    _set_spatial_axis(ax, count=count0, config=config, inputs=inputs, ylabel=ylabel, ylim=ylim, mode=mode)
    ax.set_title(title_base + ") t=0 vs t=t_step")
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.17), ncol=2)
    if mode == 'wt%':
        ax.axhline(40, color='r', linestyle='--')

    ax = axes[2]
    _plot_extract_outlet_panel(ax, m, inputs, mode=mode, ylabel=ylabel, ylim=ylim)

    if include_precipitation_panels:
        from .smb_precipitation import analyze_css_zone_precipitation

        precip_outputs = analyze_css_zone_precipitation(
            m,
            inputs,
            config=config,
            case_name=inputs.run_name or 'case',
            threshold_wt_pct=config.precip_threshold_wt_pct,
            target_zones=config.precip_target_zones,
            analysis_temperature_c=config.analysis_temperature_c,
        )
        _plot_precipitation_heatmap_panel(
            fig,
            axes[3],
            precip_outputs.zone_precip_points,
            value_col='supersaturation_index',
            title='Salt supersaturation/activity index',
            cmap='magma',
            colorbar_label='supersaturation_index',
        )
        _plot_precipitation_heatmap_panel(
            fig,
            axes[4],
            precip_outputs.zone_precip_points,
            value_col='meoh_wt_pct',
            title='MeOH wt%',
            cmap='viridis',
            colorbar_label='meoh_wt_pct',
        )
        axes[5].axis('off')

    flow_text = _flow_info_text(m, config, inputs)
    footer_lines = [flow_text]
    if metrics:
        metrics_lines = _metrics_lines(metrics)
        footer_lines.extend(metrics_lines)
    for i, line in enumerate(footer_lines):
        fig.text(0.5, 0.02 + i * 0.025, line, ha='center', va='bottom', fontsize=9 if i else 10)

    fig.tight_layout(rect=(0, 0.08 + 0.02 * max(0, len(footer_lines) - 1), 1, 1))

    if save_dir:
        os.makedirs(save_dir, exist_ok=True)
        run_label = _safe_run_name(inputs.run_name) if inputs.run_name else "run"
        filename = f"{run_label}_{mode}.png"
        fig.savefig(os.path.join(save_dir, filename), dpi=300, bbox_inches='tight')
    plt.show()
