import random
from pyscipopt import Model, quicksum


parameter_schema = [
    {'name': 'num_tasks', 'type': 'integer', 'default': 100, 'minimum': 1, 'maximum': 2048, 'role': 'size', 'description': 'Number of tasks in the day.'},
    {'name': 'num_servers', 'type': 'integer', 'default': 5, 'minimum': 1, 'maximum': 40, 'role': 'size', 'description': 'Number of available servers.'},
    {'name': 'resolution_index', 'type': 'integer', 'default': 2, 'minimum': 0, 'maximum': 3, 'role': 'other', 'description': 'Zero-based index into period lengths of 5, 10, 15 and 30 minutes.'},
    {'name': 'window_slack', 'type': 'integer', 'default': 2, 'minimum': 0, 'maximum': 3, 'role': 'difficulty', 'description': 'Maximum additional periods on each side of a planted execution.'}
]

DATA_FIELDS = {
    'tasks': 'tasks[j] is the integer identifier j of the task in position j.',
    'num_tasks': 'Number of tasks in the day, equal to the length of tasks.',
    'servers': 'servers[m] is the integer identifier m of the server in position m.',
    'num_servers': 'Number of available servers, equal to the length of servers.',
    'resources': 'resources[r] names resource dimension r in CPU, memory, I/O order.',
    'num_resources': 'Number of renewable resource dimensions, equal to three.',
    'period_minutes': 'Length of one execution and billing period in minutes.',
    'num_periods': 'Number H of periods in the day, equal to 1440 divided by period_minutes.',
    'periods': 'periods[t] is period index t, beginning t periods after opening midnight, for t from 0 through H minus one.',
    'task_durations': 'task_durations[j] is the number of consecutive execution periods for task j.',
    'earliest_starts': 'earliest_starts[j] is the earliest inclusive start boundary of task j in periods since midnight.',
    'latest_ends': 'latest_ends[j] is the latest inclusive completion boundary of task j in periods since midnight. Execution excludes that boundary.',
    'task_power_w': 'task_power_w[j] is the constant additional power in watts while task j executes.',
    'resource_needs': 'resource_needs[j][r] is the demand of task j in units of resource r during each occupied period.',
    'server_capacities': 'server_capacities[m][r] is the capacity of running server m in units of resource r in each period.',
    'idle_power_w': 'idle_power_w[m] is the baseline power in watts whenever server m is on.',
    'startup_costs': 'startup_costs[m] is the fixed charge in euros per start-up of server m.',
    'shutdown_costs': 'shutdown_costs[m] is the fixed charge in euros per shut-down of server m.',
    'forecast_prices': 'forecast_prices[t] is the day-ahead electricity price in euros per kWh during period t.',
    'actual_prices': 'actual_prices[t] is the realized electricity price in euros per kWh during period t for fixed-schedule evaluation.'
}

SOLUTION_FIELDS = {
    'task_starts': 'Binary task_starts[j][m][t] indicates that task j starts on server m at the beginning of period t.',
    'server_running': 'Binary server_running[m][t] indicates that server m is on during period t, including idle operation.',
    'server_startups': 'Binary server_startups[m][t] indicates an off-to-on transition at the beginning of period t on server m.',
    'server_shutdowns': 'Binary server_shutdowns[m][t] indicates an on-to-off transition at the end of period t on server m.'
}

_STATE_FIELDS = (('v', 'server_running'), ('y', 'server_startups'), ('z', 'server_shutdowns'))


def _window(data, j):
    return range(data['earliest_starts'][j], data['latest_ends'][j] - data['task_durations'][j] + 1)


def _prices(rng, periods, q):
    morning = rng.uniform(0.020, 0.045)
    evening = rng.uniform(0.045, 0.100)
    errors = [rng.uniform(-0.040, 0.040) for _ in range(25)]
    forecast, actual = [], []
    for t in periods:
        hour = (t + 0.5) * q / 60
        price = (0.035 + morning * max(0, 1 - abs(hour - 8) / 3)
                 + evening * max(0, 1 - abs(hour - 19) / 3))
        k = int(hour)
        fraction = hour - k
        error = (1 - fraction) * errors[k] + fraction * errors[k + 1]
        forecast.append(round(price, 5))
        actual.append(round(price + error, 5))
    return forecast, actual


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_tasks'])
    count = int(profile['num_servers'])
    q = [5, 10, 15, 30][int(profile['resolution_index'])]
    slack = int(profile['window_slack'])
    horizon = 1440 // q
    tasks, servers, periods = list(range(n)), list(range(count)), list(range(horizon))
    data = {
        'tasks': tasks, 'num_tasks': n, 'servers': servers, 'num_servers': count,
        'resources': ['CPU', 'memory', 'I/O'], 'num_resources': 3,
        'period_minutes': q, 'num_periods': horizon, 'periods': periods,
        'task_durations': [], 'earliest_starts': [], 'latest_ends': [],
        'task_power_w': [], 'resource_needs': [], 'server_capacities': [],
        'idle_power_w': [], 'startup_costs': [], 'shutdown_costs': []
    }
    loads = [[[0, 0, 0] for t in periods] for m in servers]
    witness = {}
    for j in tasks:
        machine = rng.randrange(count)
        minute = 60 * rng.choice([2, 8, 13, 18]) + rng.randint(-60, 60)
        start = minute // q
        duration = (rng.randint(30, 120) + q - 1) // q
        dominant = rng.randrange(3)
        needs = [rng.randint(20, 35) if r == dominant else rng.randint(8, 19) for r in range(3)]
        data['task_durations'].append(duration)
        data['resource_needs'].append(needs)
        data['task_power_w'].append(2 * sum(needs) + rng.randint(0, 35))
        data['earliest_starts'].append(max(0, start - rng.randint(0, slack)))
        data['latest_ends'].append(min(horizon, start + duration + rng.randint(0, slack)))
        for t in range(start, start + duration):
            for r in range(3):
                loads[machine][t][r] += needs[r]
        for m in servers:
            for s in _window(data, j):
                witness[f'x_{j}_{m}_{s}'] = int(m == machine and s == start)
    for m in servers:
        load = loads[m]
        capacity = [max(rng.randint(55, 85), max(row[r] for row in load)) for r in range(3)]
        data['server_capacities'].append(capacity)
        data['idle_power_w'].append(30 + (3 * max(capacity) + 9) // 10 + rng.randint(0, 15))
        data['startup_costs'].append(rng.randint(1, 100) / 100)
        data['shutdown_costs'].append(rng.randint(1, 100) / 100)
        on = [int(row[0] > 0) for row in load]
        for t in periods:
            witness[f'v_{m}_{t}'] = on[t]
            witness[f'y_{m}_{t}'] = int(on[t] and (t == 0 or not on[t - 1]))
            witness[f'z_{m}_{t}'] = int(on[t] and (t == horizon - 1 or not on[t + 1]))
    data['forecast_prices'], data['actual_prices'] = _prices(rng, periods, q)
    data['feasibility_witness'] = witness
    return data


def _task_cost(data, prices, j, s):
    end = s + data['task_durations'][j]
    return data['period_minutes'] / 60000 * data['task_power_w'][j] * sum(prices[s:end])


def build_model(data: dict) -> Model:
    model = Model('ICON059')
    tasks, periods = data['tasks'], data['periods']
    horizon = data['num_periods']
    prices = data['forecast_prices']
    scale = data['period_minutes'] / 60000
    assignment = [[] for j in tasks]
    objective = []
    for m in data['servers']:
        running = [model.addVar(name=f'v_{m}_{t}', vtype='B', lb=0, ub=1) for t in periods]
        active = [[] for t in periods]
        for j in tasks:
            for s in _window(data, j):
                start = model.addVar(name=f'x_{j}_{m}_{s}', vtype='B', lb=0, ub=1)
                assignment[j].append(start)
                objective.append(_task_cost(data, prices, j, s) * start)
                for t in range(s, s + data['task_durations'][j]):
                    active[t].append((j, start))
        for t in periods:
            on = running[t]
            prev = running[t - 1] if t > 0 else 0
            following = running[t + 1] if t + 1 < horizon else 0
            up = model.addVar(name=f'y_{m}_{t}', vtype='B', lb=0, ub=1)
            down = model.addVar(name=f'z_{m}_{t}', vtype='B', lb=0, ub=1)
            model.addCons(up >= on - prev, name=f'startup_{m}_{t}')
            model.addCons(up <= on, name=f'starton_{m}_{t}')
            model.addCons(up <= 1 - prev, name=f'startoff_{m}_{t}')
            model.addCons(down >= on - following, name=f'shutdown_{m}_{t}')
            model.addCons(down <= on, name=f'stopon_{m}_{t}')
            model.addCons(down <= 1 - following, name=f'stopoff_{m}_{t}')
            objective.extend([scale * prices[t] * data['idle_power_w'][m] * on,
                              data['startup_costs'][m] * up, data['shutdown_costs'][m] * down])
            if active[t]:
                for r in range(data['num_resources']):
                    load = quicksum(data['resource_needs'][j][r] * x for j, x in active[t])
                    model.addCons(load <= data['server_capacities'][m][r] * on, name=f'capacity_{m}_{r}_{t}')
    for j in tasks:
        if assignment[j]:
            model.addCons(quicksum(assignment[j]) == 1, name=f'assignment_{j}')
    model.setObjective(quicksum(objective), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    servers, periods = data['servers'], data['periods']
    starts = [[[0] * data['num_periods'] for m in servers] for j in data['tasks']]
    for j in data['tasks']:
        for m in servers:
            for s in _window(data, j):
                starts[j][m][s] = int(values[f'x_{j}_{m}_{s}'] > 0.5)
    solution = {'task_starts': starts}
    for family, field in _STATE_FIELDS:
        solution[field] = [[int(values[f'{family}_{m}_{t}'] > 0.5) for t in periods] for m in servers]
    return solution


def model_from_solution(data, solution) -> dict:
    values = {f'x_{j}_{m}_{s}': solution['task_starts'][j][m][s]
              for j in data['tasks'] for m in data['servers'] for s in _window(data, j)}
    for family, field in _STATE_FIELDS:
        for m in data['servers']:
            for t in data['periods']:
                values[f'{family}_{m}_{t}'] = solution[field][m][t]
    return values


def realized_cost(data, solution) -> float:
    prices = data['actual_prices']
    task_bill = sum(_task_cost(data, prices, j, s) * solution['task_starts'][j][m][s]
                    for j in data['tasks'] for m in data['servers'] for s in _window(data, j))
    scale = data['period_minutes'] / 60000
    return task_bill + sum(scale * prices[t] * data['idle_power_w'][m] * solution['server_running'][m][t]
                           + data['startup_costs'][m] * solution['server_startups'][m][t]
                           + data['shutdown_costs'][m] * solution['server_shutdowns'][m][t]
                           for m in data['servers'] for t in data['periods'])
