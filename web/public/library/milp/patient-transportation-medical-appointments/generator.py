import math
import random
from pyscipopt import Model, quicksum


DATA_FIELDS = {
    'num_places': 'Number of distinct physical places in places.',
    'num_vehicles': 'Number of fleet vehicles in vehicles.',
    'num_requests': 'Number of patient itineraries in patients, counting a round trip once.',
    'num_patient_categories': 'Number of distinct category labels across patients and vehicle eligibility sets.',
    'places': 'Place IDs in matrix order, equal to their zero-based positions.',
    'vehicles': 'Vehicle IDs in fleet order for all per-vehicle lists.',
    'patients': 'Request IDs in patient order for all per-request lists.',
    'coord_type': 'Coordinate system, Eucl for the synthetic Cartesian region or Geo for geographic coordinates.',
    'place_coordinates': 'Coordinate pair per place in latitude-field, longitude-field order, in km for synthetic Eucl data.',
    'place_category': 'Type per place, 0 for medical centre, 1 for depot and 2 for patient location.',
    'vehicle_can_take': 'List of eligible patient category labels per vehicle.',
    'vehicle_start_depot': 'Starting depot place ID per vehicle, or -1 for a free start.',
    'vehicle_end_depot': 'Ending depot place ID per vehicle, or -1 for a free finish.',
    'vehicle_capacity': 'Maximum occupied passenger places per vehicle.',
    'vehicle_availability': 'Availability intervals per vehicle, each [opening, closing] in minutes from midnight.',
    'patient_category': 'Eligibility category label per request.',
    'patient_load': 'Passenger places occupied by the patient and companions on each trip, per request.',
    'patient_start': 'Forward pickup place ID per request, or -1 when absent.',
    'patient_destination': 'Medical centre place ID per request, for forward drop-off and backward pickup.',
    'patient_end': 'Backward drop-off place ID per request, or -1 when absent.',
    'appointment_time': 'Appointment start per request in minutes from midnight.',
    'appointment_duration': 'Appointment length per request in minutes.',
    'service_duration': 'Minutes per embarkation and per disembarkation, indexed by request.',
    'max_wait_time': 'Instance-wide transport window length in minutes.',
    'same_vehicle_backward': 'Boolean requiring one vehicle for both trips of each served round trip when true.',
    'travel_time': 'Travel minutes indexed by origin place ID, then destination place ID.'
}

SOLUTION_FIELDS = {
    'request_satisfied': 'Binary list in patient order indicating complete itineraries served.',
    'trip_vehicle': 'Per request, [forward vehicle ID, backward vehicle ID], using null for absent or unperformed trips.',
    'vehicle_route': 'In fleet order, visits tagged [pickup or dropoff, request ID, forward or backward], with [start_depot or end_depot, place ID] at specified endpoints of used routes. Unused routes are empty.',
    'visit_service_start': 'Per vehicle, service-start minutes from midnight in patient-visit order, excluding depot tags.'
}


def _name(family, *indices):
    return '_'.join([family] + [str(i) for i in indices])


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['num_requests'])
    nv = int(profile['num_vehicles'])
    wait = int(profile['max_wait_time'])
    patients = list(range(n))
    vehicles = list(range(nv))
    # Grid coordinates are exact integer tenths of a kilometre until export.
    grid = [[80, 150], [220, 150], [80, 140], [220, 140]]
    pools = []
    for cx, cy in grid[:2]:
        pools.append([[cx + dx, cy + dy] for dx in range(-60, 61) for dy in range(-60, 61)
                      if dx * dx + dy * dy <= 3600 and [cx + dx, cy + dy] not in grid])
    centres = []
    for r in patients:
        district = 0 if r == 0 or rng.random() < 0.7 else 1
        pool = pools[district]
        index = rng.randrange(len(pool))
        pool[index], pool[-1] = pool[-1], pool[index]
        grid.append(pool.pop())
        centres.append(district if r == 0 or rng.random() < 0.85 else 1 - district)
    nc = rng.randint(2, 3)
    can_take, starts, ends, capacities, windows = [], [], [], [], []
    for v in vehicles:
        can_take.append([c for c in range(nc) if c % nv == v or c == v % nc or rng.random() < 0.35])
        depot = 2 + v % 2
        starts.append(depot if v == 0 or rng.random() >= 0.15 else -1)
        ends.append(depot if v == 0 or rng.random() >= 0.15 else -1)
        capacities.append(rng.randint(2, 8))
        windows.append([[420, 1200]] if v == 0 or rng.random() < 0.5 else [[420, 720], [780, 1200]])
    peak = rng.randint(540, 900)
    categories, loads, origins, returns, appointments = [], [], [], [], []
    for r in patients:
        kind = 0.0 if r == 0 else rng.random()
        origins.append(-1 if 0.25 <= kind < 0.40 else 4 + r)
        returns.append(-1 if kind < 0.25 else 4 + r)
        categories.append(0 if r == 0 else rng.randrange(nc))
        loads.append(1 if r == 0 else rng.choices([1, 2, 3], weights=[6, 3, 1])[0])
        if r == 0:
            appointments.append(540)
        elif rng.random() < 0.8:
            appointments.append(peak + rng.randint(-15, 15))
        else:
            appointments.append(rng.randint(480, 1020))
    travel = [[math.ceil(math.hypot(x - xx, y - yy) * 3 / 25) for xx, yy in grid] for x, y in grid]
    d = {
        'num_places': len(grid), 'num_vehicles': nv, 'num_requests': n, 'num_patient_categories': nc,
        'places': list(range(len(grid))), 'vehicles': vehicles, 'patients': patients, 'coord_type': 'Eucl',
        'place_coordinates': [[x / 10, y / 10] for x, y in grid], 'place_category': [0, 0, 1, 1] + [2] * n,
        'vehicle_can_take': can_take, 'vehicle_start_depot': starts, 'vehicle_end_depot': ends,
        'vehicle_capacity': capacities, 'vehicle_availability': windows, 'patient_category': categories,
        'patient_load': loads, 'patient_start': origins, 'patient_destination': centres, 'patient_end': returns,
        'appointment_time': appointments, 'appointment_duration': [rng.randint(30, 120) for r in patients],
        'service_duration': [rng.randint(2, 10) for r in patients], 'max_wait_time': wait,
        'same_vehicle_backward': bool(rng.randrange(2)), 'travel_time': travel
    }
    drop = appointments[0]
    pickup = drop - d['service_duration'][0] - travel[origins[0]][centres[0]]
    route = [['start_depot', starts[0]], ['pickup', patients[0], 'forward'],
             ['dropoff', patients[0], 'forward'], ['end_depot', ends[0]]]
    planted = {
        'request_satisfied': [1] + [0] * (n - 1),
        'trip_vehicle': [[vehicles[0], None]] + [[None, None] for r in patients[1:]],
        'vehicle_route': [route] + [[] for v in vehicles[1:]],
        'visit_service_start': [[pickup, drop]] + [[] for v in vehicles[1:]]
    }
    d['feasibility_witness'] = model_from_solution(d, planted)
    return d


def _events(d):
    events = []
    for r in range(d['num_requests']):
        centre = d['patient_destination'][r]
        trips = [[d['patient_start'][r], centre], [centre, d['patient_end'][r]]]
        for b, places in enumerate(trips):
            if -1 not in places:
                for side, place in enumerate(places):
                    events.append([r, b, side, place])
    return events


def _tag(d, event):
    r, b, side, place = event
    return [['pickup', 'dropoff'][side], d['patients'][r], ['forward', 'backward'][b]]


def _fleet(d, events):
    for v, raw in enumerate(d['vehicle_availability']):
        windows = []
        for a, h in sorted(raw):
            if windows and a <= windows[-1][1]:
                windows[-1][1] = max(h, windows[-1][1])
            else:
                windows.append([a, h])
        eligible = [i for i, e in enumerate(events) if d['patient_category'][e[0]] in d['vehicle_can_take'][v]]
        yield v, windows, eligible


def _distance(d, events, v, i, j):
    m = len(events)
    origin = d['vehicle_start_depot'][v] if i == m else events[i][3]
    dest = d['vehicle_end_depot'][v] if j == m + 1 else events[j][3]
    return 0 if min(origin, dest) < 0 else d['travel_time'][origin][dest]


def _arcs(d, events, v, windows, eligible):
    m = len(events)
    for i in [m] + eligible:
        for j in eligible + [m + 1]:
            if i == j or (i == m and j == m + 1):
                continue
            g = _distance(d, events, v, i, j)
            for k, (a, h) in enumerate(windows):
                if g <= h - a:
                    yield i, j, k, g


def _horizon(d):
    return max(h for windows in d['vehicle_availability'] for a, h in windows)


def build_model(data: dict) -> Model:
    d = data
    model = Model('PatientTransport')
    events = _events(d)
    m = len(events)
    n = d['num_requests']
    nv = d['num_vehicles']
    H = _horizon(d)
    C = max(d['vehicle_capacity'])
    W = d['max_wait_time']
    latest = max(a + b + W for a, b in zip(d['appointment_time'], d['appointment_duration']))
    service = [d['service_duration'][r] for r, b, side, place in events]
    change = [d['patient_load'][r] * (1 - 2 * side) for r, b, side, place in events]
    M = 2 * (1 + max(H, latest, W) + max(service) + max(map(max, d['travel_time'])))
    K = C + max(d['patient_load'])
    def binary(family, *indices):
        return model.addVar(name=_name(family, *indices), vtype='B', lb=0, ub=1)
    def row(expr, family, *indices):
        model.addCons(expr, name=_name(family, *indices))
    y = [binary('y', r) for r in range(n)]
    t = [model.addVar(name=_name('t', i), vtype='C', lb=0, ub=H) for i in range(m)]
    q = [model.addVar(name=_name('q', i), vtype='C', lb=0, ub=C) for i in range(m)]
    u = [model.addVar(name=_name('u', i), vtype='C', lb=1, ub=m) for i in range(m)]
    assigned = {}
    for v, windows, eligible in _fleet(d, events):
        incoming = {i: [] for i in eligible}
        outgoing = {i: [] for i in eligible + [m]}
        for i in eligible:
            choices = []
            for k, (a, h) in enumerate(windows):
                z = binary('z', v, i, k)
                choices.append(z)
                row(t[i] >= a - M * (1 - z), 'availability', v, i, k, 'open')
                row(t[i] + service[i] <= h + M * (1 - z), 'availability', v, i, k, 'close')
            if choices:
                assigned[v, i] = quicksum(choices)
        for i, j, k, g in _arcs(d, events, v, windows, eligible):
            x = binary('x', v, i, j, k)
            outgoing[i].append(x)
            if j < m:
                incoming[j].append(x)
            if i < m and j < m:
                row(u[j] >= u[i] + 1 - (m + 1) * (1 - x), 'sequence', v, i, j, k)
            finish = t[i] + service[i] if i < m else 0
            arrival = t[j] if j < m else H
            a, h = windows[k]
            slack = M * (1 - x)
            row(arrival >= finish + g - slack, 'travel', v, i, j, k, 'order')
            row(finish + g <= h + slack, 'travel', v, i, j, k, 'close')
            row(arrival >= a + g - slack, 'travel', v, i, j, k, 'open')
            delta = (q[j] - change[j] if j < m else 0) - (q[i] if i < m else 0)
            row(delta <= K * (1 - x), 'balance', v, i, j, k, 'upper')
            row(delta >= -K * (1 - x), 'balance', v, i, j, k, 'lower')
        if outgoing[m]:
            row(quicksum(outgoing[m]) <= 1, 'dispatch', v)
        for i in eligible:
            if (v, i) in assigned:
                for side, terms in [('in', incoming[i]), ('out', outgoing[i])]:
                    total = quicksum(terms) if terms else 0
                    row(assigned[v, i] == total, 'degree', v, i, side)
    forward = {}
    for p in range(0, m, 2):
        r, b, side, place = events[p]
        A = d['appointment_time'][r]
        end = A + d['appointment_duration'][r]
        L, U = (A - W, A) if b == 0 else (end, end + W)
        eligible = [v for v in range(nv) if (v, p) in assigned]
        terms = [assigned[v, p] for v in eligible]
        row(y[r] == (quicksum(terms) if terms else 0), 'cover', r, b)
        row(u[p + 1] >= u[p] + 1 - (m + 1) * (1 - y[r]), 'precedence', r, b)
        row(t[p] >= L - M * (1 - y[r]), 'appointment', r, b, 'pickup')
        row(t[p + 1] <= U + M * (1 - y[r]), 'appointment', r, b, 'dropoff')
        if b == 0:
            forward[r] = p
        for v in eligible:
            row(assigned[v, p] == assigned[v, p + 1], 'pair', r, b, v)
            if b == 1 and r in forward and d['same_vehicle_backward']:
                row(assigned[v, p] == assigned[v, forward[r]], 'continuity', r, v)
    for i in range(m):
        terms = [d['vehicle_capacity'][v] * assigned[v, i] for v in range(nv) if (v, i) in assigned]
        row(q[i] <= (quicksum(terms) if terms else 0), 'capacity', i)
    model.setObjective(quicksum(y), 'maximize')
    return model


def solution_from_model(data, values) -> dict:
    d = data
    events = _events(d)
    m = len(events)
    served = [int(values[_name('y', r)] > 0.5) for r in range(d['num_requests'])]
    vehicles = [[None, None] for r in served]
    routes, times = [], []
    for v, windows, eligible in _fleet(d, events):
        successor = {i: j for i, j, k, g in _arcs(d, events, v, windows, eligible)
                     if values[_name('x', v, i, j, k)] > 0.5}
        route, clock = [], []
        if m in successor:
            start = d['vehicle_start_depot'][v]
            if start >= 0:
                route.append(['start_depot', start])
            i = successor[m]
            while i != m + 1:
                r, b, side, place = events[i]
                vehicles[r][b] = d['vehicles'][v]
                route.append(_tag(d, events[i]))
                clock.append(float(values[_name('t', i)]))
                i = successor[i]
            end = d['vehicle_end_depot'][v]
            if end >= 0:
                route.append(['end_depot', end])
        routes.append(route)
        times.append(clock)
    return {'request_satisfied': served, 'trip_vehicle': vehicles, 'vehicle_route': routes, 'visit_service_start': times}


def model_from_solution(data, solution) -> dict:
    d = data
    events = _events(d)
    m = len(events)
    H = _horizon(d)
    index = {tuple(_tag(d, event)): i for i, event in enumerate(events)}
    values = {_name('y', r): int(flag) for r, flag in enumerate(solution['request_satisfied'])}
    tol = 1e-6
    for v, windows, eligible in _fleet(d, events):
        for i in eligible:
            for k in range(len(windows)):
                values[_name('z', v, i, k)] = 0
        for i, j, k, g in _arcs(d, events, v, windows, eligible):
            values[_name('x', v, i, j, k)] = 0
        visits = [index[tuple(tag)] for tag in solution['vehicle_route'][v] if tag[0] in ('pickup', 'dropoff')]
        clock = solution['visit_service_start'][v]
        previous, finish = m, 0
        if visits:
            for pos, j in enumerate(visits + [m + 1]):
                arrival = clock[pos] if j < m else H
                g = _distance(d, events, v, previous, j)
                k = next(k for k, (a, h) in enumerate(windows)
                         if g <= h - a and max(finish, a) + g <= min(arrival, h) + tol)
                values[_name('x', v, previous, j, k)] = 1
                if j < m:
                    r, b, side, place = events[j]
                    if solution['trip_vehicle'][r][b] != d['vehicles'][v]:
                        raise ValueError('Trip assignment conflicts with the route')
                    finish = arrival + d['service_duration'][r]
                    k = next(k for k, (a, h) in enumerate(windows) if a <= arrival + tol and finish <= h + tol)
                    values[_name('z', v, j, k)] = 1
                    values[_name('t', j)] = float(arrival)
                previous = j
    return values
