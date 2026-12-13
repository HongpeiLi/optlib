import heapq
import math
import random
import pyscipopt


parameter_schema = [
    {'name': 'districts', 'type': 'integer', 'default': 48, 'minimum': 6, 'maximum': 384, 'role': 'size', 'description': 'Number of districts with two stations each.'},
    {'name': 'routes_per_link', 'type': 'integer', 'default': 6, 'minimum': 2, 'maximum': 10, 'role': 'difficulty', 'description': 'Number of distinct through paths sampled per anchor link when available.'}
]

DATA_FIELDS = {
    'num_stations': 'Number of stations. Station 2*d+s belongs to district d and corridor s, both numbered from zero.',
    'num_links': 'Number of physical undirected track links, indexed from zero by e.',
    'num_routes': 'Number of candidate railway routes, indexed from zero by r.',
    'track_links': 'track_links[e] is the pair of endpoint station IDs of physical link e.',
    'candidate_routes': 'candidate_routes[r] lists link IDs in traversal order from the first to the last station of the canonical route.',
    'allowed_frequencies': 'Ascending service frequencies in trains per hour, including zero for an idle route.',
    'min_coaches': 'Minimum coaches per train on an operated route.',
    'max_coaches': 'Maximum coaches per train on an operated route.',
    'seats_per_coach': 'Number of seats in one coach of the common coach type.',
    'min_link_frequency': 'min_link_frequency[e] is the minimum train service on link e in trains per hour.',
    'max_link_frequency': 'max_link_frequency[e] is the maximum train service on link e in trains per hour.',
    'link_seat_demand': 'link_seat_demand[e] is the required capacity on link e in seats per hour.',
    'route_length_km': 'route_length_km[r] is the distance traveled in one traversal of route r in kilometers.',
    'route_duration_minutes': 'route_duration_minutes[r] is the duration of route r in minutes, including terminal turnaround.',
    'fixed_train_cost': 'Hourly capital and personnel cost in monetary units per train-hour of required fleet.',
    'fixed_coach_cost': 'Hourly capital and personnel cost in monetary units per coach-hour of required fleet.',
    'variable_train_cost': 'Distance-dependent operating cost in monetary units per train-kilometer.',
    'variable_coach_cost': 'Distance-dependent operating cost in monetary units per coach-kilometer.',
    'station_positions': 'station_positions[v] gives longitudinal and transverse coordinates of station v in kilometers.',
    'link_length_km': 'link_length_km[e] is the physical length of link e in kilometers rounded to one decimal place.',
    'link_run_minutes': 'link_run_minutes[e] is the scheduled traversal time of link e in minutes including its stop allowance.',
    'turnaround_minutes': 'turnaround_minutes[r] is the minimum servicing time at the final station of route r in minutes.',
    'passenger_markets': 'passenger_markets[m] gives origin station ID, destination station ID and requested passengers per hour, assigned to one shortest-distance itinerary.'
}

SOLUTION_FIELDS = {
    'operate_route_configuration': 'Binary array [r][i][j] in route, ascending positive frequency and ascending coach-count order. One selects that service for the whole route. All zeros leave the route idle.'
}


def _edge_ids(path, adj):
    return [next(e for v, e in adj[u] if v == w) for u, w in zip(path, path[1:])]


def _route_pool(links, adj, count, rng):
    by_anchor = [[] for _ in links]

    def extend(path, edges):
        if len(edges) >= 4 and path[0] < path[-1]:
            for e in edges:
                by_anchor[e].append(path)
        if len(edges) < 8:
            for v, e in adj[path[-1]]:
                if v not in path:
                    extend(path + (v,), edges + (e,))

    for u in range(len(adj)):
        extend((u,), ())
    chosen = {tuple(sorted(link)) for link in links}
    for paths in by_anchor:
        chosen.update(rng.sample(paths, min(count, len(paths))))
    return sorted(chosen)


def _shortest(origin, destination, adj, tenths):
    # Integer distances make lexicographic station-path ties exact.
    queue = [(0, (origin,))]
    settled = set()
    while queue:
        distance, path = heapq.heappop(queue)
        u = path[-1]
        if u in settled:
            continue
        if u == destination:
            return _edge_ids(path, adj)
        settled.add(u)
        for v, e in adj[u]:
            if v not in settled:
                heapq.heappush(queue, (distance + tenths[e], path + (v,)))
    raise ValueError('Disconnected passenger market')


def _cost(length, minutes, f, c, rates):
    trains = (minutes * f + 59) // 60
    fixed_train, fixed_coach, variable_train, variable_coach = rates
    return trains * (fixed_train + c * fixed_coach) + length * f * (variable_train + c * variable_coach)


def _name(r, f, c):
    return f'x_{r}_{f}_{c}'


def _options(data):
    frequencies = sorted(f for f in data['allowed_frequencies'] if f > 0)
    coaches = range(data['min_coaches'], data['max_coaches'] + 1)
    return frequencies, coaches


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    districts = int(profile['districts'])
    count = int(profile['routes_per_link'])
    positions = []
    links = []
    interchange = []
    longitudinal = 0.0
    for d in range(districts):
        if d:
            longitudinal += rng.uniform(4, 10)
        cross = d % 2 == 0 or d == districts - 1
        for s in range(2):
            v = 2 * d + s
            positions.append([longitudinal, 6 * s + rng.uniform(-1, 1)])
            interchange.append(cross)
            if d:
                links.append([v - 2, v])
        if cross:
            links.append([2 * d, 2 * d + 1])

    adj = [[] for _ in positions]
    tenths = []
    for e, (u, v) in enumerate(links):
        adj[u].append((v, e))
        adj[v].append((u, e))
        tenths.append(round(10 * math.dist(positions[u], positions[v])))
    run = [(6 * t + 64) // 65 + 1 for t in tenths]
    paths = _route_pool(links, adj, count, rng)
    routes = [_edge_ids(path, adj) for path in paths]
    turnaround = [6 if interchange[path[-1]] else 9 for path in paths]
    lengths = [sum(tenths[e] for e in route) / 10 for route in routes]
    durations = [turnaround[r] + sum(run[e] for e in route) for r, route in enumerate(routes)]

    frequencies = [0, 1, 2, 3]
    min_coaches, max_coaches, seats = 1, 7, 80
    planted = [3 if u // 2 == v // 2 else 2 for u, v in links]
    witness = {}
    for r, route in enumerate(routes):
        service = planted[route[0]] if len(route) == 1 else 0
        for f in frequencies[1:]:
            for c in range(min_coaches, max_coaches + 1):
                witness[_name(r, f, c)] = int(f == service and c == max_coaches)

    markets = []
    for u, neighbors in enumerate(adj):
        for v, _ in neighbors:
            markets.append([u, v, rng.randint(15, 50)])
        d = u // 2
        destinations = [2 * j + s for j in range(max(0, d - 4), min(districts, d + 5))
                        if j != d and interchange[2 * j] for s in range(2)]
        markets.append([u, rng.choice(destinations), rng.randint(60, 220)])
    forecast = [0] * len(links)
    for u, v, requests in markets:
        for e in _shortest(u, v, adj, tenths):
            forecast[e] += requests
    demand = [min(volume, f * max_coaches * seats) for volume, f in zip(forecast, planted)]
    lower = [min(f, max(1, (volume + 239) // 240)) for volume, f in zip(demand, planted)]
    upper = [planted[e] + int(interchange[u] and interchange[v]) for e, (u, v) in enumerate(links)]

    base = [100, 45, 2, 0.5]
    costs = sorted(_cost(km, minutes, f, c, base) for km, minutes in zip(lengths, durations)
                   for f in frequencies[1:] for c in range(min_coaches, max_coaches + 1))
    median = (costs[(len(costs) - 1) // 2] + costs[len(costs) // 2]) / 2
    scale = 18648600 / median
    return {
        'num_stations': len(positions), 'num_links': len(links), 'num_routes': len(routes),
        'track_links': links, 'candidate_routes': routes, 'allowed_frequencies': frequencies,
        'min_coaches': min_coaches, 'max_coaches': max_coaches, 'seats_per_coach': seats,
        'min_link_frequency': lower, 'max_link_frequency': upper, 'link_seat_demand': demand,
        'route_length_km': lengths, 'route_duration_minutes': durations,
        'fixed_train_cost': base[0] * scale, 'fixed_coach_cost': base[1] * scale,
        'variable_train_cost': base[2] * scale, 'variable_coach_cost': base[3] * scale,
        'station_positions': positions, 'link_length_km': [t / 10 for t in tenths],
        'link_run_minutes': run, 'turnaround_minutes': turnaround, 'passenger_markets': markets,
        'feasibility_witness': witness
    }


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('railway')
    frequencies, coaches = _options(data)
    rates = [data[k] for k in ('fixed_train_cost', 'fixed_coach_cost', 'variable_train_cost', 'variable_coach_cost')]
    serving = [[] for _ in range(data['num_links'])]
    service = []
    throughput = []
    objective = []
    for r, route in enumerate(data['candidate_routes']):
        choices = []
        train_terms = []
        coach_terms = []
        for f in frequencies:
            for c in coaches:
                x = model.addVar(name=_name(r, f, c), vtype='B', lb=0, ub=1)
                choices.append(x)
                train_terms.append(f * x)
                coach_terms.append((f * c) * x)
                cost = _cost(data['route_length_km'][r], data['route_duration_minutes'][r], f, c, rates)
                objective.append(cost * x)
        model.addCons(pyscipopt.quicksum(choices) <= 1, name=f'selection_{r}')
        service.append(pyscipopt.quicksum(train_terms))
        throughput.append(pyscipopt.quicksum(coach_terms))
        for e in route:
            serving[e].append(r)
    seats = data['seats_per_coach']
    for e, routes in enumerate(serving):
        # Every generated link has its own shuttle.
        train_terms = [service[r] for r in routes]
        coach_terms = [throughput[r] for r in routes]
        if train_terms:
            model.addCons(pyscipopt.quicksum(train_terms) >= data['min_link_frequency'][e], name=f'minimum_{e}')
            model.addCons(pyscipopt.quicksum(train_terms) <= data['max_link_frequency'][e], name=f'maximum_{e}')
        if coach_terms:
            required = (data['link_seat_demand'][e] + seats - 1) // seats
            model.addCons(pyscipopt.quicksum(coach_terms) >= required, name=f'capacity_{e}')
    model.setObjective(pyscipopt.quicksum(objective), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    frequencies, coaches = _options(data)
    return {'operate_route_configuration': [
        [[int(round(values[_name(r, f, c)])) for c in coaches] for f in frequencies]
        for r in range(data['num_routes'])
    ]}


def model_from_solution(data, solution) -> dict:
    frequencies, coaches = _options(data)
    choices = solution['operate_route_configuration']
    return {_name(r, f, c): choices[r][i][j] for r in range(data['num_routes'])
            for i, f in enumerate(frequencies) for j, c in enumerate(coaches)}
