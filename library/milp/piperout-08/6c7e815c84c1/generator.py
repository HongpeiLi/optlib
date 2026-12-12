import random
import pyscipopt


parameter_schema = [{'name': 'equipment_count', 'type': 'integer', 'default': 17, 'minimum': 5, 'maximum': 136, 'role': 'size', 'description': 'Number of fixed equipment pieces, including the rack.'}]

DATA_FIELDS = {
    'container_dimensions_mm': 'Routing cuboid dimensions in millimeters, ordered x, y, z, with origin at zero.',
    'grid_step_mm': 'Placement-grid spacing in millimeters per coordinate unit on every axis.',
    'equipment': 'By equipment ID, type, min_mm and dimensions_mm describe a fixed equipment cuboid in x, y, z order.',
    'nozzles': 'By nozzle ID, equipment_id identifies the owner, center_mm is the x, y, z attachment center, and direction codes 0 through 5 denote +x, +y, +z, -x, -y, -z.',
    'pipes': 'By active pipe ID, the ordered pair of start and end nozzle IDs for this sequential stage.',
    'fixed_pipe_segments': 'By fixed segment, owner is its pipe start nozzle ID, and min_mm and dimensions_mm describe its square-section cuboid in x, y, z order.',
    'pipe_diameters_mm': 'External diameter and square cross-section side length in millimeters by active pipe.',
    'length_costs_per_m': 'Construction charge in dollars per meter by active pipe.',
    'bend_costs': 'Construction charge in dollars per actual bend by active pipe.',
    'max_segments': 'Maximum number of positive-length segments, including both nozzle segments, by active pipe.',
    'clearances_mm': 'Required separation from equipment and foreign pipe segments in millimeters by active pipe.',
    'segment_length_bounds_mm': 'By active pipe and role (0 nozzle, 1 interior), inclusive minimum and maximum segment lengths in millimeters.',
    'thermal_expansion_in_per_ft': 'Thermal expansion in inches per foot of nozzle separation by active pipe.',
    'elastic_modulus_psi': 'Material modulus of elasticity in pounds per square inch by active pipe.',
    'allowable_stress_psi': 'Allowable expansion stress range in pounds per square inch by active pipe.',
    'support_zones': 'By zone ID, min_mm and dimensions_mm describe a closed support cuboid in x, y, z order.',
    'support_costs': 'Support charge in dollars per bend by zone ID and then active pipe ID.'
}

SOLUTION_FIELDS = {'pipe_node_positions': 'By active pipe, ordered integer x, y, z grid coordinates of its start nozzle, actual bends and end nozzle.'}


def _box(low, size):
    return {'min_mm': low, 'dimensions_mm': size}


def _segment_box(start, end, diameter):
    pad = [diameter / 2 if start[a] == end[a] else 0 for a in range(3)]
    return _box([min(start[a], end[a]) - pad[a] for a in range(3)],
                [abs(end[a] - start[a]) + 2 * pad[a] for a in range(3)])


def _upper(box):
    return [v + w for v, w in zip(box['min_mm'], box['dimensions_mm'])]


def _sides(low, high, box, gap, scale=1):
    # A nonpositive residual certifies separation on that side.
    return ([scale * (high[a] - box['min_mm'][a]) + gap for a in range(3)]
            + [scale * (v - low[a]) + gap for a, v in enumerate(_upper(box))])


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    count = int(profile['equipment_count'])
    step = 200
    gap = rng.choice([11600, 12000, 12400])
    west, east = 3000, 3000 + gap
    types = ['principal vessel', 'principal vessel', 'source', 'sink', 'pipe rack']
    west_bank = [True, False, False, True, False]
    links = [[2, 0], [0, 1], [1, 3]]
    kinds = ['heat exchanger', 'process auxiliary', 'process auxiliary', 'process auxiliary'] + ['pump group'] * 4 + ['heat exchanger'] * 4
    counts = [2, 2, 2, 1, 2, 2, 2, 1, 3, 2, 3, 2]
    for e in range(5, count):
        t = (e - 5) % 12
        vessel = (e - 5) % 2
        types.append(kinds[t])
        west_bank.append(vessel == 1)
        links.extend([[vessel, e] for _ in range(counts[t])])
    first = [c for c, pair in enumerate(links) if c != 1 and 0 in pair]
    last = [c for c, pair in enumerate(links) if c != 1 and 1 in pair]
    lane_order = first[::-1] + [1] + last
    lane = [0] * len(links)
    for j, c in enumerate(lane_order):
        lane[c] = 1400 + 1000 * j
    width = 2800 + 1000 * (len(links) - 1)
    container = [east + 3000, width, 17000]
    lanes = [[] for _ in types]
    nozzles, diameters, tariffs, estimates = [], [], [], []
    for c, pair in enumerate(links):
        height = step * rng.randint(8, 12)
        rise = step * rng.randint(4, 6)
        diameter = rng.choice([100, 200, 300])
        rate = [25, 150, 400][diameter // 100 - 1]
        diameters.append(diameter)
        tariffs.append(rate)
        estimates.append(rate * (gap + rise) / 1000)
        for j, e in enumerate(pair):
            lanes[e].append(lane[c])
            center = [west if west_bank[e] else east, lane[c], height + j * rise]
            nozzles.append({'equipment_id': e, 'center_mm': center, 'direction': 0 if west_bank[e] else 3})
    equipment = []
    for e, kind in enumerate(types):
        if e == 4:
            box = _box([west, 1000, 15000], [gap, width - 2000, 1000])
        else:
            bottom, top = min(lanes[e]) - 400, max(lanes[e]) + 400
            box = _box([west - 2000 if west_bank[e] else east, bottom, 0], [2000, top - bottom, 4000])
        box['type'] = kind
        equipment.append(box)
    order = sorted(range(len(links)), key=lambda c: (-estimates[c], 2 * c))
    stage = rng.randrange(len(order))
    active = order[stage]
    fixed = []
    for j, c in enumerate(order):
        start, end = [nozzles[2 * c + k]['center_mm'] for k in range(2)]
        advance = 4000 if start[0] < end[0] else -4000
        left = [start[0] + advance, start[1], start[2]]
        right = [end[0] - advance, end[1], end[2]]
        if j <= stage:
            peak = start[2] + step * rng.randint(50, 55)
            route = [start, left, [left[0], left[1], peak], [right[0], right[1], peak], right, end]
            if j == stage:
                planted = [[v // step for v in node] for node in route]
                continue
            segments = zip(route, route[1:])
        else:
            segments = [[start, left], [right, end]]
        for v, w in segments:
            box = _segment_box(v, w, diameters[c])
            box['owner'] = 2 * c
            fixed.append(box)
    zones = [_box([plane - 1000, 1000, 0], [2000, width - 2000, 15000]) for plane in [west + 4000, east - 4000]]
    zones.extend([_box([0, 0, 0], [container[0], width, 1000]), _box([west, 1000, 12000], [gap, width - 2000, 400])])
    diameter, rate = diameters[active], tariffs[active]
    data = {'container_dimensions_mm': container, 'grid_step_mm': step, 'equipment': equipment, 'nozzles': nozzles,
            'pipes': [[2 * active, 2 * active + 1]], 'fixed_pipe_segments': fixed, 'pipe_diameters_mm': [diameter],
            'length_costs_per_m': [rate], 'bend_costs': [2 * rate], 'max_segments': [10], 'clearances_mm': [75],
            'segment_length_bounds_mm': [[[2 * diameter, 6000], [2 * diameter, 16000]]],
            'thermal_expansion_in_per_ft': [0.078], 'elastic_modulus_psi': [29000000], 'allowable_stress_psi': [21625],
            'support_zones': zones, 'support_costs': [[10 * rate], [10 * rate], [0], [0]]}
    data['feasibility_witness'] = model_from_solution(data, {'pipe_node_positions': [planted]})
    return data


def _name(family, *indices):
    # A sequential stage has one active pipe, indexed by zero.
    return family + '_0_' + '_'.join(str(i) for i in indices)


def _obstacles(data):
    owner = data['pipes'][0][0]
    return data['equipment'] + [box for box in data['fixed_pipe_segments'] if box['owner'] != owner]


def _limits(data, i):
    step = data['grid_step_mm']
    bounds = data['segment_length_bounds_mm'][0]
    upper = bounds[0][1] if i in (1, data['max_segments'][0]) else max(b[1] for b in bounds)
    return [int(min(v, upper) // step) for v in data['container_dimensions_mm']]


def build_model(data: dict) -> pyscipopt.Model:
    m = pyscipopt.Model('piperouting')
    q = pyscipopt.quicksum
    def var(family, indices, kind, low, high):
        return m.addVar(name=_name(family, *indices), vtype=kind, lb=low, ub=high)
    def row(family, indices, condition):
        m.addCons(condition, name=_name(family, *indices))
    axes, directions = range(3), range(6)
    step = data['grid_step_mm']
    feet = step / 304.8
    diameter = data['pipe_diameters_mm'][0]
    half = diameter / 2
    n = data['max_segments'][0]
    extent = [v // step for v in data['container_dimensions_mm']]
    start, end = [data['nozzles'][v] for v in data['pipes'][0]]
    x = []
    for j in range(n + 1):
        endpoint = start if j == 0 else end if j == n else None
        coords = []
        for a in axes:
            low, high = 0, extent[a]
            if endpoint is not None:
                low = high = endpoint['center_mm'][a] / step
            coords.append(var('x', [j, a], 'I', low, high))
        x.append(coords)
    direction, travel, active = [None], [None], [None]
    moments = [[] for _ in axes]
    for i in range(1, n + 1):
        ds, us = [], []
        limits = _limits(data, i)
        for d in directions:
            a = d % 3
            ds.append(var('dir', [i, d], 'B', 0, 1))
            us.append(var('u', [i, d], 'C', 0, limits[a]))
            hs = [var('h', [i, d, k], 'B', 0, 1) for k in range(1, limits[a] + 1)]
            row('choice', [i, d], ds[d] == (q(hs) if hs else 0))
            row('travel', [i, d], us[d] == (q(k * h for k, h in enumerate(hs, 1)) if hs else 0))
            moments[a].extend((feet * k) ** 3 * h for k, h in enumerate(hs, 1))
        direction.append(ds)
        travel.append(us)
        active.append(q(ds))
        row('activation', [i], active[i] <= (1 if i == 1 else active[i - 1]))
        for a in axes:
            row('balance', [i, a], x[i][a] - x[i - 1][a] == us[a] - us[a + 3])
    active.append(0)
    row('attachment_start', [1], direction[1][start['direction']] == 1)
    roles = data['segment_length_bounds_mm'][0]
    cube_bound = n * (feet * max(max(_limits(data, i)) for i in range(1, n + 1))) ** 3
    cubes, stress_factors = [], []
    for a in axes:
        cube = var('cube', [a], 'C', 0, cube_bound)
        terms = [term for b in axes if b != a for term in moments[b]]
        row('flexibility', [a], cube == (q(terms) if terms else 0))
        cubes.append(cube)
        delta = abs(end['center_mm'][a] - start['center_mm'][a]) / 304.8 * data['thermal_expansion_in_per_ft'][0]
        stress_factors.append(delta * data['elastic_modulus_psi'][0] * (diameter / 25.4) * feet / (48 * data['allowable_stress_psi'][0]))
    obstacles = _obstacles(data)
    zones = data['support_zones']
    costs = [c[0] for c in data['support_costs']]
    gap = data['clearances_mm'][0]
    floor = [-half] * 3
    hull_ceiling = [v * step + half for v in extent]
    base_ceiling = [v * step - half for v in extent]
    sep_bounds = [_sides(floor, hull_ceiling, box, gap) for box in obstacles]
    outside_bounds = [_sides(floor, base_ceiling, box, 1, 2) for box in zones]
    charges = []
    for i in range(1, n + 1):
        ds, us = direction[i], travel[i]
        last = active[i] - active[i + 1]
        row('attachment_end', [i], ds[(end['direction'] + 3) % 6] >= last)
        nozzle = active[i] if i == 1 else last
        interior = active[i] - nozzle
        distance = step * q(us)
        row('length_lower', [i], distance >= roles[0][0] * nozzle + roles[1][0] * interior)
        row('length_upper', [i], distance <= roles[0][1] * nozzle + roles[1][1] * interior)
        charges.append(data['length_costs_per_m'][0] / 1000 * distance)
        low, high = [], []
        for a in axes:
            axial = ds[a] + ds[a + 3]
            if i < n:
                row('turn', [i, a], axial + direction[i + 1][a] + direction[i + 1][a + 3] <= 1)
            lateral = q(us[d] for d in directions if d % 3 != a)
            row('stress', [i, a], cubes[a] >= stress_factors[a] * lateral)
            pad = half * (1 - axial)
            low.append(step * (x[i - 1][a] - us[a + 3]) - pad)
            high.append(step * (x[i - 1][a] + us[a]) + pad)
        for o, box in enumerate(obstacles):
            flags = [var('sep', [i, o, d], 'B', 0, 1) for d in directions]
            required = active[i]
            if i == 1 and o == start['equipment_id']:
                required = 0
            elif o == end['equipment_id']:
                required = active[i] - last
            row('clearance', [i, o], q(flags) == required)
            for d, residual in enumerate(_sides(low, high, box, gap)):
                row('separation', [i, o, d], residual <= max(0, sep_bounds[o][d]) * (1 - flags[d]))
        if i == n:
            continue
        selected = [var('zone', [i, z], 'B', 0, 1) for z in range(len(zones))]
        row('support', [i], q(selected) == active[i + 1])
        paid = [s for z, s in enumerate(selected) if costs[z] > 0]
        paid_flag = q(paid) if paid else 0
        base = [step * x[i][a] - half for a in axes]
        charges.append(data['bend_costs'][0] * active[i + 1])
        for z, box in enumerate(zones):
            upper = _upper(box)
            s = selected[z]
            charges.append(costs[z] * s)
            for a, lower in enumerate(box['min_mm']):
                row('contain_lower', [i, z, a], base[a] >= lower - max(0, lower - floor[a]) * (1 - s))
                row('contain_upper', [i, z, a], base[a] <= upper[a] + max(0, base_ceiling[a] - upper[a]) * (1 - s))
            if costs[z] == 0:
                flags = [var('outside', [i, z, d], 'B', 0, 1) for d in directions]
                row('free', [i, z], q(flags) == paid_flag)
                for d, residual in enumerate(_sides(base, base, box, 1, 2)):
                    row('exclude', [i, z, d], residual <= max(0, outside_bounds[z][d]) * (1 - flags[d]))
    m.setObjective(q(charges), 'minimize')
    return m


def solution_from_model(data, values) -> dict:
    route = []
    for j in range(data['max_segments'][0] + 1):
        node = [int(round(values[_name('x', j, a)])) for a in range(3)]
        if route and node == route[-1]:
            break
        route.append(node)
    return {'pipe_node_positions': [route]}


def model_from_solution(data, solution) -> dict:
    route = list(solution['pipe_node_positions'][0])
    while len(route) > 1 and route[-1] == route[-2]:
        route.pop()
    used = len(route) - 1
    n = data['max_segments'][0]
    nodes = route + [route[-1]] * (n - used)
    step = data['grid_step_mm']
    diameter = data['pipe_diameters_mm'][0]
    gap = data['clearances_mm'][0]
    start, end = [data['nozzles'][v] for v in data['pipes'][0]]
    obstacles = _obstacles(data)
    zones = data['support_zones']
    costs = [row[0] for row in data['support_costs']]
    values = {}
    moments = [0.0] * 3
    for j, node in enumerate(nodes):
        for a, value in enumerate(node):
            values[_name('x', j, a)] = value
    for i in range(1, n + 1):
        prev, curr = nodes[i - 1], nodes[i]
        limits = _limits(data, i)
        for d in range(6):
            a = d % 3
            steps = max(0, (curr[a] - prev[a]) * (1 if d < 3 else -1))
            values[_name('dir', i, d)] = int(steps > 0)
            values[_name('u', i, d)] = steps
            moments[a] += (steps * (step / 304.8)) ** 3
            for k in range(1, limits[a] + 1):
                values[_name('h', i, d, k)] = int(steps == k)
        point = [v * step for v in curr]
        hull = _segment_box([v * step for v in prev], point, diameter)
        upper = _upper(hull)
        for o, box in enumerate(obstacles):
            exempt = (i == 1 and o == start['equipment_id']) or (i == used and o == end['equipment_id'])
            side = -1
            if i <= used and not exempt:
                sides = _sides(hull['min_mm'], upper, box, gap)
                side = next((d for d, v in enumerate(sides) if v <= 0), -1)
            for d in range(6):
                values[_name('sep', i, o, d)] = int(d == side)
        if i == n:
            continue
        base = [v - diameter / 2 for v in point]
        containing = []
        if i < used:
            for z, box in enumerate(zones):
                if all(v <= b <= w for v, b, w in zip(box['min_mm'], base, _upper(box))):
                    containing.append(z)
        chosen = min(containing, key=lambda z: (costs[z], z)) if containing else -1
        for z, box in enumerate(zones):
            values[_name('zone', i, z)] = int(z == chosen)
            if costs[z] == 0:
                side = -1
                if chosen >= 0 and costs[chosen] > 0:
                    sides = _sides(base, base, box, 1, 2)
                    side = next((d for d, v in enumerate(sides) if v <= 0), -1)
                for d in range(6):
                    values[_name('outside', i, z, d)] = int(d == side)
    for a in range(3):
        values[_name('cube', a)] = sum(moments[b] for b in range(3) if b != a)
    return values
