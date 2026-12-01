# ruff: noqa: E402
"""The only module allowed to import aml-pipeline's `src.*` (ADR-001).

aml-pipeline (~/aml-pipeline, read-only) is put on the path by
`scripts/link_old_repos.sh`. Everything else in mule_sop imports from here, so a
change in that repo breaks one file only. `src.llm_client` (OpenAI) is never
imported: case data stays local (ADR-004).

Reused (aml-pipeline paths):
- src/data.py            IBM AML CSV loader in Multi-GNN row order, `max_rows` cap
- src/ollama_generate.py `chat`: one non-streamed answer from a local Ollama
- src/evidence_flow.py   `flow_selection`: onward/backward money-flow rows (evidence subgraph)
- src/gnn_scores.py      `GnnScores`, `load_gnn_scores`, `second_opinion_text`
- src/ground_truth.py    `read_patterns`: IBM laundering-pattern file -> transaction keys
- src/features_base.py   `build_features`, `add_account_codes`: velocity, degree, in/out
- src/features_extra.py  `build_extra_features`: per-txn new-partner counts
- src/typology_rules.py  `RuleSettings`, `is_hub`, `payers`, `payees`: hub / fan-in rule
- src/fact_check.py      `check_note`: facts in a note must be in its evidence (STR draft)
- src/model.py           `train_detector`: LightGBM transaction detector (Phase E recipe)
- src/reasons.py         `reason_text`, `strength_label`: SHAP reason -> plain sentence
"""

from __future__ import annotations

import sys

# aml-pipeline is read-only (CLAUDE.md): importing it must not write .pyc files into its tree.
# Set before the first `src` import and left on, because some `src` modules import others
# lazily later (ADR-048 D).
sys.dont_write_bytecode = True  # the `src` imports below must follow this line

from src.data import (
    COLUMN_NAMES,
    SECONDS_PER_DAY,
    DaySplit,
    account_names,
    load_in_multignn_order,
)
from src.evidence_flow import flow_selection
from src.fact_check import check_note
from src.features_base import add_account_codes, build_features
from src.features_extra import build_extra_features
from src.gnn_scores import (
    GnnScores,
    load_gnn_scores,
    second_opinion_text,
)
from src.ground_truth import read_patterns
from src.model import train_detector
from src.ollama_generate import chat as ollama_chat
from src.reasons import reason_text, strength_label
from src.typology_rules import RuleSettings, is_hub, payees, payers

__all__ = [
    "check_note",
    "DaySplit",
    "train_detector",
    "RuleSettings",
    "add_account_codes",
    "build_extra_features",
    "build_features",
    "is_hub",
    "payees",
    "payers",
    "reason_text",
    "strength_label",
    "COLUMN_NAMES",
    "SECONDS_PER_DAY",
    "GnnScores",
    "account_names",
    "flow_selection",
    "load_gnn_scores",
    "load_in_multignn_order",
    "ollama_chat",
    "read_patterns",
    "second_opinion_text",
]
