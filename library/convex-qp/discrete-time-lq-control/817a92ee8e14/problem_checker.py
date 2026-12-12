import math
import random

import numpy as np


OBJECTIVE_SENSE = 'minimize'
_INITIAL_STATE = (15.0, 5.0)


def _is_array(value):
    return isinstance(value, (list, tuple)) or (isinstance(value, np.ndarray) and value.ndim > 0)


def _entries(value, size, name, errors):
    if not _is_array(value):
        errors.append(f'{name} must be an array with {size} entries.')
        return ()
    if len(value) != size:
        errors.append(f'{name} has {len(value)} entries and requires {size}.')
    return value


def _number(value, name, errors):
    if isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_)):
        try:
            number = float(value)
            if math.isfinite(number):
                return number
        except OverflowError:
            pass
    errors.append(f'{name} must be a finite real number.')
    return None


def _matches(actual, expected):
    tolerance = 1e-6 + 1e-6 * max(abs(actual), abs(expected))
    return math.isfinite(expected) and abs(actual - expected) <= tolerance


def check_solution(data, solution):
    n = data['horizon']
    step = 1.0 / n
    if not isinstance(solution, dict):
        return ['The solution must supply state and control arrays.']

    errors = []
    states = _entries(solution.get('state'), n, 'state', errors)
    controls = _entries(solution.get('control'), n - 1, 'control', errors)
    previous = (None, None)
    for t in range(n):
        current = [None, None]
        if t < len(states):
            row = _entries(states[t], 2, f'state[{t}]', errors)
            for i in range(min(2, len(row))):
                current[i] = _number(row[i], f'state[{t}][{i}]', errors)

        if t == 0:
            for i, fixed in enumerate(_INITIAL_STATE):
                if current[i] is not None and not _matches(current[i], fixed):
                    errors.append(f'state[0][{i}] must equal {fixed}.')
        else:
            control = None
            if t - 1 < len(controls):
                control = _number(controls[t - 1], f'control[{t - 1}]', errors)
            first, second = previous
            if first is not None and second is not None:
                if current[0] is not None and not _matches(current[0], first + step * second):
                    errors.append(f'Transition {t} violates the first state equation.')
                if control is not None and current[1] is not None:
                    expected = second - step * first + step * control
                    if not _matches(current[1], expected):
                        errors.append(f'Transition {t} violates the second state equation.')
        previous = current
    return errors


def solution_objective(data, solution):
    n = data['horizon']
    scale = 0.5 / n

    def terms():
        for t in range(n - 1):
            first, second = map(float, solution['state'][t + 1])
            control = float(solution['control'][t])
            yield (2.0 * scale * first) * first
            yield (scale * second) * second
            yield (6.0 * scale * control) * control

    try:
        return math.fsum(terms())
    except OverflowError:
        return math.inf


def random_solutions(data, seed, count):
    n = data['horizon']
    step = 1.0 / n
    rng = random.Random(seed)
    samples = []
    for _ in range(min(count, 1) if n == 1 else count):
        first, second = _INITIAL_STATE
        states = [[first, second]]
        controls = []
        for t in range(n - 1):
            control = rng.uniform(-20.0, 20.0)
            first, second = first + step * second, second - step * first + step * control
            states.append([first, second])
            controls.append(control)
        samples.append({'state': states, 'control': controls})
    return samples
