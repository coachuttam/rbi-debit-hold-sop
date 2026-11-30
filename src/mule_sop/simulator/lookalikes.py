"""Genuine accounts with mule-like surface patterns, and dormant-then-active noise.

Students, small merchants and salary accounts are labelled `genuine_lookalike`; they
exist to measure false-positive risk (DATA.md). Dormant-then-active accounts stay
`normal`.
"""

from __future__ import annotations

import pandas as pd

from mule_sop.schemas import Label
from mule_sop.simulator.builder import AccountSpec, Builder, days
from mule_sop.simulator.params import AccountParams, DormantParams, LookalikeParams


def _genuine(b: Builder, prefix: str, role: str, opened: pd.Timestamp, label: Label) -> str:
    account_id = b.new_id(prefix)
    b.add_account(AccountSpec(account_id, label, role, opened))
    return account_id


def _old(b: Builder, ap: AccountParams, start: pd.Timestamp) -> pd.Timestamp:
    return start - days(b.uniform(ap.genuine_age_days))


def _in_window(b: Builder, start: pd.Timestamp, window_days: int) -> pd.Timestamp:
    return start + days(b.rng.uniform(0, window_days))


def add_students(b: Builder, lp: LookalikeParams, ap: AccountParams, start: pd.Timestamp) -> None:
    """Many small credits from a few family accounts, spent slowly in small debits."""
    sp = lp.students
    shops = [_genuine(b, "SHOP", "shop", _old(b, ap, start), Label.NORMAL) for _ in range(5)]
    for _ in range(sp.count):
        opened = start - days(b.uniform(sp.open_before_start_days))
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
            b.txn(_in_window(b, start, lp.window_days), sender, student, amount, "UPI")
            received += amount
        to_spend = received * b.uniform(sp.spend_share)
        while to_spend > 1:
            amount = min(to_spend, b.uniform(sp.credit_amount) / 2)
            shop = shops[int(b.rng.integers(len(shops)))]
            b.txn(_in_window(b, start, lp.window_days), student, shop, amount, "UPI")
            to_spend -= amount


def add_merchants(b: Builder, lp: LookalikeParams, ap: AccountParams, start: pd.Timestamp) -> None:
    """Many distinct payers (high fan-in), swept weekly to a supplier."""
    mp = lp.merchants
    for _ in range(mp.count):
        merchant = _genuine(b, "MER", "merchant", _old(b, ap, start), Label.GENUINE_LOOKALIKE)
        b.specs[merchant].occupation = "self_employed"
        supplier = _genuine(b, "SUP", "supplier", _old(b, ap, start), Label.NORMAL)
        weekly: dict[int, float] = {}
        for _ in range(b.integer(mp.payers)):
            payer = _genuine(b, "PAY", "payer", _old(b, ap, start), Label.NORMAL)
            when = _in_window(b, start, lp.window_days)
            amount = b.uniform(mp.payment_amount)
            b.txn(when, payer, merchant, amount, "UPI")
            week = int((when - start) / days(mp.settle_every_days))
            weekly[week] = weekly.get(week, 0.0) + amount
        for week, amount in sorted(weekly.items()):
            when = start + days((week + 1) * mp.settle_every_days)
            b.txn(when, merchant, supplier, amount * b.uniform(mp.settle_share), "NEFT")


def add_salary(b: Builder, lp: LookalikeParams, ap: AccountParams, start: pd.Timestamp) -> None:
    """A monthly salary credit followed by spending spread across the month."""
    sp = lp.salary
    employer = _genuine(b, "EMP", "employer", _old(b, ap, start), Label.NORMAL)
    shops = [_genuine(b, "SHOP", "shop", _old(b, ap, start), Label.NORMAL) for _ in range(5)]
    for _ in range(sp.count):
        earner = _genuine(b, "SAL", "salary", _old(b, ap, start), Label.GENUINE_LOOKALIKE)
        b.specs[earner].occupation = "salaried"
        salary = b.uniform(sp.salary_amount)
        b.specs[earner].declared_income = salary * 12
        for month in range(sp.months):
            payday = start + days(30 * month + 1)
            b.txn(payday, employer, earner, salary, "NEFT")
            n_debits = b.integer(sp.debits_per_month)
            spend = salary * b.uniform(sp.spend_share) / n_debits
            for _ in range(n_debits):
                shop = shops[int(b.rng.integers(len(shops)))]
                b.txn(payday + days(b.rng.uniform(0, 29)), earner, shop, spend, "UPI")


def add_dormant_then_active(
    b: Builder, dp: DormantParams, ap: AccountParams, start: pd.Timestamp
) -> None:
    """Old accounts silent for a long time, then a burst of credits that stays put."""
    for _ in range(dp.count):
        quiet = days(b.uniform(dp.dormant_days))
        opened = start - quiet - days(b.uniform(ap.genuine_age_days))
        account = _genuine(b, "DOR", "dormant_active", opened, Label.NORMAL)
        sender = _genuine(b, "FAM", "family", _old(b, ap, start), Label.NORMAL)
        b.txn(start - quiet, sender, account, b.uniform(dp.credit_amount), "NEFT")
        for _ in range(b.integer(dp.burst_credits)):
            when = start + days(b.rng.uniform(0, 14))
            b.txn(when, sender, account, b.uniform(dp.credit_amount), "IMPS")
