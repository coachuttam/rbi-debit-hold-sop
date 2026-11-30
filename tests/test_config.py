"""Settings and YAML loading."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from mule_sop.config import LOCAL_ROW_LIMIT, Settings, load_yaml


def test_local_rows_capped_at_laptop_limit() -> None:
    with pytest.raises(ValidationError):
        Settings(local_max_rows=LOCAL_ROW_LIMIT + 1)


def test_load_yaml_rejects_non_mapping(tmp_path: Path) -> None:
    path = tmp_path / "x.yaml"
    path.write_text("- a\n- b\n")
    with pytest.raises(ValueError):
        load_yaml(path)


def test_policy_file_loads() -> None:
    assert "timers" in load_yaml(Path("configs/policy/india_rbi_2026.yaml"))
