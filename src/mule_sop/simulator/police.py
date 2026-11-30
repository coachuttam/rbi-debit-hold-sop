"""Police (NCRP-CFCFRMS style) requests: a victim's reported debit into a mule ring."""

from __future__ import annotations

import pandas as pd

from mule_sop.simulator.builder import Builder, hours
from mule_sop.simulator.lifecycle import VictimCredit
from mule_sop.simulator.params import PoliceParams

POLICE_COLUMNS = [
    "request_id",
    "ring_id",
    "victim_acct",
    "first_mule_acct",
    "txn_id",
    "reported_amount",
    "txn_ts",
    "received_ts",
    "synthetic",
]


def police_requests(b: Builder, pp: PoliceParams, credits: list[VictimCredit]) -> pd.DataFrame:
    """Pick reporting victims per ring; each request is a start point for fund tracing."""
    rows = []
    for ring_id in sorted({c.ring_id for c in credits}):
        ring = [c for c in credits if c.ring_id == ring_id]
        count = min(len(ring), b.integer(pp.requests_per_ring))
        for pick in b.rng.choice(len(ring), size=count, replace=False):
            c = ring[int(pick)]
            rows.append(
                {
                    "request_id": b.new_id("REQ"),
                    "ring_id": ring_id,
                    "victim_acct": c.victim,
                    "first_mule_acct": c.mule,
                    "txn_id": c.txn_id,
                    "reported_amount": c.amount,
                    "txn_ts": c.ts,
                    "received_ts": c.ts + hours(b.uniform(pp.report_delay_hours)),
                    "synthetic": True,
                }
            )
    return pd.DataFrame(rows, columns=POLICE_COLUMNS)
