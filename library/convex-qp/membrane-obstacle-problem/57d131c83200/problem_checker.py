import math
import random


OBJECTIVE_SENSE = 'minimize'
CEILING = 2000.0


def _tolerance(a, b):
    return 1e-6 + 1e-6 * max(abs(a), abs(b))


def _finite_real(value):
    if isinstance(value, (bool, str, bytes)):
        return False
    try:
        return math.isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return False


def _obstacle_factors(data):
    px, py = data['px'], data['py']
    hx, hy = 1.0 / (px - 1), 1.0 / (py - 1)
    rows = [math.sin(data['obstacle_frequency_1'] * (r * hy)) for r in range(1, py - 1)]
    columns = [math.sin(data['obstacle_frequency_2'] * (c * hx)) for c in range(1, px - 1)]
    return rows, columns


def check_solution(data, solution):
    px, py = data['px'], data['py']
    grid = solution.get('deflection') if isinstance(solution, dict) else None
    if not isinstance(grid, (list, tuple)):
        return ['The solution must contain a deflection array.']
    issues = []
    if len(grid) != py:
        issues.append(f'Deflection has {len(grid)} rows and requires {py}.')
    row_sines, column_sines = _obstacle_factors(data)
    for r, row in enumerate(grid[:py]):
        if not isinstance(row, (list, tuple)):
            issues.append(f'Deflection row {r + 1} must contain {px} heights.')
            continue
        if len(row) != px:
            issues.append(f'Deflection row {r + 1} has {len(row)} heights and requires {px}.')
        for c, value in enumerate(row[:px]):
            node = f'Deflection[{r + 1},{c + 1}]'
            if not _finite_real(value):
                issues.append(f'{node} must be a finite real height.')
                continue
            value = float(value)
            if r in (0, py - 1) or c in (0, px - 1):
                if abs(value) > _tolerance(value, 0.0):
                    issues.append(f'{node} must equal zero on the boundary.')
                continue
            lower = row_sines[r - 1] * column_sines[c - 1]
            if lower - value > _tolerance(value, lower):
                issues.append(f'{node} is below its obstacle height {lower}.')
            if value - CEILING > _tolerance(value, CEILING):
                issues.append(f'{node} exceeds the ceiling of {CEILING}.')
    return issues


def solution_objective(data, solution):
    px, py = data['px'], data['py']
    hx, hy = 1.0 / (px - 1), 1.0 / (py - 1)
    row_weight = hy / (4.0 * hx)
    column_weight = hx / (4.0 * hy)
    load = data['force_constant'] * hx * hy
    grid = solution['deflection']

    def contributions():
        for r in range(1, py - 1):
            for c in range(1, px - 1):
                v = float(grid[r][c])
                row_energy = (grid[r - 1][c] - v) ** 2 + (grid[r + 1][c] - v) ** 2
                column_energy = (grid[r][c - 1] - v) ** 2 + (grid[r][c + 1] - v) ** 2
                yield row_weight * row_energy + column_weight * column_energy - load * v

    return math.fsum(contributions())


def random_solutions(data, seed, count):
    px, py = data['px'], data['py']
    rng = random.Random(seed)
    row_sines, column_sines = _obstacle_factors(data)
    if px == 2 or py == 2:
        count = min(count, 1)
    solutions = []
    for _ in range(count):
        grid = [[0.0] * px for _ in range(py)]
        for r, row_sine in enumerate(row_sines, start=1):
            for c, column_sine in enumerate(column_sines, start=1):
                grid[r][c] = rng.uniform(row_sine * column_sine, CEILING)
        solutions.append({'deflection': grid})
    return solutions


def check_objects(data):
    px, py = data.get('px'), data.get('py')
    if any(type(size) is not int or size < 2 for size in (px, py)):
        return ['Grid nodes require integer dimensions px and py of at least two to define unit-square cells.']
    grid = data.get('grid_nodes')
    if not isinstance(grid, (list, tuple)):
        return ['The grid_nodes array is missing or malformed, so its cell corners cannot be checked.']
    issues = []
    if len(grid) != py:
        issues.append(f'Grid_nodes has {len(grid)} rows and requires {py}.')
    for r in range(max(py, len(grid))):
        row = grid[r] if r < len(grid) else ()
        if not isinstance(row, (list, tuple)):
            issues.append(f'Grid node row {r + 1} must be an array of coordinate pairs.')
            row = ()
        expected_width = px if r < py else 0
        for c in range(max(expected_width, len(row))):
            node = f'Grid node [{r + 1},{c + 1}]'
            if r >= py or c >= px:
                issues.append(f'{node} is outside the declared {py} by {px} grid.')
                continue
            if c >= len(row):
                issues.append(f'{node} is missing from the grid.')
                continue
            pair = row[c]
            if not isinstance(pair, (list, tuple)) or len(pair) != 2 or not all(_finite_real(x) for x in pair):
                issues.append(f'{node} requires two finite real corner coordinates.')
                continue
            expected = (r / (py - 1), c / (px - 1))
            if any(abs(actual - target) > _tolerance(actual, target) for actual, target in zip(pair, expected)):
                issues.append(f'{node} must occupy the unit-square cell corner {expected}.')
    return issues
