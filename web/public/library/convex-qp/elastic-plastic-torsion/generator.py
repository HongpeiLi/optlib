import random
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'half_grid_size', 'type': 'integer', 'default': 37, 'minimum': 2, 'maximum': 296, 'role': 'size', 'description': 'Half the number of grid nodes along either axis, including the endpoints.'},
    {'name': 'variant', 'type': 'string', 'default': 'TORSION1', 'minimum': None, 'maximum': None, 'role': 'difficulty', 'description': 'TORSION1 applies the obstacle throughout the interior. NOBNDTOR releases it on the half with first index at most Q.'}
]

DATA_FIELDS = {
    'half_grid_size': 'Integer count Q equal to half the number of grid nodes along either axis, including endpoints.',
    'variant': 'Benchmark identifier TORSION1 or NOBNDTOR selecting the region subject to the distance obstacle.',
    'force_constant': 'Spatially uniform applied load c in benchmark-normalized units.',
    'discretized_points': 'Entry [i-1][j-1] is the coordinate pair [x, y] in unit-square lengths at one-based node (i,j), including boundary nodes.',
    'boundary_distances': 'Entry [i-1][j-1] is the nearest-edge distance in unit-square lengths at one-based node (i,j), including boundary nodes.'
}

SOLUTION_FIELDS = {
    'heights': 'Entry [i-2][j-2] is the surface height in unit-square lengths at one-based interior node (i,j), for i and j from 2 through 2Q-1.'
}


def _name(i, j):
    return f'v_{i}_{j}'


def generate_data(seed: int, profile: dict) -> dict:
    q = int(profile['half_grid_size'])
    variant = profile['variant']
    p = 2 * q
    h = 1.0 / (p - 1)
    axis = [k / (p - 1) for k in range(p)]
    points = [[[x, y] for y in axis] for x in axis]
    distances = [[h * min(i, p - 1 - i, j, p - 1 - j) for j in range(p)] for i in range(p)]

    # Seed zero retains the benchmark load. Reversing 31 bits gives each seed a distinct deviation magnitude.
    magnitude = int(format(seed, '031b')[::-1], 2)
    sign = random.Random(seed).choice([-1, 1])
    force = 5.0 + sign * magnitude / (1 << 31)
    interior = range(2, p)
    witness = {_name(i, j): distances[i - 1][j - 1] for i in interior for j in interior}
    return {
        'half_grid_size': q,
        'variant': variant,
        'force_constant': force,
        'discretized_points': points,
        'boundary_distances': distances,
        'feasibility_witness': witness
    }


def build_model(data: dict) -> Model:
    q = data['half_grid_size']
    p = 2 * q
    interior = range(2, p)
    model = Model(data['variant'])
    v = [[0.0] * (p + 1) for _ in range(p + 1)]
    for i in interior:
        released = data['variant'] == 'NOBNDTOR' and i <= q
        for j in interior:
            bound = 1e21 if released else data['boundary_distances'][i - 1][j - 1]
            v[i][j] = model.addVar(name=_name(i, j), vtype='C', lb=-bound, ub=bound)

    # Each shared edge receives a quarter from each endpoint's energy group.
    x_energy = quicksum(0.5 * (v[i + 1][j] - v[i][j]) ** 2 for i in range(2, p - 1) for j in interior)
    y_energy = quicksum(0.5 * (v[i][j + 1] - v[i][j]) ** 2 for i in interior for j in range(2, p - 1))
    # Each edge to the fixed zero boundary receives a quarter from its interior endpoint.
    boundary_energy = quicksum(
        0.25 * (v[2][k] ** 2 + v[p - 1][k] ** 2 + v[k][2] ** 2 + v[k][p - 1] ** 2)
        for k in interior
    )
    h = data['discretized_points'][1][0][0]
    load = data['force_constant'] * (h * h)
    energy = x_energy + y_energy + boundary_energy - load * quicksum(v[i][j] for i in interior for j in interior)
    set_nonlinear_objective(model, energy, 'minimize')
    return model


def solution_from_model(data: dict, values: dict) -> dict:
    interior = range(2, 2 * data['half_grid_size'])
    return {'heights': [[float(values[_name(i, j)]) for j in interior] for i in interior]}


def model_from_solution(data: dict, solution: dict) -> dict:
    interior = range(2, 2 * data['half_grid_size'])
    heights = solution['heights']
    return {_name(i, j): float(heights[i - 2][j - 2]) for i in interior for j in interior}
