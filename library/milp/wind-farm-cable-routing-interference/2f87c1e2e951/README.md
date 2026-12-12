# Offshore wind turbine placement and cable routing with wake effects

Choose turbine sites $y_{i}$ and cable routes $x_{u,v}$ to minimize total turbine, foundation and cable costs. The selected cables must form a tree connecting every installed turbine to the substation $r$. Turbines must be at least $D$ apart, and their combined annual production must meet the quota $Q$ after pairwise wake losses $a_{i,j}$ are deducted.

- Entry: `wind-farm-cable-routing-interference/2f87c1e2e951`; class: Energy and utilities
- Level: Scenario. Instances are built from a simulated application, following its rules. Candidate sites are sampled from an offshore survey grid with a substation at its center. Sites within 3.2 km of one another or the substation have cable links priced by length, local water depth sets foundation costs, and a synthetic wind rose with a randomly drawn prevailing direction determines annual production and wake losses between turbines.
- Reference: Pedersen, Lindner, Rehfeldt, Koch (2025). [Integrated Wind Farm Design: Optimizing Turbine Placement and Cable Routing with Wake Effects](https://arxiv.org/pdf/2501.07203).
- Defined by: Pedersen et al. (2025), [Integrated Wind Farm Design: Optimizing Turbine Placement and Cable Routing with Wake Effects](https://arxiv.org/pdf/2501.07203). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_sites` | size | 34 | 24–500 | Number of candidate turbine positions sampled from the survey catalog. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 1,183 variables, and the median solve over 3 seeds takes 42.72 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_sites=24` | 594 | 859 |
| 0.75 | `num_sites=26` | 679 | 978 |
| 1 | `num_sites=34` | 1,163 | 1,698 |
| 1.5 | `num_sites=51` | 2,661 | 3,968 |
| 2 | `num_sites=68` | 4,644 | 6,928 |
| 3 | `num_sites=102` | 10,151 | 15,073 |
| 4 | `num_sites=136` | 17,990 | 26,757 |
| 6 | `num_sites=204` | 39,480 | 58,432 |
| 8 | `num_sites=272` | 71,582 | 106,801 |
| 12 | `num_sites=408` | 161,104 | 240,759 |
| 16 | `num_sites=544` | 283,942 | 423,512 |
| 24 | `num_sites=816` | 640,518 | 957,161 |

## Generate instances

```bash
python library/generate.py wind-farm-cable-routing-interference --seeds 1-10 --out instances/
python library/generate.py wind-farm-cable-routing-interference --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
