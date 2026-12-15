# Graph partitioning with minimum within-part edge weight

Assign each vertex $i \in V$ to exactly one part $p \in P$, allowing parts to remain empty. Minimize the sum of the positive weights $w_{i,j}$ of edges $(i,j) \in E$ whose endpoints lie in the same part.

- Entry: `min-k-partition/c813cc53d71f`; class: Graph problems
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Every pair of vertices has an edge, and the default graph has 40 vertices to divide into at most three parts. Edge weights are random integers from 0 to 9, with the first ten pairs linked so that their differences modulo 10 spell out the digits of the seed plus one.
- Reference: Ghaddar, Anjos, Liers (2008). [A Branch-and-Cut Algorithm based on Semidefinite Programming for the Minimum k-Partition Problem](https://optimization-online.org/2007/07/1736/).
- Defined by: Ghaddar et al. (2008), [A Branch-and-Cut Algorithm based on Semidefinite Programming for the Minimum k-Partition Problem](https://optimization-online.org/2007/07/1736/). The publication MIPLIB cites for this instance.
- From its own problem statement:
  - Labels may stay unused, for any number of parts k.
  - The quadratic objective sums, over the edges and the labels, the edge weight times the product of the two endpoints' assignment variables for that label.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_parts` | difficulty | 3 | 2–6 | Maximum number of nonempty parts. Increasing this parameter allows more ways to separate endpoints. |
| `num_vertices` | size | 22 | 7–320 | Number of vertices in the complete graph. Seven vertices provide 21 edges, enough for the seed-distinct weight construction. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 66 variables, and the median solve over 3 seeds takes 110.19 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_vertices=7` | 21 | 7 |
| 0.5 | `num_vertices=11` | 33 | 11 |
| 0.75 | `num_vertices=16` | 48 | 16 |
| 1 | `num_vertices=22` | 66 | 22 |
| 1.5 | `num_vertices=33` | 99 | 33 |
| 2 | `num_vertices=44` | 132 | 44 |
| 3 | `num_vertices=66` | 198 | 66 |
| 4 | `num_vertices=88` | 264 | 88 |
| 6 | `num_vertices=132` | 396 | 132 |
| 8 | `num_vertices=176` | 528 | 176 |
| 12 | `num_vertices=264` | 792 | 264 |
| 16 | `num_vertices=352` | 1,056 | 352 |
| 24 | `num_vertices=528` | 1,584 | 528 |
| 32 | `num_vertices=704` | 2,112 | 704 |
| 48 | `num_vertices=1056` | 3,168 | 1,056 |
| 64 | `num_vertices=1408` | 4,224 | 1,408 |
| 96 | `num_vertices=2112` | 6,336 | 2,112 |
| 128 | `num_vertices=2816` | 8,448 | 2,816 |

## Generate instances

```bash
python library/generate.py min-k-partition --seeds 1-10 --out instances/
python library/generate.py min-k-partition --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
