# Data

## Rules

- Only public datasets and simulated data. **No real customer data, ever.**
- Data lives on Google Drive (used from Colab), never in git.
- Every simulated record has `synthetic=True`.
- Small samples (under 200k transactions, ADR-016) may sit locally in `data/` (git-ignored) for tests on the laptop.

## Datasets

| Dataset | Use | Source | License |
| --- | --- | --- | --- |
| IBM Transactions for AML (HI-Small, LI-Small) | Transaction graph, laundering labels; base for the simulator | Kaggle (IBM synthetic AML data) | Check the dataset page before use; record it here |
| Bank Account Fraud (BAF) suite, Base variant | Onboarding (account-opening) fraud features | https://github.com/feedzai/bank-account-fraud (download via Kaggle) | Check the repo/Kaggle page before use; record it here |
| Simulator output | Mule lifecycle, rings, look-alikes, police requests | This repo | Same as repo |

## Layout on Google Drive

```
MyDrive/aml-gnn-transfer/              Project 4's folder (read only from this repo)
  data/Small_HI/HI-Small_Trans.csv     raw IBM HI-Small (EdgeID = row)
  data/Small_HI/formatted_transactions.csv   Multi-GNN's edge file
  data/multignn_runs/pna_source_f1.0_s0/     run folder (data_config.json)
  phaseD/models/pna_source_f1.0_s0/checkpoint_True.tar   PNA source model
  graph_cache/                         Project 4's prepared graphs
MyDrive/aml_gnn_scores/                GNN scorer scripts
  gnn_export_hi_small.py               copy of notebooks/vendor/ (ADR-044)
  gnn_export.py, gnn_scores.parquet    older export, kept as is
MyDrive/rbi-debit-hold-sop/outputs/
  gnn/edge_scores.parquet              stock export (model check only)
  gnn/edge_scores_asof.parquet         test-period scores per score date (ADR-044)
  gnn/account_scores_asof.parquet      account scores per score date (ADR-044)
  sim/accounts.parquet
  sim/transactions.parquet
  sim/labels.parquet               mule | genuine_lookalike | normal
  sim/police_requests.parquet
  features/  models/  eval/
BAF Base file                          planned, not downloaded yet; path TBD
```

Paths come from `.env` (see `.env.example`).

## Storage tips

- Parquet with zstd compression; downcast dtypes (float32, int32, category).
- Use HI-Small/LI-Small only. Keep one best model checkpoint.
- Save features, not every graph snapshot.

## Labels

| Label | Meaning |
| --- | --- |
| `mule` | Injected mule lifecycle or IBM laundering account used as a mule |
| `genuine_lookalike` | Student, small merchant, salary account with mule-like surface patterns |
| `normal` | Everything else |

Evaluation must report results on `genuine_lookalike` separately (false-positive risk).
