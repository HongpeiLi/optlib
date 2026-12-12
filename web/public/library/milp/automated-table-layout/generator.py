import math
import random
import pyscipopt


parameter_schema = {
    'num_rows': {'type': 'integer', 'minimum': 1, 'maximum': 64, 'default': 8},
    'num_columns': {'type': 'integer', 'minimum': 1, 'maximum': 64, 'default': 8},
    'configurations_per_cell': {'type': 'integer', 'minimum': 3, 'maximum': 7, 'default': 5},
    'page_fraction': {'type': 'number', 'minimum': 0.12, 'maximum': 0.65, 'default': 0.26}
}

DATA_FIELDS = {
    'num_rows': 'Positive number of table rows.',
    'num_columns': 'Positive number of table columns.',
    'cell_texts': 'cell_texts[i][j] lists the words of row i, column j in reading order.',
    'cell_configurations': 'cell_configurations[i][j][k] is [longest occupied line in character advances, height in unit lines] for local wrap k of row i, column j. All indices start at zero.',
    'page_width': 'Horizontal space available to the whole table, in character advances.'
}

SOLUTION_FIELDS = {
    'selected_configuration': 'selected_configuration[i][j] is the zero-based index of the chosen wrap in row i, column j.',
    'column_widths': 'column_widths[j] is the widest selected rectangle in column j, in character advances.',
    'row_heights': 'row_heights[i] is the tallest selected rectangle in row i, in unit lines.'
}

VOCABULARIES = [
    ['oak', 'iron', 'glass', 'copper', 'granite', 'concrete', 'wool', 'ceramic'],
    ['cut', 'cast', 'drill', 'polish', 'inspect', 'assemble', 'weave', 'shape'],
    ['bay', 'port', 'ridge', 'valley', 'station', 'harbour', 'village', 'junction'],
    ['pen', 'book', 'atlas', 'ledger', 'journal', 'notebook', 'paper', 'folder']
]


def _configurations(words, count, rng):
    lengths = [len(word) for word in words]
    full_width = sum(lengths) + len(words) - 1
    groups = [[] for h in range(7)]
    seen = set()
    for limit in range(max(lengths), full_width + 1):
        used = lengths[0]
        widest = 0
        lines = 1
        for length in lengths[1:]:
            if used + 1 + length <= limit:
                used = used + 1 + length
            else:
                widest = max(widest, used)
                used = length
                lines = lines + 1
        width = max(widest, used)
        # Wrapping at the occupied width reproduces all breaks, so width identifies the rectangle.
        if lines <= 6 and width not in seen:
            seen.add(width)
            groups[lines].append([width, lines])
    narrow = min(rect for group in groups for rect in group)
    selected = [narrow, [full_width, 1]]
    represented = [0] * 7
    for rect in selected:
        groups[rect[1]].remove(rect)
        represented[rect[1]] += 1
    while len(selected) < count:
        available = [h for h in range(1, 7) if groups[h]]
        least = min(represented[h] for h in available)
        h = rng.choice([h for h in available if represented[h] == least])
        selected.append(groups[h].pop(rng.randrange(len(groups[h]))))
        represented[h] += 1
    return sorted(selected)


def _column_bounds(grid, j):
    low = max(min(w for w, h in row[j]) for row in grid)
    high = max(max(w for w, h in row[j]) for row in grid)
    return low, high


def _levels(row):
    floor = max(min(h for w, h in cell) for cell in row)
    return sorted({h for cell in row for w, h in cell if h >= floor})


def _layout(grid, selected):
    rectangles = [[cell[selected[i][j]] for j, cell in enumerate(row)] for i, row in enumerate(grid)]
    widths = [max(row[j][0] for row in rectangles) for j in range(len(grid[0]))]
    heights = [max(h for w, h in row) for row in rectangles]
    return {'selected_configuration': selected, 'column_widths': widths, 'row_heights': heights}


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    rows = int(profile['num_rows'])
    columns = int(profile['num_columns'])
    count = int(profile['configurations_per_cell'])
    fraction = float(profile['page_fraction'])
    texts = []
    grid = []
    for i in range(rows):
        text_row = []
        config_row = []
        for j in range(columns):
            vocabulary = VOCABULARIES[j % len(VOCABULARIES)]
            words = [rng.choice(vocabulary) for p in range(rng.randint(24, 40))]
            text_row.append(words)
            config_row.append(_configurations(words, count, rng))
        texts.append(text_row)
        grid.append(config_row)
    planted = _layout(grid, [[0] * columns for i in range(rows)])
    minimum = sum(planted['column_widths'])
    maximum = sum(_column_bounds(grid, j)[1] for j in range(columns))
    data = {'num_rows': rows, 'num_columns': columns, 'cell_texts': texts,
            'cell_configurations': grid, 'page_width': minimum + math.floor(fraction * (maximum - minimum))}
    data['feasibility_witness'] = model_from_solution(data, planted)
    return data


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('tablelayout')
    grid = data['cell_configurations']
    columns = range(data['num_columns'])
    bounds = [_column_bounds(grid, j) for j in columns]
    width = [model.addVar(name=f'width_{j}', vtype='C', lb=bounds[j][0], ub=bounds[j][1]) for j in columns]
    attain = [[] for j in columns]
    row_heights = []
    for i, row in enumerate(grid):
        levels = _levels(row)
        y = {t: model.addVar(name=f'y_{i}_{t}', vtype='B') for t in levels}
        model.addCons(pyscipopt.quicksum(y.values()) == 1, name=f'level_{i}')
        height = pyscipopt.quicksum(t * y[t] for t in levels)
        row_heights.append(height)
        support = {t: [] for t in levels}
        for j, cell in enumerate(row):
            x = [model.addVar(name=f'x_{i}_{j}_{k}', vtype='B') for k in range(len(cell))]
            model.addCons(pyscipopt.quicksum(x) == 1, name=f'choose_{i}_{j}')
            cell_height = pyscipopt.quicksum(h * x[k] for k, (w, h) in enumerate(cell))
            cell_width = pyscipopt.quicksum(w * x[k] for k, (w, h) in enumerate(cell))
            model.addCons(cell_height <= height, name=f'heightfit_{i}_{j}')
            model.addCons(cell_width <= width[j], name=f'widthfit_{i}_{j}')
            for k, (w, h) in enumerate(cell):
                if h in support:
                    support[h].append(x[k])
            mark = model.addVar(name=f'attain_{i}_{j}', vtype='B')
            attain[j].append(mark)
            margin = bounds[j][1] - min(w for w, h in cell)
            model.addCons(width[j] <= cell_width + margin * (1 - mark), name=f'widthsupport_{i}_{j}')
        for t in levels:
            model.addCons(y[t] <= pyscipopt.quicksum(support[t]), name=f'heightsupport_{i}_{t}')
    for j in columns:
        model.addCons(pyscipopt.quicksum(attain[j]) == 1, name=f'designate_{j}')
    model.addCons(pyscipopt.quicksum(width) <= data['page_width'], name='page')
    model.setObjective(pyscipopt.quicksum(row_heights), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    grid = data['cell_configurations']
    selected = []
    for i, row in enumerate(grid):
        choices = []
        for j, cell in enumerate(row):
            scores = [values[f'x_{i}_{j}_{k}'] for k in range(len(cell))]
            choices.append(scores.index(max(scores)))
        selected.append(choices)
    return _layout(grid, selected)


def model_from_solution(data, solution) -> dict:
    grid = data['cell_configurations']
    selected = solution['selected_configuration']
    values = {}
    for i, row in enumerate(grid):
        for t in _levels(row):
            values[f'y_{i}_{t}'] = int(t == solution['row_heights'][i])
        for j, cell in enumerate(row):
            for k in range(len(cell)):
                values[f'x_{i}_{j}_{k}'] = int(k == selected[i][j])
    for j, width in enumerate(solution['column_widths']):
        first = next(i for i, row in enumerate(grid) if row[j][selected[i][j]][0] == width)
        values[f'width_{j}'] = width
        for i in range(len(grid)):
            values[f'attain_{i}_{j}'] = int(i == first)
    return values
