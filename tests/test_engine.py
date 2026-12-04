import datetime as dt
import random
import unittest

from opsengine import Strategy, score, allocate, Task, Person, DurationLog, plan_day, calibration


def strat(sid, a=1, b=9, value=500, cost=0, minutes=30, cap=10, status="live"):
    return Strategy(sid, sid, a, b, value, cost, minutes, daily_cap=cap, status=status)


class StrategyTests(unittest.TestCase):
    def test_posterior_and_break_even(self):
        sc = score(strat("A", 1, 9, value=100, cost=5, minutes=30), 10, 4, hourly_value=20, rng=random.Random(1))
        self.assertEqual((sc.alpha, sc.beta), (5, 15))
        self.assertAlmostEqual(sc.mean_rate, 0.25)
        self.assertAlmostEqual(sc.break_even_rate, 0.15)  # (5 + 0.5h * 20) / 100

    def test_rejects_impossible_counts(self):
        with self.assertRaises(ValueError):
            score(strat("A"), 3, 5, hourly_value=20, rng=random.Random(1))

    def test_verdicts(self):
        r = random.Random(2)
        self.assertTrue(score(strat("A"), 5, 1, 20, r).verdict.startswith("exploring"))
        self.assertEqual(score(strat("B", value=100), 200, 0, 20, r).verdict, "DROP")
        self.assertEqual(score(strat("C", 1, 9, value=100), 100, 60, 20, r).verdict, "SCALE")
        self.assertEqual(score(strat("D", status="blocked"), 0, 0, 20, r).verdict, "blocked")


class AllocatorTests(unittest.TestCase):
    def test_hours_go_mostly_to_the_proven_strategy(self):
        r = random.Random(3)
        good = score(strat("GOOD", minutes=10, cap=100), 100, 40, 20, r)
        bad = score(strat("BAD", minutes=10, cap=100), 100, 1, 20, r)
        totals = {"GOOD": 0.0, "BAD": 0.0}
        for seed in range(30):
            for k, v in allocate([good, bad], 8, random.Random(seed), explore=0.0).items():
                totals[k] += v
        self.assertGreater(totals["GOOD"], 5 * totals["BAD"])

    def test_respects_total_hours_caps_and_blocked(self):
        r = random.Random(4)
        capped = score(strat("CAP", minutes=60, cap=2), 50, 25, 20, r)
        other = score(strat("OTHER", minutes=30), 50, 5, 20, r)
        blocked = score(strat("BLK", status="blocked"), 0, 0, 20, r)
        alloc = allocate([capped, other, blocked], 6, random.Random(5))
        self.assertLessEqual(sum(alloc.values()), 6)
        self.assertLessEqual(alloc.get("CAP", 0), 2)
        self.assertNotIn("BLK", alloc)

    def test_explore_share_reaches_untested(self):
        r = random.Random(6)
        tested = score(strat("T", minutes=10, cap=100), 500, 200, 20, r)
        fresh = score(strat("F", minutes=10, cap=100), 0, 0, 20, r)
        alloc = allocate([tested, fresh], 20, random.Random(7), explore=0.5)
        self.assertGreater(alloc.get("F", 0), 0)


class PlannerTests(unittest.TestCase):
    today = dt.date(2026, 3, 2)

    def test_due_carryover_blocked_and_capacity(self):
        tasks = [
            Task("daily", "x", "k", "ops", 1, 60, every_days=1, last_done=self.today - dt.timedelta(days=1)),
            Task("weekly", "x", "k", "ops", 2, 60, every_days=7, last_done=self.today - dt.timedelta(days=3)),
            Task("carry", "x", "k", "ops", 5, 60),
            Task("blocked", "x", "k", "ops", 0, 30, blocked_by=["approval"]),
            Task("big", "x", "k", "ops", 3, 500),
        ]
        out = plan_day(tasks, [Person("p", "ops", 180)], self.today, carried_over={"carry"}, unlocked=set())
        self.assertEqual(out["plans"]["p"][0], "carry")      # carry-over first
        self.assertIn("daily", out["plans"]["p"])
        self.assertNotIn("weekly", out["plans"]["p"])         # not due yet
        self.assertIn(("blocked", ["approval"]), out["held"])
        self.assertIn("big", out["unassigned"])                # does not fit
        self.assertLessEqual(out["minutes"]["p"], 180)

    def test_unlocking_releases_blocked_work(self):
        t = [Task("b", "x", "k", "ops", 0, 30, blocked_by=["approval"])]
        out = plan_day(t, [Person("p", "ops", 60)], self.today, set(), unlocked={"approval"})
        self.assertEqual(out["plans"]["p"], ["b"])

    def test_load_is_balanced_across_people(self):
        t = [Task(f"t{i}", "x", "k", "ops", 1, 60) for i in range(4)]
        out = plan_day(t, [Person("a", "ops", 240), Person("b", "ops", 240)], self.today, set(), set())
        self.assertEqual(out["minutes"], {"a": 120, "b": 120})

    def test_calibration_is_median_and_clamped(self):
        logs = [DurationLog("r", 60, 90)] * 5 + [DurationLog("w", 10, 100)] * 5 + [DurationLog("rare", 10, 20)] * 2
        cal = calibration(logs)
        self.assertAlmostEqual(cal["r"], 1.5)
        self.assertEqual(cal["w"], 2.0)          # clamped
        self.assertNotIn("rare", cal)            # too few samples


if __name__ == "__main__":
    unittest.main()
