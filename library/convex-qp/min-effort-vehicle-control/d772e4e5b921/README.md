# Minimum control effort to bring a vehicle to rest at the origin

Choose accelerations $u_{i,t}$ along three axes to bring a vehicle from initial position $a_i$ and velocity $b_i$ to rest at the origin at a fixed time. The objective minimizes the trapezoidal sum of squared accelerations $\sum_{i\in I}\sum_{t\in G}w_t u_{i,t}^2$. Position $p_{i,t}$ and velocity $v_{i,t}$ follow trapezoidal updates and satisfy interior bounds, while $|u_{i,t}|\le L$ holds at every grid point.

- Entry: `min-effort-vehicle-control/d772e4e5b921`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The vehicle starts at (1000, 1000, 1000) for seed zero. Other seeds vary the starting coordinates, while all instances use the same initial velocity and acceleration limits and divide the fixed 1000-unit horizon into equal time steps.
- Reference: Benson (2001). [ubh1.mod](https://vanderbei.princeton.edu/ampl/nlmodels/cute/ubh1.mod).
- Defined by: Benson (2001), [ubh1.mod](https://vanderbei.princeton.edu/ampl/nlmodels/cute/ubh1.mod). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_grid_points` | size | 2001 | 3–16009 | Number of grid points at which vehicle states and controls are chosen. Three points permit independent control of terminal position and velocity on each axis. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 18,009 variables, and the median solve over 3 seeds takes 0.3 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_grid_points=250` | 2,250 | 1,494 |
| 0.25 | `num_grid_points=500` | 4,500 | 2,994 |
| 0.5 | `num_grid_points=1000` | 9,000 | 5,994 |
| 0.75 | `num_grid_points=1501` | 13,509 | 9,000 |
| 1 | `num_grid_points=2001` | 18,009 | 12,000 |
| 1.5 | `num_grid_points=3002` | 27,018 | 18,006 |
| 2 | `num_grid_points=4002` | 36,018 | 24,006 |
| 3 | `num_grid_points=6003` | 54,027 | 36,012 |
| 4 | `num_grid_points=8004` | 72,036 | 48,018 |
| 6 | `num_grid_points=12006` | 108,054 | 72,030 |
| 8 | `num_grid_points=16008` | 144,072 | 96,042 |
| 12 | `num_grid_points=24012` | 216,108 | 144,066 |
| 16 | `num_grid_points=32016` | 288,144 | 192,090 |
| 24 | `num_grid_points=48024` | 432,216 | 288,138 |

## Generate instances

```bash
python library/generate.py min-effort-vehicle-control --seeds 1-10 --out instances/
python library/generate.py min-effort-vehicle-control --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
