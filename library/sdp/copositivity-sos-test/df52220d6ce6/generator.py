import itertools
import math
import random


parameter_schema = [
    {'name': 'additional_coordinates', 'type': 'integer', 'default': 2,
     'minimum': 0, 'maximum': 16, 'role': 'size',
     'description': 'Number of coordinates appended to the first eight moment coordinates.'}
]

DATA_FIELDS = {
    'n': 'Number of coordinates and order of the input matrix M, a dimensionless count.',
    'matrix_entries': 'matrix_entries[i-1][j-1] is the dimensionless coefficient M_ij at mathematical row i and column j, for i and j from 1 through n.',
    'moment_mass': 'Dimensionless total mass u added to the uniform measure on [0,1].',
    'moment_power': 'Dimensionless integer exponent p in the added density u(p+1)t^p on [0,1].'
}

SOLUTION_FIELDS = {
    'gram_matrix': 'Q is the dimensionless symmetric PSD Gram matrix. Both axes use zero-based positions in the lexicographic list of nondecreasing coordinate triples from 1 through n. Each triple represents the cubic monomial given by its coordinate multiplicities.'
}


def generate_data(seed: int, profile: dict) -> dict:
    n = 8 + int(profile['additional_coordinates'])
    mass = ((65537 * seed) % (2**31)) / (2**34)
    power = 1 if seed == 0 else random.Random(seed).randint(1, 4)
    entries = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i, n):
            h = i + j + 1
            moment = 1.0 / h + mass * (power + 1) / (h + power)
            entries[i][j] = entries[j][i] = moment
    return {'n': n, 'matrix_entries': entries,
            'moment_mass': mass, 'moment_power': power}


def _row_name(indices):
    return 'coef_' + '_'.join(str(i) for i in indices)


def build_model(data: dict) -> dict:
    n = data['n']
    entries = data['matrix_entries']
    coordinates = range(1, n + 1)
    basis = list(itertools.combinations_with_replacement(coordinates, 3))

    contributions = {}
    for i, j, k in itertools.product(coordinates, repeat=3):
        name = _row_name(sorted((i, i, j, j, k, k)))
        contributions.setdefault(name, []).append(entries[i - 1][j - 1])

    rows = {}
    for sextic in itertools.combinations_with_replacement(coordinates, 6):
        name = _row_name(sextic)
        target = math.fsum(contributions.get(name, ()))
        rows[name] = {'name': name, 'terms': [], 'lower': target, 'upper': target}

    for a, left in enumerate(basis):
        for b in range(a, len(basis)):
            name = _row_name(sorted(left + basis[b]))
            coefficient = 1.0 if a == b else 2.0
            rows[name]['terms'].append([['Q', a, b], coefficient])

    return {'sense': 'minimize', 'matrices': [{'name': 'Q', 'size': len(basis)}],
            'scalars': [], 'objective': {'constant': 0.0, 'terms': []},
            'constraints': list(rows.values())}
