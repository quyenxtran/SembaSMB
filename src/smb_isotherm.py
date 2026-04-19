from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class IsothermParams:
    qm: Tuple[float, ...]
    K: Tuple[float, ...]
    H: Tuple[float, ...]


BASE_COMPONENTS: Tuple[str, ...] = ('GA', 'MA', 'Water', 'MeOH')
SALT_COMPONENT = 'Na2SO4'
SALT_TRACER_QM = 1e-6
SALT_TRACER_K = 1e-6
SALT_TRACER_H = 1e-8


def _base_isotherm_maps(isoth: str) -> Tuple[Dict[str, float], Dict[str, float], Dict[str, float]]:
    isoth = isoth.upper()
    if isoth == 'L':
        qm = {'GA': 0.12, 'MA': 0.28, 'Water': 0.15, 'MeOH': 0.05}
        K = {'GA': 50.0, 'MA': 5.0, 'Water': 75.0, 'MeOH': 1e-3}
        H = {'GA': 0.0, 'MA': 0.0, 'Water': 0.0, 'MeOH': 0.0}
    elif isoth == 'MLL':
        qm = {'GA': 0.084, 'MA': 0.117, 'Water': 0.02, 'MeOH': 0.05}
        K = {'GA': 254.0, 'MA': 1208.0, 'Water': 1e-3, 'MeOH': 79.0}
        H = {'GA': 0.61, 'MA': 0.52, 'Water': 1e-3, 'MeOH': 0.06}
    elif isoth == 'MLLE':
        qm = {'GA': 1.757, 'MA': 0.129, 'Water': 0.02, 'MeOH': 0.054}
        K = {'GA': 9.4, 'MA': 611.3, 'Water': 1e-3, 'MeOH': 52.0}
        H = {'GA': 0.0025, 'MA': 0.00085, 'Water': 1e-3, 'MeOH': 0.00027}
    else:
        raise ValueError(f"Unknown isotherm '{isoth}'")
    return qm, K, H


def get_isotherm_params(
    isoth: str,
    comps: Tuple[str, ...] = BASE_COMPONENTS,
    salt_component: str = SALT_COMPONENT,
) -> IsothermParams:
    qm_map, k_map, h_map = _base_isotherm_maps(isoth)

    qm = []
    K = []
    H = []
    for comp in comps:
        if comp in qm_map:
            qm.append(float(qm_map[comp]))
            K.append(float(k_map[comp]))
            H.append(float(h_map[comp]))
        elif comp == salt_component:
            qm.append(SALT_TRACER_QM)
            K.append(SALT_TRACER_K)
            H.append(SALT_TRACER_H)
        else:
            raise ValueError(f"Unsupported component '{comp}' for isotherm '{isoth}'")

    return IsothermParams(qm=tuple(qm), K=tuple(K), H=tuple(H))
