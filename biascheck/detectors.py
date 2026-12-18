"""Behavioural-bias detectors.

Each detector takes the full list of trades plus a Config and returns zero or
more Findings. Detectors only flag a bias when the journal shows evidence of
it *and* enough trades to make the pattern meaningful.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from statistics import mean, median
from typing import Callable

from .journal import Trade

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}


@dataclass
class Config:
    revenge_window_minutes: float = 60.0  # trade opened this soon after a loss = "quick re-entry"
    size_jump: float = 1.5  # position this many times your median size = "sized up"
    streak_length: int = 3  # consecutive wins/losses that count as a streak
    disposition_ratio: float = 1.5  # losers held this many times longer than winners
    payoff_ratio: float = 0.8  # avg win / avg loss below this = winners cut short
    stop_overshoot: float = 1.25  # loss beyond this many R = stop moved or ignored
    min_sample: int = 3  # minimum wins/losses before ratio-based checks run


@dataclass
class Finding:
    bias: str
    severity: str  # low | medium | high
    summary: str
    evidence: list[str] = field(default_factory=list)
    trade_ids: list[str] = field(default_factory=list)
    tip: str = ""

    @property
    def rank(self) -> int:
        return SEVERITY_RANK[self.severity]


# ---------------------------------------------------------------- helpers


def money(x: float) -> str:
    sign = "-" if x < 0 else ""
    return f"{sign}${abs(x):,.2f}"


def duration(seconds: float) -> str:
    seconds = abs(seconds)
    if seconds < 3600:
        return f"{seconds / 60:.0f}m"
    if seconds < 86400:
        return f"{seconds / 3600:.1f}h"
    return f"{seconds / 86400:.1f}d"


def _median_size(trades: list[Trade]) -> float:
    return median(t.notional for t in trades) if trades else 0.0


def _ids(trades: list[Trade]) -> list[str]:
    return [t.id for t in trades]


def _labels(trades: list[Trade], limit: int = 5) -> str:
    shown = ", ".join(t.label() for t in trades[:limit])
    extra = len(trades) - limit
    return shown + (f" (+{extra} more)" if extra > 0 else "")


def _streak_before(trades: list[Trade]) -> dict[str, tuple[str | None, int]]:
    """For each trade, the win/loss streak among trades *closed* before it opened."""
    by_exit = sorted(trades, key=lambda t: t.exit_time)
    result = {}
    for t in trades:
        kind, n = None, 0
        for p in reversed([p for p in by_exit if p is not t and p.exit_time <= t.entry_time]):
            k = "win" if p.is_win else "loss" if p.is_loss else None
            if k is None or (kind is not None and k != kind):
                break
            kind, n = k, n + 1
        result[t.id] = (kind, n)
    return result


# -------------------------------------------------------------- detectors


def disposition_effect(trades: list[Trade], cfg: Config) -> list[Finding]:
    wins = [t for t in trades if t.is_win]
    losses = [t for t in trades if t.is_loss]
    if len(wins) < cfg.min_sample or len(losses) < cfg.min_sample:
        return []
    avg_w = mean(t.hold.total_seconds() for t in wins)
    avg_l = mean(t.hold.total_seconds() for t in losses)
    ratio = avg_l / max(avg_w, 60.0)
    if ratio < cfg.disposition_ratio:
        return []
    severity = "high" if ratio >= 3 else "medium" if ratio >= 2 else "low"
    longest = sorted(losses, key=lambda t: t.hold, reverse=True)[:3]
    return [
        Finding(
            bias="Disposition effect",
            severity=severity,
            summary=f"You hold losing trades {ratio:.1f}x longer than winning trades.",
            evidence=[
                f"Average hold: winners {duration(avg_w)}, losers {duration(avg_l)}.",
                f"Median hold: winners {duration(median(t.hold.total_seconds() for t in wins))}, "
                f"losers {duration(median(t.hold.total_seconds() for t in losses))}.",
                "Longest-held losers: "
                + ", ".join(f"{t.label()} ({duration(t.hold.total_seconds())}, {money(t.pnl)})" for t in longest),
            ],
            trade_ids=_ids(longest),
            tip="Set the exit before you enter. A losing trade gets closed at the stop, "
            "not held until it 'comes back to even'.",
        )
    ]


def winners_cut_short(trades: list[Trade], cfg: Config) -> list[Finding]:
    wins = [t for t in trades if t.is_win]
    losses = [t for t in trades if t.is_loss]
    if len(wins) < cfg.min_sample or len(losses) < cfg.min_sample:
        return []
    avg_win = mean(t.pnl for t in wins)
    avg_loss = abs(mean(t.pnl for t in losses))
    ratio = avg_win / avg_loss
    if ratio >= cfg.payoff_ratio:
        return []
    win_rate = len(wins) / (len(wins) + len(losses))
    breakeven = 1 / (1 + ratio)
    severity = "high" if win_rate < breakeven else "medium" if ratio < 0.6 else "low"
    biggest_loss = min(losses, key=lambda t: t.pnl)
    biggest_win = max(wins, key=lambda t: t.pnl)
    return [
        Finding(
            bias="Loss aversion: small wins, big losses",
            severity=severity,
            summary=f"Your average win is only {ratio:.2f}x your average loss.",
            evidence=[
                f"Average win {money(avg_win)} vs average loss {money(-avg_loss)}.",
                f"At this payoff you need a {breakeven:.0%} win rate to break even; yours is {win_rate:.0%}.",
                f"Largest win {biggest_win.label()} {money(biggest_win.pnl)}; "
                f"largest loss {biggest_loss.label()} {money(biggest_loss.pnl)}.",
            ],
            trade_ids=[biggest_loss.id],
            tip="Let winners run to the planned target or trail the stop; take partial profits "
            "if you must, but don't exit a working trade at the first wobble.",
        )
    ]


def revenge_trading(trades: list[Trade], cfg: Config) -> list[Finding]:
    losses = [t for t in trades if t.is_loss]
    if not losses:
        return []
    window = timedelta(minutes=cfg.revenge_window_minutes)
    normal = _median_size(trades)
    quick: dict[str, Trade] = {}
    trigger: dict[str, Trade] = {}
    for loss in losses:
        for t in trades:
            gap = t.entry_time - loss.exit_time
            if t is not loss and timedelta(0) <= gap <= window and t.id not in quick:
                quick[t.id] = t
                trigger[t.id] = loss
    revenge = [t for t in quick.values() if t.notional >= cfg.size_jump * normal]
    others = [t for t in trades if t.id not in quick]

    def win_rate(ts: list[Trade]) -> float:
        return sum(t.is_win for t in ts) / len(ts) if ts else 0.0

    underperform = (
        len(quick) >= 3 and others and sum(t.pnl for t in quick.values()) < 0
        and win_rate(list(quick.values())) < win_rate(others) - 0.15
    )
    if not revenge and not underperform:
        return []
    severity = "high" if len(revenge) >= 3 else "medium" if len(revenge) == 2 or underperform else "low"
    q = sorted(quick.values(), key=lambda t: t.entry_time)
    evidence = [
        f"{len(q)} trade(s) opened within {cfg.revenge_window_minutes:g} min of closing a loss: "
        f"win rate {win_rate(q):.0%} (vs {win_rate(others):.0%} otherwise), net {money(sum(t.pnl for t in q))}."
    ]
    for t in sorted(revenge, key=lambda t: t.entry_time):
        src = trigger[t.id]
        mins = (t.entry_time - src.exit_time).total_seconds() / 60
        evidence.append(
            f"{t.label()} opened {mins:.0f} min after {src.label()} lost {money(src.pnl)}, "
            f"at {t.notional / normal:.1f}x your normal size → {money(t.pnl)}."
        )
    return [
        Finding(
            bias="Revenge trading",
            severity=severity,
            summary=(
                f"{len(revenge)} time(s) you jumped back in right after a loss with a bigger position."
                if revenge
                else "Trades taken right after a loss perform clearly worse than your others."
            ),
            evidence=evidence,
            trade_ids=_ids(revenge or q),
            tip="After a losing trade, take a fixed cool-down (e.g. 30 min) and never increase size "
            "on the next trade. Consider a daily max-loss rule that ends the session.",
        )
    ]


def overtrading(trades: list[Trade], cfg: Config) -> list[Finding]:
    by_day: dict = defaultdict(list)
    for t in trades:
        by_day[t.entry_time.date()].append(t)
    if len(by_day) < 3:
        return []
    typical = median(len(v) for v in by_day.values())
    threshold = max(2 * typical, typical + 3)
    busy_days = {d: v for d, v in by_day.items() if len(v) >= threshold}
    if not busy_days:
        return []
    busy = [t for v in busy_days.values() for t in v]
    normal = [t for d, v in by_day.items() if d not in busy_days for t in v]
    busy_avg = mean(t.pnl for t in busy)
    normal_avg = mean(t.pnl for t in normal) if normal else 0.0
    if busy_avg >= normal_avg:
        return []
    severity = "high" if sum(t.pnl for t in busy) < 0 <= sum(t.pnl for t in normal) else "medium"
    days = ", ".join(
        f"{d.isoformat()} ({len(v)} trades, {money(sum(t.pnl for t in v))})" for d, v in sorted(busy_days.items())
    )
    return [
        Finding(
            bias="Overtrading",
            severity=severity,
            summary=f"On high-activity days your results get worse (typical day: {typical:g} trades).",
            evidence=[
                f"Busy days: {days}.",
                f"Average P&L per trade: {money(busy_avg)} on busy days vs {money(normal_avg)} on normal days.",
            ],
            trade_ids=_ids(busy),
            tip=f"Cap yourself at around {max(int(typical) + 1, 2)} trades a day and only take A+ setups "
            "from your playbook.",
        )
    ]


def _sizing_after_streak(trades: list[Trade], cfg: Config, kind: str) -> list[Finding]:
    streaks = _streak_before(trades)
    normal = _median_size(trades)
    after = [t for t in trades if streaks[t.id][0] == kind and streaks[t.id][1] >= cfg.streak_length]
    upsized = [t for t in after if t.notional >= cfg.size_jump * normal]
    if not upsized:
        return []
    net = sum(t.pnl for t in upsized)
    severity = "high" if len(upsized) >= 2 and net < 0 else "medium" if len(upsized) >= 2 or net < 0 else "low"
    evidence = [
        f"{t.label()}: after {streaks[t.id][1]} {'wins' if kind == 'win' else 'losses'} in a row, sized {t.notional / normal:.1f}x normal → {money(t.pnl)}."
        for t in upsized
    ]
    evidence.append(f"Net result of those upsized trades: {money(net)}.")
    if kind == "win":
        return [
            Finding(
                bias="Overconfidence after a winning streak (hot-hand)",
                severity=severity,
                summary=f"You increased size {len(upsized)} time(s) after {cfg.streak_length}+ straight wins.",
                evidence=evidence,
                trade_ids=_ids(upsized),
                tip="Past wins don't raise the odds of the next trade. Keep risk per trade fixed "
                "(e.g. 1% of account) regardless of recent results.",
            )
        ]
    return [
        Finding(
            bias="Loss chasing (gambler's fallacy)",
            severity=severity,
            summary=f"You increased size {len(upsized)} time(s) after {cfg.streak_length}+ straight losses.",
            evidence=evidence,
            trade_ids=_ids(upsized),
            tip="A losing streak doesn't make a win 'due'. Cut size, or stop for the day, after a run of losses.",
        )
    ]


def hot_hand(trades: list[Trade], cfg: Config) -> list[Finding]:
    return _sizing_after_streak(trades, cfg, "win")


def loss_chasing(trades: list[Trade], cfg: Config) -> list[Finding]:
    return _sizing_after_streak(trades, cfg, "loss")


def stop_violations(trades: list[Trade], cfg: Config) -> list[Finding]:
    with_stop = [t for t in trades if t.r_multiple is not None]
    viol = sorted(
        (t for t in with_stop if t.r_multiple < -cfg.stop_overshoot), key=lambda t: t.r_multiple  # type: ignore[operator]
    )
    if not viol:
        return []
    frac = len(viol) / len(with_stop)
    severity = "high" if frac >= 0.25 or len(viol) >= 3 else "medium" if len(viol) >= 2 else "low"
    excess = sum(t.pnl + (t.planned_risk or 0) for t in viol)
    evidence = [
        f"{len(viol)} of {len(with_stop)} trades with a planned stop lost more than {cfg.stop_overshoot:g}R.",
        f"Money lost beyond your planned risk: {money(excess)}.",
    ]
    evidence += [f"{t.label()}: planned -1R, realised {t.r_multiple:.2f}R ({money(t.pnl)})." for t in viol[:5]]
    return [
        Finding(
            bias="Moving or ignoring stops",
            severity=severity,
            summary="Losses regularly run past the stop you planned.",
            evidence=evidence,
            trade_ids=_ids(viol),
            tip="Place a hard stop order at entry and never widen it. Slippage happens; repeated -2R losses mean "
            "the stop is being moved.",
        )
    ]


def averaging_down(trades: list[Trade], cfg: Config) -> list[Finding]:
    groups: dict = defaultdict(list)
    for t in trades:
        if t.entry_price is not None:
            groups[(t.symbol, t.side)].append(t)
    adds: list[tuple[Trade, Trade]] = []
    for group in groups.values():
        for t in group:
            for p in group:
                if p is t or not (p.entry_time < t.entry_time < p.exit_time):
                    continue
                worse = t.entry_price < p.entry_price if t.side == "long" else t.entry_price > p.entry_price
                if worse:
                    adds.append((p, t))
                    break
    if not adds:
        return []
    involved = {x.id: x for pair in adds for x in pair}
    net = sum(t.pnl for t in involved.values())
    severity = "high" if len(adds) >= 3 and net < 0 else "medium" if net < 0 else "low"
    evidence = [
        f"{t.label()}: added at {t.entry_price:g} while {p.label()} (entered {p.entry_price:g}) was still open and "
        f"under water."
        for p, t in adds[:5]
    ]
    evidence.append(f"Combined result of these positions: {money(net)}.")
    return [
        Finding(
            bias="Anchoring: averaging down",
            severity=severity,
            summary=f"You added to a losing position {len(adds)} time(s) instead of respecting the original plan.",
            evidence=evidence,
            trade_ids=list(involved),
            tip="Your entry price is irrelevant to the market. Only add to positions that are working, "
            "and only if it was in the plan.",
        )
    ]


LEXICON: dict[str, tuple[list[str], str]] = {
    "FOMO / chasing entries": (
        [r"\bfomo\b", r"\bchas(e|ed|ing)\b", r"\bmiss(ed|ing)? (out|the move)\b", r"\bdidn'?t want to miss\b",
         r"\bjump(ed)? in\b", r"\bran away\b", r"\beveryone (is|was)\b", r"\bpiled in\b"],
        "Write the entry trigger in your plan before the open. If price has already left the zone, the trade is gone.",
    ),
    "Revenge / tilt": (
        [r"\b(get|make|win) (it|that|my money|some) back\b", r"\brevenge\b", r"\bangry\b", r"\bfrustrat\w*",
         r"\btilt(ed)?\b", r"\bmad\b", r"\bpissed\b", r"\bfurious\b"],
        "Name the emotion and step away. Strong negative emotion is a stop-trading signal, not an entry signal.",
    ),
    "Overconfidence": (
        [r"\bsure thing\b", r"\bcan'?t (lose|miss)\b", r"\beasy money\b", r"\bguaranteed\b", r"\bno[- ]brainer\b",
         r"\ball[- ]in\b", r"\bbet the farm\b", r"\bfree money\b", r"\bon fire\b", r"\bunstoppable\b",
         r"\bsized up\b"],
        "Certainty is a warning sign. Size every trade by your fixed risk rule, never by conviction.",
    ),
    "Hope / denial": (
        [r"\bhop(e|ed|es|ing)\b", r"\bpray\w*", r"\bcomes? back\b", r"\b(should|will|gonna|for a) bounce\b",
         r"\bit'?ll turn\b", r"\bjust (wait|hold)\b", r"\bbreak ?even\b"],
        "Hope is not a stop. If the reason for the trade is gone, so is the trade.",
    ),
    "Fear / exiting early": (
        [r"\bnervous\b", r"\bscared\b", r"\bafraid\b", r"\bpanic\w*", r"\bspooked\b", r"\bjitter\w*",
         r"\bcouldn'?t watch\b"],
        "Use a predefined target or trailing stop so fear doesn't decide the exit.",
    ),
}


def emotional_language(trades: list[Trade], cfg: Config) -> list[Finding]:
    findings = []
    for category, (patterns, tip) in LEXICON.items():
        regex = re.compile("|".join(patterns), re.IGNORECASE)
        hits = [t for t in trades if t.notes and regex.search(t.notes.replace("’", "'"))]
        if not hits:
            continue
        net = sum(t.pnl for t in hits)
        severity = "high" if len(hits) >= 3 and net < 0 else "medium" if len(hits) >= 2 else "low"
        evidence = [f"{len(hits)} trade(s) with this language in the notes, net {money(net)}."]
        for t in hits[:4]:
            note = t.notes if len(t.notes) <= 90 else t.notes[:87] + "..."
            evidence.append(f'{t.label()} ({money(t.pnl)}): "{note}"')
        findings.append(
            Finding(
                bias=f"{category} (from your notes)",
                severity=severity,
                summary=f"Your own notes show {category} language on {len(hits)} trade(s).",
                evidence=evidence,
                trade_ids=_ids(hits),
                tip=tip,
            )
        )
    return findings


Detector = Callable[[list[Trade], Config], list[Finding]]

DETECTORS: dict[str, Detector] = {
    "disposition": disposition_effect,
    "payoff": winners_cut_short,
    "revenge": revenge_trading,
    "overtrading": overtrading,
    "hot-hand": hot_hand,
    "loss-chasing": loss_chasing,
    "stops": stop_violations,
    "averaging-down": averaging_down,
    "notes": emotional_language,
}
