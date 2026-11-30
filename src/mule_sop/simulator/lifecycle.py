"""Mule rings: quiet period, fan-in from new senders, pass-through, drain (DESIGN.md §1)."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from mule_sop.schemas import Label
from mule_sop.simulator.builder import AccountSpec, Builder, days, hours
from mule_sop.simulator.params import AccountParams, MuleParams


@dataclass(frozen=True)
class VictimCredit:
    """A victim's transfer into a mule: the start point of a police request."""

    ring_id: str
    txn_id: str
    victim: str
    mule: str
    amount: float
    ts: pd.Timestamp


def _mule_spec(
    b: Builder,
    account_id: str,
    role: str,
    ring_id: str,
    open_date: pd.Timestamp,
    shared: tuple[str, str],
    mp: MuleParams,
    ap: AccountParams,
) -> AccountSpec:
    occupation = b.choice(mp.occupation_weights)
    use_shared = b.rng.random() < mp.shared_device_prob
    return AccountSpec(
        account_id=account_id,
        label=Label.MULE,
        role=role,
        open_date=open_date,
        occupation=occupation,
        declared_income=ap.occupations[occupation].income_median * mp.income_scale,
        device_id=shared[0] if use_shared else b.new_id("DEV"),
        phone_id=shared[1] if use_shared else b.new_id("PH"),
        ring_id=ring_id,
    )


def _split(b: Builder, total: float, parts: int) -> list[float]:
    weights = b.rng.dirichlet([1.0] * parts)
    return [float(total * w) for w in weights]


def _fan_in(
    b: Builder,
    mp: MuleParams,
    ap: AccountParams,
    ring_id: str,
    mule: str,
    first: pd.Timestamp,
    channel: str,
) -> list[VictimCredit]:
    """Credits from many new victim senders, all within the fan-in span."""
    span = hours(b.uniform(mp.fan_in_span_hours))
    credits = []
    for _ in range(b.integer(mp.fan_in_senders)):
        victim = b.new_id("VIC")
        opened = first - days(b.uniform(ap.genuine_age_days))
        b.add_account(AccountSpec(victim, Label.NORMAL, "victim", opened))
        amount = round(b.uniform(mp.fan_in_amount), 2)
        txn_id, ts = b.txn(first + span * b.rng.random(), victim, mule, amount, channel, True)
        credits.append(VictimCredit(ring_id, txn_id, victim, mule, amount, ts))
    return credits


def inject_rings(
    b: Builder, mp: MuleParams, ap: AccountParams, start: pd.Timestamp
) -> list[VictimCredit]:
    """Add every mule ring to the builder; return the victim credits for police requests."""
    credits: list[VictimCredit] = []
    for r in range(mp.n_rings):
        ring_id = f"RING{r:03d}"
        shared = (b.new_id("DEV"), b.new_id("PH"))
        bens = [b.new_id("BEN") for _ in range(b.integer(mp.beneficiaries_per_ring))]
        for ben in bens:
            opened = start - days(b.uniform(mp.open_before_start_days))
            b.add_account(_mule_spec(b, ben, "beneficiary", ring_id, opened, shared, mp, ap))
        members = [b.new_id("MULE") for _ in range(b.integer(mp.ring_size))]
        carry: tuple[float, pd.Timestamp] | None = None
        for i, mule in enumerate(members):
            opened = start - days(b.uniform(mp.open_before_start_days))
            quiet = days(b.uniform(mp.quiet_period_days))
            if carry is not None:  # the forwarded credit is this mule's first big credit
                opened = min(opened, (carry[1] - quiet).normalize())
            b.add_account(_mule_spec(b, mule, "mule", ring_id, opened, shared, mp, ap))
            first = max(opened + quiet, carry[1]) if carry else opened + quiet
            channel = mp.channels[int(b.rng.integers(len(mp.channels)))]
            fan_in = _fan_in(b, mp, ap, ring_id, mule, first, channel)
            credits.extend(fan_in)
            total = (carry[0] if carry else 0.0) + sum(c.amount for c in fan_in)
            last = max([first, *(c.ts for c in fan_in)])
            out_total = total * b.uniform(mp.drain_fraction)
            out_ts = last + hours(b.uniform(mp.pass_through_hours))
            if i + 1 < len(members) and b.rng.random() < mp.chain_prob:
                _, ts = b.txn(out_ts, mule, members[i + 1], out_total, channel, True)
                carry = (out_total, ts)
            else:
                for ben, part in zip(bens, _split(b, out_total, len(bens)), strict=True):
                    b.txn(out_ts, mule, ben, part, channel, True)
                carry = None
    return credits
