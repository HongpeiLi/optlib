# Optimal knot placement for boundary value collocation

Choose each knot position $x_{i}$ within its mesh interval $[a_{i},a_{i+1}]$ to minimize the sum of squared changes between consecutive spacings. Each spacing $h_{i}=x_{i+1}-x_{i}$ lies between 40 and 60 percent of the combined width $a_{i+2}-a_{i}$ of the two adjacent intervals.

- Entry: `optimal-knot-placement/1f36247ed7e9`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The mesh starts at 2, and successive interval widths grow by a factor of 1.01 for fewer than 1,000 knots and 1.0001 for 1,000 or more. Each interval bounds one knot, and every seed gives the same instance for a given knot count.
- Reference: Gould (1991). [An Algorithm for Large-Scale Quadratic Programming](https://www.numerical.rl.ac.uk/media/people/nick-gould/Goul91_imajna.pdf).
- Defined by: Gould (1991), [An Algorithm for Large-Scale Quadratic Programming](https://www.numerical.rl.ac.uk/media/people/nick-gould/Goul91_imajna.pdf). The publication MIPLIB cites for this instance.
- From its own problem statement:
  - The scheme for the differential equation is a collocation scheme.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_knots` | size | 10000 | 3–80000 | Number of knots along the ODE mesh. Three knots give the smallest instance with a quadratic spacing-change term. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 19,999 variables, and the median solve over 3 seeds takes 0.22 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_knots=1250` | 2,499 | 1,249 |
| 0.25 | `num_knots=2500` | 4,999 | 2,499 |
| 0.5 | `num_knots=5000` | 9,999 | 4,999 |
| 0.75 | `num_knots=7500` | 14,999 | 7,499 |
| 1 | `num_knots=10000` | 19,999 | 9,999 |
| 1.5 | `num_knots=15000` | 29,999 | 14,999 |
| 2 | `num_knots=20000` | 39,999 | 19,999 |
| 3 | `num_knots=30000` | 59,999 | 29,999 |
| 4 | `num_knots=40000` | 79,999 | 39,999 |
| 6 | `num_knots=60000` | 119,999 | 59,999 |
| 8 | `num_knots=80000` | 159,999 | 79,999 |
| 12 | `num_knots=120000` | 239,999 | 119,999 |
| 16 | `num_knots=160000` | 319,999 | 159,999 |

## Generate instances

```bash
python library/generate.py optimal-knot-placement --seeds 1-10 --out instances/
python library/generate.py optimal-knot-placement --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
