"""Mule rings: quiet period, fan-in from new senders, pass-through, drain (DESIGN.md §1).

Ring activity is anchored inside the base data's span (ADR-017): each mule's first big
credit lands in the span and its open date is set back from it (a short quiet period
for new accounts, years for old dormant ones). Each ring has one variant: `fast`
(out within hours, may chain to the next member) or `slow_drain` (out over days in
several smaller debits).
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from mule_sop.schemas import Label
from mule_sop.simulator.builder import AccountSpec, Builder, days, hours
from mule_sop.simulator.params import AccountParams, LayeringParams, MuleParams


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
    variant: str,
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
        variant=variant,
        opening_balance=b.uniform(mp.opening_balance),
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
        b.start_taint(txn_id, mule, amount, ts)
        credits.append(VictimCredit(ring_id, txn_id, victim, mule, amount, ts))
    return credits


def _opened(b: Builder, mp: MuleParams, first: pd.Timestamp) -> pd.Timestamp:
    """Open date set back from the first big credit: new account or old dormant one."""
    if b.rng.random() < mp.old_account_share:
        return first - days(b.uniform(mp.old_account_age_days))
    return first - days(b.uniform(mp.quiet_period_days))


def _slow_drain(
    b: Builder, mp: MuleParams, mule: str, bens: list[str], total: float, last: pd.Timestamp
) -> None:
    """Money leaves over days in several smaller debits to the ring's beneficiaries."""
    n = b.integer(mp.slow_drain_debits)
    spread = b.uniform(mp.slow_drain_days)
    offsets = sorted(b.rng.uniform(0, spread, n))
    for offset, part in zip(offsets, _split(b, total, n), strict=True):
        ben = bens[int(b.rng.integers(len(bens)))]
        b.taint_txn(last + hours(1) + days(float(offset)), mule, ben, part, "IMPS")


def inject_rings(
    b: Builder, mp: MuleParams, ap: AccountParams, start: pd.Timestamp, span_days: float
) -> list[VictimCredit]:
    """Add every mule ring to the builder; return the victim credits for police requests."""
    credits: list[VictimCredit] = []
    window = span_days * mp.first_credit_span_share
    for r in range(mp.n_rings):
        ring_id = f"RING{r:03d}"
        variant = b.choice(mp.variants)
        shared = (b.new_id("DEV"), b.new_id("PH"))
        bens = [b.new_id("BEN") for _ in range(b.integer(mp.beneficiaries_per_ring))]
        for ben in bens:
            opened = start - days(b.uniform(mp.quiet_period_days))
            spec = _mule_spec(b, ben, "beneficiary", ring_id, opened, shared, mp, ap, variant)
            b.add_account(spec)
            b.beneficiaries.append((ben, ring_id, variant))
        members = [b.new_id("MULE") for _ in range(b.integer(mp.ring_size))]
        carry: tuple[float, pd.Timestamp] | None = None
        for i, mule in enumerate(members):
            # a forwarded credit is this mule's first big credit
            first = carry[1] if carry else start + days(b.rng.uniform(0, window))
            opened = _opened(b, mp, first).normalize()
            b.add_account(_mule_spec(b, mule, "mule", ring_id, opened, shared, mp, ap, variant))
            channel = mp.channels[int(b.rng.integers(len(mp.channels)))]
            fan_in = _fan_in(b, mp, ap, ring_id, mule, first, channel)
            credits.extend(fan_in)
            total = (carry[0] if carry else 0.0) + sum(c.amount for c in fan_in)
            last = max([first, *(c.ts for c in fan_in)])
            out_total = total * b.uniform(mp.drain_fraction)
            carry = None
            if variant == "slow_drain":
                _slow_drain(b, mp, mule, bens, out_total, last)
                continue
            out_ts = last + hours(b.uniform(mp.pass_through_hours))
            if i + 1 < len(members) and b.rng.random() < mp.chain_prob:
                _, ts = b.taint_txn(out_ts, mule, members[i + 1], out_total, channel)
                carry = (out_total, ts)
            else:
                for ben, part in zip(bens, _split(b, out_total, len(bens)), strict=True):
                    b.taint_txn(out_ts, mule, ben, part, channel)
    return credits


def add_layering(
    b: Builder, lp: LayeringParams, mp: MuleParams, ap: AccountParams, merchants: list[str]
) -> None:
    """Beneficiaries move money on through new layer accounts, then spend small amounts
    at genuine merchants (ADR-035). The merchants are terminal in the ground truth and
    end up 5-10 hops from the victim with a mix of genuine and tainted funds.
    """
    if not merchants:
        return
    for ben, ring_id, variant in b.beneficiaries:
        held = b.pocket_total(ben)
        if held <= 0 or b.rng.random() >= lp.share:
            continue
        shared = (b.specs[ben].device_id or "", b.specs[ben].phone_id or "")
        current, when = ben, b.pocket_ts[ben]
        amount = held * b.uniform(lp.forward_share)
        for _ in range(b.integer(lp.hops)):
            layer = b.new_id("LAYER")
            opened = when - days(b.uniform(mp.quiet_period_days))
            b.add_account(_mule_spec(b, layer, "layer", ring_id, opened, shared, mp, ap, variant))
            when = when + hours(b.uniform(lp.hop_delay_hours))
            _, when = b.taint_txn(when, current, layer, amount, "IMPS")
            current, amount = layer, amount * b.uniform(lp.forward_share)
        for _ in range(b.integer(lp.merchant_payments)):
            pay = min(b.uniform(lp.merchant_amount), b.pocket_total(current))
            if pay < 1:
                break
            shop = merchants[int(b.rng.integers(len(merchants)))]
            when = when + hours(b.uniform(lp.hop_delay_hours))
            b.taint_txn(when, current, shop, pay, "UPI", track_dst=False)
