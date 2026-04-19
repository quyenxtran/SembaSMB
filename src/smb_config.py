from dataclasses import dataclass
from typing import Dict, Optional, Sequence, Tuple

import numpy as np

from .smb_isotherm import SALT_COMPONENT, get_isotherm_params


DEFAULT_COMPONENT_KAPP = {
    'GA': 0.8,
    'MA': 1.22,
    'Water': 1.0,
    'MeOH': 0.69,
    SALT_COMPONENT: 1.0,
}
DEFAULT_COMPONENT_RHO = {
    'GA': 1.5,
    'MA': 1.6,
    'Water': 1.0,
    'MeOH': 0.79,
    SALT_COMPONENT: 2.66,
}


@dataclass(frozen=True)
class FlowRates:
    F1: float
    Fdes: float
    Fex: float
    Ffeed: float
    Fraf: Optional[float] = None
    tstep: Optional[float] = None
    u_f: Optional[float] = None
    u_d: Optional[float] = None
    u_e: Optional[float] = None
    u_r: Optional[float] = None
    run_name: Optional[str] = None

    def to_dict(self) -> Dict[str, float]:
        data = {
            'F1': self.F1,
            'Fdes': self.Fdes,
            'Fex': self.Fex,
            'Ffeed': self.Ffeed,
        }
        if self.Fraf is not None:
            data['Fraf'] = self.Fraf
        if self.tstep is not None:
            data['tstep'] = self.tstep
        if self.u_f is not None:
            data['u_f'] = self.u_f
        if self.u_d is not None:
            data['u_d'] = self.u_d
        if self.u_e is not None:
            data['u_e'] = self.u_e
        if self.u_r is not None:
            data['u_r'] = self.u_r
        return data


@dataclass(frozen=True)
class SMBConfig:
    nc: Tuple[int, ...] = (2, 2, 2, 2)  # columns per section
    nfex: int = 10  # extraction feed points
    nfet: int = 5  # extract tank points
    ncp: int = 2  # component pairs
    comps: Tuple[str, ...] = ('GA', 'MA', 'Water', 'MeOH')  # component names
    F1_init: float = 2.2  # SMB internal flow
    Fdes_init: float = 1.2  # desorbent flow
    Fex_init: float = 0.9  # extract flow
    Ffeed_init: float = 1.3  # feed flow
    Fraf_init: float = 1.6  # raffinate flow
    tstep_init: float = 9.4  # switching time
    L: float = 20.0  # column length
    d: float = 1.0  # column diameter
    eb: float = 0.44  # bed porosity
    ep: float = 0.66  # particle porosity
    isoth: str = 'MLL'  # isotherm type
    kapp: Tuple[float, ...] = (0.8, 1.22, 1.0, 0.69)  # mass transfer coeffs
    rho: Tuple[float, ...] = (1.5, 1.6, 1.0, 0.79)  # densities
    wt0: Tuple[float, ...] = (0.0247, 0.0011, 0.9742, 0.0)  # feed wt fraction
    Pe: float = 1000.0  # Peclet number
    tscheme: str = 'BACKWARD'  # time scheme
    xscheme: str = 'CENTRAL'  # space scheme
    acid_components: Tuple[str, ...] = ('GA', 'MA')
    enable_salt_tracer: bool = False
    salt_component: str = SALT_COMPONENT
    salt_feed_gL: float = 0.0
    analysis_temperature_c: float = 25.0
    precip_target_zones: Tuple[int, ...] = (2, 4)
    precip_threshold_wt_pct: float = 30.0


@dataclass(frozen=True)
class SMBInputs:
    nc: Tuple[int, ...]
    nsec: int
    ncols: int
    ncomp: int
    comps: Tuple[str, ...]
    area: float
    eb: float
    tstep: float
    u_f: float
    u_d: float
    u_e: float
    u_r: float
    run_name: Optional[str]
    acid_indices: Tuple[int, ...]
    acid_components: Tuple[str, ...]
    comp_index: Dict[str, int]
    salt_idx: Optional[int]
    water_idx: Optional[int]
    meoh_idx: Optional[int]
    dict_CF: Dict[int, float]
    dict_CD: Dict[int, float]
    dict_kapp: Dict[int, float]
    dict_qm: Dict[int, float]
    dict_K: Dict[int, float]
    dict_H: Dict[int, float]
    dict_rho: Dict[int, float]
    dict_U: Dict[int, float]
    dict_Dax: Dict[int, float]


def _values_to_map(comps: Sequence[str], values: Sequence[float], name: str) -> Dict[str, float]:
    if len(values) != len(comps):
        raise ValueError(f"{name} has {len(values)} values, need {len(comps)}")
    return {comp: float(values[idx]) for idx, comp in enumerate(comps)}


def _resolved_components(config: SMBConfig) -> Tuple[str, ...]:
    comps = tuple(config.comps)
    if not config.enable_salt_tracer or config.salt_component in comps:
        return comps
    if 'Water' in comps:
        idx = comps.index('Water')
        return comps[:idx] + (config.salt_component,) + comps[idx:]
    if 'MeOH' in comps:
        idx = comps.index('MeOH')
        return comps[:idx] + (config.salt_component,) + comps[idx:]
    return comps + (config.salt_component,)


def _vector_from_component_map(
    resolved_comps: Sequence[str],
    value_map: Dict[str, float],
    defaults: Dict[str, float],
    name: str,
) -> np.ndarray:
    values = []
    for comp in resolved_comps:
        if comp in value_map:
            values.append(value_map[comp])
        elif comp in defaults:
            values.append(defaults[comp])
        else:
            raise ValueError(f"Missing {name} value for component '{comp}'")
    return np.array(values, dtype=float)


def _feed_concentrations(config: SMBConfig, resolved_comps: Sequence[str], rho_map: Dict[str, float]) -> np.ndarray:
    wt0_map = _values_to_map(config.comps, config.wt0, 'wt0')
    denom = sum(weight / rho_map[comp] for comp, weight in wt0_map.items())
    if denom <= 0:
        raise ValueError('wt0/rho combination must produce a positive feed volume basis')

    cf_map = {comp: weight / denom for comp, weight in wt0_map.items()}
    for comp in resolved_comps:
        cf_map.setdefault(comp, 0.0)

    if config.enable_salt_tracer:
        desired_salt = float(config.salt_feed_gL) / 1000.0
        current_salt = cf_map.get(config.salt_component, 0.0)
        delta_salt = desired_salt - current_salt
        cf_map[config.salt_component] = desired_salt
        if 'Water' in cf_map:
            cf_map['Water'] = max(cf_map['Water'] - delta_salt, 0.0)

    return np.array([cf_map[comp] for comp in resolved_comps], dtype=float)


def _resolve_flow_rates(config: SMBConfig, flow: Optional[FlowRates]) -> FlowRates:
    if flow is None:
        return FlowRates(
            F1=config.F1_init,
            Fdes=config.Fdes_init,
            Fex=config.Fex_init,
            Ffeed=config.Ffeed_init,
            Fraf=config.Fraf_init,
            tstep=config.tstep_init,
        )
    return FlowRates(
        F1=flow.F1,
        Fdes=flow.Fdes,
        Fex=flow.Fex,
        Ffeed=flow.Ffeed,
        Fraf=config.Fraf_init if flow.Fraf is None else flow.Fraf,
        tstep=config.tstep_init if flow.tstep is None else flow.tstep,
        u_f=flow.u_f,
        u_d=flow.u_d,
        u_e=flow.u_e,
        u_r=flow.u_r,
        run_name=flow.run_name,
    )


def build_inputs(config: SMBConfig, flow: Optional[FlowRates] = None) -> SMBInputs:
    nc = tuple(config.nc)
    if len(nc) != 4:
        raise ValueError('This build_inputs assumes 4 SMB sections')
    nsec = len(nc)
    ncols = sum(nc)
    comps = _resolved_components(config)
    ncomp = len(comps)

    rho_map = _values_to_map(config.comps, config.rho, 'rho')
    kapp_map = _values_to_map(config.comps, config.kapp, 'kapp')

    params = get_isotherm_params(config.isoth, comps=comps, salt_component=config.salt_component)
    qm = np.array(params.qm, dtype=float)
    K = np.array(params.K, dtype=float)
    H = np.array(params.H, dtype=float)
    kapp = _vector_from_component_map(comps, kapp_map, DEFAULT_COMPONENT_KAPP, 'kapp')
    rho = _vector_from_component_map(comps, rho_map, DEFAULT_COMPONENT_RHO, 'rho')

    flow = _resolve_flow_rates(config, flow)
    area = np.pi * config.d**2 / 4.0

    q_f = flow.Ffeed if flow.u_f is None else flow.u_f * area * config.eb
    q_d = flow.Fdes if flow.u_d is None else flow.u_d * area * config.eb
    q_e = flow.Fex if flow.u_e is None else flow.u_e * area * config.eb
    q_r = flow.Fraf if flow.u_r is None else flow.u_r * area * config.eb
    tstep = flow.tstep

    u_f = q_f / area / config.eb if flow.u_f is None else flow.u_f
    u_d = q_d / area / config.eb if flow.u_d is None else flow.u_d
    u_e = q_e / area / config.eb if flow.u_e is None else flow.u_e
    u_r = q_r / area / config.eb if flow.u_r is None else flow.u_r

    F1 = flow.F1
    F2 = F1 - q_e
    F3 = F2 + q_f
    F4 = F1 - q_d
    F = [F1, F2, F3, F4]

    F_guess = []
    for i, sec_len in enumerate(nc):
        F_guess.extend([F[i]] * sec_len)

    dict_U = {}
    dict_Dax = {}
    for i, f in enumerate(F_guess, start=1):
        dict_U[i] = f / area / config.eb
        dict_Dax[i] = dict_U[i] * config.L / config.Pe

    CF = _feed_concentrations(config, comps, rho_map={comp: rho[idx] for idx, comp in enumerate(comps)})
    CD = np.zeros(ncomp, dtype=float)
    if 'MeOH' in comps:
        CD[comps.index('MeOH')] = rho[comps.index('MeOH')]

    dict_CF = {i + 1: CF[i] for i in range(ncomp)}
    dict_CD = {i + 1: CD[i] for i in range(ncomp)}
    dict_kapp = {i + 1: kapp[i] for i in range(ncomp)}
    dict_qm = {i + 1: qm[i] for i in range(ncomp)}
    dict_K = {i + 1: K[i] for i in range(ncomp)}
    dict_H = {i + 1: H[i] for i in range(ncomp)}
    dict_rho = {i + 1: rho[i] for i in range(ncomp)}

    comp_index = {comp: idx + 1 for idx, comp in enumerate(comps)}
    acid_components = tuple(comp for comp in config.acid_components if comp in comp_index)
    acid_indices = tuple(comp_index[comp] for comp in acid_components)

    return SMBInputs(
        nc=nc,
        nsec=nsec,
        ncols=ncols,
        ncomp=ncomp,
        comps=tuple(comps),
        area=area,
        eb=config.eb,
        tstep=tstep,
        u_f=u_f,
        u_d=u_d,
        u_e=u_e,
        u_r=u_r,
        run_name=flow.run_name,
        acid_indices=acid_indices,
        acid_components=acid_components,
        comp_index=comp_index,
        salt_idx=comp_index.get(config.salt_component),
        water_idx=comp_index.get('Water'),
        meoh_idx=comp_index.get('MeOH'),
        dict_CF=dict_CF,
        dict_CD=dict_CD,
        dict_kapp=dict_kapp,
        dict_qm=dict_qm,
        dict_K=dict_K,
        dict_H=dict_H,
        dict_rho=dict_rho,
        dict_U=dict_U,
        dict_Dax=dict_Dax,
    )
