import math
import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'
ATOL = 1e-6
RTOL = 1e-6


def _close(a, b):
    return np.abs(a - b) <= ATOL + RTOL * np.maximum(np.abs(a), np.abs(b))


def _item(data, field, index):
    values = data.get(field)
    if isinstance(values, (list, tuple, np.ndarray)):
        try:
            return values[index]
        except (IndexError, TypeError):
            pass
    return None


def _number(value):
    if isinstance(value, (bool, np.bool_)):
        return False
    return isinstance(value, (int, float, np.integer, np.floating)) and math.isfinite(value)


def _integer(value):
    return _number(value) and int(value) == value


def _positive_vector(value, size):
    if not _integer(size) or size < 1 or not isinstance(value, (list, tuple, np.ndarray)):
        return False
    try:
        return len(value) == size and all(_integer(x) and x > 0 for x in value)
    except TypeError:
        return False


def check_objects(data):
    issues = []
    horizon = data.get('num_periods')
    resources = data.get('num_resources')
    if resources is None and isinstance(data.get('resources'), (list, tuple)):
        resources = len(data['resources'])
    valid_horizon = _integer(horizon) and horizon > 0
    for j, name in enumerate(data.get('tasks', ())):
        duration = _item(data, 'task_durations', j)
        if not (valid_horizon and _integer(duration) and 1 <= duration <= horizon):
            issues.append(f'Task {name} needs an integer duration between one period and one day.')
        boundaries = [_item(data, field, j) for field in ('earliest_starts', 'latest_ends')]
        if not (valid_horizon and all(_integer(t) and 0 <= t <= horizon for t in boundaries)):
            issues.append(f'Task {name} needs integer release and deadline boundaries within the day.')
        if not _positive_vector(_item(data, 'resource_needs', j), resources):
            issues.append(f'Task {name} needs a positive integer demand for each resource.')
        power = _item(data, 'task_power_w', j)
        if not (_integer(power) and power >= 0):
            issues.append(f'Task {name} needs one constant nonnegative integer power in watts.')
    for m, name in enumerate(data.get('servers', ())):
        if not _positive_vector(_item(data, 'server_capacities', m), resources):
            issues.append(f'Server {name} needs a positive integer capacity for each resource.')
        idle = _item(data, 'idle_power_w', m)
        if not (_integer(idle) and idle >= 0):
            issues.append(f'Server {name} needs a nonnegative integer idle power in watts.')
        for field, label in (('startup_costs', 'start-up'), ('shutdown_costs', 'shut-down')):
            cost = _item(data, field, m)
            if not (_number(cost) and cost >= 0):
                issues.append(f'Server {name} needs a fixed nonnegative {label} charge in euros.')
    return issues


def _binary_field(solution, field, shape, issues):
    try:
        array = np.asarray(solution[field])
    except (KeyError, TypeError, ValueError, OverflowError):
        issues.append(f'{field} must be a binary array of shape {shape}.')
        return None
    if array.shape != shape or array.dtype.kind not in 'biuf':
        issues.append(f'{field} must be a numeric binary array of shape {shape}.')
        return None
    if array.dtype.kind != 'b':
        valid = np.isfinite(array) & (_close(array, 0.0) | _close(array, 1.0))
        if not np.all(valid):
            index = np.unravel_index(int(np.argmin(valid)), shape)
            location = ', '.join(str(int(i)) for i in index)
            issues.append(f'{field}[{location}] must be finite and binary.')
            return None
    return array


def _transitions(on):
    before = np.zeros_like(on, dtype=bool)
    after = np.zeros_like(on, dtype=bool)
    before[:, 1:] = on[:, :-1]
    after[:, :-1] = on[:, 1:]
    return on & ~before, on & ~after


def check_solution(data, solution):
    issues = []
    jobs = int(data['num_tasks'])
    machines = int(data['num_servers'])
    horizon = int(data['num_periods'])
    resources = int(data['num_resources'])
    shape = (machines, horizon)
    starts = _binary_field(solution, 'task_starts', (jobs, machines, horizon), issues)
    running = _binary_field(solution, 'server_running', shape, issues)
    startups = _binary_field(solution, 'server_startups', shape, issues)
    shutdowns = _binary_field(solution, 'server_shutdowns', shape, issues)
    on = None if running is None else running > 0.5
    if on is not None:
        expected_up, expected_down = _transitions(on)
        for field, values, expected in (('server_startups', startups, expected_up), ('server_shutdowns', shutdowns, expected_down)):
            if values is not None:
                for m, t in zip(*np.nonzero((values > 0.5) != expected)):
                    issues.append(f'{field}[{m}, {t}] must be {int(expected[m, t])} for the adjacent server states.')
    if starts is None:
        return issues
    changes = np.zeros((machines, horizon + 1, resources), dtype=np.float64)
    for j in range(jobs):
        rows, times = np.nonzero(starts[j] > 0.5)
        total = np.sum(starts[j], dtype=np.float64)
        if len(times) != 1 or not _close(total, 1.0):
            issues.append(f'Task {j} must start exactly once across all servers and periods.')
        duration = int(data['task_durations'][j])
        demand = np.asarray(data['resource_needs'][j], dtype=np.float64)
        for m, t in zip(rows, times):
            end = int(t) + duration
            if t < data['earliest_starts'][j]:
                issues.append(f'Task {j} starts before release on server {m} at period {t}.')
            if end > data['latest_ends'][j] or end > horizon:
                issues.append(f'Task {j} starting at {t} finishes at {end}, beyond its deadline or the day.')
            stop = min(end, horizon)
            changes[m, t] += demand
            changes[m, stop] -= demand
            if on is not None and not np.all(on[m, t:stop]):
                first_off = int(t) + int(np.argmin(on[m, t:stop]))
                issues.append(f'Server {m} is off in period {first_off} during uninterrupted execution of task {j}.')
    load = np.cumsum(changes[:, :horizon], axis=1)
    capacity = np.asarray(data['server_capacities'], dtype=np.float64).reshape(machines, 1, resources)
    for m, t, r in zip(*np.nonzero((load > capacity) & ~_close(load, capacity))):
        issues.append(f'Server {m} exceeds capacity for resource {r} in period {t} with load {load[m, t, r]:g} and capacity {capacity[m, 0, r]:g}.')
    return issues


def solution_objective(data, solution):
    horizon = int(data['num_periods'])
    prices = np.asarray(data['forecast_prices'], dtype=np.float64)
    prefix = np.zeros(horizon + 1, dtype=np.float64)
    np.cumsum(prices, out=prefix[1:])
    periods = np.arange(horizon)
    energy_terms = []
    for j in range(data['num_tasks']):
        duration = int(data['task_durations'][j])
        interval_price = prefix[np.minimum(periods + duration, horizon)] - prefix[:-1]
        starts_by_period = np.sum(solution['task_starts'][j], axis=0, dtype=np.float64)
        energy_terms.append(float(data['task_power_w'][j]) * float(starts_by_period @ interval_price))
    charges = []
    for m in range(data['num_servers']):
        running = np.asarray(solution['server_running'][m], dtype=np.float64)
        energy_terms.append(float(data['idle_power_w'][m]) * float(running @ prices))
        for field, cost in (('server_startups', 'startup_costs'), ('server_shutdowns', 'shutdown_costs')):
            events = np.sum(solution[field][m], dtype=np.float64)
            charges.append(float(events) * float(data[cost][m]))
    return float(math.fsum(energy_terms) * (data['period_minutes'] / 60000.0) + math.fsum(charges))


def _place_tasks(data, rng, attempt):
    machines = int(data['num_servers'])
    horizon = int(data['num_periods'])
    capacity = np.asarray(data['server_capacities'], dtype=np.float64).reshape(machines, data['num_resources'])
    remaining = np.repeat(capacity[:, None, :], horizon, axis=1)
    jobs = int(data['num_tasks'])
    needs = np.asarray(data['resource_needs'], dtype=np.float64)
    priority = []
    for j in range(jobs):
        duration = int(data['task_durations'][j])
        slack = int(data['latest_ends'][j]) - duration - int(data['earliest_starts'][j])
        compatible = int(np.count_nonzero(np.all(capacity >= needs[j], axis=1)))
        if not compatible or slack < 0:
            return None
        volume = duration * float(np.sum(needs[j]))
        key = (slack + 1) * compatible / (volume ** 0.5)
        priority.append((key * rng.uniform(0.65, 1.45), rng.random(), j))
    placement = [None] * jobs
    for _, _, j in sorted(priority):
        duration = int(data['task_durations'][j])
        first = max(0, int(data['earliest_starts'][j]))
        end = min(horizon, int(data['latest_ends'][j]))
        if end - first < duration:
            return None
        free = remaining[:, first:end, :]
        fits = np.all(free >= needs[j], axis=2)
        # A start fits exactly when its interval contains zero overloaded periods.
        blocked = np.zeros((machines, fits.shape[1] + 1), dtype=int)
        np.cumsum(~fits, axis=1, out=blocked[:, 1:])
        rows, offsets = np.nonzero(blocked[:, duration:] == blocked[:, :-duration])
        if not len(rows):
            return None
        sample = rng.sample(range(len(rows)), min(12, len(rows)))
        if attempt % 3 == 2:
            choice = sample[0]
        else:
            def score(i):
                m, offset = rows[i], offsets[i]
                room = (free[m, offset:offset + duration] - needs[j]) / capacity[m]
                return float(np.min(room))
            choose = max if attempt % 3 == 0 else min
            choice = choose(sample, key=score)
        m, t = int(rows[choice]), first + int(offsets[choice])
        remaining[m, t:t + duration] -= needs[j]
        placement[j] = (m, t)
    return placement


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    jobs = int(data['num_tasks'])
    machines = int(data['num_servers'])
    horizon = int(data['num_periods'])
    results = []
    seen = set()
    previous = None
    for attempt in range(max(48, 8 * count)):
        placement = _place_tasks(data, rng, attempt)
        if placement is None:
            if previous is None:
                continue
            placement = previous
        required = np.zeros((machines, horizon), dtype=bool)
        for j, (m, t) in enumerate(placement):
            required[m, t:t + int(data['task_durations'][j])] = True
        on = required.copy()
        if results or attempt % 2:
            idle_probability = rng.random()
            for m, t in zip(*np.nonzero(~required)):
                on[m, t] = rng.random() < idle_probability
        signature = (tuple(placement), on.tobytes())
        if signature in seen:
            continue
        starts = np.zeros((jobs, machines, horizon), dtype=np.uint8)
        for j, (m, t) in enumerate(placement):
            starts[j, m, t] = 1
        up, down = _transitions(on)
        candidate = {'task_starts': starts.tolist(), 'server_running': on.astype(int).tolist(), 'server_startups': up.astype(int).tolist(), 'server_shutdowns': down.astype(int).tolist()}
        if not check_solution(data, candidate):
            results.append(candidate)
            seen.add(signature)
            previous = placement
            if len(results) == count:
                break
    return results
