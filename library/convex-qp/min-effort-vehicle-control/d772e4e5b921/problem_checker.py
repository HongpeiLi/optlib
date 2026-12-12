import random

import numpy as np


OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _step(data):
    return data['horizon'] / (data['num_grid_points'] - 1)


def _close(left, right):
    tolerance = ABS_TOL + REL_TOL * np.maximum(np.abs(left), np.abs(right))
    return np.isfinite(left) & np.isfinite(right) & (np.abs(left - right) <= tolerance)


def check_solution(data, solution):
    errors = []
    shape = (data['num_axes'], data['num_grid_points'])
    fields = {}
    for name in ('position', 'velocity', 'acceleration'):
        try:
            values = np.asarray(solution[name])
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            errors.append(f'{name} must be a rectangular array with shape {shape}.')
            continue
        if values.shape != shape:
            errors.append(f'{name} has shape {values.shape}. Expected {shape}.')
            continue
        if values.dtype.kind not in 'iuf' or not np.all(np.isfinite(values)):
            errors.append(f'{name} must contain finite real numbers at every grid point.')
            continue
        fields[name] = values.astype(np.longdouble, copy=False)

    for name in ('position', 'velocity'):
        if name in fields:
            values = fields[name]
            initial = np.asarray(data['initial_' + name])
            for axis in np.flatnonzero(~_close(values[:, 0], initial)):
                errors.append(f'Initial {name} on axis {axis + 1} differs from its prescribed value.')
            for axis in np.flatnonzero(~_close(values[:, -1], 0.0)):
                errors.append(f'Terminal {name} on axis {axis + 1} differs from zero.')

    if 'acceleration' in fields:
        magnitude = np.abs(fields['acceleration'])
        limit = data['acceleration_limit']
        violations = (magnitude > limit) & ~_close(magnitude, limit)
        for axis, point in np.argwhere(violations):
            errors.append(f'Acceleration on axis {axis + 1} exceeds the component bound at grid point {point}.')

    half_step = _step(data) / 2.0
    for state, rate in (('position', 'velocity'), ('velocity', 'acceleration')):
        if state in fields and rate in fields:
            change = np.diff(fields[state], axis=1)
            expected = half_step * fields[rate][:, :-1] + half_step * fields[rate][:, 1:]
            for axis, start in np.argwhere(~_close(change, expected)):
                errors.append(f'Trapezoidal {state} dynamics fail on axis {axis + 1} from grid point {start} to {start + 1}.')
    return errors


def solution_objective(data, solution):
    control = np.asarray(solution['acceleration'], dtype=np.longdouble)
    squared = control * control
    endpoints = np.sum(squared[:, 0]) + np.sum(squared[:, -1])
    return float(_step(data) * (0.5 * endpoints + np.sum(squared[:, 1:-1])))


def _extreme_control(weights, mean, limit, high_position):
    # Keep the required total impulse. Earlier impulse contributes more to final position.
    control = np.full(weights.size, -limit, dtype=np.longdouble)
    remaining = (mean + limit) * np.sum(weights)
    order = range(weights.size) if high_position else reversed(range(weights.size))
    for point in order:
        if remaining <= 0:
            break
        impulse = min(remaining, 2 * limit * weights[point])
        control[point] += impulse / weights[point]
        remaining -= impulse
    return control


def _integrate(initial, rate, step):
    values = np.empty_like(rate)
    values[0] = initial
    increments = (step / 2) * (rate[:-1] + rate[1:])
    values[1:] = initial + np.cumsum(increments, dtype=np.longdouble)
    return values


def _sample_axis(rng, initial_position, initial_velocity, horizon, step, weights, moment, limit):
    mean = -np.longdouble(initial_velocity) / horizon
    if abs(mean) > limit and not _close(abs(mean), limit):
        return None
    mean = np.clip(mean, -limit, limit)
    noise = np.array([rng.uniform(-1.0, 1.0) for _ in range(weights.size)], dtype=np.longdouble)
    noise -= np.sum(weights * noise) / np.sum(weights)
    control = mean + 0.5 * (limit - abs(mean)) * noise

    # The terminal position is affine in the nodal controls after two trapezoidal integrations.
    free_position = initial_position + np.longdouble(horizon) * initial_velocity
    residual = free_position + np.sum(moment * control)
    if abs(residual) > 1e-12:
        extreme = _extreme_control(weights, mean, limit, high_position=(residual < 0))
        shift = np.sum(moment * (extreme - control))
        if shift != 0:
            fraction = np.clip(-residual / shift, 0.0, 1.0)
            control = control + fraction * (extreme - control)

    velocity = _integrate(initial_velocity, control, step)
    position = _integrate(initial_position, velocity, step)
    return tuple(values.astype(float).tolist() for values in (position, velocity, control))


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    points = data['num_grid_points']
    horizon = np.longdouble(data['horizon'])
    step = horizon / (points - 1)
    weights = np.ones(points, dtype=np.longdouble)
    weights[0] = weights[-1] = 0.5

    # Each interval's velocity increment acts on position from its midpoint onward.
    # An interior control contributes to both adjacent increments with equal weights.
    remaining_time = (points - 1 - np.arange(points, dtype=np.longdouble)) * step
    remaining_time[0] = horizon - step / 2
    remaining_time[-1] = step / 2
    moment = step * weights * remaining_time

    results = []
    for _ in range(2 * count + 2):
        candidate = {'position': [], 'velocity': [], 'acceleration': []}
        for axis in range(data['num_axes']):
            rows = _sample_axis(rng, data['initial_position'][axis], data['initial_velocity'][axis], horizon, step, weights, moment, data['acceleration_limit'])
            if rows is None:
                return results
            for name, row in zip(('position', 'velocity', 'acceleration'), rows):
                candidate[name].append(row)
        if not check_solution(data, candidate) and candidate not in results:
            results.append(candidate)
            if len(results) == count:
                break
    return results
