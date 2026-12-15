import math
import random
import numpy as np


OBJECTIVE_SENSE = 'minimize'


def _read_vector(solution, name, size, errors):
    values = [None] * size
    raw = solution.get(name)
    if not isinstance(raw, (list, tuple, np.ndarray)) or (isinstance(raw, np.ndarray) and raw.ndim != 1):
        errors.append(f'{name} must be a one-dimensional array of length {size}.')
        return values
    if len(raw) != size:
        errors.append(f'{name} has length {len(raw)}, expected {size}.')
    for i in range(min(size, len(raw))):
        value = raw[i]
        if isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_)):
            try:
                number = float(value)
                if math.isfinite(number):
                    values[i] = number
                    continue
            except OverflowError:
                pass
        errors.append(f'{name}[{i}] must be a finite real number.')
    return values


def _tolerance(left, right):
    return 1e-6 + 1e-6 * max(abs(left), abs(right))


def _check_interval(value, lower, upper, label, errors):
    if lower - value > _tolerance(value, lower):
        errors.append(f'{label} is {value}, below its lower bound {lower}.')
    if value - upper > _tolerance(value, upper):
        errors.append(f'{label} is {value}, above its upper bound {upper}.')


def check_solution(data, solution):
    k = data['num_knots']
    a = data['a']
    if not isinstance(solution, dict):
        return ['The solution must contain the knot_positions and knot_spacings arrays.']
    errors = []
    x = _read_vector(solution, 'knot_positions', k, errors)
    h = _read_vector(solution, 'knot_spacings', k - 1, errors)
    for i, position in enumerate(x):
        if position is not None:
            _check_interval(position, a[i], a[i + 1], f'Knot {i + 1}', errors)
    for i, spacing in enumerate(h):
        if spacing is None:
            continue
        span = a[i + 2] - a[i]
        _check_interval(spacing, 0.4 * span, 0.6 * span, f'Spacing {i + 1}', errors)
        if x[i] is not None and x[i + 1] is not None:
            gap = x[i + 1] - x[i]
            if not math.isfinite(gap) or abs(spacing - gap) > _tolerance(spacing, gap):
                errors.append(f'Spacing {i + 1} is {spacing}, but knots {i + 1} and {i + 2} give a gap of {gap}.')
    return errors


def solution_objective(data, solution):
    errors = []
    h = _read_vector(solution, 'knot_spacings', data['num_knots'] - 1, errors)
    if errors:
        raise ValueError(' '.join(errors))
    return math.fsum(0.5 * (right - left) * (right - left) for left, right in zip(h, h[1:]))


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    k = data['num_knots']
    a = data['a']
    reachable = [(a[0], a[1])]
    gap_bounds = []
    for i in range(k - 1):
        span = a[i + 2] - a[i]
        lower_gap, upper_gap = 0.4 * span, 0.6 * span
        gap_bounds.append((lower_gap, upper_gap))
        lower, upper = reachable[i]
        reachable.append((max(a[i + 1], lower + lower_gap), min(a[i + 2], upper + upper_gap)))

    samples = []
    for _ in range(count):
        x = [0.0] * k
        x[-1] = rng.uniform(*reachable[-1])
        for i in range(k - 2, -1, -1):
            lower, upper = reachable[i]
            lower_gap, upper_gap = gap_bounds[i]
            lower = max(lower, x[i + 1] - upper_gap)
            upper = min(upper, x[i + 1] - lower_gap)
            x[i] = rng.uniform(lower, upper)
        h = [x[i + 1] - x[i] for i in range(k - 1)]
        samples.append({'knot_positions': x, 'knot_spacings': h})
    return samples
