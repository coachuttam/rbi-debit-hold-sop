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
"""

from __future__ import annotations

from src.data import (
    COLUMN_NAMES,
    SECONDS_PER_DAY,
    account_names,
    load_in_multignn_order,
)
from src.evidence_flow import flow_selection
from src.gnn_scores import (
    GnnScores,
    load_gnn_scores,
    second_opinion_text,
)
from src.ground_truth import read_patterns
from src.ollama_generate import chat as ollama_chat

__all__ = [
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
