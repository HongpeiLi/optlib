import math
import random

OBJECTIVE_SENSE = 'minimize'


def _sequence(value):
    return isinstance(value, (list, tuple))


def _at(values, index):
    if _sequence(values) and 0 <= index < len(values):
        return values[index]
    return None


def _number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _count(value):
    return type(value) is int and value >= 0


def _le(left, right):
    return left <= right or left - right <= 1e-6 + 1e-6 * max(abs(left), abs(right))


def _integer(value):
    if not _number(value):
        return None
    nearest = round(value)
    if abs(value - nearest) <= 1e-6 + 1e-6 * max(abs(value), abs(nearest)):
        return nearest
    return None


def _graph(n, edges):
    successors = [[] for _ in range(n)]
    indegree = [0] * n
    for i, j in edges:
        successors[i].append(j)
        indegree[j] += 1
    order = [j for j in range(n) if indegree[j] == 0]
    cursor = 0
    while cursor < len(order):
        i = order[cursor]
        cursor += 1
        for j in successors[i]:
            indegree[j] -= 1
            if indegree[j] == 0:
                order.append(j)
    return successors, order


def check_objects(data):
    errors = []
    n = data.get('num_jobs')
    k_count = data.get('num_resources')
    job_fields = ('job_resource_types', 'num_modes', 'processing_times', 'resource_demands')
    if not _count(n):
        errors.append('The job count is missing or invalid, so the job set cannot be verified.')
        n = max((len(data[f]) for f in job_fields if _sequence(data.get(f))), default=0)
    if not _count(k_count):
        errors.append('The resource count is missing or invalid, so the resource types cannot be verified.')
        calendars = data.get('availability_periods')
        k_count = len(calendars) if _sequence(calendars) else 0
    for field in job_fields:
        rows = data.get(field)
        if _sequence(rows):
            for j in range(n, len(rows)):
                errors.append(f'{field} contains a record for undeclared job {j}.')
    for j in range(n):
        resource = _at(data.get('job_resource_types'), j)
        if not _count(resource) or resource >= k_count:
            errors.append(f'Job {j} needs one valid resource type shared by all its modes.')
        durations = _at(data.get('processing_times'), j)
        demands = _at(data.get('resource_demands'), j)
        mode_count = _at(data.get('num_modes'), j)
        observed = max(len(durations) if _sequence(durations) else 0, len(demands) if _sequence(demands) else 0)
        if not _count(mode_count):
            errors.append(f'Job {j} has no valid mode count with which to verify its modes.')
            mode_count = observed
        if mode_count == 0:
            errors.append(f'Job {j} has no available execution mode.')
        valid = []
        for m in range(max(mode_count, observed)):
            if m >= mode_count:
                errors.append(f'Job {j} mode {m} is outside its declared mode set.')
                continue
            duration = _at(durations, m)
            demand = _at(demands, m)
            if not (_number(duration) and duration > 0 and _number(demand) and demand > 0):
                errors.append(f'Job {j} mode {m} needs a positive processing time and a positive demand for its resource type.')
            else:
                valid.append((m, demand, duration))
        conflicts = {}
        for pos, (m, demand, duration) in enumerate(valid):
            for other, other_demand, other_duration in valid[:pos]:
                if ((demand > other_demand and duration >= other_duration) or
                        (other_demand > demand and other_duration >= duration)):
                    conflicts[m] = other
                    conflicts[other] = m
        for m, other in sorted(conflicts.items()):
            errors.append(f'Job {j} mode {m} conflicts with mode {other}: the higher demand must give a shorter duration.')
    edges = data.get('precedence_edges')
    valid_edges = []
    if not _sequence(edges):
        errors.append('The precedence graph lacks its edge list, so acyclicity cannot be verified.')
    else:
        for pos, edge in enumerate(edges):
            if not (_sequence(edge) and len(edge) == 2 and all(_count(v) and v < n for v in edge)):
                errors.append(f'Precedence graph edge {pos} must connect two declared jobs in predecessor-successor order.')
            else:
                valid_edges.append(edge)
        _, order = _graph(n, valid_edges)
        if len(order) != n:
            errors.append('The precedence graph contains a directed cycle.')
    calendars = data.get('availability_periods')
    if _sequence(calendars):
        for k in range(k_count, len(calendars)):
            errors.append(f'Calendar {k} has no declared resource type.')
    for k in range(k_count):
        shifts = _at(calendars, k)
        if not _sequence(shifts):
            errors.append(f'Calendar {k} lacks the shift list needed to check its endpoints and ordering.')
            continue
        previous_end = None
        for pos, shift in enumerate(shifts):
            if not (_sequence(shift) and len(shift) == 2 and all(_number(v) for v in shift)):
                errors.append(f'Calendar {k} shift {pos} needs two finite endpoints.')
                previous_end = None
                continue
            opening, closing = shift
            if opening >= closing:
                errors.append(f'Calendar {k} shift {pos} must start strictly before it ends.')
            if previous_end is not None and opening <= previous_end:
                errors.append(f'Calendar {k} shift {pos} must start strictly after shift {pos - 1} ends.')
            previous_end = closing
    return errors


def _vector(solution, field, size, errors):
    values = solution.get(field) if isinstance(solution, dict) else None
    if not _sequence(values) or len(values) != size:
        errors.append(f'{field} must contain exactly {size} entries.')
    result = []
    for index in range(size):
        value = _integer(_at(values, index))
        if value is None or value < 0:
            errors.append(f'{field}[{index}] must be a nonnegative integer.')
            value = None
        result.append(value)
    return result


def _add_interval(events, start, end, demand):
    events[start] = events.get(start, 0) + demand
    events[end] = events.get(end, 0) - demand


def _peak(events):
    load = 0
    peak = 0
    peak_time = None
    for time in sorted(events):
        load += events[time]
        if load > peak:
            peak, peak_time = load, time
    return peak, peak_time


def check_solution(data, solution):
    errors = []
    n, resources = data['num_jobs'], data['num_resources']
    starts = _vector(solution, 'start_times', n, errors)
    modes = _vector(solution, 'selected_modes', n, errors)
    capacities = _vector(solution, 'resource_capacities', resources, errors)
    ends = [None] * n
    events = [{} for _ in range(resources)]
    for j in range(n):
        mode = modes[j]
        if mode is None:
            continue
        if mode >= data['num_modes'][j]:
            errors.append(f'Job {j} has no mode {mode}.')
            continue
        start = starts[j]
        if start is None:
            continue
        k = data['job_resource_types'][j]
        end = start + data['processing_times'][j][mode]
        ends[j] = end
        if not _le(end, data['time_horizon']):
            errors.append(f'Job {j} finishes at {end}, past the deadline.')
        if not any(_le(a, start) and _le(end, b) for a, b in data['availability_periods'][k]):
            errors.append(f'Job {j} does not fit in a single shift of resource {k}.')
        _add_interval(events[k], start, end, data['resource_demands'][j][mode])
    for i, j in data['precedence_edges']:
        if ends[i] is not None and starts[j] is not None and not _le(ends[i], starts[j]):
            errors.append(f'Job {j} starts at {starts[j]} before predecessor {i} finishes at {ends[i]}.')
    for k, capacity in enumerate(capacities):
        peak, time = _peak(events[k])
        if capacity is not None and not _le(peak, capacity):
            errors.append(f'Resource {k} needs {peak} units at time {time}, exceeding capacity {capacity}.')
    return errors


def solution_objective(data, solution):
    return float(math.fsum(data['unit_capacity_costs'][k] * solution['resource_capacities'][k] for k in range(data['num_resources'])))


def _windows(shifts, duration, ready, deadline):
    for opening, closing in shifts:
        first = math.ceil(max(0, ready, opening))
        last = math.floor(min(closing, deadline) - duration)
        if first <= last:
            yield first, last


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    n, resources = data['num_jobs'], data['num_resources']
    successors, order = _graph(n, data['precedence_edges'])
    if len(order) != n:
        return []
    durations = data['processing_times']
    demands = data['resource_demands']
    types = data['job_resource_types']
    calendars = data['availability_periods']
    deadline = data['time_horizon']
    ready = [0] * n
    for j in order:
        shortest = min(durations[j][m] for m in range(data['num_modes'][j]))
        window = next(_windows(calendars[types[j]], shortest, ready[j], deadline), None)
        if window is None:
            return []
        end = window[0] + shortest
        for child in successors[j]:
            ready[child] = max(ready[child], end)
    results = []
    seen = set()
    for attempt in range(4 * count + 4):
        starts = [0] * n
        modes = [0] * n
        events = [{} for _ in range(resources)]
        for j in reversed(order):
            k = types[j]
            latest_end = min((starts[child] for child in successors[j]), default=deadline)
            options = []
            for mode in range(data['num_modes'][j]):
                windows = list(_windows(calendars[k], durations[j][mode], ready[j], latest_end))
                if windows:
                    options.append((mode, windows))
            mode, windows = rng.choice(options)
            first, last = rng.choice(windows)
            start = rng.randint(first, last)
            starts[j], modes[j] = start, mode
            _add_interval(events[k], start, start + durations[j][mode], demands[j][mode])
        capacities = [math.ceil(_peak(row)[0]) for row in events]
        key = (tuple(starts), tuple(modes), tuple(capacities))
        if key in seen:
            if attempt < 2 * count or resources == 0:
                continue
            k = rng.randrange(resources)
            while key in seen:
                capacities[k] += 1
                key = (tuple(starts), tuple(modes), tuple(capacities))
        candidate = {'start_times': starts, 'selected_modes': modes, 'resource_capacities': capacities}
        if not check_solution(data, candidate):
            seen.add(key)
            results.append(candidate)
            if len(results) == count:
                break
    return results
