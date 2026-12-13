import math
import random

OBJECTIVE_SENSE = 'minimize'


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _exceeds(a, b):
    return a - b > 1e-6 + 1e-6 * max(abs(a), abs(b))


def _bounds(data, i):
    first = max(0, data['release_dates'][i])
    last = min(data['time_horizon'], data['due_dates'][i]) - data['job_durations'][i]
    return first, last


def check_objects(data):
    capacity = data.get('machine_capacity')
    if not _finite(capacity):
        return ['Machine 1 requires a finite machine_capacity to check its minimum of 2 units.']
    if _exceeds(2, capacity):
        return ['Machine 1 has fewer than 2 capacity units.']
    return []


def check_solution(data, solution):
    n = data['num_jobs']
    starts = solution.get('start_times') if isinstance(solution, dict) else None
    if not isinstance(starts, (list, tuple)):
        return ['Provide one start time for each job in the start_times array.']
    violations = []
    if len(starts) != n:
        violations.append(f'Expected one start for each of {n} jobs, received {len(starts)} entries.')
    events = {}
    horizon = data['time_horizon']
    for i in range(min(n, len(starts))):
        value = starts[i]
        if not _finite(value):
            violations.append(f'Job {i + 1} requires a finite integer start time.')
            continue
        start = round(value)
        if _exceeds(max(value, start), min(value, start)):
            violations.append(f'Job {i + 1} has a noninteger start time.')
            continue
        first, last = _bounds(data, i)
        if _exceeds(first, start) or _exceeds(start, last):
            violations.append(f'Job {i + 1} starts at {start}, outside its permitted range [{first}, {last}].')
        finish = start + data['job_durations'][i]
        left = max(0, start)
        right = min(horizon + 1, finish)
        if left < right:
            demand = data['job_sizes'][i]
            events[left] = events.get(left, 0) + demand
            events[right] = events.get(right, 0) - demand
    load = 0
    capacity = data['machine_capacity']
    for time in sorted(events):
        load += events[time]
        if _exceeds(load, capacity):
            violations.append(f'At time {time}, running jobs use {load} units of the {capacity} available.')
            break
    return violations


def solution_objective(data, solution):
    starts = solution['start_times']
    return math.fsum(data['weights'][i] * (starts[i] - data['release_dates'][i])
                     for i in range(data['num_jobs']))


def _update_load(data, load, i, start, sign):
    delta = sign * data['job_sizes'][i]
    if delta:
        for t in range(start, start + data['job_durations'][i]):
            load[t] += delta


def _available(data, load, i):
    first, last = _bounds(data, i)
    if first > last:
        return []
    duration = data['job_durations'][i]
    demand = data['job_sizes'][i]
    if duration == 0 or demand == 0:
        return list(range(first, last + 1))
    capacity = data['machine_capacity']
    available = []
    run = 0
    for t in range(last + duration - 1, first - 1, -1):
        if _exceeds(load[t] + demand, capacity):
            run = 0
        else:
            run += 1
            if run >= duration:
                available.append(t)
    return available


def _witness_starts(data):
    witness = data.get('feasibility_witness')
    if not isinstance(witness, dict):
        return None
    starts = []
    for i in range(data['num_jobs']):
        first, last = _bounds(data, i)
        chosen = []
        for t in range(first, last + 1):
            value = witness.get(f'x_{i + 1}_{t}', 0)
            if _finite(value) and not _exceeds(max(value, 1), min(value, 1)):
                chosen.append(t)
        if len(chosen) != 1:
            return None
        starts.append(chosen[0])
    if check_solution(data, {'start_times': starts}):
        return None
    return starts


def _search(data, rng, budget, record):
    n = data['num_jobs']
    order = list(range(n))
    rng.shuffle(order)
    starts = [None] * n
    load = [0] * data['time_horizon']
    stack = []
    for _ in range(budget):
        job = None
        options = None
        for i in order:
            if starts[i] is not None:
                continue
            domain = _available(data, load, i)
            if options is None or len(domain) < len(options):
                job, options = i, domain
                if not domain:
                    break
        if job is None:
            if record(starts):
                return True
        elif options:
            rng.shuffle(options)
            stack.append((job, iter(options)))
        while stack:
            i, choices = stack[-1]
            if starts[i] is not None:
                _update_load(data, load, i, starts[i], -1)
                starts[i] = None
            start = next(choices, None)
            if start is None:
                stack.pop()
                continue
            starts[i] = start
            _update_load(data, load, i, start, 1)
            break
        else:
            return True
    return False


def random_solutions(data, seed, count):
    if count <= 0 or check_objects(data):
        return []
    rng = random.Random(seed)
    results = []
    seen = set()

    def record(starts):
        key = tuple(starts)
        if key not in seen:
            candidate = {'start_times': list(starts)}
            if not check_solution(data, candidate):
                seen.add(key)
                results.append(candidate)
        return len(results) >= count

    base = _witness_starts(data)
    if base is not None:
        starts = base.copy()
        order = list(range(data['num_jobs']))
        load = [0] * data['time_horizon']
        for i in order:
            _update_load(data, load, i, starts[i], 1)
        misses = 0
        while misses < 4:
            rng.shuffle(order)
            for i in order:
                _update_load(data, load, i, starts[i], -1)
                starts[i] = rng.choice(_available(data, load, i))
                _update_load(data, load, i, starts[i], 1)
            previous = len(results)
            if record(starts):
                return results
            misses = misses + 1 if len(results) == previous else 0
        if record(base):
            return results
    budget = max(2000, 20 * (data['num_jobs'] + count))
    for _ in range(4):
        if _search(data, rng, budget, record):
            break
    return results