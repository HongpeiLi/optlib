# Multi-mode workforce leveling with shift availability

For each shutdown job $j \in J$, choose a mode and start time $(m,t) \in \mathcal{A}_{j}$ that fit the job within one shift of its trade and meet the deadline $T$. The schedule respects job precedence $E$ and minimizes total hiring cost $\sum_{k \in K} c_{k} R_{k}$, with the workforce $R_{k}$ hired for each trade $k \in K$ covering its peak demand from concurrent jobs.

- Entry: `30n20b8/47a584c1bff8`; class: Scheduling and timetabling
- Level: Scenario. Instances are built from a simulated application, following its rules. Jobs form chains with random precedence links across stages, and each job gets a trade and three randomly drawn durations, with larger crews finishing sooner. The deadline is the rounded-down average of the project lengths when every job starts as early as possible in its fastest or slowest mode, and each mode admits only starts that fit its full duration within a trade shift by that deadline.
- MIPLIB instance: [30n20b8](https://miplib.zib.de/instance_details_30n20b8.html)
- Defined by: Coughlan et al. (2010), [A Branch-and-Price Algorithm for Multi-Mode Resource Leveling](https://optimization-online.org/wp-content/uploads/2010/03/2558.pdf). The publication MIPLIB cites for this instance.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `calendar` | difficulty | 5 | 1–5 | Selects calendar C1 through C5. Reuse the same seed and network setting across calendars to retain identical jobs and precedences. |
| `dense_network` | difficulty | True | fixed | Use 2N precedence edges when true and round(1.4N) edges when false, where N is the number of jobs. |
| `num_jobs` | size | 20 | 8–240 | Number of jobs performed during one plant shutdown. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 2,172 variables, and the median solve over 3 seeds takes 16.86 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_jobs=8` | 658 | 130 |
| 0.5 | `num_jobs=10` | 885 | 148 |
| 0.75 | `num_jobs=15` | 1,713 | 203 |
| 1 | `num_jobs=20` | 2,124 | 216 |
| 1.5 | `num_jobs=30` | 3,668 | 283 |
| 2 | `num_jobs=40` | 6,472 | 372 |
| 3 | `num_jobs=60` | 10,685 | 487 |
| 4 | `num_jobs=80` | 15,265 | 602 |
| 6 | `num_jobs=120` | 23,948 | 813 |
| 8 | `num_jobs=160` | 31,167 | 1,010 |
| 12 | `num_jobs=240` | 52,446 | 1,434 |
| 16 | `num_jobs=320` | 68,301 | 1,831 |
| 24 | `num_jobs=480` | 105,095 | 2,635 |
| 32 | `num_jobs=640` | 145,230 | 3,445 |
| 48 | `num_jobs=960` | 213,764 | 5,037 |
| 64 | `num_jobs=1280` | 290,367 | 6,645 |
| 96 | `num_jobs=1920` | 448,653 | 9,852 |

## Generate instances

```bash
python library/generate.py 30n20b8 --seeds 1-10 --out instances/
python library/generate.py 30n20b8 --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity 0.877.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
