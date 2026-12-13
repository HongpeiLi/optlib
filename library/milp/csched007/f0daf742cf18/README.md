# Cumulative scheduling with minimum total waiting time

Choose an integer start time $s_j$ for each job $j \in J$ to minimize total waiting time $\sum_{j \in J}(s_j-r_j)$. Each job runs without interruption for $p_j$ time units, starts no earlier than its release date $r_j$, and finishes by its due date $d_j$. Each running job uses $c_j$ units of the shared machine’s capacity, and the combined load $z_t$ must stay within capacity $C$.

- Entry: `csched007/f0daf742cf18`; class: Scheduling and timetabling
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Jobs are shuffled into paired lanes on a machine of capacity 25, and each pair randomly splits five units of demand between its two lanes. Each job gets a random window width and a duration drawn within that window, with release and due dates set so jobs in the same lane can run back to back.
- MIPLIB instance: [csched007](https://miplib.zib.de/instance_details_csched007.html)
- Defined by: Yunes (2009), [CuSPLIB 1.0: A Library of Single-Machine Cumulative Scheduling Problems](http://moya.bus.miami.edu/~tallys/cusplib/). The publication MIPLIB cites for this instance.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_jobs` | size | 30 | 2–400 | Number of jobs competing for the single machine. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 1,097 variables, and the median solve over 3 seeds takes 25.68 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_jobs=4` | 316 | 213 |
| 0.25 | `num_jobs=8` | 392 | 225 |
| 0.5 | `num_jobs=15` | 648 | 246 |
| 0.75 | `num_jobs=22` | 896 | 267 |
| 1 | `num_jobs=30` | 1,084 | 291 |
| 1.5 | `num_jobs=45` | 1,511 | 336 |
| 2 | `num_jobs=60` | 2,189 | 581 |
| 3 | `num_jobs=90` | 3,052 | 671 |
| 4 | `num_jobs=120` | 4,042 | 961 |
| 6 | `num_jobs=180` | 5,895 | 1,341 |
| 8 | `num_jobs=240` | 8,038 | 1,721 |
| 12 | `num_jobs=360` | 11,791 | 2,681 |
| 16 | `num_jobs=480` | 16,203 | 3,441 |

## Generate instances

```bash
python library/generate.py csched007 --seeds 1-10 --out instances/
python library/generate.py csched007 --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 1, 'unsolved': 1}, crosscheck agree, structural fidelity 0.9185.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
