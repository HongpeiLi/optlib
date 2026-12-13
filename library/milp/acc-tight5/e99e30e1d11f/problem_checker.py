import itertools
import random
from collections import Counter

OBJECTIVE_SENSE = None

_TEAMS = ('Clem', 'Duke', 'FSU', 'GT', 'UMD', 'UNC', 'NCSt', 'UVA', 'Wake')
_MIRRORS = ((1, 8), (2, 9), (3, 12), (4, 13), (5, 14), (6, 15), (7, 16), (10, 17), (11, 18))
_RIVALS = (('Clem', 'GT'), ('Duke', 'UNC'), ('UMD', 'UVA'), ('NCSt', 'Wake'))
_FEBRUARY = (('Duke', 'GT'), ('Duke', 'Wake'), ('GT', 'UNC'), ('UNC', 'Wake'))
_FIXED = ((2, 'UNC', 'Clem'), (11, 'Duke', 'UNC'), (18, 'Duke', 'UNC'))
_ALLOWED = (('Wake', 1, 'B'), ('Duke', 16, 'B'), ('Wake', 17, 'AB'), ('Clem', 1, 'HB'), ('FSU', 1, 'HB'), ('GT', 1, 'HB'), ('Wake', 1, 'HB'), ('Clem', 18, 'HB'), ('Duke', 18, 'HB'), ('UMD', 18, 'HB'), ('Wake', 18, 'HB'), ('UNC', 1, 'HA'), ('FSU', 18, 'HA'), ('NCSt', 18, 'HA'))
_START_WORDS = ('HAHAAHAHB', 'AHHAHABHA', 'HBAHHAHHA', 'HHAHAAHBH', 'HAAHABHAA', 'AHBAHHAAH', 'AAHBAHAAH', 'AHAHBAHAH', 'BAHAHHAHA')


def _rows(data, field):
    value = data.get(field) if isinstance(data, dict) else None
    return value if isinstance(value, (list, tuple)) else ()


def _slot(value):
    return type(value) is int and 1 <= value <= 18


def _pair(row):
    return isinstance(row, (list, tuple)) and len(row) == 2


def check_objects(data):
    errors = []
    slots = _rows(data, 'slots')
    weekends = _rows(data, 'weekend_slots')
    slot_count = Counter(s for s in slots if _slot(s))
    weekend_count = Counter(s for s in weekends if _slot(s))
    for position, s in enumerate(slots, 1):
        if not _slot(s):
            errors.append(f'Playing slot {s!r} at position {position} must be a date from 1 through 18.')
            continue
        weekday = s if s % 2 else s - 1
        weekend = weekday + 1
        if (position != s or slot_count[weekday] != 1 or slot_count[weekend] != 1
                or weekend_count[weekday] != 0 or weekend_count[weekend] != 1):
            errors.append(f'Playing slot {s} must belong to the chronological week with weekday {weekday} followed by weekend {weekend}.')
    for s in range(1, 19):
        if not slot_count[s]:
            errors.append(f'Playing slot {s} is missing from its week.')
    for s in weekends:
        if not _slot(s) or not slot_count[s]:
            errors.append(f'Weekend slot {s!r} has no corresponding playing slot.')

    mirrors = _rows(data, 'mirror_pairs')
    uses = Counter(s for row in mirrors if _pair(row) for s in row if _slot(s))
    seen = set()
    for i, row in enumerate(mirrors, 1):
        label = f'Mirror pair {i} {row!r}'
        valid_dates = _pair(row) and all(_slot(s) and slot_count[s] == 1 for s in row)
        if not valid_dates or tuple(row) not in _MIRRORS or any(uses[s] != 1 for s in row):
            errors.append(f'{label} must be a published ordered pair with two uniquely assigned playing slots.')
        if _pair(row) and all(_slot(s) for s in row):
            seen.add(tuple(row))
        if (not valid_dates or sum(weekend_count[s] == 1 for s in row) != 1
                or any(weekend_count[s] != int(s % 2 == 0) for s in row)):
            errors.append(f'{label} must contain one identifiable weekday and one identifiable weekend.')
    for pair in _MIRRORS:
        if pair not in seen:
            errors.append(f'Mirror pair {pair} is missing from the published partition.')

    teams = _rows(data, 'teams')
    rivals = _rows(data, 'rival_pairs')
    uses = Counter(t for row in rivals if _pair(row) for t in row if isinstance(t, str))
    expected = {frozenset(pair) for pair in _RIVALS}
    seen = set()
    for i, row in enumerate(rivals, 1):
        pair = frozenset(row) if _pair(row) and all(isinstance(t, str) for t in row) else None
        if pair not in expected or any(teams.count(t) != 1 or uses[t] != 1 for t in row):
            errors.append(f'Rival pair {i} {row!r} must contain two designated roster rivals, each occurring exactly once.')
        seen.add(pair)
    for a, b in _RIVALS:
        if frozenset((a, b)) not in seen:
            errors.append(f'Rival pair {a} and {b} is missing from the four-pair partition.')
    return errors


def _domain_errors(data):
    errors = []
    roster = _rows(data, 'teams')
    if len(roster) != 9 or any(roster.count(t) != 1 for t in _TEAMS):
        errors.append('The schedule requires all nine ACC teams exactly once in the roster.')
    slots = _rows(data, 'slots')
    if tuple(slots) != tuple(range(1, 19)) or not all(_slot(s) for s in slots):
        errors.append('The season requires the 18 playing slots in chronological order.')
    return errors


def _first_run(flags, limit):
    length = 0
    for i, flag in enumerate(flags):
        length = length + 1 if flag else 0
        if length > limit:
            return i - limit
    return None


def _team_checks(team, home, away):
    errors = []
    bye = [not (h or a) for h, a in zip(home, away)]
    for start, step, label, totals, home_bye_max in ((0, 1, 'season', (8, 8, 2), 4), (1, 2, 'weekend', (4, 4, 1), 3)):
        h, a, b = home[start::step], away[start::step], bye[start::step]
        for values, target, kind in zip((h, a, b), totals, ('home games', 'away games', 'byes')):
            if sum(values) != target:
                errors.append(f'{team} has {sum(values)} {label} {kind} and requires {target}.')
        away_bye = [x or y for x, y in zip(a, b)]
        home_bye = [x or y for x, y in zip(h, b)]
        for values, limit, kind in ((a, 2, 'away'), (h, 2, 'home'), (away_bye, 3, 'away or bye'), (home_bye, home_bye_max, 'home or bye')):
            index = _first_run(values, limit)
            if index is not None:
                s = start + step * index + 1
                errors.append(f'{team} exceeds {limit} consecutive {label} dates with {kind} status starting in slot {s}.')
    if sum(bool(home[i]) or bye[i] for i in range(1, 10, 2)) < 2:
        errors.append(f'{team} needs two home or bye dates among the first five weekends.')
    if sum(away[16:18]) > 1:
        errors.append(f'{team} has more than one away game across slots 17 and 18.')
    return errors


def _meet(games, a, b):
    return (a, b) in games or (b, a) in games


def check_solution(data, solution):
    errors = _domain_errors(data)
    records = solution.get('scheduled_game') if isinstance(solution, dict) else None
    if not isinstance(records, (list, tuple)):
        return errors + ['scheduled_game must be a sparse list of away team, home team and slot triples.']
    games = {s: set() for s in range(1, 19)}
    visits = Counter()
    home = {t: [0] * 18 for t in _TEAMS}
    away = {t: [0] * 18 for t in _TEAMS}
    for i, row in enumerate(records, 1):
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            errors.append(f'Scheduled game {i} must have exactly three indices.')
            continue
        a, h, s = row
        if a not in _TEAMS or h not in _TEAMS or a == h or not _slot(s):
            errors.append(f'Scheduled game {i} {row!r} requires two distinct ACC teams and a valid date.')
            continue
        if (a, h) in games[s]:
            errors.append(f'The binary game entry for {a} at {h} in slot {s} occurs more than once.')
            continue
        games[s].add((a, h))
        visits[a, h] += 1
        away[a][s - 1] += 1
        home[h][s - 1] += 1

    for a, h in itertools.permutations(_TEAMS, 2):
        if visits[a, h] != 1:
            errors.append(f'{a} must visit {h} once and has {visits[a, h]} visits.')
    idle = {}
    for s, fixtures in games.items():
        idle[s] = set()
        for t in _TEAMS:
            appearances = home[t][s - 1] + away[t][s - 1]
            if appearances == 0:
                idle[s].add(t)
            if appearances > 1:
                errors.append(f'{t} plays {appearances} games in slot {s}.')
        if len(fixtures) != 4:
            errors.append(f'Slot {s} has {len(fixtures)} games and requires four.')
        if len(idle[s]) != 1:
            errors.append(f'Slot {s} has {len(idle[s])} byes and requires one.')
    for first, second in _MIRRORS:
        if {(h, a) for a, h in games[first]} != games[second]:
            errors.append(f'Slots {first} and {second} must contain the same matchups with venues reversed.')
        if idle[first] != idle[second]:
            errors.append(f'Slots {first} and {second} must give the same team the bye.')
    for t in _TEAMS:
        errors.extend(_team_checks(t, home[t], away[t]))
        hosts = ('Duke', 'UNC')
        opponents = ('Duke', 'UNC', 'Wake')
        if t not in hosts:
            counts = [sum((t, h) in games[s] for h in hosts) for s in range(1, 19)]
            for i in range(17):
                if sum(counts[i:i + 2]) > 1:
                    errors.append(f'{t} visits Duke or UNC more than once in slots {i + 1} through {i + 2}.')
        if t not in opponents:
            counts = [sum((t, u) in games[s] for u in opponents) + sum((u, t) in games[s] for u in opponents) for s in range(1, 19)]
            for i in range(16):
                if sum(counts[i:i + 3]) > 2:
                    errors.append(f'{t} plays Duke, UNC or Wake more than twice in slots {i + 1} through {i + 3}.')

    if sum(_meet(games[18], a, b) for a, b in _RIVALS) < 3:
        errors.append('Slot 18 requires at least three rival games.')
    for a, b in _RIVALS:
        if a not in idle[18] and b not in idle[18] and not _meet(games[18], a, b):
            errors.append(f'Active rivals {a} and {b} must meet in slot 18.')
    for a, b in _FEBRUARY:
        if not any(_meet(games[s], a, b) for s in range(11, 19)):
            errors.append(f'{a} and {b} must meet at least once in February.')
    for s, a, b in _FIXED:
        if not _meet(games[s], a, b):
            errors.append(f'{a} and {b} must meet in slot {s}.')
    for t, s, allowed in _ALLOWED:
        h, a = home[t][s - 1], away[t][s - 1]
        if ((h and 'H' not in allowed) or (a and 'A' not in allowed)
                or (not h and not a and 'B' not in allowed)):
            errors.append(f'{t} violates the slot {s} commitment permitting only {allowed} status.')
    return errors


def solution_objective(data, solution):
    return 0.0


def _expand(word):
    calendar = ['B'] * 18
    reverse = {'H': 'A', 'A': 'H', 'B': 'B'}
    for letter, (s, r) in zip(word, _MIRRORS):
        calendar[s - 1] = letter
        calendar[r - 1] = reverse[letter]
    return ''.join(calendar)


def _assign_patterns(rng):
    calendars = [_expand(word) for word in _START_WORDS]
    choices = {t: [p for p in calendars if all(p[s - 1] in allowed for u, s, allowed in _ALLOWED if u == t)] for t in _TEAMS}
    for options in choices.values():
        rng.shuffle(options)
    order = sorted(_TEAMS, key=lambda t: len(choices[t]))
    assigned = {}

    def compatible(a, b, s):
        return a not in assigned or b not in assigned or {assigned[a][s - 1], assigned[b][s - 1]} == {'A', 'H'}

    def visit(i):
        if i == len(order):
            yield dict(assigned)
            return
        t = order[i]
        for pattern in choices[t]:
            if pattern in assigned.values():
                continue
            assigned[t] = pattern
            fixed_ok = all(compatible(a, b, s) for s, a, b in _FIXED)
            rivals_ok = all(compatible(a, b, 18) or 'B' in (assigned[a][-1], assigned[b][-1]) for a, b in _RIVALS)
            if fixed_ok and rivals_ok:
                yield from visit(i + 1)
            del assigned[t]

    yield from visit(0)


def _complete(patterns, rng):
    domains = {}
    rivals = {frozenset(pair) for pair in _RIVALS}
    february = {frozenset(pair) for pair in _FEBRUARY}
    for a, b in itertools.combinations(_TEAMS, 2):
        pair = frozenset((a, b))
        required = [s for s, u, v in _FIXED if pair == {u, v}]
        if pair in rivals and 'B' not in (patterns[a][-1], patterns[b][-1]):
            required.append(18)
        options = []
        for p, (s, r) in enumerate(_MIRRORS):
            if {patterns[a][s - 1], patterns[b][s - 1]} != {'H', 'A'}:
                continue
            if any(date not in (s, r) for date in required) or (pair in february and r < 11):
                continue
            options.append(p)
        if not options:
            return
        rng.shuffle(options)
        domains[a, b] = options
    pairs = list(domains)
    rng.shuffle(pairs)
    busy = {t: set() for t in _TEAMS}
    chosen = []

    def visit(remaining):
        if not remaining:
            yield tuple(sorted(chosen))
            return
        best = None
        options = None
        for a, b in remaining:
            free = [p for p in domains[a, b] if p not in busy[a] and p not in busy[b]]
            if not free:
                return
            if options is None or len(free) < len(options):
                best, options = (a, b), free
        a, b = best
        rest = [pair for pair in remaining if pair != best]
        for p in options:
            s, r = _MIRRORS[p]
            visitor, host = (a, b) if patterns[a][s - 1] == 'A' else (b, a)
            chosen.extend(((visitor, host, s), (host, visitor, r)))
            busy[a].add(p)
            busy[b].add(p)
            yield from visit(rest)
            busy[a].remove(p)
            busy[b].remove(p)
            del chosen[-2:]

    yield from visit(pairs)


def random_solutions(data, seed, count):
    if count <= 0 or _domain_errors(data):
        return []
    rng = random.Random(seed)
    pool = []
    for patterns in _assign_patterns(rng):
        for games in _complete(patterns, rng):
            candidate = {'scheduled_game': [list(game) for game in games]}
            if not check_solution(data, candidate):
                pool.append(frozenset(games))
    pool = sorted(set(pool), key=lambda games: tuple(sorted(games)))
    rng.shuffle(pool)
    result = []
    distance = {games: 72 for games in pool}
    while pool and len(result) < count:
        chosen = max(pool, key=distance.get)
        pool.remove(chosen)
        result.append({'scheduled_game': [list(game) for game in sorted(chosen, key=lambda x: (x[2], x[0], x[1]))]})
        for games in pool:
            distance[games] = min(distance[games], len(games - chosen))
    return result