import random
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'num_grid_points', 'type': 'integer', 'default': 2001, 'minimum': 3, 'maximum': 16009, 'role': 'size', 'description': 'Number of uniform time points including both endpoints.'}
]

DATA_FIELDS = {
    'num_grid_points': 'Number N of time points indexed from 0 through N-1, including both endpoints.',
    'num_axes': 'Number of spatial axes, ordered 1, 2, 3.',
    'horizon': 'Elapsed time from launch at time zero to arrival, in model time units.',
    'initial_position': 'Entry [i-1] is the launch position on axis i in model length units.',
    'initial_velocity': 'Entry [i-1] is the launch velocity on axis i in model length units per time unit.',
    'acceleration_limit': 'Maximum absolute acceleration on each axis in model length units per squared time unit.',
    'k': 'Duration of each of the N-1 grid intervals in model time units.'
}

SOLUTION_FIELDS = {
    'position': 'Entry [i-1][t] is position on axis i at grid point t in model length units.',
    'velocity': 'Entry [i-1][t] is velocity on axis i at grid point t in model length units per time unit.',
    'acceleration': 'Entry [i-1][t] is acceleration on axis i at grid point t in model length units per squared time unit.'
}

_PREFIX = {'position': 'p', 'velocity': 'v', 'acceleration': 'u'}


def _launch_position(seed):
    if seed == 0:
        return [1000.0, 1000.0, 1000.0]
    rng = random.Random(seed)
    packed = (2654435761 * seed) % (1 << 31)
    position = []
    for width in (11, 10, 10):
        modulus = 1 << width
        cell = packed % modulus
        packed >>= width
        if cell >= modulus // 2:
            cell -= modulus
        position.append(1000.0 + cell / 16 + rng.randint(0, 7) / 128)
    return position


def _witness(data):
    m = data['num_grid_points'] - 1
    horizon = data['horizon']
    half_step = data['k'] / 2
    values = {}
    for i in range(1, data['num_axes'] + 1):
        position = data['initial_position'][i - 1]
        launch_velocity = data['initial_velocity'][i - 1]
        amplitude = 6 * (position + horizon * launch_velocity / 2) / (horizon ** 2 * (1 - 1 / m ** 2))
        previous_velocity = launch_velocity
        for t in range(m + 1):
            s = t / m
            acceleration = -launch_velocity / horizon + amplitude * (2 * s - 1)
            velocity = (1 - s) * (launch_velocity - horizon * amplitude * s)
            if t > 0:
                position = position + half_step * (previous_velocity + velocity)
            values[f'p_{i}_{t}'] = 0.0 if t == m else position
            values[f'v_{i}_{t}'] = velocity
            values[f'u_{i}_{t}'] = acceleration
            previous_velocity = velocity
    return values


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['num_grid_points'])
    horizon = 1000.0
    data = {
        'num_grid_points': n,
        'num_axes': 3,
        'horizon': horizon,
        'initial_position': _launch_position(seed),
        'initial_velocity': [-10.0, 10.0, -10.0],
        'acceleration_limit': 1.0,
        'k': horizon / (n - 1)
    }
    data['feasibility_witness'] = _witness(data)
    return data


def _state_bounds(t, last, initial, limit):
    if t == 0:
        return initial, initial
    if t == last:
        return 0.0, 0.0
    return -limit, limit


def build_model(data: dict) -> Model:
    model = Model('UBH1')
    n = data['num_grid_points']
    m = n - 1
    horizon = data['horizon']
    limit = data['acceleration_limit']
    step = data['k']
    half_step = step / 2
    effort = []
    for i in range(1, data['num_axes'] + 1):
        p0 = data['initial_position'][i - 1]
        v0 = data['initial_velocity'][i - 1]
        vmax = abs(v0) + horizon * limit
        pmax = abs(p0) + horizon * vmax
        p, v, u = [], [], []
        for t in range(n):
            plb, pub = _state_bounds(t, m, p0, pmax)
            vlb, vub = _state_bounds(t, m, v0, vmax)
            p.append(model.addVar(name=f'p_{i}_{t}', vtype='C', lb=plb, ub=pub))
            v.append(model.addVar(name=f'v_{i}_{t}', vtype='C', lb=vlb, ub=vub))
            u.append(model.addVar(name=f'u_{i}_{t}', vtype='C', lb=-limit, ub=limit))
            weight = half_step if t in (0, m) else step
            effort.append(weight * (u[t] * u[t]))
        for t in range(1, n):
            model.addCons(p[t] - p[t-1] == half_step * (v[t-1] + v[t]), name=f'displacement_{i}_{t}')
            model.addCons(v[t] - v[t-1] == half_step * (u[t-1] + u[t]), name=f'impulse_{i}_{t}')
    set_nonlinear_objective(model, quicksum(effort), 'minimize')
    return model


def solution_from_model(data: dict, values: dict) -> dict:
    return {
        field: [[float(values[f'{prefix}_{i}_{t}']) for t in range(data['num_grid_points'])]
                for i in range(1, data['num_axes'] + 1)]
        for field, prefix in _PREFIX.items()
    }


def model_from_solution(data: dict, solution: dict) -> dict:
    return {
        f'{prefix}_{i}_{t}': float(solution[field][i-1][t])
        for field, prefix in _PREFIX.items()
        for i in range(1, data['num_axes'] + 1)
        for t in range(data['num_grid_points'])
    }
