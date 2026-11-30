"""Balances and per-account rows for tracing, built once per transaction table (ADR-036).

Balance = opening balance + credits - debits, in transaction order. For every row we
keep the sender's balance before the debit and the receiver's before the credit, and
for every account its rows and running balance, so a trace only touches the accounts
that hold traced money.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class Ledger:
    """Transactions sorted by time, with balances around each row."""

    txn_ids: np.ndarray
    ts: np.ndarray  # int64 nanoseconds
    src: np.ndarray  # account ids (object)
    dst: np.ndarray
    amount: np.ndarray
    src_before: np.ndarray  # sender balance before this debit
    dst_before: np.ndarray  # receiver balance before this credit
    rows_of: dict[str, np.ndarray]  # account -> its row positions, in time order
    balance_after: dict[str, np.ndarray]  # account -> balance after each of those rows
    opening: dict[str, float]
    position: dict[str, int]  # txn_id -> row

    def balance_at(self, account: str, when: pd.Timestamp) -> float:
        """The account's balance after its last row at or before `when`."""
        rows = self.rows_of.get(account)
        opening = self.opening.get(account, 0.0)
        if rows is None or len(rows) == 0:
            return opening
        k = bisect_right(self.ts[rows].tolist(), int(when.value))
        return opening if k == 0 else float(self.balance_after[account][k - 1])


def build_ledger(txns: pd.DataFrame, accounts: pd.DataFrame) -> Ledger:
    """`txns` needs txn_id, ts, from_acct, to_acct, amount; `accounts` opening_balance."""
    t = txns.sort_values(["ts", "txn_id"], kind="stable").reset_index(drop=True)
    opening = dict(
        zip(accounts["account_id"], accounts["opening_balance"].astype(float), strict=True)
    )
    n = len(t)
    events = pd.DataFrame(
        {
            "acct": np.concatenate([t["from_acct"].to_numpy(), t["to_acct"].to_numpy()]),
            "row": np.concatenate([np.arange(n), np.arange(n)]),
            "delta": np.concatenate([-t["amount"].to_numpy(float), t["amount"].to_numpy(float)]),
            "side": np.concatenate([np.zeros(n, int), np.ones(n, int)]),
        }
    ).sort_values(["row", "side"], kind="stable")
    start = events["acct"].map(opening).fillna(0.0).to_numpy()
    after = start + events.groupby("acct")["delta"].cumsum().to_numpy()
    events = events.assign(after=after, before=after - events["delta"].to_numpy())
    debit, credit = events[events["side"] == 0], events[events["side"] == 1]
    src_before = np.empty(n)
    dst_before = np.empty(n)
    src_before[debit["row"].to_numpy()] = debit["before"].to_numpy()
    dst_before[credit["row"].to_numpy()] = credit["before"].to_numpy()
    rows_of, balance_after = {}, {}
    for acct, g in events.groupby("acct", sort=False):
        rows_of[str(acct)] = g["row"].to_numpy()
        balance_after[str(acct)] = g["after"].to_numpy()
    return Ledger(
        txn_ids=t["txn_id"].to_numpy(),
        ts=t["ts"].to_numpy().astype("datetime64[ns]").astype(np.int64),
        src=t["from_acct"].to_numpy(),
        dst=t["to_acct"].to_numpy(),
        amount=t["amount"].to_numpy(float),
        src_before=src_before,
        dst_before=dst_before,
        rows_of=rows_of,
        balance_after=balance_after,
        opening=opening,
        position={str(x): i for i, x in enumerate(t["txn_id"])},
    )
