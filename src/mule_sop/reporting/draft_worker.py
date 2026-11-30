"""Background STR drafting: a case reaching REFERRED is drafted off the main flow (ADR-043).

The engine calls `on_transition`; the referral package is snapshotted at once (cheap,
consistent with the case at referral) and queued. One worker thread drafts in order
(the local Ollama serves one request at a time). Time-to-ready = wall-clock seconds
from queueing to a finished draft (queue wait + generation).

With `checkpoint` set, each finished draft is saved as `<case_id>.json` (atomic write);
a rerun restores a case instead of redrafting it when its saved package and draft
settings (model, prompt, context) are identical, so an interrupted evaluation resumes
where it stopped. `on_ready` runs as each case finishes, to write its outputs at once.
"""

from __future__ import annotations

import json
import os
import queue
import threading
import time
import traceback
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from mule_sop.reporting.referral import ReferralPackage
from mule_sop.reporting.str_draft import Chat, Draft, StrSettings, draft_str
from mule_sop.workflow.engine import SopCase, State


@dataclass
class Ready:
    package: ReferralPackage
    draft: Draft
    queued_at: float
    ready_at: float
    resumed: bool = False  # restored from a checkpoint, not drafted in this run

    @property
    def time_to_ready(self) -> float:
        return self.ready_at - self.queued_at


class DraftWorker:
    """Drafts referred cases in the background, in arrival order."""

    def __init__(
        self,
        build_package: Callable[[SopCase], ReferralPackage],
        settings: StrSettings,
        chat: Chat | None,
        limit: int | None = None,
        checkpoint: Path | None = None,
        on_ready: Callable[[Ready], None] | None = None,
    ) -> None:
        self.build_package, self.settings, self.chat, self.limit = (
            build_package,
            settings,
            chat,
            limit,
        )
        self.jobs: queue.Queue[tuple[ReferralPackage, float]] = queue.Queue()
        self.ready: dict[str, Ready] = {}
        self.checkpoint, self.on_ready = checkpoint, on_ready
        if checkpoint is not None:
            checkpoint.mkdir(parents=True, exist_ok=True)
        self.queued = 0
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def on_transition(self, case: SopCase, before: State, after: State) -> None:
        """Engine listener: queue a draft when a case is referred to the police."""
        if after != State.REFERRED or (self.limit is not None and self.queued >= self.limit):
            return
        self.queued += 1
        self.jobs.put((self.build_package(case), time.time()))

    def _run(self) -> None:
        while True:
            pkg, queued_at = self.jobs.get()
            try:
                r = self._restore(pkg)
                if r is None:
                    draft = draft_str(pkg, self.settings, self.chat)
                    r = Ready(pkg, draft, queued_at, time.time())
                    self._save(r)
                self.ready[pkg.case_id] = r
                if self.on_ready is not None:
                    self.on_ready(r)
            except Exception:  # keep the worker alive; a rerun redrafts the missing case
                traceback.print_exc()
            finally:
                self.jobs.task_done()

    def _path(self, case_id: str) -> Path | None:
        return None if self.checkpoint is None else self.checkpoint / f"{case_id}.json"

    def _save(self, r: Ready) -> None:
        path = self._path(r.package.case_id)
        if path is not None:
            save_json(
                path,
                {
                    "settings": self.settings.model_dump(mode="json"),
                    "package": r.package.model_dump(mode="json"),
                    "draft": asdict(r.draft),
                    "time_to_ready": r.time_to_ready,
                },
            )

    def _restore(self, pkg: ReferralPackage) -> Ready | None:
        path = self._path(pkg.case_id)
        if path is None or not path.exists():
            return None
        saved = json.loads(path.read_text())
        same = saved.get("settings") == self.settings.model_dump(mode="json")
        if not same or saved["package"] != pkg.model_dump(mode="json"):
            return None  # the case or the draft settings changed: draft it again
        return Ready(pkg, Draft(**saved["draft"]), 0.0, saved["time_to_ready"], resumed=True)

    def wait(self) -> None:
        """Block until every queued draft is ready."""
        self.jobs.join()


def save_json(path: Path, data: Any) -> None:
    """Write JSON atomically, so a crash never leaves a half-written checkpoint."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, default=str))
    os.replace(tmp, path)
