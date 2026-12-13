import math
import random

OBJECTIVE_SENSE = 'minimize'
ABS_TOL = 1e-6
REL_TOL = 1e-6


def _close(value, target):
    return abs(value - target) <= ABS_TOL + REL_TOL * max(abs(value), abs(target))


def _finite_number(value):
    try:
        return isinstance(value, (int, float)) and math.isfinite(value)
    except OverflowError:
        return False


def _vertex(value, n):
    return type(value) is int and type(n) is int and 1 <= value <= n


def check_objects(data):
    errors = []
    n = data.get('num_vertices')
    if type(n) is not int or n < 0:
        errors.append('num_vertices must give the nonnegative integer size of the input vertex set.')

    terminals = data.get('terminals')
    if not isinstance(terminals, (list, tuple)):
        errors.append('The terminal list is missing or malformed.')
        terminals = ()
    seen = set()
    for i, vertex in enumerate(terminals):
        if not _vertex(vertex, n):
            errors.append(f'terminals[{i}] = {vertex!r} cannot be identified as an input vertex.')
        elif vertex in seen:
            errors.append(f'terminals[{i}] repeats terminal {vertex}.')
        else:
            seen.add(vertex)
    k = data.get('num_terminals')
    if type(k) is not int or k != len(seen):
        errors.append('num_terminals must equal the number of distinct input vertices in terminals.')

    edges = data.get('edges')
    if not isinstance(edges, (list, tuple)):
        errors.append('The undirected edge list is missing or malformed.')
        edges = ()
    weights = data.get('edge_weights')
    if not isinstance(weights, (list, tuple)):
        weights = ()
        if not edges:
            errors.append('The aligned edge_weights list is missing or malformed.')
    if len(weights) > len(edges):
        errors.append('edge_weights contains entries without corresponding edges.')
    for i, edge in enumerate(edges):
        defects = []
        if (not isinstance(edge, (list, tuple)) or len(edge) != 2
                or not all(_vertex(v, n) for v in edge) or edge[0] == edge[1]):
            defects.append('must join two distinct input vertices')
        if i >= len(weights):
            defects.append('is missing its aligned weight')
        else:
            w = weights[i]
            if not _finite_number(w) or (w < 0 and not _close(w, 0)):
                defects.append('must have a finite nonnegative weight')
        if defects:
            errors.append(f'edges[{i}] {edge!r} ' + ' and '.join(defects) + '.')
    return errors


def _decisions(solution, size):
    values = solution.get('selected_edges') if isinstance(solution, dict) else None
    if not isinstance(values, (list, tuple)) or len(values) != size:
        return [], ['selected_edges must contain exactly one decision per input edge.']
    bits = []
    errors = []
    for i, value in enumerate(values):
        if _finite_number(value):
            target = int(value >= 0.5)
            if _close(value, target):
                bits.append(target)
                continue
        errors.append(f'selected_edges[{i}] must be binary within tolerance.')
    return bits, errors


def check_solution(data, solution):
    errors = check_objects(data)
    if errors:
        return errors
    edges = data['edges']
    bits, errors = _decisions(solution, len(edges))
    if errors:
        return errors

    # Initialize isolated terminals as vertices before adding any edges.
    neighbors = {v: [] for v in data['terminals']}
    edge_count = 0
    for bit, (u, v) in zip(bits, edges):
        if bit:
            neighbors.setdefault(u, []).append(v)
            neighbors.setdefault(v, []).append(u)
            edge_count += 1
    if not neighbors:
        return ['A tree must contain at least one vertex.']

    visited = set()
    components = 0
    for start in neighbors:
        if start in visited:
            continue
        components += 1
        visited.add(start)
        stack = [start]
        while stack:
            for v in neighbors[stack.pop()]:
                if v not in visited:
                    visited.add(v)
                    stack.append(v)
    if components > 1:
        errors.append(f'The terminals and selected endpoints form {components} disconnected components.')
    if edge_count > len(neighbors) - components:
        errors.append('The selected undirected edges contain a cycle.')
    return errors


def solution_objective(data, solution):
    bits, errors = _decisions(solution, len(data['edges']))
    if errors:
        raise ValueError(errors[0])
    weights = data['edge_weights']
    if len(weights) != len(bits):
        raise ValueError('Expected one weight per input edge.')
    return math.fsum(max(0, weights[i]) for i, bit in enumerate(bits) if bit)


def random_solutions(data, seed, count):
    if count <= 0 or check_objects(data):
        return []
    rng = random.Random(seed)
    edges = data['edges']
    terminals = set(data['terminals'])
    if not terminals and not edges:
        return []
    adjacency = [[] for _ in range(data['num_vertices'] + 1)]
    for i, (u, v) in enumerate(edges):
        adjacency[u].append((v, i))
        adjacency[v].append((u, i))

    results = []
    seen = set()
    for attempt in range(max(24, 10 * count)):
        required = set(terminals)
        if terminals:
            root = rng.choice(data['terminals'])
        else:
            root, other = rng.choice(edges)
            required.update((root, other))

        # Grow a random spanning tree of the root's component.
        frontier = list(adjacency[root])
        parent = {root: None}
        order = [root]
        while frontier:
            pos = rng.randrange(len(frontier))
            frontier[pos], frontier[-1] = frontier[-1], frontier[pos]
            v, i = frontier.pop()
            if v in parent:
                continue
            a, b = edges[i]
            parent[v] = (b if v == a else a, i)
            order.append(v)
            frontier.extend((w, j) for w, j in adjacency[v] if w not in parent)
        if not required.issubset(parent):
            return []

        # Keep paths to all required vertices and to a varying subset of optional vertices.
        optional = [v for v in order if v not in required]
        if attempt % 3 == 1:
            required.update(optional)
        elif attempt % 3 == 2:
            required.update(rng.sample(optional, rng.randrange(len(optional) + 1)))
        bits = bytearray(len(edges))
        for v in reversed(order[1:]):
            if v in required:
                u, i = parent[v]
                bits[i] = 1
                required.add(u)
        key = bytes(bits)
        if key not in seen:
            seen.add(key)
            results.append({'selected_edges': list(bits)})
            if len(results) == count:
                break
    return results
