from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = [
    {'name': 'num_knots', 'type': 'integer', 'default': 10000, 'minimum': 3, 'maximum': 80000, 'role': 'size', 'description': 'Number of knots along the ODE mesh.'}
]

DATA_FIELDS = {
    'num_knots': 'Number k of knots along the mesh, giving k - 1 adjacent gaps.',
    'a': 'The k + 1 breakpoint coordinates in mesh-coordinate units, ordered left to right. Entries at offsets j and j + 1 bound knot j + 1.'
}

SOLUTION_FIELDS = {
    'knot_positions': 'The k knot coordinates in mesh-coordinate units, ordered from the first knot to the last.',
    'knot_spacings': 'The k - 1 distances in mesh-coordinate units, with offset j giving the gap from knot j + 1 to knot j + 2.'
}


def model_from_solution(data: dict, solution: dict) -> dict:
    k = data['num_knots']
    values = {f'x_{i + 1}': solution['knot_positions'][i] for i in range(k)}
    values.update({f'h_{i + 1}': solution['knot_spacings'][i] for i in range(k - 1)})
    return values


def solution_from_model(data: dict, values: dict) -> dict:
    k = data['num_knots']
    return {
        'knot_positions': [float(values[f'x_{i + 1}']) for i in range(k)],
        'knot_spacings': [float(values[f'h_{i + 1}']) for i in range(k - 1)]
    }


def generate_data(seed: int, profile: dict) -> dict:
    k = int(profile['num_knots'])
    r = 1.01 if k < 1000 else 1.0001
    a = [2.0]
    beta = r
    for _ in range(k):
        a.append(1.0 + beta)
        beta = beta * r

    data = {'num_knots': k, 'a': a}
    data['feasibility_witness'] = model_from_solution(data, {
        'knot_positions': a[:k],
        'knot_spacings': [a[i + 1] - a[i] for i in range(k - 1)]
    })
    return data


def build_model(data: dict) -> Model:
    k = data['num_knots']
    a = data['a']
    model = Model('GOULDQP2')
    x = [model.addVar(name=f'x_{i + 1}', vtype='C', lb=a[i], ub=a[i + 1])
         for i in range(k)]
    h = []
    for i in range(k - 1):
        span = a[i + 2] - a[i]
        gap = model.addVar(name=f'h_{i + 1}', vtype='C', lb=0.4 * span, ub=0.6 * span)
        h.append(gap)
        model.addCons(gap - x[i + 1] + x[i] == 0, name=f'spacing_{i + 1}')

    objective = 0.5 * quicksum((h[i + 1] - h[i]) ** 2 for i in range(k - 2))
    set_nonlinear_objective(model, objective, 'minimize')
    return model
