import random
import pyscipopt


parameter_schema = {
    'num_jobs': {'type': 'integer', 'default': 50, 'minimum': 2, 'maximum': 400, 'role': 'size', 'description': 'Number of jobs sharing the machine.'}
}

DATA_FIELDS = {
    'num_jobs': 'Number of jobs, labeled 1 through num_jobs.',
    'time_horizon': 'Scheduling horizon length in time units, with integer time points from zero through this value.',
    'machine_capacity': 'Total capacity of the single machine in capacity units.',
    'job_durations': 'Processing time in time units for job j at position j-1.',
    'release_dates': 'Earliest start in time units from zero for job j at position j-1.',
    'due_dates': 'Latest permitted completion in time units from zero for job j at position j-1.',
    'job_window_widths': 'Due date minus release date in time units for job j at position j-1.',
    'job_sizes': 'Capacity units occupied throughout processing by job j at position j-1.',
    'weights': 'Objective cost per time unit of start delay for job j at position j-1.'
}

SOLUTION_FIELDS = {
    'start_times': 'Integer start in time units from zero for job j at position j-1.'
}


def _legal_starts(data, i):
    return range(data['release_dates'][i], data['due_dates'][i] - data['job_durations'][i] + 1)


def _x_name(i, t):
    return f'x_{i + 1}_{t}'


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_jobs'])
    blocks = (n + 49) // 50
    horizon = 200 * blocks
    low = horizon * (10 // blocks) // 100
    high = horizon * (40 // blocks) // 100
    span = high - low + 1
    data = {
        'num_jobs': n, 'time_horizon': horizon, 'machine_capacity': 25,
        'job_durations': [0] * n, 'release_dates': [0] * n,
        'due_dates': [0] * n, 'job_window_widths': [0] * n,
        'job_sizes': [0] * n, 'weights': [0] * n
    }
    starts = [0] * n
    order = list(range(n))
    rng.shuffle(order)
    for block in range(blocks):
        jobs = order[50 * block:50 * (block + 1)]
        slots = jobs + [None] * (50 - len(jobs))
        rng.shuffle(slots)
        for pair in range(5):
            size = rng.randint(0, 5)
            for side in range(2):
                demand = size if side == 0 else 5 - size
                offset = rng.randrange(span)
                widths = []
                for k in range(5):
                    v = offset if k % 2 == 0 else span - 1 - offset
                    widths.append(low + (k * span + v) // 5)
                rng.shuffle(widths)
                time = 200 * block
                base = 10 * pair + 5 * side
                for k, width in enumerate(widths):
                    i = slots[base + k]
                    if i is None:
                        continue
                    duration = rng.randint((width + 4) // 5, 3 * width // 4)
                    slack = width - duration
                    dispatch = 40 * ((2 * time - slack) // 80)
                    earliest = max(0, time - slack)
                    latest = min(time, horizon - width)
                    release = min(latest, max(earliest, dispatch))
                    starts[i] = time
                    data['job_durations'][i] = duration
                    data['release_dates'][i] = release
                    data['due_dates'][i] = release + width
                    data['job_window_widths'][i] = width
                    data['job_sizes'][i] = demand
                    data['weights'][i] = rng.randint(1, 1)
                    time += duration
    data['feasibility_witness'] = model_from_solution(data, {'start_times': starts})
    return data


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('csched')
    horizon = data['time_horizon']
    capacity = data['machine_capacity']
    load = [model.addVar(name=f'z_{t}', vtype='C', lb=0, ub=capacity) for t in range(horizon + 1)]
    events = [[] for t in range(horizon + 1)]
    costs = []
    for i in range(data['num_jobs']):
        j = i + 1
        times = _legal_starts(data, i)
        r = times.start
        last = times.stop - 1
        duration = data['job_durations'][i]
        demand = data['job_sizes'][i]
        start = model.addVar(name=f's_{j}', vtype='C', lb=r, ub=last)
        delay = model.addVar(name=f'delay_{j}', vtype='C', lb=0, ub=last - r)
        choices = []
        for t in times:
            x = model.addVar(name=_x_name(i, t), vtype='B', lb=0, ub=1)
            choices.append(x)
            if demand:
                events[t].append(demand * x)
                events[t + duration].append((-demand) * x)
        model.addCons(pyscipopt.quicksum(choices) == 1, name=f'assign_{j}')
        model.addCons(start == pyscipopt.quicksum(t * x for t, x in zip(times, choices)), name=f'start_{j}')
        model.addCons(delay == start - r, name=f'waiting_{j}')
        costs.append(data['weights'][i] * delay)
    initial_load = pyscipopt.quicksum(events[0]) if events[0] else 0
    model.addCons(load[0] == initial_load, name='initial')
    for t in range(1, horizon + 1):
        model.addCons(load[t] == pyscipopt.quicksum([load[t - 1]] + events[t]), name=f'balance_{t}')
    model.setObjective(pyscipopt.quicksum(costs), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    starts = [next(t for t in _legal_starts(data, i) if values[_x_name(i, t)] > 0.5)
              for i in range(data['num_jobs'])]
    return {'start_times': starts}


def model_from_solution(data, solution) -> dict:
    starts = solution['start_times']
    return {_x_name(i, t): int(t == starts[i])
            for i in range(data['num_jobs']) for t in _legal_starts(data, i)}