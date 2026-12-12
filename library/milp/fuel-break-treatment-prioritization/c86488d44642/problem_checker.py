import math
import random
import numpy as np

OBJECTIVE_SENSE = 'maximize'
EPS = 1e-8


def _number(value):
    return isinstance(value, (int, float, np.integer, np.floating, np.bool_)) and math.isfinite(value)


def _le(a, b):
    return a <= b or (math.isfinite(a) and math.isfinite(b) and a - b <= 1e-6 + 1e-6 * max(abs(a), abs(b)))


def _seq(value):
    return isinstance(value, (list, tuple)) or (isinstance(value, np.ndarray) and value.ndim > 0)


def _rows(data, key):
    value = data.get(key)
    return value if _seq(value) else ()


def _item(data, key, index):
    rows = _rows(data, key)
    return rows[index] if index < len(rows) else None


def _point(value):
    if _seq(value) and len(value) == 2 and all(_number(v) for v in value):
        return (float(value[0]), float(value[1]))
    return None


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on(p, a, b):
    return (min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS and
            min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS and
            abs(_cross(a, b, p)) <= EPS * math.dist(a, b))


def _hit(a, b, c, d):
    if _on(a, c, d) or _on(b, c, d) or _on(c, a, b) or _on(d, a, b):
        return True
    return _cross(a, b, c) * _cross(a, b, d) < 0 and _cross(c, d, a) * _cross(c, d, b) < 0


def _edges(ring):
    return list(zip(ring, ring[1:] + ring[:1]))


def _ring(raw):
    if not _seq(raw):
        return None
    ring = [_point(p) for p in raw]
    if any(p is None for p in ring):
        return None
    if len(ring) > 1 and ring[-1] == ring[0]:
        ring.pop()
    if len(ring) < 3 or len(set(ring)) != len(ring):
        return None
    edges = _edges(ring)
    if abs(math.fsum(_cross(ring[0], a, b) for a, b in edges)) <= EPS * EPS:
        return None
    for i, (a, b) in enumerate(edges):
        c = ring[(i + 2) % len(ring)]
        if _on(c, a, b) or _on(a, b, c):
            return None
        for k in range(i + 2, len(edges)):
            if i == 0 and k == len(edges) - 1:
                continue
            if _hit(a, b, *edges[k]):
                return None
    return ring


def _inside(p, edges):
    inside = False
    for a, b in edges:
        if _on(p, a, b):
            return True
        if (a[1] > p[1]) != (b[1] > p[1]):
            if p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
                inside = not inside
    return inside


def _segment(raw):
    if _seq(raw) and len(raw) == 2:
        a, b = _point(raw[0]), _point(raw[1])
        if a is not None and b is not None and a != b:
            return a, b
    return None


def _network(data):
    lines = [_segment(_item(data, 'fuel_break_segments', i)) for i in range(data['num_breaks'])]
    boxes = []
    for line in lines:
        if line is None:
            boxes.append([math.nan] * 4)
        else:
            a, b = line
            boxes.append([min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])])
    return lines, np.asarray(boxes, dtype=float).reshape((-1, 4)), all(line is not None for line in lines)


def _nearby(ring, network):
    lines, boxes, complete = network
    x, y = zip(*ring)
    mask = ((boxes[:, 0] <= max(x) + EPS) & (boxes[:, 1] >= min(x) - EPS) &
            (boxes[:, 2] <= max(y) + EPS) & (boxes[:, 3] >= min(y) - EPS))
    return [(lines[i][0], lines[i][1], int(i)) for i in np.flatnonzero(mask)]


def _levels(values):
    result = []
    for value in sorted(values):
        if not result or value - result[-1] > EPS:
            result.append(value)
    return result


def _height(a, b, x):
    if x == b[0]:
        return b[1]
    return a[1] + (b[1] - a[1]) * ((x - a[0]) / (b[0] - a[0]))


def _root(parents, i):
    while parents[i] != i:
        parents[i] = parents[parents[i]]
        i = parents[i]
    return i


def _cross_sections(lines, xmin, xmax):
    events = [xmin, xmax]
    for i, (a, b, tag) in enumerate(lines):
        events.extend(p[0] for p in (a, b) if xmin < p[0] < xmax)
        for k in range(i):
            c, d, other = lines[k]
            # Endpoint and collinear contacts already have an event column.
            ca, cb = _cross(c, d, a), _cross(c, d, b)
            if ca * cb < 0 and _cross(a, b, c) * _cross(a, b, d) < 0:
                x = a[0] + (b[0] - a[0]) * (ca / (ca - cb))
                if xmin < x < xmax:
                    events.append(x)
    return _levels(events)


def _slab(left, right, lines, cells, walls):
    mid = (left + right) / 2
    hits = []
    for a, b, tag in lines:
        if min(a[0], b[0]) < mid < max(a[0], b[0]):
            hits.append((_height(a, b, mid), _height(a, b, left), _height(a, b, right), tag))
    hits.sort()
    levels = []
    for y, yl, yr, tag in hits:
        if not levels or y - levels[-1][0] > EPS:
            levels.append((y, yl, yr, []))
        levels[-1][3].append(tag)
    below = -1
    inside = False
    starts, ends = [], []
    for k, (_, yl, yr, tags) in enumerate(levels):
        if tags.count(-1) % 2:
            inside = not inside
        above = -1
        if inside and k + 1 < len(levels):
            _, top_l, top_r, _ = levels[k + 1]
            above = len(cells)
            cells.append((left, right, yl, yr, top_l, top_r))
            starts.append((yl, top_l, above))
            ends.append((yr, top_r, above))
        if above >= 0 or below >= 0:
            walls.append((below, above, (left, yl), (right, yr), [t for t in tags if t >= 0]))
        below = above
    return starts, ends


def _join_column(x, west, east, verticals, parents, walls):
    stops = _levels(value for intervals in (west, east, verticals) for lo, hi, tag in intervals for value in (lo, hi))
    for lo, hi in zip(stops, stops[1:]):
        y = (lo + hi) / 2
        w = next((i for low, high, i in west if low < y < high), -1)
        e = next((i for low, high, i in east if low < y < high), -1)
        if w == -1 and e == -1:
            continue
        barriers = [i for low, high, i in verticals if low < y < high]
        if w >= 0 and e >= 0 and not barriers:
            parents[_root(parents, w)] = _root(parents, e)
        else:
            walls.append((w, e, (x, lo), (x, hi), barriers))


def _faces(ring, ignition, breaks):
    # Partition the footprint into vertical trapezoids, then join neighbors
    # across every open interval that has no physical break on it.
    lines = [(a, b, -1) for a, b in _edges(ring)] + breaks
    xs = _cross_sections(lines, min(p[0] for p in ring), max(p[0] for p in ring))
    cells, walls = [], []
    slabs = [_slab(l, r, lines, cells, walls) for l, r in zip(xs, xs[1:])]
    parents = list(range(len(cells)))
    for k, x in enumerate(xs):
        verticals = [(min(a[1], b[1]), max(a[1], b[1]), i) for a, b, i in breaks
                     if a[0] == b[0] and abs(a[0] - x) <= EPS]
        _join_column(x, slabs[k - 1][1] if k else [], slabs[k][0] if k < len(slabs) else [], verticals, parents, walls)
    roots = [_root(parents, i) for i in range(len(cells))]
    if len(set(roots)) <= 1:
        return []
    areas, enclosing = {}, set()
    x, y = ignition
    for root, (l, r, bl, br, tl, tr) in zip(roots, cells):
        areas[root] = areas.get(root, 0.0) + (r - l) * ((tl - bl) + (tr - br)) / 2
        if l - EPS <= x <= r + EPS:
            t = min(1.0, max(0.0, (x - l) / (r - l)))
            if bl + (br - bl) * t - EPS <= y <= tl + (tr - tl) * t + EPS:
                enclosing.add(root)
    if not enclosing:
        return None
    smallest = min(areas[i] for i in enclosing)
    faces = []
    for root in sorted(enclosing):
        if not math.isclose(areas[root], smallest, rel_tol=1e-12, abs_tol=EPS * EPS):
            continue
        edges, portions = [], {}
        for i, j, a, b, ids in walls:
            if ((i >= 0 and roots[i] == root) != (j >= 0 and roots[j] == root)):
                edges.append((a, b))
                for index in ids:
                    portions.setdefault(index, []).append((a, b))
        faces.append((edges, portions))
    return faces


def _covered(a, b, edges):
    length = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    intervals = []
    for c, d in edges:
        if max(abs(_cross(a, b, c)), abs(_cross(a, b, d))) > EPS * length:
            continue
        t = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
        s = (d[0] - a[0]) * ux + (d[1] - a[1]) * uy
        intervals.append((min(t, s), max(t, s)))
    end = 0.0
    for lo, hi in sorted(intervals):
        if lo > end + EPS:
            break
        end = max(end, hi)
        if end >= length - EPS:
            return True
    return False


def _same_face(raw, boundary):
    ring = _ring(raw)
    if ring is None:
        return False
    edges = _edges(ring)
    return all(_covered(a, b, edges) for a, b in boundary) and all(_covered(a, b, boundary) for a, b in edges)


def _grid_indices(v):
    nearest = round(v)
    if abs(v - nearest) <= 1e-11:
        return (nearest - 1, nearest)
    return (math.floor(v),)


def _peak(a, b, origin, step, h, phase_x, phase_y):
    p = [(a[d] - origin[d]) / step for d in range(2)]
    q = [(b[d] - origin[d]) / step for d in range(2)]
    if p[0] == q[0] or p[1] == q[1]:
        spans = [range(min(_grid_indices(min(u, v))), max(_grid_indices(max(u, v))) + 1) for u, v in zip(p, q)]
        col = max(math.sin(0.31 * c + phase_x) for c in spans[0])
        row = max(math.cos(0.23 * r + phase_y) for r in spans[1])
        return h * (1 + 0.15 * col + 0.15 * row)
    times = {0.0, 1.0}
    for u, v in zip(p, q):
        for line in range(math.ceil(min(u, v)), math.floor(max(u, v)) + 1):
            times.add((line - u) / (v - u))
    times = sorted(times)
    samples = times + [(u + v) / 2 for u, v in zip(times, times[1:])]
    peak = 0.0
    for t in samples:
        cols, rows = [_grid_indices(u + t * (v - u)) for u, v in zip(p, q)]
        for c in cols:
            for r in rows:
                peak = max(peak, h * (1 + 0.15 * math.sin(0.31 * c + phase_x) + 0.15 * math.cos(0.23 * r + phase_y)))
    return peak


def _required(data, j, portions):
    if not portions:
        return ()
    limit = data.get('escape_flame_length')
    if limit == 'INF' or limit == math.inf:
        return tuple(sorted(portions))
    raster = _item(data, 'flame_rasters', j)
    if not _number(limit) or not isinstance(raster, dict):
        return None
    origin = _point(raster.get('origin'))
    step, h, px, py = [raster.get(k) for k in ('cell_size', 'h', 'a', 'b')]
    if origin is None or not all(_number(v) for v in (step, h, px, py)) or step <= 0 or h < 0:
        return None
    for pieces in portions.values():
        for a, b in pieces:
            if not _le(_peak(a, b, origin, step, h, px, py), limit):
                return ()
    return tuple(sorted(portions))


def _facts(data, j, network):
    ring = _ring(_item(data, 'fire_footprints', j))
    ignition = _point(_item(data, 'ignition_points', j))
    if ring is None:
        return False, False, None, None
    edges = _edges(ring)
    point_ok = ignition is not None and _inside(ignition, edges)
    nearby = _nearby(ring, network)
    encounter = any(_inside(a, edges) or _inside(b, edges) or any(_hit(a, b, c, d) for c, d in edges) for a, b, i in nearby)
    if not point_ok or not network[2]:
        return point_ok, encounter, None, None
    faces = _faces(ring, ignition, nearby) if encounter else []
    if faces is None:
        return True, encounter, None, None
    if not faces:
        return True, encounter, [], ()
    face = faces[0]
    if len(faces) > 1:
        raw = _item(data, 'ignition_polygons', j)
        face = next((f for f in faces if _same_face(raw, f[0])), face)
    return True, encounter, face[0], _required(data, j, face[1])


def check_objects(data):
    issues = []
    network = _network(data)
    n, m = data['num_breaks'], data['num_fires']
    for i, line in enumerate(network[0]):
        if line is None:
            issues.append(f'Fuel break {i} must have two distinct finite endpoints defining its treatment segment.')
    for field, size in [('fuel_break_segments', n), ('fire_footprints', m), ('ignition_polygons', m), ('required_breaks', m)]:
        for i in range(size, len(_rows(data, field))):
            issues.append(f'{field}[{i}] has no corresponding declared entity.')
    for j in range(m):
        point_ok, encounter, boundary, required = _facts(data, j, network)
        if not point_ok:
            issues.append(f'Fire footprint {j} needs a simple polygon and a corresponding ignition point in it.')
        if not encounter:
            issues.append(f'Fire footprint {j} has no verifiable encounter with a candidate segment.')
        polygons = _rows(data, 'ignition_polygons')
        correct = False
        if j < len(polygons) and boundary is not None:
            correct = _same_face(polygons[j], boundary) if boundary else polygons[j] is None
        if not correct:
            issues.append(f'Ignition polygon {j} must match the smallest split piece enclosing ignition, or be null for an unsplit footprint.')
        raw = _item(data, 'required_breaks', j)
        if not (_seq(raw) and required is not None and len(raw) == len(required) and
                all(isinstance(i, (int, np.integer)) and not isinstance(i, bool) for i in raw) and set(raw) == set(required)):
            issues.append(f'Required breaks for fire {j} must contain exactly its distinct defining segments if suppression qualifies, and be empty otherwise.')
    return issues


def _bits(solution, key, size, issues):
    raw = _rows(solution, key) if isinstance(solution, dict) else ()
    if not isinstance(solution, dict) or not _seq(solution.get(key)) or len(raw) != size:
        issues.append(f'{key} must contain exactly {size} decisions.')
    bits = []
    for i, v in enumerate(raw[:size]):
        if _number(v):
            value = float(v)
            nearest = 0 if value < 0.5 else 1
            if abs(value - nearest) <= 1e-6 + 1e-6 * max(abs(value), nearest):
                bits.append(nearest)
                continue
        issues.append(f'{key}[{i}] must be a finite binary decision.')
        bits.append(None)
    return bits + [None] * (size - len(bits))


def check_solution(data, solution):
    issues = []
    x = _bits(solution, 'treated_breaks', data['num_breaks'], issues)
    y = _bits(solution, 'contained_fires', data['num_fires'], issues)
    costs = data['treatment_costs']
    spent = math.fsum(costs[i] for i, selected in enumerate(x) if selected == 1)
    if not _le(spent, data['budget']):
        issues.append(f'Selected treatments cost {spent:g}, exceeding the budget of {data["budget"]:g}.')
    network = _network(data) if 1 in y else None
    for j, claim in enumerate(y):
        if claim != 1:
            continue
        _, _, boundary, required = _facts(data, j, network)
        if boundary is None or required is None:
            issues.append(f'Fire {j} has insufficient geometry or flame data to establish containment.')
        elif not boundary:
            issues.append(f'Fire {j} claims containment although its footprint is unsplit.')
        elif not required:
            issues.append(f'Fire {j} fails the suppression condition on its ignition boundary.')
        else:
            missing = [i for i in required if x[i] != 1]
            if missing:
                issues.append(f'Fire {j} claims containment without treatment of defining segments {missing}.')
    return issues


def solution_objective(data, solution):
    return math.fsum(data['protected_values'][j] * solution['contained_fires'][j] for j in range(data['num_fires']))


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    n, m = data['num_breaks'], data['num_fires']
    costs, budget = data['treatment_costs'], data['budget']
    network = _network(data)
    feasible_bundles = []
    for j in range(m):
        required = _facts(data, j, network)[3]
        if required and _le(math.fsum(costs[i] for i in required), budget):
            feasible_bundles.append((j, required))
    affordable = [i for i in range(n) if _le(costs[i], budget)]
    results, seen = [], set()
    for attempt in range(max(16, 6 * count)):
        x, y = bytearray(n), bytearray(m)
        if attempt or count == 1:
            if feasible_bundles and rng.random() < 0.65:
                _, initial = rng.choice(feasible_bundles)
                for i in initial:
                    x[i] = 1
            spent = math.fsum(costs[i] for i in affordable if x[i])
            rng.shuffle(affordable)
            density = rng.random()
            for i in affordable:
                if not x[i] and rng.random() < density and _le(spent + costs[i], budget):
                    x[i] = 1
                    spent += costs[i]
            if not _le(math.fsum(costs[i] for i in affordable if x[i]), budget):
                continue
            claim_rate = rng.choice([1.0, rng.random()])
            for j, required in feasible_bundles:
                if all(x[i] for i in required) and rng.random() < claim_rate:
                    y[j] = 1
        key = (bytes(x), bytes(y))
        if key not in seen:
            seen.add(key)
            results.append({'treated_breaks': list(x), 'contained_fires': list(y)})
        if len(results) == count or not affordable:
            break
    return results
