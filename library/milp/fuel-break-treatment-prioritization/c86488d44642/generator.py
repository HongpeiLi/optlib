import bisect
import itertools
import math
import random
import pyscipopt


DATA_FIELDS = {
    'num_breaks': 'Number of candidate treatment segments, indexed by i.',
    'fuel_break_segments': 'Segment i has two endpoints [x,y] in local projected meters.',
    'treatment_costs': 'Length of segment i in kilometers, in segment order.',
    'budget': 'Maximum total length of treated segments in kilometers.',
    'num_fires': 'Number of retained fires, indexed by j in simulation order.',
    'fire_footprints': 'Footprint of fire j as a counterclockwise ring of [x,y] vertices in meters, implicitly closed.',
    'ignition_points': 'Ignition of fire j as [x,y] in the footprint coordinate system, in meters.',
    'ignition_polygons': 'Split piece containing ignition j, in footprint ring format, or null for an unsplit fire.',
    'boundary_breaks': 'Sorted distinct segment indices defining the ignition polygon of fire j, empty for an unsplit fire.',
    'boundary_break_counts': 'Number of defining segments for fire j before testing flame lengths.',
    'flame_rasters': 'Raster for fire j with origin [x,y] and cell_size in meters, severity h in feet and phases a,b in radians. Cell (column c,row r) has h*(1+0.15*sin(0.31*c+a)+0.15*cos(0.23*r+b)) feet.',
    'max_flame_lengths': 'Maximum flame length in feet along each defining segment portion for fire j, in boundary_breaks[j] order.',
    'escape_flame_length': 'Inclusive suppression threshold in feet, or the string INF for unlimited flame length.',
    'required_breaks': 'Sorted segment indices required for a containment claim by fire j, empty when ineligible.',
    'wui_area_raster': 'WUI grid with southwest origin [x,y] and cell_size in meters, nrows and ncols. South-to-north rows list nonzero runs [first_column,past_last_column,hectares_per_cell] from west to east.',
    'protection_metric': 'Scenario measure AFB for footprint hectares or AWB for WUI hectares protected.',
    'protected_values': 'Protected hectares of the selected measure for each fire j outside its ignition polygon, zero if ineligible.'
}

SOLUTION_FIELDS = {
    'treated_breaks': 'Binary treatment decisions in candidate segment order.',
    'contained_fires': 'Binary containment claims in retained fire order.'
}


def _mesh(rng, n, length):
    q = (math.isqrt(1 + 2*n) - 1) // 2
    axes = [[0.0] + list(itertools.accumulate(rng.uniform(0.7, 1.3) for _ in range(q))) for _ in range(2)]
    factor = n * length / ((q+1) * sum(axis[-1] for axis in axes))
    axes = [[v * factor for v in axis] for axis in axes]
    base = 2*q*(q+1)
    split = set(rng.sample(range(base), n-base))
    segments, groups, internal = [], [], []
    for a in range(2):
        b = 1-a
        for k, fixed in enumerate(axes[a]):
            for t in range(q):
                edge = len(groups)
                lo, hi = axes[b][t:t+2]
                stops = [lo, hi]
                if edge in split:
                    stops.insert(1, lo + rng.uniform(0.35, 0.65)*(hi-lo))
                ids = []
                for start, end in zip(stops, stops[1:]):
                    p, s = [fixed, fixed], [fixed, fixed]
                    p[b], s[b] = start, end
                    ids.append(len(segments))
                    segments.append([p, s])
                groups.append(ids)
                if 0 < k < q:
                    internal.append([a, k, t])
    return axes, segments, groups, internal


def _centers(lo, hi, step):
    return [math.ceil(lo/step - 0.5), math.floor(hi/step - 0.5) + 1]


def _wui(axes, centers, length):
    nx, ny = [math.ceil(axis[-1]/30) for axis in axes]
    rows = []
    for r in range(ny):
        y = 30*(r+0.5)
        intervals = []
        for x0, y0 in centers:
            for radius, fraction in [[0.4*length, 0.8], [1.2*length, 0.25]]:
                radicand = radius**2 - (y-y0)**2
                if radicand < 0:
                    continue
                dx = math.sqrt(radicand)
                lo, hi = _centers(x0-dx, x0+dx, 30)
                lo, hi = max(0, lo), min(nx, hi)
                if lo < hi:
                    intervals.append([lo, hi, fraction*0.09])
        ends = sorted({x for interval in intervals for x in interval[:2]})
        runs = []
        for lo, hi in zip(ends, ends[1:]):
            value = max((v for left, right, v in intervals if left <= lo < right), default=0.0)
            if value:
                if runs and runs[-1][1] == lo and runs[-1][2] == value:
                    runs[-1][1] = hi
                else:
                    runs.append([lo, hi, value])
        rows.append(runs)
    return {'origin': [0, 0], 'cell_size': 30, 'nrows': ny, 'ncols': nx, 'rows': rows}


def _wui_sum(poly, raster):
    step = raster['cell_size']
    first, stop = _centers(min(p[1] for p in poly), max(p[1] for p in poly), step)
    edges = list(zip(poly, poly[1:] + poly[:1]))
    total = 0.0
    for r in range(max(0, first), min(raster['nrows'], stop)):
        runs = raster['rows'][r]
        if not runs:
            continue
        y = step*(r+0.5)
        hits = []
        for (x0, y0), (x1, y1) in edges:
            if min(y0,y1) <= y <= max(y0,y1):
                if y0 == y1:
                    hits.extend([x0, x1])
                else:
                    hits.append(x0 + (x1-x0)*((y-y0)/(y1-y0)))
        if hits:
            left, right = _centers(min(hits), max(hits), step)
            total += sum(max(0, min(right, hi)-max(left, lo))*v for lo, hi, v in runs)
    return total


def _clip(poly, axis, bound, sign):
    result = []
    prev = poly[-1]
    for cur in poly:
        u, v = sign*(prev[axis]-bound), sign*(cur[axis]-bound)
        if (u < 0 < v) or (v < 0 < u):
            point = [bound, bound]
            other = 1-axis
            point[other] = prev[other] + (cur[other]-prev[other])*(u/(u-v))
            result.append(point)
        if v >= 0:
            result.append(cur)
        prev = cur
    return result


def _box_clip(poly, box):
    for a in range(2):
        for bound, sign in zip(box[a], [1, -1]):
            if not poly:
                return []
            poly = _clip(poly, a, bound, sign)
    return poly


def _area(poly):
    x, y = poly[0]
    return 0.5*abs(sum((p[0]-x)*(s[1]-y) - (s[0]-x)*(p[1]-y) for p, s in zip(poly[1:], poly[2:])))


def _event(rng, mode, axes, internal, cumulative, circle, length):
    q = len(axes[0])-1
    if mode == 'miss':
        cell = [rng.randrange(q), rng.randrange(q)]
    else:
        a, k, t = internal[bisect.bisect_right(cumulative, rng.random()*cumulative[-1], hi=len(internal)-1)]
        b = 1-a
        side = rng.randrange(2)
        cell = [0, 0]
        cell[a], cell[b] = k-1+side, t
    box = [axis[i:i+2] for axis, i in zip(axes, cell)]
    width = [hi-lo for lo, hi in box]
    center = [(hi+lo)/2 for lo, hi in box]
    minor = 0.2*length / math.sqrt(1-rng.random()*(1-(0.2/2.5)**2))
    major = minor*rng.uniform(1, 2.5)
    angle = rng.random()*math.tau
    co, si = math.cos(angle), math.sin(angle)
    offsets = [[major*u*co-minor*v*si, major*u*si+minor*v*co] for u, v in circle]
    if mode == 'cross':
        center[a] = axes[a][k] + (2*side-1)*rng.uniform(0.02, 0.09)*min(minor, width[a])
    else:
        scale = min([1.0] + [0.22*width[d]/max(abs(p[d]) for p in offsets) for d in range(2)])
        offsets = [[scale*x, scale*y] for x, y in offsets]
        if mode == 'touch':
            tip = max(offsets, key=lambda p: (1-2*side)*p[a])
            center[a] = axes[a][k]-tip[a]
            center[b] -= tip[b]
    poly = [[center[0]+x, center[1]+y] for x, y in offsets]
    if mode == 'touch':
        poly[offsets.index(tip)][a] = axes[a][k]
    if mode == 'cross':
        poly = _box_clip(poly, [[0, axis[-1]] for axis in axes])
    bounds = [[min(p[d] for p in poly), max(p[d] for p in poly)] for d in range(2)]
    # The convex footprint encounters the grid iff it reaches a side of its ignition face.
    if all(lo < low and high < hi for (lo, hi), (low, high) in zip(box, bounds)):
        return None
    split = any(low < lo or high > hi for (lo, hi), (low, high) in zip(box, bounds))
    return [poly, center, cell, _area(poly), split]


def _flame_max(raster, a, fixed, lo, hi):
    # Closed cells on either side of a raster grid line both touch that line.
    step = raster['cell_size']
    origin = raster['origin']
    low, high = [fixed, fixed], [fixed, fixed]
    low[1-a], high[1-a] = lo, hi
    spans = [range(math.ceil((low[d]-origin[d])/step)-1, math.floor((high[d]-origin[d])/step)+1) for d in range(2)]
    col = max(math.sin(0.31*c+raster['a']) for c in spans[0])
    row = max(math.cos(0.23*r+raster['b']) for r in spans[1])
    return raster['h']*(1+0.15*col+0.15*row)


def _boundary(piece, cell, axes, groups, segments, raster):
    q = len(axes[0])-1
    portions = []
    for a in range(2):
        b = 1-a
        for k in [cell[a], cell[a]+1]:
            fixed = axes[a][k]
            span = [p[b] for p in piece if p[a] == fixed]
            if len(span) < 2:
                continue
            lower, upper = min(span), max(span)
            edge = a*q*(q+1) + k*q + cell[b]
            for i in groups[edge]:
                start, end = segments[i]
                lo, hi = max(lower, start[b]), min(upper, end[b])
                if lo < hi:
                    portions.append([i, _flame_max(raster, a, fixed, lo, hi)])
    portions.sort()
    return [[v[0] for v in portions], [v[1] for v in portions]]


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['break_count'])
    count = int(profile['encounter_count'])
    level = int(profile['budget_level'])
    threshold = [2, 4, 8, 'INF'][int(profile['threshold_case'])]
    exclude = bool(profile['exclude_large'])
    awb = bool(profile['use_wui'])
    length = 1000*5021/2341
    axes, segments, groups, internal = _mesh(rng, n, length)
    costs = [math.dist(p, s)/1000 for p, s in segments]
    w, h = [axis[-1] for axis in axes]
    centers = [[0.08*w, rng.uniform(0.35,0.65)*h], [0.92*w, rng.uniform(0.35,0.65)*h], [rng.uniform(0.35,0.65)*w, 0.08*h], [rng.uniform(0.35,0.65)*w, 0.92*h]]
    wui = _wui(axes, centers, length)
    weights = []
    for a, k, t in internal:
        midpoint = [0.0, 0.0]
        midpoint[a] = axes[a][k]
        midpoint[1-a] = sum(axes[1-a][t:t+2])/2
        distance = min(math.dist(midpoint, center) for center in centers)
        weights.append(1+2*math.exp(-distance/length))
    cumulative = list(itertools.accumulate(weights))
    circle = [[math.cos(math.tau*i/24), math.sin(math.tau*i/24)] for i in range(24)]
    crossings = round(0.88*count)
    modes = ['cross']*crossings + ['touch']*(count-crossings) + ['miss']*round(count*205748/53906)
    rng.shuffle(modes)
    events = []
    for mode in modes:
        event = _event(rng, mode, axes, internal, cumulative, circle, length)
        if event is not None:
            event.append({'origin': [0, 0], 'cell_size': 270, 'h': rng.uniform(0.5,7.5), 'a': rng.random()*math.tau, 'b': rng.random()*math.tau})
            events.append(event)
    removed = set(sorted(range(len(events)), key=lambda j: -events[j][3])[:count//5]) if exclude else set()
    data = {'num_breaks': n, 'fuel_break_segments': segments, 'treatment_costs': costs, 'budget': sum(costs)*(level/10), 'num_fires': len(events)-len(removed), 'escape_flame_length': threshold, 'wui_area_raster': wui, 'protection_metric': 'AWB' if awb else 'AFB'}
    for key in ['fire_footprints', 'ignition_points', 'ignition_polygons', 'boundary_breaks', 'boundary_break_counts', 'flame_rasters', 'max_flame_lengths', 'required_breaks', 'protected_values']:
        data[key] = []
    for j, (poly, point, cell, area, split, raster) in enumerate(events):
        if j in removed:
            continue
        piece, ids, maxima = None, [], []
        if split:
            box = [axis[i:i+2] for axis, i in zip(axes, cell)]
            piece = _box_clip(poly, box)
            ids, maxima = _boundary(piece, cell, axes, groups, segments, raster)
        required = ids.copy() if ids and (threshold == 'INF' or max(maxima) <= threshold) else []
        value = 0.0
        if required:
            if awb:
                value = max(0.0, _wui_sum(poly, wui)-_wui_sum(piece, wui))
            else:
                value = (area-_area(piece))/10000
        data['fire_footprints'].append(poly)
        data['ignition_points'].append(point)
        data['ignition_polygons'].append(piece)
        data['boundary_breaks'].append(ids)
        data['boundary_break_counts'].append(len(ids))
        data['flame_rasters'].append(raster)
        data['max_flame_lengths'].append(maxima)
        data['required_breaks'].append(required)
        data['protected_values'].append(value)
    data['feasibility_witness'] = model_from_solution(data, {'treated_breaks': [0]*n, 'contained_fires': [0]*data['num_fires']})
    return data


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('FuelBreaks')
    x = [model.addVar(name=f'x_{i}', vtype='B', lb=0, ub=1) for i in range(data['num_breaks'])]
    y = [model.addVar(name=f'y_{j}', vtype='B', lb=0, ub=int(bool(ids))) for j, ids in enumerate(data['required_breaks'])]
    costs = [c*v for c, v in zip(data['treatment_costs'], x)]
    if costs:
        model.addCons(pyscipopt.quicksum(costs) <= data['budget'], name='budget')
    for j, ids in enumerate(data['required_breaks']):
        terms = [x[i] for i in ids]
        if terms:
            model.addCons(data['boundary_break_counts'][j]*y[j] <= pyscipopt.quicksum(terms), name=f'contain_{j}')
    model.setObjective(pyscipopt.quicksum(v*z for v, z in zip(data['protected_values'], y)), 'maximize')
    return model


def solution_from_model(data, values) -> dict:
    return {'treated_breaks': [int(values[f'x_{i}'] > 0.5) for i in range(data['num_breaks'])], 'contained_fires': [int(values[f'y_{j}'] > 0.5) for j in range(data['num_fires'])]}


def model_from_solution(data, solution) -> dict:
    result = {f'x_{i}': solution['treated_breaks'][i] for i in range(data['num_breaks'])}
    result.update({f'y_{j}': solution['contained_fires'][j] for j in range(data['num_fires'])})
    return result
