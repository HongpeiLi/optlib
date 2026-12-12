import itertools
import math
import random

OBJECTIVE_SENSE = 'minimize'


def _integer_in_range(value, lower, upper):
    if isinstance(value, int):
        return int(value) if lower <= value <= upper else None
    if not isinstance(value, float) or not math.isfinite(value):
        return None
    nearest = min(upper, max(lower, round(value)))
    tolerance = 1e-6 + 1e-6 * max(abs(value), abs(nearest))
    return nearest if abs(value - nearest) <= tolerance else None


def _read_vector(solution, field, n, lower, upper, errors):
    values = solution.get(field)
    if not isinstance(values, (list, tuple)):
        errors.append(f'{field} must contain one entry per node.')
        return [None] * n
    if len(values) != n:
        errors.append(f'{field} has {len(values)} entries, but there are {n} nodes.')
    result = [None] * n
    for i in range(min(n, len(values))):
        result[i] = _integer_in_range(values[i], lower, upper)
        if result[i] is None:
            errors.append(f'{field} for node {i + 1} must be an integer from {lower} through {upper}.')
    return result


def _decode(data, solution):
    n = data['num_nodes']
    p = data['num_hubs']
    if not isinstance(solution, dict):
        return [], ['The solution must supply open_hub and assigned_hub arrays.']
    errors = []
    opened = _read_vector(solution, 'open_hub', n, 0, 1, errors)
    assigned = _read_vector(solution, 'assigned_hub', n, 1, n, errors)
    known_open = opened.count(1)
    if not known_open <= p <= known_open + opened.count(None):
        errors.append(f'Exactly {p} nodes must be open hubs.')
    for i, hub in enumerate(assigned):
        if hub is None:
            continue
        if opened[i] == 1 and hub != i + 1:
            errors.append(f'Open hub {i + 1} must be assigned to itself.')
        if opened[hub - 1] == 0:
            errors.append(f'Node {i + 1} is assigned to closed hub {hub}.')
    return assigned, errors


def check_solution(data, solution):
    return _decode(data, solution)[1]


def solution_objective(data, solution):
    assigned, errors = _decode(data, solution)
    if errors:
        raise ValueError(' '.join(errors))
    hubs = [hub - 1 for hub in assigned]
    distance = data['distances']
    flow = data['flows']
    collection = [0.0 if i == k else data['collection_rate'] * distance[i][k] for i, k in enumerate(hubs)]
    delivery = [0.0 if j == l else data['distribution_rate'] * distance[l][j] for j, l in enumerate(hubs)]
    rate = data['transfer_rate']
    return math.fsum(
        flow[i][j] * (collection[i] + (0.0 if k == l else rate * distance[k][l]) + delivery[j])
        for i, k in enumerate(hubs)
        for j, l in enumerate(hubs)
    )


def _make_solution(nodes, hubs, spoke_choices):
    selected = set(hubs)
    choices = iter(spoke_choices)
    return {
        'open_hub': [int(node in selected) for node in nodes],
        'assigned_hub': [node if node in selected else next(choices) for node in nodes],
    }


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    n = data['num_nodes']
    p = data['num_hubs']
    nodes = range(1, n + 1)
    rng = random.Random(seed)
    total = math.comb(n, p) * p ** (n - p)
    if total <= 2 * count:
        candidates = [
            _make_solution(nodes, hubs, choices)
            for hubs in itertools.combinations(nodes, p)
            for choices in itertools.product(hubs, repeat=n - p)
        ]
        rng.shuffle(candidates)
        return candidates[:count]
    results = []
    seen = set()
    while len(results) < count:
        hubs = rng.sample(nodes, p)
        choices = (rng.choice(hubs) for _ in range(n - p))
        candidate = _make_solution(nodes, hubs, choices)
        key = tuple(candidate['assigned_hub'])
        if key not in seen:
            seen.add(key)
            results.append(candidate)
    return results
