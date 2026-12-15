# Maximal covering location

Choose which candidate sites $j \in J$ receive a facility ($x_j=1$), opening at most $B$ facilities. A district $i \in I$ is covered ($y_i=1$) if at least one open facility lies within road distance $R$ of it. The objective maximizes the total covered population $\sum_{i \in I} p_i y_i$, counting each covered district’s population $p_i$ once.

- Entry: `maximal-covering-description/e48f0e486111`; class: Location and layout
- Level: Scenario. Instances are built from a simulated application, following its rules. Each district is both a demand point and a candidate site on a grid with randomly shifted district centers and one randomly oriented diagonal road per complete cell. A site covers districts within the distance limit by the shortest road path, and population is allocated using random housing densities and proximity to the grid’s population-independent geographic center.
- Reference: Church, ReVelle (1974). [The Maximal Covering Location Problem](https://people.geog.ucsb.edu/~forest/G294download/MAX_COVER_RLC_CSR.pdf).
- Defined by: Church and ReVelle (1974), [The Maximal Covering Location Problem](https://people.geog.ucsb.edu/~forest/G294download/MAX_COVER_RLC_CSR.pdf). A definition of the problem class the instance belongs to.
- From its own problem statement:
  - At most p facilities open; fewer are allowed.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `coverage_distance` | difficulty | 13.0 | 0.0–16.0 | Service radius in road-distance units. Increasing it expands the eligible set at each customer. |
| `facility_share` | difficulty | 0.0933 | 0.0–1.0 | Facility allowance per district, converted to the nearest whole facility. |
| `num_customers` | size | 225 | 8–1800 | Number of inhabited districts in the road network. Each district adds one demand node and one candidate site. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 450 variables, and the median solve over 3 seeds takes 29.03 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_customers=28` | 56 | 287 |
| 0.25 | `num_customers=56` | 112 | 644 |
| 0.5 | `num_customers=112` | 224 | 1,349 |
| 0.75 | `num_customers=169` | 338 | 2,053 |
| 1 | `num_customers=225` | 450 | 2,803 |
| 1.5 | `num_customers=338` | 676 | 4,286 |
| 2 | `num_customers=450` | 900 | 5,756 |
| 3 | `num_customers=675` | 1,350 | 8,709 |
| 4 | `num_customers=900` | 1,800 | 11,720 |
| 6 | `num_customers=1350` | 2,700 | 17,721 |
| 8 | `num_customers=1800` | 3,600 | 23,673 |
| 12 | `num_customers=2700` | 5,400 | 35,731 |
| 16 | `num_customers=3600` | 7,200 | 47,699 |
| 24 | `num_customers=5400` | 10,800 | 71,863 |
| 32 | `num_customers=7200` | 14,400 | 96,141 |

## Generate instances

```bash
python library/generate.py maximal-covering-description --seeds 1-10 --out instances/
python library/generate.py maximal-covering-description --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'easy': 1, 'medium': 1}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
