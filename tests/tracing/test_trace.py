"""Fund tracing on hand-built graphs (ADR-036)."""

import pandas as pd
import pytest

from mule_sop.tracing.ledger import build_ledger
from mule_sop.tracing.trace import TraceSettings, naive_trace, trace

T0 = pd.Timestamp("2022-09-01")
END = T0 + pd.Timedelta(days=30)


def at(hours: float) -> pd.Timestamp:
    return T0 + pd.Timedelta(hours=hours)


def ledger(rows: list[tuple[float, str, str, float]], opening: dict[str, float] | None = None):
    txns = pd.DataFrame(
        [(f"T{i:03d}", at(h), a, b, amt) for i, (h, a, b, amt) in enumerate(rows)],
        columns=["txn_id", "ts", "from_acct", "to_acct", "amount"],
    )
    names = sorted(set(txns["from_acct"]) | set(txns["to_acct"]))
    opening = opening or {}
    accounts = pd.DataFrame(
        {"account_id": names, "opening_balance": [opening.get(n, 0.0) for n in names]}
    )
    return build_ledger(txns, accounts)


def settings(rule: str = "proportional", **kw: float) -> TraceSettings:
    base = {"decay": 0.85, "min_confidence": 0.0, "max_hops": 10, "min_amount": 0.0}
    return TraceSettings(rule=rule, **(base | kw))  # type: ignore[arg-type]


def held(result) -> dict[str, float]:  # type: ignore[no-untyped-def]
    return {a: round(t.amount, 2) for a, t in result.accounts.items() if t.amount > 0.005}


def conserved(result) -> bool:  # type: ignore[no-untyped-def]
    total = sum(t.amount for t in result.accounts.values()) + result.stopped
    return abs(total - result.start_amount) < 1e-6


SPLIT = [(1, "V", "M", 1000.0), (2, "M", "A", 600.0), (3, "M", "B", 400.0)]


@pytest.mark.parametrize("rule", ["proportional", "fifo", "lifo", "lowest_intermediate_balance"])
def test_conservation_and_never_more_than_reported(rule: str) -> None:
    lg = ledger(SPLIT)
    r = trace(lg, "T000", 500.0, END, settings(rule))
    assert conserved(r) and r.start_amount == 500.0
    assert sum(t.amount for t in r.accounts.values()) <= 500.0 + 1e-9
    big = trace(lg, "T000", 5_000.0, END, settings(rule))  # reported above the credit
    assert big.start_amount == 1000.0 and conserved(big)


def test_proportional_splits_by_traced_share_of_balance() -> None:
    r = trace(ledger(SPLIT), "T000", 500.0, END, settings())
    assert held(r) == {"A": 300.0, "B": 200.0}  # 500 of 1,000 traced, then 200 of 400


def test_time_order_and_trace_time() -> None:
    rows = [(0, "M", "EARLY", 50.0), *SPLIT, (100, "B", "LATE", 400.0)]
    lg = ledger(rows, {"M": 50.0})
    r = trace(lg, "T001", 1000.0, at(10), settings())
    assert "EARLY" not in r.accounts  # before the traced credit
    assert "LATE" not in r.accounts  # after the trace time
    assert r.accounts["B"].amount > 0


def test_confidence_decays_per_hop_and_with_share() -> None:
    chain = [(1, "V", "M", 1000.0), (2, "M", "N", 1000.0), (3, "N", "O", 1000.0)]
    r = trace(ledger(chain), "T000", 1000.0, END, settings())
    assert r.accounts["O"].confidence == pytest.approx(0.85**2)
    assert r.accounts["O"].hops == 3 and r.accounts["O"].path == ["M", "N", "O"]
    mixed = trace(ledger(SPLIT, {"M": 1000.0}), "T000", 1000.0, END, settings())
    assert mixed.accounts["A"].confidence == pytest.approx(0.85)  # decay only (ADR-038)
    assert mixed.accounts["A"].amount == pytest.approx(300.0)  # the amount carries the share


OLD_MONEY = [(1, "V", "M", 1000.0), (2, "M", "A", 1000.0), (3, "M", "B", 1000.0)]


@pytest.mark.parametrize(
    ("rule", "expected"),
    [
        ("proportional", {"A": 500.0, "B": 500.0}),
        ("fifo", {"B": 1000.0}),  # the older 1,000 leaves first
        ("lifo", {"A": 1000.0}),  # the newest (traced) money leaves first
        ("lowest_intermediate_balance", {"B": 1000.0}),  # leaves only when balance drops
    ],
)
def test_each_allocation_rule(rule: str, expected: dict[str, float]) -> None:
    r = trace(ledger(OLD_MONEY, {"M": 1000.0}), "T000", 1000.0, END, settings(rule))
    assert held(r) == expected and conserved(r)


@pytest.mark.parametrize(
    ("rule", "to_a"),
    [
        ("proportional", 333.33),
        ("fifo", 500.0),
        ("lifo", 0.0),
        ("lowest_intermediate_balance", 0.0),
    ],
)
def test_later_untraced_credit(rule: str, to_a: float) -> None:
    rows = [(1, "V", "M", 1000.0), (2, "X", "M", 500.0), (3, "M", "A", 500.0)]
    r = trace(ledger(rows), "T000", 1000.0, END, settings(rule))
    assert held(r).get("A", 0.0) == to_a and conserved(r)


def test_stop_conditions_count_as_stopped() -> None:
    chain = [(1, "V", "M", 1000.0), (2, "M", "N", 50.0), (3, "M", "O", 950.0), (4, "O", "P", 950.0)]
    lg = ledger(chain)
    small = trace(lg, "T000", 1000.0, END, settings(min_amount=100))
    assert "N" not in small.accounts and small.stopped == pytest.approx(50.0) and conserved(small)
    short = trace(lg, "T000", 1000.0, END, settings(max_hops=2))
    assert "P" not in short.accounts and "O" in short.accounts and conserved(short)
    unsure = trace(lg, "T000", 1000.0, END, settings(min_confidence=0.8))
    assert "P" not in unsure.accounts and conserved(unsure)  # 0.85^2 < 0.8


def test_naive_trace_reaches_every_onward_account() -> None:
    rows = [*SPLIT, (4, "A", "SHOP", 10.0), (0.5, "M", "BEFORE", 1.0)]
    reach = naive_trace(ledger(rows, {"M": 5.0}), "T000", END, max_hops=10)
    assert {k: v[0] for k, v in reach.items()} == {"M": 1, "A": 2, "B": 2, "SHOP": 3}
    assert reach["SHOP"][1] == 4  # row of the transfer that reached it
