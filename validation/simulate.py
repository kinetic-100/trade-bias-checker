"""Measure false-positive and detection rates of every detector on simulated traders.

    python3 validation/simulate.py            # writes docs/VALIDATION.md
    python3 validation/simulate.py --runs 50  # quicker

Each run generates a synthetic journal (about 100 trades over 40 trading days) for one of these traders:

- "unbiased": a disciplined trader whose behaviour does not depend on past results. Fixed $ risk per trade
  (±20% noise), stop distance 0.5-2% of price (so share count, and notional value, vary about 4x), holding
  time independent of outcome, stops respected (worst fill -1.1R), neutral notes. Any finding here is a
  false positive.
- one trader per bias, identical to "unbiased" except that one behaviour is injected at a known rate.

Every detector is run on every journal, and the share of journals in which it fires is reported at each
confidence level. The simulation is seeded, so results are reproducible.
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from biascheck.detectors import CONFIDENCE_RANK, DETECTORS, Config  # noqa: E402
from biascheck.journal import Trade  # noqa: E402

PRICES = {"AAA": 20.0, "BBB": 55.0, "CCC": 120.0, "DDD": 310.0, "EEE": 480.0}
NEUTRAL_NOTES = ["", "", "A setup", "followed plan", "per playbook", "trend day", "clean entry"]
EMOTIONAL_NOTES = ["FOMO, it was running", "need to make it back", "can't lose here", "hoping it comes back",
                   "nervous, took it early", "chased the breakout"]
SCENARIOS = ["unbiased", "disposition", "payoff", "revenge", "overtrading", "hot-hand", "loss-chasing", "stops",
             "averaging-down", "notes"]


def simulate(scenario: str, rng: random.Random, days: int = 40, rate: float | None = None) -> list[Trade]:
    """`rate` overrides how often the injected behaviour happens (probability per eligible trade/day)."""

    def chance(default: float) -> bool:
        return rng.random() < (default if rate is None else rate)

    trades: list[Trade] = []
    outcomes: list[bool] = []  # win/loss history, in exit order
    day0 = datetime(2026, 1, 5, 9, 30)
    tid = 0
    for d in range(days):
        busy = scenario == "overtrading" and chance(0.2)
        t = day0 + timedelta(days=d) + timedelta(minutes=rng.uniform(5, 60))
        close = day0 + timedelta(days=d, hours=6, minutes=30)
        while t < close - timedelta(minutes=30):
            tid += 1
            symbol = rng.choice(list(PRICES))
            price = PRICES[symbol] * rng.uniform(0.9, 1.1)
            side = "long" if rng.random() < 0.7 else "short"
            direction = 1 if side == "long" else -1
            stop_dist = price * rng.uniform(0.005, 0.02)
            risk = 100 * rng.uniform(0.8, 1.2)

            # --- behaviour that depends on the recent past
            streak_kind, streak = None, 0
            for o in reversed(outcomes):
                if streak_kind is None:
                    streak_kind = o
                if o != streak_kind:
                    break
                streak += 1
            last_loss = bool(outcomes) and outcomes[-1] is False and trades and trades[-1].exit_time >= t - timedelta(minutes=90)
            if scenario == "revenge" and last_loss and chance(0.6):
                t = trades[-1].exit_time + timedelta(minutes=rng.uniform(5, 30))
                risk *= rng.uniform(2, 3)
            if scenario == "hot-hand" and streak_kind is True and streak >= 3 and chance(0.7):
                risk *= rng.uniform(2, 3)
            if scenario == "loss-chasing" and streak_kind is False and streak >= 3 and chance(0.7):
                risk *= rng.uniform(2, 3)

            qty = max(1, round(risk / stop_dist))
            win_p = 0.30 if busy else 0.45
            payoff_hi = 1.0 if scenario == "payoff" else 2.5
            payoff_lo = 0.3 if scenario == "payoff" else 1.0
            if rng.random() < win_p:
                r = rng.uniform(payoff_lo, payoff_hi)
            else:
                r = -rng.uniform(0.85, 1.1)
                if scenario == "stops" and chance(0.25):
                    r = -rng.uniform(1.6, 3.0)
            hold = rng.lognormvariate(3.8, 0.6)  # minutes, median ~45
            if busy:
                hold *= 0.4
            if scenario == "disposition" and r < 0:
                hold *= rng.uniform(3, 8)
            entry = t
            exit_ = entry + timedelta(minutes=hold)
            exit_price = price + r * stop_dist * direction
            notes = rng.choice(EMOTIONAL_NOTES) if scenario == "notes" and chance(0.15) else rng.choice(NEUTRAL_NOTES)
            trade = Trade(id=str(tid), symbol=symbol, side=side, entry_time=entry, exit_time=exit_,
                          entry_price=round(price, 2), exit_price=round(exit_price, 2), quantity=qty, fees=1.0,
                          stop=round(price - stop_dist * direction, 2), notes=notes)
            trades.append(trade)

            if scenario == "averaging-down" and r < 0 and chance(0.3):
                tid += 1
                add_price = price - 0.5 * stop_dist * direction
                trades.append(Trade(id=str(tid), symbol=symbol, side=side, entry_time=entry + (exit_ - entry) / 2,
                                    exit_time=exit_, entry_price=round(add_price, 2),
                                    exit_price=round(exit_price, 2), quantity=qty, fees=1.0,
                                    stop=trade.stop, notes=rng.choice(NEUTRAL_NOTES)))
            outcomes.append(trade.pnl > 0)
            gap = rng.uniform(2, 10) if busy else rng.uniform(10, 90)
            t = exit_ + timedelta(minutes=gap)
    return trades


def fire_rates(scenario: str, runs: int, seed: int, cfg: Config, rate: float | None = None) -> dict[str, list[float]]:
    """Per detector: share of journals with a finding at >= low, >= medium, and high confidence."""
    counts = {name: [0, 0, 0] for name in DETECTORS}
    rng = random.Random(f"{seed}-{scenario}-{rate}")
    sizes = []
    for _ in range(runs):
        trades = simulate(scenario, rng, rate=rate)
        sizes.append(len(trades))
        for name, detector in DETECTORS.items():
            findings = detector(trades, cfg)
            if not findings:
                continue
            best = max(CONFIDENCE_RANK[f.confidence] for f in findings)
            for level in range(best):
                counts[name][level] += 1
    rates = {name: [c / runs for c in cs] for name, cs in counts.items()}
    rates["_trades"] = [sum(sizes) / len(sizes)]
    return rates


def pct(x: float) -> str:
    return f"{x:.0%}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs", type=int, default=300)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--output", default=str(ROOT / "docs" / "VALIDATION.md"))
    args = ap.parse_args()

    risk_cfg, notional_cfg = Config(), Config(size_basis="notional")
    null_risk = fire_rates("unbiased", args.runs, args.seed, risk_cfg)
    null_notional = fire_rates("unbiased", args.runs, args.seed, notional_cfg)
    biased = {s: fire_rates(s, args.runs, args.seed, risk_cfg) for s in SCENARIOS[1:]}
    size_based = ["revenge", "hot-hand", "loss-chasing"]
    biased_notional = {s: fire_rates(s, args.runs, args.seed, notional_cfg) for s in size_based}

    lines = [
        "# Validation: false positives and detection rates",
        "",
        f"Generated by `python3 validation/simulate.py --runs {args.runs} --seed {args.seed}`. Each figure is the "
        f"share of {args.runs} simulated journals (about {null_risk['_trades'][0]:.0f} trades each) in which the "
        "detector raised a finding at that confidence or higher. See the docstring in "
        "[`validation/simulate.py`](../validation/simulate.py) for exactly how each trader is simulated.",
        "",
        "## 1. False positives: a disciplined trader with no injected bias",
        "",
        "Lower is better. Position size compared by $ risk (the default whenever every trade has a stop) and, for "
        "comparison, by notional value.",
        "",
        "| Detector | Any confidence | Medium+ | High | Any, sized by notional |",
        "|---|---|---|---|---|",
    ]
    for name in DETECTORS:
        a, m, h = null_risk[name]
        lines.append(f"| `{name}` | {pct(a)} | {pct(m)} | {pct(h)} | {pct(null_notional[name][0])} |")
    lines += [
        "",
        "## 2. Detection rate: the same trader with one bias injected",
        "",
        "Higher is better. Each row injects one behaviour; the first three columns are for the detector that "
        "should catch it, the last is the highest rate at which any *other* detector fired (cross-talk).",
        "",
        "| Injected behaviour | Rate injected | Detected (any) | Medium+ | High | Any, sized by notional | Most cross-talk |",
        "|---|---|---|---|---|---|---|",
    ]
    injected = {
        "disposition": "losers held 3-8x longer",
        "payoff": "wins 0.3-1.0R instead of 1-2.5R",
        "revenge": "60% of losses followed within 30 min by a 2-3x risk trade",
        "overtrading": "20% of days have rapid-fire trading at a 30% win rate",
        "hot-hand": "70% of trades after 3+ wins at 2-3x risk",
        "loss-chasing": "70% of trades after 3+ losses at 2-3x risk",
        "stops": "25% of losers run to -1.6R...-3R",
        "averaging-down": "30% of losers get an add at a worse price",
        "notes": "15% of notes contain emotional language",
    }
    for s, rates in biased.items():
        a, m, h = rates[s]
        others = [(rates[n][0] - null_risk[n][0], n) for n in DETECTORS if n != s]
        excess, worst = max(others)
        cross = f"`{worst}` {pct(rates[worst][0])} (null {pct(null_risk[worst][0])})" if excess > 0.05 else "none"
        notional = pct(biased_notional[s][s][0]) if s in biased_notional else "n/a"
        lines.append(f"| `{s}` | {injected[s]} | {pct(a)} | {pct(m)} | {pct(h)} | {notional} | {cross} |")
    dose_rates = [0.05, 0.1, 0.25, 0.5]
    dose_scenarios = ["revenge", "overtrading", "hot-hand", "loss-chasing", "stops", "averaging-down", "notes"]
    lines += [
        "",
        "## 3. Sensitivity: how often must the behaviour happen to be caught?",
        "",
        "Detection rate at medium or high confidence when the behaviour happens with the given probability on each "
        "eligible occasion (after a loss, after a streak, per losing trade, per day or per note). Sized by risk.",
        "",
        "| Injected behaviour | " + " | ".join(f"{r:.0%}" for r in dose_rates) + " |",
        "|---|" + "---|" * len(dose_rates),
    ]
    for s in dose_scenarios:
        row = [pct(fire_rates(s, args.runs, args.seed, risk_cfg, rate=r)[s][1]) for r in dose_rates]
        lines.append(f"| `{s}` | " + " | ".join(row) + " |")
    lines += [
        "",
        "## Limits",
        "",
        "- These are synthetic traders. The rates show how the detectors behave when the truth is known; they are "
        "not an estimate of how often real traders have these biases.",
        "- The notes detector is keyword-based, so its false-positive rate here is 0% by construction. On real "
        "notes, negation and sarcasm ('not chasing this time') will cause false positives.",
        "- `overtrading` compares each day with your typical day, so if you overtrade on most days it becomes your "
        "typical day and detection falls (see the 50% column above).",
        "- `revenge` and `loss-chasing` measure overlapping behaviour (sizing up after losses), so each fires on the "
        "other's trader. Revenge is about minutes after a single loss; loss chasing is about a streak.",
        "- Detection depends on how strongly and how often a bias shows up. A trader who revenge-trades twice a "
        "year won't be caught in 100 trades, and the report should say low confidence in that case.",
        "",
    ]
    Path(args.output).write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
