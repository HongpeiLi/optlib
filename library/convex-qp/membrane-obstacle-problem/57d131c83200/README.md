# Elastic membrane over a sinusoidal obstacle

Choose membrane heights $v_{i,j}$ on a square grid, fixing boundary heights at zero and requiring $\ell_{i,j}\le v_{i,j}\le U$ at each interior node $(i,j)\in I$. The objective minimizes elastic energy from squared height differences between neighboring nodes minus the work of the uniform load $C$, calculated using each cell’s mean corner height $m_{i,j}$.

- Entry: `membrane-obstacle-problem/57d131c83200`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The membrane spans a regular grid on the unit square, with its boundary fixed at zero and each interior node bounded below by the product of two sine waves evaluated at its row and column coordinates. Seed zero gives a uniform load of one, and each other seed draws a uniform load from its own interval between 0.75 and 1.25.
- Reference: Toint (1989). [OBSTCLAE](https://raw.githubusercontent.com/ralna/SIF/master/OBSTCLAE.SIF).
- Defined by: Toint (1989), [OBSTCLAE](https://raw.githubusercontent.com/ralna/SIF/master/OBSTCLAE.SIF). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `px` | size | 75 | 4–600 | Number of node columns spanning the unit square. |
| `py` | size | 75 | 4–600 | Number of node rows spanning the unit square. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 11,101 variables, and the median solve over 3 seeds takes 0.61 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `px=9`, `py=9` | 145 | 64 |
| 0.25 | `px=19`, `py=19` | 685 | 324 |
| 0.5 | `px=38`, `py=38` | 2,813 | 1,369 |
| 0.75 | `px=56`, `py=56` | 6,161 | 3,025 |
| 1 | `px=75`, `py=75` | 11,101 | 5,476 |
| 1.5 | `px=112`, `py=112` | 24,865 | 12,321 |
| 2 | `px=150`, `py=150` | 44,701 | 22,201 |
| 3 | `px=225`, `py=225` | 100,801 | 50,176 |
| 4 | `px=300`, `py=300` | 179,401 | 89,401 |
| 6 | `px=450`, `py=450` | 404,101 | 201,601 |
| 8 | `px=600`, `py=600` | 718,801 | 358,801 |
| 12 | `px=900`, `py=900` | 1,618,201 | 808,201 |

## Generate instances

```bash
python library/generate.py membrane-obstacle-problem --seeds 1-10 --out instances/
python library/generate.py membrane-obstacle-problem --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
