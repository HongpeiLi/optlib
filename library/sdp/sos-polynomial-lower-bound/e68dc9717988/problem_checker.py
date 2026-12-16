import math
import random
import numpy as np

OBJECTIVE_SENSE = 'maximize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _polynomial(data):
    n = data['num_variables']
    p = {tuple(map(int, key.split(','))): float(value)
         for key, value in data['polynomial_coefficients'].items() if value != 0}
    degree = max((sum(a) for a in p), default=0)
    caps = [max((a[i] for a in p), default=0) // 2 for i in range(n)]
    basis = []

    def layer(prefix, remaining):
        i = len(prefix)
        if i == n - 1:
            if remaining <= caps[i]:
                basis.append(prefix + (remaining,))
            return
        for power in range(min(caps[i], remaining) + 1):
            layer(prefix + (power,), remaining - power)

    for total in range(degree // 2 + 1):
        layer((), total)
    return p, degree, basis


def _encode(a, radix):
    value = 0
    for power in a:
        value = value * radix + power
    return value


def _decode(value, radix, n):
    powers = [0] * n
    for i in range(n - 1, -1, -1):
        value, powers[i] = divmod(value, radix)
    return tuple(powers)


def _scalar(solution, key):
    try:
        value = np.asarray(solution[key])
        if value.ndim == 0 and value.dtype.kind in 'iuf':
            result = float(value)
            if math.isfinite(result):
                return result
    except (KeyError, TypeError, ValueError, OverflowError, IndexError):
        pass
    raise ValueError(f'{key} must be a finite real scalar.')


def _close(a, b):
    return math.isfinite(a) and abs(a - b) <= ABS_TOL + REL_TOL * max(abs(a), abs(b))


def solution_objective(data, solution):
    return _scalar(solution, 'gamma_positive') - _scalar(solution, 'gamma_negative')


def check_solution(data, solution):
    p, degree, basis = _polynomial(data)
    errors = []
    parts = []
    for key in ('gamma_positive', 'gamma_negative'):
        try:
            value = _scalar(solution, key)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        parts.append(value)
        if value < 0 and not _close(value, 0.0):
            errors.append(f'{key} must be nonnegative. Received {value:.12g}.')

    size = len(basis)
    try:
        raw = np.asarray(solution['gram_matrix'])
        if raw.shape != (size, size):
            return errors + [f'gram_matrix must have shape ({size}, {size}). Received {raw.shape}.']
        if raw.dtype.kind not in 'iuf':
            raise ValueError
        q = np.asarray(raw, dtype=float)
        if not np.isfinite(q).all():
            raise ValueError
    except (KeyError, TypeError, ValueError, OverflowError, IndexError):
        return errors + ['gram_matrix must be a rectangular array of finite real entries with the prescribed dimensions.']

    with np.errstate(over='ignore'):
        difference = np.abs(q - q.T)
        limit = ABS_TOL + REL_TOL * np.maximum(np.abs(q), np.abs(q.T))
    if np.any(difference > limit):
        i, j = np.unravel_index(np.argmax(difference - limit), q.shape)
        errors.append(f'gram_matrix violates symmetry at ({i}, {j}) and ({j}, {i}).')
    try:
        spectrum = np.linalg.eigvalsh(0.5 * q + 0.5 * q.T)
        if not np.isfinite(spectrum).all():
            errors.append('The Gram eigenvalue calculation produced a nonfinite value.')
        elif spectrum[0] < 0 and not _close(float(spectrum[0]), 0.0):
            errors.append(f'gram_matrix violates positive semidefiniteness. Its smallest eigenvalue is {spectrum[0]:.12g}.')
    except np.linalg.LinAlgError:
        errors.append('The Gram eigenvalue calculation failed to converge.')

    # Each exponent sum fits digitwise, so integer addition encodes monomial multiplication.
    radix = max(2, degree + 1)
    codes = [_encode(a, radix) for a in basis]
    targets = {_encode(a, radix): c for a, c in p.items()}
    terms = {0: []}
    for i, row in enumerate(q):
        for j in np.flatnonzero(row):
            key = codes[i] + codes[j]
            terms.setdefault(key, []).append(float(row[j]))
    if len(parts) == 2:
        terms[0].extend((parts[0], -parts[1]))
    for key in sorted(terms.keys() | targets.keys()):
        if key == 0 and len(parts) != 2:
            continue
        target = targets.get(key, 0.0)
        try:
            actual = math.fsum(terms.get(key, ()))
        except OverflowError:
            actual = math.inf
        if not _close(actual, target):
            exponent = _decode(key, radix, data['num_variables'])
            errors.append(f'Coefficient mismatch at exponent {exponent}. Expected {target:.12g}, obtained {actual:.12g}.')
    return errors


def _neu2_gram(p, basis):
    if len(basis[0]) != 5 or len(basis) != 252:
        return None
    index = {a: i for i, a in enumerate(basis)}
    zero = basis[0]
    expected = {}
    factors = []
    for power in range(1, 6):
        factor = {zero: 5 * 2 ** power}
        for axis in range(5):
            a = tuple(power if i == axis else 0 for i in range(5))
            if a not in index:
                return None
            factor[a] = -1
        factors.append(factor)
        for a, u in factor.items():
            for b, v in factor.items():
                key = tuple(x + y for x, y in zip(a, b))
                expected[key] = expected.get(key, 0) + u * v
    if p != {a: c for a, c in expected.items() if c}:
        return None
    q = np.zeros((len(basis), len(basis)))
    for factor in factors:
        for a, u in factor.items():
            for b, v in factor.items():
                q[index[a], index[b]] += u * v
    return q, 0.0


def _add_square(q, i, j, sign, weight):
    # Add weight times the square of z_i + sign * z_j, including coincident indices.
    q[i, i] += weight
    q[j, j] += weight
    q[i, j] += sign * weight
    q[j, i] += sign * weight


def _simplex_gram(p, degree, basis, rng):
    d = degree // 2
    if d == 0 or degree != 2 * d:
        return None
    n = len(basis[0])
    pure = [tuple(degree if j == i else 0 for j in range(n)) for i in range(n)]
    if any(p.get(a, 0.0) <= 0 for a in pure):
        return None
    vertices = set(pure)
    if any(sum(a) == degree and a not in vertices for a in p):
        return None

    # Homogenize with an extra coordinate that evaluates to one in the returned Gram matrix.
    homogeneous = [(d - sum(a),) + a for a in basis]
    index = {a: i for i, a in enumerate(homogeneous)}
    q = np.zeros((len(basis), len(basis)))
    debt = np.zeros(len(basis))
    for a, c in p.items():
        if a in vertices or not any(a):
            continue
        exponent = (degree - sum(a),) + a
        factors = [axis for axis, power in enumerate(exponent) for _ in range(power)]
        rng.shuffle(factors)
        left = [0] * (n + 1)
        for axis in factors[:d]:
            left[axis] += 1
        right = tuple(total - power for total, power in zip(exponent, left))
        i, j = index[tuple(left)], index[right]
        weight = abs(c) / 2.0
        _add_square(q, i, j, 1 if c > 0 else -1, weight)
        debt[i] += weight
        debt[j] += weight

    # Replace each unwanted diagonal monomial by a weighted sum at two endpoints.
    # On a line of monomials v_k, the identity v_(k-1) * v_(k+1) = v_k**2
    # makes this replacement a sum of binomial squares. Each endpoint has smaller support.
    supports = [tuple(i for i, power in enumerate(a) if power) for a in homogeneous]
    order = sorted(range(len(basis)), key=lambda i: len(supports[i]), reverse=True)
    for i in order:
        amount = debt[i]
        if amount == 0 or len(supports[i]) < 2:
            continue
        u, v = rng.sample(supports[i], 2)
        a = list(homogeneous[i])
        position = a[u]
        length = position + a[v]
        line = []
        for k in range(length + 1):
            a[u], a[v] = k, length - k
            line.append(index[tuple(a)])
        for k in range(1, length):
            weight = amount * min(position, k) * (length - max(position, k)) / length
            _add_square(q, line[k - 1], line[k + 1], -1, weight)
        debt[line[0]] += amount * (length - position) / length
        debt[line[-1]] += amount * position / length

    for a in pure:
        i = index[(0,) + tuple(power // 2 for power in a)]
        remaining = p[a] - debt[i]
        if remaining < 0:
            return None
        q[i, i] += remaining
    return q, p.get(basis[0], 0.0) - debt[0]


def _direct_gram(p, degree, basis):
    # Try diagonal squares first, then products with the constant basis element.
    size = len(basis)
    radix = max(2, degree + 1)
    codes = [_encode(a, radix) for a in basis]
    indices = {code: i for i, code in enumerate(codes)}
    q = np.zeros((size, size))
    for a, c in p.items():
        if not any(a):
            continue
        if all(power % 2 == 0 for power in a):
            i = indices.get(_encode((power // 2 for power in a), radix))
            if i is not None:
                q[i, i] += c
                continue
        target = _encode(a, radix)
        for i, code in enumerate(codes):
            j = indices.get(target - code)
            if j is not None:
                q[i, j] += c / 2.0
                q[j, i] += c / 2.0
                break
        else:
            return None
    if size > 1:
        values, vectors = np.linalg.eigh(q[1:, 1:])
        positive = values > 0
        components = vectors[:, positive].T @ q[1:, 0]
        q[0, 0] = float(np.sum(components ** 2 / values[positive]))
    return q, p.get(basis[0], 0.0) - q[0, 0]


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    p, degree, basis = _polynomial(data)
    reference = _neu2_gram(p, basis)
    solutions = []
    last_valid = None
    for _ in range(count):
        base = reference
        if base is None:
            base = _simplex_gram(p, degree, basis, rng)
        if base is None:
            try:
                base = _direct_gram(p, degree, basis)
            except np.linalg.LinAlgError:
                base = None
        for certificate in (base, last_valid):
            if certificate is None:
                continue
            q, bound = certificate
            shift = rng.uniform(0.25, 2.0) * max(1.0, abs(bound) * 0.125)
            gamma = bound - shift
            offset = rng.uniform(0.0, 1.0)
            matrix = q.copy()
            matrix[0, 0] += shift
            candidate = {'gram_matrix': matrix.tolist(),
                         'gamma_positive': max(gamma, 0.0) + offset,
                         'gamma_negative': max(-gamma, 0.0) + offset}
            if not check_solution(data, candidate):
                solutions.append(candidate)
                last_valid = certificate
                break
    return solutions