# Convex quadratic optimization (Convex QP)

The Convex QP collection of [OPTLIB](../README.md). Each problem has a convex quadratic objective under linear
constraints, over continuous variables. For each seed, a generator of this collection writes `data.json` (the instance
data) and `model.qps` (the model in QPS format: MPS with a QUADOBJ section that holds the lower triangle of the
objective's quadratic matrix).

Each entry is a generator written and validated by the OPTLIB workflow, with its declared parameters, defaults that
give a small instance that is not quick to solve, and a scale that grows every size parameter together; its README
describes the problem, the parameters and the sizes along the scale, and its `citation.json` the paper that states the
model of a problem written from a description.

```bash
python library/generate.py --list
python library/generate.py convection-diffusion-distributed-control --describe
python library/generate.py convection-diffusion-distributed-control --scale 4 --seeds 1-20 --out instances/
```

An entry's level says how its instances are made ([levels](../README.md#levels)):

- Scenario: Instances are built from a simulated application, following its rules.
- Synthetic: Instances are drawn from a random model or a mathematical construction.
- Imitation: Instances copy the structure and statistics of an existing instance, or the problem has no available source.

| Entry | Problem | Class | Level | Parameters | Variables at the defaults | Agrees with an independent model | Fidelity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [convection-diffusion-distributed-control](convection-diffusion-distributed-control/277761d0255a/README.md) | Distributed control of a convection-dominated diffusion equation | Optimal control and PDE-constrained optimization | Synthetic | 2 | 9,800 | – | – |
| [cvxqp-structured-synthetic](cvxqp-structured-synthetic/54a8ea8bc0a2/README.md) | Sparse convex quadratic programming with modular indexing | Mathematical problem classes | withdrawn | 1 | 18,134 | – | – |
| [dc-optimal-power-flow](dc-optimal-power-flow/4e1673c7a9f4/README.md) | Direct current optimal power flow with quadratic generation costs | Energy and utilities | Scenario | 2 | 6,614 | – | – |
| [discrete-time-lq-control](discrete-time-lq-control/817a92ee8e14/README.md) | Discrete-time linear-quadratic optimal control | Optimal control and PDE-constrained optimization | Synthetic | 1 | 14,999 | – | – |
| [elastic-plastic-torsion](elastic-plastic-torsion/fb2353a7f385/README.md) | Elastic-plastic torsion of a square bar | Optimal control and PDE-constrained optimization | Synthetic | 2 | 10,000 | – | – |
| [elliptic-boundary-control](elliptic-boundary-control/8b88871d7960/README.md) | Boundary control of the Laplace equation with state and control bounds | Optimal control and PDE-constrained optimization | withdrawn | 1 | 61,997 | – | – |
| [fem-distributed-control](fem-distributed-control/a38b07b8f48a/README.md) | Distributed control of the Poisson equation with bounded forcing | Optimal control and PDE-constrained optimization | withdrawn | 1 | 33,282 | – | – |
| [huber-robust-regression](huber-robust-regression/96e0fde42118/README.md) | Huber robust regression | Statistics, finance and machine learning | Synthetic | 1 | 14,448 | – | – |
| [k-convex-regression](k-convex-regression/d1e904077b52/README.md) | Higher-order convex least squares regression | Statistics, finance and machine learning | withdrawn | 2 | 40,004 | – | – |
| [l2-controlled-tabular-adjustment](l2-controlled-tabular-adjustment/54b7da79977f/README.md) | Least squares controlled tabular adjustment | Statistics, finance and machine learning | Synthetic | 2 | 369,920 | – | – |
| [lasso-regression](lasso-regression/f398bb316803/README.md) | Lasso regression | Statistics, finance and machine learning | Synthetic | 5 | 1,536 | – | – |
| [mean-variance-portfolio](mean-variance-portfolio/79f888e43444/README.md) | Mean-variance portfolio optimization with a factor risk model | Statistics, finance and machine learning | Synthetic | 1 | 22,624 | – | – |
| [membrane-obstacle-problem](membrane-obstacle-problem/57d131c83200/README.md) | Elastic membrane over a sinusoidal obstacle | Optimal control and PDE-constrained optimization | Synthetic | 2 | 11,101 | – | – |
| [min-effort-vehicle-control](min-effort-vehicle-control/d772e4e5b921/README.md) | Minimum control effort to bring a vehicle to rest at the origin | Optimal control and PDE-constrained optimization | Synthetic | 1 | 18,009 | – | – |
| [multiperiod-dc-opf-storage](multiperiod-dc-opf-storage/6eee965d3c62/README.md) | Multi-period optimal power flow with storage and generator ramping | Energy and utilities | Synthetic | 2 | 6,768 | – | – |
| [optimal-knot-placement](optimal-knot-placement/1f36247ed7e9/README.md) | Optimal knot placement for boundary value collocation | Optimal control and PDE-constrained optimization | Synthetic | 1 | 19,999 | – | – |
| [parabolic-boundary-control-1d](parabolic-boundary-control-1d/a7a8c859a3e1/README.md) | Boundary control of the one-dimensional heat equation | Optimal control and PDE-constrained optimization | withdrawn | 1 | 160,800 | – | – |
| [parabolic-boundary-control-2d](parabolic-boundary-control-2d/011d632eb976/README.md) | Boundary control of the two-dimensional heat equation | Optimal control and PDE-constrained optimization | Synthetic | 2 | 9,879 | – | – |
| [pde-augmented-system-qp](pde-augmented-system-qp/14d70c4897df/README.md) | Minimum energy flow on a three-dimensional Laplace grid | Network design and telecommunications | Synthetic | 3 | 27,291 | – | – |
| [quadratic-grid-network-flow](quadratic-grid-network-flow/05184382a0b8/README.md) | Minimum-cost flow on a square grid with quadratic arc costs | Network design and telecommunications | withdrawn | 1 | 215,470 | – | – |
| [svm-dual](svm-dual/ce34492bdd24/README.md) | Soft-margin support vector machine training in dual form | Statistics, finance and machine learning | Synthetic | 5 | 1,152 | – | – |
| [urban-traffic-signal-store-and-forward](urban-traffic-signal-store-and-forward/987372235af4/README.md) | Network-wide traffic signal timing with a store-and-forward model | Transportation and routing | Scenario | 6 | 9,856 | – | – |
