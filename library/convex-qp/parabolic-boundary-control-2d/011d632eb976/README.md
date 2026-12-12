# Boundary control of the two-dimensional heat equation

Choose the heat input $u_{k,i}$ along the top edge of the unit square to minimize the weighted sum of squared deviations of the final temperature $y_{m,i,j}$ from the target $d_{i,j}$ plus a penalty on control energy. Starting from zero, the temperature $y_{k,i,j}$ follows the discretized heat equation with Robin boundary conditions. Pointwise bounds require $0\le u_{k,i}\le\bar{u}$ and $0\le y_{k,i,j}\le\bar{y}$.

- Entry: `parabolic-boundary-control-2d/011d632eb976`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The spatial and temporal resolutions determine a uniform grid on the unit square and equal time steps from 0 to 1. The terminal target at each grid point is 0.5xy + 0.25, and every seed gives the same instance at a fixed resolution.
- Reference: Mittelmann (2000). [twod.mod](https://plato.asu.edu/ftp/ampl_files/parabol_ampl/twod.mod).
- Defined by: Mittelmann (2000), [twod.mod](https://plato.asu.edu/ftp/ampl_files/parabol_ampl/twod.mod). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `m` | size | 17 | 1–128 | Time steps over the fixed unit time interval. At m=1 the sole control level receives the terminal quadrature weight. |
| `n` | size | 22 | 2–128 | Spatial intervals along each axis. The minimum supplies the three nodes needed by each one-sided derivative. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 9,879 variables, and the median solve over 3 seeds takes 1.85 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `m=2`, `n=3` | 52 | 24 |
| 0.25 | `m=4`, `n=6` | 265 | 180 |
| 0.5 | `m=8`, `n=11` | 1,376 | 1,120 |
| 0.75 | `m=13`, `n=16` | 4,241 | 3,705 |
| 1 | `m=17`, `n=22` | 9,879 | 8,925 |
| 1.5 | `m=26`, `n=33` | 32,044 | 29,952 |
| 2 | `m=34`, `n=44` | 72,337 | 68,714 |
| 3 | `m=51`, `n=66` | 236,743 | 228,735 |
| 4 | `m=68`, `n=88` | 552,465 | 538,356 |
| 6 | `m=102`, `n=132` | 1,835,329 | 1,803,870 |

## Generate instances

```bash
python library/generate.py parabolic-boundary-control-2d --seeds 1-10 --out instances/
python library/generate.py parabolic-boundary-control-2d --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
