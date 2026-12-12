# California seven-day unit commitment

Choose hourly commitments $u_{g,t}$ and dispatch levels $p_{g,t}$ for generators and power purchases to meet net load $L_t$ exactly over seven days. Minimize total operating, startup, shutdown, and ramping costs $\sum_{g\in G}\sum_{t\in T}(c_{g,t}+A_g v_{g,t}+B_g w_{g,t}+Q_g d_{g,t})$. Online generators carry spinning reserve $r_{g,t}$ to meet requirement $R_t$, while ramp limits $\rho_g^+$ and $\rho_g^-$ and minimum up and down times $U_g$ and $D_g$ constrain the schedule.

- Entry: `unitcal-7/0d98889f12ba`
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The fleet repeats a fixed sequence of California steam units, combustion turbines and fixed-price purchases, with random variation in thermal offers and steam ramp rates. Random morning and afternoon peaks shape demand over seven days, and subtracting constant generation and pond hydro gives the hourly load that the fleet must serve.
- MIPLIB instance: [unitcal_7](https://miplib.zib.de/instance_details_unitcal_7.html)
- Defined by: Johnson et al. (1996), [Equity and Efficiency of Unit Commitment in Competitive Electricity Markets](https://haas.berkeley.edu/wp-content/uploads/archive/pwp039.pdf). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_resources` | size | 7 | 4–136 | Number of individual generators and purchase transactions in the California supply portfolio. |
| `reserve_share` | difficulty | 0.06 | 0.03–0.06 | Fraction of hourly net load required as spinning reserve. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 8,232 variables, and the median solve over 3 seeds takes 10.49 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_resources=4` | 4,704 | 9,072 |
| 0.75 | `num_resources=5` | 5,880 | 11,256 |
| 1 | `num_resources=7` | 8,232 | 15,624 |
| 1.5 | `num_resources=10` | 11,760 | 22,176 |
| 2 | `num_resources=14` | 16,464 | 30,912 |
| 3 | `num_resources=21` | 24,696 | 46,200 |
| 4 | `num_resources=28` | 32,928 | 61,488 |
| 6 | `num_resources=42` | 49,392 | 92,064 |
| 8 | `num_resources=56` | 65,856 | 122,640 |
| 12 | `num_resources=84` | 98,784 | 183,792 |
| 16 | `num_resources=112` | 131,712 | 244,944 |
| 24 | `num_resources=168` | 197,568 | 367,248 |
| 32 | `num_resources=224` | 263,424 | 489,552 |
| 48 | `num_resources=336` | 395,136 | 734,160 |

## Generate instances

```bash
python library/generate.py unitcal-7 --seeds 1-10 --out instances/
python library/generate.py unitcal-7 --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'medium': 2}, crosscheck agree, structural fidelity 0.8559.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
