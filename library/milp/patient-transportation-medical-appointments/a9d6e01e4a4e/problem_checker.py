import math
import random

OBJECTIVE_SENSE = 'maximize'


def _seq(x):
    return isinstance(x, (list, tuple))


def _number(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def _le(x, y):
    return x <= y or x - y <= 1e-6 + 1e-6 * max(abs(x), abs(y))


def _at(d, field, i):
    xs = d.get(field)
    return xs[i] if _seq(xs) and 0 <= i < len(xs) else None


def _place_exists(d, p):
    return type(p) is int and p >= 0 and _at(d, 'places', p) == p


def check_objects(data):
    d = data
    errors = []
    for field, size in [('places', 'num_places'), ('vehicles', 'num_vehicles'), ('patients', 'num_requests')]:
        ids = d.get(field)
        if not _seq(ids):
            errors.append(f'{field} is missing or is not an ordered list.')
            continue
        if len(ids) != d.get(size):
            errors.append(f'{field} has {len(ids)} entries, inconsistent with {size}.')
        for i, obj in enumerate(ids):
            if field == 'places':
                if type(obj) is not int or obj != i or ids.count(obj) != 1:
                    errors.append(f'Place {obj!r} at position {i} lacks a distinct ID equal to its position.')
                if _at(d, 'place_category', i) not in (0, 1, 2):
                    errors.append(f'Place {obj!r} at position {i} lacks a valid location type.')
            elif field == 'vehicles':
                for endpoint in ('vehicle_start_depot', 'vehicle_end_depot'):
                    p = _at(d, endpoint, i)
                    if type(p) is not int or (p != -1 and not (_place_exists(d, p) and _at(d, 'place_category', p) == 1)):
                        errors.append(f'Vehicle {obj!r} has an invalid or missing {endpoint}.')
            else:
                start = _at(d, 'patient_start', i)
                end = _at(d, 'patient_end', i)
                centre = _at(d, 'patient_destination', i)
                endpoints = (start, end)
                if not all(type(p) is int for p in endpoints) or not any(_place_exists(d, p) for p in endpoints):
                    errors.append(f'Patient {obj!r} lacks a verifiable itinerary of one or two trips.')
                if not (_place_exists(d, centre) and _at(d, 'place_category', centre) == 0) or not all(type(p) is int and (p == -1 or _place_exists(d, p)) for p in endpoints):
                    errors.append(f'Patient {obj!r} has an invalid trip endpoint, medical centre, or absent-trip encoding.')
    return errors


def _trip(d, r, b):
    centre = d['patient_destination'][r]
    appt = d['appointment_time'][r]
    wait = d['max_wait_time']
    if b == 0:
        return d['patient_start'][r], centre, appt - wait, appt
    release = appt + d['appointment_duration'][r]
    return centre, d['patient_end'][r], release, release + wait


def _windows(d, v):
    merged = []
    for a, h in sorted(d['vehicle_availability'][v]):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(h, merged[-1][1]))
        else:
            merged.append((a, h))
    return merged


def _slot(windows, ready, duration):
    for a, h in windows:
        start = max(a, ready)
        if _le(start + duration, h):
            return start
    return None


def _depot_tag(tag, kind, place):
    return _seq(tag) and len(tag) == 2 and tag[0] == kind and tag[1] == place


def check_solution(data, solution):
    d = data
    n, nv = d['num_requests'], d['num_vehicles']
    errors = []
    if not isinstance(solution, dict):
        return ['The solution must contain the four named solution fields.']
    for key, size in [('request_satisfied', n), ('trip_vehicle', n), ('vehicle_route', nv), ('visit_service_start', nv)]:
        if not _seq(solution.get(key)) or len(solution[key]) != size:
            errors.append(f'{key} must contain exactly {size} entries.')
    if errors:
        return errors
    patients, vehicles = d['patients'], d['vehicles']
    seen = {}
    for v in range(nv):
        vid = vehicles[v]
        route = solution['vehicle_route'][v]
        clock = solution['visit_service_start'][v]
        if not _seq(route) or not _seq(clock):
            errors.append(f'Vehicle {vid!r} needs an ordered route and service-time list.')
            continue
        if not route:
            if clock:
                errors.append(f'Unused vehicle {vid!r} has service times.')
            continue
        start, end = d['vehicle_start_depot'][v], d['vehicle_end_depot'][v]
        lo, hi = 0, len(route)
        if start != -1:
            if _depot_tag(route[0], 'start_depot', start):
                lo += 1
            else:
                errors.append(f'Vehicle {vid!r} must start at depot {start}.')
        if end != -1:
            if _depot_tag(route[-1], 'end_depot', end):
                hi -= 1
            else:
                errors.append(f'Vehicle {vid!r} must finish at depot {end}.')
        windows = _windows(d, v)
        previous_place, finish = start, 0.0
        aboard = set()
        used_times = 0
        for pos in range(lo, hi):
            tag = route[pos]
            label = f'Vehicle {vid!r}, route position {pos}'
            if not _seq(tag) or len(tag) != 3 or tag[0] not in ('pickup', 'dropoff') or tag[1] not in patients or tag[2] not in ('forward', 'backward'):
                errors.append(f'{label} has an invalid patient visit or an unexpected depot.')
                continue
            kind, rid, direction = tag
            r = patients.index(rid)
            b = int(direction == 'backward')
            pickup = kind == 'pickup'
            t = clock[used_times] if used_times < len(clock) else None
            used_times += 1
            key = (r, b)
            seen.setdefault(key, []).append((v, pos, kind))
            origin, dest, release, deadline = _trip(d, r, b)
            if -1 in (origin, dest):
                errors.append(f'{label} performs an unrequested {direction} trip for patient {rid!r}.')
                continue
            if d['patient_category'][r] not in d['vehicle_can_take'][v] and pickup:
                errors.append(f'Vehicle {vid!r} is ineligible for patient {rid!r} on the {direction} trip.')
            if pickup:
                aboard.add(key)
                if not _le(sum(d['patient_load'][i] for i, _ in aboard), d['vehicle_capacity'][v]):
                    errors.append(f'{label} exceeds vehicle capacity after pickup.')
            else:
                aboard.discard(key)
            place = origin if pickup else dest
            service = d['service_duration'][r]
            if not _number(t):
                errors.append(f'{label} lacks a finite service-start time.')
                previous_place, finish = place, None
                continue
            if not _le(0, t):
                errors.append(f'{label} starts service before midnight.')
            if pickup and not _le(release, t):
                errors.append(f'{label} picks up patient {rid!r} before the {direction} window.')
            if not pickup and not _le(t, deadline):
                errors.append(f'{label} drops off patient {rid!r} after the {direction} window.')
            if not any(_le(a, t) and _le(t + service, h) for a, h in windows):
                errors.append(f'{label} cannot complete its service within vehicle availability.')
            if previous_place != -1 and finish is not None:
                travel = d['travel_time'][previous_place][place]
                if not _le(finish + travel, t):
                    errors.append(f'{label} leaves insufficient time for preceding service and travel.')
                elif not any(_le(max(finish, a) + travel, min(t, h)) for a, h in windows):
                    errors.append(f'{label} cannot fit the incoming travel into vehicle availability.')
            previous_place, finish = place, t + service
        if used_times == 0:
            errors.append(f'Vehicle {vid!r} has a nonempty route with no patient visits.')
        if len(clock) != used_times:
            errors.append(f'Vehicle {vid!r} needs exactly one service time per patient visit.')
        if used_times and end != -1 and previous_place != -1 and finish is not None:
            if _slot(windows, finish, d['travel_time'][previous_place][end]) is None:
                errors.append(f'Vehicle {vid!r} cannot reach its ending depot during availability.')
    for r in range(n):
        rid = patients[r]
        pair = solution['trip_vehicle'][r]
        if not _seq(pair) or len(pair) != 2:
            errors.append(f'Patient {rid!r} needs two directional assignment entries.')
            pair = (None, None)
        performed = []
        for b, direction in enumerate(('forward', 'backward')):
            origin, dest, _, _ = _trip(d, r, b)
            records = seen.get((r, b), [])
            assigned = pair[b]
            if -1 in (origin, dest):
                if assigned is not None:
                    errors.append(f'Patient {rid!r} has a vehicle assigned to an absent {direction} trip.')
                continue
            if assigned is None and not records:
                performed.append(False)
                continue
            complete = False
            if assigned is not None and assigned in vehicles and len(records) == 2:
                v = vehicles.index(assigned)
                first, last = records
                complete = first[0] == last[0] == v and first[1] < last[1] and first[2] == 'pickup' and last[2] == 'dropoff'
            if not complete:
                errors.append(f'Patient {rid!r} needs one pickup followed by one drop-off on the assigned {direction} vehicle.')
            performed.append(complete)
        full = bool(performed) and all(performed)
        flag = solution['request_satisfied'][r]
        if not _number(flag) or not any(_le(x, flag) and _le(flag, x) for x in (0, 1)):
            errors.append(f'Patient {rid!r} has a nonbinary satisfaction indicator.')
        elif bool(round(flag)) != full:
            errors.append(f'Patient {rid!r} has a satisfaction indicator inconsistent with its complete itinerary.')
        if full and len(performed) == 2 and d['same_vehicle_backward'] and pair[0] != pair[1]:
            errors.append(f'Patient {rid!r} requires the same vehicle in both directions.')
    return errors


def solution_objective(data, solution):
    return float(sum(round(x) for x in solution['request_satisfied']))


def _append_trip(d, windows, tail, v, r, b, rng):
    origin, dest, release, deadline = _trip(d, r, b)
    loc, ready = tail
    travel = d['travel_time']
    if loc != -1:
        g = travel[loc][origin]
        depart = _slot(windows, ready, g)
        if depart is None:
            return None
        ready = depart + g
    service = d['service_duration'][r]
    earliest = max(ready, release, 0)
    g = travel[origin][dest]
    slack = max(0.0, deadline - earliest - service - g)
    extra = rng.random() * slack if rng.random() < 0.65 else 0.0
    for delay in (extra, 0.0):
        pickup = _slot(windows, earliest + delay, service)
        if pickup is None:
            continue
        depart = _slot(windows, pickup + service, g)
        if depart is None:
            continue
        arrival = depart + g
        drop_delay = rng.random() * max(0.0, deadline - arrival) if delay > 0 else 0.0
        drop = _slot(windows, arrival + drop_delay, service)
        if drop is None or not _le(drop, deadline):
            continue
        finish = drop + service
        end = d['vehicle_end_depot'][v]
        if end == -1 or _slot(windows, finish, travel[dest][end]) is not None:
            return (v, b, pickup, drop, dest, finish)
    return None


def _itinerary(d, windows, tails, eligible, r, directions, plan, rng):
    if len(plan) == len(directions):
        return plan
    b = directions[len(plan)]
    candidates = eligible[:]
    rng.shuffle(candidates)
    if plan and d['same_vehicle_backward']:
        candidates = [plan[0][0]]
    for v in candidates:
        tail = plan[-1][4:] if plan and plan[-1][0] == v else tails[v]
        step = _append_trip(d, windows[v], tail, v, r, b, rng)
        if step is not None:
            result = _itinerary(d, windows, tails, eligible, r, directions, plan + [step], rng)
            if result is not None:
                return result
    return None


def random_solutions(data, seed, count):
    d = data
    rng = random.Random(seed)
    n, nv = d['num_requests'], d['num_vehicles']
    windows = [_windows(d, v) for v in range(nv)]
    eligible = [[v for v in range(nv) if d['patient_category'][r] in d['vehicle_can_take'][v] and _le(d['patient_load'][r], d['vehicle_capacity'][v])] for r in range(n)]
    results, keys = [], set()
    for attempt in range(max(32, 12 * count)):
        if len(results) >= count:
            break
        flags = [0] * n
        pairs = [[None, None] for _ in range(n)]
        routes = [[] for _ in range(nv)]
        clocks = [[] for _ in range(nv)]
        tails = [(p, 0.0) for p in d['vehicle_start_depot']]
        order = list(range(n))
        rng.shuffle(order)
        if attempt == 0 or rng.random() < 0.5:
            order.sort(key=lambda r: d['appointment_time'][r])
        limit = n if attempt == 0 else (0 if attempt == 1 else rng.randint(0, n))
        for r in order[:limit]:
            directions = [b for b in (0, 1) if -1 not in _trip(d, r, b)[:2]]
            if not directions:
                continue
            chosen = directions
            if attempt > 1 and len(directions) == 2 and rng.random() < 0.08:
                chosen = [rng.choice(directions)]
            plan = _itinerary(d, windows, tails, eligible[r], r, chosen, [], rng)
            if plan is None:
                continue
            flags[r] = int(len(chosen) == len(directions))
            for v, b, pickup, drop, place, finish in plan:
                direction = ('forward', 'backward')[b]
                rid = d['patients'][r]
                pairs[r][b] = d['vehicles'][v]
                routes[v].extend([['pickup', rid, direction], ['dropoff', rid, direction]])
                clocks[v].extend([pickup, drop])
                tails[v] = (place, finish)
        for v, route in enumerate(routes):
            if route:
                start, end = d['vehicle_start_depot'][v], d['vehicle_end_depot'][v]
                if start != -1:
                    route.insert(0, ['start_depot', start])
                if end != -1:
                    route.append(['end_depot', end])
        sol = {'request_satisfied': flags, 'trip_vehicle': pairs, 'vehicle_route': routes, 'visit_service_start': clocks}
        key = repr(sol)
        if key not in keys and not check_solution(d, sol):
            keys.add(key)
            results.append(sol)
    return results