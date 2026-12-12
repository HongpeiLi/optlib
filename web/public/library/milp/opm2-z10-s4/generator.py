import math
import random
import pyscipopt


parameter_schema = [
    {'name': 'block_budget', 'type': 'integer', 'default': 3200, 'minimum': 50, 'maximum': 25600, 'role': 'size', 'description': 'Maximum block count for the largest complete benchmark-shaped grid that fits.'},
    {'name': 'num_resources', 'type': 'integer', 'default': 8, 'minimum': 1, 'maximum': 8, 'role': 'difficulty', 'description': 'Number of separate resource capacities in the extraction period.'}
]

DATA_FIELDS = {
    'grid_height': 'Number of vertical layers of equal-sized cubic blocks, measured in blocks.',
    'num_resources': 'Number of distinct resources available during the period, indexed by r starting at zero.',
    'block_coordinates': 'block_coordinates[b] gives [x, y, z] in block widths from the bottom grid corner, with x varying fastest and z increasing toward the surface.',
    'precedence_arcs': 'Each [b, p] is an ordered pair of block indices identifying block p as an immediate prerequisite above block b.',
    'objective_function': 'objective_function[b] is the signed net value of extracting block b, in extraction value units.',
    'integer_coefficients': 'integer_coefficients[r][b] is the number of units of resource r consumed by extracting block b.',
    'right_hand_side': 'right_hand_side[r] is the number of units of resource r available for the period.'
}

SOLUTION_FIELDS = {
    'extract_block': 'extract_block[b] is 1 if whole block b is extracted in the period and 0 if it remains in place.'
}


def _immediate_offsets(height):
    disks = [[] for d in range(height)]
    for d in range(1, height):
        for u in range(-d, d + 1):
            limit = math.isqrt(d * d - u * u)
            disks[d].extend((u, v) for v in range(-limit, limit + 1))
        for u, v in disks[d]:
            # In a split, one leg has rise at most half the total. Either leg can be tested first.
            split = any(
                (u - a) ** 2 + (v - b) ** 2 <= (d - t) ** 2
                for t in range(1, d // 2 + 1) for a, b in disks[t]
            )
            if not split:
                yield u, v, d


def generate_data(seed: int, profile: dict) -> dict:
    budget = int(profile['block_budget'])
    resources = int(profile['num_resources'])
    height = 1
    while (height + 1) * ((5 * (height + 1)) // 2) ** 2 <= budget:
        height += 1
    width = 5 * height // 2
    layer_size = width * width
    coordinates = [[x, y, z] for z in range(height) for y in range(width) for x in range(width)]
    blocks = range(len(coordinates))
    witness = {f'x_{b}': 0 for b in blocks}

    arcs = []
    for u, v, d in _immediate_offsets(height):
        delta = u + width * v + layer_size * d
        for z in range(height - d):
            for y in range(max(0, -v), min(width, width - v)):
                base = layer_size * z + width * y
                for x in range(max(0, -u), min(width, width - u)):
                    b = base + x
                    arcs.append([b, b + delta])

    rng = random.Random(seed)
    values = [rng.randint(-36 * (height - z), 48 * (height - z)) for x, y, z in coordinates]
    consumption = [[rng.randint(0, 4094) for b in blocks] for r in range(resources)]
    return {
        'grid_height': height,
        'num_resources': resources,
        'block_coordinates': coordinates,
        'precedence_arcs': arcs,
        'objective_function': values,
        'integer_coefficients': consumption,
        'right_hand_side': [2144 * height ** 3 for r in range(resources)],
        'feasibility_witness': witness
    }


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('openpit')
    blocks = range(len(data['block_coordinates']))
    x = [model.addVar(name=f'x_{b}', vtype='B', lb=0, ub=1) for b in blocks]
    for b, p in data['precedence_arcs']:
        model.addCons(x[b] <= x[p], name=f'precedence_{b}_{p}')
    for r, row in enumerate(data['integer_coefficients']):
        terms = [amount * x[b] for b, amount in enumerate(row) if amount]
        if terms:
            model.addCons(pyscipopt.quicksum(terms) <= data['right_hand_side'][r], name=f'capacity_{r}')
    model.setObjective(pyscipopt.quicksum(data['objective_function'][b] * x[b] for b in blocks), 'maximize')
    return model


def solution_from_model(data, values) -> dict:
    blocks = range(len(data['block_coordinates']))
    return {'extract_block': [int(round(values[f'x_{b}'])) for b in blocks]}


def model_from_solution(data, solution) -> dict:
    blocks = range(len(data['block_coordinates']))
    return {f'x_{b}': solution['extract_block'][b] for b in blocks}
