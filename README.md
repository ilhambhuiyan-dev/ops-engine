# ops-engine

A small, dependency-free Python engine that plans a remote team's day and routes effort to the growth strategies that actually work. It treats every growth channel the way a trader treats an edge: measure it, size it by evidence, cut it when the data says so.

## What it does

1. **Scores strategies** (`opsengine/strategies.py`). Each channel (named outreach, referrals, a marketplace listing...) is an experiment with an unknown success rate, modeled as a **Beta-Bernoulli posterior** updated by every logged attempt. For each it computes expected value per hour, the **break-even success rate** (money and time covered), the **probability of beating break-even** (Monte Carlo over the posterior), and a verdict: exploring, keep, **SCALE**, or **DROP**.
2. **Allocates hours with Thompson sampling** (`opsengine/allocator.py`). The day is split into 30-minute slots. Most slots go to the strategy with the highest *sampled* value per hour; a fixed share (default 20%) goes to the least-tested strategy so new ideas get a fair trial. Per-strategy daily caps stop one channel from taking the whole day, and blocked strategies get nothing.
3. **Plans each person's day** (`opsengine/planner.py`). Recurring tasks come due on their cadence, unfinished work carries over first, tasks with unmet dependencies are held and reported, and each person's day is filled by priority up to capacity, balancing load across people with the same role. **Time estimates self-calibrate** from logged durations: the median actual/estimate ratio per task kind (clamped) scales future estimates.

## Why Thompson sampling

Always picking the best average locks in early luck. Splitting evenly wastes hours on losers. Thompson sampling draws a plausible success rate for each strategy and picks the best draw: uncertain strategies sometimes draw high and get tested, and as evidence accumulates the draws tighten around the truth, so hours flow to what works. Tests show the proven strategy receives most hours while untested ones still get explored.

## Run it

Python 3.10+, standard library only.

```bash
python3 -m unittest discover -s tests -t .
python3 examples/demo.py
```

Example output:

```
S1 Personal email to named decision makers  rate  7.0%  break-even 0.5%  P(pays) 100%  EV/h 280.0  SCALE
S3 Marketplace listing                       rate  1.2%  break-even 5.0%  P(pays)   2%  EV/h  -2.5  DROP
Today's 6 hours, by Thompson sampling: {'S2': 2.0, 'S1': 4.0}
```

## Design notes

- **Decisions are explainable.** Every verdict comes with the numbers behind it (rate, break-even, probability, value per hour).
- **Drop and scale need evidence.** No verdict before 20 trials; DROP needs under a 5% chance of beating break-even; SCALE needs over 90% and a rate above the original assumption.
- **Deterministic by seed.** All randomness comes from an injected `random.Random`, so runs and tests are reproducible.
- **Pure functions.** Inputs are plain data classes; storage (CSV, a database, a spreadsheet) is the caller's choice.

## License

MIT
