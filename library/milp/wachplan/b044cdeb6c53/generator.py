import itertools
import math
import pyscipopt


DATA_FIELDS = {
    'crew_count': 'Number of people on the trip, with member identifiers 1 through crew_count.',
    'shift_count': 'Number of watch slots on the trip, with fixed shift identifiers 0 through shift_count - 1.',
    'shift_order': 'shift_order[p] is the shift identifier at chronological position p, starting at zero and wrapping after the last position.',
    'w2': 'w2[a] lists the two member identifiers of eligible team a in increasing order, with teams in lexicographic order.',
    'w3': 'w3[a] lists the three member identifiers of eligible team a in increasing order, with teams in lexicographic order.'
}

SOLUTION_FIELDS = {
    'on_watch': 'on_watch[i-1][t] is 1 if member i stands the watch with fixed shift identifier t and 0 otherwise.',
    'shifts_per_member': 'Common number of watches stood by each crew member over the trip, measured in watches per person.'
}


def _shift_order(m, rank):
    remaining = list(range(2, m))
    order = [0, 1]
    while remaining:
        index, rank = divmod(rank, math.factorial(len(remaining) - 1))
        order.append(remaining.pop(index))
    return order


def _short_roster(days):
    # Temporary identifiers 0 through 3 represent group A, and 4 through 7 represent group B.
    motif = [[1, 5, 6], [0, 3], [2, 4], [5, 7], [1, 3, 4]]
    roster = []
    for step in range(4):
        for team in motif:
            roster.append([4 * (i // 4) + (i + step) % 4 for i in team])
    for day in range(5, days):
        roster.extend([[1, 3], [0, 5], [4, 6], [2, 7]])
    return roster


def _long_roster(days):
    seat_group = [0, 0, 1, 1, 2, 2, 3, 3, 3, 2, 1]
    roster = []
    for day in range(days):
        groups = [[0], [], [], []]
        rotation = min(day, 10)
        for seat in range(11):
            groups[seat_group[(seat + rotation) % 11]].append(seat + 1)
        if 11 <= day <= 13:
            for group in groups:
                group.pop(day - 11)
        roster.extend(groups)
    return roster


def _team_prefix(team):
    family = 'ytwo' if len(team) == 2 else 'ythree'
    return family + '_' + '_'.join(str(i) for i in team)


def generate_data(seed: int, profile: dict) -> dict:
    days = int(profile['trip_days'])
    m = 4 * days
    n = 8 if days < 14 else 12
    crew = range(1, n + 1)
    data = {
        'crew_count': n,
        'shift_count': m,
        'shift_order': _shift_order(m, seed),
        'w2': [list(team) for team in itertools.combinations(crew, 2)],
        'w3': [list(team) for team in itertools.combinations(crew, 3)]
    }
    roster = _short_roster(days) if n == 8 else _long_roster(days)
    member_order = sorted(roster[0]) + sorted(roster[1])[:2]
    member_order = member_order + [i for i in range(n) if i not in member_order]
    on_watch = [[0] * m for i in crew]
    for p, team in enumerate(roster):
        t = data['shift_order'][(p + 1) % m]
        for member in team:
            on_watch[member_order.index(member)][t] = 1
    solution = {'on_watch': on_watch, 'shifts_per_member': sum(on_watch[0])}
    data['feasibility_witness'] = model_from_solution(data, solution)
    return data


def build_model(data: dict) -> pyscipopt.Model:
    n, m = data['crew_count'], data['shift_count']
    crew, shifts = range(1, n + 1), range(m)
    order = data['shift_order']
    teams = data['w2'] + data['w3']
    model = pyscipopt.Model('wachplan')
    qsum = pyscipopt.quicksum
    x = {i: [model.addVar(name=f'x_{i}_{t}', vtype='B', lb=0, ub=1) for t in shifts] for i in crew}
    y = []
    for team in teams:
        prefix = _team_prefix(team)
        y.append([model.addVar(name=f'{prefix}_{t}', vtype='B', lb=0, ub=1) for t in shifts])
    k = model.addVar(name='k', vtype='I', lb=0, ub=min(m // 3, 3 * m // n))
    for t in shifts:
        staff = qsum(x[i][t] for i in crew)
        model.addCons(staff >= 2, name=f'minstaff_{t}')
        model.addCons(staff <= 3, name=f'maxstaff_{t}')
    for i in crew:
        containing = [a for a, team in enumerate(teams) if i in team]
        for t in shifts:
            model.addCons(x[i][t] == qsum(y[a][t] for a in containing), name=f'membership_{i}_{t}')
        for p in shifts:
            model.addCons(qsum(x[i][order[(p + h) % m]] for h in range(6)) <= 2, name=f'rest_{i}_{p}')
            model.addCons(x[i][order[p]] + x[i][order[(p + 1) % m]] <= 1, name=f'adjacent_{i}_{p}')
        model.addCons(qsum(x[i]) == k, name=f'equalwork_{i}')
    for i, j in data['w2']:
        together = [a for a, team in enumerate(teams) if i in team and j in team]
        model.addCons(qsum(y[a][t] for a in together for t in shifts) >= 1, name=f'meet_{i}_{j}')
    for i in range(1, 6):
        p = 1 if i <= 3 else 2
        model.addCons(x[i][order[p]] == 1, name=f'start_{i}')
    model.setObjective(k, 'maximize')
    return model


def solution_from_model(data, values) -> dict:
    on_watch = [[int(round(values[f'x_{i}_{t}'])) for t in range(data['shift_count'])]
                for i in range(1, data['crew_count'] + 1)]
    return {'on_watch': on_watch, 'shifts_per_member': int(round(values['k']))}


def model_from_solution(data, solution) -> dict:
    shifts = range(data['shift_count'])
    crew = range(1, data['crew_count'] + 1)
    on_watch = solution['on_watch']
    values = {'k': solution['shifts_per_member']}
    assigned = [[] for t in shifts]
    for i in crew:
        for t in shifts:
            value = on_watch[i - 1][t]
            values[f'x_{i}_{t}'] = value
            if value == 1:
                assigned[t].append(i)
    for team in data['w2'] + data['w3']:
        prefix = _team_prefix(team)
        for t in shifts:
            values[f'{prefix}_{t}'] = int(team == assigned[t])
    return values
