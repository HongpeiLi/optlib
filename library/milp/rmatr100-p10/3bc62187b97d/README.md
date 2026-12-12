# Median facility location with a square cost matrix

There are as many candidate sites in $I$ as clients in $J$, and each site can serve any number of clients. Each client $j$ pays its rank cost $d_{j,k}=k$ when served by its $k$th choice $a_{j,k}$. Choose exactly $L$ sites to close so that the total cost of serving each client from its cheapest open site is as low as possible.

- Entry: `rmatr100-p10/3bc62187b97d`
- Level: Synthetic. Instances are drawn from a random model or a mathematical construction. Each client’s site ranking starts from a common order with cyclically shifted site labels. Random shuffles preserve a different set of cheapest sites for each client at every prefix length short of the full list, and the site at rank k costs k units to serve that client.
- MIPLIB instance: [rmatr100-p10](https://miplib.zib.de/instance_details_rmatr100-p10.html)
- Defined by: Goldengorin and Krushinsky (2011), [Complexity evaluation of benchmark instances for the p-median problem](https://publications.hse.ru/pubs/share/folder/7a7e475rya/57287136.pdf). The publication MIPLIB cites for this instance.

## Parameters

| Parameter | Role | Default | Range | Description |
| --- | --- | --- | --- | --- |
| `n` | size | 72 | 10–800 | Number of candidate sites and, independently of the openings, the equal number of clients. |
| `open_percent` | difficulty | 16 | 1–40 | Opening budget as a percentage of sites. Set p=ceil(n·open_percent/100). |

The defaults are the smallest measured setting that the solver, on one thread, does not solve within 10 s: 4,320 variables, and the median solve over 3 seeds takes 15.78 s.

## Scale

`--scale FACTOR` multiplies the default of every size parameter by FACTOR, up to 1024; the result is rounded, kept at or above the parameter's minimum, and may exceed its declared maximum. Other parameters keep their defaults. Model sizes within the declared ranges, as medians over 2 seeds:

| Factor | Settings | Variables | Constraints |
| --- | --- | --- | --- |
| 0.125 | `n=10` | 80 | 71 |
| 0.25 | `n=18` | 270 | 253 |
| 0.5 | `n=36` | 1,080 | 1,045 |
| 0.75 | `n=54` | 2,430 | 2,377 |
| 1 | `n=72` | 4,320 | 4,249 |
| 1.5 | `n=108` | 9,720 | 9,613 |
| 2 | `n=144` | 17,280 | 17,137 |
| 3 | `n=216` | 39,096 | 38,881 |
| 4 | `n=288` | 69,408 | 69,121 |
| 6 | `n=432` | 156,384 | 155,953 |
| 8 | `n=576` | 278,208 | 277,633 |
| 12 | `n=864` | 626,400 | 625,537 |

## Generate instances

```bash
python library/generate.py rmatr100-p10 --seeds 1-10 --out instances/
python library/generate.py rmatr100-p10 --scale 4 --seeds 1-10 --out instances/
```

Each seed writes `data.json` (the instance data) and `model.mps`. `--set name=value` sets a parameter within its range. In a downloaded folder, run `python generate.py` with the same options.

## Validation

- Verified by SCIP 10.0.2.
- Instance tiers {'hard': 2}, crosscheck agree, structural fidelity 0.9922.

## Provenance

- Written by gpt-6.2-astra with the OPTLIB workflow 0.1.0.
- Added 2026-12-12.
