# CLAUDE.md

Follow [AGENTS.md](AGENTS.md). It holds all project rules.

Key reminders:
- `../aml-pipeline` and `../aml-gnn-transfer` are read-only.
- No real customer data, no secrets, no push without the user's OK.
- Regulatory values come from `configs/policy/`, citing `docs/REGULATORY.md`.
- Keep reads and diffs small; the token budget is limited.
