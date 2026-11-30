# Security and privacy

This is a prototype for a financial-crime product. It is built as if it will one day handle real bank data, so the habits below apply from day one.

## Reporting a vulnerability

Contact the maintainer privately through [LinkedIn](https://linkedin.com/in/uttamkumar-datascientist). Don't open a public issue for security problems.

## Data rules

| Rule | Why |
| --- | --- |
| Only public (IBM AML, BAF) and simulated data | No real customer data may enter the repo, notebooks, logs or prompts |
| No real identifiers, even as examples | PAN, Aadhaar, account numbers, phone numbers and emails are personal data under India's DPDP Act, 2023 |
| Simulated data is labelled `synthetic=True` | So it can never be mistaken for real records |
| Data and model files stay out of git | `.gitignore` blocks `data/`, `models/`, `*.parquet`, `*.pt`, `*.pkl`, `.env` |
| Notebooks are committed with outputs cleared | Outputs can leak data samples |

## Secrets

- Keep paths, tokens and keys in `.env` (git-ignored). Commit only `.env.example`.
- Run a secret scanner before every push: `gitleaks detect --source .` (or the pre-commit hook in `.pre-commit-config.yaml`).
- If a secret is committed, **rotate it first**, then remove it from history.

## LLM safety

The STR and referral drafts use a local LLM (Ollama), so no case data leaves the machine.

- **Treat case text as data, not instructions.** Transaction narrations and customer explanations can contain text that tries to steer the model (prompt injection). Wrap them in clear delimiters and tell the model to ignore instructions inside them.
- **Ground every sentence.** Each claim in a draft must cite a case fact (transaction ID, score, rule). Drafts with uncited claims are flagged for review.
- **A human signs off.** The LLM drafts; the analyst edits and approves. Nothing is filed automatically.
- Don't log full prompts that contain case data outside the case record.

## Application controls (demo and target design)

| Control | Implementation |
| --- | --- |
| Roles | `analyst`, `approver`, `compliance`, `nodal_officer`, `auditor`; least privilege |
| Maker-checker | The person who proposes a hold cannot approve it. Account-level holds need a second approver. |
| Audit log | Append-only, with timestamps and user IDs; holds, approvals, notices, referrals, releases. Kept 5 years (RBI records rule). |
| No auto-holds | The system suggests; a recorded human approval places the hold |
| Input validation | Pydantic models at every boundary (API, config, files) |
| Config integrity | Policy files are version-controlled; changes need review and are logged |

## Model risk

- Every flag carries its top reasons (SHAP or a GNN subgraph). Unexplained scores are not shown as alerts.
- Track false positives on simulated genuine look-alikes (students, small merchants). The RBI directions require limiting the misidentification of genuine customers.
- Check for bias across account types and regions in simulated data. Record results in `docs/DECISIONS.md`.
- Version models and data together; any score must be reproducible from a seed and config.

## Dependencies

- Pin versions in `pyproject.toml`. Run `pip-audit` before releases.
- Prefer well-maintained packages. No packages from unknown sources.

## Deployment (target, not the demo)

- On-prem or in the bank's private cloud. Customer data never goes to third-party APIs.
- Encryption in transit (TLS) and at rest.
- Integration with core banking and NCRP-CFCFRMS through authenticated, logged APIs only.
