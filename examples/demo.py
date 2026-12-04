"""Run: python3 examples/demo.py"""
import datetime as dt
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from opsengine import Strategy, score, allocate, Task, Person, DurationLog, plan_day  # noqa: E402

rng = random.Random(42)
HOURLY = 20.0

strategies = [
    Strategy("S1", "Personal email to named decision makers", 2, 38, 800, 0, 12, daily_cap=20),
    Strategy("S2", "Partner referral program", 1, 9, 600, 0, 45, daily_cap=4),
    Strategy("S3", "Marketplace listing", 1, 49, 300, 5, 30, daily_cap=3),
    Strategy("S4", "Paid ads (paused pending budget)", 1, 19, 200, 40, 10, status="blocked"),
]
log = {"S1": (60, 5), "S2": (12, 3), "S3": (30, 0), "S4": (0, 0)}

scores = [score(s, *log[s.id], hourly_value=HOURLY, rng=rng) for s in strategies]
print("Strategy scores")
for sc in sorted(scores, key=lambda x: -x.ev_per_hour):
    print(f"  {sc.strategy.id} {sc.strategy.name[:38]:38} rate {sc.mean_rate:5.1%}  "
          f"break-even {sc.break_even_rate:5.1%}  P(pays) {sc.p_beats_break_even:4.0%}  "
          f"EV/h {sc.ev_per_hour:7.1f}  {sc.verdict}")

print("\nToday's 6 hours, by Thompson sampling:", allocate(scores, 6, rng))

today = dt.date(2026, 3, 2)
tasks = [
    Task("T1", "Reply to all inbound leads", "inbox", "ops", 0, 30, every_days=1, last_done=today - dt.timedelta(days=1)),
    Task("T2", "Research 15 named buyers", "research", "ops", 1, 120, every_days=1),
    Task("T3", "Weekly metrics review", "review", "ops", 2, 45, every_days=7, last_done=today - dt.timedelta(days=8)),
    Task("T4", "Launch referral page", "build", "ops", 1, 90, blocked_by=["legal_review"]),
    Task("T5", "Clean the contact list", "data", "ops", 3, 60),
]
people = [Person("p1", "ops", 240), Person("p2", "ops", 240)]
logs = [DurationLog("research", 120, 170) for _ in range(6)]
out = plan_day(tasks, people, today, carried_over={"T5"}, unlocked=set(), logs=logs)
print("\nDaily plan:", out["plans"])
print("Minutes used:", out["minutes"], " held:", out["held"], " calibration:", out["calibration"])
