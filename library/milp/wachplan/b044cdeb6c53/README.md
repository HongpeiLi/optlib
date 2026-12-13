# Crew watch scheduling for a sail training trip

Choose assignments $x_{i,t}$ for crew members $i \in C$ and watches $t \in T$ to maximize the common number of watches $k$ per member. Each watch needs two or three members, every pair must serve together at least once, and some assignments on the second and third watches are fixed. On the cyclic schedule, no member stands consecutive watches or more than two in any six consecutive watches.

- Entry: `wachplan/b044cdeb6c53`; class: Scheduling and timetabling
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Trips under 14 days have eight crew members, and longer trips have twelve. Each day has four watches, every pair or triple of crew members is eligible for each watch, and the seed determines the chronological order of the watch identifiers after the first two.
- MIPLIB instance: [wachplan](https://miplib.zib.de/instance_details_wachplan.html)
- Defined by: [Wachplan für das Segeln mit 8 Leuten](https://miplib2010.zib.de/contrib/submission2010/sebastian_orlowski/wachplan.zpl). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `trip_days` | size | 6 | 5–56 | Number of sailing days at four watches per day. Trips of at least 14 days carry a larger training crew. The range spans 20 to 224 watches and includes the submitted eight-person, 28-watch trip. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 2,209 variables, and the median solve over 3 seeds takes 29.4 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `trip_days=5` | 1,841 | 561 |
| 1 | `trip_days=6` | 2,209 | 665 |
| 1.5 | `trip_days=9` | 3,313 | 977 |
| 2 | `trip_days=12` | 4,417 | 1,289 |
| 3 | `trip_days=18` | 21,457 | 2,819 |
| 4 | `trip_days=24` | 28,609 | 3,731 |
| 6 | `trip_days=36` | 42,913 | 5,555 |
| 8 | `trip_days=48` | 57,217 | 7,379 |
| 12 | `trip_days=72` | 85,825 | 11,027 |
| 16 | `trip_days=96` | 114,433 | 14,675 |
| 24 | `trip_days=144` | 171,649 | 21,971 |
| 32 | `trip_days=192` | 228,865 | 29,267 |
| 48 | `trip_days=288` | 343,297 | 43,859 |

## Generate instances

```bash
python library/generate.py wachplan --seeds 1-10 --out instances/
python library/generate.py wachplan --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity 0.8041.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
