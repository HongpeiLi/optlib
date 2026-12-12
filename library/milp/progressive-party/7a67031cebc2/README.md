# Progressive party scheduling at a yacht club

Choose which boats host ($h_b$) and schedule guest visits ($x_{g,b,t}$) to minimize the number of hosts $\sum_{b \in B} h_b$. Each host crew stays aboard, and each guest crew visits one host per half-hour period without visiting the same host twice. Each host boat’s capacity $c_b$ must accommodate its own crew and all visitors, and no two guest crews may meet more than once.

- Entry: `progressive-party/7a67031cebc2`; class: Scheduling and timetabling
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The 42-boat fleet uses the published capacities and crew sizes in boat-number order. For other fleet sizes, one boat is drawn uniformly from published boats 3 through 7 and the rest are drawn uniformly with replacement from boats 1 through 39, then the boats are shuffled with each capacity and crew size kept together.
- Reference: Walsh. [013: Progressive Party Problem](https://www.csplib.org/Problems/prob013/).
- Defined by: Walsh, [013: Progressive Party Problem](https://www.csplib.org/Problems/prob013/). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_boats` | size | 13 | 6–128 | Number of boats and crews. A value of 42 selects the published fleet. |
| `num_periods` | size | 4 | 1–24 | Number of half-hour periods. Use 6 with 42 boats for the published instance. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 1,181 variables, and the median solve over 3 seeds takes 16.85 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_boats=6`, `num_periods=1` | 70 | 135 |
| 0.5 | `num_boats=6`, `num_periods=2` | 135 | 226 |
| 0.75 | `num_boats=10`, `num_periods=3` | 551 | 862 |
| 1 | `num_boats=13`, `num_periods=4` | 1,243 | 1,860 |
| 1.5 | `num_boats=20`, `num_periods=6` | 4,364 | 6,235 |
| 2 | `num_boats=26`, `num_periods=8` | 9,810 | 13,668 |
| 3 | `num_boats=39`, `num_periods=12` | 33,711 | 45,520 |
| 4 | `num_boats=52`, `num_periods=16` | 79,372 | 105,763 |
| 6 | `num_boats=78`, `num_periods=24` | 267,846 | 351,636 |
| 8 | `num_boats=104`, `num_periods=32` | 637,928 | 830,344 |

## Generate instances

```bash
python library/generate.py progressive-party --seeds 1-10 --out instances/
python library/generate.py progressive-party --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'easy': 1, 'hard': 1}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
