"""aml-pipeline features at account level, through `_compat` (ADR-019).

- velocity, degree, in/out ratio (`features_base`) and new-partner counts
  (`features_extra`): per transaction and past-only; an account takes the values of
  its last transaction before the score date, as sender and as receiver;
- hub / fan-in (`typology_rules`): payers, payees and `is_hub` on the graph of the
  trailing `hub_window_days` before the score date.

Format, currency and cross-bank flags are not used (they reveal synthetic rows).
"""

from __future__ import annotations

import networkx as nx
import numpy as np
import pandas as pd
from pydantic import BaseModel


class ReusedSettings(BaseModel):
    leaky_columns: list[str]  # never used: they reveal simulated rows (ADR-019)
    sender_columns: list[str]
    receiver_columns: list[str]
    hub_window_days: float
    hub_min_payers: int
    hub_min_payees: int


def _pipeline_frame(txns: pd.DataFrame) -> pd.DataFrame:
    """Our transactions in the column layout aml-pipeline's feature code reads.

    Constant currency and format: those columns are dropped afterwards anyway.
    """

    def split(ids: pd.Series) -> tuple[pd.Series, pd.Series]:
        parts = ids.str.split("/", n=1, expand=True)
        if parts.shape[1] == 1:
            parts[1] = None
        bank = parts[0].where(parts[1].notna(), "SIM")
        account = parts[1].where(parts[1].notna(), ids)
        return bank, account

    from_bank, from_account = split(txns["from_acct"])
    to_bank, to_account = split(txns["to_acct"])
    return pd.DataFrame(
        {
            "timestamp": txns["ts"],
            "from_bank": from_bank,
            "from_account": from_account,
            "to_bank": to_bank,
            "to_account": to_account,
            "amount_received": txns["amount"],
            "receiving_currency": "X",
            "amount_paid": txns["amount"],
            "payment_currency": "X",
            "payment_format": "X",
        },
        index=txns.index,
    )


def transaction_features(txns: pd.DataFrame, s: ReusedSettings) -> pd.DataFrame:
    """Past-only per-transaction aml-pipeline features (sorted by ts), leaky ones dropped.

    Keeps ts, from_acct, to_acct and, when present, is_laundering and synthetic.
    """
    from mule_sop._compat.pipeline import (
        add_account_codes,
        build_extra_features,
        build_features,
    )

    ordered = txns.sort_values("ts", kind="stable").reset_index(drop=True)
    frame = add_account_codes(_pipeline_frame(ordered))
    table = pd.concat([build_features(frame), build_extra_features(frame)], axis=1)
    keep = [c for c in table.columns if c not in s.leaky_columns]
    out: pd.DataFrame = table[keep].astype("float32")
    meta = [c for c in ("ts", "from_acct", "to_acct", "is_laundering", "synthetic") if c in ordered]
    result: pd.DataFrame = pd.concat([ordered[meta], out], axis=1)
    return result


def detector_columns(per_txn: pd.DataFrame, s: ReusedSettings) -> list[str]:
    """aml-pipeline's detector features minus the leaky ones (same order as built)."""
    meta = {"ts", "from_acct", "to_acct", "is_laundering", "synthetic"}
    return [c for c in per_txn.columns if c not in meta and c not in s.leaky_columns]


def _hub_features(txns: pd.DataFrame, score_date: pd.Timestamp, s: ReusedSettings) -> pd.DataFrame:
    from mule_sop._compat.pipeline import RuleSettings, is_hub, payees, payers

    since = score_date - pd.Timedelta(days=s.hub_window_days)
    recent = txns[(txns["ts"] >= since) & (txns["ts"] < score_date)]
    graph: nx.MultiDiGraph[str] = nx.MultiDiGraph()
    graph.add_edges_from(zip(recent["from_acct"], recent["to_acct"], strict=True))
    rule = RuleSettings(s.hub_window_days * 24, s.hub_min_payees, s.hub_min_payers)
    rows = [
        (a, len(payers(graph, a)), len(payees(graph, a)), float(is_hub(graph, a, rule)))
        for a in graph.nodes
    ]
    return pd.DataFrame(
        rows, columns=["account_id", "hub_payers", "hub_payees", "is_hub"]
    ).set_index("account_id")


def reused_features_at(
    per_txn: pd.DataFrame,
    txns: pd.DataFrame,
    account_ids: pd.Index,
    score_date: pd.Timestamp,
    s: ReusedSettings,
) -> pd.DataFrame:
    """Account-level reused features as of `score_date` (index: account_id)."""
    before = per_txn[per_txn["ts"] < score_date]
    sent = before.groupby("from_acct")[s.sender_columns].last()
    received = before.groupby("to_acct")[s.receiver_columns].last()
    hub = _hub_features(txns, score_date, s)
    out = pd.concat(
        [sent.reindex(account_ids), received.reindex(account_ids), hub.reindex(account_ids)],
        axis=1,
    )
    return out.fillna(0.0).astype(np.float32).rename_axis("account_id")
