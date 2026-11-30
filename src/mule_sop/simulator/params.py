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


class BaseParams(BaseModel):
    ibm_laundering_as_mule: bool = True
    sample: SampleParams = SampleParams()


class AccountParams(BaseModel):
    genuine_age_days: Range
    household_device_share: Share
    account_types: dict[str, float]
    occupations: dict[str, Occupation]


class MuleParams(BaseModel):
    n_rings: int = Field(ge=0)
    ring_size: Range
    occupation_weights: dict[str, float]
    income_scale: float = Field(gt=0)
    open_before_start_days: Range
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


class StudentParams(BaseModel):
    count: int = Field(ge=0)
    open_before_start_days: Range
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
    months: int = Field(gt=0)
    salary_amount: Range
    debits_per_month: Range
    spend_share: Range


class LookalikeParams(BaseModel):
    window_days: int = Field(gt=0)
    students: StudentParams
    merchants: MerchantParams
    salary: SalaryParams


class DormantParams(BaseModel):
    count: int = Field(ge=0)
    dormant_days: Range
    burst_credits: Range
    credit_amount: Range


class NoiseParams(BaseModel):
    jitter_minutes: float = Field(ge=0)
    dormant_then_active: DormantParams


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
    lookalikes: LookalikeParams
    noise: NoiseParams
    police: PoliceParams
    baf: BafParams = BafParams()


def load_params(path: Path) -> SimulatorParams:
    """Load and validate simulator parameters from YAML."""
    return SimulatorParams.model_validate(load_yaml(path))
