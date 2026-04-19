from typing import Dict, Optional
import shutil

from pyomo.opt import SolverFactory


def default_ipopt_options() -> Dict[str, float]:
    return {
        'linear_solver': 'ma57',
        'mu_init': 1e-3,
        'max_iter': 5000,
        'tol': 1e-6,
        'acceptable_tol': 1e-5,
        'halt_on_ampl_error': 'yes',
    }


def check_solver_available(solver_name: str = 'ipopt_sens') -> bool:
    try:
        if shutil.which(solver_name) is None:
            return False
        opt = SolverFactory(solver_name)
        if opt is None:
            return False
        return bool(opt.available())
    except Exception:
        return False


def resolve_solver_name(preferred: Optional[str] = None) -> str:
    if preferred and check_solver_available(preferred):
        return preferred
    for candidate in ('ipopt_sens', 'ipopt'):
        if check_solver_available(candidate):
            return candidate
    raise RuntimeError('Neither ipopt_sens nor ipopt is available on PATH')


def solve_model(m, solver_name: Optional[str] = None, options: Optional[Dict[str, float]] = None, tee: bool = True):
    solver_name = resolve_solver_name(solver_name)
    opt = SolverFactory(solver_name)
    if options:
        for key, val in options.items():
            opt.options[key] = val
    results = opt.solve(m, tee=tee)


    return results
