import math
import random
from itertools import product
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'formula_units', 'type': 'integer', 'default': 2, 'minimum': 1, 'maximum': 32, 'role': 'size', 'description': 'Number of complete formula units per cell.'},
    {'name': 'minimum_grid_resolution', 'type': 'integer', 'default': 4, 'minimum': 4, 'maximum': 8, 'role': 'difficulty', 'description': 'Minimum number of grid positions along each cell edge.'},
    {'name': 'benchmark_tables', 'type': 'object', 'default': {}, 'role': 'data', 'description': 'Available Gusev et al. Buckingham tables keyed by SrTiO3, Y2O3, Y2Ti2O7, MgAl2O4 or Ca3Al2Si3O12. Each supplied table gives one finite [A,rho,C] triple per unordered pair in upper-triangular formula-element order, including like pairs, in eV, angstroms and eV angstrom^6. Use positive rho, including for zero interactions. Omit a key when its complete published table is unavailable.'}
]

DATA_FIELDS = {
    'grid_resolution': 'Number g of candidate positions along each cubic cell edge.',
    'cell_parameter': 'Periodic cubic cell edge length in angstroms.',
    'positions': 'positions[p] gives dimensionless fractional coordinates [i/g,j/g,h/g] at p=(i*g+j)*g+h.',
    'elements': 'elements[t] is the chemical symbol of ionic column t in formula order. Void follows the final element.',
    'ion_counts': 'ion_counts[t] is the prescribed number of ions of element t per cell.',
    'void_count': 'Number of empty grid positions per cell.',
    'ion_charges': 'ion_charges[t] is the signed charge of species t in elementary-charge units.',
    'pair_potentials': 'Records [t,s,A,rho,C] give the Buckingham potential for each unordered element pair t<=s. V(r)=A exp(-r/rho)-C/r^6 in eV through 12 angstroms, and zero beyond. A is in eV, rho in angstroms and C in eV angstrom^6.',
    'pair_energy': 'pair_energy[d][t][s] is the half-weighted ordered energy in eV for t at p and s at q. Flatten the componentwise grid-index difference (q-p) modulo g in positions order to obtain d. Void has zero energy.'
}

SOLUTION_FIELDS = {
    'allocation': 'allocation[p][u] is 1 if grid position p contains occupant u and 0 otherwise. Columns follow elements order with void last.'
}

CATALOG = [
    ['SrTiO3', ['Sr', 'Ti', 'O'], [1, 1, 3], 1, 3.9],
    ['Y2O3', ['Y', 'O'], [2, 3], 16, 10.7],
    ['Y2Ti2O7', ['Y', 'Ti', 'O'], [2, 2, 7], 8, 10.2],
    ['MgAl2O4', ['Mg', 'Al', 'O'], [1, 2, 4], 8, 8.2],
    ['Ca3Al2Si3O12', ['Ca', 'Al', 'Si', 'O'], [3, 2, 3, 12], 8, 11.9]
]
CHARGE = {'Sr': 2, 'Ti': 4, 'O': -2, 'Y': 3, 'Mg': 2, 'Al': 3, 'Ca': 2, 'Si': 4}
AMPLITUDE = {'Sr': 1800, 'Ti': 4500, 'Y': 1800, 'Mg': 1400, 'Al': 1500, 'Ca': 2200, 'Si': 1300}


def _synthetic_potentials(elements, seed):
    high, low = divmod((1103515245 * seed + 12345) % (2**31), 32768)
    records = []
    for t, first in enumerate(elements):
        for s in range(t, len(elements)):
            amplitude, rho, dispersion = 0.0, 0.32, 0.0
            if first == 'O':
                amplitude, rho = 22000.0, 0.15
                dispersion = 24.0 + 8.0 * high / 65535
            elif elements[s] == 'O':
                amplitude = AMPLITUDE[first]
                if t == 0:
                    amplitude = amplitude * (0.9 + 0.2 * low / 32767)
            records.append([t, s, amplitude, rho, dispersion])
    return records


def _chemistry(seed, rng, z, tables):
    # A fixed reference chemistry and geometry has only one physical QP at this profile.
    if seed < len(CATALOG):
        name, symbols, subscripts, ref_z, ref_edge = CATALOG[seed]
        if name in tables and z * sum(subscripts) <= 256:
            pairs = [[t, s] for t in range(len(symbols)) for s in range(t, len(symbols))]
            table = tables[name]
            if len(table) != len(pairs):
                raise ValueError('A supplied benchmark table must cover every unordered element pair.')
            records = []
            for (t, s), triple in zip(pairs, table):
                amplitude, rho, dispersion = triple
                records.append([t, s, float(amplitude), float(rho), float(dispersion)])
            return list(symbols), list(subscripts), ref_edge * (z / ref_z)**(1.0 / 3.0), records

    # Adding one neutral MgO unit gives each synthetic oxide its own stoichiometry.
    eligible = [entry for entry in CATALOG if z * (sum(entry[2]) + 2) <= 256]
    _, symbols, subscripts, ref_z, ref_edge = rng.choice(eligible)
    elements, formula = list(symbols), list(subscripts)
    formula[-1] += 1
    if 'Mg' in elements:
        formula[elements.index('Mg')] += 1
    else:
        elements.insert(len(elements) - 1, 'Mg')
        formula.insert(len(formula) - 1, 1)
    volume_ratio = (z / ref_z) * (sum(formula) / sum(subscripts))
    edge = ref_edge * volume_ratio**(1.0 / 3.0)
    return elements, formula, edge, _synthetic_potentials(elements, seed)


def _energy_table(g, edge, charges, potentials):
    reciprocal = []
    for i, j, h in product(range(-10, 11), repeat=3):
        norm2 = i*i + j*j + h*h
        if norm2:
            weight = math.exp(-math.pi**2 * norm2 / 25) / (math.pi * norm2)
            reciprocal.append([i, j, h, weight])
    cosines = [math.cos(2 * math.pi * m / g) for m in range(g)]
    image_bound = max(3, math.ceil(12 / edge + 0.5))
    image_range = range(-image_bound, image_bound + 1)
    cache = [None] * g**3
    table = []
    for displacement in product(range(g), repeat=3):
        a, b, c = sorted(min(v, g-v) for v in displacement)
        key = (a*g + b)*g + c
        if cache[key] is None:
            real_terms, distances = [], []
            for i, j, h in product(image_range, repeat=3):
                norm2 = (a+g*i)**2 + (b+g*j)**2 + (c+g*h)**2
                if norm2 == 0:
                    continue
                radius = math.sqrt(norm2) / g
                if max(abs(i), abs(j), abs(h)) <= 3:
                    real_terms.append(math.erfc(5 * radius) / radius)
                if edge * radius <= 12.0:
                    distances.append(edge * radius)
            fourier = math.fsum(w * cosines[(i*a + j*b + h*c) % g] for i, j, h, w in reciprocal)
            regular = math.fsum(real_terms) + fourier - math.pi / 25
            if key == 0:
                regular = regular - 10 / math.sqrt(math.pi)
            coulomb = 14.39964548 * regular / edge
            block = [[0.0 for _ in charges] for _ in charges]
            for t, s, amplitude, rho, dispersion in potentials:
                if key == 0 and t != s:
                    continue
                short = math.fsum(amplitude * math.exp(-r/rho) - dispersion / r**6 for r in distances)
                value = 0.5 * (charges[t] * charges[s] * coulomb + short)
                block[t][s] = block[s][t] = value
            cache[key] = block
        table.append(cache[key])
    return table


def generate_data(seed: int, profile: dict) -> dict:
    z = int(profile['formula_units'])
    grid_floor = int(profile['minimum_grid_resolution'])
    rng = random.Random(seed)
    elements, formula, edge, potentials = _chemistry(seed, rng, z, profile['benchmark_tables'])
    counts = [z * subscript for subscript in formula]
    total = sum(counts)
    g = next(side for side in range(grid_floor, 9) if side**3 >= 2 * total)
    positions = [[i/g, j/g, h/g] for i, j, h in product(range(g), repeat=3)]
    voids = len(positions) - total
    occupants = [u for u, count in enumerate(counts + [voids]) for _ in range(count)]
    rng.shuffle(occupants)
    witness = {f'x_{p}_{u}': int(u == occupant) for p, occupant in enumerate(occupants) for u in range(len(elements) + 1)}
    charges = [CHARGE[symbol] for symbol in elements]
    return {
        'grid_resolution': g, 'cell_parameter': edge, 'positions': positions,
        'elements': elements, 'ion_counts': counts, 'void_count': voids,
        'ion_charges': charges, 'pair_potentials': potentials,
        'pair_energy': _energy_table(g, edge, charges, potentials),
        'feasibility_witness': witness
    }


def _objective_terms(data, x):
    g = data['grid_resolution']
    species = range(len(data['elements']))
    energy = data['pair_energy']
    grid = list(product(range(g), repeat=3))
    for p, (i, j, h) in enumerate(grid):
        for t in species:
            yield energy[0][t][t] * x[p][t]
        for q in range(p + 1, len(grid)):
            a, b, c = grid[q]
            d = (((a-i) % g)*g + (b-j) % g)*g + (c-h) % g
            block = energy[d]
            for t in species:
                for s in species:
                    yield (2 * block[t][s]) * x[p][t] * x[q][s]


def build_model(data: dict) -> Model:
    model = Model('PeriodicAllocation')
    counts = data['ion_counts'] + [data['void_count']]
    x = [[model.addVar(name=f'x_{p}_{u}', vtype='B', lb=0, ub=1) for u in range(len(counts))] for p in range(len(data['positions']))]
    for p, row in enumerate(x):
        model.addCons(quicksum(row) == 1, name=f'occupancy_{p}')
    for u, count in enumerate(counts):
        model.addCons(quicksum(row[u] for row in x) == count, name=f'stoichiometry_{u}')
    set_nonlinear_objective(model, quicksum(_objective_terms(data, x)), 'minimize')
    return model


def solution_from_model(data: dict, values: dict) -> dict:
    width = len(data['elements']) + 1
    return {'allocation': [[int(values[f'x_{p}_{u}'] > 0.5) for u in range(width)] for p in range(len(data['positions']))]}


def model_from_solution(data: dict, solution: dict) -> dict:
    return {f'x_{p}_{u}': value for p, row in enumerate(solution['allocation']) for u, value in enumerate(row)}