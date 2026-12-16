# Order-two moment relaxation of power dispatch with quartic costs

The relaxation chooses joint output moments $y_{\alpha}$ for three generators in $U$ over four periods in $T$ to minimize linear and quartic generation costs with coefficients $c_g$ and $k_g$. Positive semidefinite constraints encode output bounds $a_{t,g}$ and $b_{t,g}$, ramp limits $r^{+}_{g}$ and $r^{-}_{g}$, demand $d_t$ in each period, and a minimum total output $h$ for the first generator.

- Entry: `power-dispatch-moment/25f06874374b`; class: Energy and utilities
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Three reference generator types repeat in order across the fleet. The first three units have fixed ratings, while additional units draw ratings that scale their output bounds, ramp limits and quartic cost coefficients. Each period’s demand equals its reference demand plus a seed-dependent increment, with the sum scaled to the fleet’s output at a reference dispatch.
- Reference: Lasserre (2001). [Global Optimization with Polynomials and the Problem of Moments](https://doi.org/10.1137/s1052623400366802). SIAM Journal on Optimization 11, 796–817.
- Defined by: [00README](https://plato.asu.edu/ftp/sdp/00README). The instance submitter's own description or model of the problem.
- From its own problem statement:
  - Variable x_(3(t−1)+g) is the output of generating unit g in period t, and the benchmark biggs is a modification of Hock–Schittkowski problem 118.
  - The benchmark has four periods and takes fourth powers of the outputs with the original quadratic cost coefficients.
  - The lower bound of the first output is 0 instead of 8.
  - The demand of 100 in the fifth period becomes x1 + x4 + x7 + x10 ≥ 76.
  - The upper ramp bound from x8 to x11 is 14, as in the benchmark file.
  - The moment relaxation has order 2.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `num_units` | size | 3 | 1–24 | Number of generating units serving the four-period load. Increasing it expands the fleet, its service area and the joint moment basis. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 10,282 variables, and the median solve over 3 seeds takes 87.7 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_units=1` | 474 | 405 |
| 0.5 | `num_units=2` | 3,014 | 2,520 |
| 1 | `num_units=3` | 10,282 | 8,463 |
| 1.5 | `num_units=4` | 25,958 | 21,114 |
| 2 | `num_units=6` | 102,374 | 81,900 |
| 3 | `num_units=9` | 430,938 | 339,549 |
| 4 | `num_units=12` | 1,233,574 | 962,850 |
| 6 | `num_units=18` | 5,626,182 | 4,343,208 |

## Generate instances

```bash
python library/generate.py power-dispatch-moment --seeds 1-10 --out instances/
python library/generate.py power-dispatch-moment --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.dat-s` (SDPA sparse). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by BRISK 1.7.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
