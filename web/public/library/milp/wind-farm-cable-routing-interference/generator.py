import math
import random
from collections import deque
from itertools import combinations
from pyscipopt import Model, quicksum


parameter_schema = {'num_sites': {'type': 'integer', 'default': 60, 'minimum': 24, 'maximum': 500}}
AREA_GRIDS = {'A': [6, 5], 'B': [12, 7], 'C': [9, 9]}
CERTIFICATE_SIZE = {10: 24, 20: 80, 40: 100, 60: 200}
# Each key replays a complete survey shuffle screened at all applicable certificate sizes.
RESERVE_KEYS = [32, 34, 35, 47, 56, 74, 112, 122, 135, 142, 165, 184, 209, 225, 226, 233,
                241, 304, 319, 322, 340, 352, 355, 367, 384, 409, 412, 414, 420, 431, 450, 482]

DATA_FIELDS = {
    'num_fixed_terminals': 'Number of substations in fixed_terminals.',
    'num_potential_terminals': 'Number of candidate turbine sites in potential_terminals.',
    'num_steiner_nodes': 'Number of optional cable-routing nodes in steiner_nodes.',
    'num_cable_edges': 'Number of available undirected connections in cable_edges.',
    'fixed_terminals': 'Ordered list of mandatory substation node IDs.',
    'potential_terminals': 'Ordered list of candidate turbine node IDs. Site indices are zero-based positions in this list.',
    'steiner_nodes': 'Ordered list of optional cable-routing node IDs.',
    'root': 'Fixed-terminal node ID at the origin of the directed cable tree.',
    'node_coordinates': 'String node ID mapped to [east, north] coordinates in meters.',
    'substation_coordinates': 'Substation [east, north] coordinates in meters, in fixed_terminals order.',
    'cable_edges': 'Lexicographically ordered undirected endpoint ID pairs [u, v], each stored once with u < v.',
    'cable_cost_per_km': 'Common cable investment rate in kEUR per kilometer.',
    'edge_costs': 'Cable investment in kEUR per undirected connection, in cable_edges order.',
    'turbine_costs': 'Turbine and foundation investment in kEUR, in potential_terminals order.',
    'annual_energy_yields': 'Interference-free production in MWh/year, in potential_terminals order.',
    'pairwise_interferences': 'Entry [i][j] is production lost at site j due to site i in MWh/year, in candidate order on both axes, with zero diagonal.',
    'site_distances': 'Entry [i][j] is Euclidean separation in meters, in candidate order on both axes.',
    'minimum_distance': 'Minimum permitted separation between installed turbines in meters.',
    'energy_quota': 'Minimum net farm production in MWh/year.',
    'area': 'Synthetic offshore survey area class A, B or C.',
    'available_positions': 'Full survey catalog of [east, north] in meters, in row-major cell order then row-major order within each cell.',
    'sample_indices': 'Zero-based available_positions indices in potential_terminals order.',
    'prevailing_bearing': 'Prevailing downwind bearing in degrees clockwise from north.',
    'wind_rose': 'Annual bins [downwind degrees clockwise from north, speed in m/s, fraction of year], ordered by bearing then speed.',
    'reference_count': 'Number of interference-free 15 MW turbines defining the energy quota.'
}

SOLUTION_FIELDS = {
    'build_turbine': 'Binary turbine installation indicators in potential_terminals order.',
    'select_cable_arc': 'Flat binary list in cable_edges order, with u to v first and v to u second for each stored [u, v].',
    'arc_flow': 'Flat list of connectivity flows in terminal-demand units, in select_cable_arc order.',
    'pair_activation': 'Dimensionless wake activations in [0,1] for candidate pairs i < j in lexicographic order.',
    'total_interference': 'Aggregate wake-loss allowance in MWh/year.'
}


def _survey(cols, rows):
    offsets = range(-150, 151, 60)
    return [[1800 * col + dx, 1800 * row + dy]
            for row in range(rows) for col in range(cols)
            for dy in offsets for dx in offsets]


def _connections(points):
    for u, v in combinations(range(len(points)), 2):
        distance = math.dist(points[u], points[v])
        if distance <= 3200:
            yield u, v, distance


def _arcs(edges):
    for u, v in edges:
        yield u, v
        yield v, u


def _bfs(neighbors, root):
    parents = {root: root}
    depths = {root: 0}
    queue = deque([root])
    while queue:
        u = queue.popleft()
        for v in sorted(neighbors[u]):
            if v not in parents:
                parents[v] = u
                depths[v] = depths[u] + 1
                queue.append(v)
    return parents, depths


def _power(speed):
    if speed < 3 or speed >= 25:
        return 0.0
    if speed >= 12:
        return 15.0
    return 15.0 * (speed ** 3 - 27) / (12 ** 3 - 27)


def _wind_rose(prevailing):
    bearings = [22.5 + 45 * k for k in range(8)]
    weights = [1 + 0.55 * math.cos(math.radians(b - prevailing)) for b in bearings]
    weight_sum = math.fsum(weights)
    return [[b, speed, w / weight_sum * share] for b, w in zip(bearings, weights)
            for speed, share in ((7, 0.3), (10, 0.5), (15, 0.2))]


def _climate(rose):
    sectors = []
    for first in range(0, len(rose), 3):
        angle = math.radians(rose[first][0])
        bins = [(speed, _power(speed), 8760 * fraction) for _, speed, fraction in rose[first:first + 3]]
        sectors.append((math.sin(angle), math.cos(angle), bins))
    gross = math.fsum(power * hours for _, _, bins in sectors for _, power, hours in bins)
    return gross, sectors


def _overlap(wake, offset):
    rotor = 120.0
    if offset >= wake + rotor:
        return 0.0
    if offset <= wake - rotor:
        return 1.0
    a = (offset ** 2 + rotor ** 2 - wake ** 2) / (2 * offset * rotor)
    b = (offset ** 2 + wake ** 2 - rotor ** 2) / (2 * offset * wake)
    radicand = (rotor + wake - offset) * (offset + rotor - wake) * (offset - rotor + wake) * (offset + rotor + wake)
    lens = (rotor ** 2 * math.acos(max(-1.0, min(1.0, a)))
            + wake ** 2 * math.acos(max(-1.0, min(1.0, b)))
            - 0.5 * math.sqrt(max(0.0, radicand)))
    return max(0.0, min(1.0, lens / (math.pi * rotor ** 2)))


def _wake_loss(source, target, sectors):
    east = target[0] - source[0]
    north = target[1] - source[1]
    loss = 0.0
    for sine, cosine, bins in sectors:
        downstream = east * sine + north * cosine
        if downstream <= 0:
            continue
        wake = 120 + 0.05 * downstream
        overlap = _overlap(wake, abs(east * cosine - north * sine))
        if overlap > 0:
            deficit = (1 - math.sqrt(0.2)) * (120 / wake) ** 2 * overlap
            loss += sum(hours * (power - _power(speed * (1 - deficit))) for speed, power, hours in bins)
    return loss


def _certificate(sample, catalog, station, t, gross, sectors):
    representatives = {}
    for k in sample:
        cell = k // 36
        old = representatives.get(cell)
        if old is None or math.dist(catalog[k], station) < math.dist(catalog[old], station):
            representatives[cell] = k
    ids = [representatives[cell] for cell in sorted(representatives)]
    points = [station] + [catalog[k] for k in ids]
    neighbors = [[] for _ in points]
    for u, v, _ in _connections(points):
        neighbors[u].append(v)
        neighbors[v].append(u)
    parents, _ = _bfs(neighbors, 0)
    order = [ids[v - 1] for v in parents if v != 0]
    if len(order) < t:
        return []
    # Every breadth-first prefix is connected. Distinct cells are at least 1500 m apart.
    goal = (135 * t + 99) // 100
    best = 0
    loss = 0.0
    for i, k in enumerate(order):
        p = catalog[k]
        loss += math.fsum(_wake_loss(p, catalog[j], sectors) + _wake_loss(catalog[j], p, sectors)
                          for j in order[:i])
        count = i + 1
        if loss <= (count - t) * gross:
            best = count
            if count >= goal:
                break
    return order[:best]


def _replay_shuffle(seed, size):
    order = list(range(size))
    random.Random(seed).shuffle(order)
    return order


def _draw_sites(seed, rng, catalog, station, n, t, gross, sectors):
    for _ in range(4):
        sample = rng.sample(range(len(catalog)), n)
        witness = _certificate(sample, catalog, station, t, gross, sectors)
        if witness:
            return sample, witness
    # The user seed selects an archived whole draw. Its shortest certified prefix
    # remains present for every eligible n. Opposite sector weights sum to 1/4,
    # so a pair's combined two-way loss is invariant to the prevailing bearing.
    key = RESERVE_KEYS[seed % len(RESERVE_KEYS)]
    order = _replay_shuffle(key, len(catalog))
    witness = _certificate(order[:CERTIFICATE_SIZE[t]], catalog, station, t, gross, sectors)
    return order[:n], witness


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_sites'])
    area = rng.choice(['A', 'B', 'C'])
    cols, rows = AREA_GRIDS[area]
    catalog = _survey(cols, rows)
    station = [math.fsum(p[axis] for p in catalog) / len(catalog) for axis in range(2)]
    counts = [10, 20]
    if area in ('B', 'C'):
        counts.append(40)
    if (area == 'B' and n >= 200) or (area == 'C' and n == 500):
        counts.append(60)
    if n < 100:
        counts = [t for t in counts if t == 10 or ((135 * t + 99) // 100 < n and 4 * t <= n)]
    t = rng.choice(counts)
    prevailing = rng.uniform(45, 90)
    rose = _wind_rose(prevailing)
    gross, sectors = _climate(rose)
    quota = t * gross
    sample, planting = _draw_sites(seed, rng, catalog, station, n, t, gross, sectors)
    chosen = set(planting)
    planted = [i for i, k in enumerate(sample) if k in chosen]
    sites = [catalog[k] for k in sample]
    nodes = [station] + sites
    edges = []
    costs = []
    for u, v, distance in _connections(nodes):
        edges.append([u, v])
        costs.append(504 * distance / 1000)
    turbine_costs = []
    for east, north in sites:
        x = (east + 180) / (1800 * (cols - 1) + 360)
        y = (north + 180) / (1800 * (rows - 1) + 360)
        water_depth = 22 + 12 * x + 4 * math.sin(2 * math.pi * y)
        turbine_costs.append(15000 + 230 * water_depth)
    losses = [[_wake_loss(p, q, sectors) if i != j else 0.0 for j, q in enumerate(sites)]
              for i, p in enumerate(sites)]
    distances = [[math.dist(p, q) for q in sites] for p in sites]
    final_loss = math.fsum(losses[i][j] + losses[j][i] for i, j in combinations(planted, 2))
    assert len(planted) >= t and len(planted) * gross - final_loss >= quota - 1e-7
    assert all(distances[i][j] >= 1200 for i, j in combinations(planted, 2))
    active = {i + 1 for i in planted} | {0}
    neighbors = {v: [] for v in active}
    for u, v in edges:
        if u in active and v in active:
            neighbors[u].append(v)
            neighbors[v].append(u)
    parents, _ = _bfs(neighbors, 0)
    assert len(parents) == len(active)
    witness = {f'y_{i}': int(i + 1 in active) for i in range(n)}
    for u, v in _arcs(edges):
        witness[f'x_{u}_{v}'] = int(v != 0 and parents.get(v) == u)
    return {
        'num_fixed_terminals': 1, 'num_potential_terminals': n, 'num_steiner_nodes': 0,
        'num_cable_edges': len(edges), 'fixed_terminals': [0], 'potential_terminals': list(range(1, n + 1)),
        'steiner_nodes': [], 'root': 0, 'node_coordinates': {str(v): p for v, p in enumerate(nodes)},
        'substation_coordinates': [station], 'cable_edges': edges, 'cable_cost_per_km': 504,
        'edge_costs': costs, 'turbine_costs': turbine_costs, 'annual_energy_yields': [gross] * n,
        'pairwise_interferences': losses, 'site_distances': distances, 'minimum_distance': 1200,
        'energy_quota': quota, 'area': area, 'available_positions': catalog, 'sample_indices': sample,
        'prevailing_bearing': prevailing, 'wind_rose': rose, 'reference_count': t, 'feasibility_witness': witness
    }


def build_model(data: dict) -> Model:
    model = Model('WindFarm')
    fixed = data['fixed_terminals']
    sites = data['potential_terminals']
    steiner = data['steiner_nodes']
    vertices = fixed + sites + steiner
    root = data['root']
    index = {v: i for i, v in enumerate(sites)}
    gross = data['annual_energy_yields']
    limit = len(fixed) + len(sites)
    size = len(vertices)
    y = [model.addVar(name=f'y_{i}', vtype='B', lb=0, ub=1) for i in range(len(sites))]
    depth = {v: model.addVar(name=f'depth_{v}', vtype='C', lb=0, ub=0 if v == root else size - 1) for v in vertices}
    loss = model.addVar(name='loss', vtype='C', lb=0, ub=sum(gross))
    model.addCons(quicksum(q * z for q, z in zip(gross, y)) - loss >= data['energy_quota'], name='quota')
    pair_losses = []
    wake = data['pairwise_interferences']
    for i, j in combinations(range(len(sites)), 2):
        m = model.addVar(name=f'm_{i}_{j}', vtype='C', lb=0, ub=1)
        model.addCons(m >= y[i] + y[j] - 1, name=f'activation_{i}_{j}')
        if data['site_distances'][i][j] < data['minimum_distance']:
            model.addCons(y[i] + y[j] <= 1, name=f'spacing_{i}_{j}')
        coefficient = wake[i][j] + wake[j][i]
        if coefficient > 0:
            pair_losses.append(coefficient * m)
    model.addCons(loss >= (quicksum(pair_losses) if pair_losses else 0), name='interference')
    incoming = {v: [] for v in vertices}
    inflow = {v: [] for v in vertices}
    outflow = {v: [] for v in vertices}
    investments = []
    arc_vars = []
    for e, edge in enumerate(data['cable_edges']):
        for u, v in (edge, edge[::-1]):
            suffix = f'{u}_{v}'
            x = model.addVar(name='x_' + suffix, vtype='B', lb=0, ub=1)
            f = model.addVar(name='f_' + suffix, vtype='C', lb=0, ub=limit)
            arc_vars.append((u, v, x))
            incoming[v].append(x)
            inflow[v].append(f)
            outflow[u].append(f)
            cost = data['edge_costs'][e]
            if v in index:
                cost = cost + data['turbine_costs'][index[v]]
                model.addCons(x <= y[index[v]], name='installation_' + suffix)
            investments.append(cost * x)
            model.addCons(f <= limit * x, name='capacity_' + suffix)
            model.addCons(depth[v] >= depth[u] + 1 - size * (1 - x), name='order_' + suffix)
    parent = {}
    for v in vertices:
        # Root depth is fixed to zero, including when an incidence list is empty.
        p = quicksum(incoming[v]) if incoming[v] else depth[root]
        net = quicksum(inflow[v]) - quicksum(outflow[v]) if inflow[v] else depth[root]
        if v == root:
            demand = 1 - len(fixed) - quicksum(y)
            parent[v] = 0
        elif v in index:
            demand = y[index[v]]
            parent[v] = demand
        elif v in fixed:
            demand = 1
            parent[v] = 1
        else:
            demand = 0
            parent[v] = p
        if v in steiner:
            model.addCons(p <= 1, name=f'parent_{v}')
        else:
            model.addCons(p == parent[v], name=f'parent_{v}')
        model.addCons(net == demand, name=f'balance_{v}')
    for u, v, x in arc_vars:
        if u != root:
            model.addCons(x <= parent[u], name=f'attachment_{u}_{v}')
    model.setObjective(quicksum(investments) if investments else 0.0, 'minimize')
    return model


def _solution_names(data):
    n = len(data['potential_terminals'])
    edges = data['cable_edges']
    return {
        'build_turbine': [f'y_{i}' for i in range(n)],
        'select_cable_arc': [f'x_{u}_{v}' for u, v in _arcs(edges)],
        'arc_flow': [f'f_{u}_{v}' for u, v in _arcs(edges)],
        'pair_activation': [f'm_{i}_{j}' for i, j in combinations(range(n), 2)]
    }


def solution_from_model(data, values) -> dict:
    solution = {}
    for field, names in _solution_names(data).items():
        if field in ('build_turbine', 'select_cable_arc'):
            solution[field] = [int(round(values[name])) for name in names]
        else:
            solution[field] = [float(values[name]) for name in names]
    solution['total_interference'] = float(values['loss'])
    return solution


def model_from_solution(data, solution) -> dict:
    values = {'loss': solution['total_interference']}
    for field, names in _solution_names(data).items():
        values.update(zip(names, solution[field]))
    vertices = data['fixed_terminals'] + data['potential_terminals'] + data['steiner_nodes']
    children = {v: [] for v in vertices}
    for (u, v), selected in zip(_arcs(data['cable_edges']), solution['select_cable_arc']):
        if selected > 0.5:
            children[u].append(v)
    _, depths = _bfs(children, data['root'])
    for v in vertices:
        values[f'depth_{v}'] = depths.get(v, 0)
    return values
