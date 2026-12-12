import math
import random
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'px', 'type': 'integer', 'default': 75, 'minimum': 4, 'maximum': 600, 'role': 'size', 'description': 'Number of grid columns including both boundary columns.'},
    {'name': 'py', 'type': 'integer', 'default': 75, 'minimum': 4, 'maximum': 600, 'role': 'size', 'description': 'Number of grid rows including both boundary rows.'}
]

DATA_FIELDS = {
    'px': 'Number of node columns across the unit square, including both endpoints.',
    'py': 'Number of node rows across the unit square, including both endpoints.',
    'hx': 'Spacing between adjacent columns in unit-square coordinates.',
    'hy': 'Spacing between adjacent rows in unit-square coordinates.',
    'grid_nodes': 'Entry [i-1][j-1] holds [xi_1, xi_2] in unit-square coordinates at one-based row i and column j, with xi_1 along rows and xi_2 along columns.',
    'xi1': 'Entry [i-2] is the first SIF coordinate of one-based interior row i in unit-square coordinates.',
    'xi2': 'Entry [j-2] is the second SIF coordinate of one-based interior column j in unit-square coordinates.',
    'force_constant': 'Spatially uniform membrane load C in normalized load units.',
    'obstacle_frequency_1': 'Obstacle angular frequency along xi_1 in radians per unit coordinate.',
    'obstacle_frequency_2': 'Obstacle angular frequency along xi_2 in radians per unit coordinate.',
    'low': 'Entry [i-2][j-2] is the obstacle height at one-based interior row i and column j in normalized deflection units.',
    'upper_height': 'Common interior ceiling in normalized deflection units.'
}

SOLUTION_FIELDS = {
    'deflection': 'Entry [i-1][j-1] is the membrane height in normalized deflection units at one-based row i and column j, including the perimeter.'
}


def _name(family, r, c):
    return f'{family}_{r + 1}_{c + 1}'


def _bounds(data, r, c):
    if r == 0 or c == 0 or r == data['py'] - 1 or c == data['px'] - 1:
        return 0.0, 0.0
    return data['low'][r - 1][c - 1], data['upper_height']


def _corner_sum(grid, r, c):
    return grid[r][c] + grid[r + 1][c] + grid[r][c + 1] + grid[r + 1][c + 1]


def generate_data(seed: int, profile: dict) -> dict:
    px = int(profile['px'])
    py = int(profile['py'])
    hx = 1.0 / (px - 1)
    hy = 1.0 / (py - 1)
    rows = [r * hy for r in range(py)]
    columns = [c * hx for c in range(px)]
    grid_nodes = [[[a, b] for b in columns] for a in rows]
    xi1 = rows[1:-1]
    xi2 = columns[1:-1]
    frequency1 = 3.2
    frequency2 = 3.3
    row_sines = [math.sin(frequency1 * a) for a in xi1]
    column_sines = [math.sin(frequency2 * b) for b in xi2]
    low = [[a * b for b in column_sines] for a in row_sines]

    # Seed zero gives the reference load. Positive seeds select distinct synthetic load intervals.
    force = 1.0
    if seed != 0:
        k = (65537 * seed + 2**30) % (2**31)
        u = random.Random(seed).random()
        force = 0.75 + (k + 0.25 + u / 2) / (2**32)

    data = {
        'px': px, 'py': py, 'hx': hx, 'hy': hy,
        'grid_nodes': grid_nodes, 'xi1': xi1, 'xi2': xi2,
        'force_constant': force, 'obstacle_frequency_1': frequency1,
        'obstacle_frequency_2': frequency2, 'low': low, 'upper_height': 2000.0
    }
    heights = [[_bounds(data, r, c)[0] for c in range(px)] for r in range(py)]
    data['feasibility_witness'] = model_from_solution(data, {'deflection': heights})
    return data


def build_model(data: dict) -> Model:
    px, py = data['px'], data['py']
    hx, hy = data['hx'], data['hy']
    model = Model('OBSTCLAE')
    v = []
    for r in range(py):
        row = []
        for c in range(px):
            lower, upper = _bounds(data, r, c)
            row.append(model.addVar(name=_name('v', r, c), vtype='C', lb=lower, ub=upper))
        v.append(row)

    # Every interior node belongs to four cells. Perimeter heights contribute zero.
    mean_lower = min(0.0, min(min(row) for row in data['low']))
    cell_means = []
    for r in range(py - 1):
        for c in range(px - 1):
            mean = model.addVar(name=_name('m', r, c), vtype='C', lb=mean_lower, ub=data['upper_height'])
            model.addCons(4 * mean == _corner_sum(v, r, c), name=_name('cellmean', r, c))
            cell_means.append(mean)

    row_weight = hy / (4 * hx)
    column_weight = hx / (4 * hy)
    elastic_energy = quicksum(
        row_weight * ((v[r + 1][c] - v[r][c])**2 + (v[r - 1][c] - v[r][c])**2)
        + column_weight * ((v[r][c + 1] - v[r][c])**2 + (v[r][c - 1] - v[r][c])**2)
        for r in range(1, py - 1) for c in range(1, px - 1)
    )
    force_work = data['force_constant'] * hx * hy * quicksum(cell_means)
    set_nonlinear_objective(model, elastic_energy - force_work, 'minimize')
    return model


def solution_from_model(data: dict, values: dict) -> dict:
    return {'deflection': [
        [float(values[_name('v', r, c)]) for c in range(data['px'])]
        for r in range(data['py'])
    ]}


def model_from_solution(data: dict, solution: dict) -> dict:
    heights = solution['deflection']
    px, py = data['px'], data['py']
    values = {
        _name('v', r, c): float(heights[r][c])
        for r in range(py) for c in range(px)
    }
    for r in range(py - 1):
        for c in range(px - 1):
            values[_name('m', r, c)] = 0.25 * _corner_sum(heights, r, c)
    return values
