from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


DATA_FIELDS = {
    'nx': 'Number of grid nodes along the x axis, indexed by i.',
    'ny': 'Number of grid nodes along the y axis, indexed by j.',
    'nz': 'Number of grid nodes along the z axis, indexed by k.',
    'grid_nodes': 'grid_nodes[r] is the one-based lattice position [i,j,k] of node r, with i varying fastest, then j, then k.',
    'grid_columns': 'grid_columns[c] is [direction,i,j,k] in SIF column order. The lattice position is the start of a two-node column or the position just outside a face for an exterior column.',
    'balance_coefficients': 'balance_coefficients[r] lists [c,sign] for node r and zero-based column c. Signs are dimensionless, positive at a start or exterior incidence and negative at an endpoint.',
    'balance_rhs': 'balance_rhs[r] is the required net directional balance at node r in model units, before centering.',
    'objective_diagonal': 'objective_diagonal[c] is the dimensionless quadratic weight of column c, one for a two-node column and zero for an exterior column.',
    'objective_group_constant': 'objective_group_constant[c] is the target in model units for square group c, in the order of the initial two-node columns.',
    'lower_bounds': 'lower_bounds[c] is the minimum directional value of column c in model units, before centering.'
}

SOLUTION_FIELDS = {
    'directional_values': 'directional_values[c] is the continuous nonnegative value in model units at grid_columns[c], in the original SIF coordinates.'
}


def _points(ranges):
    for k in ranges[2]:
        for j in ranges[1]:
            for i in ranges[0]:
                yield [i, j, k]


def _row(point, nx, ny):
    i, j, k = point
    return (k - 1) * nx * ny + (j - 1) * nx + i - 1


def generate_data(seed: int, profile: dict) -> dict:
    nx = int(profile['nx'])
    ny = int(profile['ny'])
    nz = int(profile['nz'])
    sizes = [nx, ny, nz]
    strides = [1, nx, nx * ny]
    full = [range(1, n + 1) for n in sizes]
    nodes = list(_points(full))
    rows = [[] for _ in nodes]
    rhs = [1] * len(nodes)
    columns = []
    bounds = []
    thirds = []  # Integer numerators of the witness in original coordinates.

    for normal in (None, 0, 1, 2):
        ranges = [range(1, n) for n in sizes]
        if normal is not None:
            ranges[normal] = [sizes[normal]]
        for point in _points(ranges):
            r = _row(point, nx, ny)
            for axis, direction in enumerate('XYZ'):
                if axis == normal:
                    continue
                c = len(columns)
                columns.append([direction, *point])
                rows[r].append([c, 1])
                rows[r + strides[axis]].append([c, -1])
                bounds.append(int(normal is not None))
                thirds.append(point[axis] if normal is None else 3)

    square_count = len(columns)
    for normal, n in enumerate(sizes):
        ranges = full.copy()
        ranges[normal] = [1]
        for point in _points(ranges):
            for face, outside in ((1, 0), (n, n + 1)):
                face_point = point.copy()
                face_point[normal] = face
                r = _row(face_point, nx, ny)
                exterior = face_point.copy()
                exterior[normal] = outside
                residual = 3 * rhs[r] - sum(sign * thirds[c] for c, sign in rows[r])
                for axis, direction in enumerate('XYZ'):
                    if axis == normal:
                        continue
                    c = len(columns)
                    columns.append([direction, *exterior])
                    rows[r].append([c, 1])
                    bounds.append(0)
                    thirds.append(residual)
                    residual = 0

    diagonal = [1] * square_count + [0] * (len(columns) - square_count)
    witness = {f'x_{c}': (v - 3 * diagonal[c]) / 3 for c, v in enumerate(thirds)}
    return {
        'nx': nx, 'ny': ny, 'nz': nz,
        'grid_nodes': nodes, 'grid_columns': columns,
        'balance_coefficients': rows, 'balance_rhs': rhs,
        'objective_diagonal': diagonal, 'objective_group_constant': [1] * square_count,
        'lower_bounds': bounds, 'feasibility_witness': witness
    }


def build_model(data: dict) -> Model:
    model = Model('AUG3DQP')
    d = data['objective_diagonal']
    x = [model.addVar(name=f'x_{c}', vtype='C', lb=bound - d[c], ub=None)
         for c, bound in enumerate(data['lower_bounds'])]
    for r, (i, j, k) in enumerate(data['grid_nodes']):
        row = data['balance_coefficients'][r]
        target = data['balance_rhs'][r] - sum(sign * d[c] for c, sign in row)
        terms = [sign * x[c] for c, sign in row]
        if terms:
            model.addCons(quicksum(terms) == target, name=f'balance_{i}_{j}_{k}')
    objective = 0.5 * quicksum(x[c] * x[c] for c, weight in enumerate(d) if weight)
    set_nonlinear_objective(model, objective, 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    return {'directional_values': [values[f'x_{c}'] + shift
                                   for c, shift in enumerate(data['objective_diagonal'])]}


def model_from_solution(data, solution) -> dict:
    u = solution['directional_values']
    return {f'x_{c}': u[c] - shift for c, shift in enumerate(data['objective_diagonal'])}
