import math
import random

OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _close(value, target):
    return abs(value - target) <= ABS_TOL + REL_TOL * max(abs(value), abs(target))


def _finite_number(value):
    return isinstance(value, int) or (isinstance(value, float) and math.isfinite(value))


def _positive_integer(value):
    return type(value) is int and value >= 1


def check_objects(data):
    n = data.get('n')
    if not _positive_integer(n):
        return ['A positive integer n is required to identify the site-client pairs.']
    costs = data.get('costs')
    rows = costs if isinstance(costs, (list, tuple)) else ()
    issues = []
    for i in range(max(n, len(rows))):
        row = rows[i] if i < len(rows) else None
        entries = row if isinstance(row, (list, tuple)) else ()
        if i >= n and not entries:
            issues.append(f'costs[{i}] is a row for a nonexistent site.')
        for j in range(max(n if i < n else 0, len(entries))):
            if i >= n or j >= n:
                issues.append(f'costs[{i}][{j}] has a site or client outside the index range.')
            elif j >= len(entries):
                issues.append(f'costs[{i}][{j}] is missing its service cost.')
            else:
                cost = entries[j]
                if isinstance(cost, bool) or not _finite_number(cost) or cost < 0:
                    issues.append(f'costs[{i}][{j}] must be a finite nonnegative service cost.')
    return issues


def check_solution(data, solution):
    n, p = data.get('n'), data.get('p')
    if not _positive_integer(n) or not _positive_integer(p) or p > n:
        return ['The site counts must be integers satisfying 1 <= p <= n.']
    values = solution.get('open_sites') if isinstance(solution, dict) else None
    if not isinstance(values, (list, tuple)) or len(values) != n:
        return [f'open_sites must contain one binary decision for each of the {n} sites.']
    issues = []
    opened = 0
    for i, value in enumerate(values):
        if not _finite_number(value) or value < -1 or value > 2:
            issues.append(f'open_sites[{i}] must be binary.')
        elif _close(value, 1):
            opened += 1
        elif not _close(value, 0):
            issues.append(f'open_sites[{i}] must be binary.')
    if not issues:
        if opened != p:
            issues.append(f'Exactly {p} sites must open, but {opened} are open.')
        elif not _close(math.fsum(values), p):
            issues.append(f'The open_sites values must sum to {p} within tolerance.')
    return issues


def solution_objective(data, solution):
    issues = check_solution(data, solution)
    if issues:
        raise ValueError(' '.join(issues))
    opened = [i for i, value in enumerate(solution['open_sites']) if _close(value, 1)]
    costs = data['costs']
    return math.fsum(min(costs[i][j] for i in opened) for j in range(data['n']))


def random_solutions(data, seed, count):
    n, p = data['n'], data['p']
    rng = random.Random(seed)
    target = min(max(0, count), math.comb(n, p))
    sample_open = p <= n - p
    sample_size = min(p, n - p)
    seen = set()
    solutions = []
    while len(solutions) < target:
        chosen = frozenset(rng.sample(range(n), sample_size))
        if chosen in seen:
            continue
        seen.add(chosen)
        values = [int((i in chosen) == sample_open) for i in range(n)]
        solutions.append({'open_sites': values})
    return solutions
