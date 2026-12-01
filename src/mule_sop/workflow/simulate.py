"""90-day SOP simulation over one simulated world (ADR-040): `python -m mule_sop.workflow.simulate`.

Inputs per seed, from the same simulated transactions:
- police flow: every police request, traced with the default rule when received
  (tracing `HoldProposal`s; likely-innocent ones are reviewed and rejected);
- bank flow: the frozen detection model's alerts (top `detection_budget` of active
  accounts per test day, mules subsampled to the evaluation's ~0.2% prevalence so false
  positives reach the SOP); proposed hold = min(balance, credits in the last 3 days).

Synthetic behaviour (customer replies, EDD outcomes, police directions, grievances)
comes from configs/workflow_sim.yaml; every SOP deadline comes from the policy file.
The engine and grievance tracker run on an injected clock with a start-of-day job.
"""

from __future__ import annotations

import heapq
import json
import time
import zlib
from collections.abc import Callable
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd

from mule_sop.config import Settings, load_yaml
from mule_sop.detection.dataset import assign_split, build_panel, score_dates
from mule_sop.detection.evaluate import flag, subsample_mules
from mule_sop.detection.params import load_detection_params
from mule_sop.detection.reused import transaction_features
from mule_sop.detection.run import add_transaction_scores, score_panel
from mule_sop.reporting.notices import load_bank, render_notice
from mule_sop.schemas import HoldProposal, Label
from mule_sop.simulator.builder import TXN_COLUMNS
from mule_sop.simulator.params import SimulatorParams, load_params
from mule_sop.simulator.run import SimResult, simulate
from mule_sop.tracing.hold import hold_proposals, hold_scope, load_tracing_params
from mule_sop.tracing.ledger import Ledger, build_ledger
from mule_sop.tracing.trace import trace
from mule_sop.workflow.audit import AuditStore
from mule_sop.workflow.calendar import ManualClock, next_working_day_end
from mule_sop.workflow.engine import HELD, OpsSettings, SopEngine, SopError, State, load_ops
from mule_sop.workflow.grievance import GrievanceTracker
from mule_sop.workflow.policy import Policy, load_policy

CONFIG = Path("configs/workflow_sim.yaml")
PoliceItem = tuple[datetime, str, list[HoldProposal]]


def police_feed(sim: SimResult, ledger: Ledger, settings: Settings) -> list[PoliceItem]:
    """(received time, request id, proposals) per police request, default tracing rule."""
    p = load_tracing_params()
    scope = hold_scope(settings.policy_file)
    opened = dict(zip(sim.accounts["account_id"], sim.accounts["open_date"], strict=True))
    out = []
    for req in sim.police_requests.to_dict("records"):
        until = pd.Timestamp(str(req["received_ts"]))
        reported = float(str(req["reported_amount"]))
        result = trace(ledger, str(req["txn_id"]), reported, until, p.trace_settings())
        request_id = str(req["request_id"])
        holds = hold_proposals(result, ledger, opened, request_id, until, p, scope)
        out.append((until.to_pydatetime(), request_id, holds))
    return out


def bank_feed(
    sim: SimResult, seed: int, start: pd.Timestamp, span: float, budget: float
) -> pd.DataFrame:
    """First alert per account from the frozen detection model (fused score, test days)."""
    det = load_detection_params().model_copy(update={"seed": seed})
    dates = score_dates(start, span)
    cutoff = start + pd.Timedelta(days=det.transaction_detector.fit_days)
    per_txn = transaction_features(sim.transactions, det.reused)
    panel = build_panel(sim.transactions, sim.accounts, sim.labels, dates, det, per_txn)
    panel = assign_split(panel, dates, det.split, det.seed)
    panel, _ = add_transaction_scores(panel, per_txn, dates, cutoff, det)
    test, _ = score_panel(panel, cutoff, det)
    # same test prevalence as the frozen evaluation (ADR-033): alerts include false positives
    test = subsample_mules(test, det.evaluation.test_mule_share, seed)
    alerts = flag(test, "fused_score", budget).sort_values("score_date")
    cols = ["account_id", "score_date", "fused_score", "credit_sum_3d_asof", "profile_reason"]
    first: pd.DataFrame = alerts.drop_duplicates("account_id")[cols]
    return first


def keyed_rng(seed: int, case_id: str, purpose: str, extra: str = "") -> np.random.Generator:
    """Common random numbers (ADR-050): one generator per (seed, case, purpose), so a case's
    customer reply, EDD result and police direction don't depend on event timing or on the
    order other cases drew in. Rule changes and the reminder on/off comparison then see the
    same draws for the same case."""
    key = zlib.crc32(f"{case_id}|{purpose}|{extra}".encode())
    return np.random.default_rng([seed, key])


def _uniform_days(rng: np.random.Generator, key: list[float]) -> timedelta:
    return timedelta(days=float(rng.uniform(key[0], key[1])))


def draw_reply(
    rng: np.random.Generator, probs: dict[str, float], cfg: dict[str, Any], window: timedelta
) -> tuple[str, timedelta]:
    """The customer's reply and its delay. Every draw is taken up front, so turning the
    reminders on or off only changes what they act on (none -> reply, late -> on time),
    never the underlying draws (common random numbers for ADR-042's comparison)."""
    weights = np.array(list(probs.values()), dtype=float)
    kind = str(rng.choice(list(probs), p=weights / weights.sum()))
    delay = _uniform_days(rng, cfg["reply_day"])
    rem = cfg["reminders"]
    replied = {k: v for k, v in probs.items() if k != "none"}
    w = np.array(list(replied.values()), dtype=float)
    prompted_kind = str(rng.choice(list(replied), p=w / w.sum()))
    prompted_delay = _uniform_days(rng, rem["reply_day"])
    u_reply, u_on_time = rng.random(), rng.random()
    if rem["enabled"]:  # day-4/6 reminders nudge some customers (ADR-042)
        if kind == "none" and u_reply < rem["none_to_reply"]:
            kind, delay = prompted_kind, prompted_delay
        elif kind != "none" and delay > window and u_on_time < rem["late_to_on_time"]:
            delay = prompted_delay
    return kind, delay


class Simulation:
    """One seed's 90-day run: scheduled actions on an injected clock."""

    def __init__(
        self,
        cfg: dict[str, Any],
        policy: Policy,
        seed: int,
        ledger: Ledger,
        labels: pd.Series,
        audit_path: Path,
        ops: OpsSettings | None = None,
        late_share: float = 0.0,
    ) -> None:
        self.cfg, self.policy, self.ledger, self.labels = cfg, policy, ledger, labels
        self.late_share = late_share  # stress run: share of staff actions made late (ADR-041)
        self.responses: dict[str, str] = {}  # case -> none / genuine / partial (+ ":late")
        self.rng = np.random.default_rng(seed)  # timing-only draws (staff, stress lateness)
        self.seed = seed
        self.clock = ManualClock(datetime.fromisoformat(cfg["start"]))
        if audit_path.exists():  # keep the previous run's store; never edit one
            audit_path.replace(audit_path.with_suffix(".prev.sqlite"))
        self.audit = AuditStore(audit_path)
        self.engine = SopEngine(policy, self.clock, self.audit, self._balance, ops)
        within = timedelta(hours=ops.escalate_within_hours) if ops else None
        self.grievances = GrievanceTracker(policy, self.clock, self.audit, within)
        self.bank = load_bank()
        self.queue: list[tuple[datetime, int, Callable[[], None]]] = []
        self._seq = 0
        self._followed: set[str] = set()
        self._alerts_seen: set[tuple[str, str]] = set()
        self.sources: dict[str, list[dict[str, Any]]] = {}  # case -> what led to it (Step 7)
        self.cut_by_cap = 0.0  # ₹ proposed but not placed: ledger total <= balance (ADR-046)
        self.lines_over_balance = 0  # later complaints finding earlier lines above the balance

    # -- plumbing -----------------------------------------------------------------------
    def _balance(self, account: str, when: datetime) -> float:
        return self.ledger.balance_at(account, pd.Timestamp(when))

    def at(self, when: datetime, action: Callable[[], None]) -> None:
        self._seq += 1
        heapq.heappush(self.queue, (when, self._seq, action))

    def days(self, key: list[float]) -> timedelta:
        return timedelta(days=float(self.rng.uniform(key[0], key[1])))

    def group(self, account: str) -> str:
        return "mule" if self.labels.get(account) == Label.MULE.value else "genuine"

    def late(self, when: datetime) -> datetime:
        """A staff action, made late by 3-10 days in the stress run."""
        if self.late_share > 0 and self.rng.random() < self.late_share:
            return when + self.days([3.0, 10.0])
        return when

    def staff(self, key: str) -> str:
        return str(self.cfg["staff"][key])

    def _approve_later(self, case_id: str, source: str, review_flag: bool) -> None:
        low, high = self.cfg["staff"]["approve_after_hours"]
        delay = timedelta(hours=float(self.rng.uniform(low, high)))
        self.at(self.clock.now() + delay, partial(self.check, case_id, source, review_flag))

    # -- intake ---------------------------------------------------------------------------
    def police(self, request_id: str, proposals: list[HoldProposal]) -> None:
        acc = self.cfg["account_scope"]
        for prop in proposals:
            digital = bool(self.rng.random() < self.cfg["digital_contact_share"])
            details = {"confidence": prop.confidence}
            case = self.engine.flag(
                prop.account_id, "police", request_id, "system:ncrp", details, digital,
                prop.confidence,
            )  # fmt: skip
            whole = (
                prop.confidence >= acc["min_confidence"]
                and len(prop.trace_path) == 1
                and self.rng.random() < acc["share"]
            )
            scope: Literal["amount", "account"] | None = "account" if whole else None
            why = "first-hop mule at full confidence" if whole else None
            try:
                self.engine.propose(
                    case.case_id, self.staff("maker"), prop.amount, request_id, prop.reasons,
                    scope, why,
                )  # fmt: skip
            except SopError:
                continue
            self.sources.setdefault(case.case_id, []).append(
                {"kind": "police", "request_id": request_id, "amount": prop.amount,
                 "confidence": prop.confidence, "trace_path": prop.trace_path,
                 "reasons": prop.reasons}
            )  # fmt: skip
            self._approve_later(case.case_id, request_id, prop.likely_innocent)

    def alert(self, row: dict[str, Any]) -> None:
        account, score = str(row["account_id"]), float(row["fused_score"])
        digital = bool(self.rng.random() < self.cfg["digital_contact_share"])
        source = f"ALERT-{account}"
        details = {"score": score}
        case = self.engine.flag(
            account, "bank", source, "system:detection", details, digital, score
        )
        amount = min(self._balance(account, self.clock.now()), float(row["credit_sum_3d_asof"]))
        reasons = [f"Mule risk score {score:.2f} from the detection model."]
        if isinstance(row.get("profile_reason"), str):
            reasons.append(str(row["profile_reason"]))
        try:
            self.engine.propose(case.case_id, self.staff("maker"), amount, source, reasons)
        except SopError:
            return
        self.sources.setdefault(case.case_id, []).append(
            {"kind": "bank", "alert_id": source, "score": score, "amount": amount,
             "alert_date": str(row["score_date"]), "reasons": reasons}
        )  # fmt: skip
        self._approve_later(case.case_id, source, False)

    def check(self, case_id: str, source: str, review_flag: bool) -> None:
        case = self.engine.case(case_id)
        if not any(p.source_id == source for p in case.pending):
            return
        if review_flag:  # likely innocent: reviewed and not held
            reason = "likely innocent after review"
            self.engine.reject(case_id, source, self.staff("checker"), reason)
            return
        was = case.state
        asked = next(p.amount for p in case.pending if p.source_id == source)
        placed = self.engine.approve(
            case_id, source, self.staff("checker"), self.staff("checker_level")
        )
        if any(p.source_id == source for p in case.pending):  # account-level: 2nd approver
            placed = self.engine.approve(
                case_id, source, self.staff("second"), self.staff("second_level")
            )
        balance = max(self._balance(case.account_id, self.clock.now()), 0.0)
        if was in HELD:  # a further complaint on a held account: cut by the ledger cap
            self.cut_by_cap += max(asked - placed, 0.0)
            # the simulated ledger ignores holds, so held money can still leave in the data
            self.lines_over_balance += int(case.active_total() - placed > balance + 0.01)
        if placed > 0 and case.active_total() > balance + 0.01:  # ledger cap (ADR-039, 046)
            raise AssertionError(f"{case_id}: lines {case.active_total()} > balance {balance}")
        if was == State.PROPOSED and case.state == State.HOLD_PLACED:
            self.after_hold(case_id)

    # -- after a hold ---------------------------------------------------------------------
    def after_hold(self, case_id: str) -> None:
        case = self.engine.case(case_id)
        now = self.clock.now()
        when = now
        if not case.digital_contact:  # physical: posted on the next working day afternoon
            when = next_working_day_end(now, self.policy.calendar) - timedelta(hours=8)
        self.at(self.late(when), partial(self.notice, case_id))
        group = self.group(case.account_id)
        if self.rng.random() < self.cfg["grievance"]["share"][group]:
            filed = now + self.days(self.cfg["grievance"]["file_day"])
            self.at(filed, partial(self.grieve, case_id))

    def notice(self, case_id: str) -> None:
        case = self.engine.case(case_id)
        if case.state != State.HOLD_PLACED:
            return
        channel: Literal["sms", "letter"] = "sms" if case.digital_contact else "letter"
        due = case.deadlines.get("explanation", self.clock.now() + timedelta(days=7))
        text = render_notice(
            channel, self.bank, case_id, case.account_id, case.active_total(),
            ["activity linked to a reported fraud"], due,
            decision_days=self.policy.timers.decision_days,
        ).body  # fmt: skip
        self.engine.send_notice(case_id, channel, "system:notices", text)
        probs = self.cfg["responses"][self.group(case.account_id)]
        window = timedelta(days=self.policy.timers.explanation_days)
        kind, delay = draw_reply(keyed_rng(self.seed, case_id, "reply"), probs, self.cfg, window)
        self.responses[case_id] = kind
        if kind != "none":
            self.at(self.clock.now() + delay, partial(self.reply, case_id, kind))

    def reply(self, case_id: str, kind: str) -> None:
        if self.engine.receive_explanation(case_id, kind, "customer"):
            decide = self.clock.now() + self.days(self.cfg["bank_decision_days"])
            self.at(self.late(decide), partial(self.decide, case_id, self.cfg["decision"][kind]))
        else:
            self.responses[case_id] = f"{kind}:late"

    def decide(self, case_id: str, outcome: Literal["release", "continue"]) -> None:
        if self.engine.case(case_id).state == State.UNDER_DECISION:
            self.engine.decide(case_id, outcome, self.staff("checker"))

    def follow_alerts(self) -> None:
        """Staff act on some release-risk alerts (chase police, consider an STR)."""
        act = self.cfg["release_risk_action"]
        for case in self.engine.cases.values():
            for name, _ in case.alerts:
                seen = (case.case_id, name)
                if not name.startswith("release_risk") or seen in self._alerts_seen:
                    continue
                self._alerts_seen.add(seen)
                if self.rng.random() < act["share"]:
                    when = self.clock.now() + self.days(act["after_days"])
                    self.at(when, partial(self.act, case.case_id, name))

    def act(self, case_id: str, alert: str) -> None:
        if self.engine.case(case_id).state == State.EDD_IN_PROGRESS:
            action = "chased police for a direction; STR considered"
            self.engine.act_on_alert(case_id, alert, action, "officer-2")

    def follow_referrals(self) -> None:
        """EDD once per referred case; police directions per complaint line (ADR-046).

        Each police line draws its own direction (a police station directs on its own
        complaint); a case with no police line draws one whole-case direction, as before.
        Lines added after the referral are drawn from their own placement.
        """
        self.follow_alerts()
        for case in self.engine.cases.values():
            if "referral" not in case.times:
                continue
            ref, group = case.times["referral"], self.group(case.account_id)
            if case.case_id not in self._followed:
                self._followed.add(case.case_id)
                r = keyed_rng(self.seed, case.case_id, "edd")
                ok = bool(r.random() < self.cfg["edd"]["satisfactory"][group])
                edd_at = self.late(ref + _uniform_days(r, self.cfg["edd"]["days"]))
                self.at(edd_at, partial(self.edd, case.case_id, ok))
                if not any(self._is_police(case.case_id, x.source_id) for x in case.lines):
                    self._draw_direction(case.case_id, ref, None)
            for line in case.lines:
                key = f"{case.case_id}:{line.source_id}"
                if key in self._followed or not self._is_police(case.case_id, line.source_id):
                    continue
                self._followed.add(key)
                if line.status == "active":
                    self._draw_direction(case.case_id, max(ref, line.placed_at), line.source_id)

    def _is_police(self, case_id: str, source_id: str) -> bool:
        return any(s.get("request_id") == source_id for s in self.sources.get(case_id, []))

    def _draw_direction(self, case_id: str, ref: datetime, source_id: str | None) -> None:
        pd_ = self.cfg["police_direction"]
        rng = keyed_rng(self.seed, case_id, "direction", source_id or "case")
        r, u_kind = rng.random(), rng.random()
        within, late = _uniform_days(rng, pd_["within_day"]), _uniform_days(rng, pd_["late_day"])
        if r < pd_["within_share"] + pd_["late_share"]:
            delay = within if r < pd_["within_share"] else late
            kind: Literal["continue", "release"] = (
                "continue" if u_kind < pd_["continue_share"] else "release"
            )
            self.at(ref + delay, partial(self.direction, case_id, kind, source_id))

    def direction(
        self, case_id: str, kind: Literal["continue", "release"], source_id: str | None = None
    ) -> None:
        self.engine.authority_direction(case_id, kind, "police:PS-SIM", "legal-1", source_id)

    def edd(self, case_id: str, ok: bool) -> None:
        if self.engine.case(case_id).state == State.EDD_IN_PROGRESS:
            self.engine.record_edd(case_id, ok, "edd-team")

    def grieve(self, case_id: str) -> None:
        g = self.grievances.file(case_id, "Please release my funds")
        resolve = partial(self.grievances.resolve, g.grievance_id, "nodal-1", "reviewed")
        due = self.clock.now() + self.days(self.cfg["grievance"]["resolve_days"])
        self.at(self.late(due), resolve)

    # -- main loop -------------------------------------------------------------------------
    def run(self) -> None:
        start = self.clock.now()
        for day in range(self.cfg["horizon_days"] + 1):
            midnight = start + timedelta(days=day)
            self.clock.set(max(self.clock.now(), midnight))
            self.engine.tick()
            self.grievances.tick()
            self.follow_referrals()
            for hour in range(1, 25):  # hourly alert poll (R4 notice escalation at 2 h)
                end = midnight + timedelta(hours=hour)
                while self.queue and self.queue[0][0] < end:
                    when, _, action = heapq.heappop(self.queue)
                    self.clock.set(max(self.clock.now(), when))
                    action()
                    self.follow_referrals()
                if hour < 24:
                    self.clock.set(max(self.clock.now(), end))
                    self.engine.poll()


def metrics(sim: Simulation, end: datetime) -> dict[str, Any]:
    """Deadlines missed, end states, hold durations, ₹ released vs continued."""
    cases = list(sim.engine.cases.values())
    missed: dict[str, int] = {}
    for c in cases:
        for name in c.missed:
            missed[name] = missed.get(name, 0) + 1
    late_grievances = sum(g.missed for g in sim.grievances.items.values())
    if late_grievances:
        missed["grievance"] = late_grievances
    states: dict[str, int] = {}
    for c in cases:
        states[str(c.state)] = states.get(str(c.state), 0) + 1
    held = [c for c in cases if "hold" in c.times]
    durations = [
        ((c.times.get("closed") or end) - c.times["hold"]).total_seconds() / 86_400 for c in held
    ]
    released = [d for c, d in zip(held, durations, strict=True) if c.state == State.RELEASED]
    money = {"released": 0.0, "continued": 0.0, "still_held": 0.0}
    by_group = {"mule": dict(money), "genuine": dict(money)}
    for c in held:
        for line in c.lines:
            key = line.status if line.status in ("released", "continued") else "still_held"
            money[key] += line.amount
            by_group[sim.group(c.account_id)][key] += line.amount
    genuine_harm: dict[str, dict[str, float]] = {}
    for c in held:
        if sim.group(c.account_id) != "genuine":
            continue
        kept = sum(x.amount for x in c.lines if x.status != "released")
        if kept <= 0:
            continue
        bucket = (
            f"{c.state} | reply: {sim.responses.get(c.case_id, 'no notice')} | {c.close_reason}"
        )
        slot = genuine_harm.setdefault(bucket, {"inr": 0.0, "cases": 0.0})
        slot["inr"] += kept
        slot["cases"] += 1
    explained = [
        (c.times["closed"] - c.times["hold"]).total_seconds() / 86_400
        for c in held
        if sim.group(c.account_id) == "genuine" and sim.responses.get(c.case_id) == "genuine"
        and c.state == State.RELEASED and "closed" in c.times
    ]  # fmt: skip
    mule_releases: dict[str, dict[str, float]] = {}
    for c in held:
        if sim.group(c.account_id) != "mule":
            continue
        freed = sum(x.amount for x in c.lines if x.status == "released")
        if freed <= 0:
            continue
        alerted = any(a.startswith("release_risk") for a, _ in c.alerts)
        for reason in (str(c.close_reason), "all"):
            slot = mule_releases.setdefault(reason, {"inr": 0.0, "cases": 0.0, "alerted_inr": 0.0,
                                                  "alerted_cases": 0.0})  # fmt: skip
            slot["inr"] += freed
            slot["cases"] += 1
            slot["alerted_inr"] += freed if alerted else 0.0
            slot["alerted_cases"] += 1 if alerted else 0
    escalations: dict[str, int] = {}
    for c in cases:
        for a, _ in c.alerts:
            if a.startswith("escalation"):
                escalations[a] = escalations.get(a, 0) + 1
    escalations["escalation:grievance"] = sum(g.escalated for g in sim.grievances.items.values())
    warned = sum(
        1 for c in cases for m in c.missed if any(a == f"escalation:{m}" for a, _ in c.alerts)
    ) + sum(g.missed and g.escalated for g in sim.grievances.items.values())
    release_alerts = sum(1 for c in cases for a, _ in c.alerts if a.startswith("release_risk"))
    release_by_day = {
        name: sum(1 for c in cases for a, _ in c.alerts if a == name)
        for name in ("release_risk:day20", "release_risk:day25")
    }
    release_acted = sum(1 for c in cases if any(a.startswith("release_risk") for a in c.acted))
    genuine_held = [c for c in held if sim.group(c.account_id) == "genuine"]
    no_or_late = [
        c for c in genuine_held
        if sim.responses.get(c.case_id, "none") == "none"
        or sim.responses.get(c.case_id, "").endswith(":late")
    ]  # fmt: skip
    return {
        "genuine_harm": genuine_harm,
        "genuine_explained_release_days": float(np.median(explained))
        if explained
        else float("nan"),
        "genuine_explained_released": len(explained),
        "mule_releases": mule_releases,
        "release_risk_alerts": release_alerts,
        "release_risk_by_day": release_by_day,
        "release_risk_acted": release_acted,
        "genuine_held_day90": sum(
            x.amount for c in genuine_held for x in c.lines if x.status != "released"
        ),
        "genuine_late_or_none": len(no_or_late),
        "escalations": escalations,
        "escalations_total": int(sum(escalations.values())),
        "missed_after_escalation": int(warned),
        "cases": len(cases),
        "police_cases": sum(c.flow == "police" for c in cases),
        "bank_cases": sum(c.flow == "bank" for c in cases),
        "holds_placed": len(held),
        "multi_line_cases": sum(len(c.lines) >= 2 for c in held),
        "mixed_outcome_cases": sum(len({x.status for x in c.lines}) >= 2 for c in held),
        "inr_cut_by_cap": sim.cut_by_cap,
        "lines_over_balance": sim.lines_over_balance,
        "missed": missed,
        "missed_total": int(sum(missed.values())),
        "states": states,
        "median_hold_days": float(np.median(durations)) if durations else float("nan"),
        "median_hold_days_released": float(np.median(released)) if released else float("nan"),
        "inr": money,
        "inr_by_group": by_group,
        "still_held_cases": sum(c.state in HELD for c in cases),
        "grievances": len(sim.grievances.items),
        "audit_events": len(sim.audit.events()),
        "audit_chain_ok": sim.audit.verify(),
    }


def build_simulation(
    settings: Settings, seed: int, out: Path, late_share: float = 0.0, reminders: bool = True,
    params: SimulatorParams | None = None, cfg: dict[str, Any] | None = None,
) -> tuple[Simulation, SimResult, dict[str, Any], int, int]:  # fmt: skip
    """The world, both feeds and a ready-to-run Simulation (also used by Step 7).

    `params` / `cfg` override the simulator and workflow configs (sensitivity, ADR-046).
    """
    cfg = cfg if cfg is not None else load_yaml(CONFIG)
    start, span = pd.Timestamp(cfg["start"]), float(cfg["span_days"])
    params = params or load_params(settings.simulator_file)
    params = params.model_copy(update={"seed": seed}, deep=True)
    world = simulate(pd.DataFrame(columns=TXN_COLUMNS), params, start, span)
    ledger = build_ledger(world.transactions, world.accounts)
    labels = world.labels.set_index("account_id")["label"]
    police = police_feed(world, ledger, settings)
    alerts = bank_feed(world, seed, start, span, float(cfg["detection_budget"]))
    policy = load_policy(settings.policy_file)
    tag = ("_stress" if late_share else "") + ("" if reminders else "_noreminders")
    ops = load_ops()
    if not reminders:  # the before/after comparison for ADR-042
        ops = ops.model_copy(update={"reminder_days": []})
        cfg = cfg | {"reminders": cfg["reminders"] | {"enabled": False}}
    path = out / f"audit_seed{seed}{tag}.sqlite"
    sim = Simulation(cfg, policy, seed, ledger, labels, path, ops, late_share)
    for when, request_id, proposals in police:
        sim.at(when, partial(sim.police, request_id, proposals))
    for row in alerts.to_dict("records"):
        when = pd.Timestamp(str(row["score_date"])).to_pydatetime() + timedelta(hours=9)
        sim.at(when, partial(sim.alert, {str(k): v for k, v in row.items()}))
    return sim, world, cfg, len(police), len(alerts)


def run_seed(
    settings: Settings, seed: int, out: Path, late_share: float = 0.0, reminders: bool = True
) -> dict[str, Any]:
    """Simulate the world, build both feeds, run 90 days, return metrics."""
    t0 = time.time()
    sim, _, cfg, n_police, n_alerts = build_simulation(settings, seed, out, late_share, reminders)
    sim.run()
    end = datetime.fromisoformat(cfg["start"]) + timedelta(days=cfg["horizon_days"])
    result = metrics(sim, end)
    result.update(
        {"seed": seed, "seconds": round(time.time() - t0), "alerts": n_alerts,
         "police_requests": n_police}
    )  # fmt: skip
    return result


def _ms(values: list[float], money: bool = False) -> str:
    v = np.array(values, dtype=float) / (1e5 if money else 1.0)
    sd = v.std(ddof=1) if len(v) > 1 else 0.0
    text = f"{v.mean():,.1f} ± {sd:,.1f}"
    return f"₹{text}L" if money else text


def _get(runs: list[dict[str, Any]], *path: str) -> list[float]:
    out = []
    for r in runs:
        value: Any = r
        for key in path:
            value = value.get(key, 0) if isinstance(value, dict) else 0
        out.append(float(value))
    return out


def _keyed(runs: list[dict[str, Any]], section: str) -> list[str]:
    return sorted({k for r in runs for k in r[section]})


def harm_section(runs: list[dict[str, Any]]) -> list[str]:
    """Genuine money held at day 90, by end state, customer reply and close reason."""
    lines = [
        "## Genuine-customer harm (₹ not released at day 90)",
        "",
        "| end state / customer reply / reason | ₹ | cases |",
        "|---|---|---|",
    ]
    for key in _keyed(runs, "genuine_harm"):
        inr = _ms(_get(runs, "genuine_harm", key, "inr"), money=True)
        lines.append(f"| {key} | {inr} | {_ms(_get(runs, 'genuine_harm', key, 'cases'))} |")
    days = _ms(_get(runs, "genuine_explained_release_days"))
    n = _ms(_get(runs, "genuine_explained_released"))
    lines += [
        "",
        f"Genuine customers who explained in time with a genuine explanation: median "
        f"{days} days from hold to release ({n} cases a seed).",
        "",
        "Why genuine accounts end CONTINUED/INOPERATIVE in the simulator "
        "(configs/workflow_sim.yaml): a genuine customer gives a partial explanation (15%), "
        "none (10%) or a late one (reply days 8-10), so the bank continues and refers (R6/R7). "
        "After referral, EDD fails for 10% of genuine accounts (INOPERATIVE_RULES, R10), and "
        "the police order a continuation for 30% x 80% of referred cases regardless of truth "
        "(CONTINUED_BY_ORDER, R11).",
    ]
    return lines


def release_section(runs: list[dict[str, Any]]) -> list[str]:
    """Mule money released, by reason, and how much a release-risk alert covered."""
    lines = [
        "## Release-risk alerts (day 20 and 25 after referral, no police direction)",
        "",
        f"Alerts a seed: day 20 {_ms(_get(runs, 'release_risk_by_day', 'release_risk:day20'))}, "
        f"day 25 {_ms(_get(runs, 'release_risk_by_day', 'release_risk:day25'))} (only when the "
        "day-20 alert was not acted on); cases acted on "
        f"{_ms(_get(runs, 'release_risk_acted'))}.",
        "",
        "| mule money released, by reason | ₹ | cases | alerted ₹ | alerted cases |",
        "|---|---|---|---|---|",
    ]
    for key in _keyed(runs, "mule_releases"):
        cells = [
            _ms(_get(runs, "mule_releases", key, "inr"), money=True),
            _ms(_get(runs, "mule_releases", key, "cases")),
            _ms(_get(runs, "mule_releases", key, "alerted_inr"), money=True),
            _ms(_get(runs, "mule_releases", key, "alerted_cases")),
        ]
        lines.append(f"| {key} | " + " | ".join(cells) + " |")
    return lines


def _pair(
    label: str, normal: list[dict[str, Any]], stress: list[dict[str, Any]], *path: str
) -> str:
    return f"| {label} | {_ms(_get(normal, *path))} | {_ms(_get(stress, *path))} |"


def escalation_section(
    normal: list[dict[str, Any]], stress: list[dict[str, Any]], late: float
) -> list[str]:
    """Escalations and missed deadlines, normal vs stress (staff actions late)."""
    kinds = sorted({k for r in normal + stress for k in r["escalations"]})
    missed = sorted({k for r in normal + stress for k in r["missed"]})
    lines = [
        f"## Escalations (deadline ends within 24 h, not done): normal vs stress "
        f"({late:.0%} of staff actions 3-10 days late)",
        "",
        "| | normal | stress |",
        "|---|---|---|",
        f"| escalations raised | {_ms(_get(normal, 'escalations_total'))} | "
        f"{_ms(_get(stress, 'escalations_total'))} |",
        *[_pair(f"- {k}", normal, stress, "escalations", k) for k in kinds],
        f"| deadlines missed | {_ms(_get(normal, 'missed_total'))} | "
        f"{_ms(_get(stress, 'missed_total'))} |",
        *[_pair(f"- {k}", normal, stress, "missed", k) for k in missed],
        f"| missed deadlines escalated beforehand | {_ms(_get(normal, 'missed_after_escalation'))}"
        f" | {_ms(_get(stress, 'missed_after_escalation'))} |",
    ]  # fmt: skip
    return lines


def reminder_section(runs: list[dict[str, Any]], without: list[dict[str, Any]]) -> list[str]:
    """Genuine money held at day 90 with and without the day-4/6 reminders (ADR-042)."""
    rows = [
        ("₹ held on genuine accounts at day 90", "genuine_held_day90", True),
        ("genuine held cases with no or late reply", "genuine_late_or_none", False),
        ("median days hold to release, genuine explained", "genuine_explained_release_days", False),
    ]
    lines = [
        "## Customer reminders (day 4 and 6 of the explanation window)",
        "",
        "| | without reminders | with reminders |",
        "|---|---|---|",
    ]
    for label, key, money in rows:
        lines.append(
            f"| {label} | {_ms(_get(without, key), money)} | {_ms(_get(runs, key), money)} |"
        )
    return lines


def report(
    runs: list[dict[str, Any]],
    stress: list[dict[str, Any]] | None = None,
    late: float = 0.0,
    without: list[dict[str, Any]] | None = None,
) -> str:
    """Markdown summary over seeds (normal run; stress run for escalations)."""
    states = sorted({s for r in runs for s in r["states"]})
    kinds = sorted({k for r in runs for k in r["missed"]})
    genuine_held = [
        a + b
        for a, b in zip(_get(runs, "inr_by_group", "genuine", "continued"),
                        _get(runs, "inr_by_group", "genuine", "still_held"), strict=True)
    ]  # fmt: skip
    rows = [
        ("police requests", _ms(_get(runs, "police_requests"))),
        ("bank alerts (frozen detection)", _ms(_get(runs, "alerts"))),
        ("cases: police flow", _ms(_get(runs, "police_cases"))),
        ("cases: bank flow", _ms(_get(runs, "bank_cases"))),
        ("holds placed", _ms(_get(runs, "holds_placed"))),
        ("cases with 2+ complaint lines (merged ledger)", _ms(_get(runs, "multi_line_cases"))),
        ("  of which lines ended differently", _ms(_get(runs, "mixed_outcome_cases"))),
        ("₹ proposed but cut by the ledger cap", _ms(_get(runs, "inr_cut_by_cap"), money=True)),
        (
            "  later complaint found earlier lines above the balance (data ignores holds)",
            _ms(_get(runs, "lines_over_balance")),
        ),
        ("median hold days, all held (open ones to day 90)", _ms(_get(runs, "median_hold_days"))),
        ("median hold days, released cases", _ms(_get(runs, "median_hold_days_released"))),
        ("₹ released", _ms(_get(runs, "inr", "released"), money=True)),
        ("₹ continued (police order / inoperative)", _ms(_get(runs, "inr", "continued"), True)),
        ("₹ still held at day 90", _ms(_get(runs, "inr", "still_held"), True)),
        (
            "₹ released from mule accounts",
            _ms(_get(runs, "inr_by_group", "mule", "released"), True),
        ),
        ("₹ held on genuine accounts at day 90", _ms(genuine_held, money=True)),
        ("grievances filed", _ms(_get(runs, "grievances"))),
        ("audit events", _ms(_get(runs, "audit_events"))),
        ("audit chain verified (all seeds)", str(all(r["audit_chain_ok"] for r in runs))),
    ]
    by_type = ", ".join(f"{k} {_ms(_get(runs, 'missed', k))}" for k in kinds) or "none"
    lines = [
        "# SOP workflow: 90-day simulation (synthetic data)",
        "",
        f"Seeds {[r['seed'] for r in runs]}; mean ± sd over seeds. Police flow: traced "
        "complaints (proportional). Bank flow: frozen detection alerts (0.5% budget).",
        "",
        f"**Deadlines missed: {_ms(_get(runs, 'missed_total'))} (target 0); by type: {by_type}**",
        "",
        "| | value |",
        "|---|---|",
        *[f"| {label} | {value} |" for label, value in rows],
        "",
        "## Cases per end state (day 90)",
        "",
        "| state | cases |",
        "|---|---|",
        *[f"| {s} | {_ms(_get(runs, 'states', s))} |" for s in states],
        "",
        *harm_section(runs),
        "",
        *(reminder_section(runs, without) + [""] if without else []),
        *release_section(runs),
        "",
        *(escalation_section(runs, stress, late) + [""] if stress else []),
        "## Caveats",
        "",
        "- Customer replies, EDD outcomes, police directions and grievances are synthetic "
        "assumptions (configs/workflow_sim.yaml). Staff always act inside the policy limits, "
        "so 0 missed deadlines shows the engine schedules and enforces them, not that a real "
        "team would.",
        "- Balances come from the simulated world, which does not stop debits after a hold.",
        "- Bank-flow alerts come from the frozen detection model on a simulator that later "
        "gained layering (ADR-035), so its alert mix differs from ADR-034's numbers.",
        "",
        "## Runs",
        "",
        *[f"- seed {r['seed']}: {r['seconds']} s" for r in runs],
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    """Every seed; writes outputs/workflow/report.md, metrics.json and audit stores."""
    settings = Settings()
    out = Path(settings.output_dir) / "workflow"
    out.mkdir(parents=True, exist_ok=True)
    cfg = load_yaml(CONFIG)
    late = float(cfg["stress_late_share"])
    runs = [run_seed(settings, int(s), out) for s in cfg["seeds"]]
    stress = [run_seed(settings, int(s), out, late) for s in cfg["seeds"]]
    without = [run_seed(settings, int(s), out, 0.0, reminders=False) for s in cfg["seeds"]]
    (out / "report.md").write_text(report(runs, stress, late, without))
    payload = {"normal": runs, "stress": stress, "no_reminders": without}
    (out / "metrics.json").write_text(json.dumps(payload, indent=1, default=str))
    print((out / "report.md").read_text())


if __name__ == "__main__":
    main()
