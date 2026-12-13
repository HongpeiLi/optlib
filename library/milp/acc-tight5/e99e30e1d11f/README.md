# Atlantic Coast Conference basketball scheduling

Schedule a double round robin for the nine teams in $I$ over the eighteen dates in $T$, with four games and one bye per date. Choosing $x_{i,j,k}=1$ sends team $i$ to team $j$ on date $k$ and gives team $i$ the return game at home on date $r(k)$. The goal is a feasible schedule that meets weekend quotas on $W$, respects streak limits and honors team commitments.

- Entry: `acc-tight5/e99e30e1d11f`; class: Scheduling and timetabling
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Every instance uses the same nine ACC teams and 18 dates, with fixed return dates, rivalry pairings, and team commitments that determine which games can be played at each venue. Only the order of the two teams in each listed rivalry is random, and that order determines how the model enumerates possible matchups for each date.
- MIPLIB instance: [acc-tight5](https://miplib.zib.de/instance_details_acc-tight5.html)
- Defined by: Nemhauser and Trick (1998), [Scheduling a Major College Basketball Conference](https://www.or.mist.i.u-tokyo.ac.jp/takeda/FreshmanCourse/NemhauserTrick.pdf). The publication MIPLIB cites for this instance.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `team_count` | size | 9 | 9–9 | Number of universities in the specified conference. Read this parameter when constructing the roster and its 2·team_count dates. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 3,014 variables, and the median solve over 3 seeds takes 83.43 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 |  | 3,016 | 2,455 |

## Generate instances

```bash
python library/generate.py acc-tight5 --seeds 1-10 --out instances/
python library/generate.py acc-tight5 --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'medium': 1, 'unsolved': 1}, crosscheck inconclusive, structural fidelity 0.6628.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
