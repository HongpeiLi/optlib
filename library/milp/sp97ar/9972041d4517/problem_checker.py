import math
import random

OBJECTIVE_SENSE = 'minimize'
TOL = 1e-6
FIELD = 'operate_route_configuration'


def _below(a, b):
    return b - a > TOL + TOL * max(abs(a), abs(b))


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _index(x, n):
    return type(x) is int and 0 <= x < n


def _sequence(x):
    return isinstance(x, (list, tuple))


def _at(seq, i):
    return seq[i] if _sequence(seq) and 0 <= i < len(seq) else None


def _count(data, key):
    n = data.get(key)
    return n if type(n) is int and n >= 0 else None


def _valid_link(link, stations):
    return (stations is not None and _sequence(link) and len(link) == 2
            and all(_index(v, stations) for v in link))


def _itinerary(route, links, num_links, stations):
    if not _sequence(route) or not route or num_links is None:
        return False
    if not all(_index(e, num_links) and _valid_link(_at(links, e), stations) for e in route):
        return False
    if len(set(route)) != len(route):
        return False
    # Undirected links allow either orientation of the first link. After that,
    # the current station determines the orientation of every subsequent link.
    for start in links[route[0]]:
        current = start
        visited = {start}
        for i, e in enumerate(route):
            u, v = links[e]
            if current == u:
                current = v
            elif current == v:
                current = u
            else:
                break
            if current in visited and not (i == len(route) - 1 and current == start):
                break
            visited.add(current)
        else:
            return True
    return False


def _duration_ok(data, r, route, num_links):
    total = _at(data.get('route_duration_minutes'), r)
    turn = _at(data.get('turnaround_minutes'), r)
    if not all(_number(t) and t >= 0 for t in (total, turn)):
        return False
    if not _sequence(route) or not route or num_links is None:
        return False
    run = data.get('link_run_minutes')
    times = []
    for e in route:
        if not _index(e, num_links):
            return False
        t = _at(run, e)
        if not _number(t) or t < 0:
            return False
        times.append(t)
    return not _below(total, math.fsum(times) + turn)


def check_objects(data):
    errors = []
    stations = _count(data, 'num_stations')
    num_links = _count(data, 'num_links')
    num_routes = _count(data, 'num_routes')
    links = data.get('track_links')
    routes = data.get('candidate_routes')
    for field, records, n in [('track_links', links, num_links), ('candidate_routes', routes, num_routes)]:
        if n is None or not _sequence(records) or len(records) != n:
            errors.append(f'{field} must contain exactly the declared number of objects.')
    link_count = max(num_links or 0, len(links) if _sequence(links) else 0)
    for e in range(link_count):
        if not _valid_link(_at(links, e), stations):
            errors.append(f'Physical track link {e} must have two endpoints in the station network.')
    route_count = max(num_routes or 0, len(routes) if _sequence(routes) else 0)
    for r in range(route_count):
        route = _at(routes, r)
        if not _itinerary(route, links, num_links, stations):
            errors.append(f'Candidate route {r} must traverse an ordered path or cycle of physical links.')
        if not _duration_ok(data, r, route, num_links):
            errors.append(f'Candidate route {r} needs a documented duration covering its link running times and minimum turnaround.')
    cap = data.get('seats_per_coach')
    if not _number(cap) or cap <= 0 or cap != int(cap):
        errors.append('The common coach type must specify one positive integer seat capacity.')
    return errors


def _axes(data):
    frequencies = sorted({f for f in data['allowed_frequencies'] if type(f) is int and f > 0})
    coaches = range(data['min_coaches'], data['max_coaches'] + 1)
    return frequencies, coaches


def _binary(x):
    if isinstance(x, bool):
        return int(x)
    if _number(x):
        for bit in (0, 1):
            if abs(x - bit) <= TOL + TOL * max(abs(x), bit):
                return bit
    return None


def _decode(data, solution):
    errors = []
    selected = []
    frequencies, coaches = _axes(data)
    matrix = solution.get(FIELD) if isinstance(solution, dict) else None
    if not _sequence(matrix) or len(matrix) != data['num_routes']:
        return [], [f'{FIELD} must have one row per declared route.']
    for r, row in enumerate(matrix):
        if not _sequence(row) or len(row) != len(frequencies):
            errors.append(f'Route {r} must have one configuration row per positive allowed frequency.')
            continue
        for f, entries in zip(frequencies, row):
            if not _sequence(entries) or len(entries) != len(coaches):
                errors.append(f'Route {r}, frequency {f} must have one decision per allowed coach count.')
                continue
            for c, x in zip(coaches, entries):
                bit = _binary(x)
                if bit is None:
                    errors.append(f'Configuration ({r}, {f}, {c}) must be binary.')
                elif bit:
                    selected.append((r, f, c))
    return selected, errors


def check_solution(data, solution):
    selected, errors = _decode(data, solution)
    if errors:
        return errors
    num_links = data['num_links']
    service = [0] * num_links
    seats = [0] * num_links
    used = [0] * data['num_routes']
    for r, f, c in selected:
        used[r] += 1
        for e in set(data['candidate_routes'][r]):
            service[e] += f
            seats[e] += f * c * data['seats_per_coach']
    for r, n in enumerate(used):
        if n > 1:
            errors.append(f'Route {r} selects {n} configurations and may select at most one.')
    for e in range(num_links):
        if _below(service[e], data['min_link_frequency'][e]):
            errors.append(f'Link {e} has too few trains per hour ({service[e]}).')
        if _below(data['max_link_frequency'][e], service[e]):
            errors.append(f'Link {e} has too many trains per hour ({service[e]}).')
        if _below(seats[e], data['link_seat_demand'][e]):
            errors.append(f'Link {e} has insufficient seats per hour ({seats[e]}).')
    return errors


def solution_objective(data, solution):
    selected, errors = _decode(data, solution)
    if errors:
        raise ValueError(' '.join(errors))
    costs = []
    for r, f, c in selected:
        minutes = data['route_duration_minutes'][r]
        fleet = (minutes * f + 59) // 60 if type(minutes) is int else math.ceil(minutes * f / 60)
        fixed = fleet * (data['fixed_train_cost'] + c * data['fixed_coach_cost'])
        distance = data['route_length_km'][r] * f
        variable = distance * (data['variable_train_cost'] + c * data['variable_coach_cost'])
        costs.append(fixed + variable)
    return math.fsum(costs)


def _walk(data, rng, frequencies, coaches, prefer_singletons, budget):
    n = data['num_routes']
    m = data['num_links']
    routes = [tuple(dict.fromkeys(data['candidate_routes'][r])) for r in range(n)]
    order = list(range(n))
    rng.shuffle(order)
    order.sort(key=lambda r: len(routes[r]) == 1)
    capacity = data['seats_per_coach']
    max_f = max(frequencies, default=0)
    max_seats = capacity * data['max_coaches']
    lower = data['min_link_frequency']
    upper = data['max_link_frequency']
    demand = data['link_seat_demand']
    options = [(0, 0)] + [(f, c) for f in frequencies for c in coaches]
    remaining = [0] * m
    trains = [0] * m
    seats = [0] * m
    plan = [(0, 0)] * n
    for edges in routes:
        for e in edges:
            remaining[e] += max_f

    def choices(r):
        values = options.copy()
        rng.shuffle(values)
        if len(routes[r]) > 1 and (prefer_singletons or rng.random() < 0.7):
            values.remove((0, 0))
            values.insert(0, (0, 0))
        return iter(values)

    def viable(e, extra_trains, extra_seats, future):
        total = trains[e] + extra_trains
        if _below(upper[e], total) or _below(total + future, lower[e]):
            return False
        # Bound the seats that future trains can supply using both the undecided
        # routes and the largest integer service accepted by the upper bound.
        allowed_total = math.floor((upper[e] + TOL) / (1 - TOL))
        possible = min(future, max(0, allowed_total - total))
        return not _below(seats[e] + extra_seats + possible * max_seats, demand[e])

    def apply(r, option, sign):
        f, c = option
        for e in routes[r]:
            remaining[e] -= sign * max_f
            trains[e] += sign * f
            seats[e] += sign * f * c * capacity

    if any(not viable(e, 0, 0, remaining[e]) for e in range(m)):
        return
    if not n:
        yield ()
        return
    stack = [choices(order[0])]
    while stack and budget > 0:
        depth = len(stack) - 1
        r = order[depth]
        option = next(stack[-1], None)
        if option is None:
            stack.pop()
            if depth:
                parent = order[depth - 1]
                apply(parent, plan[parent], -1)
            continue
        budget -= 1
        f, c = option
        if not all(viable(e, f, f * c * capacity, remaining[e] - max_f) for e in routes[r]):
            continue
        plan[r] = option
        if depth + 1 == n:
            yield tuple(plan)
        else:
            apply(r, option, 1)
            stack.append(choices(order[depth + 1]))


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    frequencies, coaches = _axes(data)
    width = 1 + len(frequencies) * len(coaches)
    budget = max(4096, 4 * (1 + data['num_routes']) * width)
    found = []
    seen = set()
    restarts = min(16, max(4, count))
    for attempt in range(restarts + 1):
        last = attempt == restarts
        limit = budget + (max(budget, 100 * count * width) if last else 0)
        for plan in _walk(data, rng, frequencies, coaches, attempt == 0, limit):
            if plan in seen:
                continue
            seen.add(plan)
            matrix = [[[int(option == (f, c)) for c in coaches] for f in frequencies] for option in plan]
            solution = {FIELD: matrix}
            if not check_solution(data, solution):
                found.append(solution)
                if len(found) == count:
                    return found
                if not last:
                    break
    return found
