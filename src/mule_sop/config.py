"""Settings from `.env` plus YAML loading.

Paths and the seed come from the environment (`.env`, see `.env.example`), never from
code. Local runs read a capped sample of IBM HI-Small in place from the read-only
aml-gnn-transfer checkout; it is never copied into this repo (DATA.md, ADR-008).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_ROW_LIMIT = 200_000  # laptop cap (8 GB RAM); graph-aware sample, ADR-016


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class Settings(BaseSettings):
    """Environment-driven settings. Every field can be set in `.env`."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ibm_aml_dir: Path = Path("data/ibm-aml")
    baf_dir: Path = Path("data/baf")
    output_dir: Path = Path("outputs")
    # Local sample: read in place, read-only, never copied (ADR-008).
    local_ibm_csv: Path = Path.home() / "aml-gnn-transfer/data/Small_HI/HI-Small_Trans.csv"
    local_ibm_patterns: Path = Path.home() / "aml-gnn-transfer/data/Small_HI/HI-Small_Patterns.txt"
    local_max_rows: int = Field(default=200_000, gt=0, le=LOCAL_ROW_LIMIT)
    policy_file: Path = Path("configs/policy/india_rbi_2026.yaml")
    simulator_file: Path = Path("configs/simulator.yaml")
    ollama_host: str = "http://localhost:11434"  # local only (ADR-004): case data never leaves
    ollama_model: str = "llama3.1:8b"
    seed: int = 42

    @field_validator("ollama_host")
    @classmethod
    def _local_ollama(cls, value: str) -> str:
        """Refuse a non-local Ollama: drafts carry case data, which stays on this machine."""
        host = urlparse(value if "://" in value else f"http://{value}").hostname
        if host not in LOCAL_HOSTS:
            raise ValueError(f"OLLAMA_HOST must be local ({', '.join(sorted(LOCAL_HOSTS))}), "
                             f"got {host!r} (ADR-004)")  # fmt: skip
        return value


def load_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML mapping; raise if the file is not a mapping."""
    with Path(path).open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must hold a YAML mapping")
    return data
