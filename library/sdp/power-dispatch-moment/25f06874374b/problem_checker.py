import itertools
import math
import random

import numpy as np


OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _monomials(n, degree):
    for d in range(degree + 1):
        yield from itertools.combinations_with_replacement(range(n), d)


def _read_moments(solution, n):
    size = math.comb(n + 4, 4)
    if not isinstance(solution, dict) or 'moments' not in solution:
        raise ValueError('The solution must contain a moments vector.')
    try:
        raw = np.asarray(solution['moments'])
        if raw.shape != (size,):
            raise ValueError(f'The moments vector must have exactly {size} scalar entries.')
        if raw.dtype.kind not in 'iuf':
            raise ValueError('Each moment must be a real number.')
        values = raw.astype(float, copy=False)
    except (TypeError, OverflowError) as exc:
        raise ValueError('Each moment must be a finite real number.') from exc
    if not np.all(np.isfinite(values)):
        raise ValueError('Each moment must be finite.')
    return values


def _layout(n):
    keys = list(_monomials(n, 4))
    index = {key: k for k, key in enumerate(keys)}
    basis = list(_monomials(n, 2))
    products = np.empty((len(basis), len(basis)), dtype=np.intp)
    for row, alpha in enumerate(basis):
        products[row] = [index[tuple(sorted(alpha + beta))] for beta in basis]
    # Column j of each shifted block represents x_i times basis[j].
    shifted_columns = []
    for i in range(n):
        shifted_columns.append([index[tuple(sorted((i,) + beta))] for beta in basis[:n + 1]])
    return keys, products, shifted_columns


def _slacks(data):
    units = data['num_units']
    periods = data['num_periods']
    for t in range(periods):
        start = t * units
        for g in range(units):
            i = start + g
            label = f'period {t + 1}, unit {g + 1}'
            yield f'Minimum output for {label}', -data['min_outputs'][t][g], [(i, 1)]
            yield f'Maximum output for {label}', data['max_outputs'][t][g], [(i, -1)]
            if t > 0:
                prev = i - units
                yield f'Ramp increase into {label}', data['ramp_up_limits'][g], [(prev, 1), (i, -1)]
                yield f'Ramp decrease into {label}', data['ramp_down_limits'][g], [(prev, -1), (i, 1)]
        yield f'Demand in period {t + 1}', -data['period_demands'][t], [(start + g, 1) for g in range(units)]
    yield 'Total output of unit 1', -data['unit_one_total_min'], [(t * units, 1) for t in range(periods)]


def _check_psd(matrix, name, issues):
    if not np.all(np.isfinite(matrix)):
        issues.append(f'{name} has nonfinite entries.')
        return
    # Comparing an eigenvalue v to zero allows v >= -ABS_TOL - REL_TOL * abs(v).
    shift = ABS_TOL / (1.0 - REL_TOL)
    shifted = matrix.copy()
    shifted.flat[::matrix.shape[0] + 1] += shift
    try:
        np.linalg.cholesky(shifted)
        return
    except np.linalg.LinAlgError:
        pass
    # Cholesky requires strict positivity. An eigenvalue on the boundary is allowed.
    try:
        smallest = float(np.linalg.eigvalsh(matrix)[0])
    except np.linalg.LinAlgError:
        issues.append(f'The eigenvalues of {name} could not be evaluated.')
        return
    if not math.isfinite(smallest) or smallest < -shift:
        issues.append(f'{name} has minimum eigenvalue {smallest:.12g}.')


def _violations(y, products, shifted_columns, slacks):
    issues = []
    if abs(y[0] - 1.0) > ABS_TOL + REL_TOL * max(1.0, abs(y[0])):
        issues.append(f'The constant moment must equal 1 and is {y[0]:.12g}.')
    matrix = y[products]
    _check_psd(matrix, 'The order-2 moment matrix', issues)
    width = len(shifted_columns) + 1
    rows = matrix[:width]
    constant_block = rows[:, :width]
    linear_blocks = [rows[:, cols] for cols in shifted_columns]
    with np.errstate(over='ignore', invalid='ignore'):
        for name, constant, terms in slacks:
            local = constant * constant_block
            for i, coefficient in terms:
                local += coefficient * linear_blocks[i]
            _check_psd(local, name + ' localizing matrix', issues)
    return issues


def check_solution(data, solution):
    n = data['num_units'] * data['num_periods']
    try:
        y = _read_moments(solution, n)
    except ValueError as exc:
        return [str(exc)]
    _, products, shifted_columns = _layout(n)
    return _violations(y, products, shifted_columns, _slacks(data))


def solution_objective(data, solution):
    units = data['num_units']
    n = units * data['num_periods']
    y = _read_moments(solution, n)
    # Quartic tuples beginning with i start at (i, i, i, i). The suffix of
    # the vector from that position contains all quartics on n-i coordinates.
    terms = []
    for i in range(n):
        g = i % units
        fourth = len(y) - math.comb(n - i + 3, 4)
        terms.append(data['linear_costs'][g] * y[1 + i])
        terms.append(data['quartic_costs'][g] * y[fourth])
    return math.fsum(terms)


def _dispatch_bounds(data):
    lower = np.array(data['min_outputs'], dtype=float, copy=True)
    upper = np.array(data['max_outputs'], dtype=float, copy=True)
    up = np.asarray(data['ramp_up_limits'], dtype=float)
    down = np.asarray(data['ramp_down_limits'], dtype=float)
    # Tighten each interval to outputs from which future bounds are reachable.
    for t in range(len(lower) - 2, -1, -1):
        lower[t] = np.maximum(lower[t], lower[t + 1] - up)
        upper[t] = np.minimum(upper[t], upper[t + 1] + down)
    largest = upper.copy()
    for t in range(1, len(largest)):
        largest[t] = np.minimum(upper[t], largest[t - 1] + up)
    return lower, upper, up, down, largest


def _sample_dispatch(bounds, targets, rng):
    lower, upper, up, down, largest = bounds
    point = np.empty_like(largest)
    for t in range(len(point)):
        lo = lower[t] if t == 0 else np.maximum(lower[t], point[t - 1] - down)
        hi = upper[t] if t == 0 else np.minimum(upper[t], point[t - 1] + up)
        point[t] = [a + rng.random() * (b - a) for a, b in zip(lo, hi)]
    # Move from the componentwise largest schedule toward the sample, stopping
    # before any period demand or the first unit's cumulative minimum is lost.
    totals = np.append(largest.sum(axis=1), largest[:, 0].sum())
    sampled = np.append(point.sum(axis=1), point[:, 0].sum())
    fraction = 1.0
    for high, low, target in zip(totals, sampled, targets):
        if low < target and high > low:
            fraction = min(fraction, max(0.0, (high - target) / (high - low)))
    return (largest + rng.random() * fraction * (point - largest)).ravel().tolist()


def _point_moments(point, keys):
    return np.fromiter((math.prod(point[i] for i in key) for key in keys), dtype=float, count=len(keys))


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    n = data['num_units'] * data['num_periods']
    keys, products, shifted_columns = _layout(n)
    slacks = list(_slacks(data))
    bounds = _dispatch_bounds(data)
    targets = list(data['period_demands']) + [data['unit_one_total_min']]
    result = []
    for k in range(count):
        point = _sample_dispatch(bounds, targets, rng)
        y = _point_moments(point, keys)
        if k % 2:
            other = _point_moments(_sample_dispatch(bounds, targets, rng), keys)
            weight = rng.random()
            y = weight * y + (1.0 - weight) * other
        if k % 3 == 2:
            # A pure fourth moment occurs only on its quadratic monomial's
            # diagonal in M_2. Its positive increment preserves every PSD block.
            i = rng.randrange(n)
            fourth = len(y) - math.comb(n - i + 3, 4)
            y[fourth] += (1.0 + abs(y[fourth])) * rng.uniform(0.05, 0.5)
        if not _violations(y, products, shifted_columns, slacks):
            result.append({'moments': y.tolist()})
    return result
