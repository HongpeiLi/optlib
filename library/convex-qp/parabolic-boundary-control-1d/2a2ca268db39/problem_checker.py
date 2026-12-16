import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _read_field(solution, name, shape, errors):
    try:
        values = np.asarray(solution[name])
        if values.shape != shape:
            errors.append(f'{name} must have shape {shape}, received {values.shape}.')
            return None
        if values.dtype.kind not in 'iuf':
            raise ValueError
        values = values.astype(float, copy=False)
        if not np.isfinite(values).all():
            raise ValueError
        return values
    except KeyError:
        errors.append(f'Missing solution field {name}.')
    except (TypeError, ValueError, OverflowError, IndexError):
        errors.append(f'{name} must contain finite real numbers.')
    return None


def _tolerance(left, right):
    return ABS_TOL + REL_TOL * np.maximum(np.abs(left), np.abs(right))


def _unequal(left, right):
    return ~(np.abs(left - right) <= _tolerance(left, right)) | ~np.isfinite(left) | ~np.isfinite(right)


def _report(errors, label, mask, offsets):
    if np.any(mask):
        first = np.unravel_index(int(np.argmax(mask)), mask.shape)
        index = tuple(int(k) + start for k, start in zip(first, offsets))
        errors.append(f'{label} violated at grid index {index}.')


def _check_bounds(errors, field, values, lower, upper, offsets):
    below = lower - values > _tolerance(values, lower)
    above = values - upper > _tolerance(values, upper)
    _report(errors, field + ' lower bound', below, offsets)
    _report(errors, field + ' upper bound', above, offsets)


def check_solution(data, solution):
    n, m = data['n'], data['m']
    dx, dt = 1.0 / n, data['final_time'] / m
    errors = []
    y = _read_field(solution, 'temperature', (m + 1, n + 1), errors)
    u = _read_field(solution, 'boundary_control', (m,), errors)
    with np.errstate(over='ignore', invalid='ignore'):
        if u is not None:
            _check_bounds(errors, 'Control', u, data['control_lower_bound'], data['control_upper_bound'], (1,))
        if y is not None:
            _check_bounds(errors, 'Temperature', y, data['temperature_lower_bound'], data['temperature_upper_bound'], (0, 0))
            _report(errors, 'Zero initial temperature', _unequal(y[0], 0.0), (0,))
            left = 3.0 * y[1:, 0] - 4.0 * y[1:, 1] + y[1:, 2]
            _report(errors, 'Left Neumann condition', _unequal(left, 0.0), (1,))
            rate = (y[1:, 1:-1] - y[:-1, 1:-1]) / dt
            differences = np.diff(y, axis=1)
            curvature = np.diff(differences, axis=1)
            average = (curvature[:-1] + curvature[1:]) / (2.0 * dx * dx)
            _report(errors, 'Crank-Nicolson equation', _unequal(rate, average), (0, 1))
            if u is not None:
                derivative = (3.0 * y[1:, -1] - 4.0 * y[1:, -2] + y[1:, -3]) / (2.0 * dx)
                _report(errors, 'Right Robin condition', _unequal(derivative, u - y[1:, -1]), (1,))
    return errors


def solution_objective(data, solution):
    n, m = data['n'], data['m']
    dx, dt = 1.0 / n, data['final_time'] / m
    terminal = np.asarray(solution['temperature'][m], dtype=float)
    error_sq = np.square(terminal - np.asarray(data['yt'], dtype=float))
    control_sq = np.square(np.asarray(solution['boundary_control'], dtype=float))
    tracking = dx * (error_sq[0] + 2.0 * np.sum(error_sq[1:-1]) + error_sq[n]) / 4.0
    penalty = data['control_weight'] * dt * (2.0 * np.sum(control_sq[:-1]) + control_sq[-1]) / 4.0
    return float(tracking + penalty)


def _unit_step_response(n, m, dx, dt):
    # Prescribe a unit right-end temperature from time level 1 onward.
    # Eliminating the insulated left endpoint leaves a tridiagonal system.
    r = dt / (2.0 * dx * dx)
    size = n - 1
    upper = np.full(size, -r)
    pivot = np.full(size, 1.0 + 2.0 * r)
    multiplier = np.zeros(size)
    upper[0] = -2.0 * r / 3.0
    pivot[0] = 1.0 + 2.0 * r / 3.0
    for k in range(1, size):
        multiplier[k] = -r / pivot[k - 1]
        pivot[k] -= multiplier[k] * upper[k - 1]

    response = np.zeros((m + 1, n + 1))
    for i in range(1, m + 1):
        previous = response[i - 1]
        row = response[i]
        row[n] = 1.0
        rhs = previous[1:-1] + r * np.diff(previous, n=2)
        for k in range(1, size):
            rhs[k] -= multiplier[k] * rhs[k - 1]
        for k in range(size - 1, -1, -1):
            row[k + 1] = (rhs[k] - upper[k] * row[k + 2]) / pivot[k]
        row[0] = (4.0 * row[1] - row[2]) / 3.0
    return response


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    n, m = data['n'], data['m']
    dx = 1.0 / n
    response = _unit_step_response(n, m, dx, data['final_time'] / m)
    state_lower = data['temperature_lower_bound']
    results = []
    for _ in range(count):
        y = np.zeros_like(response)
        delays = rng.sample(range(m), rng.randint(1, min(8, m)))
        for delay in delays:
            amplitude = rng.uniform(0.1, 1.0)
            if state_lower < 0.0 and rng.random() < 0.5:
                amplitude = -amplitude
            y[delay + 1:] += amplitude * response[1:m - delay + 1]

        if state_lower == 0.0 and np.min(y) < -1e-12:
            # A single positive step at the last time level has a nonnegative profile.
            y.fill(0.0)
            y[m] = response[1]
        u = y[1:, -1] + (3.0 * y[1:, -1] - 4.0 * y[1:, -2] + y[1:, -3]) / (2.0 * dx)
        limits = []
        for values, lower, upper in ((y, state_lower, data['temperature_upper_bound']), (u, data['control_lower_bound'], data['control_upper_bound'])):
            low, high = float(np.min(values)), float(np.max(values))
            if high > 0.0:
                limits.append(upper / high)
            if low < 0.0 and lower < 0.0:
                limits.append(lower / low)
        scale = rng.uniform(0.05, 1.0) * min(limits, default=1.0)
        candidate = {'temperature': y * scale, 'boundary_control': u * scale}
        while check_solution(data, candidate):
            # Homogeneity preserves the equations as scaling reduces roundoff.
            candidate['temperature'] *= 0.5
            candidate['boundary_control'] *= 0.5
        results.append({name: values.tolist() for name, values in candidate.items()})
    return results
