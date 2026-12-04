"""Split a day's working hours across strategies with Thompson sampling.

The day is cut into 30-minute slots. For each slot we either
  * explore (with probability `explore`): give it to the least-tested strategy, or
  * exploit: draw one sample of each strategy's success rate from its posterior,
    turn it into value per hour, and give the slot to the highest draw.

Sampling (instead of always picking the best mean) is what makes Thompson
sampling work: uncertain strategies sometimes draw high and get tried, and as
evidence accumulates the draws tighten around the truth, so hours flow to what
actually works. A daily cap per strategy stops one channel from taking the day.
"""
from __future__ import annotations

import random
from .strategies import Score

SLOT_HOURS = 0.5


def allocate(scores: list[Score], hours_available: float, rng: random.Random,
             explore: float = 0.2) -> dict[str, float]:
    if not 0 <= explore <= 1:
        raise ValueError("explore must be between 0 and 1")
    live = [s for s in scores if s.strategy.status == "live"]
    hours: dict[str, float] = {}

    def has_room(sc: Score) -> bool:
        used = hours.get(sc.strategy.id, 0.0)
        attempts_after = (used + SLOT_HOURS) / (sc.strategy.minutes_per_attempt / 60)
        # Always allow at least one slot so a long attempt can still be scheduled once.
        return attempts_after <= sc.strategy.daily_cap or used == 0

    for _ in range(int(hours_available / SLOT_HOURS)):
        candidates = [sc for sc in live if has_room(sc)]
        if not candidates:
            break
        if rng.random() < explore:
            pick = min(candidates, key=lambda sc: (sc.trials, rng.random()))
        else:
            def sampled_value_per_hour(sc: Score) -> float:
                rate = rng.betavariate(sc.alpha, sc.beta)
                st = sc.strategy
                return (rate * st.value_per_success - st.cost_per_attempt) / (st.minutes_per_attempt / 60)
            pick = max(candidates, key=sampled_value_per_hour)
        hours[pick.strategy.id] = hours.get(pick.strategy.id, 0.0) + SLOT_HOURS
    return hours
