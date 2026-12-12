# Minimum-height table layout

Choose one text wrap per cell $(i,j)$ using $x_{i,j,k}$ to minimize the total table height $\sum_{i\in I}\sum_{t\in T_i} t\,y_{i,t}$. The tallest selected wrap in each row determines its height, and the widest selected wrap in each column determines its width $b_j$. The column widths must fit within the page width $p$, so $\sum_{j\in J} b_j \le p$.

- Entry: `automated-table-layout/93ffcf55a8a2`; class: Location and layout
- Level: Scenario. Instances are built from a simulated application, following its rules. Each cell contains 24 to 40 words drawn at random from its column’s vocabulary. Wrapping those words gives the layout choices: each cell keeps its narrowest wrap, its single-line layout and a random sample balanced across line counts. The page width includes a specified fraction of the extra space needed to move from the narrowest feasible table to the single-line layout, rounded down to whole characters.
- Reference: Bilauca, Healy (2010). [A new model for automated table layout](https://doi.org/10.1145/1860559.1860594). Proceedings of the 10th ACM symposium on Document engineering, 169–176.
- Defined by: [tablelayout.gms : Configuring text layout in table cells to minimize table height](https://www.gams.com/latest/gamslib_ml/libhtml/gamslib_tablelayout.html). A document that states the same problem.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `configurations_per_cell` | difficulty | 4 | 3–7 | Number of distinct available line-breaking rectangles per cell, including its narrow and single-line options. |
| `num_columns` | size | 8 | 1–64 | Number of table columns. |
| `num_rows` | size | 8 | 1–64 | Number of table rows. |
| `page_fraction` | difficulty | 0.26 | 0.12–0.65 | Fraction of the span from the narrowest feasible page to the single-line page made available. Smaller values tighten the shared width budget. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 376 variables, and the median solve over 3 seeds takes 15.89 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_columns=1`, `num_rows=1` | 10 | 11 |
| 0.25 | `num_columns=2`, `num_rows=2` | 31 | 30 |
| 0.5 | `num_columns=4`, `num_rows=4` | 106 | 95 |
| 0.75 | `num_columns=6`, `num_rows=6` | 222 | 193 |
| 1 | `num_columns=8`, `num_rows=8` | 376 | 321 |
| 1.5 | `num_columns=12`, `num_rows=12` | 804 | 673 |
| 2 | `num_columns=16`, `num_rows=16` | 1,392 | 1,153 |
| 3 | `num_columns=24`, `num_rows=24` | 3,048 | 2,497 |
| 4 | `num_columns=32`, `num_rows=32` | 5,344 | 4,353 |
| 6 | `num_columns=48`, `num_rows=48` | 11,856 | 9,601 |
| 8 | `num_columns=64`, `num_rows=64` | 20,928 | 16,897 |
| 12 | `num_columns=96`, `num_rows=96` | 46,752 | 37,633 |
| 16 | `num_columns=128`, `num_rows=128` | 82,816 | 66,561 |
| 24 | `num_columns=192`, `num_rows=192` | 185,664 | 148,993 |
| 32 | `num_columns=256`, `num_rows=256` | 329,472 | 264,193 |

## Generate instances

```bash
python library/generate.py automated-table-layout --seeds 1-10 --out instances/
python library/generate.py automated-table-layout --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'medium': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
