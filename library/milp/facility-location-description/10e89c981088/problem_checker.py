import math
import random

OBJECTIVE_SENSE = 'minimize'


def _close(a, b):
    return abs(a - b) <= 1e-6 + 1e-6 * max(abs(a), abs(b))


def _fits(load, capacity):
    return load <= capacity or _close(load, capacity)


def _vector(value, length):
    return isinstance(value, (list, tuple)) and len(value) == length


def _bit(value):
    if isinstance(value, (int, float)) and -1 < value < 2:
        if _close(value, 0):
            return 0
        if _close(value, 1):
            return 1
    return None


def check_solution(data, solution):
    m = data['num_facilities']
    n = data['num_customers']
    if not isinstance(solution, dict):
        return ['The solution must contain open_facilities and customer_assignments.']

    errors = []
    opening = solution.get('open_facilities')
    if _vector(opening, m):
        opened = [_bit(value) for value in opening]
        for j, bit in enumerate(opened):
            if bit is None:
                errors.append(f'Facility {j} must have a binary opening decision.')
    else:
        errors.append(f'open_facilities must contain {m} entries.')
        opened = [None] * m

    assignments = solution.get('customer_assignments')
    if not _vector(assignments, n):
        return errors + [f'customer_assignments must contain {n} customer rows.']

    loads = [0] * m
    for i, row in enumerate(assignments):
        if not _vector(row, m):
            errors.append(f'Customer {i} must have {m} assignment entries.')
            continue
        suppliers = 0
        for j, value in enumerate(row):
            bit = _bit(value)
            if bit is None:
                errors.append(f'The assignment of customer {i} to facility {j} must be binary.')
            elif bit == 1:
                suppliers += 1
                loads[j] += data['customer_demands'][i]
                if opened[j] == 0:
                    errors.append(f'Customer {i} is assigned to closed facility {j}.')
        if suppliers != 1:
            errors.append(f'Customer {i} must have exactly one supplier and has {suppliers}.')

    for j, load in enumerate(loads):
        capacity = data['facility_capacities'][j]
        if opened[j] == 1 and not _fits(load, capacity):
            errors.append(f'Facility {j} serves {load} demand units, exceeding its capacity of {capacity}.')
    return errors


def solution_objective(data, solution):
    m = data['num_facilities']
    n = data['num_customers']
    opening = solution['open_facilities']
    assignments = solution['customer_assignments']
    fixed = math.fsum(data['opening_costs'][j] * opening[j] for j in range(m))
    shipping = math.fsum(data['customer_demands'][i] * data['unit_shipping_costs'][i][j] * assignments[i][j] for i in range(n) for j in range(m))
    return fixed + shipping


def _packings(data, rng, mode, budget):
    m = data['num_facilities']
    n = data['num_customers']
    capacity = data['facility_capacities']
    demand = data['customer_demands']
    order = list(range(n))
    rng.shuffle(order)
    if mode != 2:
        order.sort(key=lambda i: demand[i], reverse=True)

    loads = [0] * m
    supplier = [None] * n
    choices = []
    depth = 0
    for _ in range(budget):
        if depth == n:
            yield tuple(supplier)
        else:
            i = order[depth]
            if len(choices) == depth:
                available = [j for j in range(m) if _fits(loads[j] + demand[i], capacity[j])]
                rng.shuffle(available)
                if mode == 0:
                    available.sort(key=lambda j: capacity[j] - loads[j])
                elif mode == 1:
                    available.sort(key=lambda j: capacity[j] - loads[j], reverse=True)
                choices.append(iter(available))
            j = next(choices[depth], None)
            if j is not None:
                supplier[i] = j
                loads[j] += demand[i]
                depth += 1
                continue
            choices.pop()
        if depth == 0:
            return
        depth -= 1
        i = order[depth]
        loads[supplier[i]] -= demand[i]


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    m = data['num_facilities']
    n = data['num_customers']
    results = []
    seen = set()

    def record(supplier, unused, mask):
        key = (supplier, mask)
        if key in seen:
            return
        opened = [1] * m
        for k, j in enumerate(unused):
            opened[j] = (mask >> k) & 1
        rows = []
        for j in supplier:
            row = [0] * m
            row[j] = 1
            rows.append(row)
        candidate = {'open_facilities': opened, 'customer_assignments': rows}
        if not check_solution(data, candidate):
            seen.add(key)
            results.append(candidate)

    for attempt in range(min(64, max(12, 2 * count))):
        supplier = next(_packings(data, rng, attempt % 3, 2 * n + 32), None)
        if supplier is not None:
            used = set(supplier)
            unused = [j for j in range(m) if j not in used]
            record(supplier, unused, rng.getrandbits(len(unused)))
            if len(results) == count:
                return results

    budget = max(20000, 20 * n + 100 * count)
    for supplier in _packings(data, rng, 0, budget):
        used = set(supplier)
        unused = [j for j in range(m) if j not in used]
        start = rng.getrandbits(len(unused))
        for offset in range(1 << len(unused)):
            record(supplier, unused, start ^ offset)
            if len(results) == count:
                return results
    return results
