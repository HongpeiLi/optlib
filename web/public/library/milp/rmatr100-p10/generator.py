import random
from pyscipopt import Model, quicksum


parameter_schema = [
    {'name': 'n', 'type': 'integer', 'default': 100, 'minimum': 10, 'maximum': 800, 'role': 'size', 'description': 'Number of sites and number of unit-demand clients.'},
    {'name': 'open_percent', 'type': 'integer', 'default': 10, 'minimum': 1, 'maximum': 40, 'role': 'difficulty', 'description': 'Percentage of sites to open, rounding the site count upward.'}
]

DATA_FIELDS = {
    'n': 'Number of candidate sites and number of unit-demand clients, each indexed from 0 through n-1.',
    'p': 'Required number of open candidate sites, in sites.',
    'costs': 'costs[i][j] is the service cost in cost units for site i to serve the unit demand of client j.'
}

SOLUTION_FIELDS = {
    'open_sites': 'Binary vector in candidate-site order, with 1 for an open site and 0 for a closed site.'
}


def _proper_prefixes(order):
    masks = []
    mask = 0
    for site in order[:-1]:
        mask |= 1 << site
        masks.append(mask)
    return masks


def _distinct_translates(order):
    n = len(order)
    full = (1 << n) - 1
    for mask in _proper_prefixes(order):
        for shift in range(1, n):
            rotated = ((mask << shift) & full) | (mask >> (n - shift))
            if rotated == mask:
                return False
    return True


def _default_template(rng):
    multiples = list(range(0, 100, 4))
    rng.shuffle(multiples)
    head = multiples[:10]
    tail = [i for i in range(100) if i not in head]
    rng.shuffle(tail)
    proposal = head + tail
    if _distinct_translates(proposal):
        return proposal
    head = list(range(0, 40, 4))
    return head + [i for i in range(100) if i not in head]


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['n'])
    percent = int(profile['open_percent'])
    p = (n * percent + 99) // 100
    opened = set(rng.sample(range(n), p))
    witness = {f'y_{i}': int(i not in opened) for i in range(n)}

    template = list(range(n))
    fixed = 1
    if n == 100 and p == 10:
        template = _default_template(rng)
        fixed = 10
    columns = [[(j + offset) % n for offset in template] for j in range(n)]
    occupied = [set() for k in range(n - 1)]
    for column in columns:
        for k, mask in enumerate(_proper_prefixes(column)):
            occupied[k].add(mask)

    visits = list(range(n))
    for sweep in range(2):
        rng.shuffle(visits)
        for j in visits:
            column = columns[j]
            interior = column[fixed:-1]
            rng.shuffle(interior)
            proposal = column[:fixed] + interior + column[-1:]
            old = _proper_prefixes(column)
            new = _proper_prefixes(proposal)
            if any(mask != old[k] and mask in occupied[k] for k, mask in enumerate(new)):
                continue
            for k, mask in enumerate(new):
                occupied[k].remove(old[k])
                occupied[k].add(mask)
            columns[j] = proposal

    site_labels = list(range(n))
    client_labels = list(range(n))
    rng.shuffle(site_labels)
    rng.shuffle(client_labels)
    costs = [[0] * n for i in range(n)]
    for j, column in enumerate(columns):
        for rank, site in enumerate(column, start=1):
            costs[site_labels[site]][client_labels[j]] = rank
    return {'n': n, 'p': p, 'costs': costs, 'feasibility_witness': witness}


def build_model(data: dict) -> Model:
    n = data['n']
    closed_count = n - data['p']
    costs = data['costs']
    model = Model('pmedian')
    y = [model.addVar(name=f'y_{i}', vtype='B', lb=0, ub=1) for i in range(n)]
    model.addCons(quicksum(y) == closed_count, name='cardinality')
    base_cost = 0
    penalties = []
    for j in range(n):
        order = sorted(range(n), key=lambda i: costs[i][j])
        base_cost += costs[order[0]][j]
        previous = y[order[0]]
        for k in range(1, closed_count + 1):
            if k >= 2:
                z = model.addVar(name=f'z_{j}_{k}', vtype='C', lb=0, ub=1)
                model.addCons(z >= previous + y[order[k - 1]] - 1, name=f'prefix_{j}_{k}')
                previous = z
            increment = costs[order[k]][j] - costs[order[k - 1]][j]
            penalties.append(increment * previous)
    model.setObjective(quicksum(penalties) + base_cost, 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    return {'open_sites': [1 - int(round(values[f'y_{i}'])) for i in range(data['n'])]}


def model_from_solution(data, solution) -> dict:
    return {f'y_{i}': 1 - int(solution['open_sites'][i]) for i in range(data['n'])}
