# Detection evaluation (laptop sample, synthetic data)

Seeds [42, 43, 44, 45, 46]; cells are mean ± sd over seeds; test split only (later dates, test groups), test mules subsampled to ~0.2% of active rows.

## Caveats

- Synthetic data only; one 10-day window (HI-Small span); results show the method, not field performance.
- Tracks are separate on purpose: on a mixed background the model inputs told simulated from IBM accounts with AUC 0.996 (ADR-031), so mixed results were not trusted.
- Test mules are subsampled to ~0.2% of active rows (below the 0.5% budget), so the budget is not filled by mules alone; real prevalence is lower still.
- Synthetic mules follow the simulator's own assumptions (quiet period, fan-in, drain); the construction probe shows how much planted timing alone gives.
- The transaction detector uses a time-only split: some test accounts also transacted in its training period (overlap reported), but their scores use only later transactions.
- GNN off in fusion (ADR-023); onboarding (BAF) off; no external score.
- Simulated-track recall is unstable across seeds: training sees only ~70-170 mule accounts, and seed 43 (69) drops behaviour recall to 30% and fused to 11% while the other seeds reach 100%. Read the spread, not the mean.
- Planted timing alone separates simulated mules (construction probe AUC 0.97, mostly days to first big credit), so simulated-track recall largely measures recovery of the simulator's quiet-period assumption.
- In the simulated track the transaction detector learns simulated laundering transactions; fused look-alike false positives (5.2% at 0.5%) are above rules (1.1%).
- IBM track: precision is low (about 6% fused at 0.5%) at 0.2% prevalence; IBM laundering typologies are not a mule lifecycle.
- Detection is frozen after this run (ADR-034); no tuning on these test numbers.

## All-simulated track

### Headline: median days from first credit to flag (0.5%)

| | rules | behaviour | fused |
|---|---|---|---|
| all mules flagged | 1.77 ± 0.538 | 2.14 ± 0.555 | 2.35 ± 0.278 |
| fast | 1.17 ± 0.287 | 0.894 ± 0.168 | 0.673 ± 0.357 |
| slow_drain (held out) | 3.26 ± 0.611 | 3.14 ± 0.629 | 3.56 ± 0.466 |
| IBM laundering | - | - | - |
| recall (all mules) | 57.1 ± 6.89% | 85.9 ± 31.5% | 82.2 ± 39.8% |
| precision (flagged accounts that are mules) | 14.5 ± 1.61% | 21.6 ± 8.26% | 25.7 ± 13.2% |

### Flags and absolute counts (0.5%)

| | rules | behaviour | fused |
|---|---|---|---|
| flags per day | 37.5 ± 0.306 | 37.5 ± 0.306 | 37.5 ± 0.306 |
| active accounts per day | 7,403 ± 55.7 | 7,403 ± 55.7 | 7,403 ± 55.7 |
| active mule accounts per day (after subsampling) | 14.9 ± 0.945 | 14.9 ± 0.945 | 14.9 ± 0.945 |
| mule share of active rows | 0.201 ± 0.0122% | 0.201 ± 0.0122% | 0.201 ± 0.0122% |
| flagged accounts (distinct) | 101 ± 4.69 | 103 ± 7.46 | 82.2 ± 13.5 |
| flagged synthetic_fast (of 10.8 ± 2.17) | 6.8 ± 1.1 | 8.8 ± 2.95 | 8.2 ± 4.21 |
| flagged synthetic_slow_drain (of 14.8 ± 1.1) | 7.8 ± 1.3 | 13 ± 5.05 | 12.6 ± 5.94 |
| flagged lookalike (of 147 ± 6.95) | 1.6 ± 1.14 | 6.6 ± 5.03 | 7.6 ± 10.9 |
| flagged normal_synthetic (of 13,719 ± 87.7) | 84.8 ± 5.12 | 74.4 ± 12.5 | 53.8 ± 25 |

### By budget

| | rules @0.1% | rules @0.5% | rules @1.0% | behaviour @0.1% | behaviour @0.5% | behaviour @1.0% | fused @0.1% | fused @0.5% | fused @1.0% |
|---|---|---|---|---|---|---|---|---|---|
| recall, all mules | 33.9 ± 9% | 57.1 ± 6.89% | 57.1 ± 6.89% | 56 ± 23.3% | 85.9 ± 31.5% | 90.4 ± 21.5% | 60.1 ± 28% | 82.2 ± 39.8% | 82.2 ± 39.8% |
| recall, fast | 46.3 ± 11.4% | 64 ± 11.2% | 64 ± 11.2% | 61.8 ± 34.9% | 85.7 ± 31.9% | 88.6 ± 25.6% | 70.8 ± 36.6% | 81.4 ± 41.5% | 81.4 ± 41.5% |
| recall, slow_drain (held out) | 25.1 ± 10.2% | 52.6 ± 6.95% | 52.6 ± 6.95% | 53.3 ± 13.1% | 86.2 ± 31% | 92.3 ± 17.2% | 53 ± 23.9% | 83.1 ± 37.8% | 83.1 ± 37.8% |
| recall, IBM laundering | - | - | - | - | - | - | - | - | - |
| precision | 29.2 ± 7.65% | 14.5 ± 1.61% | 7.52 ± 0.905% | 83.1 ± 34.8% | 21.6 ± 8.26% | 10.7 ± 2.89% | 81.7 ± 37.8% | 25.7 ± 13.2% | 10.9 ± 5.45% |
| FP rate, look-alikes | 0.547 ± 0.75% | 1.07 ± 0.74% | 1.2 ± 0.846% | 0.426 ± 0.952% | 4.48 ± 3.45% | 8.39 ± 4.19% | 0 ± 0% | 5.21 ± 7.6% | 8.32 ± 11.6% |
| FP rate, normal | 0.147 ± 0.0252% | 0.618 ± 0.0344% | 1.3 ± 0.0582% | 0.0189 ± 0.0382% | 0.542 ± 0.0888% | 1.34 ± 0.168% | 0.0276 ± 0.0577% | 0.392 ± 0.181% | 1.13 ± 0.32% |

### Look-alike false-positive rate by occupation and age (0.5%)

| | rules | behaviour | fused |
|---|---|---|---|
| new | 1.23 ± 1.77% | 7.93 ± 8.82% | 9.41 ± 12.6% |
| old | 1.03 ± 1.04% | 2.74 ± 3.52% | 3.23 ± 6.09% |
| salaried | 0 ± 0% | 2.24 ± 3.16% | 0.444 ± 0.994% |
| self_employed | 3.03 ± 2.15% | 8.27 ± 11.1% | 12.1 ± 21.8% |
| student | 0 ± 0% | 3.6 ± 4.1% | 2.8 ± 6.26% |

### Leakage probes

- construction probe (mule from account age / days to first credit only, planted by the simulator): AUC 0.971 ± 0.00397; top (seed 42): [('days_to_first_big_credit', 0.797), ('days_to_first_credit', 0.13), ('account_age_days', 0.072)]
- provenance probe (simulated vs IBM): not applicable, every account is simulated
- detector account overlap: test accounts with transactions in the detector's training period 79.1 ± 0.251%; test mules 37.7 ± 1.56% (their account scores still use only post-cutoff transactions)

### Example fused scores and reasons (seed 42)

- **mule** (slow_drain), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 1.00
  - 632,429 received in the last 7 days (raises the score by 7.6).
  - The first big credit came 12.5 days after opening (raises the score by 6.5).
- **mule** (slow_drain), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 1.00
  - 309,522 received in the last 7 days (raises the score by 9.3).
  - 102,610 received in the last 3 days (raises the score by 5.5).
- **mule** (slow_drain), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 1.00
  - 436,932 received in the last 7 days (raises the score by 9.3).
  - The first big credit came 12.0 days after opening (raises the score by 7.2).
- **genuine_lookalike** (self_employed), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.54
  - 144,024 received in the first 14 days after opening (raises the score by 1.8).
  - 122,847 received in the last 7 days (raises the score by 1.6).
- **genuine_lookalike** (self_employed), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.42
  - 126,128 received in the first 14 days after opening (raises the score by 1.8).
  - 126,128 received in the last 7 days (raises the score by 1.4).
- **genuine_lookalike** (self_employed), score 0.99:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.42
  - 104,970 received in the first 14 days after opening (raises the score by 1.8).
  - The account has been paid by 66 different accounts so far (raises the score by 1.2).

### Run details per seed

- seed 42: rows 127465; train rows 45394; train mule accounts 94; test mule accounts (all / kept) 258 / 24; features 93; detector rows 50282; detector laundering rows 2194; test accounts in detector training txns 0.79; test mules in detector training txns 0.357; fusion coef {'behaviour': 1.32, 'profile': -0.2, 'transaction_max': 3.36, 'transaction_mean': -2.79}; seconds 39
- seed 43: rows 126860; train rows 44910; train mule accounts 69; test mule accounts (all / kept) 252 / 27; features 93; detector rows 49871; detector laundering rows 2146; test accounts in detector training txns 0.787; test mules in detector training txns 0.393; fusion coef {'behaviour': -0.22, 'profile': 11.63, 'transaction_max': 2.62, 'transaction_mean': 2.73}; seconds 39
- seed 44: rows 126587; train rows 44568; train mule accounts 130; test mule accounts (all / kept) 194 / 27; features 93; detector rows 49532; detector laundering rows 2023; test accounts in detector training txns 0.794; test mules in detector training txns 0.366; fusion coef {'behaviour': 0.79, 'profile': 5.72, 'transaction_max': 1.37, 'transaction_mean': 1.35}; seconds 40
- seed 45: rows 125427; train rows 44838; train mule accounts 169; test mule accounts (all / kept) 170 / 25; features 93; detector rows 49557; detector laundering rows 1946; test accounts in detector training txns 0.791; test mules in detector training txns 0.376; fusion coef {'behaviour': 1.77, 'profile': 0.77, 'transaction_max': 0.28, 'transaction_mean': 0.06}; seconds 42
- seed 46: rows 125931; train rows 44750; train mule accounts 84; test mule accounts (all / kept) 261 / 25; features 93; detector rows 49288; detector laundering rows 1941; test accounts in detector training txns 0.791; test mules in detector training txns 0.391; fusion coef {'behaviour': 1.61, 'profile': 4.0, 'transaction_max': 1.82, 'transaction_mean': 0.94}; seconds 38

## IBM-only track

### Headline: median days from first credit to flag (0.5%)

| | rules | behaviour | fused |
|---|---|---|---|
| all mules flagged | 7.65 ± 1.38 | 7.24 ± 1.83 | 7.26 ± 0.977 |
| fast | - | - | - |
| slow_drain (held out) | - | - | - |
| IBM laundering | 7.65 ± 1.38 | 7.24 ± 1.83 | 7.26 ± 0.977 |
| recall (all mules) | 5.82 ± 6.01% | 23.3 ± 15.7% | 22.1 ± 11.5% |
| precision (flagged accounts that are mules) | 1.31 ± 1.37% | 4.47 ± 3.07% | 5.99 ± 3.53% |

### Flags and absolute counts (0.5%)

| | rules | behaviour | fused |
|---|---|---|---|
| flags per day | 24.4 ± 0.694 | 24.4 ± 0.694 | 24.4 ± 0.694 |
| active accounts per day | 4,812 ± 111 | 4,812 ± 111 | 4,812 ± 111 |
| active mule accounts per day (after subsampling) | 9.8 ± 0.798 | 9.8 ± 0.798 | 9.8 ± 0.798 |
| mule share of active rows | 0.204 ± 0.0155% | 0.204 ± 0.0155% | 0.204 ± 0.0155% |
| flagged accounts (distinct) | 61.8 ± 1.48 | 72 ± 8.12 | 51.4 ± 6.58 |
| flagged ibm_mule (of 13.6 ± 0.548) | 0.8 ± 0.837 | 3.2 ± 2.17 | 3 ± 1.58 |
| flagged normal_ibm (of 7,949 ± 264) | 61 ± 2.12 | 68.8 ± 8.17 | 48.4 ± 7.13 |

### By budget

| | rules @0.1% | rules @0.5% | rules @1.0% | behaviour @0.1% | behaviour @0.5% | behaviour @1.0% | fused @0.1% | fused @0.5% | fused @1.0% |
|---|---|---|---|---|---|---|---|---|---|
| recall, all mules | 2.97 ± 4.07% | 5.82 ± 6.01% | 11.5 ± 10.8% | 4.4 ± 6.45% | 23.3 ± 15.7% | 33.7 ± 12.3% | 8.9 ± 6.22% | 22.1 ± 11.5% | 35.4 ± 13.6% |
| recall, fast | - | - | - | - | - | - | - | - | - |
| recall, slow_drain (held out) | - | - | - | - | - | - | - | - | - |
| recall, IBM laundering | 2.97 ± 4.07% | 5.82 ± 6.01% | 11.5 ± 10.8% | 4.4 ± 6.45% | 23.3 ± 15.7% | 33.7 ± 12.3% | 8.9 ± 6.22% | 22.1 ± 11.5% | 35.4 ± 13.6% |
| precision | 2.71 ± 3.77% | 1.31 ± 1.37% | 1.51 ± 1.43% | 3.41 ± 4.67% | 4.47 ± 3.07% | 3.48 ± 1.45% | 8.44 ± 6.4% | 5.99 ± 3.53% | 4.83 ± 2.04% |
| FP rate, look-alikes | - | - | - | - | - | - | - | - | - |
| FP rate, normal | 0.178 ± 0.0187% | 0.768 ± 0.0238% | 1.32 ± 0.0276% | 0.21 ± 0.0454% | 0.864 ± 0.0784% | 1.63 ± 0.122% | 0.166 ± 0.0258% | 0.608 ± 0.0832% | 1.21 ± 0.0759% |

### Look-alike false-positive rate by occupation and age (0.5%)

| | rules | behaviour | fused |
|---|---|---|---|
| new | - | - | - |
| old | - | - | - |

### Leakage probes

- construction probe (mule from account age / days to first credit only, planted by the simulator): AUC 0.703 ± 0.0164; top (seed 42): [('days_to_first_big_credit', 0.505), ('days_to_first_credit', 0.343), ('account_age_days', 0.152)]
- detector account overlap: test accounts with transactions in the detector's training period 78.4 ± 1.73%; test mules 80.9 ± 4.24% (their account scores still use only post-cutoff transactions)

### Example fused scores and reasons (seed 42)

- **mule** (ibm), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.98
  - 36% of the money received was sent on in the last 7 days (raises the score by 1.3).
  - 15 different senders in the last 7 days (raises the score by 0.7).
- **mule** (ibm), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.78
  - 5770% of the money received was sent on in the last 7 days (raises the score by 0.8).
  - 17 different senders in the last 7 days (raises the score by 0.6).
- **mule** (ibm), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.83
  - 19% of the money received was sent on in the last 7 days (raises the score by 1.1).
  - 10 different senders in the last 7 days (raises the score by 0.6).
- **IBM mule** (ibm), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.98
  - 36% of the money received was sent on in the last 7 days (raises the score by 1.3).
  - 15 different senders in the last 7 days (raises the score by 0.7).
- **IBM mule** (ibm), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.78
  - 5770% of the money received was sent on in the last 7 days (raises the score by 0.8).
  - 17 different senders in the last 7 days (raises the score by 0.6).
- **IBM mule** (ibm), score 1.00:
  - aml-pipeline's transaction model scored this account's riskiest payment in the last 7 days at 0.83
  - 19% of the money received was sent on in the last 7 days (raises the score by 1.1).
  - 10 different senders in the last 7 days (raises the score by 0.6).

### Run details per seed

- seed 42: rows 162606; train rows 29576; train mule accounts 226; test mule accounts (all / kept) 199 / 13; features 93; detector rows 65401; detector laundering rows 498; test accounts in detector training txns 0.796; test mules in detector training txns 0.764; fusion coef {'behaviour': 1.47, 'profile': 0.34, 'transaction_max': 0.38, 'transaction_mean': -0.05}; seconds 23
- seed 43: rows 163510; train rows 30327; train mule accounts 238; test mule accounts (all / kept) 189 / 14; features 93; detector rows 65451; detector laundering rows 392; test accounts in detector training txns 0.755; test mules in detector training txns 0.847; fusion coef {'behaviour': 1.31, 'profile': 0.38, 'transaction_max': 0.38, 'transaction_mean': -0.17}; seconds 23
- seed 44: rows 162522; train rows 29379; train mule accounts 227; test mule accounts (all / kept) 216 / 14; features 93; detector rows 65512; detector laundering rows 495; test accounts in detector training txns 0.795; test mules in detector training txns 0.773; fusion coef {'behaviour': 1.38, 'profile': 0.36, 'transaction_max': 0.22, 'transaction_mean': 0.12}; seconds 24
- seed 45: rows 161812; train rows 29699; train mule accounts 221; test mule accounts (all / kept) 235 / 13; features 93; detector rows 65401; detector laundering rows 444; test accounts in detector training txns 0.793; test mules in detector training txns 0.804; fusion coef {'behaviour': 1.47, 'profile': 0.23, 'transaction_max': 0.35, 'transaction_mean': -0.0}; seconds 23
- seed 46: rows 163626; train rows 29098; train mule accounts 237; test mule accounts (all / kept) 212 / 14; features 93; detector rows 65650; detector laundering rows 403; test accounts in detector training txns 0.781; test mules in detector training txns 0.858; fusion coef {'behaviour': 1.64, 'profile': 0.2, 'transaction_max': 0.31, 'transaction_mean': -0.02}; seconds 23
