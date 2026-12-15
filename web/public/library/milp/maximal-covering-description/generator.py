import heapq
import math
import random
import pyscipopt


parameter_schema = [
    {'name': 'num_customers', 'type': 'integer', 'default': 225, 'minimum': 8, 'maximum': 1800, 'role': 'size'},
    {'name': 'coverage_distance', 'type': 'number', 'default': 10, 'minimum': 0, 'maximum': 16, 'role': 'difficulty'},
    {'name': 'facility_share', 'type': 'number', 'default': 0.1455, 'minimum': 0, 'maximum': 1, 'role': 'difficulty'}
]

DATA_FIELDS = {
    'num_customers': 'Number of inhabited districts, indexed by customer i in row-major order from zero.',
    'num_sites': 'Number of candidate facility sites, with site j at district j.',
    'customer_demands': 'customer_demands[i] is the population of district i in people.',
    'distances': 'distances[i][j] is the shortest road distance from customer i to site j in distance units.',
    'coverage_distance': 'Inclusive service distance shared by all districts, in road-distance units.',
    'facility_limit': 'Maximum number of facilities that may open, in facilities.',
    'coordinates': 'coordinates[i] gives the east and north coordinates of district i in distance units.',
    'roads': 'Each [u, v, length] is an undirected road between districts u and v, with u < v and length in distance units.',
    'housing': 'housing[i] is the dimensionless residential density factor of district i.'
}

SOLUTION_FIELDS = {
    'open_sites': 'open_sites[j] is 1 if a facility opens at site j and 0 otherwise.',
    'covered_customers': 'covered_customers[i] is 1 if any open site is within the inclusive service distance of customer i and 0 otherwise.'
}


def _axis(count):
    positions = [0.0]
    for k in range(count - 1):
        spacing = 5.2 + 1.6 * abs(2 * (k + 0.5) / (count - 1) - 1)
        positions.append(positions[-1] + spacing)
    return positions


def _road_network(points, columns, rng):
    n = len(points)
    roads = []
    adjacency = [[] for _ in points]
    for i in range(n):
        right = i % columns < columns - 1 and i + 1 < n
        edges = []
        if right:
            edges.append([i, i + 1])
        if i + columns < n:
            edges.append([i, i + columns])
        if right and i + columns + 1 < n:
            if rng.randrange(2) == 0:
                edges.append([i, i + columns + 1])
            else:
                edges.append([i + 1, i + columns])
        for u, v in edges:
            dx = points[u][0] - points[v][0]
            dy = points[u][1] - points[v][1]
            squared = dx * dx + dy * dy
            length = 1 + math.isqrt(squared - 1)
            roads.append([u, v, length / 100])
            adjacency[u].append([v, length])
            adjacency[v].append([u, length])
    return roads, adjacency


def _distance_row(adjacency, source):
    best = [math.inf] * len(adjacency)
    best[source] = 0
    queue = [(0, source)]
    while queue:
        distance, u = heapq.heappop(queue)
        if distance != best[u]:
            continue
        for v, length in adjacency[u]:
            candidate = distance + length
            if candidate < best[v]:
                best[v] = candidate
                heapq.heappush(queue, (candidate, v))
    return [distance / 100 for distance in best]


def _populations(points, housing):
    n = len(points)
    east_sum = sum(x for x, y in points)
    north_sum = sum(y for x, y in points)
    # The common centroid denominator cancels in the normalized radii.
    squared = [(n * x - east_sum) ** 2 + (n * y - north_sum) ** 2 for x, y in points]
    largest = max(squared)
    weights = [housing[i] * (2 - math.sqrt(squared[i] / largest)) for i in range(n)]
    reserved = min(range(n), key=lambda i: (weights[i], i))
    recipients = [i for i in range(n) if i != reserved]
    total = (1280 * n + 55) // 110
    extra = total - 2 * n
    weight_sum = math.fsum(weights[i] for i in recipients)
    demands = [2] * n
    remainders = [0.0] * n
    for i in recipients:
        quota = extra * weights[i] / weight_sum
        whole = math.floor(quota)
        demands[i] += whole
        remainders[i] = quota - whole
    recipients.sort(key=lambda i: (-remainders[i], i))
    for i in recipients[:total - sum(demands)]:
        demands[i] += 1
    return demands


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_customers'])
    radius = float(profile['coverage_distance'])
    limit = math.floor(n * float(profile['facility_share']) + 0.5)
    columns = math.isqrt(n - 1) + 1
    east = _axis(columns)
    north = _axis((n + columns - 1) // columns)
    points = []
    for i in range(n):
        x = east[i % columns] + rng.uniform(-0.65, 0.65)
        y = north[i // columns] + rng.uniform(-0.65, 0.65)
        points.append([round(100 * x), round(100 * y)])
    roads, adjacency = _road_network(points, columns, rng)
    housing = [rng.randint(4, 14) for _ in range(n)]
    witness = {f'x_{j}': 0 for j in range(n)}
    witness.update({f'y_{i}': 0 for i in range(n)})
    return {
        'num_customers': n,
        'num_sites': n,
        'customer_demands': _populations(points, housing),
        'distances': [_distance_row(adjacency, i) for i in range(n)],
        'coverage_distance': radius,
        'facility_limit': limit,
        'coordinates': [[x / 100, y / 100] for x, y in points],
        'roads': roads,
        'housing': housing,
        'feasibility_witness': witness
    }


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('maximal_covering_location')
    x = [model.addVar(name=f'x_{j}', vtype='B', lb=0, ub=1) for j in range(data['num_sites'])]
    y = [model.addVar(name=f'y_{i}', vtype='B', lb=0, ub=1) for i in range(data['num_customers'])]
    if x:
        model.addCons(pyscipopt.quicksum(x) <= data['facility_limit'], name='budget')
    for i, row in enumerate(data['distances']):
        eligible = [j for j, distance in enumerate(row) if distance <= data['coverage_distance']]
        terms = [x[j] for j in eligible]
        upper = pyscipopt.quicksum(terms) if terms else 0
        model.addCons(y[i] <= upper, name=f'cover_{i}')
        for j in eligible:
            model.addCons(y[i] >= x[j], name=f'recognition_{i}_{j}')
    model.setObjective(pyscipopt.quicksum(demand * y[i] for i, demand in enumerate(data['customer_demands'])), 'maximize')
    return model


def solution_from_model(data, values) -> dict:
    return {
        'open_sites': [int(round(values[f'x_{j}'])) for j in range(data['num_sites'])],
        'covered_customers': [int(round(values[f'y_{i}'])) for i in range(data['num_customers'])]
    }


def model_from_solution(data, solution) -> dict:
    values = {f'x_{j}': solution['open_sites'][j] for j in range(data['num_sites'])}
    values.update({f'y_{i}': solution['covered_customers'][i] for i in range(data['num_customers'])})
    return values
