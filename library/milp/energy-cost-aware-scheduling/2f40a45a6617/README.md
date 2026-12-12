# Cloud task scheduling with time-varying electricity prices

Choose task starts $x_{j,m,s}$ within the allowed windows $W_{j}$ and server operating periods $v_{m,t}$. Each task runs without interruption on one server, where concurrent tasks share processor, memory and input/output capacities $c_{m,r}$. The schedule minimizes the cost of task power $p_{j}$ and server idle power $h_{m}$ at forecast prices $f_{t}$, plus start-up charges $a_{m}$ and shut-down charges $b_{m}$.

- Entry: `energy-cost-aware-scheduling/2f40a45a6617`; class: Scheduling and timetabling
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Tasks have random durations and resource demands, and their power use increases with total demand plus a random allowance. A random assignment of tasks to servers sets a feasible time inside each task’s window and a peak load that each server’s capacity must cover. Forecast electricity prices peak in the morning and evening, and actual prices include a random adjustment.
- Reference: Simonis, O’Sullivan, Mehta, Hurley, Cauwer (2014). [Energy-Cost Aware Scheduling/Forecasting Competition](https://www.csplib.org/Problems/prob059/assets/iconchallenge.pdf).
- Defined by: Simonis et al. (2014), [Energy-Cost Aware Scheduling/Forecasting Competition](https://www.csplib.org/Problems/prob059/assets/iconchallenge.pdf). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_servers` | size | 3 | 1–40 | Number of physical servers available. |
| `num_tasks` | size | 56 | 1–2048 | Number of customer tasks arriving for the day. |
| `resolution_index` | other | 3 | 0–3 | Selects q from the ordered list 5, 10, 15, 30 minutes, using zero-based indexing. |
| `window_slack` | difficulty | 2 | 0–3 | Maximum extra periods on each side of a planted execution. Smaller values tighten time windows. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 960 variables, and the median solve over 3 seeds takes 20.71 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_servers=1`, `num_tasks=7` | 162 | 359 |
| 0.25 | `num_servers=1`, `num_tasks=14` | 185 | 392 |
| 0.5 | `num_servers=2`, `num_tasks=28` | 451 | 820 |
| 0.75 | `num_servers=2`, `num_tasks=42` | 546 | 852 |
| 1 | `num_servers=3`, `num_tasks=56` | 973 | 1,280 |
| 1.5 | `num_servers=4`, `num_tasks=84` | 1,590 | 1,722 |
| 2 | `num_servers=6`, `num_tasks=112` | 2,904 | 2,560 |
| 3 | `num_servers=9`, `num_tasks=168` | 5,719 | 3,880 |
| 4 | `num_servers=12`, `num_tasks=224` | 9,822 | 5,192 |
| 6 | `num_servers=18`, `num_tasks=336` | 20,466 | 7,788 |
| 8 | `num_servers=24`, `num_tasks=448` | 35,604 | 10,420 |
| 12 | `num_servers=36`, `num_tasks=672` | 76,122 | 15,630 |
| 16 | `num_servers=48`, `num_tasks=896` | 133,680 | 20,912 |
| 24 | `num_servers=72`, `num_tasks=1344` | 298,728 | 31,368 |
| 32 | `num_servers=96`, `num_tasks=1792` | 529,632 | 41,824 |

## Generate instances

```bash
python library/generate.py energy-cost-aware-scheduling --seeds 1-10 --out instances/
python library/generate.py energy-cost-aware-scheduling --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
