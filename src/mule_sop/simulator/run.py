"""Run the mule lifecycle simulator: `python -m mule_sop.simulator.run`.

Reads a capped IBM sample (laptop) and writes accounts, transactions, labels and
police requests as zstd Parquet under `$OUTPUT_DIR/sim/` (DATA.md). The seed is
`seed` in `configs/simulator.yaml`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from mule_sop.config import Settings
from mule_sop.simulator.accounts import build_accounts
from mule_sop.simulator.builder import TXN_COLUMNS, Builder
from mule_sop.simulator.lifecycle import add_layering, inject_rings
from mule_sop.simulator.lookalikes import (
    add_dormant_then_active,
    add_merchants,
    add_salary,
    add_students,
    add_synthetic_normals,
)
from mule_sop.simulator.params import SimulatorParams, load_params
from mule_sop.simulator.police import police_requests


@dataclass
class SimResult:
    """The simulator tables; `taint` is the tracing ground truth (ADR-035)."""

    accounts: pd.DataFrame
    transactions: pd.DataFrame
    labels: pd.DataFrame
    police_requests: pd.DataFrame
    taint: pd.DataFrame


def data_span_days(base: pd.DataFrame, start: pd.Timestamp) -> float:
    """Days from `start` to the base data's 99th-percentile timestamp (skips the thin tail)."""
    end = pd.Timestamp(base["ts"].sort_values().iloc[int(0.99 * (len(base) - 1))])
    return max(1.0, float(np.ceil((end - start) / pd.Timedelta(days=1))))


def simulate(
    base: pd.DataFrame,
    params: SimulatorParams,
    start: pd.Timestamp | None = None,
    span_days: float | None = None,
) -> SimResult:
    """Inject mules, look-alikes, noise and police requests into `base` transactions.

    Injected activity lands in [start, start + span_days) (ADR-017); both default to
    the base data's own span.
    """
    if start is None or span_days is None:
        if base.empty:
            raise ValueError("start and span_days are required when there is no base data")
        start = start or pd.Timestamp(base["ts"].min()).normalize()
        span_days = span_days or data_span_days(base, start)
    rng = np.random.default_rng(params.seed)
    b = Builder(rng, params.noise.jitter_minutes)
    credits = inject_rings(b, params.mules, params.accounts, start, span_days)
    add_students(b, params.lookalikes, params.accounts, start, span_days)
    add_merchants(b, params.lookalikes, params.accounts, start, span_days)
    add_salary(b, params.lookalikes, params.accounts, start, span_days)
    add_dormant_then_active(b, params.noise.dormant_then_active, params.accounts, start, span_days)
    add_synthetic_normals(b, params.noise.synthetic_normals, params.accounts, start, span_days)
    merchants = sorted(a for a, spec in b.specs.items() if spec.role in ("merchant", "shop"))
    add_layering(b, params.layering, params.mules, params.accounts, merchants)
    requests = police_requests(b, params.police, credits)
    parts = [frame for frame in (base[TXN_COLUMNS], b.transactions()) if not frame.empty]
    txns = pd.concat(parts, ignore_index=True)
    txns = txns.sort_values(["ts", "txn_id"], kind="stable").reset_index(drop=True)
    accounts, labels = build_accounts(
        txns, b.specs, params.accounts, rng, params.base.ibm_laundering_as_mule
    )
    return SimResult(accounts, txns, labels, requests, b.taint_table())


def write(result: SimResult, folder: Path) -> None:
    """Write each table as zstd Parquet."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("accounts", "transactions", "labels", "police_requests", "taint"):
        frame: pd.DataFrame = getattr(result, name)
        frame.to_parquet(folder / f"{name}.parquet", compression="zstd", index=False)


def main() -> None:
    """Simulate on the local capped IBM sample and write the outputs."""
    from mule_sop.simulator.ibm import load_ibm_sample

    settings = Settings()
    params = load_params(settings.simulator_file)
    result = simulate(load_ibm_sample(settings, params.base.sample, params.seed), params)
    write(result, settings.output_dir / "sim")
    counts = result.labels["label"].value_counts().to_dict()
    print(f"txns={len(result.transactions)} accounts={len(result.accounts)} labels={counts}")


if __name__ == "__main__":
    main()
