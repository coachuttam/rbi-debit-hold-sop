# AGENTS.md: rules for AI coding agents

Read this before changing anything. It applies to Claude Code and any other coding agent.

## Hard rules

1. **`../aml-pipeline` and `../aml-gnn-transfer` are read-only.** Import from them. Never edit, move or delete their files. If a change is needed there, stop and tell the user.
2. **No real customer data.** Only public datasets (IBM AML, BAF) and data from our simulator. Never add real names, account numbers, PAN, Aadhaar, phone numbers or emails, even as examples.
3. **No secrets in code or git.** Paths and keys go in `.env` (git-ignored). Use `.env.example` for placeholders.
4. **Don't push** to GitHub until the user confirms. Commit in small, clear steps.
5. **Regulatory values live in config, not code.** Deadlines, thresholds and approval rules come from `configs/policy/*.yaml`. Every value cites its clause in a comment (see `docs/REGULATORY.md`).
6. **Never auto-place a hold.** Code may suggest a hold; placing one always needs a recorded human approval.
7. **Data stays out of the repo.** No `.parquet`, `.csv` over 1 MB, model weights or notebooks with outputs in git.

## Project map

```
src/mule_sop/
  simulator/   mule lifecycle simulator on IBM AML (+ police-request events)
  detection/   A: onboarding, behaviour, GNN and external score fusion
  profile/     B: declared profile vs activity
  tracing/     C: fund tracing + hold calculator
  workflow/    D, F, H: SOP state machine, timers, audit log, grievances
  reporting/   E, G: customer notices, police referral, STR draft (LLM)
  app/         demo UI
configs/       simulator.yaml, policy/india_rbi_2026.yaml, model configs
tests/         pytest, mirrors src/
notebooks/     Colab notebooks (outputs cleared)
docs/          PRD, architecture, design, regulatory, data, decisions
```

## Commands

```bash
uv venv --python 3.12.12 .venv && source .venv/bin/activate   # ADR-011
uv pip install -e ".[dev,pipeline]"
scripts/link_old_repos.sh       # .pth link to ~/aml-pipeline (ADR-001)
scripts/link_libomp.sh          # LightGBM uses sklearn's libomp (ADR-015); rerun after reinstall
pytest -q                      # all tests must pass before commit
ruff check . && ruff format .  # lint + format
mypy src                       # type check
```

## Coding standards

- Python 3.11+, type hints everywhere, docstrings on public functions.
- Small functions, plain names. Prefer pandas/Polars + Parquet.
- Every module has tests. Workflow timers need tests for each deadline edge (day 7, day 31).
- Seed all randomness (`seed` in config). Results must be reproducible.
- Log events, not personal data. Account IDs in logs are synthetic only.
- Must run a small sample on an 8 GB laptop. Full runs go to Colab.

## Working style (token budget is limited)

- Read only the files you need. Don't print large files or datasets.
- Propose a short plan before multi-file changes. Make small diffs.
- When unsure about a regulatory rule, check `docs/REGULATORY.md`. Don't guess. Ask the user.
- After each step, report: what changed, tests run, what's next.

## Definition of done

Code + tests + docs updated (`docs/DECISIONS.md` for any design choice) + `pytest`, `ruff`, `mypy` clean.
