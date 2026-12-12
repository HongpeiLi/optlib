import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _integer(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_))


def _sequence(value):
    return isinstance(value, (list, tuple)) or (isinstance(value, np.ndarray) and value.ndim > 0)


def _graph(data):
    errors = []
    edges = []
    n = data.get('num_vertices')
    if not _integer(n) or n < 0:
        errors.append('num_vertices must be a nonnegative integer.')
        n = None
    else:
        n = int(n)
    records = data.get('edges')
    if not _sequence(records):
        return n, edges, errors + ['The edges field must contain a list of endpoint pairs.']
    seen = set()
    for index, record in enumerate(records, 1):
        name = f'Edge record {index}'
        if not _sequence(record) or len(record) != 2:
            errors.append(f'{name} must contain two vertex identifiers.')
            continue
        u, v = record
        if not _integer(u) or not _integer(v):
            errors.append(f'{name} must have integer vertex identifiers.')
            continue
        u, v = int(u), int(v)
        name = f'{name} ({u}, {v})'
        faults = []
        if n is None:
            faults.append('endpoint membership cannot be checked without a valid num_vertices')
        elif not (1 <= u <= n and 1 <= v <= n):
            faults.append(f'both endpoints must belong to vertices 1 through {n}')
        if u == v:
            faults.append('the endpoints must be distinct')
        elif u > v:
            faults.append('the smaller endpoint must be recorded first')
        pair = (min(u, v), max(u, v))
        if pair in seen:
            faults.append('the undirected edge occurs more than once')
        seen.add(pair)
        if faults:
            errors.append(name + ' violates the edge definition (' + ', '.join(faults) + ').')
        else:
            edges.append((u - 1, v - 1))
    return n, edges, errors


def check_objects(data):
    return _graph(data)[2]


def _matrix(n, solution):
    if not isinstance(solution, dict) or 'color_assignment' not in solution:
        raise ValueError('The solution must contain color_assignment.')
    try:
        matrix = np.asarray(solution['color_assignment'])
    except (TypeError, ValueError, OverflowError):
        raise ValueError('color_assignment must be a rectangular numeric array.') from None
    if n == 0 and matrix.shape == (0,):
        matrix = matrix.reshape(0, 0)
    if matrix.shape != (n, n):
        raise ValueError(f'color_assignment must have {n} vertex rows and {n} color columns. Its shape is {matrix.shape}.')
    if matrix.dtype.kind not in 'biuf':
        raise ValueError('Every color_assignment entry must be a real numeric binary value.')
    return matrix.astype(np.float64, copy=False)


def _close(values, target):
    tolerance = ABS_TOL + REL_TOL * np.maximum(np.abs(values), abs(target))
    return np.isfinite(values) & (np.abs(values - target) <= tolerance)


def check_solution(data, solution):
    n, edges, errors = _graph(data)
    if n is None:
        return errors
    try:
        matrix = _matrix(n, solution)
    except ValueError as error:
        return errors + [str(error)]
    selected = _close(matrix, 1.0)
    binary = selected | _close(matrix, 0.0)
    for v, c in zip(*np.nonzero(~binary)):
        errors.append(f'Vertex {v + 1}, color {c + 1} must have a finite binary assignment.')
    with np.errstate(over='ignore', invalid='ignore'):
        totals = matrix.sum(axis=1)
        valid_rows = _close(totals, 1.0) & (selected.sum(axis=1) == 1)
        for v in np.flatnonzero(~valid_rows):
            errors.append(f'Vertex {v + 1} must receive exactly one color.')
        for u, v in edges:
            totals = matrix[u] + matrix[v]
            conflicts = (totals > 1.0) & ~_close(totals, 1.0)
            for c in np.flatnonzero(conflicts):
                errors.append(f'Edge ({u + 1}, {v + 1}) exceeds the one-endpoint limit for color {c + 1}.')
    return errors


def solution_objective(data, solution):
    matrix = _matrix(data['num_vertices'], solution)
    return float(np.count_nonzero(np.any(_close(matrix, 1.0), axis=0)))


def _all_colorings(neighbors, rng):
    n = len(neighbors)
    if n == 0:
        yield ()
        return
    order = list(range(n))
    palette = list(range(n))
    rng.shuffle(order)
    rng.shuffle(palette)
    labels = [-1] * n
    next_choice = [0] * n
    depth = 0
    while depth >= 0:
        vertex = order[depth]
        if next_choice[depth] == n:
            next_choice[depth] = 0
            labels[vertex] = -1
            depth -= 1
            continue
        color = palette[next_choice[depth]]
        next_choice[depth] += 1
        if any(labels[other] == color for other in neighbors[vertex]):
            continue
        labels[vertex] = color
        if depth + 1 == n:
            yield tuple(labels)
        else:
            depth += 1


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    n, edges, errors = _graph(data)
    if errors:
        raise ValueError(' '.join(errors))
    rng = random.Random(seed)
    neighbors = [set() for _ in range(n)]
    for u, v in edges:
        neighbors[u].add(v)
        neighbors[v].add(u)
    seen = set()
    results = []

    def add(labels):
        if labels in seen:
            return False
        seen.add(labels)
        matrix = [[0] * n for _ in range(n)]
        for vertex, color in enumerate(labels):
            matrix[vertex][color] = 1
        results.append({'color_assignment': matrix})
        return True

    if n <= 1:
        add(tuple(range(n)))
        return results
    order = list(range(n))
    palette = list(range(n))
    misses = 0
    attempt = 0
    while len(results) < count and misses < 12:
        rng.shuffle(order)
        rng.shuffle(palette)
        labels = [-1] * n
        if attempt % 3 == 1:
            for vertex, color in zip(order, palette):
                labels[vertex] = color
        else:
            for vertex in order:
                forbidden = {labels[other] for other in neighbors[vertex]}
                if attempt % 3 == 0:
                    labels[vertex] = next(c for c in palette if c not in forbidden)
                else:
                    labels[vertex] = rng.choice([c for c in palette if c not in forbidden])
        misses = 0 if add(tuple(labels)) else misses + 1
        attempt += 1
    if len(results) < count:
        for labels in _all_colorings(neighbors, rng):
            add(labels)
            if len(results) == count:
                break
    return results
