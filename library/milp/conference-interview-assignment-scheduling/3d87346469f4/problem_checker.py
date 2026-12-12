import itertools
import math
import random

OBJECTIVE_SENSE = 'minimize'


def _sequence(value):
    return isinstance(value, (list, tuple))


def _integer(value, tolerant=False):
    if type(value) is int:
        return value
    if type(value) is not float or not math.isfinite(value):
        return None
    nearest = round(value)
    tolerance = 1e-6 + 1e-6 * max(abs(value), abs(nearest)) if tolerant else 0.0
    return nearest if abs(value - nearest) <= tolerance else None


def _record_errors(data, field, label, condition, valid):
    rows = data.get(field)
    count = _integer(data.get('num_students'))
    errors = []
    if count is None or count < 0:
        errors.append('The student count needed to identify the ' + label + ' records is missing or invalid.')
        count = len(rows) if _sequence(rows) else 0
    if not _sequence(rows):
        if count == 0:
            errors.append('Missing or invalid collection of ' + label + ' records.')
        rows = ()
    for i in range(max(count, len(rows))):
        if i >= count:
            errors.append(f'{label} record {i} has no corresponding student.')
        elif i >= len(rows) or not valid(rows[i]):
            errors.append(f'Student {i} {label} record must contain {condition}.')
    return errors


def check_objects(data):
    m = _integer(data.get('num_companies'))
    days = data.get('session_days')

    def valid_preferences(row):
        return (_sequence(row) and len(row) == m and
                all(_integer(value) in range(1, 6) for value in row))

    def valid_availability(row):
        if not _sequence(row) or len(row) != 5 or not _sequence(days):
            return False
        slots = [_integer(value) for value in row]
        return (all(t in range(1, 21) and t <= len(days) and
                    _integer(days[t - 1]) in range(1, 6) for t in slots)
                and len(set(slots)) == 5)

    errors = _record_errors(data, 'preferences', 'preference',
                            'one integer rating from 1 to 5 per company', valid_preferences)
    errors.extend(_record_errors(data, 'available_sessions', 'availability',
                                 'five distinct conference sessions', valid_availability))
    return errors


def _targets(data):
    counts = []
    ceilings = []
    for i in range(data['num_students']):
        scores = data['preferences'][i]
        k = min(3, sum(score < 4 for score in scores))
        counts.append(k)
        ceilings.append(sum(sorted(scores)[:k]) + 1)
    return counts, ceilings


def _inventory(data, counts):
    limit = data['suite_limit']
    return sum(counts) if limit is None else limit


def _check_vector(solution, field, expected, binary=False):
    values = solution.get(field)
    if not _sequence(values):
        return [f'{field} must be a list of length {len(expected)}.']
    errors = []
    if len(values) != len(expected):
        errors.append(f'{field} must have length {len(expected)}, received {len(values)}.')
    for index, (value, target) in enumerate(zip(values, expected)):
        actual = int(value) if binary and type(value) is bool else _integer(value, True)
        if actual != target:
            errors.append(f'{field}[{index}] must equal {target} for the scheduled interviews.')
    return errors


def check_solution(data, solution):
    if not isinstance(solution, dict):
        return ['The solution must be an object containing the five solution fields.']
    triples = solution.get('interview_assignments')
    if not _sequence(triples):
        return ['interview_assignments must be a list of selected triples.']
    rooms = solution.get('interview_suite')
    errors = []
    if not _sequence(rooms) or len(rooms) != len(triples):
        errors.append('interview_suite must provide exactly one suite per selected triple in the same order.')
        if not _sequence(rooms):
            rooms = ()
    n, m = data['num_students'], data['num_companies']
    counts, ceilings = _targets(data)
    inventory = _inventory(data, counts)
    student_companies = [[] for _ in range(n)]
    student_slots = [[] for _ in range(n)]
    company_slots = [[0] * 21 for _ in range(m)]
    occupied = set()
    used = [0] * inventory
    first = [0] * m
    last = [0] * m
    seen = set()
    for index, row in enumerate(triples):
        if not _sequence(row) or len(row) != 3:
            errors.append(f'Assignment {index} must contain a student, company and session.')
            continue
        i, j, t = (_integer(value, True) for value in row)
        if i not in range(n) or j not in range(m) or t not in range(1, 21):
            errors.append(f'Assignment {index} has an invalid student, company or session identifier.')
            continue
        key = (i, j, t)
        if key in seen:
            errors.append(f'Binary assignment {key} is listed more than once.')
            continue
        seen.add(key)
        student_companies[i].append(j)
        student_slots[i].append(t)
        if t not in data['available_sessions'][i]:
            errors.append(f'Student {i} is unavailable in session {t} for company {j}.')
        company_slots[j][t] += 1
        day = data['session_days'][t - 1]
        first[j] = min(first[j] or day, day)
        last[j] = max(last[j], day)
        if index < len(rooms):
            room = _integer(rooms[index], True)
            if room not in range(1, inventory + 1):
                errors.append(f'Assignment {index} requires a suite identifier from 1 through {inventory}.')
            else:
                if (room, t) in occupied:
                    errors.append(f'Suite {room} hosts multiple interviews in session {t}.')
                occupied.add((room, t))
                used[room - 1] = 1
    for i, companies in enumerate(student_companies):
        if len(companies) != counts[i]:
            errors.append(f'Student {i} requires {counts[i]} interviews and has {len(companies)}.')
        for j in set(companies):
            if companies.count(j) > 1:
                errors.append(f'Student {i} interviews company {j} more than once.')
        slots = student_slots[i]
        for t in set(slots):
            if slots.count(t) > 1:
                errors.append(f'Student {i} has multiple interviews in session {t}.')
        if sum(data['preferences'][i][j] for j in companies) > ceilings[i]:
            errors.append(f'Student {i} exceeds the regret limit of one.')
    for j, loads in enumerate(company_slots):
        total = sum(loads)
        if total < data['lower_bounds'][j] or total > data['upper_bounds'][j]:
            errors.append(f'Company {j} has {total} interviews, outside its weekly bounds.')
        for t in range(1, 21):
            if loads[t] > data['parallel_limits'][j]:
                errors.append(f'Company {j} exceeds its parallel interview limit in session {t}.')
    errors.extend(_check_vector(solution, 'suite_used', used, binary=True))
    errors.extend(_check_vector(solution, 'first_interview_day', first))
    errors.extend(_check_vector(solution, 'last_interview_day', last))
    return errors


def solution_objective(data, solution):
    days = [[] for _ in range(data['num_companies'])]
    preference_cost = 0
    for row in solution['interview_assignments']:
        i, j, t = (_integer(value, True) for value in row)
        preference_cost += data['preferences'][i][j]
        days[j].append(data['session_days'][t - 1])
    attendance = sum(data['daily_rates'][j] * (max(company_days) - min(company_days) + 1)
                     for j, company_days in enumerate(days) if company_days)
    rented = len({_integer(value, True) for value in solution['interview_suite']})
    return float(preference_cost + attendance + data['weekly_suite_cost'] * rented)


def _bump(loads, j, t, amount):
    weekly, parallel, sessions = loads
    weekly[j] += amount
    parallel[j][t] += amount
    sessions[t] += amount


def _weekly_cost(data, weekly, j):
    return int(weekly[j] >= data['upper_bounds'][j]) - int(weekly[j] < data['lower_bounds'][j])


def _time_cost(data, loads, j, t):
    weekly, parallel, sessions = loads
    limit = data['suite_limit']
    return (int(parallel[j][t] >= data['parallel_limits'][j]) +
            int(limit is not None and sessions[t] >= limit))


def _penalty(data, loads):
    weekly, parallel, sessions = loads
    result = 0
    for j, total in enumerate(weekly):
        result += max(0, data['lower_bounds'][j] - total) + max(0, total - data['upper_bounds'][j])
        result += sum(max(0, x - data['parallel_limits'][j]) for x in parallel[j])
    if data['suite_limit'] is not None:
        result += sum(max(0, x - data['suite_limit']) for x in sessions)
    return result


def _initial(data, bundles, rng):
    n, m = data['num_students'], data['num_companies']
    rows = [[] for _ in range(n)]
    loads = ([0] * m, [[0] * 21 for _ in range(m)], [0] * 21)
    order = list(range(n))
    rng.shuffle(order)
    order.sort(key=lambda i: len(bundles[i]))
    for i in order:
        prices = [_weekly_cost(data, loads[0], j) for j in range(m)]
        bundle = min(bundles[i], key=lambda group: (sum(prices[j] for j in group), rng.random()))
        free = list(data['available_sessions'][i])
        for j in rng.sample(bundle, len(bundle)):
            t = min(free, key=lambda s: (_time_cost(data, loads, j, s),
                                         loads[1][j][s] + 0.15 * loads[2][s] + rng.random()))
            free.remove(t)
            rows[i].append((j, t))
            _bump(loads, j, t, 1)
    return rows, loads


def _move(data, rows, loads, ceilings, i, position, rng, explore):
    row = rows[i]
    old_j, old_t = row[position]
    others = row[:position] + row[position + 1:]
    taken = {j for j, t in others}
    busy = {t for j, t in others}
    free = [t for t in data['available_sessions'][i] if t not in busy]
    scores = data['preferences'][i]
    budget = ceilings[i] - sum(scores[j] for j in taken)
    _bump(loads, old_j, old_t, -1)
    old_cost = _weekly_cost(data, loads[0], old_j) + _time_cost(data, loads, old_j, old_t)
    candidates = []
    best = None
    for j in range(data['num_companies']):
        if j in taken or scores[j] > budget:
            continue
        weekly_cost = _weekly_cost(data, loads[0], j)
        for t in free:
            cost = weekly_cost + _time_cost(data, loads, j, t)
            if explore:
                candidates.append((cost, j, t))
            elif best is None or cost < best:
                best = cost
                candidates = [(cost, j, t)]
            elif cost == best:
                candidates.append((cost, j, t))
    cost, j, t = rng.choice(candidates)
    row[position] = (j, t)
    _bump(loads, j, t, 1)
    return cost - old_cost


def _construct(data, counts, ceilings, rng):
    companies = range(data['num_companies'])
    bundles = []
    for i, k in enumerate(counts):
        scores = data['preferences'][i]
        bundles.append([group for group in itertools.combinations(companies, k)
                        if sum(scores[j] for j in group) <= ceilings[i]])
    for attempt in range(6):
        rows, loads = _initial(data, bundles, rng)
        moves = [(i, p) for i, row in enumerate(rows) for p in range(len(row))]
        penalty = _penalty(data, loads)
        if penalty == 0:
            return rows, loads, moves
        for sweep in range(30):
            rng.shuffle(moves)
            for i, p in moves:
                explore = sweep % 6 == 5 and rng.random() < 0.04
                penalty += _move(data, rows, loads, ceilings, i, p, rng, explore)
                if penalty == 0:
                    return rows, loads, moves
    return None


def _encode(data, rows, inventory, rng, vary_rooms):
    m = data['num_companies']
    by_session = [[] for _ in range(21)]
    for i, row in enumerate(rows):
        for j, t in row:
            by_session[t].append((i, j, t))
    peak = max(map(len, by_session))
    total = sum(map(len, by_session))
    pool_size = rng.randint(peak, min(total, inventory)) if vary_rooms else peak
    pool = rng.sample(range(1, inventory + 1), pool_size)
    used = [0] * inventory
    first, last = [0] * m, [0] * m
    triples, rooms = [], []
    for t, batch in enumerate(by_session):
        for (i, j, slot), room in zip(batch, rng.sample(pool, len(batch))):
            triples.append([i, j, slot])
            rooms.append(room)
            used[room - 1] = 1
            day = data['session_days'][t - 1]
            first[j] = min(first[j] or day, day)
            last[j] = max(last[j], day)
    return {'interview_assignments': triples, 'interview_suite': rooms, 'suite_used': used,
            'first_interview_day': first, 'last_interview_day': last}


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    counts, ceilings = _targets(data)
    inventory = _inventory(data, counts)
    state = _construct(data, counts, ceilings, rng)
    if state is None:
        return []
    rows, loads, moves = state
    results, seen = [], set()
    misses = 0
    while len(results) < count and misses < 30:
        if results and moves:
            for i, p in rng.sample(moves, rng.randint(1, len(moves))):
                _move(data, rows, loads, ceilings, i, p, rng, False)
        solution = _encode(data, rows, inventory, rng, bool(results))
        key = tuple(sorted((i, j, t, room) for (i, j, t), room in
                           zip(solution['interview_assignments'], solution['interview_suite'])))
        if key not in seen and not check_solution(data, solution):
            seen.add(key)
            results.append(solution)
            misses = 0
        else:
            misses += 1
        if not moves:
            break
    return results
