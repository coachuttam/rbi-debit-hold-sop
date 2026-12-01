"""aml-pipeline's Streamlit pieces for the demo app (ADR-001, ADR-047).

Kept apart from `_compat.pipeline`, which imports LightGBM/SHAP and would slow app start.
Reused (aml-pipeline paths, read-only):
- src/ui_components.py `kpi_card`, `badge`, `show_table`
- src/ui_graph.py      `Edge`, `build_figure`, `CITATIONS`: plotly money-flow graph
"""

from __future__ import annotations

from src.ui_components import badge, kpi_card, show_table
from src.ui_graph import CITATIONS, Edge, build_figure

__all__ = ["CITATIONS", "Edge", "badge", "build_figure", "kpi_card", "show_table"]
