"""Tracing evaluation against hand-made taint truth (ADR-038)."""

import pandas as pd
import pytest

from mule_sop.schemas import HoldProposal
from mule_sop.tracing.evaluate import score_holds, summarise, taint_events, true_taint

T0 = pd.Timestamp("2022-09-01")
TXNS = pd.DataFrame(
    {
        "txn_id": ["V1", "V2", "O1"],
        "ts": [T0, T0, T0 + pd.Timedelta(hours=2)],
        "from_acct": ["VIC1", "VIC2", "M"],
        "to_acct": ["M", "M", "SHOP"],
    }
)
TAINT = pd.DataFrame(
    {
        "txn_id": ["V1", "V2", "O1"],
        "source_txn": ["V1", "V2", "V1"],
        "amount": [1000.0, 500.0, 300.0],
    }
)


def test_true_taint_by_source_and_time() -> None:
    e = taint_events(TAINT, TXNS)
    assert true_taint(e, T0 + pd.Timedelta(hours=1), "V1").to_dict() == {"M": 1000.0}
    later = true_taint(e, T0 + pd.Timedelta(hours=3), "V1").to_dict()
    assert later == {"M": 700.0, "SHOP": 300.0}
    assert true_taint(e, T0 + pd.Timedelta(hours=3)).to_dict() == {"M": 1200.0, "SHOP": 300.0}


def test_score_holds_splits_tainted_and_innocent() -> None:
    e = taint_events(TAINT, TXNS)
    until = T0 + pd.Timedelta(hours=3)
    labels = pd.Series({"M": "mule", "SHOP": "normal"})
    holds = [
        HoldProposal(account_id="M", amount=1000.0, trace_path=["M"], confidence=1, reasons=[]),
        HoldProposal(account_id="SHOP", amount=800.0, trace_path=["M", "SHOP"], confidence=0.5,
                     reasons=[], likely_innocent=True),
    ]  # fmt: skip
    roles = pd.Series({"M": "mule", "SHOP": "shop"})
    m = score_holds(
        holds, true_taint(e, until, "V1"), true_taint(e, until), labels, roles, {"M", "SHOP"}
    )
    assert m["deep_merchants_reached"] == 1 and m["deep_merchants_held"] == 1
    assert m["tainted_in_system"] == 1000.0 and m["tainted_held"] == 1000.0  # 700 + 300
    assert m["innocent_inr_held"] == 500.0  # SHOP: 800 - 300; M's extra 300 is V2's money
    assert m["innocent_accounts_held"] == 1 and m["innocent_flagged"] == 1
    s = summarise([{"request_id": "R", **m}])
    assert s["capture"] == pytest.approx(1.0) and s["requests"] == 1
