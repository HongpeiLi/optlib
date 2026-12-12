import math
import random

OBJECTIVE_SENSE = 'minimize'


def _sequence(value):
    return isinstance(value, (list, tuple))


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _close(a, b):
    return abs(a - b) <= 1e-6 + 1e-6 * max(abs(a), abs(b))


def _fits(used, limit):
    return used <= limit or _close(used, limit)


def _at(seq, index):
    if _sequence(seq) and 0 <= index < len(seq):
        return seq[index]
    return None


def _length_is(seq, size):
    return _sequence(seq) and len(seq) == size


def _choice(value, cell):
    if _number(value) and _sequence(cell):
        k = round(value)
        if 0 <= k < len(cell) and _close(value, k):
            return k
    return None


def _rectangle(rect):
    return _length_is(rect, 2) and all(_number(x) and x >= 0 for x in rect)


def _wrap_exists(words, width, height):
    if width != int(width) or height != int(height) or not 1 <= height <= len(words):
        return False
    width, height = int(width), int(height)
    lengths = [len(word) for word in words]
    if max(lengths) > width or sum(lengths) + len(words) - 1 < width:
        return False
    # Bit k denotes a partition into k lines. Track whether a line attains width.
    n = len(words)
    under = [0] * (n + 1)
    attained = [0] * (n + 1)
    under[0] = 1
    mask = (1 << (height + 1)) - 1
    for end in range(1, n + 1):
        occupied = 0
        for start in range(end - 1, -1, -1):
            occupied += lengths[start] + int(start < end - 1)
            if occupied > width:
                break
            if occupied == width:
                attained[end] |= ((under[start] | attained[start]) << 1) & mask
            else:
                under[end] |= (under[start] << 1) & mask
                attained[end] |= (attained[start] << 1) & mask
    return bool(attained[n] & (1 << height))


def check_objects(data):
    errors = []
    grid = data.get('cell_configurations')
    texts = data.get('cell_texts')
    rows, cols = data['num_rows'], data['num_columns']
    if not _sequence(grid):
        return ['The cell configuration grid is missing or malformed.']
    if len(grid) < rows:
        errors.append('The cell configuration grid is missing declared rows.')
    for i, row in enumerate(grid):
        if not _sequence(row):
            errors.append(f'Configuration row {i} is malformed.')
            continue
        if i < rows and len(row) < cols:
            errors.append(f'Configuration row {i} is missing declared cells.')
        for j, cell in enumerate(row):
            if not _sequence(cell):
                errors.append(f'The configuration list for cell ({i}, {j}) is malformed.')
                continue
            words = _at(_at(texts, i), j)
            usable = _sequence(words) and bool(words) and all(isinstance(w, str) and w and not any(ch.isspace() for ch in w) for w in words)
            for k, rect in enumerate(cell):
                name = f'Configuration ({i}, {j}, {k})'
                if i >= rows or j >= cols:
                    errors.append(f'{name} has no corresponding declared cell.')
                elif not usable:
                    errors.append(f'{name} lacks the ordered words needed to verify its line breaking.')
                elif not _rectangle(rect):
                    errors.append(f'{name} lacks a valid width and height.')
                elif not _wrap_exists(words, rect[0], rect[1]):
                    errors.append(f'{name} has no line breaking of its own text with the recorded longest line and line count.')
    return errors


def check_solution(data, solution):
    if not isinstance(solution, dict):
        return ['The solution must provide the selection grid, column widths, and row heights.']
    errors = []
    rows, cols = data['num_rows'], data['num_columns']
    grid = data['cell_configurations']
    selected = solution.get('selected_configuration')
    widths = solution.get('column_widths')
    heights = solution.get('row_heights')
    if not _length_is(selected, rows):
        errors.append(f'The selection grid must contain exactly {rows} rows.')
    if not _length_is(widths, cols):
        errors.append(f'There must be exactly {cols} column widths.')
    if not _length_is(heights, rows):
        errors.append(f'There must be exactly {rows} row heights.')
    col_max = [0] * cols
    row_max = [0] * rows
    col_complete = [True] * cols
    row_complete = [True] * rows
    for i in range(rows):
        choices = _at(selected, i)
        if not _length_is(choices, cols):
            errors.append(f'Selection row {i} must contain exactly {cols} cell choices.')
        for j in range(cols):
            cell = _at(_at(grid, i), j)
            k = _choice(_at(choices, j), cell)
            if k is None or not _rectangle(cell[k]):
                errors.append(f'Cell ({i}, {j}) must select one available configuration with defined dimensions.')
                row_complete[i] = col_complete[j] = False
                continue
            w, h = cell[k]
            col_max[j] = max(col_max[j], w)
            row_max[i] = max(row_max[i], h)
    for label, values, maxima, complete in [('Column width', widths, col_max, col_complete), ('Row height', heights, row_max, row_complete)]:
        for idx, largest in enumerate(maxima):
            value = _at(values, idx)
            if not _number(value) or not _fits(0, value):
                errors.append(f'{label} {idx} must be finite and nonnegative.')
            elif not _fits(largest, value) or (complete[idx] and not _close(value, largest)):
                errors.append(f'{label} {idx} is inconsistent with the maximum selected dimension.')
    page = data['page_width']
    reported_over = _length_is(widths, cols) and all(_number(w) for w in widths) and not _fits(math.fsum(widths), page)
    if reported_over or not _fits(math.fsum(col_max), page):
        errors.append('The sum of column widths exceeds the page width.')
    return errors


def solution_objective(data, solution):
    total = 0.0
    for i in range(data['num_rows']):
        tallest = 0
        for j in range(data['num_columns']):
            cell = data['cell_configurations'][i][j]
            k = _choice(solution['selected_configuration'][i][j], cell)
            if k is None:
                raise ValueError(f'Cell ({i}, {j}) has no valid selected configuration.')
            tallest = max(tallest, cell[k][1])
        total += tallest
    return float(total)


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    rows, cols = data['num_rows'], data['num_columns']
    grid, page = data['cell_configurations'], data['page_width']
    cells = [(i, j) for i in range(rows) for j in range(cols)]
    if any(not grid[i][j] for i, j in cells):
        return []
    floors = [max(min(w for w, h in grid[i][j]) for i in range(rows)) for j in range(cols)]
    minimum = sum(floors)
    if not _fits(minimum, page):
        return []
    results, seen = [], set()
    picks = [[0] * cols for _ in range(rows)]

    def record():
        key = tuple(tuple(row) for row in picks)
        if key in seen:
            return
        widths = [max(grid[i][j][picks[i][j]][0] for i in range(rows)) for j in range(cols)]
        heights = [max(grid[i][j][picks[i][j]][1] for j in range(cols)) for i in range(rows)]
        candidate = {'selected_configuration': [row[:] for row in picks], 'column_widths': widths, 'row_heights': heights}
        if not check_solution(data, candidate):
            seen.add(key)
            results.append(candidate)

    # Reserve the narrowest feasible width for every column before spending slack.
    misses = 0
    while len(results) < count and misses < 8:
        rng.shuffle(cells)
        widths, total = floors[:], minimum
        for i, j in cells:
            cell = grid[i][j]
            options = [k for k, (w, h) in enumerate(cell) if _fits(total + max(0, w - widths[j]), page)]
            k = rng.choice(options)
            picks[i][j] = k
            new_width = max(widths[j], cell[k][0])
            total += new_width - widths[j]
            widths[j] = new_width
        before = len(results)
        record()
        misses = misses + 1 if before == len(results) else 0
    if len(results) == count:
        return results

    # Enumerate remaining choices when repeated random draws find the same layouts.
    # The reserved widths make every accepted prefix extendible to a full layout.
    rng.shuffle(cells)
    orders = []
    for i, j in cells:
        order = list(range(len(grid[i][j])))
        rng.shuffle(order)
        orders.append(order)
    widths = floors[:]
    total = minimum
    depth = 0
    next_option = [0] * len(cells)
    previous = [None] * len(cells)
    while depth >= 0 and len(results) < count:
        if depth == len(cells):
            record()
        elif next_option[depth] < len(orders[depth]):
            i, j = cells[depth]
            k = orders[depth][next_option[depth]]
            next_option[depth] += 1
            new_width = max(widths[j], grid[i][j][k][0])
            new_total = total + (new_width - widths[j])
            if _fits(new_total, page):
                previous[depth] = widths[j], total
                widths[j], total = new_width, new_total
                picks[i][j] = k
                depth += 1
            continue
        else:
            next_option[depth] = 0
        depth -= 1
        if depth >= 0:
            j = cells[depth][1]
            widths[j], total = previous[depth]
    return results
