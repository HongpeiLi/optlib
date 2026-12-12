# Uncapacitated single-allocation hub median

Open exactly $p$ hubs among the nodes in $N$ and assign each node $i$ to one open hub $k$ for all its traffic through the assignment variable $x_{i,k}$. Hubs have unlimited capacity. Minimize the total cost of collecting traffic at its origin, transferring it between hubs at the discounted rate $\gamma$, and delivering it to its destination.

- Entry: `hub-location-description/635d5c83cc3f`; class: Location and layout
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Every node is a candidate hub, and transport costs use straight-line distances between nodes clustered around randomly placed town centres. Traffic totals come from randomly sized groups whose destinations favour nearby, more active nodes, with passenger groups counted in both directions.
- Reference: Benaini, Berrajaa, Boukachour, Oudani (2017). [Solving the Uncapacitated Single Allocation p-Hub Median Problem on GPU](https://arxiv.org/pdf/1704.06258).
- Defined by: Benaini et al. (2017), [Solving the Uncapacitated Single Allocation p-Hub Median Problem on GPU](https://arxiv.org/pdf/1704.06258). A definition of the problem class the instance belongs to.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `hub_fraction` | difficulty | 0.35 | 0.05–1.0 | Share of candidate sites to open, with p=ceil(n times hub_fraction). |
| `num_nodes` | size | 14 | 4–200 | Number of districts or cities. The range includes the documented 200-node AP instance. |
| `passenger_network` | data | True | fixed | False generates postal districts with AP rates. True generates passenger cities with CAB rate conventions. |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 406 variables, and the median solve over 3 seeds takes 49.13 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `num_nodes=4` | 36 | 65 |
| 0.5 | `num_nodes=7` | 105 | 197 |
| 0.75 | `num_nodes=10` | 210 | 401 |
| 1 | `num_nodes=14` | 406 | 785 |
| 1.5 | `num_nodes=21` | 903 | 1,765 |
| 2 | `num_nodes=28` | 1,596 | 3,137 |
| 3 | `num_nodes=42` | 3,570 | 7,057 |
| 4 | `num_nodes=56` | 6,328 | 12,545 |
| 6 | `num_nodes=84` | 14,196 | 28,225 |
| 8 | `num_nodes=112` | 25,200 | 50,177 |
| 12 | `num_nodes=168` | 56,616 | 112,897 |
| 16 | `num_nodes=224` | 100,576 | 200,705 |
| 24 | `num_nodes=336` | 226,128 | 451,585 |

## Generate instances

```bash
python library/generate.py hub-location-description --seeds 1-10 --out instances/
python library/generate.py hub-location-description --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity None.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
