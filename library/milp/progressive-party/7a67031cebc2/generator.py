import random
from pyscipopt import Model, quicksum


DATA_FIELDS = {
    'num_boats': 'Number of boats, each carrying one indivisible crew. Boat numbers run from 1 through num_boats.',
    'num_periods': 'Number of successive half-hour periods, numbered from 1 through num_periods.',
    'boat_capacities': 'boat_capacities[b-1] is the maximum number of people aboard boat b, including its host crew.',
    'crew_sizes': 'crew_sizes[b-1] is the number of people in the crew of boat b.'
}
SOLUTION_FIELDS = {
    'host_boats': 'host_boats[b-1] is 1 if boat b hosts throughout the party and 0 otherwise.',
    'guest_visits': 'guest_visits[g-1][b-1][t-1] is 1 if crew g visits boat b as guests in period t and 0 otherwise, including for self-visits.'
}
parameter_schema = {
    'num_boats': {'type': 'integer', 'minimum': 6, 'maximum': 128, 'default': 16},
    'num_periods': {'type': 'integer', 'minimum': 1, 'maximum': 24, 'default': 3}
}
FLEET = [
    [6, 2], [8, 2], [12, 2], [12, 2], [12, 4], [12, 4], [12, 4],
    [10, 1], [10, 2], [10, 2], [10, 2], [10, 3], [8, 4], [8, 2],
    [8, 3], [12, 6], [8, 2], [8, 2], [8, 4], [8, 2], [8, 4],
    [8, 5], [7, 4], [7, 4], [7, 2], [7, 2], [7, 4], [7, 5],
    [6, 2], [6, 4], [6, 2], [6, 2], [6, 2], [6, 2], [6, 2],
    [6, 2], [6, 4], [6, 5], [9, 7], [0, 2], [0, 3], [0, 4]
]


def _name(family, *indices):
    return family + ''.join('_' + str(i + 1) for i in indices)


def _destinations(data):
    capacities = data['boat_capacities']
    crews = data['crew_sizes']
    return [[b for b, capacity in enumerate(capacities)
             if b != g and size + crews[b] <= capacity]
            for g, size in enumerate(crews)]


def _empty_visits(n, periods):
    return [[[0] * periods for b in range(n)] for g in range(n)]


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['num_boats'])
    periods = int(profile['num_periods'])
    if n == 42:
        fleet = FLEET
    else:
        rng = random.Random(seed)
        fleet = [FLEET[rng.randrange(2, 7)]]
        fleet.extend(FLEET[rng.randrange(39)] for _ in range(n - 1))
        rng.shuffle(fleet)
    data = {'num_boats': n, 'num_periods': periods,
            'boat_capacities': [row[0] for row in fleet],
            'crew_sizes': [row[1] for row in fleet]}
    hosts = [int(w <= c) for w, c in zip(data['crew_sizes'], data['boat_capacities'])]
    visits = _empty_visits(n, periods)
    if n == 42:
        roomy = [b for b in range(39)
                 if data['boat_capacities'][b] - data['crew_sizes'][b] >= 4]
        for k in range(3):
            for t in range(periods):
                visits[39 + k][roomy[(t + k) % len(roomy)]][t] = 1
    timetable = {'host_boats': hosts, 'guest_visits': visits}
    data['feasibility_witness'] = model_from_solution(data, timetable)
    return data


def build_model(data: dict) -> Model:
    model = Model('ProgressiveParty')
    n = data['num_boats']
    boats = range(n)
    times = range(data['num_periods'])
    crews = data['crew_sizes']
    capacities = data['boat_capacities']
    dest = _destinations(data)
    incoming = [[] for b in boats]
    h = [model.addVar(name=_name('h', b), vtype='B', lb=0,
                      ub=int(crews[b] <= capacities[b])) for b in boats]
    x = {}
    for g in boats:
        for b in dest[g]:
            incoming[b].append(g)
            for t in times:
                visit = model.addVar(name=_name('x', g, b, t), vtype='B', lb=0, ub=1)
                x[g, b, t] = visit
                model.addCons(visit <= h[b], name=_name('hostlink', g, b, t))
            model.addCons(quicksum(x[g, b, t] for t in times) <= 1,
                          name=_name('revisit', g, b))
    p = {}
    for g in boats:
        for t in times:
            visits = [x[g, b, t] for b in dest[g]]
            labels = [(b + 1) * x[g, b, t] for b in dest[g]]
            model.addCons(h[g] + (quicksum(visits) if visits else 0) == 1,
                          name=_name('assignment', g, t))
            p[g, t] = model.addVar(name=_name('p', g, t), vtype='C', lb=1, ub=n)
            model.addCons(p[g, t] == (g + 1) * h[g] + (quicksum(labels) if labels else 0),
                          name=_name('location', g, t))
    for b in boats:
        for t in times:
            load = [crews[g] * x[g, b, t] for g in incoming[b]]
            if load:
                model.addCons(quicksum(load) <= (capacities[b] - crews[b]) * h[b],
                              name=_name('capacity', b, t))
    for i in boats:
        for j in range(i + 1, n):
            meetings = []
            for t in times:
                m = model.addVar(name=_name('m', i, j, t), vtype='B', lb=0, ub=1)
                s = model.addVar(name=_name('s', i, j, t), vtype='B', lb=0, ub=1)
                meetings.append(m)
                delta = p[i, t] - p[j, t]
                less = 1 - s - m
                model.addCons(s + m <= 1, name=_name('comparison', i, j, t))
                model.addCons(delta >= s - (n - 1) * less, name=_name('orderlower', i, j, t))
                model.addCons(delta <= (n - 1) * s - less, name=_name('orderupper', i, j, t))
            model.addCons(quicksum(meetings) <= 1, name=_name('meeting', i, j))
    model.setObjective(quicksum(h), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    n = data['num_boats']
    periods = data['num_periods']
    hosts = [int(values[_name('h', b)] > 0.5) for b in range(n)]
    visits = _empty_visits(n, periods)
    for g, destinations in enumerate(_destinations(data)):
        for b in destinations:
            for t in range(periods):
                visits[g][b][t] = int(values[_name('x', g, b, t)] > 0.5)
    return {'host_boats': hosts, 'guest_visits': visits}


def model_from_solution(data, solution) -> dict:
    n = data['num_boats']
    times = range(data['num_periods'])
    hosts = solution['host_boats']
    visits = solution['guest_visits']
    values = {_name('h', b): int(hosts[b]) for b in range(n)}
    locations = [[(g + 1) * int(hosts[g]) for t in times] for g in range(n)]
    for g, destinations in enumerate(_destinations(data)):
        for b in destinations:
            for t in times:
                visit = int(visits[g][b][t])
                values[_name('x', g, b, t)] = visit
                locations[g][t] += (b + 1) * visit
    for i in range(n):
        for j in range(i + 1, n):
            for t in times:
                a, b = locations[i][t], locations[j][t]
                values[_name('m', i, j, t)] = int(a == b)
                values[_name('s', i, j, t)] = int(a > b)
    return values
