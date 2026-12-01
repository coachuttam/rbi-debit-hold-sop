# Confirmatory GNN test, IBM track (ADR-044, pre-registered plan c618d20)

Fresh seeds 67-89 (23 seeds; 42-66 not used). Rows: test rows on 2022-09-10, 2022-09-11, mules subsampled to 0.2% of active rows; mules per seed 11.826 ± 1.466 (272 (seed, mule) units, 237 distinct mule accounts; 72 of them also mules in seeds 44-66).

Baseline: fused without GNN. (c): mean of fused and GNN max percentile ranks per date (equal weights, no tuning). Behaviour = context only.

## Recall, mean ± sd over seeds

| Budget | fused_no_gnn | c_fused_rank_gnn | behaviour |
| --- | --- | --- | --- |
| 0.1% | 0.056 ± 0.069 | 0.050 ± 0.059 | 0.035 ± 0.048 |
| 0.5% | 0.156 ± 0.133 | 0.188 ± 0.124 | 0.123 ± 0.096 |
| 1.0% | 0.307 ± 0.144 | 0.284 ± 0.125 | 0.206 ± 0.143 |

## Precision, mean ± sd over seeds (context: normal accounts overlap across seeds,
so the false-positive side is correlated, not independent evidence)

| Budget | fused_no_gnn | c_fused_rank_gnn | behaviour |
| --- | --- | --- | --- |
| 0.1% | 0.075 ± 0.092 | 0.073 ± 0.087 | 0.046 ± 0.062 |
| 0.5% | 0.051 ± 0.044 | 0.058 ± 0.038 | 0.037 ± 0.028 |
| 1.0% | 0.051 ± 0.026 | 0.042 ± 0.019 | 0.031 ± 0.022 |

## Pre-registered claim: pooled recall gain at 0.5%, (c) - fused without GNN

Bootstrap: 10,000 draws of mule accounts (clustered by account), seed 0; 95% percentile interval. One comparison.

| Arm | Pooled recall | Gain | 95% CI | Claim |
| --- | --- | --- | --- | --- |
| fused_no_gnn | 0.162 | - | - | baseline |
| c_fused_rank_gnn | 0.191 | +0.029 | [-0.025, +0.084] | no claim (CI includes 0) |

Context (no claim): behaviour alone, pooled recall 0.129.
