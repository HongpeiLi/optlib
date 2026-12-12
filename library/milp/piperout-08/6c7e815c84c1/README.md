# Pipe routing with flexibility constraints

Choose segment directions $y_{i,d}$ and lengths $u_{i,d}$ to connect two equipment nozzles on a three-dimensional grid at minimum total cost for pipe length, right-angle bends and supports. The route must follow the prescribed nozzle directions and maintain clearance $g$ from equipment and fixed pipes. Each bend needs a support in a selected zone $v_{i,z}$, and the pipe must flex enough to keep thermal expansion stress within its limit.

- Entry: `piperout-08/6c7e815c84c1`
- Level: Scenario. Instances are built from a simulated application, following its rules. Pipes connect facing nozzles on two equipment banks with randomly chosen spacing, nozzle elevations and pipe diameters. Diameter sets the pipe tariff, and estimated cost sets the routing order. At a randomly chosen stage, equipment, completed pipes with randomly chosen peak heights, and the nozzle segments of later pipes form the obstacles for the current route.
- MIPLIB instance: [piperout-08](https://miplib.zib.de/instance_details_piperout-08.html)
- Defined by: Belov et al. (2017), [An Optimization Model for 3D Pipe Routing with Flexibility Constraints](https://researchmgt.monash.edu/ws/portalfiles/portal/257708132/93759696_oa.pdf). The publication MIPLIB cites for this instance.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `equipment_count` | size | 5 | 5–136 | Equipment in the underlying plant, including its rack. Additional process equipment brings its own nozzle connections and sequential obstacles. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 4,120 variables, and the median solve over 3 seeds takes 31.75 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `equipment_count=5` | 4,120 | 1,232 |
| 1.5 | `equipment_count=8` | 6,154 | 3,017 |
| 2 | `equipment_count=10` | 6,514 | 3,157 |
| 3 | `equipment_count=15` | 10,890 | 8,057 |
| 4 | `equipment_count=20` | 12,960 | 10,472 |
| 6 | `equipment_count=30` | 16,230 | 14,287 |
| 8 | `equipment_count=40` | 26,520 | 26,292 |
| 12 | `equipment_count=60` | 22,950 | 22,127 |
| 16 | `equipment_count=80` | 32,670 | 33,467 |
| 24 | `equipment_count=120` | 50,670 | 54,467 |
| 32 | `equipment_count=160` | 87,180 | 97,062 |
| 48 | `equipment_count=240` | 106,560 | 119,672 |
| 64 | `equipment_count=320` | 120,240 | 135,632 |
| 96 | `equipment_count=480` | 165,060 | 187,922 |
| 128 | `equipment_count=640` | 351,240 | 405,132 |

## Generate instances

```bash
python library/generate.py piperout-08 --seeds 1-10 --out instances/
python library/generate.py piperout-08 --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck inconclusive, structural fidelity 0.6873.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
