# Steiner tree in a complete graph

Choose arcs $x_{i,j}$ to form a tree that connects every terminal city in $T$ and minimizes total length $\sum_{(i,j) \in A} w_{i,j} x_{i,j}$. Every pair of cities has a direct link, and other cities may serve as junctions.

- Entry: `thor50dday/041cba68f43f`
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. About 22% of the cities are terminals, and locations are drawn around 16 regional centers, with terminals more likely to fall near London or Paris. Every pair of cities has an edge whose cost is their great-circle distance rounded to the nearest kilometer, with a minimum of one kilometer.
- MIPLIB instance: [thor50dday](https://miplib.zib.de/instance_details_thor50dday.html)
- Defined by: [Steiner tree problem](https://en.wikipedia.org/wiki/Steiner_tree_problem). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_vertices` | size | 31 | 16–640 | Number of cities in the simulated world-city network. Setting 231 reproduces the reference vertex and terminal counts. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 1,830 variables, and the median solve over 3 seeds takes 38.74 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_vertices=16` | 465 | 255 |
| 0.75 | `num_vertices=23` | 990 | 528 |
| 1 | `num_vertices=31` | 1,830 | 960 |
| 1.5 | `num_vertices=46` | 4,095 | 2,115 |
| 2 | `num_vertices=62` | 7,503 | 3,843 |
| 3 | `num_vertices=93` | 17,020 | 8,648 |
| 4 | `num_vertices=124` | 30,381 | 15,375 |
| 6 | `num_vertices=186` | 68,635 | 34,595 |
| 8 | `num_vertices=248` | 122,265 | 61,503 |
| 12 | `num_vertices=372` | 275,653 | 138,383 |
| 16 | `num_vertices=496` | 490,545 | 246,015 |
| 24 | `num_vertices=744` | 1,104,841 | 553,535 |

## Generate instances

```bash
python library/generate.py thor50dday --seeds 1-10 --out instances/
python library/generate.py thor50dday --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity 0.8872.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
