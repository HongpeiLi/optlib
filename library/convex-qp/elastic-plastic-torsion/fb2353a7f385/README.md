# Elastic-plastic torsion of a square bar

Choose interior grid heights $v_{i,j}$ to minimize the energy from squared differences between neighboring heights minus the work of the uniform load $c$. Boundary heights are zero. The distance $d_{i,j}$ to the nearest edge bounds each height by $|v_{i,j}|\le d_{i,j}$, with one variant relaxing this bound on the left half of the square.

- Entry: `elastic-plastic-torsion/fb2353a7f385`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The unit square has an evenly spaced grid. A node’s distance to the nearest edge bounds its height in both directions, with NOBNDTOR releasing those bounds on the left half of the interior. The load is uniform across the grid: seed zero gives 5, and each other seed gives a distinct load less than one unit from 5.
- Reference: Toint (1989). [TORSION1](https://raw.githubusercontent.com/ralna/SIF/master/TORSION1.SIF).
- Defined by: Toint (1989), [TORSION1](https://raw.githubusercontent.com/ralna/SIF/master/TORSION1.SIF). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `half_grid_size` | size | 51 | 2–296 | Half the node count along each axis. The minimum gives four interior decisions. |
| `variant` | other | TORSION1 | fixed | Task parameter fixed at its supplied value (no validated range was declared) |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 10,000 variables, and the median solve over 3 seeds takes 0.8 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `half_grid_size=6` | 100 | 0 |
| 0.25 | `half_grid_size=13` | 576 | 0 |
| 0.5 | `half_grid_size=26` | 2,500 | 0 |
| 0.75 | `half_grid_size=38` | 5,476 | 0 |
| 1 | `half_grid_size=51` | 10,000 | 0 |
| 1.5 | `half_grid_size=76` | 22,500 | 0 |
| 2 | `half_grid_size=102` | 40,804 | 0 |
| 3 | `half_grid_size=153` | 92,416 | 0 |
| 4 | `half_grid_size=204` | 164,836 | 0 |
| 6 | `half_grid_size=306` | 372,100 | 0 |

## Generate instances

```bash
python library/generate.py elastic-plastic-torsion --seeds 1-10 --out instances/
python library/generate.py elastic-plastic-torsion --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-15.
