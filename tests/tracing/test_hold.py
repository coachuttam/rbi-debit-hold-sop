"""Hold calculator on hand-built graphs (ADR-037)."""

from pathlib import Path

import pandas as pd

from mule_sop.tracing.hold import (
    hold_proposals,
    hold_scope,
    inr,
    load_tracing_params,
    naive_holds,
)
from mule_sop.tracing.ledger import build_ledger
from mule_sop.tracing.trace import naive_trace, trace

ROOT = Path(__file__).resolve().parents[2]
P = load_tracing_params(ROOT / "configs/tracing.yaml")
T0 = pd.Timestamp("2022-09-01")


def at(hours: float) -> pd.Timestamp:
    return T0 + pd.Timedelta(hours=hours)


def build(rows, opening):  # type: ignore[no-untyped-def]
    txns = pd.DataFrame(
        [(f"T{i:03d}", at(h), a, b, x) for i, (h, a, b, x) in enumerate(rows)],
        columns=["txn_id", "ts", "from_acct", "to_acct", "amount"],
    )
    names = sorted(set(txns["from_acct"]) | set(txns["to_acct"]))
    accounts = pd.DataFrame(
        {"account_id": names, "opening_balance": [opening.get(n, 0.0) for n in names]}
    )
    return build_ledger(txns, accounts)


# Victim pays mule 5L; mule pays a layer 3.2L and spends 1.6L; layer pays a big merchant 20k.
ROWS = [(1, "V", "M", 500_000.0), (2, "M", "L", 320_000.0), (3, "M", "X", 160_000.0)]
ROWS += [(-24 * (i + 1), f"P{i}", "SHOP", 40_000.0) for i in range(10)]  # credits on 10 days
ROWS += [(4, "L", "SHOP", 20_000.0)]
OPENING = {"V": 600_000.0, "M": 0.0, "SHOP": 2_000_000.0}
OPEN = {"SHOP": T0 - pd.Timedelta(days=2_000), "M": T0 - pd.Timedelta(days=20)}


def test_inr_formatting() -> None:
    assert (inr(320_000), inr(15_000_000), inr(45_000), inr(1_234_567), inr(950)) == (
        "₹3.2L", "₹1.5Cr", "₹45,000", "₹12.3L", "₹950",
    )  # fmt: skip


def test_hold_is_min_of_traced_and_balance_with_reason() -> None:
    lg = build(ROWS, OPENING)
    r = trace(lg, "T000", 500_000.0, at(10), P.trace_settings())
    holds = {h.account_id: h for h in hold_proposals(r, lg, OPEN, "SIM-REQ000012", at(10), P)}
    assert holds["L"].amount == 300_000.0  # 3.2L traced, 3L left after paying the shop
    assert (
        holds["L"]
        .reasons[0]
        .startswith("₹3.0L of the ₹3.0L balance traced from complaint SIM-REQ000012 via 2 hops")
    )
    assert holds["L"].trace_path == ["M", "L"] and holds["L"].scope == "amount"
    assert all(h.amount <= lg.balance_at(h.account_id, at(10)) + 0.01 for h in holds.values())
    assert sum(h.amount for h in holds.values()) <= 500_000.0


def test_old_busy_merchant_is_flagged_likely_innocent() -> None:
    lg = build(ROWS, OPENING)
    r = trace(lg, "T000", 500_000.0, at(10), P.trace_settings())
    holds = {h.account_id: h for h in hold_proposals(r, lg, OPEN, "SIM-REQ000012", at(10), P)}
    assert holds["SHOP"].likely_innocent and "review before holding" in holds["SHOP"].reasons[-1]
    assert not holds["L"].likely_innocent


def test_naive_baseline_holds_full_amount_wherever_found() -> None:
    lg = build(ROWS, OPENING)
    reach = naive_trace(lg, "T000", at(10), P.baseline.max_hops)
    proposals = {h.account_id: h for h in naive_holds(reach, lg, 500_000.0, "R", at(10), OPEN, P)}
    assert proposals["SHOP"].amount == 500_000.0  # a busy innocent shop loses the full amount
    assert proposals["L"].amount == 300_000.0  # capped at the balance
    assert proposals["SHOP"].likely_innocent  # the flag catches it (old, steady, 20k of 420k)
    assert not proposals["L"].likely_innocent


def test_scope_comes_from_policy() -> None:
    assert hold_scope(ROOT / "configs/policy/india_rbi_2026.yaml") == "amount"


def test_a_fan_in_burst_is_not_steady_activity() -> None:
    burst = [(-10 + i, f"VIC{i}", "OLDMULE", 30_000.0) for i in range(10)]  # one day of victims
    rows = [*burst, (1, "V", "OLDMULE", 30_000.0)]
    lg = build(rows, {"OLDMULE": 0.0})
    r = trace(lg, f"T{len(burst):03d}", 30_000.0, at(10), P.trace_settings())
    opened = {"OLDMULE": T0 - pd.Timedelta(days=1_000)}
    (h,) = hold_proposals(r, lg, opened, "R", at(10), P)
    assert not h.likely_innocent  # old account, small traced share, but no steady history


def test_lifo_is_a_configurable_bank_policy_option() -> None:
    from pathlib import Path

    from mule_sop.tracing.hold import load_tracing_params

    p = load_tracing_params(Path(__file__).resolve().parents[2] / "configs/tracing.yaml")
    assert p.rule == "proportional" and "lifo" in p.rules  # default stays proportional
    assert p.model_copy(update={"rule": "lifo"}).trace_settings().rule == "lifo"
