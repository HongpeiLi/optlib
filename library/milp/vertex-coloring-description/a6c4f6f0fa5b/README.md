# Graph vertex coloring

Choose assignments $x_{v,c}$ so that each vertex $v \in V$ receives exactly one color $c \in C$ and adjacent vertices receive different colors. Minimize the number of distinct colors used, $\sum_{c \in C} w_c$.

- Entry: `vertex-coloring-description/a6c4f6f0fa5b`; class: Graph problems
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Each graph has a specified number of vertices. Each pair of distinct vertices independently receives an undirected edge with the same probability.
- Reference: Díaz, Zabala (2002). [A Branch-and-Cut Algorithm for Graph Coloring](https://optimization-online.org/wp-content/uploads/2003/09/715.pdf).
- Defined by: Díaz and Zabala (2002), [A Branch-and-Cut Algorithm for Graph Coloring](https://optimization-online.org/wp-content/uploads/2003/09/715.pdf). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_vertices` | size | 30 | 1–320 | Number of graph vertices. The palette has the same size so every labeled coloring is representable. |
| `p` | difficulty | 0.65 | 0.1–0.9 | Probability that a pair of vertices conflicts. Solve difficulty need not increase monotonically with p. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 930 variables, and the median solve over 3 seeds takes 99.28 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_vertices=4` | 20 | 24 |
| 0.25 | `num_vertices=8` | 72 | 80 |
| 0.5 | `num_vertices=15` | 240 | 255 |
| 0.75 | `num_vertices=22` | 506 | 528 |
| 1 | `num_vertices=30` | 930 | 960 |
| 1.5 | `num_vertices=45` | 2,070 | 2,115 |
| 2 | `num_vertices=60` | 3,660 | 3,720 |
| 3 | `num_vertices=90` | 8,190 | 8,280 |
| 4 | `num_vertices=120` | 14,520 | 14,640 |
| 6 | `num_vertices=180` | 32,580 | 32,760 |
| 8 | `num_vertices=240` | 57,840 | 58,080 |
| 12 | `num_vertices=360` | 129,960 | 130,320 |
| 16 | `num_vertices=480` | 230,880 | 231,360 |

## Generate instances

```bash
python library/generate.py vertex-coloring-description --seeds 1-10 --out instances/
python library/generate.py vertex-coloring-description --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
