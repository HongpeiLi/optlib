# Patient transport to and from medical appointments

Choose routes $x_{v,i,j,k}$ for eligible vehicles to maximize the number of completed patient requests $\sum_{r \in R} y_{r}$. A round trip counts once, only when both directions are served. Travel and service times $g_{v,i,j}$ and $s_i$ must fit vehicle availability windows $[a_{v,k},h_{v,k}]$, pickups and drop-offs must meet appointment limits $L_{r,b}$ and $U_{r,b}$, and passenger loads $q_i$ must stay within vehicle capacities $c_v$.

- Entry: `patient-transportation-medical-appointments/a9d6e01e4a4e`; class: Transportation and routing
- Level: Scenario. Instances are built from a simulated application, following its rules. Patient homes are sampled within six kilometres of two medical centres, most patients attend their local centre, and travel times follow straight-line distances at 50 km/h, rounded up to whole minutes. Each requested direction creates a pickup and a drop-off, appointment times set their service windows, and patient categories and vehicle shifts determine which vehicles and travel arcs are available.
- Reference: Thomas, Cappart, Schaus, Rousseau. [082: Patient Transportation Problem](https://www.csplib.org/Problems/prob082/).
- Defined by: Thomas et al., [082: Patient Transportation Problem](https://www.csplib.org/Problems/prob082/). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `max_wait_time` | difficulty | 35 | 30–60 | Transport-window minutes. Shorter windows reduce opportunities to combine trips. |
| `num_requests` | size | 12 | 10–60 | Number of patient itineraries. |
| `num_vehicles` | size | 2 | 2–10 | Fleet size. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 1,140 variables, and the median solve over 3 seeds reaches the 120 s limit.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_requests=10`, `num_vehicles=2` | 3,106 | 17,675 |
| 1 | `num_requests=12`, `num_vehicles=2` | 1,727 | 9,473 |
| 1.5 | `num_requests=18`, `num_vehicles=3` | 4,589 | 26,149 |
| 2 | `num_requests=24`, `num_vehicles=4` | 12,375 | 72,080 |
| 3 | `num_requests=36`, `num_vehicles=6` | 67,207 | 398,471 |
| 4 | `num_requests=48`, `num_vehicles=8` | 103,277 | 613,075 |
| 6 | `num_requests=72`, `num_vehicles=12` | 540,972 | 3,230,133 |

## Generate instances

```bash
python library/generate.py patient-transportation-medical-appointments --seeds 1-10 --out instances/
python library/generate.py patient-transportation-medical-appointments --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'medium': 1, 'hard': 1}, crosscheck inconclusive, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
