"""Cart-pole MPC at one measured state. The supplied problem definition gives the dynamics, contact rows, terminal conditions and study protocol. Hardware variations, optional scaled pushes and the initial witness controls are synthetic. Optimizer outcomes are supplied by the caller."""
import math
import random
import numpy as np
from pyscipopt import Model, quicksum
from pyscipopt.recipes.nonlinear import set_nonlinear_objective


parameter_schema = {
    'horizon': {'type': 'integer', 'role': 'size', 'default': 40, 'minimum': 20, 'maximum': 320},
    'minimum_push_scale': {'type': 'number', 'role': 'data', 'default': 1.0, 'minimum': 0.9, 'maximum': 1.0},
    'disturbance_case': {'type': 'integer', 'role': 'data', 'default': 0, 'minimum': 0, 'maximum': 3},
    'trial_id': {'type': 'integer', 'role': 'data', 'default': 0, 'minimum': 0, 'maximum': 2147483647},
    'applied_inputs': {'type': 'array', 'role': 'data', 'adjustable': False, 'default': [], 'items': {'type': 'array', 'minItems': 3, 'maxItems': 3, 'items': {'type': 'number'}}, 'description': 'Chronological cart, left and right forces in N, one triple per successful recorded solve.'},
    'optimal_solutions': {'type': 'array', 'role': 'data', 'adjustable': False, 'default': [], 'items': {'anyOf': [{'type': 'object'}, {'type': 'null'}]}, 'description': 'Chronological externally optimized solutions in SOLUTION_FIELDS format. A null outcome records infeasibility and has no applied force triple.'}
}

DATA_FIELDS = {
    'horizon': 'Number T of prediction intervals, in sampling periods.',
    'current_state': 'Measured cart position in m, pole angle from upright in rad, cart velocity in m/s and pole angular velocity in rad/s, in that order.',
    'cart_mass': 'Cart mass in kg.',
    'pole_mass': 'Pole mass in kg.',
    'gravity': 'Gravitational acceleration in m/s^2.',
    'pole_length': 'Pole length in m.',
    'sample_period': 'Explicit Euler sampling interval in s.',
    'wall_half_distance': 'Distance from the track centre to either wall in m.',
    'wall_stiffness': 'Shared wall spring stiffness in N/m.',
    'wall_damping': 'Shared wall damping coefficient in N s/m.',
    'state_abs_limits': 'Absolute state limits in current_state order and units.',
    'cart_force_limit': 'Absolute actuated cart-force limit in N.',
    'stage_state_weights': 'Cost per squared state unit for each component in current_state order.',
    'stage_cart_force_weight': 'Cost per squared newton of actuated cart force.',
    'measurement_history': 'push_speed is the initial cart velocity in m/s, noise_fraction the component standard deviation divided by its state limit, trial_id the disturbance stream ID, inputs[t] the applied [cart,left,right] forces in N and errors[t] the successor error in state order and units. Optional study records status, complete, counts of fully solved trajectories in nominal, 0.001, 0.003, 0.01 order, and exhausted_case in that order or null. Optional trajectory_status records the final outcome of a standalone trajectory.'
}

SOLUTION_FIELDS = {
    'state_trajectory': 'State at samples 0 through T, indexed by sample and then component in current_state order and units.',
    'cart_force': 'Actuated cart force in N at stages 0 through T-1.',
    'contact_forces': 'Contact-force magnitudes in N by input stage, then wall in left, right order.',
    'penetration_indicators': 'Binary penetration-sign decisions by input stage, then wall in left, right order.',
    'force_sign_indicators': 'Binary candidate-force-sign decisions by input stage, then wall in left, right order.'
}

STUDY_TARGETS = (1, 100, 100, 100)


def _successor(data, state, force, contact):
    p, theta, v, omega = state
    mc, mp = data['cart_mass'], data['pole_mass']
    length, h = data['pole_length'], data['sample_period']
    tilt = data['gravity'] * theta
    accel = (mp * tilt + force) / mc
    alpha = ((mc + mp) * tilt + force) / (mc * length) + (contact[1] - contact[0]) / (mp * length)
    return [p + h * v, theta + h * omega, v + h * accel, omega + h * alpha]


def _wall(data, state, w):
    p, theta, v, omega = state
    sign = 2 * w - 1
    length = data['pole_length']
    delta = sign * (p - length * theta) - data['wall_half_distance']
    rate = sign * (v - length * omega)
    return delta, data['wall_stiffness'] * delta + data['wall_damping'] * rate


def _wall_bounds(data):
    H = data['state_abs_limits']
    length, d = data['pole_length'], data['wall_half_distance']
    extent = H[0] + length * H[1]
    dmin, dmax = -extent - d, extent - d
    damping = data['wall_damping'] * (H[2] + length * H[3])
    stiffness = data['wall_stiffness']
    return dmin, dmax, damping, stiffness * dmin - damping, stiffness * dmax + damping


def _wall_rows(delta, candidate, contact, pen, pos, bounds):
    dmin, dmax, damping, lower, upper = bounds
    return [
        ('penetration', 0, dmin * (1 - pen), delta),
        ('penetration', 1, delta, dmax * pen),
        ('forcesign', 0, lower * (1 - pos), candidate),
        ('forcesign', 1, candidate, upper * pos),
        ('activation', 0, contact, upper * pen),
        ('activation', 1, contact, upper * pos),
        ('constitutive', 0, damping * (pen - 1), contact - candidate),
        ('constitutive', 1, contact - candidate, lower * (pos - 1))
    ]


def _regulator(data):
    A = np.column_stack([_successor(data, e, 0., [0., 0.]) for e in np.eye(4)])
    B = np.array(_successor(data, np.zeros(4), 1., [0., 0.]))
    Q = np.diag(data['stage_state_weights'])
    R = data['stage_cart_force_weight']
    P = Q.copy()
    while True:
        K = (B @ P @ A) / (R + B @ P @ B)
        C = A - np.outer(B, K)
        updated = Q + R * np.outer(K, K) + C.T @ P @ C
        updated = (updated + updated.T) * 0.5
        if np.max(np.abs(updated - P)) <= 2e-14 * np.max(np.abs(P)):
            return P, K, C
        P = updated


def _signed_field(word, offset, width):
    modulus = 1 << width
    value = (word >> offset) & (modulus - 1)
    return value - modulus if value >= modulus // 2 else value


def _initial_witness(data):
    T = data['horizon']
    state = data['current_state']
    scale = state[2]
    _, K, _ = _regulator(data)
    witness = {}
    for t in range(T + 1):
        for i, value in enumerate(state):
            witness[f'x_{t}_{i}'] = float(value)
        if t == T:
            break
        if t < 9:
            force = -0.96 * scale
        elif t < 20:
            force = -0.275 * scale
        else:
            force = -float(K @ state)
        witness[f'u_{t}'] = force
        contact = []
        for w in range(2):
            delta, candidate = _wall(data, state, w)
            pen, pos = int(delta >= 0.), int(candidate >= 0.)
            magnitude = candidate if pen and pos else 0.
            witness[f'a_{t}_{w}'] = pen
            witness[f'b_{t}_{w}'] = pos
            witness[f'c_{t}_{w}'] = magnitude
            contact.append(magnitude)
        state = _successor(data, state, force, contact)
    return witness


def _initial_data(seed, profile):
    scale = random.Random(seed).uniform(float(profile['minimum_push_scale']), 1.)
    word = (65537 * seed) % (1 << 31)
    distance = scale * (0.5 + _signed_field(word, 0, 10) * 2.**-19)
    case = int(profile['disturbance_case'])
    history = {'push_speed': scale, 'noise_fraction': (0., 0.001, 0.003, 0.01)[case],
               'trial_id': int(profile['trial_id']), 'inputs': [], 'errors': []}
    data = {
        'horizon': int(profile['horizon']), 'current_state': [0., 0., scale, 0.],
        'cart_mass': 1., 'pole_mass': 1., 'gravity': 10., 'pole_length': 1., 'sample_period': 0.05,
        'wall_half_distance': distance, 'wall_stiffness': 100. + _signed_field(word, 10, 10) * 2.**-9,
        'wall_damping': 10. + _signed_field(word, 20, 11) * 2.**-14,
        'state_abs_limits': [distance, math.pi / 10, 1., 1.], 'cart_force_limit': 1.,
        'stage_state_weights': [1., 1., 1., 1.], 'stage_cart_force_weight': 1., 'measurement_history': history
    }
    data['feasibility_witness'] = _initial_witness(data)
    return data


def _first_action(solution):
    left, right = solution['contact_forces'][0]
    return [float(solution['cart_force'][0]), float(left), float(right)]


def _checked_step(data, solution):
    tol = 2e-6
    state, H = data['current_state'], data['state_abs_limits']
    states = solution['state_trajectory']
    if len(states) != data['horizon'] + 1 or len(states[0]) != 4 or len(states[1]) != 4:
        raise ValueError('Replay solution has the wrong state trajectory dimensions.')
    if not all(abs(float(states[0][i]) - state[i]) <= tol and abs(state[i]) <= H[i] + tol for i in range(4)):
        raise ValueError('Replay solution does not start at the admissible measured state.')
    action = _first_action(solution)
    if not all(math.isfinite(v) for v in action) or abs(action[0]) > data['cart_force_limit'] + tol:
        raise ValueError('Invalid first-stage force.')
    bounds = _wall_bounds(data)
    for w in range(2):
        pen = solution['penetration_indicators'][0][w]
        pos = solution['force_sign_indicators'][0][w]
        contact = action[w + 1]
        if pen not in (0, 1) or pos not in (0, 1) or contact < -tol:
            raise ValueError('Invalid first-stage contact decision.')
        delta, candidate = _wall(data, state, w)
        for family, j, lhs, rhs in _wall_rows(delta, candidate, contact, pen, pos, bounds):
            if not lhs <= rhs + tol:
                raise ValueError(f'First action violates {family}_0_{w}_{j}.')
    predicted = _successor(data, state, action[0], action[1:])
    if not all(abs(float(states[1][i]) - predicted[i]) <= tol and abs(predicted[i]) <= H[i] + tol for i in range(4)):
        raise ValueError('Replay solution has an inconsistent first predicted successor.')
    return action, predicted


def _advance_measurement(data, action, predicted, rng):
    history = data['measurement_history']
    fraction = history['noise_fraction']
    error = [float(rng.normal(0., fraction * h)) for h in data['state_abs_limits']] if fraction else [0.] * 4
    history = dict(history, inputs=history['inputs'] + [action], errors=history['errors'] + [error])
    measured = [value + noise for value, noise in zip(predicted, error)]
    successor = dict(data, current_state=measured, measurement_history=history)
    successor.pop('feasibility_witness', None)
    return successor


def _recorded_outcomes(profile):
    recorded = profile['applied_inputs']
    solutions = profile['optimal_solutions']
    if len(recorded) != sum(solution is not None for solution in solutions):
        raise ValueError('Replay requires one recorded force triple per successful solve.')
    actions = iter(recorded)
    for solution in solutions:
        if solution is not None and [float(v) for v in next(actions)] != _first_action(solution):
            raise ValueError('Recorded forces differ from the first action of the supplied optimal solution.')
        yield solution


def trajectory_instances(seed, profile):
    """Resume a single trial at its supplied prefix. Send an optimal solution or None for each yielded instance."""
    outcomes = profile['optimal_solutions']
    if len(outcomes) > 50:
        raise ValueError('A single trajectory contains 50 sampling times.')
    recorded = _recorded_outcomes(profile)
    case, trial = int(profile['disturbance_case']), int(profile['trial_id'])
    rng = np.random.Generator(np.random.PCG64(seed).jumped(4 * trial + case)) if case else None
    data = _initial_data(seed, profile)
    for sample in range(50):
        if sample < len(outcomes):
            solution = next(recorded)
        else:
            if sample == len(outcomes):
                next(recorded, None)
            solution = yield data
        if solution is None:
            if sample + 1 < len(outcomes):
                raise ValueError('A standalone trial has recorded solves after infeasibility.')
            return False
        action, predicted = _checked_step(data, solution)
        if sample == 49:
            return True
        data = _advance_measurement(data, action, predicted, rng)


def _trial_order(preferred):
    seen = set()
    for entry in preferred:
        trial = int(entry)
        if not 0 <= trial < 2**31:
            raise ValueError('Trial identifier outside its declared range.')
        if trial not in seen:
            seen.add(trial)
            yield trial
    for trial in range(2**31):
        if trial not in seen:
            yield trial


def _study_loop(seed, profile, trial_ids, counts, on_trajectory):
    for case, target in enumerate(STUDY_TARGETS):
        candidates = [int(profile['trial_id'])] if case == 0 else _trial_order(trial_ids[case - 1])
        for trial in candidates:
            settings = dict(profile, minimum_push_scale=1., disturbance_case=case, trial_id=trial,
                            applied_inputs=[], optimal_solutions=[])
            trajectory = trajectory_instances(seed, settings)
            instance = next(trajectory)
            samples = []
            while True:
                outcome = yield instance
                try:
                    following = trajectory.send(outcome)
                except StopIteration as finished:
                    if finished.value is True:
                        counts[case] += 1
                        if on_trajectory is not None:
                            samples.append({'instance': instance, 'first_action': _first_action(outcome)})
                            on_trajectory(case, trial, samples)
                    break
                if on_trajectory is not None:
                    samples.append({'instance': instance, 'first_action': _first_action(outcome)})
                instance = following
            if counts[case] == target:
                break
        if counts[case] < target:
            return False
    return True


def _with_progress(instance, counts, finished):
    if finished is None:
        status = 'awaiting_outcome'
    else:
        status = 'complete' if finished else 'exhausted'
    exhausted = next((i for i, target in enumerate(STUDY_TARGETS) if counts[i] < target), None) if finished is False else None
    report = {'status': status, 'complete': finished is True, 'counts': list(counts), 'exhausted_case': exhausted}
    return dict(instance, measurement_history=dict(instance['measurement_history'], study=report))


def generate_data(seed: int, profile: dict, *, outcome_for=None, trial_ids=None, on_trajectory=None) -> dict:
    """Return one MIQP. A unit nominal prefix starts the study, including with the default profile. Other prefixes select their standalone trial. Supplying outcome_for or preferred trial_ids selects the published study explicitly. Replay recorded outcomes first, then call outcome_for(instance) for each pending solve if supplied. Without a live outcome, return the pending instance. At termination return the last evaluated instance with its outcome status in measurement_history."""
    case = int(profile['disturbance_case'])
    unit_push = float(profile['minimum_push_scale']) == 1.
    study = (case == 0 and unit_push) or outcome_for is not None or trial_ids is not None or on_trajectory is not None
    counts = [0, 0, 0, 0]
    if study:
        if trial_ids is None:
            trial_ids = [[int(profile['trial_id'])] for case_index in range(3)]
        driver = _study_loop(seed, profile, trial_ids, counts, on_trajectory)
    else:
        driver = trajectory_instances(seed, dict(profile, applied_inputs=[], optimal_solutions=[]))
    instance = next(driver)
    recorded = iter(_recorded_outcomes(profile))
    end = object()
    while True:
        outcome = next(recorded, end)
        if outcome is end:
            if outcome_for is None:
                return _with_progress(instance, counts, None) if study else instance
            outcome = outcome_for(instance)
        try:
            instance = driver.send(outcome)
        except StopIteration as result:
            if next(recorded, end) is not end:
                raise ValueError('Recorded outcomes continue beyond the selected study or trajectory.')
            if study:
                return _with_progress(instance, counts, result.value)
            status = 'complete' if result.value else 'infeasible'
            return dict(instance, measurement_history=dict(instance['measurement_history'], trajectory_status=status))


def run_study(seed, profile, trial_ids, outcome_for):
    """Run from the published unit push and collect the 50 evaluated instances and first actions of every completed trial."""
    archive = [[], [], [], []]
    def collect(case, trial, samples):
        archive[case].append({'trial_id': trial, 'samples': samples})
    settings = dict(profile, minimum_push_scale=1., disturbance_case=0, trial_id=0, applied_inputs=[], optimal_solutions=[])
    last = generate_data(seed, settings, outcome_for=outcome_for, trial_ids=trial_ids, on_trajectory=collect)
    report = last['measurement_history']['study']
    return dict(report, trajectories=archive)


def study_instances(seed, profile, trial_ids):
    """Yield study instances for callers using send. Return counts on completion and report the exhausted case otherwise."""
    counts = [0, 0, 0, 0]
    complete = yield from _study_loop(seed, dict(profile, trial_id=0), trial_ids, counts, None)
    if not complete:
        case = next(i for i, target in enumerate(STUDY_TARGETS) if counts[i] < target)
        raise RuntimeError(f'Incomplete study. Case {case} completed {counts[case]} of {STUDY_TARGETS[case]} required trajectories.')
    return counts


def _terminal_constraints(model, data, last, K, C):
    H = np.array(data['state_abs_limits'])
    rows = np.vstack([np.eye(4), K, [1., -data['pole_length'], 0., 0.]])
    limits = [*data['state_abs_limits'], data['cart_force_limit'], data['wall_half_distance']]
    k = 0
    while True:
        for j, (row, limit) in enumerate(zip(rows, limits)):
            value = quicksum(float(row[i]) * last[i] for i in range(4))
            model.addCons(value <= limit, name=f'terminal_{k}_{2*j}')
            model.addCons(-value <= limit, name=f'terminal_{k}_{2*j+1}')
        rows = rows @ C
        if np.all(np.abs(rows) @ H < limits):
            return
        k = k + 1


def build_model(data: dict) -> Model:
    model = Model('cartpole')
    T, H = data['horizon'], data['state_abs_limits']
    F = data['cart_force_limit']
    bounds = _wall_bounds(data)
    x = [[model.addVar(name=f'x_{t}_{i}', vtype='C', lb=-H[i], ub=H[i]) for i in range(4)] for t in range(T + 1)]
    u = [model.addVar(name=f'u_{t}', vtype='C', lb=-F, ub=F) for t in range(T)]
    c = [[model.addVar(name=f'c_{t}_{w}', vtype='C', lb=0., ub=bounds[4]) for w in range(2)] for t in range(T)]
    a = [[model.addVar(name=f'a_{t}_{w}', vtype='B', lb=0., ub=1.) for w in range(2)] for t in range(T)]
    b = [[model.addVar(name=f'b_{t}_{w}', vtype='B', lb=0., ub=1.) for w in range(2)] for t in range(T)]
    for i in range(4):
        model.addCons(x[0][i] == data['current_state'][i], name=f'initial_{i}')
    for t in range(T):
        predicted = _successor(data, x[t], u[t], c[t])
        for i in range(4):
            model.addCons(x[t+1][i] == predicted[i], name=f'dynamics_{t}_{i}')
        for w in range(2):
            delta, candidate = _wall(data, x[t], w)
            for family, j, lhs, rhs in _wall_rows(delta, candidate, c[t][w], a[t][w], b[t][w], bounds):
                model.addCons(lhs <= rhs, name=f'{family}_{t}_{w}_{j}')
    P, K, C = _regulator(data)
    _terminal_constraints(model, data, x[T], K, C)
    weights = data['stage_state_weights']
    state_cost = quicksum(weights[i] * x[t][i] * x[t][i] for t in range(T) for i in range(4))
    input_cost = quicksum(data['stage_cart_force_weight'] * force * force for force in u)
    terminal_cost = quicksum(float(P[i, j]) * x[T][i] * x[T][j] for i in range(4) for j in range(4))
    set_nonlinear_objective(model, state_cost + input_cost + terminal_cost, 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    T = data['horizon']
    def wall_series(prefix, convert):
        return [[convert(values[f'{prefix}_{t}_{w}']) for w in range(2)] for t in range(T)]
    return {
        'state_trajectory': [[float(values[f'x_{t}_{i}']) for i in range(4)] for t in range(T + 1)],
        'cart_force': [float(values[f'u_{t}']) for t in range(T)],
        'contact_forces': wall_series('c', float),
        'penetration_indicators': wall_series('a', round),
        'force_sign_indicators': wall_series('b', round)
    }


def model_from_solution(data, solution) -> dict:
    T = data['horizon']
    values = {f'x_{t}_{i}': solution['state_trajectory'][t][i] for t in range(T + 1) for i in range(4)}
    for t in range(T):
        values[f'u_{t}'] = solution['cart_force'][t]
        for w in range(2):
            values[f'c_{t}_{w}'] = solution['contact_forces'][t][w]
            values[f'a_{t}_{w}'] = solution['penetration_indicators'][t][w]
            values[f'b_{t}_{w}'] = solution['force_sign_indicators'][t][w]
    return values
