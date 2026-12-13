# Minimum-cost railway line planning

Each candidate route $r \in R$ either stays idle or operates at one frequency, with $x_{r,f,c}=1$ selecting $f$ trains per hour and $c$ coaches per train. The plan minimizes hourly fleet and distance-based operating costs. On each track link $e \in E$, services together must provide at least $D_e$ seats per hour and run between $\underline{h}_{e}$ and $\bar{h}_{e}$ trains per hour.

- Entry: `sp97ar/9972041d4517`
- Level: Scenario. Instances are built from a simulated application, following its rules. Stations have random spacing along two corridors joined at interchanges, with a shuttle on every link and longer routes sampled from paths through the network. Random passenger flows follow shortest paths and determine link demand up to each shuttle’s capacity, while route distance and travel time, including turnaround, determine the cost of each service configuration.
- MIPLIB instance: [sp97ar](https://miplib.zib.de/instance_details_sp97ar.html)
- Defined by: Bussieck et al. (2003), [A Fast Algorithm for Near Cost Optimal Line Plans](https://depositonce.tu-berlin.de/bitstreams/64553167-c9ed-4d2c-95c4-218b849747b4/download). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `districts` | size | 9 | 6–384 | Number of successive rail districts, each containing one station on each of two regional corridors. |
| `routes_per_link` | difficulty | 4 | 2–10 | Number of through itineraries sampled per anchor link before network-wide deduplication. Increasing it expands the service alternatives. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 2,058 variables, and the median solve over 3 seeds takes 15.12 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `districts=6` | 1,386 | 108 |
| 0.75 | `districts=7` | 1,512 | 120 |
| 1 | `districts=9` | 2,058 | 161 |
| 1.5 | `districts=14` | 3,433 | 265 |
| 2 | `districts=18` | 4,410 | 342 |
| 3 | `districts=27` | 6,604 | 512 |
| 4 | `districts=36` | 9,082 | 699 |
| 6 | `districts=54` | 13,545 | 1,047 |
| 8 | `districts=72` | 18,007 | 1,394 |
| 12 | `districts=108` | 27,426 | 2,113 |
| 16 | `districts=144` | 36,382 | 2,809 |
| 24 | `districts=216` | 54,432 | 4,209 |
| 32 | `districts=288` | 73,006 | 5,633 |
| 48 | `districts=432` | 109,599 | 8,456 |
| 64 | `districts=576` | 145,803 | 11,260 |
| 96 | `districts=864` | 219,324 | 16,921 |
| 128 | `districts=1152` | 292,047 | 22,544 |
| 192 | `districts=1728` | 437,892 | 33,809 |

## Generate instances

```bash
python library/generate.py sp97ar --seeds 1-10 --out instances/
python library/generate.py sp97ar --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'unsolved': 2}, crosscheck agree, structural fidelity 0.9267.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
