import math
import random
from itertools import accumulate
from pyscipopt import Model, quicksum


parameter_schema = {
    'num_nodes': {'type': 'integer', 'minimum': 4, 'maximum': 200, 'default': 25},
    'hub_fraction': {'type': 'number', 'minimum': 0.05, 'maximum': 1.0, 'default': 0.2},
    'passenger_network': {'type': 'boolean', 'default': False},
}

DATA_FIELDS = {
    'num_nodes': 'Number of traffic nodes and candidate hubs, with node IDs 1 through n.',
    'num_hubs': 'Required number of open hubs.',
    'node_coordinates': 'Entry i-1 is the [x, y] location of node i in metres.',
    'distances': 'Entry [u-1][v-1] is the base distance from node u to node v in kilometres.',
    'flows': 'Entry [i-1][j-1] is daily traffic from i to j in mail pieces or passenger trips, including within-node traffic.',
    'collection_rate': 'Cost per traffic unit per kilometre from an origin to its assigned hub.',
    'transfer_rate': 'Cost per traffic unit per kilometre between the assigned hubs.',
    'distribution_rate': 'Cost per traffic unit per kilometre from the assigned hub to a destination.',
    'region_centres': 'Entry r-1 is the [x, y] centre of town r in metres.',
    'node_regions': 'Entry i-1 is the one-based town ID of node i.',
    'activity': 'Entry i-1 is the dimensionless receiving activity of node i.',
    'dispatches': 'Daily groups in draw order, each [origin ID, destination ID, group size] with size in mail pieces or round-trip passengers.',
    'passenger_network': 'True identifies passenger traffic and false identifies postal traffic.',
}

SOLUTION_FIELDS = {
    'open_hub': 'Entry k-1 is 1 if node k is an open hub and 0 otherwise.',
    'assigned_hub': 'Entry i-1 is the one-based hub ID handling all incoming and outgoing traffic of node i.',
}


def _x_name(i, k):
    return f'x_{i+1}_{k+1}'


def model_from_solution(data, solution) -> dict:
    nodes = range(data['num_nodes'])
    assigned = solution['assigned_hub']
    if any(solution['open_hub'][i] != int(assigned[i] == i + 1) for i in nodes):
        raise ValueError('Open hubs must coincide with self-assigned nodes.')
    return {_x_name(i, k): int(assigned[i] == k + 1) for i in nodes for k in nodes}


def solution_from_model(data, values) -> dict:
    nodes = range(data['num_nodes'])
    return {
        'open_hub': [int(values[_x_name(k, k)] > 0.5) for k in nodes],
        'assigned_hub': [next(k + 1 for k in nodes if values[_x_name(i, k)] > 0.5) for i in nodes],
    }


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_nodes'])
    p = math.ceil(n * profile['hub_fraction'])
    passenger = profile['passenger_network']
    nodes = range(n)
    hubs = rng.sample(range(1, n + 1), p)
    opened = [int(i + 1 in hubs) for i in nodes]
    assigned = [i + 1 if opened[i] else rng.choice(hubs) for i in nodes]

    towns = math.ceil(math.sqrt(n))
    centres = [[rng.uniform(15000, 85000) for axis in range(2)] for r in range(towns)]
    regions = [1 + i % towns for i in nodes]
    coordinates = [[rng.uniform(c - 15000, c + 15000) for c in centres[r - 1]] for r in regions]
    activity = [rng.randint(2, 8) for i in nodes]
    distances = [[math.dist(a, b) / 1000 for b in coordinates] for a in coordinates]

    flows = [[0] * n for i in nodes]
    dispatches = []
    for i in nodes:
        destinations = [j for j in nodes if not passenger or j != i]
        weights = [activity[j] / (1 + distances[i][j] / 40) for j in destinations]
        cumulative = list(accumulate(weights))
        for j in rng.choices(destinations, cum_weights=cumulative, k=n * activity[i]):
            size = rng.randint(1, 20)
            dispatches.append([i + 1, j + 1, size])
            flows[i][j] += size
            if passenger:
                flows[j][i] += size

    data = {
        'num_nodes': n, 'num_hubs': p, 'node_coordinates': coordinates,
        'distances': distances, 'flows': flows, 'region_centres': centres,
        'node_regions': regions, 'activity': activity, 'dispatches': dispatches,
        'passenger_network': passenger, 'collection_rate': 1 if passenger else 2,
        'distribution_rate': 1 if passenger else 3,
        'transfer_rate': rng.choice([0.2, 0.4, 0.6, 0.8, 1.0]) if passenger else 0.75,
    }
    data['feasibility_witness'] = model_from_solution(data, {'open_hub': opened, 'assigned_hub': assigned})
    return data


def build_model(data: dict) -> Model:
    model = Model('phub')
    nodes = range(data['num_nodes'])
    d = data['distances']
    w = data['flows']
    outgoing = [sum(row) for row in w]
    incoming = [sum(w[j][i] for j in nodes) for i in nodes]
    row_max = [max(row) for row in d]
    diameter = max(row_max)
    limit = [volume * diameter for volume in outgoing]

    x = [[model.addVar(name=_x_name(i, k), vtype='B', lb=0, ub=1) for k in nodes] for i in nodes]
    b = [[model.addVar(name=f'b_{k+1}_{j+1}', vtype='C', lb=0, ub=row_max[k]) for j in nodes] for k in nodes]
    t = [model.addVar(name=f't_{i+1}', vtype='C', lb=0, ub=limit[i]) for i in nodes]

    model.addCons(quicksum(x[k][k] for k in nodes) == data['num_hubs'], name='count')
    for i in nodes:
        model.addCons(quicksum(x[i]) == 1, name=f'assign_{i+1}')
        for k in nodes:
            if i != k:
                model.addCons(x[i][k] <= x[k][k], name=f'link_{i+1}_{k+1}')

    for k in nodes:
        for j in nodes:
            distance = quicksum(d[k][m] * x[j][m] for m in nodes)
            model.addCons(b[k][j] == distance, name=f'distance_{k+1}_{j+1}')

    for i in nodes:
        for k in nodes:
            flow_distance = quicksum(w[i][j] * b[k][j] for j in nodes)
            allowance = limit[i] * (1 - x[i][k])
            model.addCons(t[i] >= flow_distance - allowance, name=f'lower_{i+1}_{k+1}')
            model.addCons(t[i] <= flow_distance + allowance, name=f'upper_{i+1}_{k+1}')

    end_leg_cost = quicksum(
        (data['collection_rate'] * outgoing[i] * d[i][k]
         + data['distribution_rate'] * incoming[i] * d[k][i]) * x[i][k]
        for i in nodes for k in nodes
    )
    model.setObjective(end_leg_cost + data['transfer_rate'] * quicksum(t), 'minimize')
    return model
