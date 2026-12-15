import math
import random

import numpy as np


OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def check_solution(data, solution):
    n = data['num_vertices']
    k = data['num_parts']
    if not isinstance(solution, dict) or 'vertex_assignment' not in solution:
        return ['The solution must contain vertex_assignment.']

    matrix = solution['vertex_assignment']
    array_types = (list, tuple, np.ndarray)
    if not isinstance(matrix, array_types) or (isinstance(matrix, np.ndarray) and matrix.ndim != 2):
        return ['vertex_assignment must be a two-dimensional array.']
    if len(matrix) != n:
        return [f'vertex_assignment must contain {n} vertex rows, found {len(matrix)}.']

    issues = []
    for vertex, row in enumerate(matrix, start=1):
        if not isinstance(row, array_types) or (isinstance(row, np.ndarray) and row.ndim != 1) or len(row) != k:
            issues.append(f'Vertex {vertex} must have one entry for each of the {k} labels.')
            continue

        values = []
        selected = 0
        for label, entry in enumerate(row, start=1):
            if not isinstance(entry, (int, float, np.integer, np.floating, np.bool_)):
                issues.append(f'Vertex {vertex}, label {label} must have a numeric binary value.')
                continue
            try:
                value = float(entry)
            except OverflowError:
                value = math.inf
            if not math.isfinite(value):
                issues.append(f'Vertex {vertex}, label {label} must have a finite binary value.')
                continue
            values.append(value)
            if abs(value - 1.0) <= ABS_TOL + REL_TOL:
                selected += 1
            elif abs(value) > ABS_TOL:
                issues.append(f'Vertex {vertex}, label {label} must be binary, found {value}.')

        if len(values) == k:
            try:
                row_sum = math.fsum(values)
            except OverflowError:
                row_sum = sum(values)
            if selected != 1 or not (abs(row_sum - 1.0) <= ABS_TOL + REL_TOL):
                issues.append(f'Vertex {vertex} must be assigned to exactly one label.')
    return issues


def solution_objective(data, solution):
    matrix = solution['vertex_assignment']
    labels = range(data['num_parts'])
    weights = data['edge_weights']
    return math.fsum(
        float(weights[e]) * math.fsum(
            float(matrix[i - 1][p]) * float(matrix[j - 1][p]) for p in labels
        )
        for e, (i, j) in enumerate(data['edges'])
    )


def random_solutions(data, seed, count):
    n = data['num_vertices']
    k = data['num_parts']
    rng = random.Random(seed)
    remaining = k ** n
    replacements = {}
    solutions = []
    for _ in range(min(count, remaining)):
        # Sample an assignment index without replacement using a sparse shuffle.
        position = rng.randrange(remaining)
        index = replacements.get(position, position)
        remaining -= 1
        replacements[position] = replacements.get(remaining, remaining)
        replacements.pop(remaining, None)

        matrix = []
        for _ in range(n):
            index, label = divmod(index, k)
            row = [0] * k
            row[label] = 1
            matrix.append(row)
        solutions.append({'vertex_assignment': matrix})
    return solutions
