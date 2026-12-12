import math
import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'
_FIELDS = ('committed', 'dispatch_mw', 'spinning_reserve_mw')


def _size(value):
    if isinstance(value, (list, tuple)) or (isinstance(value, np.ndarray) and value.ndim > 0):
        return len(value)
    return -1


def _finite(value):
    return isinstance(value, (int, float, bool, np.integer, np.floating, np.bool_)) and math.isfinite(value)


def _le(left, right):
    return left <= right or left - right <= 1e-6 + 1e-6 * max(abs(left), abs(right))


def _equal(left, right):
    return _le(left, right) and _le(right, left)


def _item(values, index):
    return values[index] if index < _size(values) else None


def check_objects(data):
    errors = []
    curves = data.get('operating_cost_curves')
    n = data['num_resources']
    for g in range(max(n, _size(curves))):
        name = f'Operating cost curve for resource {g}'
        if g >= n:
            errors.append(f'{name} has no corresponding resource.')
            continue
        curve = _item(curves, g)
        if not isinstance(curve, dict):
            errors.append(f'{name} is missing or does not contain curve attributes.')
            continue
        problems = []
        if not _finite(curve.get('fixed_cost_at_minimum')):
            problems.append('missing or nonfinite fixed cost at minimum output')
        slopes = curve.get('marginal_costs')
        if _size(slopes) != 3 or not all(_finite(x) for x in slopes):
            problems.append('three finite segment marginal costs are required')
        points = curve.get('breakpoints_mw')
        if _size(points) != 4 or not all(_finite(x) for x in points):
            problems.append('four finite output breakpoints are required')
        else:
            if any(a >= b for a, b in zip(points, points[1:])):
                problems.append('the three successive segments must each have positive width')
            for point, field in ((points[0], 'minimum_output_mw'), (points[3], 'maximum_output_mw')):
                limit = _item(data.get(field), g)
                if not _finite(limit) or not _equal(point, limit):
                    problems.append(f'the endpoint must match the resource value of {field}')
        if problems:
            errors.append(name + ' has the following defects: ' + ', '.join(problems) + '.')
    return errors


def check_solution(data, solution):
    n, hours = data['num_resources'], data['num_hours']
    if not isinstance(solution, dict):
        return ['A solution must contain the three resource-by-hour matrices.']
    errors = []
    for field in _FIELDS:
        matrix = solution.get(field)
        if _size(matrix) != n:
            errors.append(f'{field} must contain exactly {n} resource rows.')
            continue
        for g, row in enumerate(matrix):
            if _size(row) != hours:
                errors.append(f'{field} for resource {g} must contain exactly {hours} hourly values.')
            else:
                for t, value in enumerate(row):
                    if not _finite(value):
                        errors.append(f'{field} for resource {g}, hour {t} must be a finite number.')
    if errors:
        return errors
    status, dispatch, reserve = (solution[key] for key in _FIELDS)
    for t in range(hours):
        power = math.fsum(dispatch[g][t] for g in range(n))
        if not _equal(power, data['net_load_mw'][t]):
            errors.append(f'Hour {t} dispatch of {power:g} MW does not equal net load.')
        spin = math.fsum(reserve[g][t] for g in range(n))
        if not _le(data['spinning_reserve_requirement_mw'][t], spin):
            errors.append(f'Hour {t} has insufficient total spinning reserve.')
    for g in range(n):
        initial = data['initial_state_hours'][g]
        previous_on = initial > 0
        age = abs(initial)
        previous_p = data['initial_output_mw'][g]
        for t in range(hours):
            where = f'Resource {g}, hour {t}'
            u = float(status[g][t])
            on = u >= 0.5
            p, r = float(dispatch[g][t]), float(reserve[g][t])
            if not _equal(u, int(on)):
                errors.append(f'{where} has a nonbinary commitment.')
            if not _le(0.0, p):
                errors.append(f'{where} has negative dispatch.')
            if not _le(0.0, r):
                errors.append(f'{where} has negative spinning reserve.')
            if on and not _le(data['minimum_output_mw'][g], p):
                errors.append(f'{where} dispatches below minimum online output.')
            if not on and not _le(p, 0.0):
                errors.append(f'{where} dispatches while offline.')
            if not _le(p + r, data['maximum_output_mw'][g] if on else 0.0):
                errors.append(f'{where} dispatch plus reserve exceeds online capacity.')
            if not _le(r, data['spinning_capacity_mw'][g] if on else 0.0):
                errors.append(f'{where} exceeds its spinning reserve limit.')
            if not _le(p - previous_p, data['ramp_up_mw_per_hour'][g]):
                errors.append(f'{where} exceeds its upward ramp limit.')
            if not _le(previous_p - p, data['ramp_down_mw_per_hour'][g]):
                errors.append(f'{where} exceeds its downward ramp limit.')
            if on != previous_on:
                if previous_on and age < data['minimum_up_hours'][g]:
                    errors.append(f'{where} shuts down before completing its minimum up time.')
                if not previous_on and age < data['minimum_down_hours'][g]:
                    errors.append(f'{where} starts before completing its minimum down time.')
                age = 0
            age += 1
            previous_on, previous_p = on, p
    return errors


def solution_objective(data, solution):
    costs = []
    for g in range(data['num_resources']):
        curve = data['operating_cost_curves'][g]
        points = curve['breakpoints_mw']
        previous_on = data['initial_state_hours'][g] > 0
        previous_p = data['initial_output_mw'][g]
        for t in range(data['num_hours']):
            on = solution['committed'][g][t] >= 0.5
            p = float(solution['dispatch_mw'][g][t])
            cost = data['ramping_cost'][g] * abs(p - previous_p)
            if on:
                cost += curve['fixed_cost_at_minimum']
                for k, rate in enumerate(curve['marginal_costs']):
                    used = max(0.0, min(p, points[k + 1]) - points[k])
                    cost += used * rate
            if on != previous_on:
                cost += data['startup_cost' if on else 'shutdown_cost'][g]
            costs.append(cost)
            previous_on, previous_p = on, p
    return math.fsum(costs)


def _fit(preferred, lower, upper, total, order):
    values = [min(hi, max(lo, x)) for x, lo, hi in zip(preferred, lower, upper)]
    difference = total - math.fsum(values)
    for g in order:
        if difference == 0.0:
            break
        change = min(upper[g] - values[g], max(lower[g] - values[g], difference))
        values[g] += change
        difference -= change
    return values


def _commitments(data, mode, rng):
    hours = data['num_hours']
    rows = []
    for g, initial in enumerate(data['initial_state_hours']):
        on, age = initial > 0, abs(initial)
        up, down = data['minimum_up_hours'][g], data['minimum_down_hours'][g]
        start, stop = 0, 0
        if mode == 1 and not on:
            stop = hours
        elif mode == 2 and rng.random() < 0.25:
            stop = hours
        elif mode == 3 and hours and rng.random() < 0.45:
            start = rng.randrange(hours)
            stop = min(hours, rng.randint(start + 1, hours) + max(0, down - 1))
        row = []
        for t in range(hours):
            wanted = not (start <= t < stop)
            if on != wanted and age >= (up if on else down):
                on, age = wanted, 0
            row.append(int(on))
            age += 1
        rows.append(row)
    return rows


def _candidate(data, rng, mode, jitter):
    n, hours = data['num_resources'], data['num_hours']
    status = _commitments(data, mode, rng)
    minimum, maximum = data['minimum_output_mw'], data['maximum_output_mw']
    spin = data['spinning_capacity_mw']
    up, down = data['ramp_up_mw_per_hour'], data['ramp_down_mw_per_hour']
    lower = [[minimum[g] * u for u in row] for g, row in enumerate(status)]
    upper = [[maximum[g] * u for u in row] for g, row in enumerate(status)]
    for g in range(n):
        for t in range(hours - 2, -1, -1):
            lower[g][t] = max(lower[g][t], lower[g][t + 1] - up[g])
            upper[g][t] = min(upper[g][t], upper[g][t + 1] + down[g])
    previous = list(data['initial_output_mw'])
    dispatch = [[] for _ in range(n)]
    reserve = [[] for _ in range(n)]
    weights = [1.0 + rng.uniform(-jitter, jitter) for _ in range(n)]
    order = list(range(n))
    zeros = [0.0] * n
    for t in range(hours):
        load = data['net_load_mw'][t]
        required = data['spinning_reserve_requirement_mw'][t]
        lo = [max(lower[g][t], previous[g] - down[g]) for g in range(n)]
        hi = [min(upper[g][t], previous[g] + up[g]) for g in range(n)]
        if any(not _le(a, b) for a, b in zip(lo, hi)):
            return None
        hi = [max(a, b) for a, b in zip(lo, hi)]
        if not _le(math.fsum(lo), load) or not _le(load, math.fsum(hi)):
            return None
        online_max = [maximum[g] * status[g][t] for g in range(n)]
        floor = [minimum[g] * status[g][t] for g in range(n)]
        spans = [weights[g] * (online_max[g] - floor[g]) for g in range(n)]
        span = math.fsum(spans)
        fraction = (load - math.fsum(floor)) / span if span else 0.0
        preferred = [a + fraction * b for a, b in zip(floor, spans)]
        rng.shuffle(order)
        p = _fit(preferred, lo, hi, load, order)
        available = [max(0.0, min(spin[g], online_max[g] - p[g])) for g in range(n)]
        if not _le(required, math.fsum(available)):
            # Dispatch up to these levels consumes no eligible spinning reserve.
            knees = [online_max[g] - spin[g] for g in range(n)]
            p = _fit(knees, lo, hi, load, order)
            available = [max(0.0, min(spin[g], online_max[g] - p[g])) for g in range(n)]
        total = math.fsum(available)
        if not _le(required, total):
            return None
        rng.shuffle(order)
        target = min(total, required + rng.random() * max(0.0, total - required))
        r = _fit(zeros, zeros, available, target, order)
        for g in range(n):
            dispatch[g].append(p[g])
            reserve[g].append(r[g])
        previous = p
    return {'committed': status, 'dispatch_mw': dispatch, 'spinning_reserve_mw': reserve}


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    results = []
    for attempt in range(max(24, 8 * count)):
        mode = attempt % 4
        jitter = 0.0 if attempt % 8 == 0 else rng.uniform(0.02, 0.8)
        candidate = _candidate(data, rng, mode, jitter)
        if candidate is not None and not check_solution(data, candidate) and candidate not in results:
            results.append(candidate)
            if len(results) == count:
                break
    return results
