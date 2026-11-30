"""IBM AML transactions in this project's transaction format.

The laptop sample is graph-aware (ADR-016): seed accounts (laundering-pattern members
plus random normal accounts) and their 1-hop counterparties, with every transaction
that touches one of them over the whole file, capped at `local_max_rows`. The CSV is
read in place in chunks and never copied into this repo (ADR-008).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pandas as pd

from mule_sop.config import Settings
from mule_sop.simulator.builder import TXN_COLUMNS
from mule_sop.simulator.params import SampleParams

ENDS = ["from_bank", "from_account", "to_bank", "to_account"]


def to_transactions(frame: pd.DataFrame) -> pd.DataFrame:
    """Map aml-pipeline's IBM frame to TXN_COLUMNS.

    Account ids use aml-pipeline's "bank/account" form (src/data.py `account_names`)
    so they join with its evidence and the GNN export. `txn_id` is `IBM-<EdgeID>`.
    """
    out = pd.DataFrame(
        {
            "txn_id": "IBM-" + frame["edge_id"].astype(str),
            "ts": pd.to_datetime(frame["timestamp"]),
            "from_acct": frame["from_bank"].astype(str) + "/" + frame["from_account"].astype(str),
            "to_acct": frame["to_bank"].astype(str) + "/" + frame["to_account"].astype(str),
            "amount": frame["amount_paid"].astype(float),
            "channel": frame["payment_format"].astype(str),
            "is_laundering": frame["is_laundering"].astype(int),
            "synthetic": False,
        }
    )
    return out[TXN_COLUMNS]


def _chunks(path: Path, columns: list[str], chunk_rows: int) -> Iterator[pd.DataFrame]:
    """The raw CSV in chunks; the index is the raw row number (aml-pipeline's edge_id)."""
    from mule_sop._compat.pipeline import COLUMN_NAMES

    reader = pd.read_csv(
        path, header=0, names=COLUMN_NAMES, usecols=columns, dtype=str, chunksize=chunk_rows
    )
    offset = 0
    for chunk in reader:
        chunk.index = pd.RangeIndex(offset, offset + len(chunk))
        offset += len(chunk)
        yield chunk


def _ends(chunk: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Sender and receiver ids in aml-pipeline's "bank/account" form."""
    return (
        chunk["from_bank"] + "/" + chunk["from_account"],
        chunk["to_bank"] + "/" + chunk["to_account"],
    )


def _degrees(path: Path, chunk_rows: int) -> pd.Series:
    """Transactions per account over the whole file."""
    degree = pd.Series(dtype="int64")
    for chunk in _chunks(path, ENDS, chunk_rows):
        src, dst = _ends(chunk)
        counts = pd.concat([src, dst]).value_counts()
        degree = degree.add(counts, fill_value=0).astype("int64")
    return degree


def _neighbours(path: Path, pool: set[str], chunk_rows: int) -> dict[str, set[str]]:
    """Counterparties of every pool account."""
    pairs = []
    for chunk in _chunks(path, ENDS, chunk_rows):
        src, dst = _ends(chunk)
        out = pd.DataFrame({"a": src, "b": dst})
        back = pd.DataFrame({"a": dst, "b": src})
        both = pd.concat([out, back], ignore_index=True)
        pairs.append(both[both["a"].isin(pool)])
    found = pd.concat(pairs, ignore_index=True).drop_duplicates()
    return {str(a): set(group) for a, group in found.groupby("a")["b"]}


def choose_accounts(
    degree: pd.Series,
    laundering: list[str],
    normal: list[str],
    neighbours: dict[str, set[str]],
    max_rows: int,
    params: SampleParams,
) -> set[str]:
    """Greedy fill: each seed brings itself and its non-hub counterparties.

    An account's cost is its degree, so the rows that touch the chosen set can never
    exceed `max_rows`. Laundering seeds fill `laundering_share` of the budget first,
    then normal seeds fill the rest. Seeds are tried in the given (shuffled) order.
    """
    chosen: set[str] = set()
    used = 0
    for seeds, limit in ((laundering, max_rows * params.laundering_share), (normal, max_rows)):
        for seed in seeds:
            near = {n for n in neighbours.get(seed, set()) if degree.get(n, 0) <= params.hub_degree}
            new = ({seed} | near) - chosen
            cost = int(degree.reindex(list(new)).fillna(0).sum())
            if used + cost <= limit:
                chosen |= new
                used += cost
    return chosen


def laundering_accounts(patterns_file: Path) -> set[str]:
    """Every account in IBM's laundering-pattern file, via aml-pipeline `read_patterns`."""
    from mule_sop._compat.pipeline import read_patterns

    keys = read_patterns(patterns_file)
    return {f"{k[1]}/{k[2]}" for k in keys} | {f"{k[3]}/{k[4]}" for k in keys}


def graph_sample(
    path: Path, laundering: set[str], max_rows: int, params: SampleParams, seed: int
) -> pd.DataFrame:
    """IBM rows touching a seeded, graph-aware account sample (aml-pipeline columns)."""
    from mule_sop._compat.pipeline import COLUMN_NAMES

    rng = np.random.default_rng(seed)
    degree = _degrees(path, params.chunk_rows)
    eligible = degree[degree <= params.hub_degree].index
    bad = sorted(set(eligible) & laundering)
    good = sorted(set(eligible) - laundering)
    bad = [bad[i] for i in rng.permutation(len(bad))[: params.pool_size]]
    good = [good[i] for i in rng.permutation(len(good))[: params.pool_size]]
    neighbours = _neighbours(path, set(bad) | set(good), params.chunk_rows)
    chosen = choose_accounts(degree, bad, good, neighbours, max_rows, params)
    kept = []
    for chunk in _chunks(path, COLUMN_NAMES, params.chunk_rows):
        src, dst = _ends(chunk)
        kept.append(chunk[src.isin(chosen) | dst.isin(chosen)])
    frame = pd.concat(kept).rename_axis("edge_id").reset_index()
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], format="%Y/%m/%d %H:%M")
    frame["amount_paid"] = frame["amount_paid"].astype(float)
    frame["is_laundering"] = frame["is_laundering"].astype(int)
    return frame


def load_ibm_sample(settings: Settings, params: SampleParams, seed: int) -> pd.DataFrame:
    """The graph-aware local IBM sample in this project's transaction format."""
    laundering = laundering_accounts(settings.local_ibm_patterns)
    cap = min(settings.local_max_rows, params.max_rows or settings.local_max_rows)
    frame = graph_sample(settings.local_ibm_csv, laundering, cap, params, seed)
    return to_transactions(frame)
