import random


parameter_schema = [
    {'name': 'num_vertices', 'type': 'integer', 'default': 625, 'minimum': 16, 'maximum': 5000, 'role': 'size', 'description': 'Number of vertices and order of the Gram matrix.'}
]

DATA_FIELDS = {
    'num_vertices': 'Vertex count n. Labels 1 through n give the row and column order of the Gram matrix.',
    'num_edges': 'Undirected edge count m, equal to the lengths of edges and edge_weights.',
    'edges': 'edges[k] is the pair of vertex labels [i, j] for edge k, with 1 <= i < j <= n. Pairs are unique and in lexicographic order.',
    'edge_weights': 'edge_weights[k] is the signed weight of edges[k] in cut-weight units, drawn uniformly from [-50, 50]. It supplies both symmetric adjacency entries. All other entries are zero.'
}

SOLUTION_FIELDS = {
    'gram_matrix': 'The real symmetric positive semidefinite matrix X of order n. Entry X[i-1][j-1] is the dimensionless inner product of the unit vectors for vertex labels i and j.'
}


def _root(parent, vertex):
    while parent[vertex] != vertex:
        parent[vertex] = parent[parent[vertex]]
        vertex = parent[vertex]
    return vertex


def _sample_edges(n, rng):
    # Track components of both the sample and its complement without storing nonedges.
    parents = [list(range(n + 1)), list(range(n + 1))]
    components = [n, n]
    edges = []
    for i in range(1, n):
        for j in range(i + 1, n + 1):
            present = rng.getrandbits(1)
            if present:
                edges.append([i, j])
            if components[present] > 1:
                parent = parents[present]
                left = _root(parent, i)
                right = _root(parent, j)
                if left != right:
                    parent[right] = left
                    components[present] -= 1

    if components == [1, 1]:
        return edges

    # The repair event is invariant under complementation. A fair coin assigns
    # two edge-disjoint spanning trees to opposite sides, preserving each marginal.
    edges = [edge for edge in edges if not _tree_edge(edge[0], edge[1])]
    if rng.getrandbits(1):
        edges.extend([[i, i + 1] for i in range(1, n)])
    else:
        edges.extend([[1, j] for j in range(3, n + 1)])
        edges.append([2, 4])
    edges.sort()
    return edges


def _tree_edge(i, j):
    # The first tree is the label-order path. The second attaches 3..n to 1 and 2 to 4.
    return j == i + 1 or (i == 1 and j >= 3) or (i == 2 and j == 4)


def generate_data(seed: int, profile: dict) -> dict:
    n = int(profile['num_vertices'])
    rng = random.Random(seed)
    edges = _sample_edges(n, rng)
    weights = [rng.uniform(-50.0, 50.0) for edge in edges]
    return {'num_vertices': n, 'num_edges': len(edges), 'edges': edges, 'edge_weights': weights}


def build_model(data: dict) -> dict:
    n = data['num_vertices']
    weights = data['edge_weights']
    terms = [[['X', i - 1, j - 1], -0.5 * weights[k]] for k, (i, j) in enumerate(data['edges'])]
    constraints = [
        {'name': f'diag_{i + 1}', 'terms': [[['X', i, i], 1.0]], 'lower': 1.0, 'upper': 1.0}
        for i in range(n)
    ]
    return {
        'sense': 'maximize',
        'matrices': [{'name': 'X', 'size': n}],
        'scalars': [],
        'objective': {'constant': 0.5 * sum(weights), 'terms': terms},
        'constraints': constraints
    }
