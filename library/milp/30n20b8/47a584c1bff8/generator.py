import random
import pyscipopt


parameter_schema = [
    {'name': 'num_jobs', 'type': 'integer', 'default': 30, 'minimum': 8, 'maximum': 240, 'role': 'size', 'description': 'Number of jobs performed during one plant shutdown.'},
    {'name': 'calendar', 'type': 'integer', 'default': 5, 'minimum': 1, 'maximum': 5, 'role': 'difficulty', 'description': 'Selects calendar C1 through C5. Reuse the same seed and network setting across calendars to retain identical jobs and precedences.'},
    {'name': 'dense_network', 'type': 'boolean', 'default': True, 'minimum': False, 'maximum': True, 'role': 'difficulty', 'description': 'Use 2N precedence edges when true and round(1.4N) edges when false, where N is the number of jobs.'}
]

DATA_FIELDS = {
    'num_jobs': 'Number of jobs, numbered from zero in topological order.',
    'num_resources': 'Number of workforce trades, numbered from zero.',
    'num_modes': 'num_modes[j] is the number of local execution modes for job j, numbered from zero.',
    'precedence_edges': 'Each [i,j] is a directed handoff from predecessor job i to successor job j.',
    'job_resource_types': 'job_resource_types[j] is the trade identifier required by job j in every mode, with 0 for fitters and 1 for inspection technicians.',
    'processing_times': 'processing_times[j][m] is the uninterrupted duration of job j in mode m, in project time units.',
    'resource_demands': 'resource_demands[j][m] is the number of workers of the required trade occupied by job j in mode m.',
    'availability_periods': 'availability_periods[k] lists the full [a,b] shifts of trade k opening before the deadline, in chronological order and project time units, with working slots a through b-1.',
    'unit_capacity_costs': 'unit_capacity_costs[k] is the project-wide hiring cost in cost units per worker of trade k.',
    'time_horizon': 'The integer project deadline in time units from project start at zero.'
}

SOLUTION_FIELDS = {
    'start_times': 'start_times[j] is the integer time at which job j begins, in project time units.',
    'selected_modes': 'selected_modes[j] is the zero-based local mode identifier chosen for job j.',
    'resource_capacities': 'resource_capacities[k] is the integer number of workers hired for trade k across all shifts.'
}


def _earliest_schedule(data, predecessors, mode, length, cycle, offsets):
    starts = []
    finishes = []
    for j, parents in enumerate(predecessors):
        offset = offsets[data['job_resource_types'][j]]
        duration = data['processing_times'][j][mode]
        ready = max((finishes[i] for i in parents), default=0)
        start = max(ready, offset)
        opening = offset + ((start - offset) // cycle) * cycle
        if start + duration > opening + length:
            start = opening + cycle
        starts.append(start)
        finishes.append(start + duration)
    return starts, finishes


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_jobs'])
    calendar = int(profile['calendar'])
    dense = profile['dense_network']
    if n <= 30:
        width = (n + 5) // 6
    elif n <= 50:
        width = 6
    else:
        width = (6 * n + 49) // 50
    stages = (n + width - 1) // width
    edges = [[j - width, j] for j in range(width, n)]
    candidates = [[i, j] for j in range(n) for i in range((j // width) * width) if i != j - width]
    target = 2 * n if dense else (7 * n + 2) // 5
    edges.extend(rng.sample(candidates, target - len(edges)))
    edges.sort()
    predecessors = [[] for _ in range(n)]
    for i, j in edges:
        predecessors[j].append(i)

    trades = [0] * n
    outer_third = (stages + 1) // 3
    for stage in range(stages):
        jobs = list(range(stage * width, min(n, (stage + 1) * width)))
        rng.shuffle(jobs)
        predominant = int(outer_third <= stage < stages - outer_third)
        h = len(jobs)
        count = min((2 * h + 2) // 3, h - 1) if h >= 2 else 1
        for rank, j in enumerate(jobs):
            trades[j] = predominant if rank < count else 1 - predominant

    data = {
        'num_jobs': n, 'num_resources': 2, 'num_modes': [3] * n,
        'precedence_edges': edges, 'job_resource_types': trades,
        'processing_times': [sorted(rng.sample(range(5, 13), 3), reverse=True) for _ in range(n)],
        'resource_demands': [[1, 2, 3] for _ in range(n)],
        'unit_capacity_costs': [100, 51]
    }
    length, gap, offset = [[60, 60, 0], [60, 20, 40], [60, 60, 60], [20, 5, 0], [20, 5, 10]][calendar - 1]
    cycle = length + gap
    offsets = [0, offset]
    starts, fast_ends = _earliest_schedule(data, predecessors, 2, length, cycle, offsets)
    _, slow_ends = _earliest_schedule(data, predecessors, 0, length, cycle, offsets)
    deadline = (max(fast_ends) + max(slow_ends)) // 2
    data['time_horizon'] = deadline
    data['availability_periods'] = [
        [[a, a + length] for a in range(first, deadline, cycle)] for first in offsets
    ]

    modes = [2] * n
    loads = [[0] * deadline for _ in offsets]
    for j, k in enumerate(trades):
        for u in range(starts[j], fast_ends[j]):
            loads[k][u] += data['resource_demands'][j][modes[j]]
    schedule = {'start_times': starts, 'selected_modes': modes, 'resource_capacities': [max(row) for row in loads]}
    data['feasibility_witness'] = model_from_solution(data, schedule)
    return data


def _choices(data, j):
    k = data['job_resource_types'][j]
    for m in range(data['num_modes'][j]):
        duration = data['processing_times'][j][m]
        for a, b in data['availability_periods'][k]:
            last = min(b, data['time_horizon']) - duration
            for t in range(max(0, a), last + 1):
                yield m, t


def _x_name(j, m, t):
    return f'x_{j}_{m}_{t}'


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('turnaround')
    total = pyscipopt.quicksum
    jobs = range(data['num_jobs'])
    trades = range(data['num_resources'])
    deadline = data['time_horizon']
    starts = [model.addVar(name=f'S_{j}', vtype='I', lb=0, ub=deadline) for j in jobs]
    finishes = [model.addVar(name=f'C_{j}', vtype='I', lb=0, ub=deadline) for j in jobs]
    upper = [0 for _ in trades]
    for j, k in enumerate(data['job_resource_types']):
        upper[k] += max(data['resource_demands'][j])
    capacities = [model.addVar(name=f'R_{k}', vtype='I', lb=0, ub=upper[k]) for k in trades]
    slot_terms = [[[] for _ in range(deadline)] for _ in trades]
    for j in jobs:
        k = data['job_resource_types'][j]
        choices = []
        start_terms = []
        finish_terms = []
        for m, t in _choices(data, j):
            finish = t + data['processing_times'][j][m]
            x = model.addVar(name=_x_name(j, m, t), vtype='B', lb=0, ub=1)
            choices.append(x)
            start_terms.append(t * x)
            finish_terms.append(finish * x)
            demand = data['resource_demands'][j][m] * x
            for u in range(t, finish):
                slot_terms[k][u].append(demand)
        if choices:
            model.addCons(total(choices) == 1, name=f'assign_{j}')
            model.addCons(total(start_terms) == starts[j], name=f'start_{j}')
            model.addCons(total(finish_terms) == finishes[j], name=f'finish_{j}')
        else:
            model.addCons(starts[j] <= -1, name=f'assign_{j}')
    for i, j in data['precedence_edges']:
        model.addCons(finishes[i] <= starts[j], name=f'precedence_{i}_{j}')
    for k in trades:
        for u, terms in enumerate(slot_terms[k]):
            if terms:
                model.addCons(total(terms) <= capacities[k], name=f'capacity_{k}_{u}')
    model.setObjective(total(data['unit_capacity_costs'][k] * capacities[k] for k in trades), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    starts = []
    modes = []
    for j in range(data['num_jobs']):
        m, t = next((m, t) for m, t in _choices(data, j) if values[_x_name(j, m, t)] > 0.5)
        starts.append(t)
        modes.append(m)
    capacities = [int(round(values[f'R_{k}'])) for k in range(data['num_resources'])]
    return {'start_times': starts, 'selected_modes': modes, 'resource_capacities': capacities}


def model_from_solution(data, solution) -> dict:
    values = {f'R_{k}': workers for k, workers in enumerate(solution['resource_capacities'])}
    for j in range(data['num_jobs']):
        start = solution['start_times'][j]
        mode = solution['selected_modes'][j]
        values[f'S_{j}'] = start
        values[f'C_{j}'] = start + data['processing_times'][j][mode]
        for m, t in _choices(data, j):
            values[_x_name(j, m, t)] = int(m == mode and t == start)
    return values
