# Minimum-volume truss topology design with a compliance bound

Choose a volume $t_{i} \ge 0$ for each candidate bar $i \in I$ to minimize total volume $\sum_{i \in I} t_{i}$. A bar with $t_{i}=0$ is omitted. The retained bars must carry a single load with force components $f_{p}$ in equilibrium, and the work of that load must stay within the compliance bound $\gamma$.

- Entry: `truss-topology-design/ddcc005d7a83`; class: Engineering and physical sciences
- Level: Scenario. Instances are built from a simulated application, following its rules. Each movable joint on a wall-supported grid connects to the preceding column by a horizontal bar and a diagonal bar, with extra bars sampled from nearby connections that pass through no intermediate joint. Each bar’s length, direction and common steel modulus determine its stiffness per unit volume, while the total downward load along the bottom row and the span set the compliance bound.
- Reference: Fiala, Kočvara, Stingl (2013). [PENLAB: A MATLAB solver for nonlinear semidefinite optimization](https://arxiv.org/pdf/1311.5240).
- Defined by: Fiala et al. (2013), [PENLAB: A MATLAB solver for nonlinear semidefinite optimization](https://arxiv.org/pdf/1311.5240). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `extra_bars_per_joint` | difficulty | 3 | 1–5 | Target number of additional eligible members sampled at each movable joint beyond its two backbone members. Larger values expand the design alternatives. |
| `free_joint_count` | size | 72 | 2–880 | Number of movable planar joints in the cantilever. Each adds two displacement coordinates. The resulting PSD orders range from 5 to 1761. |
| `span_deflection_ratio` | difficulty | 360.0 | 200.0–600.0 | Cantilever span divided by the allowable load-weighted mean downward displacement. Larger values tighten the compliance bound. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 10,905 variables, and the median solve over 3 seeds takes 0.37 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `free_joint_count=9` | 211 | 190 |
| 0.25 | `free_joint_count=18` | 771 | 703 |
| 0.5 | `free_joint_count=36` | 2,850 | 2,701 |
| 0.75 | `free_joint_count=54` | 6,229 | 5,995 |
| 1 | `free_joint_count=72` | 10,905 | 10,585 |
| 1.5 | `free_joint_count=108` | 24,142 | 23,653 |
| 2 | `free_joint_count=144` | 42,567 | 41,905 |
| 3 | `free_joint_count=216` | 94,972 | 93,961 |
| 4 | `free_joint_count=288` | 168,117 | 166,753 |
| 6 | `free_joint_count=432` | 376,609 | 374,545 |
| 8 | `free_joint_count=576` | 668,049 | 665,281 |
| 12 | `free_joint_count=864` | 1,499,770 | 1,495,585 |
| 16 | `free_joint_count=1152` | 2,663,277 | 2,657,665 |

## Generate instances

```bash
python library/generate.py truss-topology-design --seeds 1-10 --out instances/
python library/generate.py truss-topology-design --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.dat-s` (SDPA sparse). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by BRISK 1.7.
- Instance tiers {'trivial': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-15.
