import random
from pyscipopt import Model, quicksum


DATA_FIELDS = {
    'num_students': 'Number of students, indexed from zero in all student records.',
    'num_companies': 'Number of companies, indexed from zero in CSPLib Table 5 order.',
    'preferences': 'preferences[i][j] is student i\'s integer rating of company j, from 1 (most interested) to 5 (least interested).',
    'session_days': 'session_days[t-1] is the calendar day, Monday 1 through Friday 5, of session t, numbered 1 through 20.',
    'available_sessions': 'available_sessions[i] lists the five distinct session identifiers in which student i is available.',
    'lower_bounds': 'lower_bounds[j] is the minimum number of interviews company j must conduct during the week.',
    'upper_bounds': 'upper_bounds[j] is the maximum number of interviews company j may conduct during the week.',
    'daily_rates': 'daily_rates[j] is company j\'s attendance price in cost units per calendar day.',
    'parallel_limits': 'parallel_limits[j] is the maximum number of interviews company j can conduct in one session.',
    'suite_limit': 'Number of suites available for the week, or null for the expanded conference with no specified ceiling.',
    'weekly_suite_cost': 'Rental price in cost units for one suite used during the conference week.'
}

SOLUTION_FIELDS = {
    'interview_assignments': 'Sparse binary assignments as selected [student, company, session] triples. Every omitted triple has value zero.',
    'interview_suite': 'List aligned with interview_assignments giving the one-based suite identifier of each selected interview.',
    'suite_used': 'suite_used[r-1] is one if suite r hosts any interview, otherwise zero. The list covers the inventory, or the required interview total for unlimited inventory.',
    'first_interview_day': 'first_interview_day[j] is company j\'s earliest interview day, from 1 to 5, or zero if idle.',
    'last_interview_day': 'last_interview_day[j] is company j\'s latest interview day, from 1 to 5, or zero if idle.'
}

# Table 5 columns in source order: lower bound, upper bound, daily rate, parallel limit.
COMPANIES = [
    [5, 10, 20, 2], [5, 10, 20, 2], [3, 6, 10, 2],
    [10, 20, 30, 2], [10, 20, 30, 2], [10, 20, 30, 2],
    [5, 10, 10, 2], [10, 20, 10, 2], [10, 20, 20, 2],
    [3, 6, 5, 2], [3, 6, 5, 2], [3, 6, 5, 2],
    [3, 6, 5, 2], [5, 10, 10, 2], [5, 10, 10, 2]
]


def _batch(rng):
    pools = [[] for _ in range(11)]
    for j, record in enumerate(COMPANIES):
        pools[record[0]].append(j)
    for pool in pools:
        rng.shuffle(pool)
    runs = []
    for pattern in [[10, 10, 5, 3, 3], [10, 10, 5, 3, 3], [10, 5, 5, 5, 3]]:
        group = [pools[lower].pop() for lower in pattern]
        counts = [COMPANIES[j][0] for j in group]
        for _ in range(50 - sum(counts)):
            candidates = [p for p, j in enumerate(group) if counts[p] < COMPANIES[j][1]]
            counts[rng.choice(candidates)] += 1
        run = []
        for p in rng.sample(range(len(group)), len(group)):
            run.extend([group[p]] * counts[p])
        runs.append(run)
    positions = []
    for start in range(0, 50, 20):
        labels = rng.sample(range(1, 21), 20)
        shifts = rng.sample(range(20), 3)
        for h in range(start, min(start + 20, 50)):
            positions.append([[run[h], labels[(h + shift) % 20]] for run, shift in zip(runs, shifts)])
    return positions


def _required(row):
    return min(3, sum(score < 4 for score in row))


def _suite_count(data, total):
    return total if data['suite_limit'] is None else data['suite_limit']


def _encode(data, assignments, suite_used):
    companies = range(data['num_companies'])
    values = {f'x_{i}_{j}_{t}': 0 for i, slots in enumerate(data['available_sessions']) for j in companies for t in slots}
    first = [0] * len(companies)
    last = [0] * len(companies)
    for i, j, t in assignments:
        values[f'x_{i}_{j}_{t}'] = 1
        day = data['session_days'][t - 1]
        first[j] = min(first[j] or day, day)
        last[j] = max(last[j], day)
    for j in companies:
        values[f'first_{j}'] = first[j]
        values[f'last_{j}'] = last[j]
        for a in range(1, 6):
            for b in range(a, 6):
                values[f'span_{j}_{a}_{b}'] = int(a == first[j] and b == last[j])
    for r, occupied in enumerate(suite_used, 1):
        values[f'used_{r}'] = int(occupied)
    return values


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_students'])
    m = len(COMPANIES)
    order = list(range(n))
    rng.shuffle(order)
    bookings = [[] for _ in order]
    for start in range(0, n, 50):
        batch = _batch(rng)
        students = order[start:start + 50]
        positions = range(50) if len(students) == 50 else rng.sample(range(50), len(students))
        for i, h in zip(students, positions):
            bookings[i] = batch[h]
    totals = [0] * m
    for row in bookings:
        for j, t in row:
            totals[j] += 1
    for i in order:
        if rng.random() < 0.1:
            for j, t in rng.sample(bookings[i], rng.randint(1, 3)):
                floor = COMPANIES[j][0] if n == 50 else 0
                if totals[j] > floor:
                    bookings[i].remove([j, t])
                    totals[j] -= 1
    available = []
    preferences = []
    loads = [[0] * 20 for _ in range(m)]
    assignments = []
    for i, row in enumerate(bookings):
        selected = [j for j, t in row]
        slots = [t for j, t in row]
        other_slots = [t for t in range(1, 21) if t not in slots]
        available.append(sorted(slots + rng.sample(other_slots, 5 - len(slots))))
        if len(row) == 3:
            q = rng.randint(1, 2)
            scores = [q] * m
            if rng.random() < 0.5:
                scores[rng.choice(selected)] += 1
            for j in range(m):
                if j not in selected:
                    weights = [COMPANIES[j][0] / 5] + [1] * (5 - q)
                    scores[j] = rng.choices(range(q, 6), weights=weights, k=1)[0]
        else:
            scores = [rng.randint(1, 3) if j in selected else rng.randint(4, 5) for j in range(m)]
        preferences.append(scores)
        for j, t in row:
            loads[j][t - 1] += 1
            assignments.append([i, j, t])
    lower = [record[0] for record in COMPANIES]
    upper = [record[1] for record in COMPANIES]
    parallel = [record[3] for record in COMPANIES]
    if n > 50:
        lower = [min(totals[j], n * lower[j] // 50) for j in range(m)]
        upper = [max(totals[j], (n * upper[j] + 49) // 50) for j in range(m)]
        parallel = [max(parallel[j], max(loads[j])) for j in range(m)]
    data = {
        'num_students': n, 'num_companies': m, 'preferences': preferences,
        'session_days': [1 + s // 4 for s in range(20)], 'available_sessions': available,
        'lower_bounds': lower, 'upper_bounds': upper, 'daily_rates': [rec[2] for rec in COMPANIES],
        'parallel_limits': parallel, 'suite_limit': 12 if n == 50 else None, 'weekly_suite_cost': 200
    }
    peak = max(sum(column) for column in zip(*loads))
    room_count = _suite_count(data, len(assignments))
    data['feasibility_witness'] = _encode(data, assignments, [int(r < peak) for r in range(room_count)])
    return data


def build_model(data: dict) -> Model:
    model = Model('interviews')
    companies = range(data['num_companies'])
    days = data['session_days']
    required = [_required(row) for row in data['preferences']]
    total = sum(required)
    used = [model.addVar(name=f'used_{r}', vtype='B', lb=0, ub=1) for r in range(1, _suite_count(data, total) + 1)]
    rented = quicksum(used) if used else 0
    if used:
        model.addCons(rented <= total, name='weeklyuse')
    cost = [data['weekly_suite_cost'] * rented]
    by_company = [[[] for day in days] for j in companies]
    for i, slots in enumerate(data['available_sessions']):
        scores = data['preferences'][i]
        by_slot = [[] for t in slots]
        charges = []
        for j in companies:
            pair = []
            for p, t in enumerate(slots):
                x = model.addVar(name=f'x_{i}_{j}_{t}', vtype='B', lb=0, ub=1)
                pair.append(x)
                by_slot[p].append(x)
                by_company[j][t - 1].append(x)
                charges.append(scores[j] * x)
            model.addCons(quicksum(pair) <= 1, name=f'distinct_{i}_{j}')
        for t, terms in zip(slots, by_slot):
            model.addCons(quicksum(terms) <= 1, name=f'studentcapacity_{i}_{t}')
        model.addCons(quicksum(x for terms in by_slot for x in terms) == required[i], name=f'count_{i}')
        price = quicksum(charges)
        model.addCons(price <= 1 + sum(sorted(scores)[:required[i]]), name=f'regret_{i}')
        cost.append(price)
    for s in range(len(days)):
        terms = [x for j in companies for x in by_company[j][s]]
        if terms:
            model.addCons(quicksum(terms) <= rented, name=f'occupancy_{s + 1}')
    for j, sessions in enumerate(by_company):
        cap = data['parallel_limits'][j]
        weekly = quicksum(x for terms in sessions for x in terms)
        model.addCons(weekly >= data['lower_bounds'][j], name=f'minimum_{j}')
        model.addCons(weekly <= data['upper_bounds'][j], name=f'maximum_{j}')
        for t, terms in enumerate(sessions, 1):
            if terms:
                model.addCons(quicksum(terms) <= cap, name=f'parallel_{j}_{t}')
        span = {(a, b): model.addVar(name=f'span_{j}_{a}_{b}', vtype='B', lb=0, ub=1) for a in range(1, 6) for b in range(a, 6)}
        active = quicksum(span.values())
        first = model.addVar(name=f'first_{j}', vtype='I', lb=0, ub=5)
        last = model.addVar(name=f'last_{j}', vtype='I', lb=0, ub=5)
        model.addCons(active <= 1, name=f'interval_{j}')
        model.addCons(first == quicksum(a * v for (a, b), v in span.items()), name=f'earliest_{j}')
        model.addCons(last == quicksum(b * v for (a, b), v in span.items()), name=f'latest_{j}')
        for d in range(1, 6):
            terms = [x for s, day in enumerate(days) if day == d for x in sessions[s]]
            interviews = quicksum(terms) if terms else 0
            if terms:
                covers = quicksum(v for (a, b), v in span.items() if a <= d <= b)
                model.addCons(interviews <= 4 * cap * covers, name=f'attendance_{j}_{d}')
            model.addCons(quicksum(span[d, b] for b in range(d, 6)) <= interviews, name=f'opening_{j}_{d}')
            model.addCons(quicksum(span[a, d] for a in range(1, d + 1)) <= interviews, name=f'closing_{j}_{d}')
        cost.append(data['daily_rates'][j] * (last - first + active))
    model.setObjective(quicksum(cost), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    companies = range(data['num_companies'])
    assignments = [[i, j, t] for i, slots in enumerate(data['available_sessions']) for j in companies for t in slots if values[f'x_{i}_{j}_{t}'] > 0.5]
    assignments.sort(key=lambda entry: (entry[2], entry[0], entry[1]))
    room_count = _suite_count(data, sum(_required(row) for row in data['preferences']))
    used = [int(values[f'used_{r}'] > 0.5) for r in range(1, room_count + 1)]
    rooms = [r for r, occupied in enumerate(used, 1) if occupied]
    return {
        'interview_assignments': assignments,
        'interview_suite': [rooms[p % len(rooms)] for p in range(len(assignments))],
        'suite_used': used,
        'first_interview_day': [int(round(values[f'first_{j}'])) for j in companies],
        'last_interview_day': [int(round(values[f'last_{j}'])) for j in companies]
    }


def model_from_solution(data, solution) -> dict:
    return _encode(data, solution['interview_assignments'], solution['suite_used'])
