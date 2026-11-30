"""Append-only audit store (F): SQLite, hash-chained, no updates or deletes (R12).

Every SOP transition, notice, timer action and grievance step is one row: actor,
event time (from the injected clock), action, JSON payload, SHA-256 of the payload,
and a chain hash over the previous row, so any edit breaks `verify()`. Triggers make
UPDATE and DELETE fail inside SQLite itself. Rows keep `retain_until` = hold date +
`records.retention_years` (R12). The file lives under outputs/ (git-ignored).

aml-pipeline's `audit_log` (JSON lines of analyst decisions, wall-clock time, a
"clear" command) does not fit these needs, so this is new (ADR-039).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from mule_sop.schemas import AuditEvent

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    case_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    payload TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    chain_hash TEXT NOT NULL,
    retain_until TEXT
);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
"""


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class AuditStore:
    """Append-only, hash-chained event store in one SQLite file (or in memory)."""

    def __init__(self, path: Path | str = ":memory:") -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path))
        self.db.executescript(SCHEMA)

    def append(
        self,
        case_id: str,
        ts: datetime,
        actor: str,
        action: str,
        payload: dict[str, Any],
        retain_until: datetime | None = None,
    ) -> AuditEvent:
        """Write one event; returns it with its payload hash."""
        body = json.dumps(payload, sort_keys=True, default=str)
        payload_hash = _hash(body)
        row = self.db.execute(
            "SELECT chain_hash, seq FROM events ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        previous, seq = (row[0], row[1]) if row else ("", 0)
        event_id = f"EV{seq + 1:08d}"
        chain = _hash(previous + event_id + ts.isoformat() + actor + action + payload_hash)
        self.db.execute(
            "INSERT INTO events (event_id, case_id, ts, actor, action, payload, payload_hash,"
            " chain_hash, retain_until) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (event_id, case_id, ts.isoformat(), actor, action, body, payload_hash, chain,
             retain_until.isoformat() if retain_until else None),
        )  # fmt: skip
        self.db.commit()
        return AuditEvent(
            event_id=event_id, case_id=case_id, ts=ts, actor=actor, action=action,
            payload_hash=payload_hash,
        )  # fmt: skip

    def events(self, case_id: str | None = None) -> list[dict[str, Any]]:
        """Rows in write order (optionally one case's)."""
        query = "SELECT event_id, case_id, ts, actor, action, payload, payload_hash FROM events"
        args: tuple[str, ...] = ()
        if case_id is not None:
            query, args = query + " WHERE case_id = ?", (case_id,)
        rows = self.db.execute(query + " ORDER BY seq", args).fetchall()
        keys = ["event_id", "case_id", "ts", "actor", "action", "payload", "payload_hash"]
        return [dict(zip(keys, r, strict=True)) | {"payload": json.loads(r[5])} for r in rows]

    def verify(self) -> bool:
        """Recompute every payload hash and the chain; False if anything was altered."""
        previous = ""
        rows = self.db.execute(
            "SELECT event_id, ts, actor, action, payload, payload_hash, chain_hash"
            " FROM events ORDER BY seq"
        ).fetchall()
        for event_id, ts, actor, action, payload, payload_hash, chain in rows:
            if _hash(payload) != payload_hash:
                return False
            if _hash(previous + event_id + ts + actor + action + payload_hash) != chain:
                return False
            previous = chain
        return True
