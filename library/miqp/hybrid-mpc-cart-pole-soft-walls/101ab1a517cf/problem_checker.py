import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'


def _le(left, right):
    return np.isfinite(left) & np.isfinite(right) & (left - right <= 1e-6 + 1e-6 * np.maximum(np.abs(left), np.abs(right)))


def _equal(left, right):
    return _le(left, right) & _le(right, left)


def _plant(data):
    mc = data['cart_mass']
    mp = data['pole_mass']
    g = data['gravity']
    length = data['pole_length']
    h = data['sample_period']
    A = np.eye(4)
    A[0, 2] = A[1, 3] = h
    A[2, 1] = h * mp * g / mc
    A[3, 1] = h * (mc + mp) * g / (mc * length)
    B = np.array([0., 0., h / mc, h / (mc * length)])
    return A, B, h / (mp * length)


def _regulator(data, A, B):
    Q = np.diag(np.asarray(data['stage_state_weights'], dtype=float))
    R = float(data['stage_cart_force_weight'])
    P = Q.copy()
    for _ in range(10000):
        gain = (B @ P @ A) / (R + B @ P @ B)
        closed = A - np.outer(B, gain)
        updated = Q + R * np.outer(gain, gain) + closed.T @ P @ closed
        updated = (updated + updated.T) * 0.5
        if np.max(np.abs(updated - P)) <= 2e-14 * np.max(np.abs(P)):
            return P, gain, closed
        P = updated
    raise ArithmeticError('The discrete Riccati iteration did not converge.')


def _prepare(data):
    A, B, contact_gain = _plant(data)
    P, gain, closed = _regulator(data, A, B)
    length = data['pole_length']
    limits = np.asarray(data['state_abs_limits'], dtype=float)
    d = data['wall_half_distance']
    rows = np.vstack((np.eye(4), gain, [1., -length, 0., 0.]))
    bounds = np.r_[limits, data['cart_force_limit'], d]
    # For x.T P x <= level, the squared maximum of |row @ x| is
    # level * row @ inv(P) @ row.T. Verify that the energy decreases.
    decrease = P - closed.T @ P @ closed
    np.linalg.cholesky((decrease + decrease.T) * 0.5)
    dual_norm_sq = np.sum(rows * np.linalg.solve(P, rows.T).T, axis=1)
    level = float(np.min(bounds ** 2 / dual_norm_sq)) * (1. - 1e-12)
    return A, B, contact_gain, P, gain, closed, level


def _terminal_error(data, state, model):
    _, _, _, P, gain, closed, level = model
    limits = np.asarray(data['state_abs_limits'])
    step = 0
    while True:
        bad = np.flatnonzero(~_le(np.abs(state), limits))
        if bad.size:
            return f'Terminal feedback step {step} violates state bound {bad[0]}.'
        if not _le(abs(gain @ state), data['cart_force_limit']):
            return f'Terminal feedback step {step} exceeds the cart-force limit.'
        tip = state[0] - data['pole_length'] * state[1]
        if not _le(abs(tip) - data['wall_half_distance'], 0.):
            return f'Terminal feedback step {step} penetrates a wall.'
        if state @ P @ state <= level:
            return None
        state = closed @ state
        step += 1


def _wall_values(data, states):
    length = data['pole_length']
    tip = states[..., 0] - length * states[..., 1]
    velocity = states[..., 2] - length * states[..., 3]
    penetration = np.stack((-tip, tip), axis=-1) - data['wall_half_distance']
    rate = np.stack((-velocity, velocity), axis=-1)
    return penetration, data['wall_stiffness'] * penetration + data['wall_damping'] * rate


def _read_arrays(data, solution):
    T = data['horizon']
    shapes = {'state_trajectory': (T + 1, 4), 'cart_force': (T,), 'contact_forces': (T, 2), 'penetration_indicators': (T, 2), 'force_sign_indicators': (T, 2)}
    arrays = {}
    errors = []
    for name, shape in shapes.items():
        try:
            value = np.asarray(solution[name])
            if value.shape != shape or value.dtype.kind not in 'biuf':
                raise ValueError
            value = value.astype(float, copy=False)
            if not np.all(np.isfinite(value)):
                raise ValueError
            arrays[name] = value
        except (KeyError, IndexError, ValueError, TypeError, OverflowError):
            errors.append(f'{name} must be a finite real array of shape {shape}.')
    return arrays, errors


def _report(errors, valid, message):
    for index in np.argwhere(~valid):
        location = ', '.join(str(int(i)) for i in index)
        errors.append(f'{message} at index ({location}).')


def _check(data, arrays, model):
    errors = []
    A, B, contact_gain = model[:3]
    x = arrays['state_trajectory']
    u = arrays['cart_force']
    contact = arrays['contact_forces']
    limits = np.asarray(data['state_abs_limits'], dtype=float)
    _report(errors, _equal(x[0], np.asarray(data['current_state'])), 'Incorrect initial state')
    _report(errors, _le(np.abs(x[:-1]), limits), 'State bound exceeded')
    _report(errors, _le(np.abs(u), data['cart_force_limit']), 'Cart-force bound exceeded')
    predicted = x[:-1] @ A.T + u[:, None] * B
    predicted[:, 3] += contact_gain * (contact[:, 1] - contact[:, 0])
    _report(errors, _equal(x[1:], predicted), 'Incorrect Euler successor for stage and component')

    indicators = []
    for name in ('penetration_indicators', 'force_sign_indicators'):
        raw = arrays[name]
        zero, one = _equal(raw, 0.), _equal(raw, 1.)
        _report(errors, zero | one, f'Nonbinary value in {name}')
        indicators.append(np.where(zero, 0., np.where(one, 1., raw)))
    a, b = indicators
    delta, candidate = _wall_values(data, x[:-1])
    length = data['pole_length']
    extent = limits[0] + length * limits[1]
    delta_min = -extent - data['wall_half_distance']
    delta_max = extent - data['wall_half_distance']
    damping_max = data['wall_damping'] * (limits[2] + length * limits[3])
    lower = data['wall_stiffness'] * delta_min - damping_max
    upper = data['wall_stiffness'] * delta_max + damping_max
    _report(errors, _le(delta_min * (1. - a), delta), 'Penetration below indicator lower bound')
    _report(errors, _le(delta, delta_max * a), 'Penetration above indicator upper bound')
    _report(errors, _le(lower * (1. - b), candidate), 'Candidate force below indicator lower bound')
    _report(errors, _le(candidate, upper * b), 'Candidate force above indicator upper bound')
    _report(errors, _le(0., contact), 'Negative contact force')
    _report(errors, _le(contact, upper * a), 'Contact force exceeds penetration activation bound')
    _report(errors, _le(contact, upper * b), 'Contact force exceeds force-sign activation bound')
    residual = contact - candidate
    # When a residual bound is zero, compare the forces directly so their
    # relative tolerance is measured in the original force units.
    lower_ok = np.where(a == 1., _le(candidate, contact), _le(damping_max * (a - 1.), residual))
    upper_ok = np.where(b == 1., _le(contact, candidate), _le(residual, lower * (b - 1.)))
    _report(errors, lower_ok, 'Contact residual below constitutive lower bound')
    _report(errors, upper_ok, 'Contact residual above constitutive upper bound')
    terminal_error = _terminal_error(data, x[-1], model)
    if terminal_error is not None:
        errors.append(terminal_error)
    return errors


def check_solution(data, solution):
    arrays, errors = _read_arrays(data, solution)
    if errors:
        return errors
    return _check(data, arrays, _prepare(data))


def solution_objective(data, solution):
    x = np.asarray(solution['state_trajectory'], dtype=float)
    u = np.asarray(solution['cart_force'], dtype=float)
    A, B, _ = _plant(data)
    P, _, _ = _regulator(data, A, B)
    state_cost = np.sum(x[:-1] ** 2 * np.asarray(data['stage_state_weights']))
    return float(state_cost + data['stage_cart_force_weight'] * (u @ u) + x[-1] @ P @ x[-1])


def _contact_step(data, model, state, force, rng=None):
    delta, candidate = _wall_values(data, state)
    a = (delta >= 0.).astype(int)
    b = (candidate >= 0.).astype(int)
    if rng is not None:
        for w in range(2):
            if delta[w] == 0.:
                a[w] = rng.randrange(2)
            if candidate[w] == 0.:
                b[w] = rng.randrange(2)
    contact = np.where((a == 1) & (b == 1), candidate, 0.)
    A, B, contact_gain = model[:3]
    successor = A @ state + B * force
    successor[3] += contact_gain * (contact[1] - contact[0])
    return successor, contact, a, b


def _push_reference(data, model):
    measured = np.asarray(data['current_state'], dtype=float)
    speed = min(2. * data['wall_half_distance'], data['state_abs_limits'][2])
    if np.all(measured[[0, 1, 3]] == 0.):
        speed = measured[2]
    states = [np.array([0., 0., speed, 0.])]
    forces = [-0.96 * speed] * 9 + [-0.275 * speed] * 11
    for force in forces:
        successor, _, _, _ = _contact_step(data, model, states[-1], force)
        states.append(successor)
    distance = (np.asarray(states) - measured) / np.asarray(data['state_abs_limits'])
    phase = int(np.argmin(np.sum(distance ** 2, axis=1)))
    return states, forces, phase


def _rollout(data, model, policy, rng):
    T = data['horizon']
    x = np.empty((T + 1, 4))
    u = np.empty(T)
    contact = np.empty((T, 2))
    a = np.empty((T, 2), dtype=int)
    b = np.empty_like(a)
    x[0] = data['current_state']
    limit = data['cart_force_limit']
    for t in range(T):
        if not np.all(_le(np.abs(x[t]), np.asarray(data['state_abs_limits']))):
            return None
        u[t] = max(-limit, min(limit, policy(t, x[t])))
        x[t + 1], contact[t], a[t], b[t] = _contact_step(data, model, x[t], u[t], rng)
    return {'state_trajectory': x, 'cart_force': u, 'contact_forces': contact, 'penetration_indicators': a, 'force_sign_indicators': b}


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    model = _prepare(data)
    gain = model[4]
    reference, feedforward, phase = _push_reference(data, model)
    T = data['horizon']
    limit = data['cart_force_limit']
    accepted, seen = [], set()
    misses = 0
    attempt = 0
    while len(accepted) < count and misses < 128:
        attempt += 1
        if accepted:
            parent = rng.choice(accepted)
            pivot = rng.randrange(T)
            scale = limit * 10. ** rng.uniform(-5., -0.15)
            kick = rng.uniform(-scale, scale)
            def policy(t, state):
                correction = gain @ (state - parent['state_trajectory'][t])
                return parent['cart_force'][t] - correction + (kick if t == pivot else 0.)
        else:
            start = phase if attempt <= 4 else max(0, min(20, phase + rng.randint(-3, 3)))
            use_push = attempt % 4 in (1, 2) or (attempt > 4 and rng.random() < 0.5)
            tracking = 1. if attempt <= 4 else rng.uniform(0., 1.1)
            noise = 0. if attempt in (2, 4) else limit * 10. ** rng.uniform(-5., -0.3)
            def policy(t, state):
                j = t + start
                if use_push and j < len(feedforward):
                    force = feedforward[j] - tracking * (gain @ (state - reference[j]))
                else:
                    force = -(gain @ state)
                return force + rng.uniform(-noise, noise)
        candidate = _rollout(data, model, policy, rng)
        misses += 1
        if candidate is None or _check(data, candidate, model):
            continue
        signature = tuple(candidate[key].tobytes() for key in ('cart_force', 'penetration_indicators', 'force_sign_indicators'))
        if signature not in seen:
            seen.add(signature)
            accepted.append(candidate)
            misses = 0
    return [{name: values.tolist() for name, values in item.items()} for item in accepted]
