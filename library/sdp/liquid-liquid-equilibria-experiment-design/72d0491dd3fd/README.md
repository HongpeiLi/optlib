# Optimal experimental design for ternary liquid-liquid equilibria

Choose experimental effort shares $w_{i} \ge 0$ for ternary mixtures $i \in I$ that separate into two liquid phases, with $\sum_{i \in I} w_{i} = 1$. The measured phase compositions inform estimates of binary interaction parameters in the nonrandom two-liquid model. The design minimizes the sum of the parameter estimate variances when $\kappa = \mathrm{A}$ or maximizes the smallest eigenvalue of the Fisher information matrix when $\kappa = \mathrm{E}$.

- Entry: `liquid-liquid-equilibria-experiment-design/72d0491dd3fd`; class: Engineering and physical sciences
- Level: Scenario. Instances are built from a simulated application, following its rules. The seed sets the NRTL non-randomness parameter for water and the second component, and the resulting phase equilibria determine which feeds on a uniform triangular grid split into two liquids. Each feed’s information matrix comes from the sensitivities of the first two component mole fractions in both phases to the parameters being estimated.
- Reference: Duarte, Atkinson, Granjo, Oliveira (2019). [Optimal Design of Experiments for Liquid–Liquid Equilibria Characterization via Semidefinite Programming](https://eprints.lse.ac.uk/102500/1/Optimal.pdf).
- Defined by: Duarte et al. (2019), [Optimal Design of Experiments for Liquid–Liquid Equilibria Characterization via Semidefinite Programming](https://eprints.lse.ac.uk/102500/1/Optimal.pdf). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `criterion` | other | A | fixed | Task parameter fixed at its supplied value (no validated range was declared) |
| `example` | data | 3 | 1–3 | Selects the source species, reference matrices and estimated coordinates for Example 1, 2 or 3. |
| `feed_intervals_per_fifth` | size | 30 | 1–48 | Number of equal feed-composition intervals per 0.20 mole fraction on each grid axis. Thus m = 5 times this count. All resolutions retain the same identifying anchor feeds. |

No measured setting takes the solver 10 s on one thread, so the defaults are the slowest one: 9,957 variables, and the median solve over 3 seeds takes 0.69 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `feed_intervals_per_fifth=4` | 357 | 127 |
| 0.25 | `feed_intervals_per_fifth=8` | 890 | 127 |
| 0.5 | `feed_intervals_per_fifth=15` | 2,648 | 127 |
| 0.75 | `feed_intervals_per_fifth=22` | 5,456 | 127 |
| 1 | `feed_intervals_per_fifth=30` | 9,957 | 127 |
| 1.5 | `feed_intervals_per_fifth=45` | 22,090 | 127 |
| 2 | `feed_intervals_per_fifth=60` | 39,049 | 127 |
| 3 | `feed_intervals_per_fifth=90` | 87,454 | 127 |

## Generate instances

```bash
python library/generate.py liquid-liquid-equilibria-experiment-design --seeds 1-10 --out instances/
python library/generate.py liquid-liquid-equilibria-experiment-design --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.dat-s` (SDPA sparse). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by BRISK 1.7.
- Instance tiers {'trivial': 2}, crosscheck inconclusive, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
