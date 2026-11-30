"""Append-only, hash-chained audit store (F, R12)."""

import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from mule_sop.workflow.audit import AuditStore

T = datetime(2022, 9, 1, 10)


def test_append_and_read_back(tmp_path: Path) -> None:
    store = AuditStore(tmp_path / "audit.sqlite")
    ev = store.append("C1", T, "maker:analyst-1", "PROPOSED", {"amount": 5000.0})
    store.append("C2", T, "system", "FLAGGED", {})
    assert len(ev.payload_hash) == 64 and ev.event_id == "EV00000001"
    rows = store.events("C1")
    assert [r["action"] for r in rows] == ["PROPOSED"] and rows[0]["payload"] == {"amount": 5000.0}
    assert store.verify()


def test_updates_and_deletes_are_refused() -> None:
    store = AuditStore()
    store.append("C1", T, "system", "FLAGGED", {"x": 1})
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        store.db.execute("UPDATE events SET action = 'RELEASED'")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        store.db.execute("DELETE FROM events")


def test_tampering_breaks_the_chain() -> None:
    store = AuditStore()
    for i in range(3):
        store.append("C1", T, "system", f"STEP{i}", {"i": i})
    store.db.execute("DROP TRIGGER events_no_update")  # an attacker with file access
    store.db.execute("UPDATE events SET payload = '{\"i\": 99}' WHERE event_id = 'EV00000002'")
    assert not store.verify()
