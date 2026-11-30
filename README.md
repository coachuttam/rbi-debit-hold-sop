# AMLOCK Mule SOP Module

Mule account early warning and RBI debit-hold workflow, built as an add-on concept for Azentio AMLOCK.

> **Status:** prototype on public and synthetic data. Not for production use. No real customer data.

## What it does

It turns a mule alert into a debit hold that a bank can defend to a regulator:

1. **Detects** likely mule accounts early (onboarding, behaviour and graph signals, plus external scores such as MuleHunter.AI).
2. **Explains** every flag in plain words.
3. **Traces** fraud money hop by hop and suggests **how much** to hold per account, instead of freezing whole accounts.
4. **Runs the RBI SOP**: approval, customer notice, 7-day explanation, 7-day decision, police referral, enhanced due diligence, day-31 release.
5. **Drafts** the police referral and STR narrative for the analyst.

Built for the RBI's final directions on suspected money mule accounts, issued 27 Nov 2026 and effective 1 Jul 2027. See [docs/REGULATORY.md](docs/REGULATORY.md).

## Components

| ID | Component | Folder |
| --- | --- | --- |
| A | Detection layer | `src/mule_sop/detection` |
| B | Profile check | `src/mule_sop/profile` |
| C | Fund tracing + hold calculator | `src/mule_sop/tracing` |
| D | SOP workflow engine | `src/mule_sop/workflow` |
| E | Notification generator | `src/mule_sop/reporting` |
| F | Case log and audit | `src/mule_sop/workflow` |
| G | Referral + STR draft | `src/mule_sop/reporting` |
| H | Grievance tracker | `src/mule_sop/workflow` |
| — | Mule lifecycle simulator | `src/mule_sop/simulator` |
| — | Demo app | `src/mule_sop/app` |

## Builds on

- [`aml-pipeline`](https://github.com/coachuttam/aml-pipeline): explainable AML pipeline (V1, V2)
- [`aml-gnn-transfer`](https://github.com/coachuttam/aml-gnn-transfer): GNN transfer learning on IBM AML data

Both are imported as packages, never modified from here.

## Quick start

```bash
git clone https://github.com/coachuttam/amlock-mule-sop.git
cd amlock-mule-sop
uv venv --python 3.12.12 .venv && source .venv/bin/activate   # ADR-011
uv pip install -e ".[dev,pipeline]"
scripts/link_old_repos.sh       # .pth link to ~/aml-pipeline (ADR-001)
scripts/link_libomp.sh          # LightGBM uses sklearn's bundled libomp (ADR-015, macOS)
cp .env.example .env            # edit paths; never commit .env
pytest -q                       # all tests must pass
ruff check . && ruff format .   # lint + format
mypy src                        # type check
python -m mule_sop.simulator.run   # small local run on the capped HI-Small sample
python -m mule_sop.detection.run   # train + evaluate detection (A + B) vs rules baseline
python -m mule_sop.tracing.run     # fund tracing + hold calculator evaluation (C)
python -m mule_sop.workflow.simulate   # 90-day SOP simulation (D, E, F, H)
python -m mule_sop.reporting.str_eval  # referral packages + STR drafts on 20 cases (G; needs local Ollama)
```

`aml-pipeline` is linked, not pip-installed (it has no `pyproject.toml`). `aml-gnn-transfer` is used only from Colab (`notebooks/gnn_mule_scores.ipynb`). GPU work runs on Google Colab. Data lives on Google Drive, not in this repo. See [docs/DATA.md](docs/DATA.md).

## Documentation

| File | Purpose |
| --- | --- |
| [docs/PRD.md](docs/PRD.md) | Product requirements |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data flow, interfaces |
| [docs/DESIGN.md](docs/DESIGN.md) | Algorithms, workflow state machine, UI screens |
| [docs/REGULATORY.md](docs/REGULATORY.md) | RBI directions mapped to features |
| [docs/DATA.md](docs/DATA.md) | Datasets, simulator, data rules |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture decision log |
| [SECURITY.md](SECURITY.md) | Security and privacy rules |
| [AGENTS.md](AGENTS.md) | Rules for AI coding agents |

## License

All rights reserved. Viewing and evaluation only. See [LICENSE](LICENSE).

## Author

Uttam Kumar, Data Scientist, Bengaluru. [LinkedIn](https://linkedin.com/in/uttamkumar-datascientist) · [GitHub](https://github.com/coachuttam)
