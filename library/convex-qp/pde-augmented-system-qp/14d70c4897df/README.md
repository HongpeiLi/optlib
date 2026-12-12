# Minimum energy flow on a three-dimensional Laplace grid

Choose a directional value $x_{c}+d_{c}$ for each link $c\in C$ joining neighboring grid nodes or connecting a boundary node to the exterior. The objective minimizes the sum of squared deviations from one on links between nodes. Each link value satisfies $x_{c}+d_{c}\ge\ell_{c}$, and the signed sum of incident values equals $b_{i,j,k}=1$ at every node $(i,j,k)\in R$.

- Entry: `pde-augmented-system-qp/14d70c4897df`; class: Network design and telecommunications
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The box dimensions fix the grid, its directional links and the exterior columns on each face, so every seed gives the same model at a given size. Each node has a balance target of one, and the quadratic objective gives unit weight to links between neighboring nodes and zero weight to exterior columns.
- Reference: Gould (1994). [AUG3DQP](https://raw.githubusercontent.com/ralna/SIF/master/AUG3DQP.SIF).
- Defined by: Gould (1994), [AUG3DQP](https://raw.githubusercontent.com/ralna/SIF/master/AUG3DQP.SIF). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `nx` | size | 22 | 4–160 | Number of nodes along the x axis. |
| `ny` | size | 20 | 4–160 | Number of nodes along the y axis. |
| `nz` | size | 18 | 4–160 | Number of nodes along the z axis. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 27,291 variables, and the median solve over 3 seeds takes 0.84 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `nx=4`, `ny=4`, `nz=4` | 327 | 64 |
| 0.25 | `nx=6`, `ny=5`, `nz=4` | 570 | 120 |
| 0.5 | `nx=11`, `ny=10`, `nz=9` | 3,840 | 990 |
| 0.75 | `nx=16`, `ny=15`, `nz=14` | 12,060 | 3,360 |
| 1 | `nx=22`, `ny=20`, `nz=18` | 27,291 | 7,920 |
| 1.5 | `nx=33`, `ny=30`, `nz=27` | 88,176 | 26,730 |
| 2 | `nx=44`, `ny=40`, `nz=36` | 204,315 | 63,360 |
| 3 | `nx=66`, `ny=60`, `nz=54` | 673,635 | 213,840 |
| 4 | `nx=88`, `ny=80`, `nz=72` | 1,577,811 | 506,880 |
| 6 | `nx=132`, `ny=120`, `nz=108` | 5,260,971 | 1,710,720 |

## Generate instances

```bash
python library/generate.py pde-augmented-system-qp --seeds 1-10 --out instances/
python library/generate.py pde-augmented-system-qp --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
