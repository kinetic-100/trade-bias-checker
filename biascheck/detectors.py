"""Behavioural-pattern detectors.

Each detector takes the full list of trades plus a Config and returns zero or
more Findings. A finding reports a *pattern* in the journal that is consistent
with a known bias. It does not prove the psychological cause, so every finding
also carries:

- ``confidence``: how sure we are that the pattern is real rather than chance.
  For comparisons (e.g. "losers are held longer than winners") this comes from
  a one-sided Mann-Whitney U test; for directly observed rule breaks (a loss
  past the planned stop) it comes from how often it happened.
- ``alternatives``: innocent explanations that would produce the same pattern.
- ``references``: research describing the bias.
- ``cost``: P&L associated with the flagged trades, an association, not a
  causal estimate.

Trades tagged ``#planned`` (in notes or setup) are treated as intentional and
left out of every check except the stop check.
"""

from __future__ import annotations

import math
import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta
from statistics import mean, median
from typing import Callable

from .journal import Trade
from .stats import P_HIGH, confidence_from_count, confidence_from_p, mann_whitney_greater

SEVERITY_RANK = {"low": 1, "medium": 2, "high": 3}
CONFIDENCE_RANK = {"low": 1, "medium": 2, "high": 3}


@dataclass
class Config:
    revenge_window_minutes: float = 60.0  # trade opened this soon after a loss = "quick re-entry"
    size_jump: float = 1.5  # position this many times your median size = "sized up"
    streak_length: int = 3  # consecutive wins/losses that count as a streak
    disposition_ratio: float = 1.5  # losers held this many times longer than winners
    payoff_ratio: float = 0.8  # avg win / avg loss below this = winners cut short
    stop_overshoot: float = 1.25  # loss beyond this many R = stop moved or ignored
    min_sample: int = 3  # minimum wins/losses before ratio-based checks run
    size_basis: str = "auto"  # "risk" ($ at risk to the stop), "notional" (price x qty) or "auto"


@dataclass
class Finding:
    bias: str
    severity: str  # low | medium | high: how large the effect is
    confidence: str  # low | medium | high: how sure we are the pattern is not chance
    summary: str
    evidence: list[str] = field(default_factory=list)
    trade_ids: list[str] = field(default_factory=list)
    tip: str = ""
    alternatives: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    test: str = ""  # what the confidence is based on
    p_value: float | None = None
    cost: float | None = None  # P&L associated with the pattern (negative = cost)
    cost_basis: str = ""

    @property
    def rank(self) -> int:
        return SEVERITY_RANK[self.severity]

    @property
    def confidence_rank(self) -> int:
        return CONFIDENCE_RANK[self.confidence]


# -------------------------------------------------------------- references

_SHEFRIN = ("Shefrin, H. & Statman, M. (1985). The disposition to sell winners too early and ride losers too "
            "long: Theory and evidence. Journal of Finance, 40(3), 777-790.")
_ODEAN98 = "Odean, T. (1998). Are investors reluctant to realize their losses? Journal of Finance, 53(5), 1775-1798."
_KT79 = ("Kahneman, D. & Tversky, A. (1979). Prospect theory: An analysis of decision under risk. "
         "Econometrica, 47(2), 263-291.")
_THALER = ("Thaler, R. H. & Johnson, E. J. (1990). Gambling with the house money and trying to break even: The "
           "effects of prior outcomes on risky choice. Management Science, 36(6), 643-660.")

REFERENCES: dict[str, list[str]] = {
    "disposition": [_SHEFRIN, _ODEAN98],
    "payoff": [_KT79, _SHEFRIN],
    "revenge": [
        _THALER,
        "Coval, J. D. & Shumway, T. (2005). Do behavioral biases affect prices? Journal of Finance, 60(1), 1-34.",
    ],
    "overtrading": [
        "Barber, B. M. & Odean, T. (2000). Trading is hazardous to your wealth: The common stock investment "
        "performance of individual investors. Journal of Finance, 55(2), 773-806.",
        "Odean, T. (1999). Do investors trade too much? American Economic Review, 89(5), 1279-1298.",
    ],
    "hot-hand": [
        "Gervais, S. & Odean, T. (2001). Learning to be overconfident. Review of Financial Studies, 14(1), 1-27.",
        "Gilovich, T., Vallone, R. & Tversky, A. (1985). The hot hand in basketball: On the misperception of "
        "random sequences. Cognitive Psychology, 17(3), 295-314.",
        _THALER,
    ],
    "loss-chasing": [
        "Tversky, A. & Kahneman, D. (1971). Belief in the law of small numbers. Psychological Bulletin, 76(2), "
        "105-110.",
        _THALER,
    ],
    "stops": [_KT79, _ODEAN98],
    "averaging-down": [
        "Tversky, A. & Kahneman, D. (1974). Judgment under uncertainty: Heuristics and biases. Science, 185(4157), "
        "1124-1131.",
        _SHEFRIN,
    ],
    "notes": [
        "Lo, A. W. & Repin, D. V. (2002). The psychophysiology of real-time financial risk processing. Journal of "
        "Cognitive Neuroscience, 14(3), 323-339.",
        "Lo, A. W., Repin, D. V. & Steenbarger, B. N. (2005). Fear and greed in financial markets: A clinical study "
        "of day-traders. American Economic Review, 95(2), 352-359.",
    ],
}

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


def fmt_p(p: float | None) -> str:
    if p is None:
        return "p = n/a"
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def _ids(trades: list[Trade]) -> list[str]:
    return [t.id for t in trades]


def _behaviour(trades: list[Trade]) -> list[Trade]:
    """Trades eligible for behaviour checks: everything not tagged #planned."""
    return [t for t in trades if not t.planned]


def resolve_size_basis(trades: list[Trade], cfg: Config) -> str:
    """Compare position sizes by $ risk when every trade has a stop, else by notional value.

    Risk is the better yardstick: a trader using fixed-risk sizing buys more shares when the stop is
    tight, which looks like "sizing up" in notional terms but isn't.
    """
    if cfg.size_basis in ("risk", "notional"):
        return cfg.size_basis
    return "risk" if trades and all(t.planned_risk for t in trades) else "notional"


def size_of(t: Trade, basis: str) -> float:
    if basis == "risk" and t.planned_risk:
        return t.planned_risk
    return t.notional


def _basis_label(basis: str) -> str:
    return "$ risked to the stop" if basis == "risk" else "notional value (price x quantity)"


def _streak_before(trades: list[Trade]) -> dict[str, tuple[str | None, int]]:
    """For each trade, the win/loss streak among trades *closed* before it opened (one sweep, O(n log n))."""

    def outcome(p: Trade) -> str | None:
        return "win" if p.is_win else "loss" if p.is_loss else None

    def slow(t: Trade) -> tuple[str | None, int]:  # used for zero-length trades, which would count themselves
        kind, n = None, 0
        for p in reversed([p for p in by_exit if p is not t and p.exit_time <= t.entry_time]):
            k = outcome(p)
            if k is None or (kind is not None and k != kind):
                break
            kind, n = k, n + 1
        return kind, n

    by_exit = sorted(trades, key=lambda t: t.exit_time)
    result: dict[str, tuple[str | None, int]] = {}
    i, kind, n = 0, None, 0
    for t in sorted(trades, key=lambda t: t.entry_time):
        while i < len(by_exit) and by_exit[i].exit_time <= t.entry_time:
            k = outcome(by_exit[i])
            kind, n = (None, 0) if k is None else (k, n + 1) if k == kind else (k, 1)
            i += 1
        result[t.id] = slow(t) if t.exit_time <= t.entry_time else (kind, n)
    return result


def upsize_threshold(sizes: list[float], cfg: Config) -> float:
    """Multiple of the median size that counts as "sized up".

    At least ``cfg.size_jump``, and higher when the trader's sizes normally vary a lot: a size must also sit
    3 robust standard deviations (1.4826 x MAD of log size) above the median. Without this, a trader who
    sizes by risk and has stops of different widths looks like they "size up" all the time when size is
    measured by notional value.
    """
    logs = [math.log(x) for x in sizes if x > 0]
    if len(logs) < 5:
        return cfg.size_jump
    mid = median(logs)
    mad = median(abs(x - mid) for x in logs)
    return max(cfg.size_jump, math.exp(3 * 1.4826 * mad))


def _extra_size_pnl(trades: list[Trade], basis: str, normal: float) -> float:
    """The share of P&L that came from size above the median: pnl x (1 - median/size)."""
    return sum(t.pnl * (1 - normal / size_of(t, basis)) for t in trades if size_of(t, basis) > 0)


# -------------------------------------------------------------- detectors


def disposition_effect(trades: list[Trade], cfg: Config) -> list[Finding]:
    ts = _behaviour(trades)
    wins = [t for t in ts if t.is_win]
    losses = [t for t in ts if t.is_loss]
    if len(wins) < cfg.min_sample or len(losses) < cfg.min_sample:
        return []
    hw = [t.hold.total_seconds() for t in wins]
    hl = [t.hold.total_seconds() for t in losses]
    ratio = mean(hl) / max(mean(hw), 60.0)
    if ratio < cfg.disposition_ratio:
        return []
    p = mann_whitney_greater(hl, hw)
    severity = "high" if ratio >= 3 else "medium" if ratio >= 2 else "low"
    longest_win = max(hw)
    long_losers = sorted((t for t in losses if t.hold.total_seconds() > longest_win), key=lambda t: t.pnl)
    longest = sorted(losses, key=lambda t: t.hold, reverse=True)[:3]
    return [
        Finding(
            bias="Disposition effect",
            severity=severity,
            confidence=confidence_from_p(p),
            summary=f"On average you hold losing trades {ratio:.1f}x longer than winning trades.",
            evidence=[
                f"Average hold: winners {duration(mean(hw))}, losers {duration(mean(hl))}.",
                f"Median hold: winners {duration(median(hw))}, losers {duration(median(hl))}.",
                f"{len(long_losers)} loser(s) were held longer than your longest winner "
                f"({duration(longest_win)}).",
                "Longest-held losers: "
                + ", ".join(f"{t.label()} ({duration(t.hold.total_seconds())}, {money(t.pnl)})" for t in longest),
            ],
            trade_ids=_ids(long_losers or longest),
            tip="Set the exit before you enter. A losing trade gets closed at the stop, "
            "not held until it 'comes back to even'.",
            alternatives=[
                "Your strategy may deliberately give some trades more time (e.g. swing setups with wide stops). "
                "Tag those #planned.",
                "A few long-held losers can come from overnight or weekend gaps rather than a decision to hold. "
                "If the median holds are close, the average is being driven by a handful of trades.",
            ],
            references=REFERENCES["disposition"],
            test=f"Mann-Whitney U, losers' holding times > winners' ({len(hl)} vs {len(hw)} trades), {fmt_p(p)}",
            p_value=p,
            cost=sum(t.pnl for t in long_losers) if long_losers else None,
            cost_basis="net P&L of losers held longer than your longest winner",
        )
    ]


def winners_cut_short(trades: list[Trade], cfg: Config) -> list[Finding]:
    ts = _behaviour(trades)
    wins = [t for t in ts if t.is_win]
    losses = [t for t in ts if t.is_loss]
    if len(wins) < cfg.min_sample or len(losses) < cfg.min_sample:
        return []
    avg_win = mean(t.pnl for t in wins)
    avg_loss = abs(mean(t.pnl for t in losses))
    ratio = avg_win / avg_loss
    if ratio >= cfg.payoff_ratio:
        return []
    p = mann_whitney_greater([abs(t.pnl) for t in losses], [t.pnl for t in wins])
    win_rate = len(wins) / (len(wins) + len(losses))
    breakeven = 1 / (1 + ratio)
    severity = "high" if win_rate < breakeven else "medium" if ratio < 0.6 else "low"
    biggest_loss = min(losses, key=lambda t: t.pnl)
    biggest_win = max(wins, key=lambda t: t.pnl)
    return [
        Finding(
            bias="Loss aversion: small wins, big losses",
            severity=severity,
            confidence=confidence_from_p(p),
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
            alternatives=[
                "Some strategies (mean reversion, option selling) are built for a high win rate with small wins "
                "and occasional large losses. Judge this against your strategy's expected payoff.",
                "Large losses may come from gaps or slippage rather than reluctance to exit.",
            ],
            references=REFERENCES["payoff"],
            test=f"Mann-Whitney U, loss sizes > win sizes ({len(losses)} vs {len(wins)} trades), {fmt_p(p)}",
            p_value=p,
        )
    ]


def revenge_trading(trades: list[Trade], cfg: Config) -> list[Finding]:
    ts = _behaviour(trades)
    losses = [t for t in trades if t.is_loss]  # any loss, planned or not, can trigger a revenge trade
    if not losses or len(ts) < 2:
        return []
    basis = resolve_size_basis(ts, cfg)
    window = timedelta(minutes=cfg.revenge_window_minutes)
    normal = median(size_of(t, basis) for t in ts)
    jump = upsize_threshold([size_of(t, basis) for t in ts], cfg)
    quick: dict[str, Trade] = {}
    trigger: dict[str, Trade] = {}
    by_entry = sorted(ts, key=lambda t: t.entry_time)
    entries = [t.entry_time for t in by_entry]
    for loss in losses:
        lo, hi = bisect_left(entries, loss.exit_time), bisect_right(entries, loss.exit_time + window)
        for t in by_entry[lo:hi]:
            if t is not loss and t.id not in quick:
                quick[t.id] = t
                trigger[t.id] = loss
    q = sorted(quick.values(), key=lambda t: t.entry_time)
    others = [t for t in ts if t.id not in quick]
    upsized = [t for t in q if size_of(t, basis) >= jump * normal]
    p_size = mann_whitney_greater([size_of(t, basis) for t in q], [size_of(t, basis) for t in others])
    p_perf = mann_whitney_greater([t.pnl for t in others], [t.pnl for t in q])
    # Without a size increase, only flag when the underperformance is clearly not chance.
    underperform = len(q) >= 3 and sum(t.pnl for t in q) < 0 and p_perf is not None and p_perf < P_HIGH
    if not upsized and not underperform:
        return []

    def win_rate(xs: list[Trade]) -> float:
        return sum(t.is_win for t in xs) / len(xs) if xs else 0.0

    severity = "high" if len(upsized) >= 3 else "medium" if len(upsized) == 2 or underperform else "low"
    evidence = [
        f"{len(q)} trade(s) opened within {cfg.revenge_window_minutes:g} min of closing a loss: "
        f"win rate {win_rate(q):.0%} (vs {win_rate(others):.0%} otherwise), net {money(sum(t.pnl for t in q))} "
        f"(worse than your other trades: {fmt_p(p_perf)}).",
    ]
    for t in upsized:
        src = trigger[t.id]
        mins = (t.entry_time - src.exit_time).total_seconds() / 60
        evidence.append(
            f"{t.label()} opened {mins:.0f} min after {src.label()} lost {money(src.pnl)}, "
            f"at {size_of(t, basis) / normal:.1f}x your median size → {money(t.pnl)}."
        )
    if upsized and jump > cfg.size_jump:
        evidence.append(f"Your sizes vary a lot, so only trades at {jump:.1f}x your median or more count as sized up.")
    if upsized:
        p, test = p_size, (f"Mann-Whitney U, size of post-loss trades > size of other trades "
                           f"({len(q)} vs {len(others)} trades, size = {_basis_label(basis)}), {fmt_p(p_size)}")
        cost, cost_basis = _extra_size_pnl(upsized, basis, normal), "P&L from the size above your median on these trades"
    else:
        p, test = p_perf, (f"Mann-Whitney U, P&L of other trades > P&L of post-loss trades "
                           f"({len(others)} vs {len(q)} trades), {fmt_p(p_perf)}")
        cost, cost_basis = sum(t.pnl for t in q), "net P&L of trades opened soon after a loss"
    return [
        Finding(
            bias="Revenge trading",
            severity=severity,
            confidence=confidence_from_p(p),
            summary=(
                f"{len(upsized)} time(s) you jumped back in right after a loss with a bigger position."
                if upsized
                else "Trades taken right after a loss perform clearly worse than your others."
            ),
            evidence=evidence,
            trade_ids=_ids(upsized or q),
            tip="After a losing trade, take a fixed cool-down (e.g. 30 min) and never increase size "
            "on the next trade. Consider a daily max-loss rule that ends the session.",
            alternatives=[
                "The next setup may genuinely have been higher quality, or used a tighter stop (more shares for the "
                "same risk)." + ("" if basis == "risk" else " Record a stop on every trade so size is compared by "
                                 "risk instead of notional value."),
                "If the size change was part of your plan, tag the trade #planned.",
            ],
            references=REFERENCES["revenge"],
            test=test,
            p_value=p,
            cost=cost,
            cost_basis=cost_basis,
        )
    ]


def overtrading(trades: list[Trade], cfg: Config) -> list[Finding]:
    ts = _behaviour(trades)
    by_day: dict = defaultdict(list)
    for t in ts:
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
    p = mann_whitney_greater([t.pnl for t in normal], [t.pnl for t in busy])
    cap = math.ceil(typical)
    excess = [t for v in busy_days.values() for t in sorted(v, key=lambda t: t.entry_time)[cap:]]
    severity = "high" if sum(t.pnl for t in busy) < 0 <= sum(t.pnl for t in normal) else "medium"
    days = ", ".join(
        f"{d.isoformat()} ({len(v)} trades, {money(sum(t.pnl for t in v))})" for d, v in sorted(busy_days.items())
    )
    return [
        Finding(
            bias="Overtrading",
            severity=severity,
            confidence=confidence_from_p(p),
            summary=f"On high-activity days your results get worse (typical day: {typical:g} trades).",
            evidence=[
                f"Busy days: {days}.",
                f"Average P&L per trade: {money(busy_avg)} on busy days vs {money(normal_avg)} on normal days.",
                f"Trades beyond your typical {cap} on busy days: {len(excess)}, net {money(sum(t.pnl for t in excess))}.",
            ],
            trade_ids=_ids(excess or busy),
            tip=f"Cap yourself at around {max(cap + 1, 2)} trades a day and only take A+ setups from your playbook.",
            alternatives=[
                "Busy days may coincide with volatile sessions that are harder for everyone.",
                "Your strategy may simply produce more signals on some days; compare results by setup, not just "
                "by day.",
            ],
            references=REFERENCES["overtrading"],
            test=f"Mann-Whitney U, P&L on normal days > P&L on busy days ({len(normal)} vs {len(busy)} trades), "
            f"{fmt_p(p)}",
            p_value=p,
            cost=sum(t.pnl for t in excess),
            cost_basis="net P&L of trades beyond your typical daily count on busy days",
        )
    ]


def _sizing_after_streak(trades: list[Trade], cfg: Config, kind: str) -> list[Finding]:
    ts = _behaviour(trades)
    if len(ts) < 2:
        return []
    streaks = _streak_before(trades)  # outcome history includes planned trades
    basis = resolve_size_basis(ts, cfg)
    normal = median(size_of(t, basis) for t in ts)
    jump = upsize_threshold([size_of(t, basis) for t in ts], cfg)
    after = [t for t in ts if streaks[t.id][0] == kind and streaks[t.id][1] >= cfg.streak_length]
    after_ids = {t.id for t in after}
    others = [t for t in ts if t.id not in after_ids]
    upsized = [t for t in after if size_of(t, basis) >= jump * normal]
    if not upsized:
        return []
    p = mann_whitney_greater([size_of(t, basis) for t in after], [size_of(t, basis) for t in others])
    net = sum(t.pnl for t in upsized)
    severity = "high" if len(upsized) >= 2 and net < 0 else "medium" if len(upsized) >= 2 or net < 0 else "low"
    plural = "wins" if kind == "win" else "losses"
    evidence = [
        f"{t.label()}: after {streaks[t.id][1]} {plural} in a row, sized {size_of(t, basis) / normal:.1f}x "
        f"your median → {money(t.pnl)}."
        for t in upsized
    ]
    evidence.append(f"Net result of those upsized trades: {money(net)}.")
    if jump > cfg.size_jump:
        evidence.append(f"Your sizes vary a lot, so only trades at {jump:.1f}x your median or more count as sized up.")
    common = dict(
        severity=severity,
        confidence=confidence_from_p(p),
        evidence=evidence,
        trade_ids=_ids(upsized),
        test=f"Mann-Whitney U, size after {cfg.streak_length}+ {plural} > size otherwise "
        f"({len(after)} vs {len(others)} trades, size = {_basis_label(basis)}), {fmt_p(p)}",
        p_value=p,
        cost=_extra_size_pnl(upsized, basis, normal),
        cost_basis="P&L from the size above your median on these trades",
    )
    if kind == "win":
        return [
            Finding(
                bias="Overconfidence after a winning streak (hot-hand)",
                summary=f"You increased size {len(upsized)} time(s) after {cfg.streak_length}+ straight wins.",
                tip="Past wins don't raise the odds of the next trade. Keep risk per trade fixed "
                "(e.g. 1% of account) regardless of recent results.",
                alternatives=[
                    "Growing size with a growing account (fixed-fractional sizing) is a sound rule, not a bias; "
                    "it shows up gradually, not as a jump right after a streak.",
                    "The setups after the streak may have had tighter stops."
                    + ("" if basis == "risk" else " Record a stop on every trade so size is compared by risk."),
                ],
                references=REFERENCES["hot-hand"],
                **common,
            )
        ]
    return [
        Finding(
            bias="Loss chasing (gambler's fallacy)",
            summary=f"You increased size {len(upsized)} time(s) after {cfg.streak_length}+ straight losses.",
            tip="A losing streak doesn't make a win 'due'. Cut size, or stop for the day, after a run of losses.",
            alternatives=[
                "A deliberate scaling or recovery plan would look the same; tag those trades #planned.",
                "The setups after the streak may have had tighter stops."
                + ("" if basis == "risk" else " Record a stop on every trade so size is compared by risk."),
            ],
            references=REFERENCES["loss-chasing"],
            **common,
        )
    ]


def hot_hand(trades: list[Trade], cfg: Config) -> list[Finding]:
    return _sizing_after_streak(trades, cfg, "win")


def loss_chasing(trades: list[Trade], cfg: Config) -> list[Finding]:
    return _sizing_after_streak(trades, cfg, "loss")


def stop_violations(trades: list[Trade], cfg: Config) -> list[Finding]:
    with_stop = [t for t in trades if t.r_multiple is not None]  # #planned doesn't excuse a broken stop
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
            confidence=confidence_from_count(len(viol)),
            summary="Losses regularly run past the stop you planned.",
            evidence=evidence,
            trade_ids=_ids(viol),
            tip="Place a hard stop order at entry and never widen it. Slippage happens; repeated -2R losses mean "
            "the stop is being moved.",
            alternatives=[
                "Gaps, halts and fast markets can fill well beyond a stop.",
                "The stop written in the journal may differ from the order actually placed.",
            ],
            references=REFERENCES["stops"],
            test=f"directly observed: {len(viol)} loss(es) beyond {cfg.stop_overshoot:g}R",
            cost=excess,
            cost_basis="money lost beyond the planned 1R on these trades",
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
            if t.planned:
                continue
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
            confidence=confidence_from_count(len(adds)),
            summary=f"You added to a losing position {len(adds)} time(s) instead of respecting the original plan.",
            evidence=evidence,
            trade_ids=[t.id for _, t in adds],
            tip="Your entry price is irrelevant to the market. Only add to positions that are working, "
            "and only if it was in the plan.",
            alternatives=["Scaling into a position in planned tranches looks identical; tag planned adds #planned."],
            references=REFERENCES["averaging-down"],
            test=f"directly observed: {len(adds)} add(s) at a worse price",
            cost=sum(t.pnl for _, t in adds),
            cost_basis="net P&L of the added trades",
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
        hits = [t for t in _behaviour(trades) if t.notes and regex.search(t.notes.replace("’", "'"))]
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
                confidence=confidence_from_count(len(hits)),
                summary=f"Your own notes show {category} language on {len(hits)} trade(s).",
                evidence=evidence,
                trade_ids=_ids(hits),
                tip=tip,
                alternatives=[
                    "Keyword matching can't see negation or sarcasm ('not chasing this time').",
                    "Writing an emotion down is good practice; the flag is about what happened next, not about "
                    "noticing it.",
                ],
                references=REFERENCES["notes"],
                test=f"keyword match in {len(hits)} note(s)",
                cost=net,
                cost_basis="net P&L of trades with this language in the notes",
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
