import itertools
import random


parameter_schema = [{'name': 'num_units', 'type': 'integer', 'default': 3, 'minimum': 1, 'maximum': 24, 'role': 'size', 'description': 'Number of generating units serving the four-period load.'}]

DATA_FIELDS = {
    'num_units': 'Count of generating units, indexed by g in installation order.',
    'num_periods': 'Count of consecutive dispatch periods, indexed by t in chronological order.',
    'linear_costs': 'Linear cost by unit g, in cost units per output unit, common to all periods.',
    'quartic_costs': 'Quartic cost by unit g, in cost units per fourth power of output, common to all periods.',
    'min_outputs': 'Minimum output at [t][g], in benchmark output units.',
    'max_outputs': 'Maximum output at [t][g], in benchmark output units.',
    'ramp_down_limits': 'Maximum output decrease over one transition by unit g, in output units.',
    'ramp_up_limits': 'Maximum output increase over one transition by unit g, in output units.',
    'period_demands': 'Minimum total fleet output by period t, in output units.',
    'unit_one_total_min': 'Minimum cumulative output of the first unit across four periods, in summed period-output units.',
    'unit_rating_factors': 'Installed output rating by unit g relative to its reference technology, dimensionless.',
    'load_increments': 'Additional served-area demand by period t at the three-unit reference scale, in output units.'
}

SOLUTION_FIELDS = {
    'moments': 'moments[k] is the joint moment in output units to the monomial degree. Position 0 is 1.0 and position k > 0 is scalar y_k. Order is by degree through four, then lexicographic by sorted coordinate indices, with coordinates indexed by period then unit.'
}


def generate_data(seed: int, profile: dict) -> dict:
    units = int(profile['num_units'])
    periods = 4
    rng = random.Random(seed)
    ratings = [1.0 if g < 3 else rng.randint(90, 110) / 100.0 for g in range(units)]

    def rated(reference):
        return [r * reference[g % 3] for g, r in enumerate(ratings)]

    initial_dispatch = [20, 55, 15]
    later_dispatch = [20, 60, 20]
    load_scale = [sum(rated(row)) / sum(row) for row in [initial_dispatch] + [later_dispatch] * 3]
    load_bits = (1103515245 * seed) % (1 << 31)
    increments = [((load_bits >> (8 * t)) & 255) / 64.0 for t in range(periods)]
    reference_demand = [60, 50, 70, 85]
    reference_linear = [2.3, 1.7, 2.2]
    reference_quartic = [0.0001, 0.0001, 0.00015]
    return {
        'num_units': units,
        'num_periods': periods,
        'linear_costs': [reference_linear[g % 3] for g in range(units)],
        'quartic_costs': [reference_quartic[g % 3] / r**3 for g, r in enumerate(ratings)],
        'min_outputs': [rated([0, 43, 3])] + [[0.0] * units for t in range(1, periods)],
        'max_outputs': [rated([21, 57, 16])] + [rated([90, 120, 60]) for t in range(1, periods)],
        'ramp_down_limits': rated([7, 7, 7]),
        'ramp_up_limits': rated([6, 7, 6]),
        'period_demands': [(reference_demand[t] + increments[t]) * load_scale[t] for t in range(periods)],
        'unit_one_total_min': 76.0,
        'unit_rating_factors': ratings,
        'load_increments': increments
    }


def _monomials(n, max_degree):
    for degree in range(max_degree + 1):
        yield from itertools.combinations_with_replacement(range(n), degree)


def build_model(data: dict) -> dict:
    units = data['num_units']
    periods = data['num_periods']
    n = units * periods
    basis_two = list(_monomials(n, 2))
    basis_one = basis_two[:n + 1]
    moments = {}
    scalars = []
    for k, monomial in enumerate(_monomials(n, 4)):
        if monomial:
            name = f'y_{k}'
            moments[monomial] = name
            scalars.append({'name': name, 'lower': None, 'upper': None})

    matrices = []
    constraints = []

    def add_block(name, basis, constant, linear):
        matrices.append({'name': name, 'size': len(basis)})
        for row, left in enumerate(basis):
            for col in range(row, len(basis)):
                product = tuple(sorted(left + basis[col]))
                terms = [[[name, row, col], 1.0]]
                # The empty product has moment 1, so its constant goes on the equality side.
                side = 0.0 if product else constant
                if product and constant:
                    terms.append([moments[product], -constant])
                for coordinate, coefficient in linear:
                    key = tuple(sorted(product + (coordinate,)))
                    terms.append([moments[key], -coefficient])
                constraints.append({'name': f'{name}_{row}_{col}', 'terms': terms, 'lower': side, 'upper': side})

    add_block('M', basis_two, 1.0, [])
    objective = []
    for t in range(periods):
        for g in range(units):
            i = t * units + g
            objective.append([moments[(i,)], data['linear_costs'][g]])
            objective.append([moments[(i, i, i, i)], data['quartic_costs'][g]])
            add_block(f'Lo_{t}_{g}', basis_one, -data['min_outputs'][t][g], [(i, 1.0)])
            add_block(f'Hi_{t}_{g}', basis_one, data['max_outputs'][t][g], [(i, -1.0)])
            if t > 0:
                prev = i - units
                add_block(f'Up_{t}_{g}', basis_one, data['ramp_up_limits'][g], [(prev, 1.0), (i, -1.0)])
                add_block(f'Down_{t}_{g}', basis_one, data['ramp_down_limits'][g], [(prev, -1.0), (i, 1.0)])
        fleet = [(t * units + g, 1.0) for g in range(units)]
        add_block(f'Demand_{t}', basis_one, -data['period_demands'][t], fleet)
    first_unit = [(t * units, 1.0) for t in range(periods)]
    add_block('Total_0', basis_one, -data['unit_one_total_min'], first_unit)
    return {'sense': 'minimize', 'matrices': matrices, 'scalars': scalars,
            'objective': {'constant': 0.0, 'terms': objective}, 'constraints': constraints}
