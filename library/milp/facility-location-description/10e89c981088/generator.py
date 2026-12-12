import math
import random
import pyscipopt


parameter_schema = [
    {'name': 'num_facilities', 'type': 'integer', 'minimum': 2, 'maximum': 320, 'default': 40, 'role': 'size'},
    {'name': 'num_customers', 'type': 'integer', 'minimum': 4, 'maximum': 800, 'default': 100, 'role': 'size'},
    {'name': 'capacity_reserve', 'type': 'number', 'minimum': 0.1, 'maximum': 1.0, 'default': 0.55, 'role': 'difficulty'},
]

DATA_FIELDS = {
    'num_facilities': 'Number of candidate warehouses, indexed by j starting at zero.',
    'num_customers': 'Number of customers, indexed by i starting at zero.',
    'facility_capacities': 'Entry j is the maximum pallets warehouse j can dispatch during the period.',
    'opening_costs': 'Entry j is the fixed monetary cost of opening warehouse j for the period.',
    'customer_demands': 'Entry i is the number of pallets required by customer i during the period.',
    'unit_shipping_costs': 'Entry [i][j] is the monetary cost per pallet from warehouse j to customer i.',
    'facility_locations': 'Entry j gives the [east, north] coordinates of warehouse j in kilometers.',
    'customer_locations': 'Entry i gives the [east, north] coordinates of customer i in kilometers.',
}

SOLUTION_FIELDS = {
    'open_facilities': 'Entry j is 1 if warehouse j is open and 0 if closed.',
    'customer_assignments': 'Entry [i][j] is 1 if warehouse j supplies the entire order of customer i and 0 otherwise.',
}


def _locations(rng, count, centers, radius):
    return [
        [round(c + rng.uniform(-radius, radius), 1) for c in centers[k % len(centers)]]
        for k in range(count)
    ]


def _unit_cost(customer, facility):
    # In tenths of a kilometer, each distance increment costs 2.5 cents per pallet.
    distance = sum(abs(round(10 * a) - round(10 * b)) for a, b in zip(customer, facility))
    cents = 150 + (5 * distance + 1) // 2
    return cents / 100


def generate_data(seed: int, profile: dict) -> dict:
    m = int(profile['num_facilities'])
    n = int(profile['num_customers'])
    reserve = float(profile['capacity_reserve'])
    rng = random.Random(seed)

    customers = list(range(n))
    facilities = list(range(m))
    rng.shuffle(customers)
    rng.shuffle(facilities)
    supplier = [0] * n
    for k, i in enumerate(customers):
        supplier[i] = facilities[k % m]
    witness = {f'y_{j}': 1 for j in range(m)}
    for i, assigned in enumerate(supplier):
        for j in range(m):
            witness[f'x_{i}_{j}'] = int(j == assigned)

    towns = min(m, n, max(2, math.ceil(math.sqrt(m))))
    width = math.ceil(math.sqrt(towns))
    centers = [[16 * (t % width) + 8 * ((t // width) % 2), 14 * (t // width)] for t in range(towns)]
    sites = _locations(rng, m, centers, 9)
    addresses = _locations(rng, n, centers, 7)
    demands = [rng.randint(23, 39) if i % 3 == 0 else rng.randint(9, 22) for i in range(n)]
    loads = [0] * m
    for i, j in enumerate(supplier):
        loads[j] += demands[i]
    extra = math.ceil(reserve * (sum(demands) / m))
    capacities = [max(1, load + extra) for load in loads]
    shipping = [[_unit_cost(address, site) for site in sites] for address in addresses]
    opening = []
    for j, site in enumerate(sites):
        radius = min(math.dist(site, center) for center in centers)
        opening.append(round(180 + 2.5 * capacities[j] + 80 / (1 + radius / 5), 2))
    return {
        'num_facilities': m,
        'num_customers': n,
        'facility_capacities': capacities,
        'opening_costs': opening,
        'customer_demands': demands,
        'unit_shipping_costs': shipping,
        'facility_locations': sites,
        'customer_locations': addresses,
        'feasibility_witness': witness,
    }


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('facility_location')
    customers = range(data['num_customers'])
    facilities = range(data['num_facilities'])
    demands = data['customer_demands']
    capacities = data['facility_capacities']
    shipping = data['unit_shipping_costs']
    y = [model.addVar(name=f'y_{j}', vtype='B', lb=0, ub=1) for j in facilities]
    x = [[model.addVar(name=f'x_{i}_{j}', vtype='B', lb=0, ub=1) for j in facilities] for i in customers]
    for i in customers:
        model.addCons(pyscipopt.quicksum(x[i]) == 1, name=f'assignment_{i}')
        for j in facilities:
            model.addCons(x[i][j] <= y[j], name=f'link_{i}_{j}')
    for j in facilities:
        dispatch = pyscipopt.quicksum(demands[i] * x[i][j] for i in customers)
        model.addCons(dispatch <= capacities[j] * y[j], name=f'capacity_{j}')
    fixed = pyscipopt.quicksum(data['opening_costs'][j] * y[j] for j in facilities)
    freight = pyscipopt.quicksum(demands[i] * shipping[i][j] * x[i][j] for i in customers for j in facilities)
    model.setObjective(fixed + freight, 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    facilities = range(data['num_facilities'])
    customers = range(data['num_customers'])
    return {
        'open_facilities': [int(round(values[f'y_{j}'])) for j in facilities],
        'customer_assignments': [[int(round(values[f'x_{i}_{j}'])) for j in facilities] for i in customers],
    }


def model_from_solution(data, solution) -> dict:
    facilities = range(data['num_facilities'])
    values = {f'y_{j}': solution['open_facilities'][j] for j in facilities}
    for i in range(data['num_customers']):
        for j in facilities:
            values[f'x_{i}_{j}'] = solution['customer_assignments'][i][j]
    return values
