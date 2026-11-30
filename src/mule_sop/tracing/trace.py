"""Forward-in-time fund tracing from a police request (DESIGN.md §3, ADR-036).

Start: the victim's credit into the first mule, traced amount = the reported amount
(never more), confidence 1, hop 1. Then every later transaction of an account that
holds traced money, in time order up to the trace time:

- an outflow carries part of the account's traced money, set by the allocation rule:
  - proportional: traced share of the balance (traced / balance before the debit);
  - fifo / lifo: the balance is a queue of pieces (older balance, traced, later
    credits); the debit takes the oldest / newest first;
  - lowest_intermediate_balance: traced money only leaves when the balance falls
    below it;
- the receiver's confidence = sender confidence x decay (per hop only; the amount
  already shrinks by the traced share under proportional, ADR-038); hops + 1;
- the money is not followed further when its confidence < min_confidence, hops >
  max_hops or amount < min_amount (it is counted as `stopped`).

Traced amounts only move, never grow: held + stopped always equals the start amount.
aml-pipeline's `evidence_flow.onward_pool` is not used here: it covers two steps in a
7-day evidence window and carries no amounts (ADR-036).
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field

from mule_sop.tracing.ledger import Ledger

Rule = Literal["proportional", "fifo", "lifo", "lowest_intermediate_balance"]


class TraceSettings(BaseModel):
    rule: Rule = "proportional"
    decay: float = Field(gt=0, le=1)
    min_confidence: float = Field(ge=0, le=1)
    max_hops: int = Field(gt=0)
    min_amount: float = Field(ge=0)


@dataclass
class Traced:
    """Traced money in one account."""

    amount: float = 0.0  # traced money still in the account
    received: float = 0.0  # traced money that ever arrived
    confidence: float = 0.0  # amount-weighted over arrivals
    hops: int = 0  # fewest hops from the victim
    path: list[str] = field(default_factory=list)  # victim's first mule ... this account
    first_row: int = -1
    queue: list[list[float]] = field(default_factory=list)  # [is_traced, amount] (fifo/lifo)


@dataclass
class TraceResult:
    """Accounts with traced money, and what was not followed."""

    accounts: dict[str, Traced]
    start_amount: float
    stopped: float  # traced money not followed (stop conditions)
    rows_seen: int


def _arrive(
    state: Traced, amount: float, confidence: float, hops: int, path: list[str], row: int
) -> None:
    total = state.received + amount
    state.confidence = (state.confidence * state.received + confidence * amount) / total
    state.received = total
    state.amount += amount
    if state.hops == 0 or hops < state.hops:
        state.hops, state.path = hops, path
    if state.first_row < 0:
        state.first_row = row


def _take(queue: list[list[float]], amount: float, newest_first: bool) -> float:
    """Remove `amount` from the queue; return how much of it was traced."""
    traced, left = 0.0, amount
    order = range(len(queue) - 1, -1, -1) if newest_first else range(len(queue))
    for i in order:
        if left <= 1e-9:
            break
        take = min(queue[i][1], left)
        queue[i][1] -= take
        left -= take
        if queue[i][0]:
            traced += take
    queue[:] = [piece for piece in queue if piece[1] > 1e-9]
    return traced


def _outflow(state: Traced, ledger: Ledger, row: int, rule: Rule) -> tuple[float, float]:
    """(traced amount leaving on this debit, traced share of the sender's funds)."""
    amount = float(ledger.amount[row])
    balance = max(float(ledger.src_before[row]), amount, state.amount)  # guard odd data
    share = state.amount / balance if balance > 0 else 1.0
    if rule == "proportional":
        out = amount * min(1.0, share)
    elif rule == "lowest_intermediate_balance":
        out = max(0.0, state.amount - max(balance - amount, 0.0))
    else:
        out = _take(state.queue, amount, newest_first=rule == "lifo")
    out = min(out, state.amount)
    state.amount -= out
    return out, min(1.0, share)


def trace(
    ledger: Ledger, start_txn: str, reported: float, until: pd.Timestamp, s: TraceSettings
) -> TraceResult:
    """Follow `reported` (capped at the credit) from `start_txn` forward until `until`."""
    start = ledger.position[start_txn]
    first = str(ledger.dst[start])
    amount = min(float(reported), float(ledger.amount[start]))
    accounts: dict[str, Traced] = {first: Traced()}
    head = accounts[first]
    _arrive(head, amount, 1.0, 1, [first], start)
    queued_lists = s.rule in ("fifo", "lifo")
    if queued_lists:
        head.queue = [[0.0, max(float(ledger.dst_before[start]), 0.0)], [1.0, amount]]
        head.queue.append([0.0, float(ledger.amount[start]) - amount])
    limit = int(until.value)
    heap: list[int] = []
    seen: set[int] = set()

    def watch(account: str, after: int) -> None:
        for r in ledger.rows_of.get(account, []):
            if r > after and ledger.ts[r] <= limit and r not in seen:
                seen.add(int(r))
                heapq.heappush(heap, int(r))

    watch(first, start)
    stopped = 0.0
    while heap:
        row = heapq.heappop(heap)
        src, dst = str(ledger.src[row]), str(ledger.dst[row])
        out, share = 0.0, 0.0
        sender = accounts.get(src)
        if sender is not None and sender.amount > 0:
            confidence = sender.confidence
            out, share = _outflow(sender, ledger, row, s.rule)
            hops = sender.hops + 1
            new_confidence = confidence * s.decay
            follow = (
                out >= s.min_amount and new_confidence >= s.min_confidence and hops <= s.max_hops
            )
            if out > 0 and not follow:
                stopped += out
                out = 0.0
            if out > 0:
                receiver = accounts.get(dst)
                if receiver is None:
                    receiver = accounts[dst] = Traced()
                    if queued_lists:
                        receiver.queue = [[0.0, max(float(ledger.dst_before[row]), 0.0)]]
                    watch(dst, row)
                _arrive(receiver, out, new_confidence, hops, [*sender.path, dst], row)
                if queued_lists:
                    receiver.queue.append([1.0, out])
                    receiver.queue.append([0.0, float(ledger.amount[row]) - out])
                continue
        if not queued_lists:
            continue
        if sender is not None and sender.amount <= 0 and share == 0.0:
            # no traced money left: the debit still drains the older/newer pieces
            _take(sender.queue, float(ledger.amount[row]), newest_first=s.rule == "lifo")
        receiver = accounts.get(dst)
        if receiver is not None:  # an untraced credit joins the queue
            receiver.queue.append([0.0, float(ledger.amount[row])])
    return TraceResult(accounts, amount, stopped, len(seen))


def naive_trace(
    ledger: Ledger, start_txn: str, until: pd.Timestamp, max_hops: int
) -> dict[str, tuple[int, int]]:
    """Baseline reach: every onward transfer after arrival, any amount.

    Returns account -> (fewest hops, row of the first transfer that reached it).
    """
    start = ledger.position[start_txn]
    limit = int(until.value)
    first = str(ledger.dst[start])
    reached = {first: (1, start)}
    frontier = [(start, first, 1)]
    while frontier:
        arrived, account, hops = frontier.pop()
        if hops >= max_hops:
            continue
        for r in ledger.rows_of.get(account, []):
            if r > arrived and ledger.ts[r] <= limit and str(ledger.src[r]) == account:
                nxt = str(ledger.dst[r])
                if nxt not in reached or reached[nxt][0] > hops + 1:
                    reached[nxt] = (hops + 1, min(int(r), reached.get(nxt, (0, int(r)))[1]))
                    frontier.append((int(r), nxt, hops + 1))
    return reached
