import itertools
import math
import random


OBJECTIVE_SENSE = 'maximize'


def _integer_id(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _finite_number(value):
    return isinstance(value, int) or (isinstance(value, float) and math.isfinite(value))


def _close(a, b):
    scale = max(abs(a), abs(b))
    return abs(a - b) <= 1e-6 + 1e-6 * scale


def _layout(data):
    if not isinstance(data, dict):
        return None
    n = data.get('crew_count')
    m = data.get('shift_count')
    order = data.get('shift_order')
    if not _integer_id(n) or n < 5 or not _integer_id(m) or m < 3:
        return None
    if not isinstance(order, (list, tuple)) or len(order) != m:
        return None
    if not all(_integer_id(t) and 0 <= t < m for t in order) or len(set(order)) != m:
        return None
    return n, m, order


def check_objects(data):
    errors = []
    for field, size in [('w2', 2), ('w3', 3)]:
        teams = data.get(field) if isinstance(data, dict) else None
        if not isinstance(teams, (list, tuple)):
            errors.append(f'{field} must contain a list of watch teams.')
            continue
        n = data.get('crew_count')
        seen = set()
        for index, members in enumerate(teams):
            name = f'{field}[{index}]'
            if not isinstance(members, (list, tuple)) or len(members) != size:
                errors.append(f'{name} must contain exactly {size} members.')
                continue
            if not _integer_id(n) or not all(_integer_id(i) and 1 <= i <= n for i in members):
                errors.append(f'{name} must contain identifiers from the declared crew.')
                continue
            team = tuple(members)
            if any(a >= b for a, b in zip(team, team[1:])):
                errors.append(f'{name} must list distinct members in increasing order.')
            elif team in seen:
                errors.append(f'{name} repeats team {team}, which must be represented once.')
            else:
                seen.add(team)
    return errors


def check_solution(data, solution):
    layout = _layout(data)
    if layout is None:
        return ['The counts and chronological shift identifiers must define all members and positions used by the schedule.']
    n, m, order = layout
    if not isinstance(solution, dict):
        return ['The solution must contain on_watch and shifts_per_member.']
    errors = []
    k = solution.get('shifts_per_member')
    valid_k = _finite_number(k) and -1 <= k <= m + 1 and _close(k, round(k)) and round(k) >= 0
    if not valid_k:
        errors.append('shifts_per_member must be a nonnegative integer consistent with the trip length.')
    matrix = solution.get('on_watch')
    if not isinstance(matrix, (list, tuple)) or len(matrix) != n:
        return errors + [f'on_watch must have exactly {n} member rows.']
    rows = []
    for i, row in enumerate(matrix, 1):
        if not isinstance(row, (list, tuple)) or len(row) != m:
            errors.append(f'Member {i} must have exactly {m} shift entries.')
            continue
        active = set()
        for t, value in enumerate(row):
            if _finite_number(value) and -1 <= value <= 2:
                if _close(value, 0):
                    continue
                if _close(value, 1):
                    active.add(t)
                    continue
            errors.append(f'on_watch for member {i} at shift {t} must be binary.')
        rows.append(active)
    if len(rows) != n or any(message.startswith('on_watch for') for message in errors):
        return errors
    for t in order:
        size = sum(t in row for row in rows)
        if size < 2 or size > 3:
            errors.append(f'Shift {t} has {size} members and requires two or three.')
    for i, j in itertools.combinations(range(n), 2):
        if rows[i].isdisjoint(rows[j]):
            errors.append(f'Members {i + 1} and {j + 1} must share at least one watch.')
    for i, active in enumerate(rows, 1):
        if valid_k and not _close(len(active), k):
            errors.append(f'Member {i} stands {len(active)} watches and must stand {k}.')
        for p, t in enumerate(order):
            if t in active and order[(p + 1) % m] in active:
                errors.append(f'Member {i} stands consecutive watches starting at position {p}.')
            if sum(order[(p + d) % m] in active for d in range(6)) > 2:
                errors.append(f'Member {i} exceeds two watches in the six shifts starting at position {p}.')
    for p, members in [(1, (1, 2, 3)), (2, (4, 5))]:
        for i in members:
            if order[p] not in rows[i - 1]:
                errors.append(f'Member {i} must stand watch at chronological position {p}.')
    return errors


def solution_objective(data, solution):
    return float(solution['shifts_per_member'])


def _roster_pattern(n, m):
    days, remainder = divmod(m, 4)
    if remainder:
        return None
    if n == 8 and days >= 5:
        # Four rotations of this five-watch block cover all member pairs.
        block = [(1, 5, 6), (0, 3), (2, 4), (5, 7), (1, 3, 4)]
        teams = []
        for rotation in range(4):
            for team in block:
                teams.append(tuple(i - i % 4 + (i + rotation) % 4 for i in team))
        teams.extend([(1, 3), (0, 5), (4, 6), (2, 7)] * (days - 5))
        return teams
    if n == 12 and days >= 14:
        # Rotate eleven seats among four watches. Member zero takes the first watch.
        seat_watch = (0, 0, 1, 1, 2, 2, 3, 3, 3, 2, 1)
        teams = []
        for day in range(days):
            groups = [[0], [], [], []]
            for seat in range(11):
                watch = seat_watch[(seat + min(day, 10)) % 11]
                groups[watch].append(seat + 1)
            if 11 <= day < 14:
                for group in groups:
                    group.pop(day - 11)
            teams.extend(groups)
        return teams
    return None


def _rest_ok(active, m):
    positions = sorted(active)
    extended = positions + [p + m for p in positions] + [p + 2 * m for p in positions]
    return all(extended[j + 1] - p >= 2 and extended[j + 2] - p >= 6
               for j, p in enumerate(positions))


def _penalty(rows, m):
    sizes = [0] * m
    for row in rows:
        for p in row:
            sizes[p] += 1
    staffing = sum(max(0, 2 - s, s - 3) for s in sizes)
    missing_pairs = sum(a.isdisjoint(b) for a, b in itertools.combinations(rows, 2))
    return staffing + missing_pairs


def _search_roster(n, m, rng):
    # At least one watch is a triple. Each watch gives a member at most two partners.
    low = max((2 * m + n) // n, n // 2)
    high = min(m // 3, 3 * m // n)
    if low > high:
        return None
    for attempt in range(12):
        k = rng.randint(low, high)
        base = [j * m // k for j in range(k)]
        rows = []
        for i in range(n):
            offset = rng.randrange(m)
            rows.append({(p + offset) % m for p in base})
        score = _penalty(rows, m)
        for step in range(4001):
            if score == 0:
                return [[i for i in range(n) if p in rows[i]] for p in range(m)]
            i = rng.randrange(n)
            old = rows[i]
            if rng.random() < 0.25:
                offset = rng.randrange(1, m)
                new = {(p + offset) % m for p in old}
            else:
                destination = rng.randrange(m)
                if destination in old:
                    continue
                new = (old - {rng.choice(sorted(old))}) | {destination}
                if not _rest_ok(new, m):
                    continue
            rows[i] = new
            candidate = _penalty(rows, m)
            temperature = 0.1 + 0.9 * (1 - step / 4000)
            if candidate <= score or rng.random() < math.exp((score - candidate) / temperature):
                score = candidate
            else:
                rows[i] = old
    return None


def random_solutions(data, seed, count):
    layout = _layout(data)
    if count <= 0 or layout is None:
        return []
    n, m, order = layout
    rng = random.Random(seed)
    teams = _roster_pattern(n, m)
    if teams is None:
        teams = _search_roster(n, m, rng)
    if teams is None:
        return []
    triples = [p for p, team in enumerate(teams) if len(team) == 3]
    results = []
    seen = set()
    for attempt in range(20 * count):
        start = rng.choice(triples)
        direction = rng.choice((-1, 1))
        first = list(teams[start])
        second = rng.sample(teams[(start + direction) % m], 2)
        rng.shuffle(first)
        remaining = sorted(set(range(n)).difference(first, second))
        rng.shuffle(remaining)
        row_of = {member: row for row, member in enumerate(first + second + remaining)}
        matrix = [[0] * m for i in range(n)]
        for delta in range(m):
            t = order[(1 + delta) % m]
            for member in teams[(start + direction * delta) % m]:
                matrix[row_of[member]][t] = 1
        key = tuple(bytes(row) for row in matrix)
        if key in seen:
            continue
        solution = {'on_watch': matrix, 'shifts_per_member': sum(matrix[0])}
        if not check_solution(data, solution):
            results.append(solution)
            seen.add(key)
            if len(results) == count:
                break
    return results