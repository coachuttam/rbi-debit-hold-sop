"""Account attributes and labels for every account seen in the transactions.

IBM AML has no KYC, so every account row's attributes are simulated
(`synthetic=True`). Accounts the simulator created or labelled keep their spec.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from mule_sop.schemas import Label
from mule_sop.simulator.builder import AccountSpec
from mule_sop.simulator.params import AccountParams

ACCOUNT_COLUMNS = [
    "account_id",
    "open_date",
    "declared_income",
    "occupation",
    "account_type",
    "device_id",
    "phone_id",
    "synthetic",
    "opening_balance",
]
LABEL_COLUMNS = ["account_id", "label", "role", "ring_id", "variant"]


def first_seen(txns: pd.DataFrame) -> pd.Series:
    """Earliest transaction time per account, either side."""
    sides = pd.concat(
        [
            txns[["from_acct", "ts"]].rename(columns={"from_acct": "account_id"}),
            txns[["to_acct", "ts"]].rename(columns={"to_acct": "account_id"}),
        ]
    )
    return sides.groupby("account_id")["ts"].min()


def _income(rng: np.random.Generator, ap: AccountParams, occupations: np.ndarray) -> np.ndarray:
    median = np.array([ap.occupations[o].income_median for o in occupations])
    sigma = np.array([ap.occupations[o].income_sigma for o in occupations])
    return np.round(median * np.exp(sigma * rng.standard_normal(len(occupations))), -2)


def _generic(txns: pd.DataFrame, ap: AccountParams, rng: np.random.Generator) -> pd.DataFrame:
    seen = first_seen(txns)
    n = len(seen)
    names = list(ap.occupations)
    shares = np.array([ap.occupations[k].share for k in names])
    occupation = rng.choice(names, size=n, p=shares / shares.sum())
    types = list(ap.account_types)
    type_p = np.array([ap.account_types[k] for k in types])
    age_days = rng.uniform(*ap.genuine_age_days, size=n)
    new = rng.random(n) < ap.new_genuine_share  # recently opened genuine accounts (ADR-017)
    age_days[new] = rng.uniform(*ap.new_genuine_age_days, size=int(new.sum()))
    age = pd.to_timedelta(age_days, unit="D")
    serial = pd.Series(np.arange(1, n + 1)).map("{:07d}".format).to_numpy()
    frame = pd.DataFrame(
        {
            "account_id": seen.index.astype(str),
            "open_date": (pd.DatetimeIndex(seen.to_numpy()) - age).normalize(),
            "declared_income": _income(rng, ap, occupation),
            "occupation": occupation,
            "account_type": rng.choice(types, size=n, p=type_p / type_p.sum()),
            "device_id": "SIM-HDEV" + serial,
            "phone_id": "SIM-HPH" + serial,
            "synthetic": True,
            "opening_balance": np.nan,  # set in build_accounts from declared income
        }
    )
    share = int(round(ap.household_device_share * n))
    if share and n > 1:
        who = rng.choice(n, size=share, replace=False)
        frame.loc[who, "device_id"] = frame["device_id"].to_numpy()[rng.choice(n, size=share)]
    return frame.set_index("account_id")


def build_accounts(
    txns: pd.DataFrame,
    specs: dict[str, AccountSpec],
    ap: AccountParams,
    rng: np.random.Generator,
    ibm_laundering_as_mule: bool,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (accounts, labels) for every account in `txns`."""
    accounts = _generic(txns, ap, rng)
    labels = pd.DataFrame(
        {"label": Label.NORMAL.value, "role": "customer", "ring_id": None, "variant": None},
        index=accounts.index,
    )
    if ibm_laundering_as_mule:
        bad = txns[(txns["is_laundering"] == 1) & ~txns["synthetic"]]
        passers = sorted(set(bad["to_acct"]) & set(bad["from_acct"]))
        labels.loc[passers, ["label", "role", "variant"]] = [
            Label.MULE.value,
            "ibm_laundering",
            "ibm",
        ]
    for spec in specs.values():
        if spec.account_id not in accounts.index:
            continue  # created but never transacted
        row = accounts.loc[spec.account_id]
        row["open_date"] = spec.open_date.normalize()
        for field in ("occupation", "device_id", "phone_id", "declared_income", "opening_balance"):
            value = getattr(spec, field)
            if value is not None:
                row[field] = value
        if spec.occupation is not None and spec.declared_income is None:
            row["declared_income"] = float(_income(rng, ap, np.array([spec.occupation]))[0])
        accounts.loc[spec.account_id] = row
        labels.loc[spec.account_id] = [spec.label.value, spec.role, spec.ring_id, spec.variant]
    accounts["open_date"] = pd.to_datetime(accounts["open_date"])
    unset = accounts["opening_balance"].isna()
    months = rng.uniform(*ap.opening_balance_months, size=int(unset.sum()))
    monthly = accounts.loc[unset, "declared_income"].astype(float) / 12
    accounts.loc[unset, "opening_balance"] = np.round(monthly.to_numpy() * months, 2)
    accounts["opening_balance"] = accounts["opening_balance"].astype(float)
    return (
        accounts.reset_index()[ACCOUNT_COLUMNS],
        labels.rename_axis("account_id").reset_index()[LABEL_COLUMNS].astype(pd.StringDtype()),
    )
