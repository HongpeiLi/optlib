# Student interview assignment and scheduling at a conference

Assign student $i$ to $k_{i}$ distinct companies in separate sessions from $A_{i}$, with a preference total at most one point above their best possible total $h_{i}$. Schedule $L_{j}$ to $U_{j}$ interviews per company $j$, at most $P_{j}$ simultaneously, with one interview per suite at a time. Minimize assigned scores $p_{i,j}$ plus daily charges $c_{j}$ from first interview day $f_{j}$ through last $\ell_{j}$ and weekly rent $w$ per suite.

- Entry: `conference-interview-assignment-scheduling/3d87346469f4`; class: Scheduling and timetabling
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Each student starts with up to three bookings, which guide the random preference ratings and determine which sessions to include before drawing the rest of the student’s five available sessions. For conferences with more than 50 students, company interview bounds scale with enrollment and widen as needed to cover the bookings, while each company’s parallel interview limit rises to its busiest booked session if that session has more than two interviews.
- Reference: Simonis (2016). [062: Interview Assignment Problem](https://www.csplib.org/Problems/prob062/).
- Defined by: Simonis (2016), [062: Interview Assignment Problem](https://www.csplib.org/Problems/prob062/). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_students` | size | 50 | 50–400 | Students attending the conference. Generate the Day 3 scenario at 50 and the expanded Day 4 scenario above 50. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 4,017 variables, and the median solve over 3 seeds reaches the 120 s limit.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_students=50` | 4,017 | 1,721 |
| 1.5 | `num_students=75` | 6,095 | 2,271 |
| 2 | `num_students=100` | 8,041 | 2,821 |
| 3 | `num_students=150` | 11,926 | 3,921 |
| 4 | `num_students=200` | 15,811 | 5,021 |
| 6 | `num_students=300` | 23,602 | 7,221 |
| 8 | `num_students=400` | 31,374 | 9,421 |
| 12 | `num_students=600` | 46,934 | 13,821 |
| 16 | `num_students=800` | 62,493 | 18,221 |
| 24 | `num_students=1200` | 93,656 | 27,021 |
| 32 | `num_students=1600` | 124,728 | 35,821 |
| 48 | `num_students=2400` | 186,951 | 53,421 |
| 64 | `num_students=3200` | 249,228 | 71,021 |
| 96 | `num_students=4800` | 373,703 | 106,221 |

## Generate instances

```bash
python library/generate.py conference-interview-assignment-scheduling --seeds 1-10 --out instances/
python library/generate.py conference-interview-assignment-scheduling --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'unsolved': 2}, crosscheck inconclusive, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
