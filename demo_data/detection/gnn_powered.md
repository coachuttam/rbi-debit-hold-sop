# Powered GNN evaluation, IBM track (ADR-044, pre-registered plan ad8a3fa)

Held-out test seeds 44-66 (23 seeds; tuning seeds 42-43 only chose w = 0.25). Rows: test rows on 2022-09-10, 2022-09-11, mules subsampled to 0.2% of active rows; mules per seed 12.087 ± 1.443 (278 (seed, mule) units, 234 distinct mule accounts).

Arms: behaviour (baseline); (a) logit(fused) + w·z(logit GNN max); (b) mean of behaviour and GNN percentile ranks per date; fused without GNN = context only.

## Recall, mean ± sd over seeds

| Budget | behaviour | a_fused_gnn | b_rank_average | fused_no_gnn |
| --- | --- | --- | --- | --- |
| 0.1% | 0.027 ± 0.053 | 0.055 ± 0.060 | 0.070 ± 0.074 | 0.045 ± 0.047 |
| 0.5% | 0.143 ± 0.099 | 0.226 ± 0.130 | 0.243 ± 0.117 | 0.226 ± 0.133 |
| 1.0% | 0.221 ± 0.124 | 0.379 ± 0.143 | 0.345 ± 0.112 | 0.337 ± 0.133 |

## Precision, mean ± sd over seeds (context: normal accounts overlap across seeds,
so the false-positive side is correlated, not independent evidence)

| Budget | behaviour | a_fused_gnn | b_rank_average | fused_no_gnn |
| --- | --- | --- | --- | --- |
| 0.1% | 0.036 ± 0.073 | 0.079 ± 0.088 | 0.096 ± 0.104 | 0.065 ± 0.068 |
| 0.5% | 0.042 ± 0.030 | 0.070 ± 0.041 | 0.070 ± 0.036 | 0.071 ± 0.043 |
| 1.0% | 0.034 ± 0.020 | 0.061 ± 0.024 | 0.050 ± 0.018 | 0.055 ± 0.022 |

## Pre-registered claim: pooled recall gain at 0.5% over behaviour

Bootstrap: 10,000 draws of mule accounts (clustered by account), seed 0; 95% percentile interval. Two comparisons, judged separately, no multiplicity correction.

| Arm | Pooled recall | Gain | 95% CI | Claim |
| --- | --- | --- | --- | --- |
| behaviour | 0.144 | - | - | baseline |
| a_fused_gnn | 0.223 | +0.079 | [+0.025, +0.135] | gain |
| b_rank_average | 0.245 | +0.101 | [+0.058, +0.144] | gain |

Context (no claim): fused without GNN, pooled recall 0.223.
