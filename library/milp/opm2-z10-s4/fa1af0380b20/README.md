# Precedence-constrained knapsack for open-pit mining

The mine chooses which whole blocks to extract in one period ($x_{b}$) to maximize total net value $\sum_{b \in B} v_{b} x_{b}$. To maintain the pit slope, extracting a block requires extracting every overlying prerequisite, even one with negative net value. Total use of each resource must stay within its capacity, $\sum_{b \in B} u_{r,b} x_{b} \le c_{r}$.

- Entry: `opm2-z10-s4/fa1af0380b20`
- Level: Scenario. Instances are built from a simulated application, following its rules. Blocks fill a regular three-dimensional grid, and a 45-degree slope rule determines which overlying blocks must be removed before each block can be mined. Each block’s net value is drawn from a wider range at greater depth, its use of each resource is drawn uniformly from 0 to 4,094, and each resource has a capacity of 2,144 times the cube of the mine height.
- MIPLIB instance: [opm2-z10-s4](https://miplib.zib.de/instance_details_opm2-z10-s4.html)
- Defined by: Espinoza et al. (2015), [The precedence constrained knapsack problem: Separating maximally violated inequalities](https://mgoycool.github.io/papers/15espinoza_dam.pdf). The instance submitter's own description or model of the problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `block_budget` | size | 720 | 50–25600 | Number of blocks available to form a complete benchmark-shaped deposit. Use the largest integer height h for which h * floor(5h/2)^2 fits this budget. Budgets 50, 3200, 6250 and 25600 realize heights 2, 8, 10 and 16 respectively. |
| `num_resources` | difficulty | 8 | 1–8 | Number of simultaneous resource limits. Each additional resource adds a separate consumption test for the same extraction decisions. Eight reproduces the reference resource count. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 720 variables, and the median solve over 3 seeds takes 14.66 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `block_budget=90` | 50 | 113 |
| 0.25 | `block_budget=180` | 147 | 442 |
| 0.5 | `block_budget=360` | 147 | 442 |
| 0.75 | `block_budget=540` | 400 | 1,644 |
| 1 | `block_budget=720` | 720 | 3,496 |
| 1.5 | `block_budget=1080` | 720 | 3,496 |
| 2 | `block_budget=1440` | 1,350 | 8,417 |
| 3 | `block_budget=2160` | 2,023 | 14,782 |
| 4 | `block_budget=2880` | 2,023 | 14,782 |
| 6 | `block_budget=4320` | 3,200 | 26,456 |
| 8 | `block_budget=5760` | 4,356 | 39,208 |
| 12 | `block_budget=8640` | 8,019 | 88,866 |
| 16 | `block_budget=11520` | 10,800 | 129,452 |
| 24 | `block_budget=17280` | 17,150 | 236,153 |
| 32 | `block_budget=23040` | 20,535 | 301,062 |
| 48 | `block_budget=34560` | 29,988 | 488,520 |
| 64 | `block_budget=46080` | 41,971 | 771,426 |
| 96 | `block_budget=69120` | 66,550 | 1,446,949 |
| 128 | `block_budget=92160` | 86,400 | 2,044,280 |
| 192 | `block_budget=138240` | 137,200 | 3,761,644 |
| 256 | `block_budget=184320` | 183,799 | 5,541,198 |
| 384 | `block_budget=276480` | 264,915 | 8,943,682 |
| 512 | `block_budget=368640` | 366,951 | 13,869,302 |

## Generate instances

```bash
python library/generate.py opm2-z10-s4 --seeds 1-10 --out instances/
python library/generate.py opm2-z10-s4 --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity 0.9486.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
