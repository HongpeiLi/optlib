import math
import random
import numpy as np

OBJECTIVE_SENSE = 'minimize'


def _sequence(value):
    return isinstance(value, (list, tuple)) or (isinstance(value, np.ndarray) and value.ndim > 0)


def _integer(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_))


def _number(value):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
        return None
    try:
        value = float(value)
    except (ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def _close(a, b):
    return math.isfinite(a) and abs(a - b) <= 1e-6 + 1e-6 * max(abs(a), abs(b))


def _reference(data):
    sizes = tuple(data.get(key) for key in ('nx', 'ny', 'nz'))
    if not all(_integer(n) and n > 0 for n in sizes):
        raise ValueError('The three grid dimensions must be positive integers.')
    nx, ny, nz = sizes = tuple(map(int, sizes))
    nodes = [(i, j, k) for k in range(1, nz + 1) for j in range(1, ny + 1) for i in range(1, nx + 1)]
    strides = (1, nx, nx * ny)
    columns = {}
    for row, point in enumerate(nodes):
        high_faces = sum(p == n for p, n in zip(point, sizes))
        for axis, direction in enumerate('XYZ'):
            if high_faces <= 1 and point[axis] < sizes[axis]:
                columns[(direction, *point)] = (row, row + strides[axis], high_faces)
        for normal, n in enumerate(sizes):
            for face, outside in ((1, 0), (n, n + 1)):
                if point[normal] != face:
                    continue
                exterior = list(point)
                exterior[normal] = outside
                for axis, direction in enumerate('XYZ'):
                    if axis != normal:
                        columns[(direction, *exterior)] = (row, None, 0)
    return nodes, columns


def _column_key(record):
    if not _sequence(record) or len(record) != 4:
        return None
    direction = record[0]
    if not isinstance(direction, str) or direction not in ('X', 'Y', 'Z'):
        return None
    if not all(_integer(x) for x in record[1:]):
        return None
    return (direction, *map(int, record[1:]))


def _identify_columns(data, reference):
    records = data.get('grid_columns')
    if not _sequence(records):
        return [], ['The grid column identifiers are missing.']
    keys = []
    seen = set()
    errors = []
    for c, record in enumerate(records):
        key = _column_key(record)
        keys.append(key)
        if key not in reference:
            errors.append(f'Grid column {c} has an invalid directional identifier {record!r}.')
        elif key in seen:
            errors.append(f'Grid column {c} duplicates directional column {key}.')
        seen.add(key)
    for key in reference:
        if key not in seen:
            errors.append(f'Directional column {key} is missing.')
    return keys, errors


def _entries(data, name):
    value = data.get(name)
    return value if _sequence(value) else ()


def check_objects(data):
    records = _entries(data, 'grid_nodes')
    try:
        nodes, reference = _reference(data)
    except ValueError as exc:
        return ([str(exc)] + [f'Grid node {r} cannot be located without valid dimensions.' for r in range(len(records))]
                + [f'Grid column {c} cannot be located without valid dimensions.' for c in range(len(_entries(data, 'grid_columns')))])
    keys, errors = _identify_columns(data, reference)
    rows = _entries(data, 'balance_coefficients')
    rhs = _entries(data, 'balance_rhs')
    located = set()
    for r, point in enumerate(nodes):
        record = records[r] if r < len(records) else None
        if _sequence(record) and len(record) == 3 and all(_integer(x) for x in record) and tuple(record) == point:
            located.add(r)
        else:
            errors.append(f'Grid node {point} must occupy row {r}, which contains {record!r}.')
        if r >= len(rows) or not _sequence(rows[r]) or r >= len(rhs):
            errors.append(f'Grid node {point} lacks its equality row or right-hand side.')
        else:
            target = _number(rhs[r])
            if target is None or not _close(target, 1.0):
                errors.append(f'Grid node {point} must have an equality row with right-hand side 1.')
    for r in range(len(nodes), max(len(records), len(rows), len(rhs))):
        errors.append(f'Row index {r} has no corresponding grid node in the specified dimensions.')

    actual = [[] for _ in keys]
    for r, entries in enumerate(rows):
        if not _sequence(entries):
            continue
        for entry in entries:
            if not _sequence(entry) or not len(entry) or not _integer(entry[0]) or not 0 <= entry[0] < len(keys):
                errors.append(f'Balance row {r} has an incidence without a valid column index: {entry!r}.')
                continue
            coefficient = _number(entry[1]) if len(entry) == 2 else None
            actual[int(entry[0])].append((r, coefficient))
    for c, key in enumerate(keys):
        if key not in reference:
            continue
        start, end, _ = reference[key]
        expected = [(start, 1.0)] if end is None else [(start, 1.0), (end, -1.0)]
        valid = len(actual[c]) == len(expected) and all(
            row == expected_row and row in located and value is not None and _close(value, sign)
            for (row, value), (expected_row, sign) in zip(actual[c], expected)
        )
        if not valid:
            if end is None:
                errors.append(f'Exterior column {c} {key} requires a single +1 incidence at face node {nodes[start]}.')
            else:
                errors.append(f'Two-node column {c} {key} requires +1 at {nodes[start]} and -1 at {nodes[end]} only.')
    return errors


def _vector(solution, length):
    values = solution.get('directional_values') if isinstance(solution, dict) else None
    if not _sequence(values) or len(values) != length:
        raise ValueError(f'directional_values must contain one value for each of the {length} columns.')
    return [_number(value) for value in values]


def check_solution(data, solution):
    try:
        nodes, reference = _reference(data)
        keys, errors = _identify_columns(data, reference)
        if errors:
            return errors
        values = _vector(solution, len(keys))
    except ValueError as exc:
        return [str(exc)]
    terms = [[] for _ in nodes]
    undefined = set()
    for c, (key, value) in enumerate(zip(keys, values)):
        start, end, lower = reference[key]
        if value is None:
            errors.append(f'Directional column {c} {key} requires a finite real value.')
            undefined.add(start)
            if end is not None:
                undefined.add(end)
            continue
        if value < lower and not _close(value, lower):
            errors.append(f'Directional column {c} {key} has value {value} below its lower bound {lower}.')
        terms[start].append(value)
        if end is not None:
            terms[end].append(-value)
    for r, contributions in enumerate(terms):
        if r in undefined:
            continue
        try:
            balance = math.fsum(contributions)
        except OverflowError:
            balance = math.inf
        if not _close(balance, 1.0):
            errors.append(f'Grid node {nodes[r]} has signed balance {balance}, expected 1.')
    return errors


def solution_objective(data, solution):
    _, reference = _reference(data)
    keys, errors = _identify_columns(data, reference)
    if errors:
        raise ValueError(errors[0])
    values = _vector(solution, len(keys))
    if any(value is None for value in values):
        raise ValueError('The objective requires a finite directional vector.')
    deviations = (value - 1.0 for key, value in zip(keys, values) if reference[key][1] is not None)
    try:
        return math.fsum(0.5 * delta * delta for delta in deviations)
    except OverflowError:
        return math.inf


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    nodes, reference = _reference(data)
    keys, errors = _identify_columns(data, reference)
    if errors:
        raise ValueError(errors[0])
    geometry = [reference[key] for key in keys]
    outgoing = [[] for _ in nodes]
    incoming = [[] for _ in nodes]
    remaining = [1.0] * len(nodes)
    base = []
    for c, (start, end, lower) in enumerate(geometry):
        base.append(float(lower))
        outgoing[start].append(c)
        remaining[start] -= lower
        if end is not None:
            incoming[end].append(c)
            remaining[end] += lower

    # Two mandatory tangential outflows can create a deficit at the low-low corner
    # of a high face. Only the inward normal grid edge can supply that corner.
    for r in reversed(range(len(nodes))):
        if remaining[r] < 0.0:
            if not incoming[r]:
                return []
            c = incoming[r][0]
            deficit = -remaining[r]
            base[c] += deficit
            remaining[geometry[c][0]] -= deficit
            remaining[r] = 0.0

    rng = random.Random(seed)
    solutions = []
    for _ in range(count):
        values = base.copy()
        supply = remaining.copy()
        for r, choices in enumerate(outgoing):
            total = supply[r]
            if total == 0.0:
                continue
            # Uniformly split the available balance among grid and exterior columns.
            cuts = sorted(rng.random() for _ in range(len(choices) - 1))
            cuts.append(1.0)
            previous = 0.0
            for c, cut in zip(choices, cuts):
                amount = total * (cut - previous)
                previous = cut
                values[c] += amount
                end = geometry[c][1]
                if end is not None:
                    supply[end] += amount
        solutions.append({'directional_values': values})
    return solutions
