"""Score growth strategies the way a trader scores edges.

Each strategy (a cold email campaign, a referral program, a marketplace listing...)
is an experiment with an unknown success rate. We model that rate with a
Beta-Bernoulli posterior: start from a prior that encodes our assumption, then
update it with every logged attempt and success.

From the posterior we compute:
  * expected value per hour of effort,
  * the break-even success rate (where value earned covers money + time spent),
  * the probability the true rate beats break-even (by Monte Carlo sampling),
  * a verdict: keep exploring, keep, SCALE, or DROP.
"""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Strategy:
    id: str
    name: str
    prior_a: float           # prior "successes" (how optimistic the plan was)
    prior_b: float           # prior "failures"
    value_per_success: float  # in currency
    cost_per_attempt: float   # out-of-pocket cost per attempt
    minutes_per_attempt: float
    daily_cap: float = 10.0   # max attempts per day (market or ethics limits)
    status: str = "live"      # live | blocked | dropped


@dataclass(frozen=True)
class Score:
    strategy: Strategy
    trials: int
    successes: int
    alpha: float
    beta: float
    mean_rate: float
    break_even_rate: float
    p_beats_break_even: float
    ev_per_hour: float
    verdict: str


MIN_TRIALS_TO_JUDGE = 20


def posterior(s: Strategy, trials: int, successes: int) -> tuple[float, float]:
    if successes < 0 or trials < 0 or successes > trials:
        raise ValueError("need 0 <= successes <= trials")
    return s.prior_a + successes, s.prior_b + (trials - successes)


def score(s: Strategy, trials: int, successes: int, hourly_value: float,
          rng: random.Random, draws: int = 4000) -> Score:
    a, b = posterior(s, trials, successes)
    hours = s.minutes_per_attempt / 60
    mean = a / (a + b)
    # The rate at which money earned equals money + time spent.
    break_even = min(0.999, (s.cost_per_attempt + hours * hourly_value) / s.value_per_success)
    samples = [rng.betavariate(a, b) for _ in range(draws)]
    p_beat = sum(x > break_even for x in samples) / draws
    ev_hour = (mean * s.value_per_success - s.cost_per_attempt) / hours

    if s.status != "live":
        verdict = s.status
    elif trials < MIN_TRIALS_TO_JUDGE:
        verdict = f"exploring ({trials}/{MIN_TRIALS_TO_JUDGE})"
    elif p_beat < 0.05:
        verdict = "DROP"
    elif p_beat > 0.90 and mean > s.prior_a / (s.prior_a + s.prior_b):
        verdict = "SCALE"
    else:
        verdict = "keep"
    return Score(s, trials, successes, a, b, mean, break_even, p_beat, ev_hour, verdict)
