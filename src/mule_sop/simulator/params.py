"""Typed simulator parameters, validated from `configs/simulator.yaml`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from mule_sop.config import load_yaml


def _ordered(pair: tuple[float, float]) -> tuple[float, float]:
    if pair[0] > pair[1]:
        raise ValueError(f"range low > high: {pair}")
    return pair


Range = Annotated[tuple[float, float], AfterValidator(_ordered)]
Share = Annotated[float, Field(ge=0, le=1)]


class Occupation(BaseModel):
    share: Share
    income_median: float = Field(gt=0)
    income_sigma: float = Field(ge=0)


class SampleParams(BaseModel):
    """Graph-aware laptop sample of IBM HI-Small (ADR-016)."""

    laundering_share: Share = 0.5  # share of the row budget spent on laundering-pattern seeds
    hub_degree: int = Field(default=500, gt=0)  # accounts with more txns are never expanded
    pool_size: int = Field(default=5_000, gt=0)  # candidate seeds of each kind
    chunk_rows: int = Field(default=500_000, gt=0)  # CSV rows read at a time
    max_rows: int | None = Field(default=None, gt=0)  # IBM row cap below LOCAL_MAX_ROWS


class BaseParams(BaseModel):
    ibm_laundering_as_mule: bool = True
    sample: SampleParams = SampleParams()


class AccountParams(BaseModel):
    genuine_age_days: Range
    new_genuine_share: Share = 0.0
    new_genuine_age_days: Range = (0.0, 30.0)
    opening_balance_months: Range = (0.5, 3.0)  # genuine balance = declared monthly income x this
    household_device_share: Share
    account_types: dict[str, float]
    occupations: dict[str, Occupation]


class MuleParams(BaseModel):
    n_rings: int = Field(ge=0)
    ring_size: Range
    occupation_weights: dict[str, float]
    income_scale: float = Field(gt=0)
    first_credit_span_share: Share  # first big credits land in this leading share of the data span
    old_account_share: Share  # mules on old dormant accounts instead of new ones
    old_account_age_days: Range
    quiet_period_days: Range
    fan_in_senders: Range
    fan_in_amount: Range
    fan_in_span_hours: Range
    pass_through_hours: Range
    drain_fraction: Range
    chain_prob: Share
    beneficiaries_per_ring: Range
    shared_device_prob: Share
    channels: list[str]
    variants: dict[str, float]  # per-ring typology: fast, slow_drain
    slow_drain_days: Range  # slow_drain: money leaves over this many days
    slow_drain_debits: Range  # slow_drain: number of outgoing debits
    opening_balance: Range = (0.0, 2000.0)  # chain accounts start nearly empty


class LayeringParams(BaseModel):
    """Beneficiary -> layer accounts -> genuine merchants (ADR-035)."""

    share: Share  # beneficiaries that layer at all
    forward_share: Range  # share of held tainted money passed on at each hop
    hops: Range  # layer accounts after the beneficiary
    hop_delay_hours: Range
    merchant_payments: Range  # small payments from the last layer to genuine merchants
    merchant_amount: Range


class StudentParams(BaseModel):
    count: int = Field(ge=0)
    family_senders: Range
    credits: Range
    credit_amount: Range
    spend_share: Range


class MerchantParams(BaseModel):
    count: int = Field(ge=0)
    payers: Range
    payment_amount: Range
    settle_every_days: int = Field(gt=0)
    settle_share: Range


class SalaryParams(BaseModel):
    count: int = Field(ge=0)
    salary_amount: Range
    debits_per_month: Range
    spend_share: Range


class LookalikeParams(BaseModel):
    new_account_share: Share  # students and merchants opened just before or inside the data span
    new_open_days: Range  # their opening day relative to the data start (negative = before)
    students: StudentParams
    merchants: MerchantParams
    salary: SalaryParams


class DormantParams(BaseModel):
    count: int = Field(ge=0)
    dormant_days: Range
    burst_credits: Range
    credit_amount: Range


class SyntheticNormalParams(BaseModel):
    """Ordinary simulated customers on the same channels as mules (ADR-027)."""

    count: int = Field(ge=0)
    new_share: Share  # opened 0-30 days before the data start, like new base customers
    credits: Range  # salary / family / transfer credits in the span
    credit_amount: Range
    debits: Range  # spending and transfers out in the span
    debit_amount: Range
    p2p_share: Share  # share of debits that go to another simulated customer
    collector_share: Share  # customers who collect small amounts from several friends
    collect_from: Range  # how many friends pay a collector
    collect_amount: Range
    counterparties: int = Field(gt=0)  # pool of shops and payers shared by all customers


class NoiseParams(BaseModel):
    jitter_minutes: float = Field(ge=0)
    dormant_then_active: DormantParams
    synthetic_normals: SyntheticNormalParams


class PoliceParams(BaseModel):
    requests_per_ring: Range
    report_delay_hours: Range


class BafParams(BaseModel):
    enabled: bool = False


class SimulatorParams(BaseModel):
    """All simulator parameters; see the YAML for the assumption behind each."""

    seed: int
    base: BaseParams = BaseParams()
    accounts: AccountParams
    mules: MuleParams
    layering: LayeringParams
    lookalikes: LookalikeParams
    noise: NoiseParams
    police: PoliceParams
    baf: BafParams = BafParams()


def load_params(path: Path) -> SimulatorParams:
    """Load and validate simulator parameters from YAML."""
    return SimulatorParams.model_validate(load_yaml(path))
