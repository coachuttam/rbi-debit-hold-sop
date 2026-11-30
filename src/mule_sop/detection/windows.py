"""Transaction → account features over windows (DESIGN.md §2, ADR-012, ADR-014, ADR-018).

Two sets, both cut at the score date so nothing after it is used:

- open_date windows: transactions in [open_date, open_date + W), early-life signals;
- as-of windows: transactions in [score_date - W, score_date), any account's recent state.

Window lengths come from `configs/detection.yaml` (1/3/7/14 days to fit HI-Small;
production would use 7/30/90). No feature reads an account id.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

SECONDS_PER_DAY = 86_400.0


@dataclass(frozen=True)
class WindowParams:
    """Feature settings. Model choices, not regulatory values; tuned in Part 3."""

    windows: tuple[int, ...] = (7, 30, 90)  # open_date windows
    asof_windows: tuple[int, ...] = (7, 30, 90)  # trailing windows before the score date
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


def _window(
    events: pd.DataFrame, days: int, p: WindowParams, clock: str = "age_days"
) -> pd.DataFrame:
    e = events[events[clock] < days]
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


def _before(txns: pd.DataFrame, score_date: pd.Timestamp | None) -> pd.DataFrame:
    return txns if score_date is None else txns[txns["ts"] < score_date]


def account_window_features(
    txns: pd.DataFrame,
    accounts: pd.DataFrame,
    params: WindowParams | None = None,
    score_date: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Per-account open_date-window features, plus days to first (big) credit.

    `txns` needs ts, from_acct, to_acct, amount; `accounts` needs account_id,
    open_date. Only transactions before `score_date` count (all if None). Every
    account in `accounts` gets a row; no activity gives zeros and NaN for the
    "days to" columns.
    """
    p = params or WindowParams()
    events = _events(_before(txns, score_date), accounts)
    index = pd.Index(accounts["account_id"], name="account_id")
    parts = [_window(events, w, p).reindex(index).fillna(0.0) for w in p.windows]
    credits = events[events["sign"] == 1]
    first = credits.groupby("account_id")["age_days"].min()
    big = credits[credits["amount"] >= p.big_credit].groupby("account_id")["age_days"].min()
    lifetime = pd.DataFrame(
        {"days_to_first_credit": first, "days_to_first_big_credit": big}
    ).reindex(index)
    return pd.concat([lifetime, *parts], axis=1).reset_index()


def asof_window_features(
    txns: pd.DataFrame,
    accounts: pd.DataFrame,
    score_date: pd.Timestamp,
    params: WindowParams | None = None,
) -> pd.DataFrame:
    """Per-account features over the trailing windows before `score_date` (suffix `_asof`).

    Also `account_age_days` at the score date. Works for accounts of any age.
    """
    p = params or WindowParams()
    events = _events(_before(txns, score_date), accounts)
    events["lookback_days"] = (score_date - events["ts"]).dt.total_seconds() / SECONDS_PER_DAY
    index = pd.Index(accounts["account_id"], name="account_id")
    parts = [
        _window(events, w, p, clock="lookback_days").add_suffix("_asof").reindex(index).fillna(0.0)
        for w in p.asof_windows
    ]
    opened = pd.to_datetime(accounts.set_index("account_id")["open_date"]).reindex(index)
    age = ((score_date - opened).dt.total_seconds() / SECONDS_PER_DAY).rename("account_age_days")
    return pd.concat([age, *parts], axis=1).reset_index()


def features_at(
    txns: pd.DataFrame, accounts: pd.DataFrame, score_date: pd.Timestamp, params: WindowParams
) -> pd.DataFrame:
    """Both window sets for every account, as of `score_date` (one row per account)."""
    early = account_window_features(txns, accounts, params, score_date)
    recent = asof_window_features(txns, accounts, score_date, params)
    out = early.merge(recent, on="account_id", validate="one_to_one")
    return out.assign(score_date=score_date)
