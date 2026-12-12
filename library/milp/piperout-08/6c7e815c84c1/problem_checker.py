import itertools
import math
import random

OBJECTIVE_SENSE = 'minimize'


def _le(a, b):
    return a <= b + 1e-6 + 1e-6 * max(abs(a), abs(b))


def _equal(a, b):
    return _le(a, b) and _le(b, a)


def _seq(value):
    return isinstance(value, (list, tuple))


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _triple(value):
    return _seq(value) and len(value) == 3 and all(_number(v) for v in value)


def _index(value, size):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < size


def _box(record):
    if not isinstance(record, dict):
        return None
    low = record.get('min_mm')
    size = record.get('dimensions_mm')
    if not _triple(low) or not _triple(size) or any(not _le(0, w) for w in size):
        return None
    return tuple(low), tuple(x + max(0, w) for x, w in zip(low, size))


def _inside(point, box):
    return all(_le(lo, x) and _le(x, hi) for x, lo, hi in zip(point, *box))


def _clear(first, second, clearance):
    return any(_le(clearance, second[0][a] - first[1][a]) or
               _le(clearance, first[0][a] - second[1][a]) for a in range(3))


def check_objects(data):
    errors = []
    tables = {}
    for field in ('equipment', 'nozzles', 'pipes', 'support_zones'):
        rows = data.get(field)
        if not _seq(rows):
            errors.append(f'The {field} object table is missing or malformed.')
            rows = []
        tables[field] = rows
    dimensions = data.get('container_dimensions_mm')
    equipment = [_box(record) for record in tables['equipment']]
    for i, box in enumerate(equipment):
        if box is None:
            errors.append(f'Equipment {i} lacks a valid fixed cuboid for containment and overlap checks.')
            continue
        if not _triple(dimensions) or not all(_le(0, box[0][a]) and _le(box[1][a], dimensions[a]) for a in range(3)):
            errors.append(f'Equipment {i} cannot be placed within the specified container at its given coordinates.')
        overlaps = [j for j, other in enumerate(equipment) if j != i and other is not None and
                    all(not _le(min(box[1][a], other[1][a]), max(box[0][a], other[0][a])) for a in range(3))]
        if overlaps:
            errors.append(f'Equipment {i} has interior overlap with equipment {overlaps}.')
    for i, record in enumerate(tables['nozzles']):
        record = record if isinstance(record, dict) else {}
        owner, center, direction = (record.get(k) for k in ('equipment_id', 'center_mm', 'direction'))
        valid_direction = _index(direction, 6)
        if not valid_direction:
            errors.append(f'Nozzle {i} needs a signed coordinate-axis direction from 0 through 5.')
        box = equipment[owner] if _index(owner, len(equipment)) else None
        if box is None or not _triple(center):
            errors.append(f'Nozzle {i} lacks the equipment geometry or attachment center needed to locate its surface attachment.')
            continue
        faces = [d for d in range(6) if _equal(center[d % 3], box[int(d < 3)][d % 3])]
        if not _inside(center, box) or not faces or (valid_direction and direction not in faces):
            errors.append(f'Nozzle {i} must lie on its equipment surface with its direction pointing out of that face.')
    for i, pair in enumerate(tables['pipes']):
        if (not _seq(pair) or len(pair) != 2 or pair[0] == pair[1] or
                not all(_index(j, len(tables['nozzles'])) and isinstance(tables['nozzles'][j], dict) for j in pair)):
            errors.append(f'Pipe connection {i} needs two specified nozzle attachments with valid nozzle IDs.')
    for i, record in enumerate(tables['support_zones']):
        if _box(record) is None:
            errors.append(f'Support zone {i} needs a finite minimum corner and three nonnegative extents.')
    return errors


def _context(data, p):
    pair = data['pipes'][p]
    start, end = (data['nozzles'][j] for j in pair)
    obstacles = [(f'equipment {i}', i, _box(record)) for i, record in enumerate(data['equipment'])]
    obstacles.extend((f'fixed segment {i}', None, _box(record)) for i, record in enumerate(data['fixed_pipe_segments']) if record['owner'] != pair[0])
    zones = [(_box(record), data['support_costs'][i][p]) for i, record in enumerate(data['support_zones'])]
    return start, end, obstacles, zones


def _analyze(data, p, route, context):
    errors = []
    prefix = f'Pipe {p}'
    if not _seq(route) or len(route) < 2 or not all(_triple(node) for node in route):
        return [f'{prefix} needs an ordered route of at least two finite coordinate triples.'], math.inf, []
    start, end, obstacles, zones = context
    step = data['grid_step_mm']
    dimensions = data['container_dimensions_mm']
    radius = data['pipe_diameters_mm'][p] / 2
    nodes = []
    for i, node in enumerate(route):
        if not all(_equal(v, round(v)) for v in node):
            errors.append(f'{prefix} node {i} is off the placement grid.')
        point = tuple((round(v) if _equal(v, round(v)) else v) * step for v in node)
        if not _inside(point, ((0, 0, 0), dimensions)):
            errors.append(f'{prefix} node {i} is outside the container.')
        nodes.append(point)
    for point, nozzle, role in ((nodes[0], start, 'start'), (nodes[-1], end, 'end')):
        if not all(_equal(x, y) for x, y in zip(point, nozzle['center_mm'])):
            errors.append(f'{prefix} misses its {role} nozzle attachment.')
    segments = []
    padding = False
    misplaced_padding = False
    for i, (a, b) in enumerate(zip(nodes, nodes[1:])):
        axes = [k for k in range(3) if a[k] != b[k]]
        if not axes:
            padding = True
            continue
        misplaced_padding |= padding
        if len(axes) != 1:
            errors.append(f'{prefix} segment {i} must follow a single coordinate axis.')
        axis = axes[0] if len(axes) == 1 else None
        length = sum(abs(x - y) for x, y in zip(a, b))
        segments.append((i, a, b, axis, length))
    if misplaced_padding:
        errors.append(f'{prefix} has a zero-length segment before a positive-length segment.')
    n = len(segments)
    if not n:
        return errors + [f'{prefix} needs a positive-length segment at its nozzle attachments.'], math.inf, []
    if n > data['max_segments'][p]:
        errors.append(f'{prefix} uses {n} positive-length segments, exceeding its segment limit.')
    for segment, nozzle, role in ((segments[0], start, 'start'), (segments[-1], end, 'end')):
        _, a, b, axis, _ = segment
        direction = nozzle['direction'] if role == 'start' else (nozzle['direction'] + 3) % 6
        if axis is None or axis + (3 if b[axis] < a[axis] else 0) != direction:
            errors.append(f'{prefix} has the wrong segment direction at its {role} nozzle.')
    gap = data['clearances_mm'][p]
    bounds = data['segment_length_bounds_mm'][p]
    cost = 0.0
    hulls = []
    for j, (i, a, b, axis, length) in enumerate(segments):
        low, high = bounds[0 if j in (0, n - 1) else 1]
        if not (_le(low, length) and _le(length, high)):
            errors.append(f'{prefix} segment {i} has length {length:g} mm outside its role bounds.')
        cost += length / 1000 * data['length_costs_per_m'][p]
        if axis is not None:
            pad = [0 if k == axis else radius for k in range(3)]
            hull = (tuple(min(x, y) - r for x, y, r in zip(a, b, pad)),
                    tuple(max(x, y) + r for x, y, r in zip(a, b, pad)))
            hulls.append((i, hull))
            for label, owner, obstacle in obstacles:
                if owner is not None and ((j == 0 and owner == start['equipment_id']) or
                                          (j == n - 1 and owner == end['equipment_id'])):
                    continue
                if not _clear(hull, obstacle, gap):
                    errors.append(f'{prefix} segment {i} has insufficient clearance from {label}.')
        if j:
            if axis is not None and axis == segments[j - 1][3]:
                errors.append(f'{prefix} segments {segments[j - 1][0]} and {i} must use different axes.')
            base = tuple(x - radius for x in a)
            charges = [charge for box, charge in zones if _inside(base, box)]
            if not charges:
                errors.append(f'{prefix} bend before segment {i} has no support zone containing its base point.')
            cost += data['bend_costs'][p] + (min(charges) if charges else max((v for _, v in zones), default=0))
    if any(s[3] is None for s in segments):
        return errors, math.inf, hulls
    feet = [s[4] / 304.8 for s in segments]
    moments = [sum(l ** 3 for s, l in zip(segments, feet) if s[3] != k) for k in range(3)]
    expansion = [abs(x - y) / 304.8 * data['thermal_expansion_in_per_ft'][p] for x, y in zip(start['center_mm'], end['center_mm'])]
    modulus = data['elastic_modulus_psi'][p]
    allowable = data['allowable_stress_psi'][p]
    diameter_in = 2 * radius / 25.4
    for (i, _, _, axis, _), length_ft in zip(segments, feet):
        lateral = max(expansion[k] * length_ft ** 3 / moments[k] for k in range(3) if k != axis)
        capacity = 48 * length_ft ** 2 * allowable / (modulus * diameter_in)
        ratio = lateral / capacity
        if not _le(ratio, 1):
            errors.append(f'{prefix} segment {i} exceeds the Guided Cantilever Method stress limit with ratio {ratio:.8g}.')
    return errors, float(cost), hulls


def _evaluate(data, solution):
    routes = solution.get('pipe_node_positions') if isinstance(solution, dict) else None
    if not _seq(routes):
        return ['The solution needs a pipe_node_positions sequence indexed by pipe.'], math.inf
    n = len(data['pipes'])
    errors = []
    if len(routes) != n:
        errors.append(f'Expected one route for each of {n} pipes, received {len(routes)} routes.')
    total = 0.0 if len(routes) == n else math.inf
    previous = []
    for p in range(min(n, len(routes))):
        issues, value, hulls = _analyze(data, p, routes[p], _context(data, p))
        errors.extend(issues)
        total += value
        for q, others in enumerate(previous):
            gap = max(data['clearances_mm'][p], data['clearances_mm'][q])
            for i, hull in hulls:
                for j, other in others:
                    if not _clear(hull, other, gap):
                        errors.append(f'Pipe {p} segment {i} and pipe {q} segment {j} violate their required clearance.')
        previous.append(hulls)
    return errors, float(total)


def check_solution(data, solution):
    return _evaluate(data, solution)[0]


def solution_objective(data, solution):
    return _evaluate(data, solution)[1]


def _walk(start, end, order):
    point = list(start)
    for a in order:
        if point[a] != end[a]:
            point[a] = end[a]
            yield tuple(point)


def _compact(points):
    route = []
    for point in points:
        if route and route[-1] == point:
            continue
        if len(route) >= 2:
            a, b = route[-2:]
            if any((b[k] - a[k]) * (point[k] - b[k]) > 0 for k in range(3)):
                route.pop()
        route.append(point)
    return tuple(route)


def _sample_level(data, context, p, a, lo, hi, rng):
    step = data['grid_step_mm']
    radius = data['pipe_diameters_mm'][p] / 2
    intervals = [(lo, hi)]
    for box, _ in context[3]:
        left = max(lo, math.ceil((box[0][a] + radius) / step - 1e-9))
        right = min(hi, math.floor((box[1][a] + radius) / step + 1e-9))
        if left <= right:
            intervals.append((left, right))
    left, right = rng.choice(intervals)
    return rng.choice((left, right, (left + right) // 2, rng.randint(left, right)))


def _proposals(data, p, context, rng, attempts):
    step = data['grid_step_mm']
    limits = [int(v // step) for v in data['container_dimensions_mm']]
    endpoints = [tuple(round(x / step) for x in nozzle['center_mm']) for nozzle in context[:2]]
    start, end = endpoints
    orders = list(itertools.permutations(range(3)))
    rng.shuffle(orders)
    for order in orders:
        yield (start, *tuple(_walk(start, end, order)))
    lower, upper = data['segment_length_bounds_mm'][p][0]
    first, last = max(1, math.ceil(lower / step - 1e-9)), math.floor(upper / step + 1e-9)
    stubs = []
    for endpoint, nozzle in zip(endpoints, context[:2]):
        d = nozzle['direction']
        a = d % 3
        left, right = (endpoint[a] + first, endpoint[a] + last) if d < 3 else (endpoint[a] - last, endpoint[a] - first)
        lo, hi = max(0, left), min(limits[a], right)
        if lo > hi:
            return
        stubs.append((a, lo, hi))
    for _ in range(attempts):
        shoulders = []
        for endpoint, (a, lo, hi) in zip(endpoints, stubs):
            point = list(endpoint)
            point[a] = _sample_level(data, context, p, a, lo, hi, rng)
            shoulders.append(tuple(point))
        u, v = shoulders
        order = rng.choice(orders)
        yield _compact((start, u, *_walk(u, v, order), end))
        axes = list(order)
        for a in axes:
            level = _sample_level(data, context, p, a, 0, limits[a], rng)
            x, y = list(u), list(v)
            x[a] = y[a] = level
            yield _compact((start, u, tuple(x), *_walk(x, y, order), v, end))
        middle = tuple(_sample_level(data, context, p, k, 0, limits[k], rng) for k in range(3))
        yield _compact((start, u, *_walk(u, middle, order), *_walk(middle, v, rng.choice(orders)), end))


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    n = len(data['pipes'])
    if not n:
        return [{'pipe_node_positions': []}]
    target = max(12, count) if n == 1 else max(24, min(100, count + 12))
    pools = []
    for p in range(n):
        context = _context(data, p)
        pool, seen = [], set()
        for route in _proposals(data, p, context, rng, 160 + 15 * target):
            if route in seen or len(route) < 2 or len(route) - 1 > data['max_segments'][p]:
                continue
            seen.add(route)
            issues, _, hulls = _analyze(data, p, route, context)
            if not issues:
                pool.append((route, hulls))
                if len(pool) >= target:
                    break
        if not pool:
            return []
        rng.shuffle(pool)
        pools.append(pool)
    order = sorted(range(n), key=lambda p: len(pools[p]))
    chosen = {}
    results = []
    remaining = max(20000, 1000 * count * n)

    def combine(level):
        nonlocal remaining
        if level == n:
            solution = {'pipe_node_positions': [[list(node) for node in chosen[p][0]] for p in range(n)]}
            if not check_solution(data, solution):
                results.append(solution)
            return
        p = order[level]
        for route, hulls in pools[p]:
            if remaining <= 0 or len(results) >= count:
                return
            remaining -= 1
            if any(not _clear(h, other, max(data['clearances_mm'][p], data['clearances_mm'][q]))
                   for q, (_, others) in chosen.items() for _, h in hulls for _, other in others):
                continue
            chosen[p] = (route, hulls)
            combine(level + 1)
            del chosen[p]

    combine(0)
    return results
