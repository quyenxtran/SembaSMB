from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from time import perf_counter
from typing import Dict, List, Optional

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pyomo.environ import Constraint, value

from .smb_config import FlowRates, SMBConfig, SMBInputs, build_inputs
from .smb_discretization import apply_discretization
from .smb_model import build_model
from .smb_precipitation import analyze_css_zone_precipitation, summarize_zone_precipitation
from .smb_solver import default_ipopt_options, solve_model


PROFILE_COLORS = ["k", "b", "g", "fuchsia", "tab:orange"]


@dataclass
class UnsteadyStartupResult:
    outlet_profile: pd.DataFrame
    cycle_summaries: pd.DataFrame
    per_cycle_profile: Dict[int, pd.DataFrame]
    n_cycles_requested: int
    n_cycles_completed: int
    initial_mode: str
    components: List[str]
    zone_precip_points: pd.DataFrame
    zone_precip_time: pd.DataFrame
    zone_precip_summary: pd.DataFrame


def _has_usable_state_values(m) -> bool:
    try:
        x_points = list(m.x)
        t_points = list(m.t)
        if not x_points or not t_points:
            return False
        sample_vars = [
            m.U[1],
            m.UF,
            m.UD,
            m.UE,
            m.UR,
            m.tstep,
            m.C[1, 1, 0, x_points[0]],
            m.C[1, 1, t_points[-1], x_points[-1]],
            m.Cp[1, 1, t_points[-1], x_points[-1]],
            m.Q[1, 1, t_points[-1], x_points[-1]],
        ]
        for var in sample_vars:
            val = var.value
            if val is None or not np.isfinite(float(val)):
                return False
        return True
    except Exception:
        return False


def _water_component_index(inputs: SMBInputs) -> int:
    try:
        return list(inputs.comps).index("Water")
    except ValueError as exc:
        raise ValueError("Expected a component named 'Water' in inputs.comps") from exc


def _equilibrium_q_from_cp(cp_vec: np.ndarray, inputs: SMBInputs, isoth: str) -> np.ndarray:
    k_vec = np.array([inputs.dict_K[j + 1] for j in range(inputs.ncomp)], dtype=float)
    qm_vec = np.array([inputs.dict_qm[j + 1] for j in range(inputs.ncomp)], dtype=float)
    h_vec = np.array([inputs.dict_H[j + 1] for j in range(inputs.ncomp)], dtype=float)

    denom = 1.0 + float(np.sum(k_vec * cp_vec))
    langmuir_term = qm_vec * k_vec * cp_vec / denom

    isoth_upper = str(isoth).upper()
    if isoth_upper == "MLLE":
        return h_vec + langmuir_term
    if isoth_upper == "MLL":
        return h_vec * cp_vec + langmuir_term
    if isoth_upper == "L":
        return langmuir_term
    raise ValueError(f"Unsupported isotherm '{isoth}'")


def _build_initial_state_pure_water(inputs: SMBInputs, config: SMBConfig, nx: int) -> Dict[str, np.ndarray]:
    ncols = inputs.ncols
    ncomp = inputs.ncomp
    water_idx = _water_component_index(inputs)

    c0 = np.zeros((ncols, ncomp, nx), dtype=float)
    c0[:, water_idx, :] = 1.0

    cp0 = c0.copy()
    q_comp = _equilibrium_q_from_cp(cp0[0, :, 0], inputs, config.isoth)
    q0 = np.zeros_like(c0)
    for comp_idx in range(ncomp):
        q0[:, comp_idx, :] = q_comp[comp_idx]

    return {"C": c0, "Cp": cp0, "Q": q0}


def _shift_state_for_next_cycle(state_end: Dict[str, np.ndarray]) -> Dict[str, np.ndarray]:
    return {
        "C": np.roll(state_end["C"], shift=-1, axis=0),
        "Cp": np.roll(state_end["Cp"], shift=-1, axis=0),
        "Q": np.roll(state_end["Q"], shift=-1, axis=0),
    }


def _attach_initial_conditions(m, state_init: Dict[str, np.ndarray]):
    x_points = list(m.x)

    c_init_map = {
        (i, j, x): float(state_init["C"][i - 1, j - 1, ix])
        for i in m.col
        for j in m.comp
        for ix, x in enumerate(x_points)
    }
    cp_init_map = {
        (i, j, x): float(state_init["Cp"][i - 1, j - 1, ix])
        for i in m.col
        for j in m.comp
        for ix, x in enumerate(x_points)
    }
    q_init_map = {
        (i, j, x): float(state_init["Q"][i - 1, j - 1, ix])
        for i in m.col
        for j in m.comp
        for ix, x in enumerate(x_points)
    }

    m.InitC = Constraint(m.col, m.comp, m.x, rule=lambda m, i, j, l: m.C[i, j, 0, l] == c_init_map[(i, j, l)])
    m.InitCp = Constraint(m.col, m.comp, m.x, rule=lambda m, i, j, l: m.Cp[i, j, 0, l] == cp_init_map[(i, j, l)])
    m.InitQ = Constraint(m.col, m.comp, m.x, rule=lambda m, i, j, l: m.Q[i, j, 0, l] == q_init_map[(i, j, l)])


def _extract_cycle_outlet_df(
    m,
    inputs: SMBInputs,
    cycle_idx: int,
    drop_t0: bool,
) -> pd.DataFrame:
    col_ex = inputs.nc[0]
    tstep_val = float(value(m.tstep) if hasattr(m, "tstep") else inputs.tstep)
    t_points = list(m.t)

    rows: List[Dict[str, float | int | str]] = []
    for t in t_points:
        t_norm = float(t)
        if drop_t0 and abs(t_norm) < 1e-12:
            continue

        c_vals = np.array([float(value(m.C[col_ex, j + 1, t, 1.0])) for j in range(inputs.ncomp)], dtype=float)
        total_c = float(np.sum(c_vals))
        wt_vals = np.zeros_like(c_vals)
        if total_c > 0.0:
            wt_vals = c_vals / total_c * 100.0

        t_in_cycle = t_norm * tstep_val
        t_abs = ((cycle_idx - 1) + t_norm) * tstep_val

        for comp_idx, comp_name in enumerate(inputs.comps):
            rows.append(
                {
                    "cycle": cycle_idx,
                    "time_norm": t_norm,
                    "time_in_cycle": t_in_cycle,
                    "time_abs": t_abs,
                    "component": comp_name,
                    "c_model": c_vals[comp_idx],
                    "c_gL": c_vals[comp_idx] * 1000.0,
                    "wt_percent": wt_vals[comp_idx],
                }
            )

    return pd.DataFrame(rows)


def _extract_cycle_end_state(m) -> Dict[str, np.ndarray]:
    x_points = list(m.x)
    c_end = np.array(
        [[[float(value(m.C[i, j, 1.0, x])) for x in x_points] for j in m.comp] for i in m.col],
        dtype=float,
    )
    cp_end = np.array(
        [[[float(value(m.Cp[i, j, 1.0, x])) for x in x_points] for j in m.comp] for i in m.col],
        dtype=float,
    )
    q_end = np.array(
        [[[float(value(m.Q[i, j, 1.0, x])) for x in x_points] for j in m.comp] for i in m.col],
        dtype=float,
    )
    return {"C": c_end, "Cp": cp_end, "Q": q_end}


def simulate_unsteady_extract_startup(
    config: SMBConfig,
    flow: FlowRates,
    n_cycles: int = 10,
    initial_mode: str = "pure_water",
    solver_options: Optional[Dict[str, float]] = None,
    tee: bool = False,
    raise_on_fail: bool = False,
    continue_on_fail_with_last_iterate: bool = True,
    collect_zone_precip: bool = False,
    precip_threshold_wt_pct: float = 30.0,
    precip_target_zones: tuple[int, ...] = (2, 4),
    feed_salt_gL_context: float = 7.0,
) -> UnsteadyStartupResult:
    if n_cycles <= 0:
        raise ValueError(f"n_cycles must be > 0, got {n_cycles}")

    if collect_zone_precip and not config.enable_salt_tracer:
        config = replace(
            config,
            enable_salt_tracer=True,
            salt_feed_gL=float(feed_salt_gL_context),
            precip_threshold_wt_pct=float(precip_threshold_wt_pct),
            precip_target_zones=tuple(int(zone) for zone in precip_target_zones),
        )

    inputs = build_inputs(config, flow)

    m_probe = build_model(config, inputs)
    apply_discretization(m_probe, config, inputs)
    nx = len(list(m_probe.x))

    if str(initial_mode).lower() != "pure_water":
        raise ValueError(f"Unsupported initial_mode '{initial_mode}'. Only 'pure_water' is supported.")
    state_init = _build_initial_state_pure_water(inputs, config, nx)

    options = dict(default_ipopt_options())
    if solver_options:
        options.update(solver_options)
    else:
        options.pop("linear_solver", None)

    per_cycle_profile: Dict[int, pd.DataFrame] = {}
    summary_rows: List[Dict[str, object]] = []
    stitched_frames: List[pd.DataFrame] = []
    precip_point_frames: List[pd.DataFrame] = []
    precip_time_frames: List[pd.DataFrame] = []
    completed_cycles = 0
    precip_target_zones_tuple = tuple(int(zone) for zone in precip_target_zones)

    for cycle_idx in range(1, n_cycles + 1):
        m = build_model(config, inputs)
        apply_discretization(m, config, inputs)

        m.CSSC.deactivate()
        m.CSSCp.deactivate()
        m.CSSQ.deactivate()
        _attach_initial_conditions(m, state_init)

        t0 = perf_counter()
        try:
            results = solve_model(m, options=options, tee=tee)
            solve_seconds = float(perf_counter() - t0)
            status = str(results.solver.status)
            termination = str(results.solver.termination_condition)
            message = str(getattr(results.solver, "message", ""))
            solve_error = ""
            solved = True
        except Exception as exc:
            solve_seconds = float(perf_counter() - t0)
            status = "failed"
            termination = "failed"
            message = ""
            solve_error = str(exc)
            solved = False

        used_last_iterate = False
        profile_error = ""
        cycle_df = pd.DataFrame()

        if solved:
            try:
                cycle_df = _extract_cycle_outlet_df(m, inputs, cycle_idx=cycle_idx, drop_t0=(cycle_idx > 1))
            except Exception as exc:
                profile_error = str(exc)
        elif continue_on_fail_with_last_iterate and _has_usable_state_values(m):
            try:
                cycle_df = _extract_cycle_outlet_df(m, inputs, cycle_idx=cycle_idx, drop_t0=(cycle_idx > 1))
                used_last_iterate = not cycle_df.empty
            except Exception as exc:
                profile_error = str(exc)

        summary_rows.append(
            {
                "cycle": cycle_idx,
                "solved": solved,
                "status": status,
                "termination_condition": termination,
                "solver_message": message,
                "solve_error": solve_error,
                "solve_wall_seconds": solve_seconds,
                "used_last_iterate": used_last_iterate,
                "profile_available": not cycle_df.empty,
                "profile_error": profile_error,
                "precip_error": "",
            }
        )

        if cycle_df.empty:
            if raise_on_fail:
                if solve_error:
                    raise RuntimeError(f"Cycle {cycle_idx} failed: {solve_error}")
                raise RuntimeError(f"Cycle {cycle_idx} has no usable profile data: {profile_error}")
            break

        per_cycle_profile[cycle_idx] = cycle_df
        stitched_frames.append(cycle_df)

        if collect_zone_precip:
            try:
                outputs = analyze_css_zone_precipitation(
                    m,
                    inputs,
                    config=config,
                    case_name=flow.run_name or 'startup',
                    threshold_wt_pct=float(precip_threshold_wt_pct),
                    target_zones=precip_target_zones_tuple,
                    analysis_temperature_c=config.analysis_temperature_c,
                    feed_salt_gL_context=float(feed_salt_gL_context),
                )
                cycle_points = outputs.zone_precip_points.copy()
                cycle_time = outputs.zone_precip_time.copy()
                if cycle_idx > 1:
                    cycle_points = cycle_points[cycle_points['time_norm'].abs() > 1e-12].copy()
                    cycle_time = cycle_time[cycle_time['time_norm'].abs() > 1e-12].copy()
                if not cycle_points.empty:
                    cycle_points['cycle'] = cycle_idx
                    cycle_points['time_abs'] = ((cycle_idx - 1) * inputs.tstep) + cycle_points['time_abs']
                    precip_point_frames.append(cycle_points)
                if not cycle_time.empty:
                    cycle_time['cycle'] = cycle_idx
                    cycle_time['time_abs'] = ((cycle_idx - 1) * inputs.tstep) + cycle_time['time_abs']
                    precip_time_frames.append(cycle_time)
            except Exception as exc:
                summary_rows[-1]['precip_error'] = str(exc)

        try:
            state_end = _extract_cycle_end_state(m)
        except Exception:
            if raise_on_fail:
                raise RuntimeError(f"Cycle {cycle_idx} profile extracted but end-state extraction failed.")
            break

        state_init = _shift_state_for_next_cycle(state_end)
        completed_cycles = cycle_idx

    stitched_df = pd.concat(stitched_frames, ignore_index=True) if stitched_frames else pd.DataFrame()
    cycle_summary_df = pd.DataFrame(summary_rows)

    zone_precip_points = pd.concat(precip_point_frames, ignore_index=True) if precip_point_frames else pd.DataFrame()
    zone_precip_time = pd.concat(precip_time_frames, ignore_index=True) if precip_time_frames else pd.DataFrame()
    zone_precip_summary = summarize_zone_precipitation(zone_precip_points, time_column='time_abs')

    return UnsteadyStartupResult(
        outlet_profile=stitched_df,
        cycle_summaries=cycle_summary_df,
        per_cycle_profile=per_cycle_profile,
        n_cycles_requested=n_cycles,
        n_cycles_completed=completed_cycles,
        initial_mode=initial_mode,
        components=list(inputs.comps),
        zone_precip_points=zone_precip_points,
        zone_precip_time=zone_precip_time,
        zone_precip_summary=zone_precip_summary,
    )


def _basis_column_and_label(basis: str) -> tuple[str, str]:
    basis_lower = str(basis).lower()
    if basis_lower in {"g/l", "gl"}:
        return "c_gL", "Concentration (g/L)"
    if basis_lower in {"wt%", "wt_percent", "wt"}:
        return "wt_percent", "Concentration (wt%)"
    raise ValueError(f"Unsupported basis '{basis}'. Use 'g/L' or 'wt%'.")


def _select_cycles(
    result_df: pd.DataFrame,
    cycles: Optional[List[int]] = None,
    last_n_cycles: Optional[int] = None,
) -> pd.DataFrame:
    if cycles is not None and last_n_cycles is not None:
        raise ValueError("Provide either 'cycles' or 'last_n_cycles', not both.")
    if "cycle" not in result_df.columns:
        raise ValueError("result_df must include a 'cycle' column.")

    plot_df = result_df.copy()
    available_cycles = sorted(int(cycle) for cycle in pd.unique(plot_df["cycle"]))

    if cycles is not None:
        wanted = {int(cycle) for cycle in cycles}
        plot_df = plot_df[plot_df["cycle"].astype(int).isin(wanted)].copy()
    elif last_n_cycles is not None:
        if last_n_cycles <= 0:
            raise ValueError(f"last_n_cycles must be > 0, got {last_n_cycles}.")
        selected = available_cycles[-int(last_n_cycles):]
        plot_df = plot_df[plot_df["cycle"].astype(int).isin(selected)].copy()

    if plot_df.empty:
        raise ValueError("Selected cycle subset is empty; nothing to plot.")
    return plot_df


def plot_extract_startup_profile(
    result_df: pd.DataFrame,
    basis: str = "g/L",
    cycles: Optional[List[int]] = None,
    last_n_cycles: Optional[int] = None,
    title: Optional[str] = None,
    show: bool = True,
    save_path: Optional[str | Path] = None,
):
    if result_df.empty:
        raise ValueError("result_df is empty; nothing to plot.")

    plot_df = _select_cycles(result_df, cycles=cycles, last_n_cycles=last_n_cycles)
    y_col, y_label = _basis_column_and_label(basis)
    fig, ax = plt.subplots(1, 1, figsize=(11, 4))

    components = list(pd.unique(plot_df["component"]))
    for idx, comp_name in enumerate(components):
        comp_df = plot_df[plot_df["component"] == comp_name].sort_values("time_abs")
        color = PROFILE_COLORS[idx % len(PROFILE_COLORS)]
        ax.plot(comp_df["time_abs"], comp_df[y_col], color=color, linewidth=1.8, label=comp_name)

    ax.set_xlabel("Time from startup (min)")
    ax.set_ylabel(y_label)
    ax.set_title(title or f"Extract outlet startup profile ({basis})")
    if y_col == "wt_percent":
        ax.set_ylim(0.0, 100.0)
    ax.grid(True, alpha=0.25)
    ax.legend(loc="best")
    fig.tight_layout()

    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=300, bbox_inches="tight")

    if show:
        plt.show()
    return fig, ax


def plot_extract_startup_cycle_overlay(
    result_df: pd.DataFrame,
    basis: str = "g/L",
    cycles: Optional[List[int]] = None,
    last_n_cycles: Optional[int] = None,
    title: Optional[str] = None,
    show: bool = True,
    save_path: Optional[str | Path] = None,
):
    if result_df.empty:
        raise ValueError("result_df is empty; nothing to plot.")

    plot_df = _select_cycles(result_df, cycles=cycles, last_n_cycles=last_n_cycles)
    y_col, y_label = _basis_column_and_label(basis)
    components = list(pd.unique(plot_df["component"]))
    cycles_selected = sorted(int(cycle) for cycle in pd.unique(plot_df["cycle"]))

    fig, axes = plt.subplots(len(components), 1, figsize=(11, 2.6 * len(components)), sharex=True)
    if len(components) == 1:
        axes = [axes]

    for comp_idx, comp_name in enumerate(components):
        ax = axes[comp_idx]
        comp_df = plot_df[plot_df["component"] == comp_name]
        for cycle_plot_idx, cycle_num in enumerate(cycles_selected):
            cyc_df = comp_df[comp_df["cycle"] == cycle_num].sort_values("time_in_cycle")
            ax.plot(
                cyc_df["time_in_cycle"],
                cyc_df[y_col],
                linewidth=1.2,
                alpha=0.9,
                label=f"Cycle {cycle_num}",
                color=plt.cm.viridis(cycle_plot_idx / max(1, len(cycles_selected) - 1)),
            )

        ax.set_ylabel(f"{comp_name}\n{y_label}")
        if y_col == "wt_percent":
            ax.set_ylim(0.0, 100.0)
        ax.grid(True, alpha=0.25)
        if comp_idx == 0:
            ax.legend(loc="upper right", ncol=min(5, len(cycles_selected)))

    axes[-1].set_xlabel("Time in cycle (min)")
    fig.suptitle(title or f"Extract outlet cycle overlay ({basis})", y=1.01)
    fig.tight_layout()

    if save_path is not None:
        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(save_path, dpi=300, bbox_inches="tight")

    if show:
        plt.show()
    return fig, axes
