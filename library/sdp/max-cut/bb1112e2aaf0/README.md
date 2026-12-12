# Goemans–Williamson semidefinite relaxation of maximum cut

Choose the entries $X_{i,j}$ of a positive semidefinite matrix with $X_{i,i}=1$ for every vertex $i\in V$, so each entry is the inner product of two unit vectors. Maximizing $\frac{1}{2}\sum_{(i,j)\in E}w_{i,j}(1-X_{i,j})$ gives an upper bound on the maximum cut weight.

- Entry: `max-cut/bb1112e2aaf0`; class: Graph problems
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. A fair coin flip selects each vertex pair for the graph or its complement. If either is disconnected, each receives one of two fixed spanning trees, after which every edge of the final graph receives an independent weight drawn uniformly from −50 to 50.
- Reference: Goemans, Williamson (1995). [Improved Approximation Algorithms for Maximum Cut and Satisfiability Problems Using Semidefinite Programming](https://dl.acm.org/doi/pdf/10.1145/227683.227684).
- Defined by: Goemans and Williamson (1995), [Improved Approximation Algorithms for Maximum Cut and Satisfiability Problems Using Semidefinite Programming](https://dl.acm.org/doi/pdf/10.1145/227683.227684). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_vertices` | size | 625 | 16–5000 | Number of graph vertices, which sets both the Gram matrix order and the number of unit-diagonal equalities. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 195,625 variables, and the median solve over 3 seeds takes 1.57 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_vertices=78` | 3,081 | 78 |
| 0.25 | `num_vertices=156` | 12,246 | 156 |
| 0.5 | `num_vertices=312` | 48,828 | 312 |
| 0.75 | `num_vertices=469` | 110,215 | 469 |
| 1 | `num_vertices=625` | 195,625 | 625 |
| 1.5 | `num_vertices=938` | 440,391 | 938 |
| 2 | `num_vertices=1250` | 781,875 | 1,250 |
| 3 | `num_vertices=1875` | 1,758,750 | 1,875 |
| 4 | `num_vertices=2500` | 3,126,250 | 2,500 |

## Generate instances

```bash
python library/generate.py max-cut --seeds 1-10 --out instances/
python library/generate.py max-cut --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.dat-s` (SDPA sparse). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by BRISK 1.7.
- Instance tiers {'easy': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
