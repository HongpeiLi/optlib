# Fuel break treatment selection for wildfire containment

Choose fuel break treatments $x_{i}$ within a length budget $B$ to maximize protected area $\sum_{j \in J} v_{j} y_{j}$ across simulated wildfires. Containment $y_{j}=1$ requires the network to split the fire’s footprint and every segment in the ignition polygon’s boundary $S_{j}$ to be treated and meet the flame length limit. The benefit $v_{j}$ counts hectares outside that polygon, either across all land or within the wildland–urban interface alone.

- Entry: `fuel-break-treatment-prioritization/c86488d44642`; class: Production, supply chain and natural resources
- Level: Scenario. Instances are built from a simulated application, following its rules. Fuel breaks form a randomly spaced grid, treatment costs follow segment lengths, and fires with randomly sized elliptical footprints touch or cross the network. Where the network splits a fire, the breaks bordering the piece containing its ignition point and the simulated flame lengths along them determine whether treatment can protect the land or wildland–urban interface elsewhere in its footprint.
- Reference: Nguyen, Wei, Belval, Thompson, Gannon, Young, O’Connor, Calkin (2024). [An optimization model to prioritize fuel treatments within a landscape fuel break network](https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0313591&type=printable).
- Defined by: Nguyen et al. (2024), [An optimization model to prioritize fuel treatments within a landscape fuel break network](https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.0313591&type=printable). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `break_count` | size | 384 | 24–3072 | Number of candidate treatment segments. |
| `budget_level` | difficulty | 4 | 1–10 | Budget in tenths of total network length. |
| `encounter_count` | size | 6000 | 20–53906 | Number of intersecting fires before the optional largest-fire exclusion. |
| `exclude_large` | data | False | fixed | Exclude the largest fifth of encountering fires. |
| `threshold_case` | difficulty | 2 | 0–3 | Indices 0 through 3 select 2 ft, 4 ft, 8 ft and INF respectively. |
| `use_wui` | data | False | fixed | Select AWB when true and AFB otherwise. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 6,384 variables, and the median solve over 3 seeds takes 14.26 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `break_count=48`, `encounter_count=750` | 798 | 618 |
| 0.25 | `break_count=96`, `encounter_count=1500` | 1,596 | 1,234 |
| 0.5 | `break_count=192`, `encounter_count=3000` | 3,192 | 2,480 |
| 0.75 | `break_count=288`, `encounter_count=4500` | 4,788 | 3,721 |
| 1 | `break_count=384`, `encounter_count=6000` | 6,384 | 4,966 |
| 1.5 | `break_count=576`, `encounter_count=9000` | 9,576 | 7,444 |
| 2 | `break_count=768`, `encounter_count=12000` | 12,768 | 9,948 |
| 3 | `break_count=1152`, `encounter_count=18000` | 19,152 | 14,906 |
| 4 | `break_count=1536`, `encounter_count=24000` | 25,536 | 19,885 |
| 6 | `break_count=2304`, `encounter_count=36000` | 38,304 | 29,803 |
| 8 | `break_count=3072`, `encounter_count=48000` | 51,072 | 39,768 |
| 12 | `break_count=4608`, `encounter_count=72000` | 76,608 | 59,643 |
| 16 | `break_count=6144`, `encounter_count=96000` | 102,144 | 79,516 |
| 24 | `break_count=9216`, `encounter_count=144000` | 153,216 | 119,327 |
| 32 | `break_count=12288`, `encounter_count=192000` | 204,288 | 158,768 |
| 48 | `break_count=18432`, `encounter_count=288000` | 306,432 | 238,512 |

## Generate instances

```bash
python library/generate.py fuel-break-treatment-prioritization --seeds 1-10 --out instances/
python library/generate.py fuel-break-treatment-prioritization --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'trivial': 1, 'medium': 1}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
