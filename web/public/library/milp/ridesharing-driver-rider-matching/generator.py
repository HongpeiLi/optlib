import math
import random
import heapq
from pyscipopt import Model, quicksum

DATA_FIELDS = {
    'num_locations': 'Number of road-map locations.',
    'location_ids': 'Location IDs in row-major grid position order.',
    'num_arcs': 'Number of directed road-map arcs.',
    'map_arcs': 'By arc: [source ID, destination ID, distance in km, travel time in minutes, cost in synthetic cost units].',
    'num_driver_offers': 'Number of driver offers, including shifter offers.',
    'driver_offers': 'By offer: [user ID, origin ID, destination ID, earliest departure minute, latest arrival minute, available passenger seats].',
    'driver_routes': 'Location IDs by offer and visit position, from offered origin to destination inclusive.',
    'num_rider_requests': 'Number of rider requests, including shifter requests.',
    'rider_requests': 'By request: [user ID, origin ID, destination ID, earliest pickup minute, latest arrival minute, reward in synthetic units].',
    'shifter_user_ids': 'User IDs common to offers and requests, in ascending shifter index order.'
}

SOLUTION_FIELDS = {
    'rider_assignments': 'Binary matrix by request and offer, with one for each assigned passenger trip.',
    'shifter_drives': 'Binary decisions in shifter_user_ids order, with one for driving and zero for riding.',
    'route_arrival_times': 'Arrival minutes by offer and route position, with an empty list for an offer carrying no passengers.',
    'route_departure_times': 'Departure minutes by offer and route position, with an empty list for an offer carrying no passengers.'
}


def _route(adj, origin, destination, rng):
    distance = [math.inf] * len(adj)
    predecessors = [[] for _ in adj]
    distance[origin] = 0
    queue = [(0, origin)]
    while queue:
        cost, u = heapq.heappop(queue)
        if cost != distance[u]:
            continue
        if u == destination:
            break
        for v, ticks in adj[u]:
            candidate = cost + ticks
            if candidate < distance[v]:
                distance[v] = candidate
                predecessors[v] = [u]
                heapq.heappush(queue, (candidate, v))
            elif candidate == distance[v]:
                predecessors[v].append(u)
    path = [destination]
    while path[-1] != origin:
        path.append(rng.choice(predecessors[path[-1]]))
    path.reverse()
    return path, [distance[u] for u in path]


def _window(rng, reference, ticks, width):
    slack = width - ticks / 5
    earliest = reference - rng.uniform(0.3, 0.7) * slack
    return [earliest, earliest + width]


def _pairs(data, d):
    position = {str(u): k for k, u in enumerate(data['driver_routes'][d])}
    driver = data['driver_offers'][d][0]
    for r, request in enumerate(data['rider_requests']):
        uid, origin, destination = request[:3]
        p = position.get(str(origin), -1)
        q = position.get(str(destination), -1)
        if uid != driver and 0 <= p < q:
            yield r, p, q


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    n = int(profile['locations'])
    nd = int(profile['offers'])
    nr = int(profile['requests'])
    ns = math.floor(nd * float(profile['shifter_fraction']) + 0.5)
    width = math.isqrt(n)
    full_rows = n // width
    turn = width - 1
    last = turn + full_rows - 1
    avenue = list(range(width)) + [row * width + turn for row in range(1, full_rows)]
    block_ticks = (150 + last // 2) // last
    block_km = block_ticks / 10
    locations = list(range(n))
    arcs = []
    adj = [[] for _ in locations]
    for u in locations:
        neighbors = []
        if u % width + 1 < width and u + 1 < n:
            neighbors.append(u + 1)
        if u + width < n:
            neighbors.append(u + width)
        for v in neighbors:
            arterial = v < width or (u % width == v % width == turn and v <= avenue[-1])
            ticks = block_ticks if arterial else 2 * block_ticks
            for a, b in ((u, v), (v, u)):
                arcs.append([a, b, block_km, ticks / 5, block_km])
                adj[a].append([b, ticks])

    homes = [0, (turn + 2) // 4, turn // 2]
    work_leg = last - turn
    works = [last, last - (work_leg + 2) // 4, last - work_leg // 2]
    markets = [[home, work] for home in homes for work in works]
    offers, routes = [], []
    for d in range(nd):
        if d % len(markets) == 0:
            rng.shuffle(markets)
        home, work = markets[d % len(markets)]
        path, prefix = _route(adj, avenue[home], avenue[work], rng)
        crossing = prefix[path.index(avenue[turn])]
        reference = 470 + rng.uniform(-9, 9) - crossing / 5
        window = _window(rng, reference, prefix[-1], rng.randint(51, 60))
        seats = rng.choices([2, 3, 4], weights=[7, 2, 1])[0]
        offers.append([d, path[0], path[-1]] + window + [seats])
        routes.append(path)

    requests = []
    for d in sorted(rng.sample(range(nd), ns)):
        requests.append(offers[d][:5] + [rng.randint(1, 3)])

    # A central district has several stops where a traveler can begin or end a commute.
    west_edge = turn - turn // 3
    east_edge = turn + work_leg // 3
    for j in range(nr - ns):
        home = rng.choice(homes)
        work = rng.choice(works)
        p = rng.randint(home, west_edge)
        q = rng.randint(east_edge, work)
        market = rng.randrange(10)
        if market < 2:
            q = rng.randint(west_edge + 1, east_edge - 1)
        elif market < 4:
            p = rng.randint(west_edge + 1, east_edge - 1)
        ticks = (q - p) * block_ticks
        # Translate a passenger's own commute time to the pickup stop.
        passage = 470 + rng.uniform(-22, 22)
        reference = passage + (p - turn) * block_ticks / 5
        window_width = max(15, (ticks + 4) // 5 + rng.randint(2, 6))
        window = _window(rng, reference, ticks, window_width)
        requests.append([nd + j, avenue[p], avenue[q]] + window + [rng.randint(1, 3)])
    shifters = sorted({o[0] for o in offers} & {r[0] for r in requests})
    data = {'num_locations': n, 'location_ids': locations, 'num_arcs': len(arcs), 'map_arcs': arcs,
            'num_driver_offers': nd, 'driver_offers': offers, 'driver_routes': routes,
            'num_rider_requests': nr, 'rider_requests': requests, 'shifter_user_ids': shifters}
    witness = {f'z_{s}': 1 for s in range(len(shifters))}
    for d in range(nd):
        witness[f'used_{d}'] = 0
        for r, p, q in _pairs(data, d):
            witness[f'x_{r}_{d}'] = 0
    data['feasibility_witness'] = witness
    return data


def _horizon(data):
    return max(max(o[4] for o in data['driver_offers']), max(r[4] for r in data['rider_requests']))


def build_model(data: dict) -> Model:
    model = Model('ridesharing')
    offers = data['driver_offers']
    requests = data['rider_requests']
    horizon = _horizon(data)
    minutes = {str(u): {} for u in data['location_ids']}
    for u, v, distance, time, cost in data['map_arcs']:
        minutes[str(u)][str(v)] = time
    by_request = [[] for _ in requests]
    used = [model.addVar(name=f'used_{d}', vtype='B', lb=0, ub=1) for d in range(len(offers))]
    for d, path in enumerate(data['driver_routes']):
        offer = offers[d]
        arr = [model.addVar(name=f'arr_{d}_{k}', vtype='C', lb=0, ub=horizon) for k in range(len(path))]
        dep = [model.addVar(name=f'dep_{d}_{k}', vtype='C', lb=0, ub=horizon) for k in range(len(path))]
        for k in range(len(path)):
            model.addCons(arr[k] <= dep[k], name=f'dwell_{d}_{k}')
        onboard = [[] for _ in path[1:]]
        for k, (u, v) in enumerate(zip(path, path[1:])):
            time = minutes[str(u)][str(v)]
            model.addCons(arr[k + 1] >= dep[k] + time * used[d], name=f'travel_{d}_{k}')
        model.addCons(dep[0] >= offer[3] * used[d], name=f'start_{d}')
        model.addCons(arr[-1] <= offer[4] + (horizon - offer[4]) * (1 - used[d]), name=f'finish_{d}')
        passengers = []
        for r, p, q in _pairs(data, d):
            x = model.addVar(name=f'x_{r}_{d}', vtype='B', lb=0, ub=1)
            by_request[r].append(x)
            passengers.append(x)
            for k in range(p, q):
                onboard[k].append(x)
            earliest, latest = requests[r][3:5]
            model.addCons(x <= used[d], name=f'activate_{r}_{d}')
            model.addCons(dep[p] >= earliest * x, name=f'pickup_{r}_{d}')
            model.addCons(arr[q] <= latest + (horizon - latest) * (1 - x), name=f'dropoff_{r}_{d}')
        count = quicksum(passengers) if passengers else 0
        model.addCons(used[d] <= count, name=f'occupied_{d}')
        for k, terms in enumerate(onboard):
            if terms:
                model.addCons(quicksum(terms) <= offer[5], name=f'capacity_{d}_{k}')
    for r, terms in enumerate(by_request):
        if terms:
            model.addCons(quicksum(terms) <= 1, name=f'match_{r}')
    driver_index = {str(o[0]): d for d, o in enumerate(offers)}
    rider_index = {str(req[0]): r for r, req in enumerate(requests)}
    for s, uid in enumerate(data['shifter_user_ids']):
        z = model.addVar(name=f'z_{s}', vtype='B', lb=0, ub=1)
        terms = by_request[rider_index[str(uid)]]
        rides = quicksum(terms) if terms else 0
        model.addCons(z + rides == 1, name=f'role_{s}')
        model.addCons(used[driver_index[str(uid)]] <= z, name=f'host_{s}')
    model.setObjective(quicksum(x for terms in by_request for x in terms), 'maximize')
    return model


def solution_from_model(data, values) -> dict:
    assignments = [[0] * data['num_driver_offers'] for _ in data['rider_requests']]
    arrivals, departures = [], []
    for d, path in enumerate(data['driver_routes']):
        for r, p, q in _pairs(data, d):
            assignments[r][d] = int(round(values[f'x_{r}_{d}']))
        occupied = any(row[d] for row in assignments)
        arrivals.append([float(values[f'arr_{d}_{k}']) for k in range(len(path))] if occupied else [])
        departures.append([float(values[f'dep_{d}_{k}']) for k in range(len(path))] if occupied else [])
    drives = [int(round(values[f'z_{s}'])) for s in range(len(data['shifter_user_ids']))]
    return {'rider_assignments': assignments, 'shifter_drives': drives,
            'route_arrival_times': arrivals, 'route_departure_times': departures}


def model_from_solution(data, solution) -> dict:
    assignments = solution['rider_assignments']
    values = {f'z_{s}': int(z) for s, z in enumerate(solution['shifter_drives'])}
    horizon = _horizon(data)
    for d, path in enumerate(data['driver_routes']):
        occupied = int(any(row[d] for row in assignments))
        values[f'used_{d}'] = occupied
        for r, p, q in _pairs(data, d):
            values[f'x_{r}_{d}'] = int(assignments[r][d])
        for k in range(len(path)):
            arrival = solution['route_arrival_times'][d][k] if occupied else 0
            departure = solution['route_departure_times'][d][k] if occupied else 0
            if k == 0 and arrival < 0:
                arrival = departure
            if k == len(path) - 1 and departure > horizon:
                departure = arrival
            values[f'arr_{d}_{k}'] = arrival
            values[f'dep_{d}_{k}'] = departure
    return values
