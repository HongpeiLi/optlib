# Discrete-time linear-quadratic optimal control

Choose scalar controls $x_{t}$ to minimize a weighted sum of squares of the controls and the resulting state values $y_{t+1,i}$. From the fixed initial state $y_{1,i}=a_{i}$, the two components follow coupled linear equations, with $x_{t}$ acting directly on the second component. Each step must satisfy $|x_{t}|\le C$ and $|y_{t+1,i}|\le B_{i}$.

- Entry: `discrete-time-lq-control/817a92ee8e14`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The horizon sets the time step to its reciprocal. Every seed gives the same model at a given horizon, with initial state (15, 5), the same two transition equations at each step, and fixed weights of 2 and 1 on the squared next-state components and 6 on the squared control.
- Reference: Benson (2001). [dtoc3.mod](https://vanderbei.princeton.edu/ampl/nlmodels/cute/dtoc3.mod).
- Defined by: Benson (2001), [dtoc3.mod](https://vanderbei.princeton.edu/ampl/nlmodels/cute/dtoc3.mod). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `horizon` | size | 5000 | 2–40000 | Number of state time points. Each additional point introduces two state components, one control and two transition equations. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 14,999 variables, and the median solve over 3 seeds takes 0.11 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `horizon=625` | 1,874 | 1,248 |
| 0.25 | `horizon=1250` | 3,749 | 2,498 |
| 0.5 | `horizon=2500` | 7,499 | 4,998 |
| 0.75 | `horizon=3750` | 11,249 | 7,498 |
| 1 | `horizon=5000` | 14,999 | 9,998 |
| 1.5 | `horizon=7500` | 22,499 | 14,998 |
| 2 | `horizon=10000` | 29,999 | 19,998 |
| 3 | `horizon=15000` | 44,999 | 29,998 |
| 4 | `horizon=20000` | 59,999 | 39,998 |
| 6 | `horizon=30000` | 89,999 | 59,998 |
| 8 | `horizon=40000` | 119,999 | 79,998 |
| 12 | `horizon=60000` | 179,999 | 119,998 |
| 16 | `horizon=80000` | 239,999 | 159,998 |
| 24 | `horizon=120000` | 359,999 | 239,998 |

## Generate instances

```bash
python library/generate.py discrete-time-lq-control --seeds 1-10 --out instances/
python library/generate.py discrete-time-lq-control --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
