# Model predictive control of a cart-pole between soft walls

A controller chooses bounded cart forces $u_{t}$ to bring the cart to rest at the track centre with the pole upright. It minimizes a weighted sum of squared state deviations $x_{t,i}^{2}$ and squared forces $u_{t}^{2}$ plus a quadratic terminal cost. The bounded states $x_{t,i}$ follow linearized dynamics with spring and damping forces $c_{t,w}$ at pole tip contact and must end in a contact-free invariant set.

- Entry: `hybrid-mpc-cart-pole-soft-walls/101ab1a517cf`; class: Optimal control and PDE-constrained optimization
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Each instance uses the same cart-pole dynamics and two soft walls. The seed varies wall spacing, stiffness and damping, while the study starts with a unit push and uses the applied forces and, in disturbed trials, Gaussian measurement errors to determine the state at the next solve.
- Reference: Marcucci, Tedrake (2020). [Warm Start of Mixed-Integer Programs for Model Predictive Control of Hybrid Systems](https://arxiv.org/pdf/1910.08251).
- Defined by: Marcucci and Tedrake (2020), [Warm Start of Mixed-Integer Programs for Model Predictive Control of Hybrid Systems](https://arxiv.org/pdf/1910.08251). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `applied_inputs` | other | [] | fixed | Task parameter fixed at its supplied value (no validated range was declared) |
| `disturbance_case` | data | 0 | 0–3 | Cases 0 through 3 select component standard-deviation fractions 0, 0.001, 0.003 and 0.01. |
| `horizon` | size | 60 | 20–60 | Number of prediction intervals per MIQP. |
| `minimum_push_scale` | data | 1.0 | 0.9–1.0 | Lower endpoint of the standalone synthetic push-speed interval. The published study uses a unit push for every trial. |
| `optimal_solutions` | other | [] | fixed | Task parameter fixed at its supplied value (no validated range was declared) |
| `trial_id` | data | 0 | 0–2147483647 | Disturbance-stream identifier reused at every sampling time in one trial. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 664 variables, and the median solve over 3 seeds takes 10.93 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `horizon=20` | 224 | 1,784 |
| 0.5 | `horizon=30` | 334 | 1,984 |
| 0.75 | `horizon=45` | 499 | 2,284 |
| 1 | `horizon=60` | 664 | 2,584 |
| 1.5 | `horizon=90` | 994 | 3,184 |
| 2 | `horizon=120` | 1,324 | 3,784 |
| 3 | `horizon=180` | 1,984 | 4,984 |
| 4 | `horizon=240` | 2,644 | 6,184 |
| 6 | `horizon=360` | 3,964 | 8,584 |
| 8 | `horizon=480` | 5,284 | 10,984 |
| 12 | `horizon=720` | 7,924 | 15,784 |
| 16 | `horizon=960` | 10,564 | 20,584 |
| 24 | `horizon=1440` | 15,844 | 30,184 |
| 32 | `horizon=1920` | 21,124 | 39,784 |
| 48 | `horizon=2880` | 31,684 | 58,984 |
| 64 | `horizon=3840` | 42,244 | 78,184 |
| 96 | `horizon=5760` | 63,364 | 116,584 |
| 128 | `horizon=7680` | 84,484 | 154,984 |
| 192 | `horizon=11520` | 126,724 | 231,784 |
| 256 | `horizon=15360` | 168,964 | 308,584 |
| 384 | `horizon=23040` | 253,444 | 462,184 |
| 512 | `horizon=30720` | 337,924 | 615,784 |

## Generate instances

```bash
python library/generate.py hybrid-mpc-cart-pole-soft-walls --seeds 1-10 --out instances/
python library/generate.py hybrid-mpc-cart-pole-soft-walls --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.qps` (QPS). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by COPT 8.0.6.
- Instance tiers {'easy': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
