"""Transaction → account features over windows counted from `open_date` (DESIGN.md §2).

For each window W (default 7/30/90 days) only transactions in [open_date,
open_date + W) count. These feed the behaviour model (Part 3) and let the
simulator's mule lifecycle be checked at account level.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

SECONDS_PER_DAY = 86_400.0


@dataclass(frozen=True)
class WindowParams:
    """Feature settings. Model choices, not regulatory values; tuned in Part 3."""

    windows: tuple[int, ...] = (7, 30, 90)
    big_credit: float = 10_000.0  # "first big credit" threshold, base-data units
    round_unit: float = 1_000.0  # an amount divisible by this counts as round
    night_hours: tuple[int, int] = (0, 6)  # [start, end) local hour


def _events(txns: pd.DataFrame, accounts: pd.DataFrame) -> pd.DataFrame:
    """One row per (account, txn side) with days since the account opened."""
    credit = txns.assign(account_id=txns["to_acct"], counterparty=txns["from_acct"], sign=1)
    debit = txns.assign(account_id=txns["from_acct"], counterparty=txns["to_acct"], sign=-1)
    cols = ["account_id", "counterparty", "sign", "ts", "amount"]
    events = pd.concat([credit[cols], debit[cols]], ignore_index=True)
    events = events.merge(accounts[["account_id", "open_date"]], on="account_id", how="inner")
    events["age_days"] = (events["ts"] - events["open_date"]).dt.total_seconds() / SECONDS_PER_DAY
    return events[events["age_days"] >= 0]


def _window(events: pd.DataFrame, days: int, p: WindowParams) -> pd.DataFrame:
    e = events[events["age_days"] < days]
    is_credit = e["sign"] == 1
    hour = e["ts"].dt.hour
    e = e.assign(
        credit_amt=np.where(is_credit, e["amount"], 0.0),
        debit_amt=np.where(is_credit, 0.0, e["amount"]),
        is_credit=is_credit.astype(int),
        round_credit=(is_credit & (e["amount"] % p.round_unit == 0)).astype(int),
        night=((hour >= p.night_hours[0]) & (hour < p.night_hours[1])).astype(int),
        sender=e["counterparty"].where(is_credit),
        receiver=e["counterparty"].where(~is_credit),
    )
    g = e.groupby("account_id")
    out = pd.DataFrame(
        {
            "credit_count": g["is_credit"].sum(),
            "debit_count": g["is_credit"].count() - g["is_credit"].sum(),
            "credit_sum": g["credit_amt"].sum(),
            "debit_sum": g["debit_amt"].sum(),
            "unique_senders": g["sender"].nunique(),
            "unique_receivers": g["receiver"].nunique(),
            "round_credits": g["round_credit"].sum(),
            "night_txns": g["night"].sum(),
            "txns": g["is_credit"].count(),
        }
    )
    credits = out["credit_sum"].replace(0, np.nan)
    out["pass_through_ratio"] = (out["debit_sum"] / credits).fillna(0.0)
    out["round_credit_share"] = (
        out["round_credits"] / out["credit_count"].replace(0, np.nan)
    ).fillna(0.0)
    out["night_share"] = out["night_txns"] / out["txns"]
    out = out.drop(columns=["round_credits", "night_txns", "txns"])
    return out.add_suffix(f"_{days}d")


def account_window_features(
    txns: pd.DataFrame, accounts: pd.DataFrame, params: WindowParams | None = None
) -> pd.DataFrame:
    """Per-account features for each window, plus days to first (big) credit.

    `txns` needs ts, from_acct, to_acct, amount; `accounts` needs account_id,
    open_date. Every account in `accounts` gets a row; no activity gives zeros and
    NaN for the "days to" columns.
    """
    p = params or WindowParams()
    events = _events(txns, accounts)
    index = pd.Index(accounts["account_id"], name="account_id")
    parts = [_window(events, w, p).reindex(index).fillna(0.0) for w in p.windows]
    credits = events[events["sign"] == 1]
    first = credits.groupby("account_id")["age_days"].min()
    big = credits[credits["amount"] >= p.big_credit].groupby("account_id")["age_days"].min()
    lifetime = pd.DataFrame(
        {"days_to_first_credit": first, "days_to_first_big_credit": big}
    ).reindex(index)
    return pd.concat([lifetime, *parts], axis=1).reset_index()
