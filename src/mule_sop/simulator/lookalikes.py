"""Genuine accounts with mule-like surface patterns, and dormant-then-active noise.

Students, small merchants and salary accounts are labelled `genuine_lookalike`; they
exist to measure false-positive risk (DATA.md). Dormant-then-active accounts stay
`normal`.
"""

from __future__ import annotations

import pandas as pd

from mule_sop.schemas import Label
from mule_sop.simulator.builder import AccountSpec, Builder, days
from mule_sop.simulator.params import (
    AccountParams,
    DormantParams,
    LookalikeParams,
    SyntheticNormalParams,
)


def _genuine(b: Builder, prefix: str, role: str, opened: pd.Timestamp, label: Label) -> str:
    account_id = b.new_id(prefix)
    b.add_account(AccountSpec(account_id, label, role, opened))
    return account_id


def _old(b: Builder, ap: AccountParams, start: pd.Timestamp) -> pd.Timestamp:
    return start - days(b.uniform(ap.genuine_age_days))


def _between(b: Builder, low: pd.Timestamp, high: pd.Timestamp) -> pd.Timestamp:
    return low + (high - low) * float(b.rng.random())


def _lookalike_open(
    b: Builder, lp: LookalikeParams, ap: AccountParams, start: pd.Timestamp
) -> tuple[pd.Timestamp, pd.Timestamp]:
    """(open date, first possible activity): new accounts open near or inside the span."""
    if b.rng.random() < lp.new_account_share:
        opened = (start + days(b.uniform(lp.new_open_days))).normalize()
        return opened, max(start, opened)
    return _old(b, ap, start), start


def add_students(
    b: Builder, lp: LookalikeParams, ap: AccountParams, start: pd.Timestamp, span_days: float
) -> None:
    """Many small credits from a few family accounts, spent slowly in small debits."""
    sp, end = lp.students, start + days(span_days)
    shops = [_genuine(b, "SHOP", "shop", _old(b, ap, start), Label.NORMAL) for _ in range(5)]
    for _ in range(sp.count):
        opened, active = _lookalike_open(b, lp, ap, start)
        student = _genuine(b, "STU", "student", opened, Label.GENUINE_LOOKALIKE)
        b.specs[student].occupation = "student"
        family = [
            _genuine(b, "FAM", "family", _old(b, ap, start), Label.NORMAL)
            for _ in range(b.integer(sp.family_senders))
        ]
        received = 0.0
        for _ in range(b.integer(sp.credits)):
            sender = family[int(b.rng.integers(len(family)))]
            amount = b.uniform(sp.credit_amount)
            b.txn(_between(b, active, end), sender, student, amount, "UPI")
            received += amount
        to_spend = received * b.uniform(sp.spend_share)
        while to_spend > 1:
            amount = min(to_spend, b.uniform(sp.credit_amount) / 2)
            shop = shops[int(b.rng.integers(len(shops)))]
            b.txn(_between(b, active, end), student, shop, amount, "UPI")
            to_spend -= amount


def add_merchants(
    b: Builder, lp: LookalikeParams, ap: AccountParams, start: pd.Timestamp, span_days: float
) -> None:
    """Many distinct payers (high fan-in), swept to a supplier every few days."""
    mp, end = lp.merchants, start + days(span_days)
    for _ in range(mp.count):
        opened, active = _lookalike_open(b, lp, ap, start)
        merchant = _genuine(b, "MER", "merchant", opened, Label.GENUINE_LOOKALIKE)
        b.specs[merchant].occupation = "self_employed"
        supplier = _genuine(b, "SUP", "supplier", _old(b, ap, start), Label.NORMAL)
        period: dict[int, float] = {}
        for _ in range(b.integer(mp.payers)):
            payer = _genuine(b, "PAY", "payer", _old(b, ap, start), Label.NORMAL)
            when = _between(b, active, end)
            amount = b.uniform(mp.payment_amount)
            b.txn(when, payer, merchant, amount, "UPI")
            k = int((when - active) / days(mp.settle_every_days))
            period[k] = period.get(k, 0.0) + amount
        for k, amount in sorted(period.items()):
            when = active + days((k + 1) * mp.settle_every_days)
            b.txn(when, merchant, supplier, amount * b.uniform(mp.settle_share), "NEFT")


def add_salary(
    b: Builder, lp: LookalikeParams, ap: AccountParams, start: pd.Timestamp, span_days: float
) -> None:
    """One salary credit in the span, then spending spread over the rest of it."""
    sp, end = lp.salary, start + days(span_days)
    employer = _genuine(b, "EMP", "employer", _old(b, ap, start), Label.NORMAL)
    shops = [_genuine(b, "SHOP", "shop", _old(b, ap, start), Label.NORMAL) for _ in range(5)]
    for _ in range(sp.count):
        earner = _genuine(b, "SAL", "salary", _old(b, ap, start), Label.GENUINE_LOOKALIKE)
        b.specs[earner].occupation = "salaried"
        salary = b.uniform(sp.salary_amount)
        b.specs[earner].declared_income = salary * 12
        payday = start + days(b.rng.uniform(0, span_days / 2))
        b.txn(payday, employer, earner, salary, "NEFT")
        n_debits = b.integer(sp.debits_per_month)
        spend = salary * b.uniform(sp.spend_share) / n_debits
        for _ in range(n_debits):
            shop = shops[int(b.rng.integers(len(shops)))]
            b.txn(_between(b, payday, end), earner, shop, spend, "UPI")


def add_dormant_then_active(
    b: Builder, dp: DormantParams, ap: AccountParams, start: pd.Timestamp, span_days: float
) -> None:
    """Old accounts silent for a long time, then a burst of credits that stays put."""
    for _ in range(dp.count):
        quiet = days(b.uniform(dp.dormant_days))
        opened = start - quiet - days(b.uniform(ap.genuine_age_days))
        account = _genuine(b, "DOR", "dormant_active", opened, Label.NORMAL)
        sender = _genuine(b, "FAM", "family", _old(b, ap, start - quiet), Label.NORMAL)
        b.txn(start - quiet, sender, account, b.uniform(dp.credit_amount), "NEFT")
        for _ in range(b.integer(dp.burst_credits)):
            when = start + days(b.rng.uniform(0, span_days))
            b.txn(when, sender, account, b.uniform(dp.credit_amount), "IMPS")


def add_synthetic_normals(
    b: Builder, sp: SyntheticNormalParams, ap: AccountParams, start: pd.Timestamp, span_days: float
) -> None:
    """Ordinary simulated customers: credits in, spending and transfers out, same channels.

    Some collect small amounts from several friends, so "many senders" is not mule-only.
    """
    end, channels = start + days(span_days), ["UPI", "IMPS", "NEFT"]

    def channel() -> str:
        return channels[int(b.rng.integers(len(channels)))]

    pool = [
        _genuine(b, "SHOP", "shop", _old(b, ap, start), Label.NORMAL)
        for _ in range(sp.counterparties)
    ]
    payers = [
        _genuine(b, "PAYR", "payer", _old(b, ap, start), Label.NORMAL)
        for _ in range(sp.counterparties)
    ]
    customers = []
    for _ in range(sp.count):
        new = b.rng.random() < sp.new_share
        opened = (start - days(b.rng.uniform(0, 30))).normalize() if new else _old(b, ap, start)
        customers.append(_genuine(b, "CUS", "customer_sim", opened, Label.NORMAL))
    for customer in customers:
        for _ in range(b.integer(sp.credits)):
            payer = payers[int(b.rng.integers(len(payers)))]
            b.txn(_between(b, start, end), payer, customer, b.uniform(sp.credit_amount), channel())
        if b.rng.random() < sp.collector_share:
            friends = [
                customers[int(i)]
                for i in b.rng.integers(len(customers), size=b.integer(sp.collect_from))
            ]
            for friend in friends:
                b.txn(
                    _between(b, start, end), friend, customer, b.uniform(sp.collect_amount), "UPI"
                )
        for _ in range(b.integer(sp.debits)):
            to_person = b.rng.random() < sp.p2p_share
            payee = (customers if to_person else pool)[
                int(b.rng.integers(len(customers if to_person else pool)))
            ]
            if payee != customer:
                b.txn(
                    _between(b, start, end), customer, payee, b.uniform(sp.debit_amount), channel()
                )
