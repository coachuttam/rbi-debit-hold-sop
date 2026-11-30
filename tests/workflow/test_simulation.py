"""90-day SOP simulation loop on a tiny hand-built world (ADR-040)."""

from datetime import datetime
from functools import partial
from pathlib import Path

import pandas as pd

from mule_sop.config import load_yaml
from mule_sop.schemas import HoldProposal
from mule_sop.tracing.ledger import build_ledger
from mule_sop.workflow.engine import TERMINAL
from mule_sop.workflow.policy import load_policy
from mule_sop.workflow.simulate import Simulation, metrics

ROOT = Path(__file__).resolve().parents[2]


def test_simulation_meets_every_deadline_and_ends_cases(tmp_path: Path) -> None:
    cfg = load_yaml(ROOT / "configs/workflow_sim.yaml") | {"horizon_days": 90}
    txns = pd.DataFrame(
        {"txn_id": ["T1", "T2"], "ts": pd.to_datetime(["2022-09-01 09:00", "2022-09-01 10:00"]),
         "from_acct": ["V", "V"], "to_acct": ["MULE", "SHOP"], "amount": [50_000.0, 900.0]}
    )  # fmt: skip
    accounts = pd.DataFrame(
        {"account_id": ["V", "MULE", "SHOP"], "opening_balance": [1e6, 0.0, 2e5]}
    )
    ledger = build_ledger(txns, accounts)
    labels = pd.Series({"MULE": "mule", "SHOP": "normal", "V": "normal"})
    policy = load_policy(ROOT / "configs/policy/india_rbi_2026.yaml")
    sim = Simulation(cfg, policy, 7, ledger, labels, tmp_path / "audit.sqlite")
    props = [
        HoldProposal(account_id="MULE", amount=50_000.0, trace_path=["MULE"], confidence=1.0,
                     reasons=["traced"]),
        HoldProposal(account_id="SHOP", amount=900.0, trace_path=["MULE", "SHOP"],
                     confidence=0.7, reasons=["traced"], likely_innocent=True),
    ]  # fmt: skip
    sim.at(datetime(2022, 9, 1, 12), partial(sim.police, "SIM-REQ1", props))
    sim.run()
    m = metrics(sim, datetime(2022, 11, 30))
    assert m["missed_total"] == 0 and m["audit_chain_ok"]
    assert all(c.state in TERMINAL for c in sim.engine.cases.values())
    shop = next(c for c in sim.engine.cases.values() if c.account_id == "SHOP")
    assert str(shop.state) == "CLOSED_NO_ACTION"  # likely innocent: reviewed, not held
