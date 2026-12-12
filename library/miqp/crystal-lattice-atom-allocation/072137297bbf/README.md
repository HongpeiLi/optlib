# Ion placement on a periodic lattice for crystal structure prediction

Choose binary assignments $x_{p,u}$ so that each site $p\in P$ on a periodic cubic grid holds either one ion or a vacancy, with exactly $c_{u}$ sites assigned to each occupant type $u\in U$. The objective minimizes the interaction energy per cell, including electrostatic and short-range interactions between ions and with their periodic images.

- Entry: `crystal-lattice-atom-allocation/072137297bbf`; class: Engineering and physical sciences
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Each cell uses a catalog oxide or a randomly selected oxide enriched with MgO. The ion count determines how fine the regular cubic grid must be, and the grid separations, formal charges and supplied or seed-dependent Buckingham parameters determine the periodic pair energies.
- Reference: Gerolymatos, Brubaker, Schuetz, Gusev (2026). [Crystal Structure Prediction Using Graph Neural Combinatorial Optimization](https://arxiv.org/pdf/2604.23921).
- Defined by: Gerolymatos et al. (2026), [Crystal Structure Prediction Using Graph Neural Combinatorial Optimization](https://arxiv.org/pdf/2604.23921). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `benchmark_tables` | other | {} | fixed | Task parameter fixed at its supplied value (no validated range was declared) |
| `formula_units` | size | 2 | 1–32 | Number of complete formula units per cell. |
| `minimum_grid_resolution` | difficulty | 4 | 4–8 | Minimum number of grid positions along each cell edge. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 256 variables, and the median solve over 3 seeds reaches the 120 s limit.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `formula_units=1` | 288 | 68 |
| 0.75 | `formula_units=2` | 288 | 68 |
| 1.5 | `formula_units=3` | 288 | 68 |
| 2 | `formula_units=4` | 288 | 68 |
| 3 | `formula_units=6` | 562 | 129 |
| 4 | `formula_units=8` | 562 | 129 |
| 6 | `formula_units=12` | 972 | 220 |
| 8 | `formula_units=16` | 1,543 | 347 |
| 12 | `formula_units=24` | 1,715 | 348 |
| 16 | `formula_units=32` | 2,560 | 517 |

## Generate instances

```bash
python library/generate.py crystal-lattice-atom-allocation --seeds 1-10 --out instances/
python library/generate.py crystal-lattice-atom-allocation --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'hard': 2}, crosscheck inconclusive, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
