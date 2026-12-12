import random
from pyscipopt import Model, quicksum


parameter_schema = [
    {'name': 'num_vertices', 'type': 'integer', 'default': 40, 'minimum': 1, 'maximum': 320, 'role': 'size', 'description': 'Number of vertices and available color labels.'},
    {'name': 'p', 'type': 'number', 'default': 0.5, 'minimum': 0.1, 'maximum': 0.9, 'role': 'difficulty', 'description': 'Independent edge inclusion probability for each unordered vertex pair.'}
]

DATA_FIELDS = {
    'num_vertices': 'Number of vertices, including isolated vertices, with identifiers from 1 through num_vertices.',
    'edges': 'Lexicographically ordered list of undirected edges [u, v], each appearing once with 1 <= u < v <= num_vertices.'
}

SOLUTION_FIELDS = {
    'color_assignment': 'Binary array in vertex-then-label order. Entry [v-1][c-1] is 1 exactly when vertex v receives label c, with both identifiers starting at 1.'
}


def model_from_solution(data, solution) -> dict:
    indices = range(data['num_vertices'])
    assignment = solution['color_assignment']
    values = {f'x_{v+1}_{c+1}': int(assignment[v][c]) for v in indices for c in indices}
    for c in indices:
        values[f'w_{c+1}'] = max(int(assignment[v][c]) for v in indices)
    return values


def solution_from_model(data, values) -> dict:
    indices = range(data['num_vertices'])
    return {'color_assignment': [[int(values[f'x_{v+1}_{c+1}'] > 0.5) for c in indices] for v in indices]}


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['num_vertices'])
    p = float(profile['p'])
    rng = random.Random(seed)
    data = {'num_vertices': n, 'edges': []}
    assignment = [[int(v == c) for c in range(n)] for v in range(n)]
    data['feasibility_witness'] = model_from_solution(data, {'color_assignment': assignment})
    for u in range(1, n):
        for v in range(u + 1, n + 1):
            if rng.random() < p:
                data['edges'].append([u, v])
    return data


def _clique_count(neighbors, adjacency):
    cliques = []
    for u in neighbors:
        for clique in cliques:
            if all(member in adjacency[u] for member in clique):
                clique.append(u)
                break
        else:
            cliques.append([u])
    return len(cliques)


def build_model(data: dict) -> Model:
    indices = range(data['num_vertices'])
    adjacency = [set() for v in indices]
    for u, v in data['edges']:
        adjacency[u-1].add(v-1)
        adjacency[v-1].add(u-1)

    model = Model('coloring')
    x = [[model.addVar(name=f'x_{v+1}_{c+1}', vtype='B', lb=0, ub=1) for c in indices] for v in indices]
    w = [model.addVar(name=f'w_{c+1}', vtype='B', lb=0, ub=1) for c in indices]
    for v in indices:
        model.addCons(quicksum(x[v]) == 1, name=f'assign_{v+1}')
        neighbors = sorted(adjacency[v])
        if neighbors:
            q = _clique_count(neighbors, adjacency)
            for c in indices:
                total = quicksum(x[u][c] for u in neighbors)
                model.addCons(total + q * x[v][c] <= q * w[c], name=f'conflict_{v+1}_{c+1}')
        else:
            for c in indices:
                model.addCons(x[v][c] <= w[c], name=f'isolated_{v+1}_{c+1}')
    for c in indices:
        model.addCons(w[c] <= quicksum(x[v][c] for v in indices), name=f'usage_{c+1}')
    model.setObjective(quicksum(w), 'minimize')
    return model
