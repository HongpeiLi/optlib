import math
import random
from pyscipopt import Model, quicksum


parameter_schema = {'num_vertices': {'type': 'integer', 'default': 80, 'minimum': 16, 'maximum': 640, 'role': 'size', 'description': 'Number of cities in the complete graph.'}}
DATA_FIELDS = {
    'num_vertices': 'Number of input cities, with vertex IDs from 1 through num_vertices.',
    'num_terminals': 'Number of distinct cities required in the tree.',
    'terminals': 'Unordered list of required city IDs.',
    'edges': 'Available undirected city pairs [i, j], with i < j, in lexicographic order.',
    'edge_weights': 'edge_weights[e] is the distance in whole kilometers for edges[e].',
    'cities': 'cities[v-1] records the regional center label, latitude in degrees north and longitude in degrees east of city v.'
}
SOLUTION_FIELDS = {'selected_edges': 'Binary list aligned with edges. A 1 selects the undirected edge for the tree whose vertices are its endpoints and the terminals.'}
CENTERS = (
    ('London', 51, -1), ('Paris', 49, 2), ('Berlin', 52, 13), ('Rome', 42, 12),
    ('Cairo', 30, 31), ('Nairobi', -1, 37), ('Johannesburg', -26, 28), ('Delhi', 29, 77),
    ('Bangkok', 14, 101), ('Beijing', 40, 116), ('Tokyo', 36, 140), ('Sydney', -34, 151),
    ('Washington', 39, -77), ('Mexico City', 19, -99), ('Bogota', 5, -74), ('Brasilia', -16, -48)
)
EARTH_KM = 6371


def _distance(lat1, lon1, lat2, lon2):
    half_lat = math.radians(lat2 - lat1) / 2
    half_lon = math.radians(lon2 - lon1) / 2
    h = math.sin(half_lat) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(half_lon) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(min(1.0, max(0.0, h))))


def _regional_weights(n, k):
    # Each distribution has 840 integer units. Integer CDF scores preserve exact ties.
    terminal = [231] * 2 + [27] * 14
    distances = [[_distance(*a[1:], *b[1:]) for b in CENTERS] for a in CENTERS]
    targets = [(1135, 5), (4457, 25), (7821, 50), (11142, 75), (16294, 95)]
    denominator = (840 * n) ** 2
    best_score = None
    best_weights = None
    for tenths in (2, 3, 4, 5):
        optional = [21 * tenths] * 4 + [7 * (10 - tenths)] * 12
        mass = [k * a + (n - k) * b for a, b in zip(terminal, optional)]
        score = 0
        for km, percent in targets:
            cdf_mass = sum(mass[i] * mass[j] for i, row in enumerate(distances) for j, d in enumerate(row) if d <= km)
            score += (100 * cdf_mass - percent * denominator) ** 2
        if best_score is None or score < best_score:
            best_score = score
            best_weights = optional
    return terminal, best_weights


def _city(rng, weights):
    region = rng.choices(range(len(CENTERS)), weights=weights, k=1)[0]
    label, lat_deg, lon_deg = CENTERS[region]
    lat = math.radians(lat_deg)
    bearing = rng.random() * math.tau
    radius = 400 if region < 2 else 1400
    # Spherical cap area is proportional to 1 - cos(angular distance).
    cos_delta = 1 - rng.random() * (1 - math.cos(radius / EARTH_KM))
    sin_delta = math.sqrt((1 - cos_delta) * (1 + cos_delta))
    sin_lat = math.sin(lat) * cos_delta + math.cos(lat) * sin_delta * math.cos(bearing)
    new_lat = math.asin(min(1.0, max(-1.0, sin_lat)))
    delta_lon = math.atan2(math.sin(bearing) * sin_delta * math.cos(lat), cos_delta - math.sin(lat) * math.sin(new_lat))
    return {'center': label, 'latitude': math.degrees(new_lat), 'longitude': (lon_deg + math.degrees(delta_lon) + 180) % 360 - 180}


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_vertices'])
    k = (100 * n + 231) // 462
    terminals = list(range(1, k + 1))
    edges = [[i, j] for i in range(1, n + 1) for j in range(i + 1, n + 1)]
    data = {'num_vertices': n, 'num_terminals': k, 'terminals': terminals, 'edges': edges}
    star = [int(i == 1 and j <= k) for i, j in edges]
    data['feasibility_witness'] = model_from_solution(data, {'selected_edges': star})
    terminal_weights, optional_weights = _regional_weights(n, k)
    cities = [_city(rng, terminal_weights if v <= k else optional_weights) for v in range(1, n + 1)]
    weights = []
    for i, j in edges:
        a, b = cities[i - 1], cities[j - 1]
        km = _distance(a['latitude'], a['longitude'], b['latitude'], b['longitude'])
        weights.append(max(1, math.floor(km + 0.5)))
    data['cities'] = cities
    data['edge_weights'] = weights
    return data


def _arcs(edges, root):
    for e, (i, j) in enumerate(edges):
        if j != root:
            yield e, i, j
        if i != root:
            yield e, j, i


def build_model(data: dict) -> Model:
    model = Model('SteinerTree')
    n = data['num_vertices']
    terminals = set(data['terminals'])
    root = min(terminals)
    parents = [[] for _ in range(n + 1)]
    inflow = [[] for _ in range(n + 1)]
    outflow = [[] for _ in range(n + 1)]
    costs = []
    for e, i, j in _arcs(data['edges'], root):
        x = model.addVar(name=f'x_{i}_{j}', vtype='B', lb=0, ub=1)
        f = model.addVar(name=f'f_{i}_{j}', vtype='C', lb=0, ub=n - 1)
        model.addCons(f <= (n - 1) * x, name=f'capacity_{i}_{j}')
        parents[j].append(x)
        inflow[j].append(f)
        outflow[i].append(f)
        costs.append(data['edge_weights'][e] * x)
    for v in range(1, n + 1):
        if v == root:
            continue
        y = model.addVar(name=f'y_{v}', vtype='B', lb=int(v in terminals), ub=1)
        incoming_parents = quicksum(parents[v]) if parents[v] else 0
        incoming_flow = quicksum(inflow[v]) if inflow[v] else 0
        outgoing_flow = quicksum(outflow[v]) if outflow[v] else 0
        model.addCons(y == incoming_parents, name=f'parent_{v}')
        model.addCons(y == incoming_flow - outgoing_flow, name=f'balance_{v}')
    model.setObjective(quicksum(costs), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    edges = data['edges']
    selected = [0.0] * len(edges)
    for e, i, j in _arcs(edges, min(data['terminals'])):
        selected[e] += values[f'x_{i}_{j}']
    return {'selected_edges': [int(round(value)) for value in selected]}


def model_from_solution(data, solution) -> dict:
    n = data['num_vertices']
    edges = data['edges']
    root = min(data['terminals'])
    selected = solution['selected_edges']
    if len(selected) != len(edges) or any(bit not in (0, 1) for bit in selected):
        raise ValueError('Expected one binary decision per undirected edge.')
    neighbors = [[] for _ in range(n + 1)]
    for (i, j), bit in zip(edges, selected):
        if bit:
            neighbors[i].append(j)
            neighbors[j].append(i)
    parent = [0] * (n + 1)
    parent[root] = root
    order = [root]
    for i in order:
        for j in neighbors[i]:
            if parent[j] == 0:
                parent[j] = i
                order.append(j)
    if sum(selected) != len(order) - 1 or any(parent[v] == 0 for v in data['terminals']):
        raise ValueError('Selected edges must form a tree containing all terminals.')
    size = [1] * (n + 1)
    for j in reversed(order[1:]):
        size[parent[j]] += size[j]
    values = {f'y_{v}': int(parent[v] != 0) for v in range(1, n + 1) if v != root}
    for _, i, j in _arcs(edges, root):
        used = parent[j] == i
        values[f'x_{i}_{j}'] = int(used)
        values[f'f_{i}_{j}'] = size[j] if used else 0
    return values
