import random
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'n', 'type': 'integer', 'default': 200, 'minimum': 2, 'maximum': 1600, 'role': 'size', 'description': 'Number of equal spatial intervals and equal time intervals.'}
]

DATA_FIELDS = {
    'n': 'Number of equal spatial intervals on the unit rod, with nodes j = 0,...,n.',
    'm': 'Number of equal time intervals, equal to n, with levels i = 0,...,m.',
    'final_time': 'Terminal time T in model time units.',
    'dx': 'Spatial step in model length units, with node j at j*dx.',
    'dt': 'Time step in model time units, with level i at i*dt.',
    'initial_temperature': 'initial_temperature[j] is the initial temperature at spatial node j in model temperature units.',
    'yt': 'yt[j] is the desired terminal temperature at spatial node j in model temperature units.',
    'control_weight': 'Scalar weight on integrated squared right-end control, with no physical unit specified.',
    'control_lower_bound': 'Minimum right-end control at every positive time level in model control units.',
    'control_upper_bound': 'Maximum right-end control at every positive time level in model control units.',
    'temperature_lower_bound': 'Minimum temperature at every space-time node in model temperature units.',
    'temperature_upper_bound': 'Maximum temperature at every space-time node in model temperature units.'
}

SOLUTION_FIELDS = {
    'temperature': 'temperature[i][j] is the temperature at time i*dt and position j*dx in model temperature units, including all endpoints.',
    'boundary_control': 'boundary_control[i-1] is the right-end control at time i*dt in model control units for i = 1,...,m.'
}


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['n'])
    m = n
    final_time = 1.58
    dx = 1.0 / n
    max_seed = 2147483647
    if seed == 0:
        weight = 0.001
    elif seed == max_seed:
        weight = 0.05
    else:
        k = int(format(seed, '031b')[::-1], 2)
        lower = 0.001 + 0.049 * (k - 0.25) / max_seed
        upper = 0.001 + 0.049 * (k + 0.25) / max_seed
        weight = random.Random(seed).uniform(lower, upper)

    initial = [0.0] * (n + 1)
    witness = {f'y_{i}_{j}': initial[j] for i in range(m + 1) for j in range(n + 1)}
    witness.update({f'u_{i}': 0.0 for i in range(1, m + 1)})
    return {
        'n': n,
        'm': m,
        'final_time': final_time,
        'dx': dx,
        'dt': final_time / m,
        'initial_temperature': initial,
        'yt': [0.5 * (1.0 - (j * dx) ** 2) for j in range(n + 1)],
        'control_weight': weight,
        'control_lower_bound': -1.0,
        'control_upper_bound': 1.0,
        'temperature_lower_bound': 0.0 if weight - 0.001 <= 0.05 - weight else -1.0,
        'temperature_upper_bound': 1.0,
        'feasibility_witness': witness
    }


def build_model(data: dict) -> Model:
    n, m = data['n'], data['m']
    dx, dt = data['dx'], data['dt']
    model = Model('cont5')
    y = [[model.addVar(name=f'y_{i}_{j}', vtype='C', lb=data['temperature_lower_bound'],
                       ub=data['temperature_upper_bound']) for j in range(n + 1)]
         for i in range(m + 1)]
    u = [model.addVar(name=f'u_{i}', vtype='C', lb=data['control_lower_bound'],
                      ub=data['control_upper_bound']) for i in range(1, m + 1)]

    for j in range(n + 1):
        model.addCons(y[0][j] == data['initial_temperature'][j], name=f'initial_{j}')

    diffusion = dt / (2.0 * dx * dx)
    for i in range(m):
        current, following = y[i], y[i + 1]
        for j in range(1, n):
            d0 = current[j - 1] - 2 * current[j] + current[j + 1]
            d1 = following[j - 1] - 2 * following[j] + following[j + 1]
            model.addCons(following[j] - current[j] == diffusion * (d0 + d1), name=f'heat_{i}_{j}')

    for i in range(1, m + 1):
        row = y[i]
        model.addCons(3 * row[0] - 4 * row[1] + row[2] == 0, name=f'insulation_{i}')
        right = 3 * row[n] - 4 * row[n - 1] + row[n - 2]
        model.addCons(right == 2 * dx * (u[i - 1] - row[n]), name=f'robin_{i}')

    tracking = quicksum((1 if j in (0, n) else 2) * (y[m][j] - data['yt'][j]) ** 2
                        for j in range(n + 1))
    effort = quicksum((1 if i == m else 2) * u[i - 1] ** 2 for i in range(1, m + 1))
    objective = (dx / 4) * tracking + (data['control_weight'] * dt / 4) * effort
    set_nonlinear_objective(model, objective, 'minimize')
    return model


def solution_from_model(data: dict, values: dict) -> dict:
    n, m = data['n'], data['m']
    return {
        'temperature': [[float(values[f'y_{i}_{j}']) for j in range(n + 1)] for i in range(m + 1)],
        'boundary_control': [float(values[f'u_{i}']) for i in range(1, m + 1)]
    }


def model_from_solution(data: dict, solution: dict) -> dict:
    n, m = data['n'], data['m']
    values = {f'y_{i}_{j}': solution['temperature'][i][j]
              for i in range(m + 1) for j in range(n + 1)}
    values.update({f'u_{i}': solution['boundary_control'][i - 1] for i in range(1, m + 1)})
    return values
