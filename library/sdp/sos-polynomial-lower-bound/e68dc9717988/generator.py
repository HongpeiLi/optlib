import random


parameter_schema = [
    {'name': 'num_variables', 'type': 'integer', 'default': 5, 'minimum': 1, 'maximum': 40, 'role': 'size', 'description': 'Number of dimensionless real indeterminates. Five matches the neu2 dimension.'},
    {'name': 'coefficient_radius', 'type': 'integer', 'default': 1, 'minimum': 1, 'maximum': 4, 'role': 'data', 'description': 'Inclusive radius K of the integer coefficient draws for a synthetic polynomial.'},
    {'name': 'use_neu2_at_five', 'type': 'integer', 'default': 0, 'minimum': 0, 'maximum': 1, 'role': 'data', 'description': 'Set to 1 to use the exact neu2 polynomial at five variables. Zero selects seeded generation at every size. Other dimensions always use seeded generation.'}
]

DATA_FIELDS = {
    'num_variables': 'Number n of dimensionless real indeterminates, ordered x_1 through x_n.',
    'polynomial_coefficients': 'Sparse map from n comma-separated nonnegative decimal exponents in variable order to the dimensionless coefficient of that monomial in p. An absent key denotes zero.',
    'coordinate_scale': 'Positive dimensionless coordinate scale a in p(x) = f(a*x) / a**deg(f), equal to one for the exact neu2 reference.'
}

SOLUTION_FIELDS = {
    'gram_matrix': 'Dimensionless symmetric PSD matrix Q with both axes indexed by the prescribed monomials in increasing total degree, then ascending lexicographic exponent order.',
    'gamma_positive': 'Nonnegative dimensionless additive part of the certified lower bound gamma.',
    'gamma_negative': 'Nonnegative dimensionless subtractive part of the certified lower bound gamma.'
}


def _exponents(caps, total):
    """Yield capped exponents of one total degree in ascending lexicographic order."""
    exponent = [0] * len(caps)

    def visit(axis, remaining):
        if axis == len(caps) - 1:
            if remaining <= caps[axis]:
                exponent[axis] = remaining
                yield exponent.copy()
            return
        for power in range(min(caps[axis], remaining) + 1):
            exponent[axis] = power
            yield from visit(axis + 1, remaining - power)

    yield from visit(0, total)


def _key(exponent):
    return ','.join(map(str, exponent))


def _product_key(left, right):
    return _key(a + b for a, b in zip(left, right))


def _pure_power(n, axis, degree):
    exponent = [0] * n
    exponent[axis] = degree
    return exponent


def neu2_data() -> dict:
    """Expand the five squared power-sum residuals supplied in the task."""
    coefficients = {}
    for k in range(1, 6):
        residual = [[[0] * 5, 5 * 2**k]]
        residual.extend([_pure_power(5, axis, k), -1] for axis in range(5))
        for left, c in residual:
            for right, e in residual:
                key = _product_key(left, right)
                coefficients[key] = coefficients.get(key, 0) + c * e
    return {
        'num_variables': 5,
        'polynomial_coefficients': {key: float(c) for key, c in coefficients.items() if c},
        'coordinate_scale': 1
    }


def generate_data(seed: int, profile: dict) -> dict:
    """Use the supplied neu2 formula when selected, or the specified Parrilo-Sturmfels sampling law."""
    n = int(profile['num_variables'])
    radius = int(profile['coefficient_radius'])
    if 'use_neu2_at_five' in profile and int(profile['use_neu2_at_five']) == 1 and n == 5:
        return neu2_data()

    rng = random.Random(seed)
    if n <= 6:
        degree = 10
    elif n <= 10:
        degree = 8
    elif n <= 16:
        degree = 6
    else:
        degree = 4

    caps = [degree] * n
    raw_by_degree = []
    scale = 1
    while scale**2 < n:
        scale *= 2
    for j in range(degree):
        layer = {}
        mass = 0
        for exponent in _exponents(caps, j):
            c = rng.randint(-radius, radius)
            if c:
                layer[_key(exponent)] = c
                mass += abs(c)
        raw_by_degree.append(layer)
        if j:
            # Compare with 2*sqrt(n)*mass**(1/h) using exact integer powers.
            h = degree - j
            threshold = (4 * n)**h * mass**2
            while scale**(2 * h) < threshold:
                scale *= 2

    coefficients = {}
    for j, layer in enumerate(raw_by_degree):
        divisor = scale**(degree - j)
        for key, c in layer.items():
            coefficients[key] = c / divisor
    for axis in range(n):
        coefficients[_key(_pure_power(n, axis, degree))] = 1.0
    return {'num_variables': n, 'polynomial_coefficients': coefficients, 'coordinate_scale': scale}


def build_model(data: dict) -> dict:
    n = data['num_variables']
    coefficients = data['polynomial_coefficients']
    individual = [0] * n
    degree = 0
    rows = {}
    for key, c in coefficients.items():
        if c:
            exponent = list(map(int, key.split(',')))
            degree = max(degree, sum(exponent))
            individual = [max(a, b) for a, b in zip(individual, exponent)]
            rows[key] = []
    caps = [power // 2 for power in individual]
    basis = [exponent for j in range(degree // 2 + 1) for exponent in _exponents(caps, j)]
    for i, left in enumerate(basis):
        for j in range(i, len(basis)):
            key = _product_key(left, basis[j])
            rows.setdefault(key, []).append([['Q', i, j], 1.0 if i == j else 2.0])

    bound = [['gamma_positive', 1.0], ['gamma_negative', -1.0]]
    rows[_key([0] * n)].extend([name, weight] for name, weight in bound)
    constraints = []
    for key in sorted(rows):
        rhs = float(coefficients.get(key, 0.0))
        constraints.append({'name': 'coef_' + key.replace(',', '_'), 'terms': rows[key], 'lower': rhs, 'upper': rhs})
    return {
        'sense': 'maximize',
        'matrices': [{'name': 'Q', 'size': len(basis)}],
        'scalars': [{'name': name, 'lower': 0.0, 'upper': None} for name, weight in bound],
        'objective': {'constant': 0.0, 'terms': bound},
        'constraints': constraints
    }
