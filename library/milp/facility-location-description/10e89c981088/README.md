# Single-source capacitated facility location

Choose which warehouses $j \in J$ to open ($y_{j}$) and assign each customer $i \in I$ to exactly one open warehouse ($x_{i,j}$). The objective is to minimize fixed opening costs $f_{j}$ plus shipping costs at a rate of $c_{i,j}$ per pallet. Each warehouse’s assigned demand, $\sum_{i \in I} d_{i} x_{i,j}$, must fit within its capacity $u_{j}$.

- Entry: `facility-location-description/10e89c981088`; class: Location and layout
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Customers and warehouses lie at random around town centers, and every warehouse can serve any customer at a per-pallet rate based on grid distance. A shuffled assignment divides customers evenly by count, each warehouse’s capacity equals its assigned pallet demand plus a common reserve, and opening costs rise with capacity and proximity to the nearest town center.
- Reference: Gjergji, Kletzander, Musliu, Schaerf (2026). [An Enhanced Large Neighborhood Search Approach for the Capacitated Facility Location Problem with Incompatible Customers](https://arxiv.org/pdf/2605.28337v1).
- Defined by: Gjergji et al. (2026), [An Enhanced Large Neighborhood Search Approach for the Capacitated Facility Location Problem with Incompatible Customers](https://arxiv.org/pdf/2605.28337v1). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `capacity_reserve` | difficulty | 0.28 | 0.1–1.0 | Extra dispatch capacity per warehouse as a fraction of average network load per candidate site. Smaller values tighten capacity. |
| `num_customers` | size | 40 | 4–800 | Number of customers placing indivisible orders during the period. |
| `num_facilities` | size | 16 | 2–320 | Number of candidate warehouses in the distribution region. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 656 variables, and the median solve over 3 seeds takes 17.95 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_customers=5`, `num_facilities=2` | 12 | 17 |
| 0.25 | `num_customers=10`, `num_facilities=4` | 44 | 54 |
| 0.5 | `num_customers=20`, `num_facilities=8` | 168 | 188 |
| 0.75 | `num_customers=30`, `num_facilities=12` | 372 | 402 |
| 1 | `num_customers=40`, `num_facilities=16` | 656 | 696 |
| 1.5 | `num_customers=60`, `num_facilities=24` | 1,464 | 1,524 |
| 2 | `num_customers=80`, `num_facilities=32` | 2,592 | 2,672 |
| 3 | `num_customers=120`, `num_facilities=48` | 5,808 | 5,928 |
| 4 | `num_customers=160`, `num_facilities=64` | 10,304 | 10,464 |
| 6 | `num_customers=240`, `num_facilities=96` | 23,136 | 23,376 |
| 8 | `num_customers=320`, `num_facilities=128` | 41,088 | 41,408 |
| 12 | `num_customers=480`, `num_facilities=192` | 92,352 | 92,832 |
| 16 | `num_customers=640`, `num_facilities=256` | 164,096 | 164,736 |
| 24 | `num_customers=960`, `num_facilities=384` | 369,024 | 369,984 |

## Generate instances

```bash
python library/generate.py facility-location-description --seeds 1-10 --out instances/
python library/generate.py facility-location-description --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
