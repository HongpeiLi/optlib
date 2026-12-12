import math
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


DATA_FIELDS = {
    'nodes_per_axis': 'Number of uniformly spaced nodes on each axis of the unit square, including both endpoints. Node (i,j) has coordinates (i,j)/(nodes_per_axis-1).',
    'epsilon': 'Positive diffusion coefficient in normalized domain coordinates.',
    'convection_direction': 'Dimensionless constant unit convection vector [c1,c2] in (x1,x2) coordinate order.',
    'right_hand_side': 'Interior forcing in control units. Entry [i-1][j-1] is f at grid node (i,j).',
    'desired_state': 'Interior tracking target in state units. Entry [i-1][j-1] is the desired state at grid node (i,j).'
}

SOLUTION_FIELDS = {
    'state': 'Full square grid of state values in state units. Entry [i][j] is the state at node (i,j), including the zero boundary.',
    'control': 'Interior grid of distributed control values in forcing units. Entry [i-1][j-1] is the control at node (i,j).'
}


def _eta(z, epsilon, tail, denominator):
    layer = math.exp((z - 1.0) / epsilon)
    slope_term = layer / (epsilon * denominator)
    return [z - (layer - tail) / denominator, 1.0 - slope_term, -slope_term / epsilon]


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['nodes_per_axis'])
    angle = math.radians(float(profile['theta_degrees']))
    c = [math.cos(angle), math.sin(angle)]
    k = (2654435761 * seed + 2**30) % 2**31
    epsilon = 10.0 ** (-3.0 + k / 2**30)
    tail = math.exp(-1.0 / epsilon)
    eta = [_eta(i / (n - 1), epsilon, tail, 1.0 - tail) for i in range(n)]
    xi = [[v, -d, dd] for v, d, dd in reversed(eta)]
    interior = range(1, n - 1)
    forcing = []
    target = []
    witness = {}
    for i in interior:
        f_row = []
        d_row = []
        a, da, dda = eta[i]
        p, dp, ddp = xi[i]
        for j in interior:
            b, db, ddb = eta[j]
            q, dq, ddq = xi[j]
            f_row.append(-epsilon * (dda * b + a * ddb) + c[0] * da * b + c[1] * a * db - p * q)
            d_row.append(-epsilon * (ddp * q + p * ddq) - c[0] * dp * q - c[1] * p * dq + a * b)
            witness[f'y_{i}_{j}'] = 0.0
            witness[f'u_{i}_{j}'] = -f_row[j - 1]
        forcing.append(f_row)
        target.append(d_row)
    return {'nodes_per_axis': n, 'epsilon': epsilon, 'convection_direction': c,
            'right_hand_side': forcing, 'desired_state': target, 'feasibility_witness': witness}


def build_model(data: dict) -> Model:
    model = Model('convdist1')
    n = data['nodes_per_axis']
    interior = range(1, n - 1)
    inv_h = n - 1
    diffusion = data['epsilon'] * inv_h**2
    # Positive magnitudes for differences from the lower and upper neighbors.
    lower = [diffusion + max(v, 0.0) * inv_h for v in data['convection_direction']]
    upper = [diffusion - min(v, 0.0) * inv_h for v in data['convection_direction']]
    y = [[0.0] * n for _ in range(n)]
    for i in interior:
        for j in interior:
            y[i][j] = model.addVar(name=f'y_{i}_{j}', vtype='C', lb=None, ub=None)
    costs = []
    for i in interior:
        for j in interior:
            u = model.addVar(name=f'u_{i}_{j}', vtype='C', lb=None, ub=None)
            state = y[i][j]
            transport = (lower[0] * (state - y[i-1][j]) + upper[0] * (state - y[i+1][j])
                         + lower[1] * (state - y[i][j-1]) + upper[1] * (state - y[i][j+1]))
            model.addCons(transport - u == data['right_hand_side'][i-1][j-1], name=f'balance_{i}_{j}')
            error = state - data['desired_state'][i-1][j-1]
            costs.append(error * error + u * u)
    objective = (0.5 / inv_h**2) * quicksum(costs)
    set_nonlinear_objective(model, objective, 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    n = data['nodes_per_axis']
    interior = range(1, n - 1)
    state = [[0.0] * n for _ in range(n)]
    control = []
    for i in interior:
        for j in interior:
            state[i][j] = float(values[f'y_{i}_{j}'])
        control.append([float(values[f'u_{i}_{j}']) for j in interior])
    return {'state': state, 'control': control}


def model_from_solution(data, solution) -> dict:
    interior = range(1, data['nodes_per_axis'] - 1)
    values = {}
    for i in interior:
        for j in interior:
            values[f'y_{i}_{j}'] = solution['state'][i][j]
            values[f'u_{i}_{j}'] = solution['control'][i-1][j-1]
    return values
