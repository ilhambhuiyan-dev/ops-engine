"""Daily task planner for a small remote team.

Turns a task library into each person's plan for the day:
  * recurring tasks come due on their cadence (every N days since last done),
  * unfinished tasks carry over until done or closed with a reason,
  * tasks blocked by an unmet dependency are held back and reported,
  * each person's day is filled by priority up to their capacity,
  * time estimates self-calibrate: if a kind of task keeps taking 1.5x its
    estimate, future estimates for that kind are scaled up (clamped).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from statistics import median


@dataclass
class Task:
    id: str
    title: str
    kind: str
    role: str                 # who can do it
    priority: int             # 0 = must happen today, larger = less urgent
    est_minutes: int
    every_days: int = 0       # 0 = one-off
    last_done: dt.date | None = None
    blocked_by: list[str] = field(default_factory=list)


@dataclass
class Person:
    id: str
    role: str
    minutes_per_day: int
    active: bool = True


@dataclass(frozen=True)
class DurationLog:
    kind: str
    estimated: int
    actual: int


def calibration(logs: list[DurationLog], min_samples: int = 5,
                low: float = 0.5, high: float = 2.0) -> dict[str, float]:
    """Median actual/estimate ratio per task kind, clamped to [low, high]."""
    by_kind: dict[str, list[float]] = {}
    for log in logs:
        if log.estimated > 0 and log.actual > 0:
            by_kind.setdefault(log.kind, []).append(log.actual / log.estimated)
    return {k: min(high, max(low, median(v))) for k, v in by_kind.items() if len(v) >= min_samples}


def is_due(task: Task, today: dt.date) -> bool:
    if task.every_days <= 0:
        return task.last_done is None
    return task.last_done is None or (today - task.last_done).days >= task.every_days


def plan_day(tasks: list[Task], people: list[Person], today: dt.date,
             carried_over: set[str], unlocked: set[str],
             logs: list[DurationLog] | None = None) -> dict:
    cal = calibration(logs or [])
    est = {t.id: round(t.est_minutes * cal.get(t.kind, 1.0)) for t in tasks}

    blocked = {t.id: [b for b in t.blocked_by if b not in unlocked] for t in tasks}
    queue = [t for t in tasks if (is_due(t, today) or t.id in carried_over) and not blocked[t.id]]
    held = [(t.id, blocked[t.id]) for t in tasks if blocked[t.id]]

    # Carried-over work first, then priority, then shortest first so more gets done.
    queue.sort(key=lambda t: (t.id not in carried_over, t.priority, est[t.id]))

    plans: dict[str, list[str]] = {p.id: [] for p in people if p.active}
    used = {pid: 0 for pid in plans}
    unassigned: list[str] = []
    for t in queue:
        fits = [p for p in people if p.active and p.role == t.role
                and (used[p.id] + est[t.id] <= p.minutes_per_day or t.priority == 0)]
        if not fits:
            unassigned.append(t.id)
            continue
        who = min(fits, key=lambda p: used[p.id])   # balance load across the role
        plans[who.id].append(t.id)
        used[who.id] += est[t.id]
    return {"plans": plans, "minutes": used, "held": held, "unassigned": unassigned, "calibration": cal}
