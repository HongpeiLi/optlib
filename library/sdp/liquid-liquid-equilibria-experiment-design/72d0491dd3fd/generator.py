import math
import numpy as np

DATA_FIELDS = {
    'components': 'Species names in component order, with water first.',
    'grid_subdivisions': 'Dimensionless number of equal mole-fraction intervals on each independent feed axis.',
    'candidate_mixtures': 'Z[i][j] is the initial mole fraction of component j in eligible experiment i, in lexicographic grid order.',
    'tau': 'tau[i][j] is the dimensionless directed NRTL interaction from component i to component j.',
    'alpha': 'alpha[i][j] is the dimensionless symmetric NRTL non-randomness parameter for components i and j.',
    'estimated_parameters': 'Dimensionless NRTL coordinates in sensitivity-column order, with one-based species numbers in their names.',
    'measured_components': 'One-based species identifiers in measurement order within each phase.',
    'criterion': 'A or E, the precision criterion for the entire experimental design.',
    'phase_compositions': 'Y[i][p][j] is the equilibrium mole fraction of component j in phase p of feed i, water-richer phase first.',
    'phase_fractions': 'beta[i] is the molar share of feed i in the water-richer phase.',
    'elemental_information': 'H[i][p][j][a][b] is unit-variance information from measured component position j in phase p of feed i about parameter positions a and b, in the original dimensionless coordinates.'
}
SOLUTION_FIELDS = {'design_weights': 'w_i is the dimensionless share of total experimental effort assigned to candidate_mixtures[i].'}

# Directed interval endpoints are integers in units of 2^-96.
_Q = 79228162514264337593543950336

def _interval(x):
    ends = x if isinstance(x, list) else [x, x]
    n, d = float(ends[0]).as_integer_ratio()
    p, q = float(ends[1]).as_integer_ratio()
    return [n * _Q // d, -(-p * _Q // q)]

def _add(x, y):
    return [x[0] + y[0], x[1] + y[1]]

def _neg(x):
    return [-x[1], -x[0]]

def _mul(x, y):
    products = [a*b for a in x for b in y]
    return [min(products) // _Q, -(-max(products) // _Q)]

def _exp_end(x, upper):
    assert abs(x) < 16 * _Q
    a = abs(x) // 32
    term = total = _Q
    for k in range(1, 33):
        term = term*a // (_Q*k)
        total += term
    # At argument at most 1/2, 96 units cover truncation, reduction and the Taylor remainder.
    high = upper != (x < 0)
    v = total + (96 if high else 0)
    for k in range(5):
        v = -(-v*v // _Q) if high else v*v // _Q
    if x >= 0:
        return v
    return -(-_Q**2 // v) if upper else _Q**2 // v

def _jet(v, t=0, a=0, mixed=0):
    return [_interval(x) for x in [v, t, a, mixed]]

def _plus(x, y):
    return [_add(a, b) for a, b in zip(x, y)]

def _minus(x, y):
    return _plus(x, [_neg(v) for v in y])

def _times(x, y):
    result = []
    for mask in range(4):
        total = [0, 0]
        for j in range(mask + 1):
            if (j & mask) == j:
                total = _add(total, _mul(x[j], y[mask-j]))
        result.append(total)
    return result

def _chain(x, v, first, second):
    return [v, _mul(first, x[1]), _mul(first, x[2]), _add(_mul(first, x[3]), _mul(second, _mul(x[1], x[2])))]

def _exp(x):
    v = [_exp_end(x[0][0], False), _exp_end(x[0][1], True)]
    return _chain(x, v, v, v)

def _inverse(x):
    lo, hi = x[0]
    assert lo > 0
    v = [_Q**2 // hi, -(-_Q**2 // lo)]
    square = _mul(v, v)
    return _chain(x, v, _neg(square), _mul(_add(v, v), square))

def _binary_map(t, b, alpha):
    one = _jet(1)
    g = _exp(_minus(_jet(0), _times(t, alpha)))
    h = _exp(_minus(_jet(0), _times(b, alpha)))
    def square(x):
        return _times(x, x)
    def activities(x, y):
        d = _inverse(_plus(x, _times(y, h)))
        e = _inverse(_plus(y, _times(x, g)))
        first = _plus(_times(b, square(_times(h, d))), _times(_times(t, g), square(e)))
        second = _plus(_times(t, square(_times(g, e))), _times(_times(b, h), square(d)))
        return _times(square(y), first), _times(square(x), second)
    def update(u, v):
        au = _minus(one, u)
        bv = _minus(one, v)
        a0, a1 = activities(au, u)
        b0, b1 = activities(v, bv)
        return [_times(bv, _exp(_minus(b1, a1))), _times(au, _exp(_minus(a0, b0)))]
    return update

def _binary(tau, alpha, second):
    # Minority fractions, tau_12 derivatives, alpha_12 derivatives and mixed derivatives.
    if second:
        bounds = [[[.000537,.000650],[-.000731,-.000488],[.00201,.00476],[-.00720,-.000184]], [[.00772,.00854],[.000926,.001157],[.0695,.0925],[.0145,.0238]]]
    else:
        bounds = [[[.000085,.000117],[-.000135,-.000072],[.000295,.00125],[-.00197,.00030]], [[.00237,.00276],[.000337,.000422],[.0204,.0312],[.00321,.00593]]]
    box = [_jet(*row) for row in bounds]
    domain = [.2485, .2485 + 2.0**-10]
    t, b = tau[0,1], tau[1,0]
    jac = _binary_map(_jet(t), _jet(b), _jet(domain))(_jet(bounds[0][0], 1), _jet(bounds[1][0], 0, 1))
    assert all(sum(max(map(abs, c)) for c in row[1:3]) < _Q for row in jac)
    image = _binary_map(_jet(t, 1), _jet(b), _jet(domain, 0, 1))(*box)
    assert all(l <= a <= b1 <= h for row, out in zip(box, image) for (l,h),(a,b1) in zip(row,out))
    deriv = _mul(_interval(4), _add(_mul(box[0][1], box[0][3]), _mul(box[1][1], box[1][3])))
    assert deriv[0] > 0
    update = _binary_map(_jet(t, 1), _jet(b), _jet(alpha[0,1], 0, 1))
    for k in range(64):
        box = update(*box)
    def middle(v):
        return (v[0]+v[1]) / (2*_Q)
    u, v = [middle(row[0]) for row in box]
    du, dv = [middle(row[1]) for row in box]
    exact = _mul(_interval(2), _add(_mul(box[0][1],box[0][1]), _mul(box[1][1],box[1][1])))
    emitted = _interval(math.fsum([du*du, du*du, dv*dv, dv*dv]))
    error = max(emitted[1]-exact[0], exact[1]-emitted[0])
    assert error * 2**42 < deriv[0]
    return np.array([1-u,u,0.0]), np.array([v,1-v,0.0]), np.array([[-du,du],[dv,-dv]])

def _lngamma(y, t, g):
    den = y @ g
    ell = (y @ (t*g)) / den
    return ell + np.sum(g*(t-ell[...,None,:])*(y/den)[...,None,:], axis=-1)

def _chart(mode, p, u, t, g):
    if mode == 0:
        # p is the component-2 share of nonwater material in the water-poor phase.
        l, n, v = np.exp(u)
        den = 1 + p*l + (1-p)*n
        a = np.array([1, p*l, (1-p)*n]) / den
        b = np.array([v, p, 1-p]) / (1+v)
        w = np.log((1+v)/den)
        residual = w + np.array([-u[2],u[0],u[1]]) + _lngamma(a,t,g) - _lngamma(b,t,g)
        return residual, a, b, (a[1]-b[1])/(a[0]-b[0])
    # Near the plait point p is half the water-fraction difference.
    c = np.array([u[0],u[1],1-u[0]-u[1]])
    e = np.array([1,u[2],-1-u[2]])
    C = g / (c @ g)
    ell = c @ (t*C)
    d = e @ C
    de = e @ (t*C) - ell*d
    v = e-c*d
    s = p*p
    R = 1/(1-s*d*d)
    r = s*(e/c)**2
    phi = np.empty_like(r)
    small = np.abs(r) < .001
    h = r[small]
    phi[small] = 1/3+h*(1/5+h*(1/7+h*(1/9+h*(1/11+h/13))))
    h = np.sqrt(r[~small])
    phi[~small] = (np.arctanh(h)/h-1)/r[~small]
    mu = (e/c)*(1+r*phi) + de*R + np.sum(C*R*((t-ell)*v-c*de+2*s*d*R*v*de), axis=1)
    tangent = -np.sum(e**3*phi/c**2 + 2*d*de*v*R**2)
    return np.array([mu[0]-mu[2],mu[1]-mu[2],tangent]), c+p*e, c-p*e, u[2]

def _jacobian(f, x):
    return np.column_stack([f(x+1e-24j*direction).imag/1e-24 for direction in np.eye(len(x))])

def _node(mode, p, start, t, g):
    def equations(x):
        return _chart(mode,p,x,t,g)[0]
    x = start.copy()
    with np.errstate(over='ignore', divide='ignore', invalid='ignore'):
        for iteration in range(24):
            f, a, b, slope = _chart(mode,p,x,t,g)
            norm = np.max(np.abs(f))
            if norm < 8e-14:
                return p, x, a, b, slope
            step = np.linalg.solve(_jacobian(equations,x), f)
            for backtrack in range(22):
                trial = x-step*0.5**backtrack
                if np.max(np.abs(equations(trial))) < norm:
                    x = trial
                    break
            else:
                break
    raise ArithmeticError('Coexistence continuation did not reach residual tolerance')

def _branches(t, g, second):
    end = .1 if second else 0.0
    x = np.array([-8.,-4.,-5.])
    nodes = []
    for i in range(41):
        p = ((40-i)+end*i)/40
        node = _node(0,p,x,t,g)
        nodes.append(node)
        x = node[1]
    branches = [(0,nodes)]
    if second:
        a, b, slope = nodes[-1][2:]
        mid = (a+b)/2
        x = np.array([mid[0],mid[1],slope])
        radius = (a[0]-b[0])/2
        tail = []
        for i in range(25):
            node = _node(1,radius*(24-i)/24,x,t,g)
            tail.append(node)
            x = node[1]
        branches.append((1,tail))
    return branches

def _cross(mode, left, right, f, t, g):
    fl, fr = f(left), f(right)
    for iteration in range(180):
        if abs(fl) < 4e-16:
            return left
        if abs(fr) < 4e-16:
            return right
        w = fl/(fl-fr) if iteration % 3 != 2 else .5
        p = left[0]+w*(right[0]-left[0])
        if p == left[0] or p == right[0]:
            return left if abs(fl) <= abs(fr) else right
        node = _node(mode,p,left[1]+w*(right[1]-left[1]),t,g)
        fn = f(node)
        if (fn > 0) == (fl > 0):
            left, fl = node, fn
        else:
            right, fr = node, fn
        if fn == 0:
            return node
    return left if abs(fl) <= abs(fr) else right

def _slice(water, branches, t, g):
    segments = []
    for mode, nodes in branches:
        for left, right in zip(nodes,nodes[1:]):
            a, b = right[2:4]
            if a[0] <= water or b[0] >= water:
                side = 2 if a[0] <= water else 3
                cloud = _cross(mode,left,right,lambda v: v[side][0]-water,t,g)
                segments.append((mode,left,cloud))
                return segments
            segments.append((mode,left,right))
    return segments

def _response(a, b, beta, active, t, g, tc, gc):
    free = active[:-1]
    basis = np.eye(3)[:,free] - np.eye(3)[:,[active[-1]]]
    def gradient(y):
        def chemical(increment):
            x = y+basis@increment
            return np.log(x[active])+_lngamma(x,t,g)[active]
        return _jacobian(chemical,np.zeros(len(free)))
    top = np.column_stack([gradient(a),-gradient(b),np.zeros(len(active))])
    eye = np.eye(len(free))
    bottom = np.column_stack([beta*eye,(1-beta)*eye,(a-b)[free]])
    rhs = ((_lngamma(b,tc,gc)-_lngamma(a,tc,gc)).imag/1e-24)[:,active].T
    solution = np.linalg.solve(np.vstack([top,bottom]),np.vstack([rhs,np.zeros((len(free),len(tc)))]))
    n = len(free)
    return np.stack([(basis@solution[:n])[:2],(basis@solution[n:2*n])[:2]])

def generate_data(seed: int, profile: dict) -> dict:
    example = int(profile['example'])
    fifth = int(profile['feed_intervals_per_fifth'])
    m = 5*fifth
    second = example == 2
    components = ['water','trichloroethylene','acetone'] if second else ['water','toluene','aniline']
    t = np.array([[0,5.98775,1.38800],[3.60977,0,-.19920],[.75701,-.20102,0]]) if second else np.array([[0,7.77063,4.81462],[4.93035,0,1.59806],[1.27932,.03509,0]])
    # The symmetric alpha_12 perturbation is the synthetic nominal-condition variation.
    a12 = .2485 + ((65537*seed) % 2147483648)*2.0**-41
    a13 = .3 if second else .3412
    alpha = np.array([[0,a12,a13],[a12,0,.3],[a13,.3,0]])
    pairs = [(i,j) for i in range(3) for j in range(3) if i != j]
    coords = [('tau',i,j) for i,j in pairs]
    if example == 3:
        coords.extend(('alpha',i,j) for i,j in pairs if i < j)
    names = [f'{kind}_{i+1}{j+1}' for kind,i,j in coords]
    tc = np.repeat(t[None,:,:],len(coords),axis=0).astype(complex)
    ac = np.repeat(alpha[None,:,:],len(coords),axis=0).astype(complex)
    for k,(kind,i,j) in enumerate(coords):
        if kind == 'tau':
            tc[k,i,j] += 1e-24j
        else:
            ac[k,i,j] += 1e-24j
            ac[k,j,i] += 1e-24j
    g, gc = np.exp(-alpha*t), np.exp(-ac*tc)
    binary_a, binary_b, binary_column = _binary(t,alpha,second)
    branches = _branches(t,g,second)
    feeds, phases, fractions, information, anchors = [], [], [], [], []
    for r in range(1,m):
        water = r/m
        if not binary_b[0] < water < binary_a[0]:
            continue
        segments = _slice(water,branches,t,g)
        def ordinate(node):
            return node[3][1]+(water-node[3][0])*node[4]
        for s in range(m-r+1):
            z = np.array([water,s/m,(m-r-s)/m])
            if s == m-r:
                a, b = binary_a, binary_b
                active = [0,1]
            elif s == 0:
                if second:
                    continue
                a, b = branches[0][1][-1][2:4]
                active = [0,2]
            else:
                active = [0,1,2]
                for mode,left,right in segments:
                    if ordinate(right)-2e-15 <= z[1] <= ordinate(left)+2e-15:
                        def position(node):
                            return ordinate(node)-z[1]
                        if position(left) <= 0:
                            node = left
                        elif position(right) >= 0:
                            node = right
                        else:
                            node = _cross(mode,left,right,position,t,g)
                        a, b = node[2:4]
                        break
                else:
                    continue
            if not b[0] < water < a[0]:
                continue
            beta = (water-b[0])/(a[0]-b[0])
            assert 0 < beta < 1 and np.max(np.abs(beta*a+(1-beta)*b-z)) < 2e-12
            assert np.all(a >= 0) and np.all(b >= 0) and max(abs(a.sum()-1),abs(b.sum()-1)) < 2e-14
            mu_a = np.log(a[active])+_lngamma(a,t,g)[active]
            mu_b = np.log(b[active])+_lngamma(b,t,g)[active]
            mu_z = np.log(z[active])+_lngamma(z,t,g)[active]
            assert np.max(np.abs(mu_a-mu_b)) < 3e-10
            assert beta*(a[active]@mu_a)+(1-beta)*(b[active]@mu_b) <= z[active]@mu_z+3e-13
            sensitivity = _response(a,b,beta,active,t,g,tc,gc)
            if active == [0,1]:
                sensitivity[:,:,0] = binary_column
            if [r,s] in [[fifth,2*fifth],[fifth,3*fifth],[2*fifth,2*fifth],[3*fifth,fifth]]:
                anchors.append(sensitivity.reshape(4,-1))
            feeds.append(z.tolist())
            phases.append([a.tolist(),b.tolist()])
            fractions.append(float(beta))
            information.append((sensitivity[:,:,:,None]*sensitivity[:,:,None,:]).tolist())
    assert len(anchors) == 4 and np.linalg.matrix_rank(np.vstack(anchors)) == len(coords)
    return {'components':components,'grid_subdivisions':m,'candidate_mixtures':feeds,'tau':t.tolist(),'alpha':alpha.tolist(),'estimated_parameters':names,'measured_components':[1,2],'criterion':profile['criterion'],'phase_compositions':phases,'phase_fractions':fractions,'elemental_information':information}

def _a_coordinates(information):
    # The uniform design supplies a positive definite reference in the original coordinates.
    d = information.shape[1]
    mean = np.mean(information, axis=0, dtype=np.longdouble).astype(float)
    scale = np.sqrt(np.diag(mean))
    correlation = mean / np.outer(scale, scale)
    lower = np.linalg.cholesky(correlation)
    transform = np.linalg.solve(lower, np.eye(d)) / scale[None,:]
    # An exact power-of-two scale preserves the binary seed-separating coefficient.
    transform[0,:] = 0.0
    transform[0,0] = math.ldexp(1.0, round(-math.log2(float(scale[0]))))
    # For P = L diag(s) V^T, use congruence factors P and diag(1/s) V^T.
    # The cross block becomes L and the physical inverse trace is sum_j s_j^2 X22[j,j].
    cross, singular, _ = np.linalg.svd(transform, full_matrices=False)
    extended = transform.astype(np.longdouble)
    balanced = extended @ information.astype(np.longdouble) @ extended.T
    balanced = (balanced + balanced.swapaxes(1,2)) * 0.5
    return balanced.astype(float), cross, singular*singular

def build_model(data: dict) -> dict:
    d = len(data['estimated_parameters'])
    weights = [f'w_{i}' for i in range(len(data['candidate_mixtures']))]
    scalars = [{'name':w,'lower':0.0,'upper':None} for w in weights]
    is_a = data['criterion'] == 'A'
    block = 'X' if is_a else 'S'
    matrices = [{'name':block,'size':2*d if is_a else d}]
    def equality(name, terms, value):
        return {'name':name,'terms':terms,'lower':value,'upper':value}
    rows = [equality('effort',[[w,1.0] for w in weights],1.0)]
    information = np.empty((len(weights),d,d))
    for i,experiment in enumerate(data['elemental_information']):
        for a in range(d):
            for b in range(a,d):
                value = math.fsum(response[a][b] for phase in experiment for response in phase)
                information[i,a,b] = information[i,b,a] = value
    if is_a:
        information, cross, cost = _a_coordinates(information)
    for a in range(d):
        for b in range(a,d):
            terms = [[[block,a,b],1.0]]
            for w,value in zip(weights,information[:,a,b]):
                if value != 0.0:
                    terms.append([w,-float(value)])
            if not is_a and a == b:
                terms.append(['t',1.0])
            rows.append(equality(f'info_{a}_{b}',terms,0.0))
    if is_a:
        for a in range(d):
            for b in range(d):
                rows.append(equality(f'cross_{a}_{b}',[[[block,a,d+b],1.0]],float(cross[a,b])))
        objective = [[[block,d+a,d+a],float(cost[a])] for a in range(d)]
    else:
        scalars.append({'name':'t','lower':None,'upper':None})
        objective = [['t',-1.0]]
    return {'sense':'minimize','matrices':matrices,'scalars':scalars,'objective':{'constant':0.0,'terms':objective},'constraints':rows}
