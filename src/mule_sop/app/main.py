"""Offline demo app (ADR-047): `streamlit run src/mule_sop/app/main.py`.

Reads the precomputed bundle (`python -m mule_sop.app.prepare`) and saved reports only.
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[3]
os.chdir(ROOT)  # configs/ and outputs/ are relative to the repo root

from mule_sop.app import views  # noqa: E402

st.set_page_config(page_title="Mule SOP demo · synthetic data", layout="wide")
views.banner()
views.sidebar(views.get_bundle())

source = st.query_params.get("view") == "source"
if source:
    views.source_page(str(st.query_params.get("file", "")))
else:
    st.navigation(
        [
            st.Page(views.demo_page, title="Demo mode", url_path="demo", default=True),
            st.Page(views.queue_page, title="Case queue", url_path="queue"),
            st.Page(views.detail_page, title="Case detail", url_path="detail"),
            st.Page(views.timeline_page, title="Case timeline", url_path="timeline"),
            st.Page(views.police_page, title="Police request", url_path="police"),
            st.Page(views.reports_page, title="Reports", url_path="reports"),
            st.Page(views.complaints_page, title="Complaints (MIS)", url_path="complaints"),
            st.Page(views.policy_page, title="Policy", url_path="policy"),
            st.Page(views.evidence_page, title="Evidence", url_path="evidence"),
        ]
    ).run()
