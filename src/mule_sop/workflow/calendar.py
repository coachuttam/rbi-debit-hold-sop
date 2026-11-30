"""Calendar days for SOP timers, working days for physical notices, and a test clock.

Deadlines are calendar-day based (R5, R6, R10, R13): a deadline "within N days" of an
event on day D is the **end of day D + N**. The daily job runs at the start of each
day and acts on deadlines that ended before it. Physical notices are due by the end
of the next **working** day (R4): weekends and the policy's holiday list are skipped.
No code here reads the real time; the engine is driven by an injected clock.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from mule_sop.workflow.policy import Calendar

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def end_of_day(day: date) -> datetime:
    """The last moment of a calendar day."""
    return datetime.combine(day, time.max)


def due_after(start: datetime, days: int) -> datetime:
    """End of the calendar day `days` after the start day (day 0 = the start day)."""
    return end_of_day(start.date() + timedelta(days=days))


def is_working_day(day: date, cal: Calendar) -> bool:
    """Not a weekend day and not a listed holiday."""
    return DAY_NAMES[day.weekday()] not in cal.weekend and day not in cal.holidays


def next_working_day_end(start: datetime, cal: Calendar) -> datetime:
    """End of the first working day after the start day (R4 physical notice)."""
    day = start.date() + timedelta(days=1)
    while not is_working_day(day, cal):
        day += timedelta(days=1)
    return end_of_day(day)


class ManualClock:
    """An injected clock: time only moves when told to."""

    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        """The current simulated time."""
        return self._now

    def set(self, when: datetime) -> None:
        """Move to `when` (never backwards)."""
        if when < self._now:
            raise ValueError("the clock cannot go back")
        self._now = when

    def advance(self, **delta: float) -> datetime:
        """Move forward by a timedelta given as keywords (days=1, hours=3, ...)."""
        self._now = self._now + timedelta(**delta)
        return self._now
