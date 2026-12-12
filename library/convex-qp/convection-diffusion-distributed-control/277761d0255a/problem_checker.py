import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _field(solution, name, shape):
    try:
        values = np.asarray(solution[name])
        if values.shape != shape or values.dtype.kind not in 'iuf':
            raise ValueError
        values = np.asarray(values, dtype=np.float64)
        if not np.isfinite(values).all():
            raise ValueError
    except (KeyError, IndexError, TypeError, ValueError, OverflowError):
        raise ValueError(f'{name} must be a finite real array of shape {shape}.') from None
    return values


def _state_operator(data, state):
    inv_h = data['nodes_per_axis'] - 1
    c1, c2 = data['convection_direction']
    center = state[1:-1, 1:-1]
    back1 = center - state[:-2, 1:-1]
    forward1 = state[2:, 1:-1] - center
    back2 = center - state[1:-1, :-2]
    forward2 = state[1:-1, 2:] - center
    diffusion = data['epsilon'] * inv_h**2 * ((back1 - forward1) + (back2 - forward2))
    step1 = back1 if c1 >= 0 else forward1
    step2 = back2 if c2 >= 0 else forward2
    return diffusion + inv_h * (c1 * step1 + c2 * step2)


def check_solution(data, solution):
    n = data['nodes_per_axis']
    issues = []
    try:
        state = _field(solution, 'state', (n, n))
    except ValueError as exc:
        state = None
        issues.append(str(exc))
    try:
        control = _field(solution, 'control', (n - 2, n - 2))
    except ValueError as exc:
        control = None
        issues.append(str(exc))

    if state is not None:
        boundary = np.concatenate((state[0], state[-1], state[1:-1, 0], state[1:-1, -1]))
        magnitude = np.abs(boundary)
        if np.any(magnitude > ABS_TOL + REL_TOL * magnitude):
            issues.append('The state violates the zero Dirichlet boundary condition.')

    if state is not None and control is not None:
        with np.errstate(over='ignore', invalid='ignore'):
            lhs = _state_operator(data, state)
            rhs = np.asarray(data['right_hand_side'], dtype=np.float64) + control
            tolerance = ABS_TOL + REL_TOL * np.maximum(np.abs(lhs), np.abs(rhs))
            valid = np.isfinite(lhs) & np.isfinite(rhs) & (np.abs(lhs - rhs) <= tolerance)
        if not valid.all():
            i, j = np.unravel_index(np.argmin(valid), valid.shape)
            issues.append(f'The state equation fails at {np.count_nonzero(~valid)} interior nodes, first at ({i + 1}, {j + 1}).')
    return issues


def solution_objective(data, solution):
    n = data['nodes_per_axis']
    state = _field(solution, 'state', (n, n))
    control = _field(solution, 'control', (n - 2, n - 2))
    error = state[1:-1, 1:-1] - np.asarray(data['desired_state'], dtype=np.float64)
    return float(0.5 * np.sum(error**2 + control**2) / (n - 1)**2)


def random_solutions(data, seed, count):
    rng = random.Random(seed)
    n = data['nodes_per_axis']
    m = n - 2
    forcing = np.asarray(data['right_hand_side'], dtype=np.float64)
    solutions = []
    for _ in range(count):
        state = np.zeros((n, n), dtype=np.float64)
        samples = (rng.uniform(-1.0, 1.0) for _ in range(m * m))
        state[1:-1, 1:-1] = np.fromiter(samples, dtype=np.float64, count=m * m).reshape(m, m)
        control = _state_operator(data, state) - forcing
        solutions.append({'state': state.tolist(), 'control': control.tolist()})
    return solutions