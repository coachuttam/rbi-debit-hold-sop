"""Background STR drafting: a case reaching REFERRED is drafted off the main flow (ADR-043).

The engine calls `on_transition`; the referral package is snapshotted at once (cheap,
consistent with the case at referral) and queued. One worker thread drafts in order
(the local Ollama serves one request at a time). Time-to-ready = wall-clock seconds
from queueing to a finished draft (queue wait + generation).
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from mule_sop.reporting.referral import ReferralPackage
from mule_sop.reporting.str_draft import Chat, Draft, StrSettings, draft_str
from mule_sop.workflow.engine import SopCase, State


@dataclass
class Ready:
    package: ReferralPackage
    draft: Draft
    queued_at: float
    ready_at: float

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
    ) -> None:
        self.build_package, self.settings, self.chat, self.limit = (
            build_package,
            settings,
            chat,
            limit,
        )
        self.jobs: queue.Queue[tuple[ReferralPackage, float]] = queue.Queue()
        self.ready: dict[str, Ready] = {}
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
                draft = draft_str(pkg, self.settings, self.chat)
                self.ready[pkg.case_id] = Ready(pkg, draft, queued_at, time.time())
            finally:
                self.jobs.task_done()

    def wait(self) -> None:
        """Block until every queued draft is ready."""
        self.jobs.join()
