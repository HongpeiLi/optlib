import math
import random

OBJECTIVE_SENSE = 'minimize'


def _close(value, target):
    return math.isfinite(value) and abs(value - target) <= 1e-6 + 1e-6 * abs(target)


def _number(value):
    if isinstance(value, (str, bytes)) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if math.isfinite(value) else None


def _grid_point(position, g):
    if not isinstance(position, (list, tuple)) or len(position) != 3:
        return None
    indices = []
    for coordinate in position:
        value = _number(coordinate)
        if value is None or value < -1e-5 or value > 1.00001:
            return None
        index = round(value * g)
        if not 0 <= index < g or not _close(value, index / g):
            return None
        indices.append(index)
    return tuple(indices)


def check_objects(data):
    positions = data.get('positions')
    if not isinstance(positions, (list, tuple)):
        return ['The positions field must contain the candidate lattice positions.']
    g = data.get('grid_resolution')
    if type(g) is not int or g < 1:
        message = 'A positive integer grid_resolution is required to verify the lattice.'
        return [f'positions[{p}] cannot be checked. {message}' for p in range(len(positions))] or [message]
    errors = []
    if len(positions) != g ** 3:
        errors.append(f'The lattice has {len(positions)} position records and requires {g ** 3}.')
    owners = {}
    for p, position in enumerate(positions):
        point = _grid_point(position, g)
        if point is None:
            errors.append(f'positions[{p}] must specify three fractional coordinates on the grid from 0 through {(g - 1) / g}.')
        else:
            owners.setdefault(point, []).append(p)
    for point, records in owners.items():
        if len(records) > 1:
            for p in records:
                errors.append(f'positions[{p}] shares grid point {point} with another candidate.')
    return errors


def check_solution(data, solution):
    n = data['grid_resolution'] ** 3
    elements = data['elements']
    k = len(elements)
    counts = data['ion_counts']
    if len(counts) != k:
        return ['The data must specify one ion count for each element.']
    targets = list(counts) + [n - sum(counts)]
    errors = []
    if data['void_count'] != targets[-1]:
        errors.append('The declared void count is inconsistent with the grid size and elemental counts.')
    matrix = solution.get('allocation') if isinstance(solution, dict) else None
    if not isinstance(matrix, (list, tuple)) or len(matrix) != n:
        return errors + [f'Allocation must have one row for each of the {n} lattice positions.']
    columns = [[] for _ in targets]
    for p, row in enumerate(matrix):
        if not isinstance(row, (list, tuple)) or len(row) != k + 1:
            errors.append(f'Allocation row {p} must have {k + 1} entries including void.')
            continue
        values = []
        for t, entry in enumerate(row):
            value = _number(entry)
            if value is None or not (_close(value, 0) or _close(value, 1)):
                errors.append(f'Allocation entry [{p}][{t}] must be binary.')
            if value is not None:
                values.append(value)
                columns[t].append(value)
        if len(values) == k + 1 and not _close(sum(values), 1):
            errors.append(f'Allocation row {p} must select exactly one occupant including void.')
    for t, target in enumerate(targets):
        if len(columns[t]) == n and not _close(sum(columns[t]), target):
            label = elements[t] if t < k else 'void'
            errors.append(f'The {label} column must total {target}.')
    return errors


def solution_objective(data, solution):
    g = data['grid_resolution']
    k = len(data['elements'])
    table = data['pair_energy']
    allocation = solution['allocation']
    sites = []
    for p, position in enumerate(data['positions']):
        weights = [(t, float(allocation[p][t])) for t in range(k) if allocation[p][t] != 0]
        if weights:
            sites.append((_grid_point(position, g), weights))

    def terms():
        for (px, py, pz), left in sites:
            for (qx, qy, qz), right in sites:
                dx = (qx - px) % g
                dy = (qy - py) % g
                dz = (qz - pz) % g
                block = table[(dx * g + dy) * g + dz]
                for t, x in left:
                    for s, y in right:
                        yield block[t][s] * x * y

    return math.fsum(terms())


def random_solutions(data, seed, count):
    n = data['grid_resolution'] ** 3
    counts = list(data['ion_counts'])
    counts.append(n - sum(counts))
    if count <= 0 or len(counts) != len(data['elements']) + 1 or counts[-1] != data['void_count'] or any(type(c) is not int or c < 0 for c in counts):
        return []
    total = 1
    remaining = n
    for c in counts:
        total *= math.comb(remaining, c)
        remaining -= c

    rng = random.Random(seed)
    swaps = {}
    solutions = []
    for drawn in range(min(count, total)):
        # Draw a distinct permutation rank using a sparse Fisher-Yates shuffle.
        last = total - drawn - 1
        slot = rng.randrange(last + 1)
        rank = swaps.get(slot, slot)
        swaps[slot] = swaps.get(last, last)
        swaps.pop(last, None)

        available = counts.copy()
        ways = total
        matrix = []
        for remaining in range(n, 0, -1):
            for t, c in enumerate(available):
                # This many completions have occupant t at the current position.
                block_size = ways * c // remaining
                if rank < block_size:
                    row = [0] * len(counts)
                    row[t] = 1
                    matrix.append(row)
                    available[t] -= 1
                    ways = block_size
                    break
                rank -= block_size
        solutions.append({'allocation': matrix})
    return solutions
