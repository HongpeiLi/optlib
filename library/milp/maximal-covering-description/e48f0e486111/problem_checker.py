import itertools
import math
import random

import numpy as np


OBJECTIVE_SENSE = 'maximize'


def _binary_value(value):
    if not isinstance(value, (int, float, np.integer, np.floating, np.bool_)):
        return None
    if not -1 <= value <= 2:
        return None
    value = float(value)
    target = int(value >= 0.5)
    tolerance = 1e-6 + 1e-6 * max(abs(value), target)
    if abs(value - target) <= tolerance:
        return target
    return None


def _read_flags(solution, field, size, errors):
    values = solution.get(field)
    if not isinstance(values, (list, tuple, np.ndarray)) or (isinstance(values, np.ndarray) and values.ndim != 1):
        errors.append(f'{field} must be a vector with {size} entries.')
        return None
    if len(values) != size:
        errors.append(f'{field} has {len(values)} entries and requires {size}.')
        return None
    flags = []
    for index, value in enumerate(values):
        flag = _binary_value(value)
        if flag is None:
            errors.append(f'{field}[{index}] must be binary.')
        flags.append(flag)
    return flags


def _coverage(data, sites):
    radius = data['coverage_distance']
    distances = data['distances']
    return [int(any(distances[i][j] <= radius for j in sites))
            for i in range(data['num_customers'])]


def check_solution(data, solution):
    if not isinstance(solution, dict):
        return ['The solution must contain the open_sites and covered_customers vectors.']
    errors = []
    opened = _read_flags(solution, 'open_sites', data['num_sites'], errors)
    reported = _read_flags(solution, 'covered_customers', data['num_customers'], errors)
    if opened is None:
        return errors
    sites = [j for j, flag in enumerate(opened) if flag == 1]
    if len(sites) > data['facility_limit']:
        errors.append(f"{len(sites)} sites are open and the facility limit is {data['facility_limit']}.")
    if reported is None:
        return errors
    actual = _coverage(data, sites)
    unknown_sites = [j for j, flag in enumerate(opened) if flag is None]
    for i, flag in enumerate(reported):
        if flag is None or flag == actual[i]:
            continue
        if actual[i]:
            errors.append(f'Customer {i} is reported uncovered but an open site is within the coverage distance.')
        elif not any(data['distances'][i][j] <= data['coverage_distance'] for j in unknown_sites):
            errors.append(f'Customer {i} is reported covered but no open site is within the coverage distance.')
    return errors


def solution_objective(data, solution):
    errors = []
    opened = _read_flags(solution, 'open_sites', data['num_sites'], errors)
    if errors:
        raise ValueError(' '.join(errors))
    sites = [j for j, flag in enumerate(opened) if flag == 1]
    covered = _coverage(data, sites)
    return math.fsum(data['customer_demands'][i] for i, flag in enumerate(covered) if flag)


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    n = data['num_sites']
    limit = min(n, data['facility_limit'])
    solutions = []
    seen = set()

    def add_sites(sites):
        key = frozenset(sites)
        if key in seen:
            return False
        seen.add(key)
        opened = [0] * n
        for j in sites:
            opened[j] = 1
        solutions.append({'open_sites': opened, 'covered_customers': _coverage(data, sites)})
        return True

    misses = 0
    while len(solutions) < count and misses < 12:
        sites = rng.sample(range(n), rng.randint(0, limit))
        if add_sites(sites):
            misses = 0
        else:
            misses += 1
    if len(solutions) < count:
        order = list(range(n))
        sizes = list(range(limit + 1))
        rng.shuffle(order)
        rng.shuffle(sizes)
        for size in sizes:
            for sites in itertools.combinations(order, size):
                add_sites(sites)
                if len(solutions) == count:
                    return solutions
    return solutions
