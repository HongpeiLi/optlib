import math
import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'
ATOL = 1e-6
RTOL = 1e-6


def _below(value, bound):
    return value < bound - (ATOL + RTOL * np.maximum(np.abs(value), abs(bound)))


def _information(data):
    n = len(data['candidate_mixtures'])
    d = len(data['estimated_parameters'])
    h = np.asarray(data['elemental_information'], dtype=float)
    if h.shape != (n, 2, 2, d, d):
        raise ValueError('Expected one information matrix per candidate, phase, and measured component.')
    return h


def _a_value(weights, h):
    # Each elemental block is s s.T. Its largest diagonal entry gives a
    # stable pivot for recovering s up to an irrelevant overall sign.
    active = weights > 0.0
    d = h.shape[-1]
    blocks = h[active].reshape(-1, d, d)
    if len(blocks) == 0:
        return math.inf
    rows = np.arange(len(blocks))
    pivots = np.argmax(np.diagonal(blocks, axis1=1, axis2=2), axis=1)
    diagonal = blocks[rows, pivots, pivots]
    keep = diagonal > 0.0
    if np.count_nonzero(keep) < d:
        return math.inf
    factors = blocks[rows[keep], pivots[keep], :] / np.sqrt(diagonal[keep])[:, None]
    factors *= np.repeat(np.sqrt(weights[active]), 4)[keep, None]

    # M = F.T @ F. Work with F to avoid squaring its condition number
    # when deciding whether all parameter directions are identifiable.
    scales = np.max(np.abs(factors), axis=0)
    if np.any(scales == 0.0):
        return math.inf
    _, singular, vt = np.linalg.svd(factors / scales, full_matrices=False)
    if singular[-1] <= np.finfo(float).eps * max(factors.shape) * singular[0]:
        return math.inf
    inverse_factor = (vt / scales) / singular[:, None]
    return float(np.sum(inverse_factor * inverse_factor))


def _evaluate(data, solution, h):
    n = len(data['candidate_mixtures'])
    if not isinstance(solution, dict) or 'design_weights' not in solution:
        return ['Missing design_weights.'], math.inf
    try:
        raw = np.asarray(solution['design_weights'])
        if raw.shape != (n,):
            return [f'Expected one design weight for each of the {n} candidate mixtures.'], math.inf
        if raw.dtype.kind not in 'iuf':
            return ['Design weights must be real numbers.'], math.inf
        weights = raw.astype(float, copy=False)
    except (TypeError, ValueError, OverflowError):
        return ['Expected a vector of real design weights.'], math.inf
    if not np.all(np.isfinite(weights)):
        return ['Design weights must be finite.'], math.inf

    issues = []
    negative = _below(weights, 0.0)
    if np.any(negative):
        issues.append('Design weights must be nonnegative.')
    if np.any(_below(1.0, weights)):
        issues.append('Each design weight must be at most one.')
    total = math.fsum(float(w) for w in weights)
    if abs(total - 1.0) > ATOL + RTOL * max(abs(total), 1.0):
        issues.append('Design weights must sum to one.')

    # Check normalization on the submitted vector. Treat a tolerated
    # negative solver residual as zero when forming information matrices.
    w = np.where((weights < 0.0) & ~negative, 0.0, weights)
    response = np.einsum('i,ipjab->pjab', w, h)
    response = 0.5 * (response + response.swapaxes(-1, -2))
    response_min = np.linalg.eigvalsh(response)[..., 0]
    for p, j in np.argwhere(_below(response_min, 0.0)):
        component = data['measured_components'][j]
        issues.append(f'The information matrix for phase {p + 1}, component {component} must be positive semidefinite.')
    global_matrix = response.sum(axis=(0, 1))
    eigenvalues = np.linalg.eigvalsh(global_matrix)
    smallest = float(eigenvalues[0])
    if _below(smallest, 0.0):
        issues.append('The global information matrix must be positive semidefinite.')

    if data['criterion'] == 'E':
        value = -smallest
    elif data['criterion'] == 'A':
        if np.any(negative):
            value = float(np.sum(1.0 / eigenvalues)) if smallest > 0.0 else math.inf
        else:
            value = _a_value(w, h)
        if not math.isfinite(value):
            issues.append('The A-criterion requires a positive definite global information matrix.')
    else:
        raise ValueError('Unknown design criterion.')
    return issues, value


def check_solution(data, solution):
    return _evaluate(data, solution, _information(data))[0]


def solution_objective(data, solution):
    return _evaluate(data, solution, _information(data))[1]


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    n = len(data['candidate_mixtures'])
    h = _information(data)
    rng = random.Random(seed)
    results = []
    seen = set()
    for attempt in range(4 * count):
        if len(results) == count or (n == 1 and results):
            break
        # Full support retains every identifiable direction. Sparse draws
        # also exercise boundary designs, including singular E-designs.
        support = range(n) if attempt % 2 == 0 else rng.sample(range(n), rng.randint(1, n))
        weights = np.zeros(n)
        for i in support:
            weights[i] = 0.05 + rng.expovariate(1.0)
        weights /= math.fsum(weights)
        key = tuple(weights)
        if key in seen:
            continue
        solution = {'design_weights': weights.tolist()}
        if not _evaluate(data, solution, h)[0]:
            results.append(solution)
            seen.add(key)
    return results
