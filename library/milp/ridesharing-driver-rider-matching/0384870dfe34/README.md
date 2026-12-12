# Fixed-route ridesharing with seat limits and time windows

Choose assignments $x_{r,d}$ to serve as many riders as possible, matching each to at most one driver whose route visits pickup before drop-off. Arrival and departure times $a_{d,k}$ and $b_{d,k}$ must respect travel times $t_{d,k}$, driver windows $[e^{\mathrm{o}}_d,\ell^{\mathrm{o}}_d]$ and rider windows $[e^{\mathrm{r}}_r,\ell^{\mathrm{r}}_r]$, with at most $B_d$ passengers per segment. Each flexible driver either drives ($z_s=1$) or rides with another driver ($z_s=0$).

- Entry: `ridesharing-driver-rider-matching/0384870dfe34`; class: Transportation and routing
- Level: Scenario. Instances are built from a simulated application, following its rules. Drivers follow shortest paths along a fast avenue on a road grid, with two to four seats drawn at random and time windows based on travel time and a random commute time. Shifters request the trips they offer, while other riders draw pickup and drop-off stops along the avenue, where only drivers who pass both stops in order can serve them.
- Reference: Armant. [060: Ridesharing](https://www.csplib.org/Problems/prob060/).
- Defined by: Armant, [060: Ridesharing](https://www.csplib.org/Problems/prob060/). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `locations` | size | 50 | 50–400 | Number of grid locations. |
| `offers` | size | 20 | 20–150 | Number of offered trips. |
| `requests` | size | 50 | 50–400 | Number of requested trips. |
| `shifter_fraction` | difficulty | 0.3 | 0.1–0.3 | Fraction of offer users who can ride instead. Changes the coupling between passenger demand and available seats. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 1,138 variables, and the median solve over 3 seeds takes 36.47 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `locations=50`, `offers=20`, `requests=50` | 1,115 | 2,779 |
| 1.5 | `locations=75`, `offers=30`, `requests=75` | 2,469 | 6,301 |
| 2 | `locations=100`, `offers=40`, `requests=100` | 4,167 | 10,710 |
| 3 | `locations=150`, `offers=60`, `requests=150` | 8,740 | 23,043 |
| 4 | `locations=200`, `offers=80`, `requests=200` | 15,042 | 40,111 |
| 6 | `locations=300`, `offers=120`, `requests=300` | 31,541 | 85,635 |
| 8 | `locations=400`, `offers=160`, `requests=400` | 57,926 | 159,545 |
| 12 | `locations=600`, `offers=240`, `requests=600` | 120,232 | 334,551 |
| 16 | `locations=800`, `offers=320`, `requests=800` | 205,641 | 576,946 |
| 24 | `locations=1200`, `offers=480`, `requests=1200` | 446,127 | 1,264,560 |

## Generate instances

```bash
python library/generate.py ridesharing-driver-rider-matching --seeds 1-10 --out instances/
python library/generate.py ridesharing-driver-rider-matching --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'trivial': 1, 'medium': 1}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
