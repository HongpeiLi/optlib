import random
from itertools import combinations
from pyscipopt import Model, quicksum


parameter_schema = [
    {'name': 'team_count', 'type': 'int', 'default': 9, 'min': 9, 'max': 9,
     'role': 'other', 'description': 'Number of universities in the specified nine-team conference.'}
]

DATA_FIELDS = {
    'teams': 'teams[i] is the abbreviation of university i in zero-based published roster order.',
    'slots': 'Chronological playing dates numbered 1 through 18, two dates per week.',
    'weekend_slots': 'Weekend playing dates in chronological order, numbered on the full calendar.',
    'february_slots': 'February playing dates in chronological order, numbered on the full calendar.',
    'mirror_pairs': 'Ordered [first date, return date] records for meetings with reversed venues.',
    'rival_pairs': 'Unordered [team, team] records identifying final-date rivals by abbreviation. Either endpoint may be listed first.',
    'february_pairs': 'Unordered [team, team] records identifying opponents required to meet in February.',
    'restricted_away_opponents': 'Host abbreviations subject to the two-date restriction on visits.',
    'restricted_opponents': 'Opponent abbreviations subject to the three-date restriction at either venue.',
    'fixed_matchups': '[date, team, opponent] records requiring a meeting at either venue on the numbered date.',
    'required_byes': '[team, date] records requiring the named university to be idle.',
    'forbidden_home_slots': '[team, date] records prohibiting the named university from hosting.',
    'forbidden_away_slots': '[team, date] records prohibiting the named university from visiting.',
    'forbidden_bye_slots': '[team, date] records requiring the named university to play.'
}

SOLUTION_FIELDS = {
    'scheduled_game': 'Sparse list of [away team, home team, date] triples with value one. Teams use roster abbreviations and dates are one-based. All omitted triples have value zero.'
}


def generate_data(seed: int, profile: dict) -> dict:
    '''The season is fixed. The seed chooses the endpoint order of the four unordered rival records.'''
    team_count = int(profile['team_count'])
    roster = ['Clem', 'Duke', 'FSU', 'GT', 'UMD', 'UNC', 'NCSt', 'UVA', 'Wake']
    teams = [roster[i] for i in range(team_count)]
    slots = list(range(1, 2 * team_count + 1))
    rng = random.Random(seed)
    rivals = [['Clem', 'GT'], ['Duke', 'UNC'], ['UMD', 'UVA'], ['NCSt', 'Wake']]
    data = {
        'teams': teams,
        'slots': slots,
        'weekend_slots': slots[1::2],
        'february_slots': slots[10:18],
        'mirror_pairs': [[1, 8], [2, 9], [3, 12], [4, 13], [5, 14], [6, 15], [7, 16], [10, 17], [11, 18]],
        'rival_pairs': [pair[::-1] if rng.getrandbits(1) else pair for pair in rivals],
        'february_pairs': [['Duke', 'GT'], ['Duke', 'Wake'], ['GT', 'UNC'], ['UNC', 'Wake']],
        'restricted_away_opponents': ['Duke', 'UNC'],
        'restricted_opponents': ['Duke', 'UNC', 'Wake'],
        'fixed_matchups': [[2, 'UNC', 'Clem'], [11, 'Duke', 'UNC'], [18, 'Duke', 'UNC']],
        'required_byes': [['Wake', 1], ['Duke', 16]],
        'forbidden_home_slots': [['Wake', 17]],
        'forbidden_away_slots': [[u, 1] for u in ['Clem', 'FSU', 'GT', 'Wake']] + [[u, 18] for u in ['Clem', 'Duke', 'UMD', 'Wake']],
        'forbidden_bye_slots': [['UNC', 1], ['FSU', 18], ['NCSt', 18]]
    }
    data['feasibility_witness'] = model_from_solution(data, _certificate(data))
    return data


def _name(family, *indices):
    return '_'.join([family] + [str(i) for i in indices])


def _orientations(data):
    byes = {tuple(row) for row in data['required_byes']}
    no_home = {tuple(row) for row in data['forbidden_home_slots']}
    no_away = {tuple(row) for row in data['forbidden_away_slots']}
    opponent = {}
    for t, u, v in data['fixed_matchups']:
        opponent[u, t] = v
        opponent[v, t] = u

    def allowed(u, v, t):
        return ((u, t) not in byes and (v, t) not in byes
                and (u, t) not in no_away and (v, t) not in no_home
                and opponent.get((u, t), v) == v and opponent.get((v, t), u) == u)

    for k, r in data['mirror_pairs']:
        for i, u in enumerate(data['teams']):
            for j, v in enumerate(data['teams']):
                if i != j and allowed(u, v, k) and allowed(v, u, r):
                    yield i, j, k, r


def _matching_arcs(order, edges):
    '''Each path pairs all remaining vertices. The last vertex represents the bye.'''
    full = (1 << len(order)) - 1
    possible = {0: True}
    arcs = []

    def expand(mask):
        if mask in possible:
            return possible[mask]
        i = next(v for v in order if mask & (1 << v))
        possible[mask] = False
        for j in range(len(order)):
            if j == i or not (mask & (1 << j)) or (min(i, j), max(i, j)) not in edges:
                continue
            child = mask ^ (1 << i) ^ (1 << j)
            if expand(child):
                arcs.append((mask, child, i, j))
                possible[mask] = True
        return possible[mask]

    if not expand(full):
        raise ValueError('The date has no eligible four-game matching.')
    return full, arcs


def _diagrams(data):
    teams = data['teams']
    dummy = len(teams)
    pairs = [[teams.index(u), teams.index(v)] for u, v in data['rival_pairs']]
    paired = {i for pair in pairs for i in pair}
    order = ([u for u, v in pairs] + [i for i in range(dummy) if i not in paired]
             + [v for u, v in pairs] + [dummy])
    edges = {k: set() for k, r in data['mirror_pairs']}
    for i, j, k, r in _orientations(data):
        edges[k].add((min(i, j), max(i, j)))
    for k, r in data['mirror_pairs']:
        required = {u for u, t in data['required_byes'] if t in (k, r)}
        playing = {u for u, t in data['forbidden_bye_slots'] if t in (k, r)}
        playing.update(w for t, u, v in data['fixed_matchups'] if t in (k, r) for w in (u, v))
        for i, u in enumerate(teams):
            if u not in playing and (not required or u in required):
                edges[k].add((i, dummy))
        full, arcs = _matching_arcs(order, edges[k])
        yield k, full, arcs


def _certificate(data):
    '''The venue words and the three initial placements apply only to this certificate.'''
    words = ['HAHAAHAHB', 'AHHAHABHA', 'HBAHHAHHA', 'HHAHAAHBH', 'HAAHABHAA',
             'AHBAHHAAH', 'AAHBAHAAH', 'AHAHBAHAH', 'BAHAHHAHA']
    teams = data['teams']
    mirrors = data['mirror_pairs']
    final = data['slots'][-1]
    last = next(p for p, dates in enumerate(mirrors) if final in dates)
    rivals = {frozenset(pair) for pair in data['rival_pairs']}
    february = {frozenset(pair) for pair in data['february_pairs']}
    eligible = set(_orientations(data))
    candidates = {}
    for i, j in combinations(range(len(teams)), 2):
        pair = frozenset([teams[i], teams[j]])
        final_game = pair in rivals and 'B' not in (words[i][last], words[j][last])
        fixed = [t for t, u, v in data['fixed_matchups'] if frozenset([u, v]) == pair]
        choices = []
        for p, (k, r) in enumerate(mirrors):
            letters = words[i][p] + words[j][p]
            if letters not in ('AH', 'HA'):
                continue
            away, home = (i, j) if letters == 'AH' else (j, i)
            if (away, home, k, r) not in eligible or any(t not in (k, r) for t in fixed):
                continue
            if final_game and final not in (k, r):
                continue
            if pair in february and not any(t in data['february_slots'] for t in (k, r)):
                continue
            choices.append(p)
        candidates[i, j] = choices

    busy = set()
    games = []

    def place(i, j, p):
        choices = candidates.pop((i, j))
        if p not in choices or (i, p) in busy or (j, p) in busy:
            raise ValueError('Invalid certificate placement.')
        busy.update([(i, p), (j, p)])
        away, home = (teams[i], teams[j]) if words[i][p] == 'A' else (teams[j], teams[i])
        k, r = mirrors[p]
        games.extend([[away, home, k], [home, away, r]])

    dates = [k for k, r in mirrors]
    for u, v, k in [('FSU', 'Wake', 4), ('Clem', 'GT', 3), ('FSU', 'UNC', 1)]:
        place(teams.index(u), teams.index(v), dates.index(k))
    for _ in range(len(candidates)):
        for (i, j), choices in candidates.items():
            free = [p for p in choices if (i, p) not in busy and (j, p) not in busy]
            if len(free) == 1:
                break
        else:
            raise ValueError('The fixed certificate recipe requires a forced series.')
        place(i, j, free[0])
    return {'scheduled_game': games}


def solution_from_model(data, values) -> dict:
    teams = data['teams']
    games = []
    for i, j, k, r in _orientations(data):
        if values[_name('x', i, j, k)] > 0.5:
            games.extend([[teams[i], teams[j], k], [teams[j], teams[i], r]])
    return {'scheduled_game': sorted(games, key=lambda game: game[2])}


def model_from_solution(data, solution) -> dict:
    teams = data['teams']
    games = {tuple(game) for game in solution['scheduled_game']}
    away = {(u, t) for u, v, t in games}
    home = {(v, t) for u, v, t in games}
    values = {_name('x', i, j, k): int((teams[i], teams[j], k) in games)
              for i, j, k, r in _orientations(data)}
    for i, u in enumerate(teams):
        for t in data['slots']:
            values[_name('h', i, t)] = int((u, t) in home)
            values[_name('a', i, t)] = int((u, t) in away)
            values[_name('b', i, t)] = int((u, t) not in home and (u, t) not in away)
    for k, full, arcs in _diagrams(data):
        partner = {i: len(teams) for i in range(len(teams))}
        for u, v, t in games:
            if t == k:
                i, j = teams.index(u), teams.index(v)
                partner[i], partner[j] = j, i
        step = {}
        for mask, child, i, j in arcs:
            name = _name('arc', k, mask, i, j)
            values[name] = 0
            if partner[i] == j:
                step[mask] = (child, name)
        mask = full
        while mask:
            mask, name = step[mask]
            values[name] = 1
    return values


def _add_matching_flows(model, data, g):
    '''One unit of flow chooses a convex combination of complete matchings on each first date.'''
    ids = range(len(data['teams']))
    for k, full, arcs in _diagrams(data):
        outgoing, incoming, edge_flow = {}, {}, {}
        for mask, child, i, j in arcs:
            flow = model.addVar(name=_name('arc', k, mask, i, j), vtype='C', lb=0, ub=1)
            outgoing.setdefault(mask, []).append(flow)
            incoming.setdefault(child, []).append(flow)
            edge_flow.setdefault((min(i, j), max(i, j)), []).append(flow)
        for mask, terms in outgoing.items():
            supply = 1 if mask == full else quicksum(incoming[mask])
            model.addCons(quicksum(terms) == supply, name=_name('balance', k, mask))
        for i, j in combinations(ids, 2):
            games = [g[u, v, k] for u, v in ((i, j), (j, i)) if (u, v, k) in g]
            if games:
                flows = edge_flow.get((i, j), [])
                total = quicksum(flows) if flows else 0
                model.addCons(quicksum(games) == total, name=_name('matchlink', k, i, j))


def build_model(data: dict) -> Model:
    model = Model('ACC')
    teams = data['teams']
    ids = range(len(teams))
    slots = data['slots']
    weekends = data['weekend_slots']
    first_dates = [k for k, r in data['mirror_pairs']]
    g = {}
    for i, j, k, r in _orientations(data):
        x = model.addVar(name=_name('x', i, j, k), vtype='B', lb=0, ub=1)
        g[i, j, k] = g[j, i, r] = x

    def meeting(i, j, dates):
        return [g[u, v, t] for t in dates for u, v in ((i, j), (j, i)) if (u, v, t) in g]

    for i, j in combinations(ids, 2):
        terms = meeting(i, j, first_dates)
        if terms:
            model.addCons(quicksum(terms) == 1, name=_name('series', i, j))

    h, a, b = {}, {}, {}
    for i, u in enumerate(teams):
        for t in slots:
            record = [u, t]
            h[i, t] = model.addVar(name=_name('h', i, t), vtype='B', lb=0, ub=int(record not in data['forbidden_home_slots']))
            a[i, t] = model.addVar(name=_name('a', i, t), vtype='B', lb=0, ub=int(record not in data['forbidden_away_slots']))
            b[i, t] = model.addVar(name=_name('b', i, t), vtype='B', lb=int(record in data['required_byes']), ub=int(record not in data['forbidden_bye_slots']))
            hosts = [g[j, i, t] for j in ids if (j, i, t) in g]
            visitors = [g[i, j, t] for j in ids if (i, j, t) in g]
            model.addCons(h[i, t] == (quicksum(hosts) if hosts else 0), name=_name('hosting', i, t))
            model.addCons(a[i, t] == (quicksum(visitors) if visitors else 0), name=_name('visiting', i, t))
            model.addCons(h[i, t] + a[i, t] + b[i, t] == 1, name=_name('status', i, t))
    for t in slots:
        model.addCons(quicksum(h[i, t] for i in ids) == 4, name=_name('games', t))

    for i in ids:
        for q, (z, count) in enumerate(((h, 4), (a, 4), (b, 1))):
            model.addCons(quicksum(z[i, t] for t in weekends) == count, name=_name('weekend', i, q))
        for c, calendar in enumerate((slots, weekends)):
            rules = (((a,), 2), ((h,), 2), ((a, b), 3), ((h, b), 4 - c))
            for q, (statuses, limit) in enumerate(rules):
                for p in range(len(calendar) - limit):
                    window = calendar[p:p + limit + 1]
                    terms = [z[i, t] for z in statuses for t in window]
                    model.addCons(quicksum(terms) <= limit, name=_name('streak', i, c, q, p))
        model.addCons(quicksum(h[i, t] + b[i, t] for t in weekends[:5]) >= 2, name=_name('recruiting', i))
        model.addCons(a[i, 17] + a[i, 18] <= 1, name=_name('finalweek', i))

    for u, v in data['rival_pairs']:
        i, j = sorted([teams.index(u), teams.index(v)])
        terms = meeting(i, j, [18]) + [b[i, 18], b[j, 18]]
        model.addCons(quicksum(terms) >= 1, name=_name('rival', i, j))
    for u, v in data['february_pairs']:
        i, j = teams.index(u), teams.index(v)
        terms = meeting(i, j, data['february_slots'])
        if terms:
            model.addCons(quicksum(terms) >= 1, name=_name('february', i, j))
    for t, u, v in data['fixed_matchups']:
        i, j = teams.index(u), teams.index(v)
        terms = meeting(i, j, [t])
        if terms:
            model.addCons(quicksum(terms) == 1, name=_name('commitment', t, i, j))

    hosts = [teams.index(u) for u in data['restricted_away_opponents']]
    opponents = [teams.index(u) for u in data['restricted_opponents']]
    for i in ids:
        if i not in hosts:
            for p, t in enumerate(slots[:-1]):
                terms = [g[i, j, s] for s in slots[p:p + 2] for j in hosts if (i, j, s) in g]
                if terms:
                    model.addCons(quicksum(terms) <= 1, name=_name('visits', i, t))
        if i not in opponents:
            for p, t in enumerate(slots[:-2]):
                terms = [x for j in opponents for x in meeting(i, j, slots[p:p + 3])]
                if terms:
                    model.addCons(quicksum(terms) <= 2, name=_name('opponents', i, t))
    _add_matching_flows(model, data, g)
    model.setObjective(0, 'minimize')
    return model
