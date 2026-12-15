import random
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'num_vertices', 'type': 'integer', 'default': 40, 'minimum': 7, 'maximum': 320, 'role': 'size', 'description': 'Number of vertices in the complete graph.'},
    {'name': 'num_parts', 'type': 'integer', 'default': 3, 'minimum': 2, 'maximum': 6, 'role': 'difficulty', 'description': 'Number of available part labels.'},
]

DATA_FIELDS = {
    'num_vertices': 'Number n of vertices, numbered 1 through n.',
    'num_parts': 'Number k of available part labels, numbered 1 through k.',
    'edges': 'Lexicographically ordered list of all undirected edges, each stored once as [i, j] with i < j, including edges of weight zero.',
    'edge_weights': 'Entry e is the weight of edges[e], in objective units incurred when its endpoints share a label.',
}

SOLUTION_FIELDS = {
    'vertex_assignment': 'Binary array ordered by vertex then label. Entry [i-1][p-1] equals 1 exactly when vertex i belongs to label p.',
}


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['num_vertices'])
    k = int(profile['num_parts'])
    rng = random.Random(seed)
    witness = {f'x_{i}_{p}': int(p == 1)
               for i in range(1, n + 1) for p in range(1, k + 1)}
    edges = [[i, j] for i in range(1, n + 1) for j in range(i + 1, n + 1)]
    weights = []
    for digit in f'{seed + 1:010d}':
        first = rng.randrange(10)
        weights.extend([first, (first + int(digit)) % 10])
    weights.extend(rng.randrange(10) for _ in range(len(edges) - len(weights)))
    return {'num_vertices': n, 'num_parts': k, 'edges': edges,
            'edge_weights': weights, 'feasibility_witness': witness}


def build_model(data: dict) -> Model:
    model = Model('minimum_k_partition')
    labels = range(1, data['num_parts'] + 1)
    x = []
    for i in range(1, data['num_vertices'] + 1):
        row = [model.addVar(name=f'x_{i}_{p}', vtype='B', lb=0, ub=1) for p in labels]
        x.append(row)
        model.addCons(quicksum(row) == 1, name=f'assign_{i}')
    objective = quicksum(
        weight * x[i - 1][p - 1] * x[j - 1][p - 1]
        for (i, j), weight in zip(data['edges'], data['edge_weights'])
        if weight != 0
        for p in labels
    )
    set_nonlinear_objective(model, objective, 'minimize')
    return model


def solution_from_model(data: dict, values: dict) -> dict:
    return {'vertex_assignment': [
        [int(round(values[f'x_{i}_{p}'])) for p in range(1, data['num_parts'] + 1)]
        for i in range(1, data['num_vertices'] + 1)
    ]}


def model_from_solution(data: dict, solution: dict) -> dict:
    assignment = solution['vertex_assignment']
    return {f'x_{i}_{p}': assignment[i - 1][p - 1]
            for i in range(1, data['num_vertices'] + 1)
            for p in range(1, data['num_parts'] + 1)}
