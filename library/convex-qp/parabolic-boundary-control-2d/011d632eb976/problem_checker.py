import math
import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'
ATOL = 1e-6
RTOL = 1e-6


def _field(solution, name, shape):
    try:
        raw = np.asarray(solution[name])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError(f'{name} must be a rectangular real array of shape {shape}.') from None
    if raw.shape != shape:
        raise ValueError(f'{name} has shape {raw.shape}, expected {shape}.')
    if raw.dtype.kind not in 'iuf':
        raise ValueError(f'{name} must contain real numbers.')
    values = raw.astype(np.float64, copy=False)
    if not np.isfinite(values).all():
        raise ValueError(f'{name} must contain only finite values.')
    return values


def _tolerance(left, right):
    return ATOL + RTOL * np.maximum(np.abs(left), np.abs(right))


def _report(errors, label, mask, offsets):
    failures = int(np.count_nonzero(mask))
    if failures:
        first = np.unravel_index(np.argmax(mask), mask.shape)
        index = tuple(int(i) + start for i, start in zip(first, offsets))
        errors.append(f'{label} violated at {failures} indices, first at {index}.')


def _equation(errors, label, left, right, offsets):
    good = np.isfinite(left) & np.isfinite(right) & (np.abs(left - right) <= _tolerance(left, right))
    _report(errors, label, ~good, offsets)


def _bounds(errors, name, values, upper, offsets):
    _report(errors, name + ' lower bound', values < -_tolerance(values, 0.0), offsets)
    _report(errors, name + ' upper bound', values - upper > _tolerance(values, upper), offsets)


def _robin(boundary, inward, second, spacing):
    return (3.0 * boundary - 4.0 * inward + second) / (2.0 * spacing) + boundary


def check_solution(data, solution):
    n, m = data['n'], data['m']
    errors = []
    try:
        y = _field(solution, 'state', (m + 1, n + 1, n + 1))
    except ValueError as exc:
        errors.append(str(exc))
        y = None
    try:
        u = _field(solution, 'control', (m, n - 1))
    except ValueError as exc:
        errors.append(str(exc))
        u = None
    if u is not None:
        _bounds(errors, 'Control', u, data['ua'], (1, 1))
    if y is None:
        return errors
    _bounds(errors, 'State', y, data['sa'], (0, 0, 0))
    _equation(errors, 'Zero initial state (i, j)', y[0], 0.0, (0, 0))
    if n == 1:
        return errors
    dx, dy, dt = data['dx'], data['dy'], data['dt']
    with np.errstate(over='ignore', invalid='ignore'):
        center = y[:, 1:-1, 1:-1]
        stencil = (y[:, :-2, 1:-1] - center) + (y[:, 2:, 1:-1] - center) + (y[:, 1:-1, :-2] - center) + (y[:, 1:-1, 2:] - center)
        rate = (center[1:] - center[:-1]) / dt
        diffusion = (stencil[1:] + stencil[:-1]) * (0.5 / (dx * dx))
        _equation(errors, 'Crank-Nicolson equation (k, i, j), k is the start of the step', rate, diffusion, (0, 1, 1))
        v = y[1:]
        if u is not None:
            top = _robin(v[:, 1:-1, -1], v[:, 1:-1, -2], v[:, 1:-1, -3], dy)
            _equation(errors, 'Top Robin condition (k, i)', top, u, (1, 1))
        bottom = _robin(v[:, 1:-1, 0], v[:, 1:-1, 1], v[:, 1:-1, 2], dy)
        left = _robin(v[:, 0, 1:-1], v[:, 1, 1:-1], v[:, 2, 1:-1], dx)
        right = _robin(v[:, -1, 1:-1], v[:, -2, 1:-1], v[:, -3, 1:-1], dx)
        _equation(errors, 'Bottom Robin condition (k, i)', bottom, 0.0, (1, 1))
        _equation(errors, 'Left Robin condition (k, j)', left, 0.0, (1, 1))
        _equation(errors, 'Right Robin condition (k, j)', right, 0.0, (1, 1))
    return errors


def solution_objective(data, solution):
    n, m = data['n'], data['m']
    y = _field(solution, 'state', (m + 1, n + 1, n + 1))
    u = _field(solution, 'control', (m, n - 1))
    weight = np.full(n + 1, 2.0)
    weight[0] = weight[-1] = 1.0
    error = y[-1] - np.asarray(data['yt'], dtype=float)
    tracking = np.sum(error ** 2 * weight[:, None] * weight[None, :])
    energy = 2.0 * np.sum(u[:-1] ** 2) + np.sum(u[-1] ** 2)
    return float(data['dx'] * data['dy'] * tracking / 8.0 + data['a'] * data['dt'] * data['dx'] * energy / 4.0)


def _horizontal_mode(n, dx):
    # An even cosine satisfies both side conditions once the left condition holds.
    lo, hi = 0.0, math.pi / n
    for _ in range(60):
        angle = (lo + hi) / 2.0
        b, p, q = (math.cos(angle * (i - n / 2.0)) for i in range(3))
        if (3.0 + 2.0 * dx) * b - 4.0 * p + q > 0.0:
            lo = angle
        else:
            hi = angle
    angle = (lo + hi) / 2.0
    mode = np.cos(angle * (np.arange(n + 1) - n / 2.0))
    return mode, 4.0 * math.sin(angle / 2.0) ** 2


def _vertical_history(data, loss, drive):
    # After separation in x, each implicit time step is tridiagonal in y.
    n, m = data['n'], data['m']
    h = data['dy']
    r = data['dt'] / (2.0 * data['dx'] ** 2)
    d = 3.0 + 2.0 * h
    diagonal = np.full(n - 1, 1.0 + r * (2.0 + loss))
    upper = np.full(n - 2, -r)
    lower = np.full(n - 2, -r)
    if n == 2:
        # Both Robin equations involve the opposite endpoint on this grid.
        diagonal[0] -= 8.0 * r / (d + 1.0)
        forcing = 2.0 * h * r / (d + 1.0)
    else:
        diagonal[0] -= 4.0 * r / d
        diagonal[-1] -= 4.0 * r / d
        upper[0] += r / d
        lower[-1] += r / d
        forcing = 2.0 * h * r / d
    for j in range(1, n - 1):
        lower[j - 1] /= diagonal[j - 1]
        diagonal[j] -= lower[j - 1] * upper[j - 1]
    history = np.zeros((m + 1, n + 1))
    for k, amplitude in enumerate(drive, start=1):
        previous = history[k - 1]
        v = previous[1:-1]
        rhs = v + r * (previous[:-2] + previous[2:] - (2.0 + loss) * v)
        rhs[-1] += forcing * amplitude
        for j in range(1, n - 1):
            rhs[j] -= lower[j - 1] * rhs[j - 1]
        current = history[k]
        current[-2] = rhs[-1] / diagonal[-1]
        for j in range(n - 4, -2, -1):
            index = j + 1
            current[index + 1] = (rhs[index] - upper[index] * current[index + 2]) / diagonal[index]
        if n == 2:
            current[0] = 4.0 * current[1] / (d + 1.0) - 2.0 * h * amplitude / (d * d - 1.0)
            current[-1] = (4.0 * current[1] + 2.0 * h * amplitude - current[0]) / d
        else:
            current[0] = (4.0 * current[1] - current[2]) / d
            current[-1] = (4.0 * current[-2] - current[-3] + 2.0 * h * amplitude) / d
    return history


def random_solutions(data, seed, count):
    rng = random.Random(seed)
    n, m = data['n'], data['m']
    results = []
    if count <= 0:
        return results
    if n >= 2:
        mode, loss = _horizontal_mode(n, data['dx'])
    for _ in range(count):
        y = np.zeros((m + 1, n + 1, n + 1))
        u = np.zeros((m, n - 1))
        if n >= 2:
            start, finish = rng.uniform(0.1, 1.0), rng.uniform(0.1, 1.0)
            power = rng.uniform(0.5, 3.0)
            drive = start + (finish - start) * (np.arange(1, m + 1) / m) ** power
            history = _vertical_history(data, loss, drive)
            if np.isfinite(history).all() and history.min() >= -1e-14:
                scale = rng.uniform(0.05, 0.95) * min(data['ua'] / drive.max(), data['sa'] / history.max())
                y[:] = (scale * history[:, None, :]) * mode[None, :, None]
                u[:] = (scale * drive[:, None]) * mode[None, 1:-1]
        for i in (0, n):
            for j in (0, n):
                y[1:, i, j] = [rng.uniform(0.0, data['sa']) for k in range(m)]
        if check_solution(data, {'state': y, 'control': u}):
            # The later corners alone always give a feasible trajectory.
            y[:, 1:-1, :] = 0.0
            y[:, :, 1:-1] = 0.0
            u.fill(0.0)
        results.append({'state': y.tolist(), 'control': u.tolist()})
    return results
