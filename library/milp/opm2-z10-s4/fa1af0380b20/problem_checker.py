import math
import random
from bisect import bisect_left, bisect_right
from collections import Counter

import numpy as np


OBJECTIVE_SENSE = 'maximize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _array(value):
    return isinstance(value, (list, tuple)) or (isinstance(value, np.ndarray) and value.ndim > 0)


def _integer(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, bool)


def _coordinate(value):
    if _array(value) and len(value) == 3 and all(_integer(v) for v in value):
        return tuple(int(v) for v in value)
    return None


def _endpoints(arc, n):
    if _array(arc) and len(arc) == 2 and all(_integer(i) and 0 <= i < n for i in arc):
        return int(arc[0]), int(arc[1])
    return None


def _tolerance(a, b):
    return ABS_TOL + REL_TOL * max(abs(a), abs(b))


def _exceeds(a, b):
    return a > b and a - b > _tolerance(a, b)


def _decision(value):
    if not isinstance(value, (int, float, np.integer, np.floating, np.bool_)):
        raise ValueError('Extraction decisions must be finite numbers.')
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Extraction decisions must be finite numbers.')
    for bit in (0, 1):
        if abs(value - bit) <= _tolerance(value, bit):
            return bit
    return value


def _members(mask):
    while mask:
        lowest = mask & -mask
        yield lowest.bit_length() - 1
        mask ^= lowest


def _prerequisites(data):
    coordinates = [_coordinate(c) for c in data['block_coordinates']]
    if any(c is None for c in coordinates):
        raise ValueError('The mining cone requires an integer coordinate triple for every block.')
    n = len(coordinates)
    order = sorted(range(n), key=lambda i: (-coordinates[i][2], coordinates[i][1], coordinates[i][0]))
    rank = [0] * n
    rows = {}
    for position, block in enumerate(order):
        rank[block] = position
        x, y, z = coordinates[block]
        if (z, y) not in rows:
            rows[z, y] = (position, [])
        rows[z, y][1].append(x)

    # Each horizontal interval in a cone occupies consecutive positions in this order.
    levels = sorted({z for x, y, z in coordinates})
    parents = [0] * n
    for position, block in enumerate(order):
        x, y, z = coordinates[block]
        for upper in levels[bisect_right(levels, z):]:
            rise = upper - z
            for dy in range(-rise, rise + 1):
                row = rows.get((upper, y + dy))
                if row is None:
                    continue
                start, xs = row
                radius = math.isqrt(rise * rise - dy * dy)
                left = bisect_left(xs, x - radius)
                right = bisect_right(xs, x + radius)
                parents[position] |= ((1 << (right - left)) - 1) << (start + left)

    for index, arc in enumerate(data['precedence_arcs']):
        pair = _endpoints(arc, n)
        if pair is None:
            raise ValueError(f'Precedence arc {index} must reference two existing blocks.')
        block, prerequisite = pair
        parents[rank[block]] |= 1 << rank[prerequisite]
    return order, parents


def check_solution(data, solution):
    n = len(data['block_coordinates'])
    raw = solution.get('extract_block') if isinstance(solution, dict) else None
    if not _array(raw) or len(raw) != n:
        return [f'extract_block must contain one decision for each of the {n} blocks.']
    errors = []
    decisions = []
    for b, value in enumerate(raw):
        try:
            value = _decision(value)
        except (ValueError, OverflowError):
            value = None
        decisions.append(value)
        if value not in (0, 1):
            errors.append(f'Block {b} requires a finite binary extraction decision.')

    try:
        order, parents = _prerequisites(data)
    except ValueError as error:
        return errors + [str(error)]
    selected = 0
    for i, b in enumerate(order):
        if decisions[b] == 1:
            selected |= 1 << i
    for i, b in enumerate(order):
        value = decisions[b]
        if value is None:
            continue
        if not errors and value == 0:
            continue
        candidates = parents[i]
        if value <= 1:
            candidates &= ~selected
        for j in _members(candidates):
            p = order[j]
            if decisions[p] is not None and _exceeds(value, decisions[p]):
                errors.append(f'Block {b} requires block {p} to be extracted.')

    for r in range(data['num_resources']):
        row = data['integer_coefficients'][r]
        if any(v is None and row[b] != 0 for b, v in enumerate(decisions)):
            continue
        used = math.fsum(int(row[b]) * v for b, v in enumerate(decisions) if v is not None and v != 0)
        capacity = int(data['right_hand_side'][r])
        if _exceeds(used, capacity):
            errors.append(f'Resource {r} uses {used:g} units and has capacity {capacity}.')
    return errors


def solution_objective(data, solution):
    n = len(data['block_coordinates'])
    raw = solution['extract_block']
    if not _array(raw) or len(raw) != n:
        raise ValueError(f'Expected {n} block decisions.')
    return math.fsum(int(data['objective_function'][b]) * _decision(raw[b]) for b in range(n))


def _redundant_pairs(graph, counts):
    n = len(graph)
    indegree = [0] * n
    for neighbors in graph:
        for p in neighbors:
            indegree[p] += 1
    queue = [b for b in range(n) if indegree[b] == 0]
    for b in queue:
        for p in graph[b]:
            indegree[p] -= 1
            if indegree[p] == 0:
                queue.append(p)
    redundant = {pair for pair, count in counts.items() if count > 1}
    if len(queue) == n:
        rank = [0] * n
        for i, b in enumerate(queue):
            rank[b] = i
        reachable = [0] * n
        for b in reversed(queue):
            covered = 0
            for p in sorted(graph[b], key=lambda vertex: rank[vertex]):
                bit = 1 << p
                if covered & bit:
                    redundant.add((b, p))
                covered |= bit | reachable[p]
            reachable[b] = covered
        return redundant

    # Even when an invalid arc creates a cycle, test each edge with that edge removed.
    for b, p in counts:
        if (b, p) in redundant:
            continue
        visited = {b}
        pending = [b]
        while pending:
            current = pending.pop()
            for other in graph[current]:
                if current == b and other == p:
                    continue
                if other == p:
                    redundant.add((b, p))
                    break
                if other not in visited:
                    visited.add(other)
                    pending.append(other)
            if (b, p) in redundant:
                break
    return redundant


def check_objects(data):
    errors = []
    raw = data.get('block_coordinates')
    if not _array(raw):
        errors.append('Mine block coordinates are missing or are not an array.')
        raw = []
    coordinates = [_coordinate(c) for c in raw]
    locations = Counter(c for c in coordinates if c is not None)
    for b, c in enumerate(coordinates):
        if c is None:
            errors.append(f'Mine block {b} needs three integer grid coordinates to identify its unit cube.')
        elif locations[c] > 1:
            errors.append(f'Mine block {b} shares cube {c} with another block.')

    arcs = data.get('precedence_arcs')
    if not _array(arcs):
        return errors + ['The immediate precedence arc array is missing or malformed.']
    pairs = [_endpoints(arc, len(coordinates)) for arc in arcs]
    counts = Counter(pair for pair in pairs if pair is not None)
    graph = [set() for c in coordinates]
    for b, p in counts:
        graph[b].add(p)
    redundant = _redundant_pairs(graph, counts)
    for index, pair in enumerate(pairs):
        if pair is None:
            errors.append(f'Immediate precedence arc {index} needs two existing block indices to check elevation and immediacy.')
            continue
        b, p = pair
        label = f'Immediate precedence arc {index} ({b}, {p})'
        if coordinates[b] is None or coordinates[p] is None:
            errors.append(f'{label} lacks the block coordinates needed to check its upward cone.')
        else:
            x, y, z = coordinates[b]
            u, v, w = coordinates[p]
            if w <= z:
                errors.append(f'{label} requires its prerequisite to be above the dependent block.')
            elif (u - x) ** 2 + (v - y) ** 2 > (w - z) ** 2:
                errors.append(f'{label} places its prerequisite outside the 45-degree cone.')
        if pair in redundant:
            errors.append(f'{label} is implied by other stored arcs.')
    return errors


def random_solutions(data, seed, count):
    if count <= 0:
        return []
    rng = random.Random(seed)
    order, parents = _prerequisites(data)
    n = len(order)
    k = data['num_resources']
    capacity = [int(data['right_hand_side'][r]) for r in range(k)]
    weight = [tuple(int(data['integer_coefficients'][r][b]) for r in range(k)) for b in order]
    zero = (0,) * k
    results = []
    seen = set()

    def record(mask):
        if mask not in seen:
            seen.add(mask)
            decision = [0] * n
            for i in _members(mask):
                decision[order[i]] = 1
            results.append({'extract_block': decision})

    def fits(usage):
        return all(not _exceeds(u, limit) for u, limit in zip(usage, capacity))

    # Try entire extraction cones, including the costs of their as-yet unselected blocks.
    for attempt in range(2 * count + 4):
        mask = 0
        usage = zero
        candidates = list(range(n))
        rng.shuffle(candidates)
        target = rng.randint(1, max(1, n))
        for i in candidates:
            added = (parents[i] | (1 << i)) & ~mask
            if not added:
                continue
            total = list(usage)
            for j in _members(added):
                for r in range(k):
                    total[r] += weight[j][r]
                if not fits(total):
                    break
            else:
                mask |= added
                usage = total
                if mask.bit_count() >= target:
                    break
        record(mask)
        if len(results) == count:
            return results
        if mask == 0:
            break

    # Each closed set has one increasing sequence of positions in surface-first order.
    # Visiting only affordable extensions also handles instances with very few solutions.
    record(0)
    stack = [(0, 0, zero)]
    while stack and len(results) < count:
        start, mask, usage = stack.pop()
        for i in range(start, n):
            if parents[i] & ~mask:
                continue
            total = tuple(u + w for u, w in zip(usage, weight[i]))
            if fits(total):
                extended = mask | (1 << i)
                record(extended)
                stack.append((i + 1, mask, usage))
                stack.append((i + 1, extended, total))
                break
    return results
