"""IBM AML transactions in this project's transaction format.

The CSV is read through aml-pipeline's loader (via `_compat`), in place and capped
at `local_max_rows`; it is never copied into this repo (ADR-008).
"""

from __future__ import annotations

import pandas as pd

from mule_sop.config import Settings
from mule_sop.simulator.builder import TXN_COLUMNS


def to_transactions(frame: pd.DataFrame) -> pd.DataFrame:
    """Map aml-pipeline's IBM frame to TXN_COLUMNS.

    Account ids use aml-pipeline's "bank/account" form (src/data.py `account_names`)
    so they join with its evidence and the GNN export. `txn_id` is `IBM-<EdgeID>`.
    """
    out = pd.DataFrame(
        {
            "txn_id": "IBM-" + frame["edge_id"].astype(str),
            "ts": pd.to_datetime(frame["timestamp"]),
            "from_acct": frame["from_bank"].astype(str) + "/" + frame["from_account"].astype(str),
            "to_acct": frame["to_bank"].astype(str) + "/" + frame["to_account"].astype(str),
            "amount": frame["amount_paid"].astype(float),
            "channel": frame["payment_format"].astype(str),
            "is_laundering": frame["is_laundering"].astype(int),
            "synthetic": False,
        }
    )
    return out[TXN_COLUMNS]


def load_ibm_sample(settings: Settings) -> pd.DataFrame:
    """Read the capped local IBM sample through aml-pipeline's loader."""
    from mule_sop._compat.pipeline import load_in_multignn_order

    frame = load_in_multignn_order(settings.local_ibm_csv, settings.local_max_rows)
    return to_transactions(frame)
