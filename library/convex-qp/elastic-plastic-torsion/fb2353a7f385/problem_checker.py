import math
import random

OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _grid_size(data):
    q = data.get('half_grid_size')
    if type(q) is not int or q < 1:
        raise ValueError('half_grid_size must be a positive integer.')
    return 2 * q


def _variant(data):
    variant = data.get('variant')
    if variant not in ('TORSION1', 'NOBNDTOR'):
        raise ValueError('variant must be TORSION1 or NOBNDTOR.')
    return variant


def _sequence(value):
    return isinstance(value, (list, tuple))


def _finite_real(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _height_errors(heights, n):
    if not _sequence(heights) or len(heights) != n:
        return [f'heights must contain {n} interior rows.']
    errors = []
    for i, row in enumerate(heights, 2):
        if not _sequence(row) or len(row) != n:
            errors.append(f'Height row i={i} must contain {n} interior values.')
            continue
        for j, value in enumerate(row, 2):
            if not _finite_real(value):
                errors.append(f'Height at ({i},{j}) must be a finite real number.')
    return errors


def _bound(p, variant, i, j):
    # Indices use the one-based convention of the SIF files.
    if variant == 'NOBNDTOR' and i <= p // 2:
        return 1e21
    return min(i - 1, p - i, j - 1, p - j) / (p - 1)


def check_solution(data, solution):
    try:
        p = _grid_size(data)
        variant = _variant(data)
    except ValueError as error:
        return [str(error)]
    heights = solution.get('heights') if isinstance(solution, dict) else None
    n = p - 2
    errors = _height_errors(heights, n)
    if not _sequence(heights):
        return errors
    for i, row in enumerate(heights[:n], 2):
        if not _sequence(row):
            continue
        for j, value in enumerate(row[:n], 2):
            if not _finite_real(value):
                continue
            bound = _bound(p, variant, i, j)
            if abs(value) > bound + ABS_TOL + REL_TOL * bound:
                errors.append(f'Height at ({i},{j}) is {value}, outside [{-bound}, {bound}].')
    return errors


def solution_objective(data, solution):
    p = _grid_size(data)
    n = p - 2
    heights = solution.get('heights') if isinstance(solution, dict) else None
    errors = _height_errors(heights, n)
    if errors:
        raise ValueError(errors[0])
    force = data.get('force_constant')
    if not _finite_real(force):
        raise ValueError('force_constant must be a finite real number.')
    load = force / ((p - 1) ** 2)

    def terms():
        for r, row in enumerate(heights):
            for s, value in enumerate(row):
                yield -load * value
                if r + 1 < n:
                    yield 0.5 * (value - heights[r + 1][s]) ** 2
                if s + 1 < n:
                    yield 0.5 * (value - row[s + 1]) ** 2
                boundary_edges = (r == 0) + (r == n - 1) + (s == 0) + (s == n - 1)
                if boundary_edges:
                    yield 0.25 * boundary_edges * value ** 2

    return math.fsum(terms())


def random_solutions(data, seed, count):
    p = _grid_size(data)
    variant = _variant(data)
    if count <= 0:
        return []
    if p == 2:
        return [{'heights': []}]
    rng = random.Random(seed)
    samples = []
    for k in range(count):
        heights = []
        for i in range(2, p):
            row = []
            for j in range(2, p):
                radius = _bound(p, variant, i, j)
                if radius == 1e21 and k % 2 == 0:
                    radius = 1.0
                row.append(rng.uniform(-radius, radius))
            heights.append(row)
        samples.append({'heights': heights})
    return samples


def check_objects(data):
    try:
        p = _grid_size(data)
    except ValueError as error:
        return [str(error)]
    points = data.get('discretized_points')
    if not _sequence(points):
        points = ()
    axis = [k / (p - 1) for k in range(p)]
    present = [bytearray(p) for _ in range(p)]
    errors = []
    for r in range(p):
        row = points[r] if r < len(points) and _sequence(points[r]) else ()
        for s in range(p):
            point = row[s] if s < len(row) else None
            if not _sequence(point) or len(point) != 2 or not all(_finite_real(x) for x in point):
                errors.append(f'Grid node ({r+1},{s+1}) needs two finite coordinates to identify its grid corner.')
                continue
            if any(abs(actual - expected) > ABS_TOL + REL_TOL * abs(expected) for actual, expected in zip(point, (axis[r], axis[s]))):
                errors.append(f'Grid node ({r+1},{s+1}) must occupy the corner at ({axis[r]}, {axis[s]}).')
                continue
            present[r][s] = 1
    for r, row in enumerate(points):
        if _sequence(row):
            for s in range(p if r < p else 0, len(row)):
                errors.append(f'Grid node ({r+1},{s+1}) has no such corner on the {p} by {p} grid.')
    for r in range(p):
        for s in range(p):
            if not present[r][s]:
                continue
            # A complete incident square needs both axial corners and the diagonal corner.
            has_square = any(present[u][s] and present[r][v] and present[u][v]
                             for u in (r - 1, r + 1) if 0 <= u < p
                             for v in (s - 1, s + 1) if 0 <= v < p)
            if not has_square:
                errors.append(f'Grid node ({r+1},{s+1}) is missing a complete incident grid square.')
            if 0 < r < p - 1 and 0 < s < p - 1:
                if not (present[r-1][s] and present[r+1][s] and present[r][s-1] and present[r][s+1]):
                    errors.append(f'Interior grid node ({r+1},{s+1}) needs four axial neighbors at the adjacent grid corners.')
    return errors
