"""Typed detection settings, validated from `configs/detection.yaml` (model choices only)."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from mule_sop.config import load_yaml
from mule_sop.detection.behaviour import BehaviourSettings
from mule_sop.detection.evaluate import EvaluationSettings, RuleSettings
from mule_sop.detection.fusion import FusionSettings
from mule_sop.detection.reused import ReusedSettings
from mule_sop.detection.txn_detector import DetectorSettings
from mule_sop.detection.windows import WindowParams
from mule_sop.profile.check import ProfileSettings


class WindowSettings(BaseModel):
    open_date_days: list[int] = Field(min_length=1)
    asof_days: list[int] = Field(min_length=1)
    big_credit: float = Field(gt=0)
    round_unit: float = Field(gt=0)
    night_hours: tuple[int, int]

    def to_params(self) -> WindowParams:
        """The window feature settings in `windows.py` form."""
        return WindowParams(
            windows=tuple(self.open_date_days),
            asof_windows=tuple(self.asof_days),
            big_credit=self.big_credit,
            round_unit=self.round_unit,
            night_hours=self.night_hours,
        )


class PanelSettings(BaseModel):
    active_days: float = Field(gt=0)


class SplitSettings(BaseModel):
    train_days: int = Field(gt=0)
    test_group_share: float = Field(gt=0, lt=1)
    holdout_variants: list[str]


class SimulatedTrack(BaseModel):
    start: str
    span_days: float = Field(gt=0)


class IbmTrack(BaseModel):
    max_rows: int = Field(gt=0)


class TrackSettings(BaseModel):
    simulated: SimulatedTrack
    ibm: IbmTrack


class ConfirmSettings(BaseModel):
    """Pre-registered confirmatory GNN test on fresh seeds (ADR-044)."""

    test_seeds_from: int
    test_seeds_to: int
    claim_budget: float = Field(gt=0, lt=1)
    bootstrap_draws: int = Field(gt=0)
    bootstrap_seed: int

    @property
    def test_seeds(self) -> list[int]:
        return list(range(self.test_seeds_from, self.test_seeds_to + 1))


class PoweredSettings(ConfirmSettings):
    """Pre-registered powered GNN evaluation (ADR-044)."""

    weight: float


class GnnFusionSettings(BaseModel):
    """GNN added to IBM-track fusion with one weight tuned on separate seeds (ADR-044)."""

    scores_file: str
    column: str
    tuning_seeds: list[int]
    test_seeds: list[int]
    weight_grid: list[float]
    tune_budget: float = Field(gt=0, lt=1)
    powered: PoweredSettings
    confirm: ConfirmSettings


class DetectionParams(BaseModel):
    """All detection settings; see the YAML for the reason behind each."""

    seed: int
    windows: WindowSettings
    reused: ReusedSettings
    profile: ProfileSettings
    panel: PanelSettings
    split: SplitSettings
    behaviour: BehaviourSettings
    fusion: FusionSettings
    rules: RuleSettings
    evaluation: EvaluationSettings
    transaction_detector: DetectorSettings
    tracks: TrackSettings
    gnn_fusion: GnnFusionSettings


def load_detection_params(path: Path = Path("configs/detection.yaml")) -> DetectionParams:
    """Load and validate detection settings from YAML."""
    return DetectionParams.model_validate(load_yaml(path))
