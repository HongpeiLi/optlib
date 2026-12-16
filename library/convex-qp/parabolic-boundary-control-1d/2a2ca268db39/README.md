# Boundary control of the one-dimensional heat equation

Choose the control $u_{i}$ at the right end of a rod to minimize the squared deviation of its final temperature $y_{m,j}$ from the target profile $r_{j}$ plus a quadratic control penalty weighted by $\alpha$. The rod starts at zero temperature and is insulated at the left end. The temperature $y_{i,j}$ follows the discretized heat equation, with bounds $\underline{y}\le y_{i,j}\le\bar{y}$ and $-1\le u_{i}\le 1$.

- Entry: `parabolic-boundary-control-1d/2a2ca268db39`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The unit rod starts at zero temperature, and its parabolic terminal target is sampled on a uniform spatial grid with as many time steps as spatial intervals. Two seeds give the published control penalty weights of 0.001 and 0.05, while every other seed draws a weight from its own interval between them. The nearer endpoint determines the lower temperature bound.
- Reference: Mittelmann (2001). [Verification of Second-Order Sufficient Optimality Conditions for Semilinear Elliptic and Parabolic Control Problems](https://doi.org/10.1023/a:1011275507262). Computational Optimization and Applications 20, 93–110.
- Defined by: [cont5_2_1.mod](https://plato.asu.edu/ftp/ampl_files/parabol_ampl/cont5_2_1.mod). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `n` | size | 200 | 2–1600 | Number of rod intervals. Refinement also increases the number of time levels through m=n. The minimum supplies the three nodes required by both boundary stencils. The range includes all three published meshes. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 40,601 variables, and the median solve over 3 seeds takes 1.95 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `n=25` | 701 | 676 |
| 0.25 | `n=50` | 2,651 | 2,601 |
| 0.5 | `n=100` | 10,301 | 10,201 |
| 0.75 | `n=150` | 22,951 | 22,801 |
| 1 | `n=200` | 40,601 | 40,401 |
| 1.5 | `n=300` | 90,901 | 90,601 |
| 2 | `n=400` | 161,201 | 160,801 |
| 3 | `n=600` | 361,801 | 361,201 |
| 4 | `n=800` | 642,401 | 641,601 |
| 6 | `n=1200` | 1,443,601 | 1,442,401 |
| 8 | `n=1600` | 2,564,801 | 2,563,201 |

## Generate instances

```bash
python library/generate.py parabolic-boundary-control-1d --seeds 1-10 --out instances/
python library/generate.py parabolic-boundary-control-1d --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'easy': 1, 'hard': 1}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-16.
