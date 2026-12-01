"""aml-pipeline's Streamlit pieces for the demo app (ADR-001, ADR-047).

Kept apart from `_compat.pipeline`, which imports LightGBM/SHAP and would slow app start.
Reused (aml-pipeline paths, read-only):
- src/ui_components.py `kpi_card`, `badge`, `show_table`
(The money-flow graph is the app's own `app/graph.py`: it needs per-account colours and
amount labels that aml-pipeline's `ui_graph` does not draw.)
"""

from __future__ import annotations

from src.ui_components import badge, kpi_card, show_table

__all__ = ["badge", "kpi_card", "show_table"]
