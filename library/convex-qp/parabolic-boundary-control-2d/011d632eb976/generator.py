from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'n', 'type': 'integer', 'default': 16, 'minimum': 2, 'maximum': 128, 'role': 'size', 'description': 'Equal spatial intervals on each axis.'},
    {'name': 'm', 'type': 'integer', 'default': 16, 'minimum': 1, 'maximum': 128, 'role': 'size', 'description': 'Equal time steps up to the final time.'},
]

DATA_FIELDS = {
    'n': 'Number of equal spatial intervals on each axis of the unit square.',
    'm': 'Number of equal time steps from zero to the final time.',
    't': 'Final time in model time units.',
    'dx': 'First-axis grid spacing in unit-square coordinates.',
    'dy': 'Second-axis grid spacing in unit-square coordinates.',
    'dt': 'Duration of one step in model time units.',
    'yt': 'yt[i][j] is the terminal target in state units at (i*dx, j*dy), including edges and corners.',
    'a': 'Regularization coefficient converting the integrated squared boundary input to terminal tracking cost units.',
    'ua': 'Pointwise upper bound on the boundary input in control units.',
    'sa': 'Pointwise upper bound on the state in state units.',
}

SOLUTION_FIELDS = {
    'state': 'state[k][i][j] is the state in state units at time k*dt and position (i*dx, j*dy), including all endpoints.',
    'control': 'control[k-1][i-1] is the input in control units at time k*dt and top-edge position (i*dx, 1), for 1 <= k <= m and 1 <= i < n.',
}


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['n'])
    m = int(profile['m'])
    nodes = range(n + 1)
    dx = 1.0 / n
    dy = dx
    t = 1.0
    target = [[0.5 * (i * dx) * (j * dy) + 0.25 for j in nodes] for i in nodes]
    witness = {f'y_{k}_{i}_{j}': 0.0 for k in range(m + 1) for i in nodes for j in nodes}
    witness.update({f'u_{k}_{i}': 0.0 for k in range(1, m + 1) for i in range(1, n)})
    return {
        'n': n, 'm': m, 't': t, 'dx': dx, 'dy': dy, 'dt': t / m,
        'yt': target, 'a': 0.001, 'ua': 2.0, 'sa': 0.8,
        'feasibility_witness': witness,
    }


def _stencil(layer, i, j):
    return (layer[i - 1][j] + layer[i + 1][j] + layer[i][j - 1]
            + layer[i][j + 1] - 4 * layer[i][j])


def _robin(boundary, one_inward, two_inward, spacing):
    return (3 * boundary - 4 * one_inward + two_inward) / (2 * spacing) + boundary


def build_model(data: dict) -> Model:
    n, m = data['n'], data['m']
    dx, dy, dt = data['dx'], data['dy'], data['dt']
    nodes, interior = range(n + 1), range(1, n)
    model = Model('TWOD')
    y = []
    for k in range(m + 1):
        upper = 0.0 if k == 0 else data['sa']
        y.append([[model.addVar(name=f'y_{k}_{i}_{j}', vtype='C', lb=0.0, ub=upper)
                   for j in nodes] for i in nodes])
    u = [[model.addVar(name=f'u_{k}_{i}', vtype='C', lb=0.0, ub=data['ua'])
          for i in interior] for k in range(1, m + 1)]

    diffusion = dt / (2 * dx * dx)
    for k in range(m):
        current, following = y[k], y[k + 1]
        for i in interior:
            for j in interior:
                increment = following[i][j] - current[i][j]
                stencils = _stencil(current, i, j) + _stencil(following, i, j)
                model.addCons(increment == diffusion * stencils, name=f'heat_{k}_{i}_{j}')

    for k in range(1, m + 1):
        layer = y[k]
        for i in interior:
            row = layer[i]
            model.addCons(_robin(row[n], row[n - 1], row[n - 2], dy) == u[k - 1][i - 1], name=f'top_{k}_{i}')
            model.addCons(_robin(row[0], row[1], row[2], dy) == 0, name=f'bottom_{k}_{i}')
        for j in interior:
            model.addCons(_robin(layer[0][j], layer[1][j], layer[2][j], dx) == 0, name=f'left_{k}_{j}')
            model.addCons(_robin(layer[n][j], layer[n - 1][j], layer[n - 2][j], dx) == 0, name=f'right_{k}_{j}')

    weights = [1 if i in (0, n) else 2 for i in nodes]
    tracking = quicksum(weights[i] * weights[j] * (y[m][i][j] - data['yt'][i][j]) ** 2
                        for i in nodes for j in nodes)
    energy = quicksum((1 if k == m else 2) * u[k - 1][i - 1] ** 2
                      for k in range(1, m + 1) for i in interior)
    objective = (dx * dy / 8) * tracking + (data['a'] * dt * dx / 4) * energy
    set_nonlinear_objective(model, objective, 'minimize')
    return model


def solution_from_model(data: dict, values: dict) -> dict:
    n, m = data['n'], data['m']
    nodes = range(n + 1)
    return {
        'state': [[[float(values[f'y_{k}_{i}_{j}']) for j in nodes] for i in nodes] for k in range(m + 1)],
        'control': [[float(values[f'u_{k}_{i}']) for i in range(1, n)] for k in range(1, m + 1)],
    }


def model_from_solution(data: dict, solution: dict) -> dict:
    n, m = data['n'], data['m']
    nodes = range(n + 1)
    state, control = solution['state'], solution['control']
    values = {f'y_{k}_{i}_{j}': float(state[k][i][j])
              for k in range(m + 1) for i in nodes for j in nodes}
    values.update({f'u_{k}_{i}': float(control[k - 1][i - 1])
                   for k in range(1, m + 1) for i in range(1, n)})
    return values
