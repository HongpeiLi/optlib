"""Single-load minimum-volume truss SDP from the supplied problem definition.

The one-metre grid and three-metre candidate radius follow the supplied grid
example. The wall supports, two-parent backbone, sampled extra bars, steel
modulus, deck and tip loads, and span-based displacement limit are synthetic
instance assumptions. Reference areas serve only to certify feasibility.
"""

import bisect
import math
import random


parameter_schema = [
    {'name': 'free_joint_count', 'type': 'integer', 'default': 72, 'minimum': 2, 'maximum': 880, 'role': 'size', 'description': 'Number of movable planar joints.'},
    {'name': 'extra_bars_per_joint', 'type': 'integer', 'default': 3, 'minimum': 1, 'maximum': 5, 'role': 'difficulty', 'description': 'Target number of additional local members per movable joint.'},
    {'name': 'span_deflection_ratio', 'type': 'number', 'default': 360, 'minimum': 200, 'maximum': 600, 'role': 'difficulty', 'description': 'Span divided by the allowable load-weighted mean downward displacement.'}
]

DATA_FIELDS = {
    'spatial_dimension': 'Number of spatial axes per joint, a dimensionless count.',
    'node_count': 'Total number of joints, including supports.',
    'bar_count': 'Number of potential straight pin-jointed bars.',
    'free_coordinate_count': 'Number of unrestrained nodal displacement coordinates.',
    'node_coordinates': 'Position in metres indexed by joint then axis, with wall joints first and each column ordered bottom to top.',
    'fixed_coordinates': 'Boolean mask indexed by joint then axis, with True prescribing zero displacement.',
    'bar_endpoints': 'Zero-based joint indices [a, b] for each bar, with a < b and bars in lexicographic order.',
    'young_moduli': 'Axial Young modulus in pascals indexed by bar.',
    'bar_lengths': 'Euclidean endpoint distance in metres indexed by bar.',
    'direction_cosines': 'For each bar, sorted [free coordinate, signed direction cosine] pairs, dimensionless, with negative unit direction at a and positive at b. Omitted entries are zero.',
    'load': 'Signed force in newtons for one simultaneous load case, indexed by free coordinate in joint-major, axis-minor order.',
    'compliance_bound': 'Maximum equilibrium load work in newton-metres.'
}

SOLUTION_FIELDS = {
    'bar_volumes': 'Entry i is scalar t_i, the nonnegative volume in cubic metres of bar_endpoints[i]. Zero omits that bar.'
}


def _reference_design(nodes, height, bars, lengths, moduli, load, gamma):
    """Return equilibrated axial forces in N and feasible volumes in m^3, both in bar order."""
    residual = [[0.0, 0.0] for _ in range(height)]
    residual.extend([load[p], load[p + 1]] for p in range(0, len(load), 2))
    axial = [0.0] * len(bars)
    for b in range(len(nodes) - 1, height - 1, -1):
        horizontal = b - height
        diagonal = horizontal + (1 if nodes[b][1] < height - 1 else -1)
        fx, fy = residual[b]
        # The diagonal spans one metre horizontally and carries the entire vertical component.
        dy = nodes[b][1] - nodes[diagonal][1]
        diagonal_x = fy / dy
        horizontal_x = fx - diagonal_x
        h_bar = bisect.bisect_left(bars, [horizontal, b])
        d_bar = bisect.bisect_left(bars, [diagonal, b])
        axial[h_bar] = horizontal_x
        axial[d_bar] = diagonal_x * lengths[d_bar]
        residual[horizontal][0] += horizontal_x
        residual[diagonal][0] += diagonal_x
        residual[diagonal][1] += fy

    area = 0.001
    work = math.fsum(q * q * length / (modulus * area)
                     for q, length, modulus in zip(axial, lengths, moduli))
    factor = 1.0 + work / gamma
    volumes = [area * length * factor for length in lengths]
    return {'axial_forces': axial, 'bar_volumes': volumes}


def generate_data(seed: int, profile: dict) -> dict:
    joint_count = int(profile['free_joint_count'])
    extra = int(profile['extra_bars_per_joint'])
    ratio = float(profile['span_deflection_ratio'])
    rng = random.Random(seed)
    height = max(2, math.isqrt(joint_count // 2))
    nodes = [[i // height, i % height] for i in range(height + joint_count)]
    fixed = [[x == 0, x == 0] for x, y in nodes]
    free_index = []
    n = 0
    for mask in fixed:
        indices = []
        for restrained in mask:
            indices.append(None if restrained else n)
            if not restrained:
                n += 1
        free_index.append(indices)

    bars = []
    for b in range(height, len(nodes)):
        x, y = nodes[b]
        horizontal = b - height
        diagonal = horizontal + (1 if y < height - 1 else -1)
        candidates = []
        for a in range(max(0, x - 3) * height, b):
            if a == horizontal or a == diagonal:
                continue
            dx = x - nodes[a][0]
            dy = y - nodes[a][1]
            # Any intermediate lattice point on this segment is an existing joint.
            if dx * dx + dy * dy <= 9 and math.gcd(dx, dy) == 1:
                candidates.append(a)
        count = min(extra, max(0, len(candidates) - 1))
        parents = [horizontal, diagonal] + rng.sample(candidates, count)
        bars.extend([a, b] for a in parents)
    bars.sort()

    moduli = [200e9] * len(bars)
    lengths = []
    directions = []
    for a, b in bars:
        delta = [nodes[b][axis] - nodes[a][axis] for axis in range(2)]
        length = math.hypot(*delta)
        lengths.append(length)
        entries = []
        for node, sign in [(a, -1), (b, 1)]:
            for axis, component in enumerate(delta):
                p = free_index[node][axis]
                if p is not None and component != 0:
                    entries.append([p, sign * component / length])
        directions.append(entries)

    span = nodes[-1][0]
    q = (1103515245 * seed + 12345) % 2147483648
    tip_force = 98304.0 + q / 262144.0
    load = [0.0] * n
    for x in range(1, span + 1):
        p = free_index[x * height][1]
        load[p] = -tip_force if x == span else -rng.uniform(8000.0, 16000.0)
    gamma = -math.fsum(load) * span / ratio
    return {
        'spatial_dimension': len(nodes[0]), 'node_count': len(nodes),
        'bar_count': len(bars), 'free_coordinate_count': n,
        'node_coordinates': nodes, 'fixed_coordinates': fixed, 'bar_endpoints': bars,
        'young_moduli': moduli, 'bar_lengths': lengths, 'direction_cosines': directions,
        'load': load, 'compliance_bound': gamma,
        'feasibility_witness': _reference_design(nodes, height, bars, lengths, moduli, load, gamma)
    }


def _entry_equality(name, i, j, value):
    return {'name': name, 'terms': [[['S', i, j], 1.0]], 'lower': value, 'upper': value}


def build_model(data: dict) -> dict:
    n = data['free_coordinate_count']
    rows = [_entry_equality('cap', 0, 0, data['compliance_bound'] / 128.0)]
    for p, force in enumerate(data['load']):
        rows.append(_entry_equality(f'load_{p}', 0, p + 1, force / 131072.0))

    starts = []
    for p in range(n):
        starts.append(len(rows))
        for q in range(p, n):
            rows.append(_entry_equality(f'stiff_{p}_{q}', p + 1, q + 1, 0.0))

    scalars = []
    objective_terms = []
    for i in range(data['bar_count']):
        name = f't_{i}'
        scalars.append({'name': name, 'lower': 0.0, 'upper': None})
        objective_terms.append([name, 1.0])
        scale = data['young_moduli'][i] / (134217728.0 * data['bar_lengths'][i] ** 2)
        entries = data['direction_cosines'][i]
        for k, (p, gp) in enumerate(entries):
            for q, gq in entries[k:]:
                rows[starts[p] + q - p]['terms'].append([name, -scale * gp * gq])
    return {
        'sense': 'minimize', 'matrices': [{'name': 'S', 'size': n + 1}],
        'scalars': scalars, 'objective': {'constant': 0.0, 'terms': objective_terms},
        'constraints': rows
    }
