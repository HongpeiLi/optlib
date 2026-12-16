# Sum-of-squares lower bound for a polynomial

Choose nonnegative scalars $u$ and $v$ to maximize the lower bound $u-v$ on the polynomial’s global minimum. A positive semidefinite Gram matrix with entries $Q_{\beta,\delta}$ must represent the polynomial minus $u-v$ as a sum of squares over the monomial basis indexed by $B$, matching every coefficient exactly.

- Entry: `sos-polynomial-lower-bound/e68dc9717988`; class: Mathematical problem classes
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. The neu2 benchmark sums the squared differences between the first five power sums and their values when all five variables equal two. Synthetic polynomials use the number of variables to set the degree, give each leading pure power coefficient one, and draw lower-degree coefficients independently from a uniform integer range before rescaling them by degree.
- Reference: Papachristodoulou, Anderson, Valmorbida, Prajna, Seiler, Parrilo, Peet, Jagt (2021). [SOSTOOLS Sum of Squares Optimization Toolbox for MATLAB User’s guide Version 4.00](https://arxiv.org/pdf/1310.4716).
- Defined by: Papachristodoulou et al. (2021), [SOSTOOLS Sum of Squares Optimization Toolbox for MATLAB User’s guide Version 4.00](https://arxiv.org/pdf/1310.4716). A definition of the problem class the instance belongs to.
- From its own problem statement:
  - The monomial basis holds every monomial whose total degree is at most half the polynomial's degree and whose degree in each variable is at most half the polynomial's degree in that variable.
  - The free scalar of the bound is written as the difference of two nonnegative scalars.
  - The benchmark polynomial neu2 is the sum over k = 1, …, 5 of (b_k − Σ_i x_i^k)² in five variables, with b = (10, 20, 40, 80, 160). Its relaxation has 252 basis monomials and 3,003 equality constraints, and its minimum is 0 at x = (2, 2, 2, 2, 2).

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `coefficient_radius` | data | 2 | 1–4 | Positive integer K defining the inclusive uniform sampling interval [−K,K] before coordinate scaling. |
| `num_variables` | size | 17 | 1–40 | Number of real indeterminates in a generated polynomial. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 14,708 variables, and the median solve over 3 seeds takes 12.48 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_variables=2` | 233 | 66 |
| 0.25 | `num_variables=4` | 8,003 | 1,001 |
| 0.5 | `num_variables=8` | 122,762 | 12,870 |
| 0.75 | `num_variables=13` | 157,082 | 27,132 |
| 1 | `num_variables=17` | 14,708 | 5,985 |
| 1.5 | `num_variables=26` | 71,633 | 27,405 |
| 2 | `num_variables=34` | 198,767 | 73,815 |
| 3 | `num_variables=51` | 950,133 | 341,055 |

## Generate instances

```bash
python library/generate.py sos-polynomial-lower-bound --seeds 1-10 --out instances/
python library/generate.py sos-polynomial-lower-bound --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.dat-s` (SDPA sparse). `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by BRISK 1.7.
- Instance tiers {'easy': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
