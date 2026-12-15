# Parrilo's level-one sum of squares test for matrix copositivity

Find a positive semidefinite Gram matrix with entries $Q_{a,b}$ whose rows and columns are indexed by cubic monomials. For each degree-six monomial $g \in G$, the Gram representation must match the target coefficient $\sum_{(i,j,k) \in H_g} M_{i,j}$. The objective is zero, and any feasible Gram matrix certifies that the input matrix $(M_{i,j})$ is copositive.

- Entry: `copositivity-sos-test/df52220d6ce6`; class: Mathematical problem classes
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Seed zero gives the Hilbert matrix. Every other seed adds the successive moments of a density on [0, 1] to successive anti-diagonals, using a distinct total mass and an exponent drawn uniformly from 1 through 4.
- Reference: Parrilo (2000). [Structured Semidefinite Programs and Semialgebraic Geometry Methods in Robustness and Optimization](https://www.mit.edu/~parrilo/pubs/files/thesis.pdf).
- Defined by: Parrilo (2000), [Structured Semidefinite Programs and Semialgebraic Geometry Methods in Robustness and Optimization](https://www.mit.edu/~parrilo/pubs/files/thesis.pdf). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `additional_coordinates` | size | 2 | 0–16 | Number of coordinates appended to an eight-coordinate Hilbert principal submatrix. The input order is n=8+additional_coordinates. Values 2 and 4 give the cphil10 and cphil12 dimensions. Each added coordinate extends both M and the polynomial basis. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 24,310 variables, and the median solve over 3 seeds takes 0.05 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `additional_coordinates=0` | 7,260 | 1,716 |
| 0.5 | `additional_coordinates=1` | 13,695 | 3,003 |
| 0.75 | `additional_coordinates=2` | 24,310 | 5,005 |
| 1.5 | `additional_coordinates=3` | 41,041 | 8,008 |
| 2 | `additional_coordinates=4` | 66,430 | 12,376 |
| 3 | `additional_coordinates=6` | 157,080 | 27,132 |
| 4 | `additional_coordinates=8` | 333,336 | 54,264 |
| 6 | `additional_coordinates=12` | 1,186,570 | 177,100 |
| 8 | `additional_coordinates=16` | 3,381,300 | 475,020 |

## Generate instances

```bash
python library/generate.py copositivity-sos-test --seeds 1-10 --out instances/
python library/generate.py copositivity-sos-test --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.dat-s` (SDPA sparse). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by BRISK 1.7.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-15.
