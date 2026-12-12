import math
import random

OBJECTIVE_SENSE = 'maximize'


def _seq(x):
    return isinstance(x, (list, tuple))


def _num(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def _le(a, b):
    return a <= b or a - b <= 1e-6 + 1e-6 * max(abs(a), abs(b))


def _bit(x):
    if _num(x):
        for b in (0, 1):
            if _le(x, b) and _le(b, x):
                return b
    return None


def _id(x):
    return isinstance(x, (str, int)) and not isinstance(x, bool)


def _rows(data, key):
    value = data.get(key)
    return value if _seq(value) else ()


def _users(rows):
    return {r[0] for r in rows if _seq(r) and len(r) and _id(r[0])}


def _clock(row):
    return _num(row[3]) and _num(row[4]) and _le(row[3], row[4])


def check_objects(data):
    errors = []
    fields = [('location_ids', 'num_locations'), ('map_arcs', 'num_arcs'), ('driver_offers', 'num_driver_offers'), ('driver_routes', 'num_driver_offers'), ('rider_requests', 'num_rider_requests')]
    for field, count in fields:
        n = data.get(count)
        if type(n) is not int or n < 0 or not _seq(data.get(field)) or len(data[field]) != n:
            errors.append(f'{field} must contain the number of entries declared by {count}.')
    ids = _rows(data, 'location_ids')
    locations = {v for v in ids if _id(v)}
    if len(locations) != len(ids):
        errors.append('Map locations must have distinct identifiers.')
    edges = set()
    for i, arc in enumerate(_rows(data, 'map_arcs')):
        if not (_seq(arc) and len(arc) == 5 and all(_id(v) and v in locations for v in arc[:2]) and all(_num(v) for v in arc[2:]) and arc[2] >= 0 and arc[3] >= 0):
            errors.append(f'Map arc {i} needs map endpoints, a nonnegative distance and travel time, and a finite cost.')
        else:
            edges.add((arc[0], arc[1]))
    offers = _rows(data, 'driver_offers')
    routes = _rows(data, 'driver_routes')
    requests = _rows(data, 'rider_requests')
    for d, route in enumerate(routes):
        offer = offers[d] if d < len(offers) else None
        if not (_seq(route) and len(route) and _seq(offer) and len(offer) >= 3 and route[0] == offer[1] and route[-1] == offer[2]):
            errors.append(f'Offered route {d} must start and end at the endpoints of offer {d}.')
        if not (_seq(route) and len(route) and all(_id(v) and v in locations for v in route) and all((u, v) in edges for u, v in zip(route, route[1:]))):
            errors.append(f'Offered route {d} must traverse map locations connected by directed arcs.')
    for d, o in enumerate(offers):
        if not (_seq(o) and len(o) == 6 and _id(o[0]) and all(_id(v) and v in locations for v in o[1:3]) and _clock(o) and _num(o[5]) and o[5] >= 0 and int(o[5]) == o[5] and d < len(routes) and _seq(routes[d]) and len(routes[d])):
            errors.append(f'Driver trip offer {d} needs a user, map endpoints, a route, an ordered time window and a nonnegative whole number of seats.')
    for r, req in enumerate(requests):
        if not (_seq(req) and len(req) >= 5 and _id(req[0]) and all(_id(v) and v in locations for v in req[1:3]) and _clock(req)):
            errors.append(f'Rider trip request {r} needs a user, map endpoints and an ordered travel window.')
    common = _users(offers) & _users(requests)
    seen = set()
    if not _seq(data.get('shifter_user_ids')):
        errors.append('The shifter identifier list is missing or malformed.')
    for i, uid in enumerate(_rows(data, 'shifter_user_ids')):
        if not _id(uid) or uid not in common:
            errors.append(f'Shifter entry {i} must identify a user with both an offer and a request.')
        elif uid in seen:
            errors.append(f'Shifter {uid} appears more than once.')
        else:
            seen.add(uid)
    for uid in sorted(common - seen, key=str):
        errors.append(f'Shifter {uid} has an offer and a request and is missing from the shifter list.')
    return errors


def _travel(data):
    edges = {}
    for u, v, _, t, _ in data['map_arcs']:
        edges[u, v] = min(t, edges.get((u, v), math.inf))
    return [[edges[u, v] for u, v in zip(route, route[1:])] for route in data['driver_routes']]


def _pairs(route, req):
    return [(p, q) for p, u in enumerate(route) if u == req[1] for q in range(p + 1, len(route)) if route[q] == req[2]]


def _fit(options, nseg, seats):
    load = [0] * nseg
    ambiguous = []
    for pairs in options:
        if len(pairs) == 1:
            p, q = pairs[0]
            for k in range(p, q):
                load[k] += 1
        else:
            ambiguous.append(pairs)
    if any(not _le(v, seats) for v in load):
        return False
    ambiguous.sort(key=len)
    def place(i):
        if i == len(ambiguous):
            return True
        for p, q in ambiguous[i]:
            if all(_le(load[k] + 1, seats) for k in range(p, q)):
                for k in range(p, q):
                    load[k] += 1
                if place(i + 1):
                    return True
                for k in range(p, q):
                    load[k] -= 1
        return False
    return place(0)


def check_solution(data, solution):
    errors = check_objects(data)
    if errors:
        return errors
    if not isinstance(solution, dict):
        return ['A solution must provide the assignment matrix, roles and route schedules.']
    offers, requests = data['driver_offers'], data['rider_requests']
    nd, nr = data['num_driver_offers'], data['num_rider_requests']
    shifters = data['shifter_user_ids']
    fields = [('rider_assignments', nr), ('shifter_drives', len(shifters)), ('route_arrival_times', nd), ('route_departure_times', nd)]
    for key, length in fields:
        if not _seq(solution.get(key)) or len(solution[key]) != length:
            errors.append(f'{key} must have {length} entries.')
    if errors:
        return errors
    aboard = [[] for _ in offers]
    rides = {uid: 0 for uid in shifters}
    for r, row in enumerate(solution['rider_assignments']):
        if not _seq(row) or len(row) != nd:
            errors.append(f'Request {r} needs one assignment entry per offer.')
            continue
        uid = requests[r][0]
        total = 0
        for d, value in enumerate(row):
            bit = _bit(value)
            if bit is None:
                errors.append(f'Assignment of request {r} to offer {d} must be binary.')
            elif bit:
                total += 1
                aboard[d].append(r)
                if uid == offers[d][0]:
                    errors.append(f'Request {r} cannot ride on its own offer {d}.')
        if total > 1:
            errors.append(f'Request {r} is assigned to multiple offers.')
        if uid in rides:
            rides[uid] += total
    roles = {}
    for uid, value in zip(shifters, solution['shifter_drives']):
        role = _bit(value)
        roles[uid] = role
        if role is None:
            errors.append(f'Shifter {uid} needs a binary driving decision.')
        elif role + rides[uid] != 1:
            errors.append(f'Shifter {uid} must either drive or take exactly one passenger trip.')
    travel = _travel(data)
    for d, passengers in enumerate(aboard):
        uid, _, _, earliest, latest, seats = offers[d]
        route = data['driver_routes'][d]
        a = solution['route_arrival_times'][d]
        b = solution['route_departure_times'][d]
        if not passengers:
            if not (_seq(a) and len(a) == 0 and _seq(b) and len(b) == 0):
                errors.append(f'Unused offer {d} needs empty schedule rows in the solution format.')
            continue
        if uid in rides and (rides[uid] or roles[uid] != 1):
            errors.append(f'Shifter {uid} must drive to carry passengers on offer {d}.')
        scheduled = all(_seq(row) and len(row) == len(route) and all(_num(x) for x in row) for row in (a, b))
        if not scheduled:
            errors.append(f'Offer {d} needs finite arrival and departure times at every route position.')
        else:
            if not _le(earliest, b[0]) or not _le(a[-1], latest):
                errors.append(f'Offer {d} violates its driver time window.')
            if any(not _le(t, s) for t, s in zip(a, b)):
                errors.append(f'Offer {d} departs a route position before arriving there.')
            for p in range(len(route) - 1):
                elapsed = 0.0
                for q in range(p + 1, len(route)):
                    elapsed += travel[d][q - 1]
                    if not _le(b[p] + elapsed, a[q]):
                        errors.append(f'Offer {d} allows insufficient travel time from position {p} to {q}.')
                        break
        options = []
        for r in passengers:
            req = requests[r]
            pairs = _pairs(route, req)
            if not pairs:
                errors.append(f'Request {r} has no ordered pickup and drop-off on offer {d}.')
                continue
            if scheduled:
                pairs = [(p, q) for p, q in pairs if _le(req[3], b[p]) and _le(a[q], req[4])]
                if not pairs:
                    errors.append(f'Offer {d} misses the travel window of request {r}.')
                    continue
            options.append(pairs)
        if not _fit(options, len(route) - 1, seats):
            errors.append(f'Offer {d} exceeds its passenger seats on a route segment for every possible choice of stops.')
    return errors


def solution_objective(data, solution):
    return float(sum(any(_bit(v) == 1 for v in row) for row in solution['rider_assignments']))


def _schedule(offer, requests, legs, trips):
    n = len(legs) + 1
    lower = [-math.inf] * n
    upper = [math.inf] * n
    lower[0], upper[-1] = offer[3], offer[4]
    for r, p, q in trips:
        lower[p] = max(lower[p], requests[r][3])
        upper[q] = min(upper[q], requests[r][4])
    a, b = [], []
    slack = math.inf
    for k in range(n):
        arrival = lower[0] if k == 0 else b[-1] + legs[k - 1]
        if not _le(arrival, upper[k]):
            return None
        a.append(arrival)
        b.append(max(arrival, lower[k]))
        slack = min(slack, upper[k] - arrival)
    return a, b, max(0.0, slack)


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    offers, requests = data['driver_offers'], data['rider_requests']
    travel = _travel(data)
    candidates = [[] for _ in requests]
    for r, req in enumerate(requests):
        for d, route in enumerate(data['driver_routes']):
            if req[0] == offers[d][0] or offers[d][5] < 1:
                continue
            for p, q in _pairs(route, req):
                if _schedule(offers[d], requests, travel[d], [(r, p, q)]) is not None:
                    candidates[r].append((d, p, q))
    results, seen = [], set()
    for attempt in range(12 * count + 1):
        trips = [[] for _ in offers]
        loads = [[0] * len(legs) for legs in travel]
        riders, drivers = set(), set()
        order = list(range(len(requests)))
        rng.shuffle(order)
        keep = 0.0 if attempt == 1 else (1.0 if attempt == 0 else rng.uniform(0.1, 1.0))
        for r in order:
            uid = requests[r][0]
            if uid in drivers or uid in riders or rng.random() >= keep:
                continue
            choices = candidates[r][:]
            rng.shuffle(choices)
            for d, p, q in choices:
                driver = offers[d][0]
                if driver in riders or any(loads[d][k] >= offers[d][5] for k in range(p, q)):
                    continue
                trip = (r, p, q)
                if _schedule(offers[d], requests, travel[d], trips[d] + [trip]) is None:
                    continue
                trips[d].append(trip)
                for k in range(p, q):
                    loads[d][k] += 1
                riders.add(uid)
                drivers.add(driver)
                break
        x = [[0] * len(offers) for _ in requests]
        arrivals, departures = [], []
        for d, group in enumerate(trips):
            if group:
                for r, _, _ in group:
                    x[r][d] = 1
                a, b, slack = _schedule(offers[d], requests, travel[d], group)
                delay = rng.random() * slack
                arrivals.append([t + delay for t in a])
                departures.append([t + delay for t in b])
            else:
                arrivals.append([])
                departures.append([])
        key = (tuple(tuple(row) for row in x), tuple(tuple(row) for row in departures))
        if key not in seen:
            sol = {'rider_assignments': x, 'shifter_drives': [int(uid not in riders) for uid in data['shifter_user_ids']], 'route_arrival_times': arrivals, 'route_departure_times': departures}
            if not check_solution(data, sol):
                results.append(sol)
                seen.add(key)
        if len(results) == count or not any(candidates):
            break
    return results
