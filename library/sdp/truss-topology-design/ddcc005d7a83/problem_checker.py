import math
import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _bar_matrix(data):
    # Column i is sqrt(E_i) / length_i times the free-coordinate direction vector.
    nodes = data['node_count']
    dim = data['spatial_dimension']
    bars = data['bar_count']
    positions = np.asarray(data['node_coordinates'], dtype=float).reshape(nodes, dim)
    fixed = np.asarray(data['fixed_coordinates'], dtype=bool).reshape(nodes, dim)
    free = np.full((nodes, dim), -1, dtype=int)
    free[~fixed] = np.arange(data['free_coordinate_count'])
    ends = np.asarray(data['bar_endpoints'], dtype=int).reshape(bars, 2)
    start, end = ends.T
    delta = positions[end] - positions[start]
    lengths_squared = np.einsum('ij,ij->i', delta, delta)
    coefficients = delta * (np.sqrt(data['young_moduli']) / lengths_squared)[:, None]
    matrix = np.zeros((data['free_coordinate_count'], bars))
    for node, sign in ((start, -1.0), (end, 1.0)):
        for axis in range(dim):
            rows = free[node, axis]
            columns = np.flatnonzero(rows >= 0)
            matrix[rows[columns], columns] = sign * coefficients[columns, axis]
    return matrix


def _volumes(data, solution):
    if not isinstance(solution, dict) or 'bar_volumes' not in solution:
        raise ValueError('The solution must contain bar_volumes.')
    try:
        values = np.asarray(solution['bar_volumes'])
        if values.shape != (data['bar_count'],) or values.dtype.kind not in 'iuf':
            raise ValueError
        volumes = values.astype(float, copy=False)
        if not np.all(np.isfinite(volumes)):
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise ValueError('Supply one finite real volume per potential bar, in bar order.') from None
    return volumes


def _minimum_energy(factor, load):
    # If factor @ q = load is consistent, min ||q||^2 equals compliance.
    q = np.linalg.lstsq(factor, load, rcond=None)[0]
    carried = factor @ q
    tolerance = ABS_TOL + REL_TOL * np.maximum(np.abs(carried), np.abs(load))
    if not np.all(np.abs(carried - load) <= tolerance):
        return None
    return q


def _violations(matrix, load, bound, volumes):
    negative = volumes < -(ABS_TOL + REL_TOL * np.abs(volumes))
    if np.any(negative):
        issues = ['Negative volume exceeds tolerance at bar indices ' + str(np.flatnonzero(negative).tolist()) + '.']
        # With a materially negative volume, also test the independent block constraint.
        signed = np.where((volumes < 0) & ~negative, 0.0, volumes)
        block = np.empty((load.size + 1, load.size + 1))
        block[0, 0] = bound
        block[0, 1:] = load
        block[1:, 0] = load
        block[1:, 1:] = (matrix * signed) @ matrix.T
        minimum = float(np.linalg.eigvalsh(block)[0])
        if minimum < -(ABS_TOL + REL_TOL * abs(minimum)):
            issues.append('The compliance block matrix is not positive semidefinite.')
        return issues

    active = volumes > 0
    factor = matrix[:, active] * np.sqrt(volumes[active])
    q = _minimum_energy(factor, load)
    if q is None:
        return ['The bars with positive volume cannot equilibrate the prescribed load.']
    work = float(q @ q)
    if not math.isfinite(work) or work - bound > ABS_TOL + REL_TOL * max(abs(work), abs(bound)):
        return [f'Equilibrium compliance {work:.12g} exceeds the bound {bound:.12g}.']
    return []


def check_solution(data, solution):
    try:
        volumes = _volumes(data, solution)
    except ValueError as error:
        return [str(error)]
    matrix = _bar_matrix(data)
    load = np.asarray(data['load'], dtype=float)
    return _violations(matrix, load, float(data['compliance_bound']), volumes)


def solution_objective(data, solution):
    return math.fsum(_volumes(data, solution))


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    matrix = _bar_matrix(data)
    load = np.asarray(data['load'], dtype=float)
    bound = float(data['compliance_bound'])
    bars = data['bar_count']
    # Find an equilibrated force representation using the entire ground structure.
    forces = _minimum_energy(matrix, load)
    if forces is None:
        return []
    loaded = bool(np.any(load))
    if loaded and bound <= 0:
        return []
    magnitude = np.abs(forces)
    typical = float(np.max(magnitude)) if bars else 0.0
    results = []
    for _ in range(count if bars else 1):
        weights = np.array([rng.uniform(0.25, 2.0) for _ in range(bars)])
        if loaded:
            shape = weights * (magnitude + rng.uniform(0.01, 0.2) * typical)
            # For these volumes, sum(forces_i^2 / volume_i) bounds compliance above.
            certificate_work = float(np.sum(forces * (forces / shape)))
            volumes = shape * (rng.uniform(1.1, 2.5) * certificate_work / bound)
        else:
            volumes = weights
        if np.all(np.isfinite(volumes)) and not _violations(matrix, load, bound, volumes):
            results.append({'bar_volumes': volumes.tolist()})
    return results
