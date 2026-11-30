"""Collects simulated transactions and account specs, with seeded randomness.

All IDs it makes start with `SIM-` so they can never be mistaken for real accounts.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from mule_sop.schemas import Label

TXN_COLUMNS = [
    "txn_id",
    "ts",
    "from_acct",
    "to_acct",
    "amount",
    "channel",
    "is_laundering",
    "synthetic",
]


@dataclass
class AccountSpec:
    """Attributes the simulator fixes for an account it creates or labels."""

    account_id: str
    label: Label
    role: str
    open_date: pd.Timestamp
    occupation: str | None = None
    declared_income: float | None = None
    device_id: str | None = None
    phone_id: str | None = None
    ring_id: str | None = None
    variant: str | None = None  # mule typology: fast, slow_drain, ibm


class Builder:
    """Accumulates synthetic rows; every draw uses the one seeded generator."""

    def __init__(self, rng: np.random.Generator, jitter_minutes: float) -> None:
        self.rng = rng
        self.jitter_minutes = jitter_minutes
        self.rows: list[dict[str, Any]] = []
        self.specs: dict[str, AccountSpec] = {}
        self._counts: Counter[str] = Counter()

    def new_id(self, prefix: str) -> str:
        """A fresh synthetic id such as `SIM-MULE000001`."""
        self._counts[prefix] += 1
        return f"SIM-{prefix}{self._counts[prefix]:06d}"

    def add_account(self, spec: AccountSpec) -> None:
        """Register an account's fixed attributes (last write wins)."""
        self.specs[spec.account_id] = spec

    def uniform(self, bounds: Sequence[float]) -> float:
        """A uniform draw in [low, high]."""
        return float(self.rng.uniform(bounds[0], bounds[1]))

    def integer(self, bounds: Sequence[float]) -> int:
        """A uniform integer in [low, high], both inclusive."""
        return int(self.rng.integers(int(bounds[0]), int(bounds[1]) + 1))

    def choice(self, weights: dict[str, float]) -> str:
        """One key, drawn with probability proportional to its weight."""
        keys = list(weights)
        probs = np.array([weights[k] for k in keys], dtype=float)
        return str(keys[int(self.rng.choice(len(keys), p=probs / probs.sum()))])

    def txn(
        self,
        ts: pd.Timestamp,
        src: str,
        dst: str,
        amount: float,
        channel: str,
        laundering: bool = False,
    ) -> tuple[str, pd.Timestamp]:
        """Record one transfer with timing jitter; return its id and actual time."""
        jitter = self.rng.uniform(-self.jitter_minutes, self.jitter_minutes)
        when = pd.Timestamp(ts) + pd.Timedelta(minutes=float(jitter))
        txn_id = self.new_id("TXN")
        self.rows.append(
            {
                "txn_id": txn_id,
                "ts": when,
                "from_acct": src,
                "to_acct": dst,
                "amount": round(float(amount), 2),
                "channel": channel,
                "is_laundering": int(laundering),
                "synthetic": True,
            }
        )
        return txn_id, when

    def transactions(self) -> pd.DataFrame:
        """All recorded transfers as a frame with the standard columns."""
        return pd.DataFrame(self.rows, columns=TXN_COLUMNS)


def days(value: float) -> pd.Timedelta:
    """A day count as a Timedelta."""
    return pd.Timedelta(days=float(value))


def hours(value: float) -> pd.Timedelta:
    """An hour count as a Timedelta."""
    return pd.Timedelta(hours=float(value))
