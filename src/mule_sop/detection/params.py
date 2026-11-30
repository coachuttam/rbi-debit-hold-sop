"""Typed detection settings, validated from `configs/detection.yaml` (model choices only)."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from mule_sop.config import load_yaml
from mule_sop.detection.reused import ReusedSettings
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


class DetectionParams(BaseModel):
    """All detection settings; see the YAML for the reason behind each."""

    seed: int
    windows: WindowSettings
    reused: ReusedSettings
    profile: ProfileSettings


def load_detection_params(path: Path = Path("configs/detection.yaml")) -> DetectionParams:
    """Load and validate detection settings from YAML."""
    return DetectionParams.model_validate(load_yaml(path))
