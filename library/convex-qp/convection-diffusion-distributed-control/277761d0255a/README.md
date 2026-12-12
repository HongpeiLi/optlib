# Distributed control of a convection-dominated diffusion equation

Choose the distributed control $u_{i,j}$ and state $y_{i,j}$ to minimize an equally weighted sum of squared deviations from the target $d_{i,j}$ and squared control effort. At each interior node $(i,j) \in I$ of the square grid, the state satisfies an upwind convection-diffusion balance with forcing $f_{i,j}+u_{i,j}$. The state is zero along all four edges.

- Entry: `convection-diffusion-distributed-control/277761d0255a`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Each seed selects a distinct diffusion coefficient on a logarithmic scale. On a uniform grid of the unit square, analytic boundary layer functions and the prescribed convection direction determine the forcing and desired state at each interior node.
- Reference: Herzog (2013). [CONVDIST1](http://www.optpde.net/result.php?id=11).
- Defined by: Herzog (2013), [CONVDIST1](http://www.optpde.net/result.php?id=11). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `nodes_per_axis` | size | 72 | 32–256 | Number of nodes along each side of the square. The grid has (N−2)² interior state balances. |
| `theta_degrees` | data | 15.0 | -180.0–180.0 | Convection angle in degrees counterclockwise from the positive x₁ axis. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 9,800 variables, and the median solve over 3 seeds takes 0.11 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `nodes_per_axis=32` | 1,800 | 900 |
| 0.5 | `nodes_per_axis=36` | 2,312 | 1,156 |
| 0.75 | `nodes_per_axis=54` | 5,408 | 2,704 |
| 1 | `nodes_per_axis=72` | 9,800 | 4,900 |
| 1.5 | `nodes_per_axis=108` | 22,472 | 11,236 |
| 2 | `nodes_per_axis=144` | 40,328 | 20,164 |
| 3 | `nodes_per_axis=216` | 91,592 | 45,796 |
| 4 | `nodes_per_axis=288` | 163,592 | 81,796 |
| 6 | `nodes_per_axis=432` | 369,800 | 184,900 |

## Generate instances

```bash
python library/generate.py convection-diffusion-distributed-control --seeds 1-10 --out instances/
python library/generate.py convection-diffusion-distributed-control --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
