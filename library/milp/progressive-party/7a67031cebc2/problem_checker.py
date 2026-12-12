import itertools
import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'


def _binary_field(solution, name, shape):
    try:
        values = np.asarray(solution[name])
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ValueError(f'{name} must be a numeric array of shape {shape}.') from None
    if values.shape != shape:
        raise ValueError(f'{name} has shape {values.shape}, expected {shape}.')
    if values.dtype.kind not in 'biuf':
        raise ValueError(f'{name} must contain numeric binary values.')
    values = values.astype(float, copy=False)
    finite = np.isfinite(values)
    near_zero = np.abs(values) <= 1e-6 + 1e-6 * np.abs(values)
    near_one = np.abs(values - 1.0) <= 1e-6 + 1e-6 * np.maximum(1.0, np.abs(values))
    invalid = ~(finite & (near_zero | near_one))
    if invalid.any():
        index = tuple(int(i) for i in np.argwhere(invalid)[0])
        raise ValueError(f'{name}{index} must be binary, received {values[index]}.')
    return near_one


def check_solution(data, solution):
    n = data['num_boats']
    periods = data['num_periods']
    errors = []
    try:
        hosts = _binary_field(solution, 'host_boats', (n,))
    except ValueError as error:
        errors.append(str(error))
    try:
        visits = _binary_field(solution, 'guest_visits', (n, n, periods))
    except ValueError as error:
        errors.append(str(error))
    if errors:
        return errors

    crews = data['crew_sizes']
    capacities = data['boat_capacities']
    issues = {}
    earlier_pairs = set()
    visited_hosts = [set() for _ in range(n)]
    for t in range(periods):
        aboard = [[] for _ in range(n)]
        for g in range(n):
            destinations = np.flatnonzero(visits[g, :, t])
            if hosts[g]:
                if len(destinations):
                    issues.setdefault('host_visit', f'Host crew {g + 1} makes a guest visit in period {t + 1}.')
                continue
            if len(destinations) != 1:
                issues.setdefault('assignment', f'Guest crew {g + 1} makes {len(destinations)} visits in period {t + 1}, expected one.')
            for b in destinations:
                if not hosts[b]:
                    issues.setdefault('destination', f'Guest crew {g + 1} visits boat {b + 1} in period {t + 1}, but that boat is a guest boat.')
                    continue
                if b in visited_hosts[g]:
                    issues.setdefault('revisit', f'Guest crew {g + 1} revisits host {b + 1} in period {t + 1}.')
                visited_hosts[g].add(b)
                aboard[b].append(g)

        current_pairs = set()
        for b in range(n):
            if not hosts[b]:
                continue
            load = crews[b] + sum(crews[g] for g in aboard[b])
            capacity = capacities[b]
            if load - capacity > 1e-6 + 1e-6 * max(abs(load), abs(capacity)):
                issues.setdefault('capacity', f'Host {b + 1} carries {load} people in period {t + 1}, exceeding capacity {capacity}.')
            for pair in itertools.combinations(aboard[b], 2):
                if pair in earlier_pairs:
                    i, j = pair
                    issues.setdefault('meeting', f'Guest crews {i + 1} and {j + 1} meet again at host {b + 1} in period {t + 1}.')
                current_pairs.add(pair)
        earlier_pairs.update(current_pairs)
    return list(issues.values())


def solution_objective(data, solution):
    hosts = _binary_field(solution, 'host_boats', (data['num_boats'],))
    return float(hosts.sum())


def _place_guest(g, hosts, crews, spare, visitors, periods, rng):
    size = crews[g]
    destinations = [b for b in range(len(hosts)) if b != g and hosts[b]]
    choices = [[b for b in destinations if spare[b][t] >= size] for t in range(periods)]
    if any(not options for options in choices) or len(set(itertools.chain.from_iterable(choices))) < periods:
        return None
    for _ in range(12):
        order = list(range(periods))
        rng.shuffle(order)
        order.sort(key=lambda t: len(choices[t]))
        route = [-1] * periods
        used_hosts = set()
        companions = set()
        for t in order:
            options = [b for b in choices[t] if b not in used_hosts and companions.isdisjoint(visitors[b][t])]
            if not options:
                break
            b = rng.choice(options)
            route[t] = b
            used_hosts.add(b)
            companions.update(visitors[b][t])
        else:
            for t, b in enumerate(route):
                spare[b][t] -= size
                visitors[b][t].append(g)
            hosts[g] = 0
            return route
    return None


def random_solutions(data, seed, count):
    rng = random.Random(seed)
    n = data['num_boats']
    periods = data['num_periods']
    crews = data['crew_sizes']
    capacities = data['boat_capacities']
    results = []
    seen = set()
    for _ in range(max(32, 12 * count)):
        if len(results) >= count:
            break
        hosts = [int(crews[b] <= capacities[b]) for b in range(n)]
        required = [g for g in range(n) if not hosts[g]]
        optional = [g for g in range(n) if hosts[g]]
        rng.shuffle(required)
        required.sort(key=lambda g: crews[g], reverse=True)
        rng.shuffle(optional)
        spare = [[capacities[b] - crews[b]] * periods for b in range(n)]
        visitors = [[[] for _ in range(periods)] for _ in range(n)]
        routes = {}
        for g in required:
            route = _place_guest(g, hosts, crews, spare, visitors, periods, rng)
            if route is None:
                break
            routes[g] = route
        else:
            target = rng.randrange(len(optional) + 1)
            for g in optional:
                if target == 0:
                    break
                if any(visitors[g]):
                    continue
                route = _place_guest(g, hosts, crews, spare, visitors, periods, rng)
                if route is not None:
                    routes[g] = route
                    target -= 1
            signature = tuple((g, tuple(routes[g])) for g in sorted(routes))
            if signature in seen:
                continue
            visits = [[[0] * periods for _ in range(n)] for _ in range(n)]
            for g, route in routes.items():
                for t, b in enumerate(route):
                    visits[g][b][t] = 1
            candidate = {'host_boats': hosts, 'guest_visits': visits}
            if not check_solution(data, candidate):
                results.append(candidate)
                seen.add(signature)
    return results