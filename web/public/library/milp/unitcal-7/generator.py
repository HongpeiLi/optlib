import math
import random
import pyscipopt
from pyscipopt import quicksum


parameter_schema = [
    {'name': 'num_resources', 'type': 'integer', 'default': 17, 'minimum': 4, 'maximum': 136, 'role': 'size', 'description': 'Number of schedulable generators and purchase transactions.'},
    {'name': 'reserve_share', 'type': 'number', 'default': 0.055, 'minimum': 0.03, 'maximum': 0.06, 'role': 'difficulty', 'description': 'Required spinning reserve as a fraction of hourly net load.'}
]

DATA_FIELDS = {
    'num_resources': 'Count of schedulable resources, indexed by g in fleet order.',
    'num_hours': 'Count of consecutive one-hour periods, indexed by t from zero.',
    'resource_types': 'Supply technology or purchase classification by resource g.',
    'pond_hydro_output_mw': 'Externally scheduled pond hydro output in MW by hour t.',
    'net_load_mw': 'Demand remaining after base generation and pond hydro, in MW by hour t.',
    'spinning_reserve_requirement_mw': 'Required spinning reserve from schedulable resources, in MW by hour t.',
    'minimum_output_mw': 'Minimum active generation or purchase in MW by resource g.',
    'maximum_output_mw': 'Maximum active generation or purchase in MW by resource g.',
    'spinning_capacity_mw': 'Maximum eligible spinning reserve while online, in MW by resource g.',
    'ramp_up_mw_per_hour': 'Maximum dispatch increase in MW per hour by resource g.',
    'ramp_down_mw_per_hour': 'Maximum dispatch decrease in MW per hour by resource g.',
    'minimum_up_hours': 'Minimum online run following startup, in whole hours by resource g.',
    'minimum_down_hours': 'Minimum offline run following shutdown, in whole hours by resource g.',
    'initial_state_hours': 'Signed consecutive hours in the preceding state by resource g, positive online and negative offline.',
    'initial_output_mw': 'Dispatch immediately before hour zero, in MW by resource g.',
    'operating_cost_curves': 'By g, fixed_cost_at_minimum is dollars/hour at minimum active output, breakpoints_mw lists four increasing MW levels, and marginal_costs lists dollars/MWh on the three intervals in order.',
    'startup_cost': 'Dollars per offline-to-online transition by resource g.',
    'shutdown_cost': 'Dollars per online-to-offline transition by resource g.',
    'ramping_cost': 'Dollars per MW of absolute dispatch change by resource g.',
    'gross_load_mw': 'System demand before external generation, in MW by hour t.',
    'base_output_mw': 'Constant external generation in MW, ordered qualified facilities, nuclear, run-of-river hydro.',
    'pond_capacity_mw': 'Maximum hourly pond hydro output in MW.',
    'pond_energy_mwh': 'Available pond hydro energy over the week in MWh.',
    'daily_peaks': 'By day, morning and afternoon dimensionless bell amplitudes followed by their respective center hours measured from midnight.',
    'pond_level_mw': 'Weekly peak-shaving threshold applied to demand after constant external generation, in MW.',
    'offer_factor': 'Dimensionless multiplier of the archetype operating cost by resource g.',
    'running_charge': 'Steam running charge before offer scaling in dollars/hour by resource g, zero for other resources.',
    'nominal_ramps': 'By resource g, nominal rise and fall rates in MW/hour before adjustment to the planted dispatch.'
}

SOLUTION_FIELDS = {
    'committed': 'Binary status by resource g and hour t, one for an online generator or active purchase.',
    'dispatch_mw': 'Generation or scheduled purchase in MW by resource g and hour t.',
    'spinning_reserve_mw': 'Unused online capacity scheduled as spinning reserve in MW by resource g and hour t.'
}

# Technology, maximum MW, minimum MW, startup dollars, up hours, down hours, segment prices.
FLEET = [
    ['coal_steam', 1000, 250, 100000, 120, 48, [10, 12.88, 14.88]],
    ['gas_steam', 330, 50, 15000, 6, 3, [14.88, 21.0471, 37.51]],
    ['combustion_turbine', 1000, 0, 0, 1, 1, [37.51, 45, 60]],
    ['fixed_price_purchase', 500, 0, 0, 1, 1, [17.5, 17.5, 17.5]],
    ['gas_steam', 750, 50, 15000, 24, 48, [14.88, 21.0471, 37.51]],
    ['gas_steam', 330, 50, 15000, 6, 3, [14.88, 21.0471, 37.51]],
    ['gas_steam', 340, 85, 15000, 6, 3, [14.88, 21.0471, 37.51]],
    ['fixed_price_purchase', 500, 0, 0, 1, 1, [30, 30, 30]]
]


def _week(rng, capacity):
    scale = capacity / 4750
    peaks = []
    shape = []
    for day in range(7):
        peak = [0.55 * rng.uniform(0.9, 1.1), rng.uniform(0.9, 1.1), rng.uniform(8, 10), rng.uniform(16, 18)]
        peaks.append(peak)
        morning, afternoon, first, second = peak
        for hour in range(24):
            shape.append(morning * math.exp(-0.5 * ((hour-first)/3)**2) + afternoon * math.exp(-0.5 * ((hour-second)/4)**2))
    low, high = min(shape), max(shape)
    x = [(s-low)/(high-low) for s in shape]
    target = (1178861 - 168*4990) / 4759
    # Transform (0,1) onto all positive exponents for bounded bisection.
    left, right = 0.0, 1.0
    for step in range(52):
        mid = (left + right) / 2
        exponent = mid / (1-mid)
        if math.fsum(s**exponent for s in x) > target:
            left = mid
        else:
            right = mid
    gross = [scale * (4990 + 4759*s**exponent) for s in x]
    base = [1000*scale, 2000*scale, 900*scale]
    pre_pond = [load - sum(base) for load in gross]
    limit = 1500*scale
    level = rng.uniform(0.85*capacity, 0.90*capacity)
    hydro = [min(limit, max(0.0, load-level)) for load in pre_pond]
    return {'num_hours': 168, 'daily_peaks': peaks, 'gross_load_mw': gross,
            'base_output_mw': base, 'pond_capacity_mw': limit, 'pond_level_mw': level,
            'pond_energy_mwh': math.fsum(hydro), 'pond_hydro_output_mw': hydro,
            'net_load_mw': [load-h for load, h in zip(pre_pond, hydro)]}


def generate_data(seed: int, profile: dict) -> dict:
    rng = random.Random(seed)
    count = int(profile['num_resources'])
    share = float(profile['reserve_share'])
    fleet = [FLEET[g % len(FLEET)] for g in range(count)]
    capacity = sum(row[1] for row in fleet)
    floor = sum(row[2] for row in fleet)
    data = _week(rng, capacity)
    hours = data['num_hours']
    load = data['net_load_mw']
    requirement = [share * value for value in load]
    data.update({'num_resources': count, 'resource_types': [row[0] for row in fleet],
                 'maximum_output_mw': [row[1] for row in fleet], 'minimum_output_mw': [row[2] for row in fleet],
                 'startup_cost': [row[3] for row in fleet], 'shutdown_cost': [0.1*row[3] for row in fleet],
                 'minimum_up_hours': [row[4] for row in fleet], 'minimum_down_hours': [row[5] for row in fleet],
                 'spinning_reserve_requirement_mw': requirement})
    for field in ['spinning_capacity_mw', 'ramp_up_mw_per_hour', 'ramp_down_mw_per_hour',
                  'initial_output_mw', 'initial_state_hours', 'operating_cost_curves', 'ramping_cost',
                  'offer_factor', 'running_charge', 'nominal_ramps']:
        data[field] = []
    committed = [[1]*hours for g in range(count)]
    dispatch = []
    available = []
    fraction = [(value-floor)/(capacity-floor) for value in load]
    for kind, maximum, minimum, startup, up, down, rates in fleet:
        steam = kind in ['coal_steam', 'gas_steam']
        thermal = kind != 'fixed_price_purchase'
        factor = rng.uniform(0.95, 1.05) if thermal else 1.0
        charge = rng.uniform(1000, 2437.5) if steam else 0.0
        span = maximum - minimum
        data['offer_factor'].append(factor)
        data['running_charge'].append(charge)
        data['operating_cost_curves'].append({
            'fixed_cost_at_minimum': factor * (minimum*rates[0] + charge),
            'breakpoints_mw': [minimum, minimum+span/3, minimum+2*span/3, maximum],
            'marginal_costs': [factor*a for a in rates]})
        spin = max(100, math.ceil(0.10*span)) if thermal else 0
        output = [minimum + span*q for q in fraction]
        dispatch.append(output)
        available.append([min(spin, maximum-p) for p in output])
        changes = [b-a for a, b in zip(output, output[1:])]
        nominal = [rng.choice([75, 150, 180, 300]) for direction in range(2)] if steam else [maximum, maximum]
        data['nominal_ramps'].append(nominal)
        data['ramp_up_mw_per_hour'].append(max(nominal[0], minimum, math.ceil(max(changes))))
        data['ramp_down_mw_per_hour'].append(max(nominal[1], minimum, math.ceil(-min(changes))))
        data['spinning_capacity_mw'].append(spin)
        data['initial_state_hours'].append(rng.randint(1, up))
        data['initial_output_mw'].append(output[0])
        data['ramping_cost'].append(1 if steam else 0)
    totals = [math.fsum(column) for column in zip(*available)]
    reserve = [[headroom * requirement[t] / totals[t] for t, headroom in enumerate(row)] for row in available]
    data['feasibility_witness'] = model_from_solution(data, {'committed': committed, 'dispatch_mw': dispatch, 'spinning_reserve_mw': reserve})
    return data


def _cost_levels(curve):
    breaks = curve['breakpoints_mw']
    levels = [curve['fixed_cost_at_minimum']]
    for k, rate in enumerate(curve['marginal_costs']):
        levels.append(levels[-1] + rate*(breaks[k+1]-breaks[k]))
    return levels


def build_model(data: dict) -> pyscipopt.Model:
    model = pyscipopt.Model('CaliforniaWeek')
    hours = data['num_hours']
    supply = [[] for t in range(hours)]
    spinning = [[] for t in range(hours)]
    costs = []
    for g in range(data['num_resources']):
        minimum = data['minimum_output_mw'][g]
        maximum = data['maximum_output_mw'][g]
        spin = data['spinning_capacity_mw'][g]
        up = data['minimum_up_hours'][g]
        down = data['minimum_down_hours'][g]
        history = data['initial_state_hours'][g]
        initial = int(history > 0)
        residual = max(0, (up if initial else down) - abs(history))
        prev_u = initial
        prev_p = data['initial_output_mw'][g]
        curve = data['operating_cost_curves'][g]
        levels = _cost_levels(curve)
        starts, stops = [], []
        for t in range(hours):
            idx = f'_{g}_{t}'
            u = model.addVar(name='u'+idx, vtype='B', lb=initial if t < residual else 0, ub=initial if t < residual else 1)
            v = model.addVar(name='v'+idx, vtype='C', lb=0, ub=1)
            w = model.addVar(name='w'+idx, vtype='C', lb=0, ub=1)
            p = model.addVar(name='p'+idx, vtype='C', lb=0, ub=maximum)
            r = model.addVar(name='r'+idx, vtype='C', lb=0, ub=spin)
            c = model.addVar(name='c'+idx, vtype='C', lb=0, ub=levels[-1])
            d = model.addVar(name='d'+idx, vtype='C', lb=0, ub=maximum)
            starts.append(v)
            stops.append(w)
            supply[t].append(p)
            spinning[t].append(r)
            model.addCons(p >= minimum*u, name='minimum'+idx)
            model.addCons(p+r <= maximum*u, name='headroom'+idx)
            model.addCons(r <= spin*u, name='eligibility'+idx)
            model.addCons(u-prev_u == v-w, name='transition'+idx)
            model.addCons(quicksum(starts[max(0,t-up+1):]) <= u, name='uptime'+idx)
            model.addCons(quicksum(stops[max(0,t-down+1):]) <= 1-u, name='downtime'+idx)
            change = p-prev_p
            model.addCons(change <= data['ramp_up_mw_per_hour'][g], name='rise'+idx)
            model.addCons(-change <= data['ramp_down_mw_per_hour'][g], name='fall'+idx)
            model.addCons(d >= change, name='movement'+idx+'_0')
            model.addCons(d >= -change, name='movement'+idx+'_1')
            for k, rate in enumerate(curve['marginal_costs']):
                intercept = levels[k] - rate*curve['breakpoints_mw'][k]
                model.addCons(c >= rate*p + intercept*u, name=f'operating{idx}_{k}')
            costs.append(c + data['startup_cost'][g]*v + data['shutdown_cost'][g]*w + data['ramping_cost'][g]*d)
            prev_u, prev_p = u, p
    for t in range(hours):
        model.addCons(quicksum(supply[t]) == data['net_load_mw'][t], name=f'balance_{t}')
        model.addCons(quicksum(spinning[t]) >= data['spinning_reserve_requirement_mw'][t], name=f'reserve_{t}')
    model.setObjective(quicksum(costs), 'minimize')
    return model


def solution_from_model(data, values) -> dict:
    result = {}
    for field, prefix in [('committed', 'u'), ('dispatch_mw', 'p'), ('spinning_reserve_mw', 'r')]:
        rows = []
        for g in range(data['num_resources']):
            row = [float(values[f'{prefix}_{g}_{t}']) for t in range(data['num_hours'])]
            rows.append([round(x) for x in row] if prefix == 'u' else row)
        result[field] = rows
    return result


def model_from_solution(data, solution) -> dict:
    values = {}
    for g in range(data['num_resources']):
        prev_u = int(data['initial_state_hours'][g] > 0)
        prev_p = data['initial_output_mw'][g]
        curve = data['operating_cost_curves'][g]
        levels = _cost_levels(curve)
        for t in range(data['num_hours']):
            idx = f'_{g}_{t}'
            u = solution['committed'][g][t]
            p = solution['dispatch_mw'][g][t]
            values['u'+idx] = u
            values['p'+idx] = p
            values['r'+idx] = solution['spinning_reserve_mw'][g][t]
            values['v'+idx] = max(0, u-prev_u)
            values['w'+idx] = max(0, prev_u-u)
            values['d'+idx] = abs(p-prev_p)
            values['c'+idx] = max(levels[k]*u + rate*(p-curve['breakpoints_mw'][k]*u) for k, rate in enumerate(curve['marginal_costs']))
            prev_u, prev_p = u, p
    return values
