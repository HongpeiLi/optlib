from math import fsum, sqrt
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'horizon', 'type': 'integer', 'default': 5000, 'minimum': 2, 'maximum': 40000, 'role': 'size', 'description': 'Number of state time points, including both endpoints.'}
]

DATA_FIELDS = {
    'horizon': 'Number N of state time points, numbered 1 through N.',
    's': 'Normalized time per transition, equal to 1/N.',
    'cons1': 'Five coefficients of the first zero-residual equation, ordered as current state 1, current state 2, control, next state 1, next state 2. The residual has first-state units.',
    'cons2': 'Five coefficients of the second zero-residual equation, ordered as current state 1, current state 2, control, next state 1, next state 2. The residual has second-state units.',
    'initial_state': 'State values at time point 1 in component order [1, 2]. Physical units are unspecified.',
    'state_cost_weights': 'Weights on squared next-state components in order [1, 2], before multiplication by s/2. Physical units are unspecified.',
    'control_cost_weight': 'Weight on squared control at each transition, before multiplication by s/2. Physical units are unspecified.'
}

SOLUTION_FIELDS = {
    'state': 'state[t-1][i-1] is the signed value of component i at time point t, for t from 1 through N and i from 1 through 2.',
    'control': 'control[t-1] is the signed scalar control from time point t to t+1, for t from 1 through N-1.'
}


def _zero_control_states(data):
    first, second = data['initial_state']
    row1, row2 = data['cons1'], data['cons2']
    yield [first, second]
    for t in range(1, data['horizon']):
        first, second = (row1[0] * first + row1[1] * second,
                         row2[0] * first + row2[1] * second)
        yield [first, second]


def model_from_solution(data, solution) -> dict:
    n = data['horizon']
    values = {f'x_{t}': solution['control'][t - 1] for t in range(1, n)}
    for t in range(1, n + 1):
        for i in (1, 2):
            values[f'y_{t}_{i}'] = solution['state'][t - 1][i - 1]
    return values


def solution_from_model(data, values) -> dict:
    n = data['horizon']
    return {
        'state': [[values[f'y_{t}_{i}'] for i in (1, 2)] for t in range(1, n + 1)],
        'control': [values[f'x_{t}'] for t in range(1, n)]
    }


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['horizon'])
    s = 1.0 / n
    data = {
        'horizon': n,
        's': s,
        'cons1': [1, s, 0, -1, 0],
        'cons2': [-s, 1, s, 0, -1],
        'initial_state': [15, 5],
        'state_cost_weights': [2, 1],
        'control_cost_weight': 6
    }
    trajectory = {'state': list(_zero_control_states(data)), 'control': [0.0] * (n - 1)}
    data['feasibility_witness'] = model_from_solution(data, trajectory)
    return data


def build_model(data: dict) -> Model:
    n = data['horizon']
    weights = data['state_cost_weights']
    control_weight = data['control_cost_weight']
    zero_states = _zero_control_states(data)
    next(zero_states)
    # This is the zero-control cost divided by s/2, excluding the fixed initial state.
    budget = fsum(weights[0] * a**2 + weights[1] * b**2 for a, b in zero_states)
    state_bounds = [1.0 + sqrt(budget / w) for w in weights]
    control_bound = 1.0 + sqrt(budget / control_weight)

    model = Model('DTOC3')
    y = []
    for t in range(1, n + 1):
        state = []
        for i, bound in enumerate(state_bounds, 1):
            if t == 1:
                lb = ub = data['initial_state'][i - 1]
            else:
                lb, ub = -bound, bound
            state.append(model.addVar(name=f'y_{t}_{i}', vtype='C', lb=lb, ub=ub))
        y.append(state)
    x = [model.addVar(name=f'x_{t}', vtype='C', lb=-control_bound, ub=control_bound)
         for t in range(1, n)]

    rows = [data['cons1'], data['cons2']]
    for t in range(1, n):
        variables = [*y[t - 1], x[t - 1], *y[t]]
        for i, row in enumerate(rows, 1):
            terms = [c * v for c, v in zip(row, variables) if c != 0]
            if terms:
                model.addCons(quicksum(terms) == 0, name=f'transition_{t}_{i}')

    objective = (data['s'] / 2) * quicksum(
        weights[0] * y[t][0]**2 + weights[1] * y[t][1]**2 + control_weight * x[t - 1]**2
        for t in range(1, n)
    )
    set_nonlinear_objective(model, objective, 'minimize')
    return model
