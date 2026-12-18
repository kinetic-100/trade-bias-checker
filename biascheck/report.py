"""Run all detectors and render the results as text, Markdown or JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from statistics import mean

from .detectors import CONFIDENCE_RANK, DETECTORS, Config, Finding, money, resolve_size_basis
from .journal import Trade

DISCLAIMER = (
    "Educational tool only. Findings are patterns in your journal that are consistent with known biases; "
    "they don't prove the cause. Not financial advice."
)
SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}


@dataclass
class Report:
    stats: dict
    findings: list[Finding]
    cost: dict
    warnings: list[str]
    hidden: int = 0  # findings below the requested confidence


def summary_stats(trades: list[Trade]) -> dict:
    wins = [t.pnl for t in trades if t.is_win]
    losses = [t.pnl for t in trades if t.is_loss]
    gross_profit, gross_loss = sum(wins), sum(losses)
    return {
        "trades": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(len(wins) / len(trades), 4) if trades else 0.0,
        "net_pnl": round(sum(t.pnl for t in trades), 2),
        "gross_profit": round(gross_profit, 2),
        "gross_loss": round(gross_loss, 2),
        "profit_factor": round(gross_profit / abs(gross_loss), 2) if gross_loss else None,
        "avg_win": round(mean(wins), 2) if wins else 0.0,
        "avg_loss": round(mean(losses), 2) if losses else 0.0,
        "expectancy": round(mean(t.pnl for t in trades), 2) if trades else 0.0,
        "planned_trades": sum(t.planned for t in trades),
        "first_trade": min(t.entry_time for t in trades).isoformat(sep=" ") if trades else None,
        "last_trade": max(t.exit_time for t in trades).isoformat(sep=" ") if trades else None,
    }


def behavioural_cost(trades: list[Trade], findings: list[Finding]) -> dict:
    """P&L of trades involved in a flagged pattern vs. all other trades.

    This is an association. It says how flagged trades turned out, not how much better you'd have done
    without the behaviour (you might have taken a different losing trade instead).
    """
    flagged_ids = {i for f in findings if f.cost is not None for i in f.trade_ids}
    flagged = [t for t in trades if t.id in flagged_ids]
    clean = [t for t in trades if t.id not in flagged_ids]
    return {
        "flagged_trades": len(flagged),
        "flagged_net": round(sum(t.pnl for t in flagged), 2),
        "unflagged_trades": len(clean),
        "unflagged_net": round(sum(t.pnl for t in clean), 2),
        "by_bias": [
            {"bias": f.bias, "cost": round(f.cost, 2), "basis": f.cost_basis}
            for f in sorted((f for f in findings if f.cost is not None), key=lambda f: f.cost or 0)
        ],
    }


def analyze(
    trades: list[Trade], cfg: Config | None = None, only: list[str] | None = None, min_confidence: str = "low"
) -> Report:
    cfg = cfg or Config()
    findings: list[Finding] = []
    for name, detector in DETECTORS.items():
        if only and name not in only:
            continue
        findings.extend(detector(trades, cfg))
    shown = [f for f in findings if f.confidence_rank >= CONFIDENCE_RANK[min_confidence]]
    shown.sort(key=lambda f: (-f.rank, -f.confidence_rank))
    warnings = []
    if len(trades) < 20:
        warnings.append(f"Only {len(trades)} trades: most checks will show low confidence. 30+ trades is better.")
    if resolve_size_basis(trades, cfg) == "notional":
        warnings.append(
            "Position size is compared by notional value because not every trade has a stop. "
            "Add a stop to every row so size can be compared by risk, which is more accurate."
        )
    planned = sum(t.planned for t in trades)
    if planned:
        warnings.append(f"{planned} trade(s) tagged #planned were left out of the behaviour checks (not the stop check).")
    return Report(summary_stats(trades), shown, behavioural_cost(trades, shown), warnings, len(findings) - len(shown))


def _pf(stats: dict) -> str:
    return "n/a" if stats["profit_factor"] is None else f"{stats['profit_factor']:.2f}"


def render_text(report: Report, color: bool = True, details: bool = True) -> str:
    def c(code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if color else s

    sev_color = {"high": "31;1", "medium": "33;1", "low": "36"}
    s, k = report.stats, report.cost
    lines = [
        c("1", "TRADE BIAS CHECK"),
        f"{s['trades']} trades  {s['first_trade']} → {s['last_trade']}",
        f"Win rate {s['win_rate']:.0%}  ·  Net {money(s['net_pnl'])}  ·  Profit factor {_pf(s)}  ·  "
        f"Avg win {money(s['avg_win'])} / avg loss {money(s['avg_loss'])}",
    ]
    if k["by_bias"]:
        lines.append(
            c("1", f"Flagged trades: {k['flagged_trades']}, net {money(k['flagged_net'])}")
            + f"  ·  Other trades: {k['unflagged_trades']}, net {money(k['unflagged_net'])}"
        )
    lines.append("")
    lines += [c("2", f"! {w}") for w in report.warnings]
    if report.warnings:
        lines.append("")
    if not report.findings:
        lines.append(c("32", "No biases flagged."))
    for i, f in enumerate(report.findings, 1):
        lines.append(c(sev_color[f.severity], f"{i}. {f.bias}") + f"  [severity {f.severity}, confidence {f.confidence}]")
        lines.append(f"   {f.summary}")
        lines += [f"   - {e}" for e in f.evidence]
        lines.append(c("2", f"   Evidence: {f.test}"))
        if f.cost is not None:
            lines.append(f"   Associated P&L: {money(f.cost)} ({f.cost_basis})")
        if details:
            lines += [c("2", f"   Could also be: {a}") for a in f.alternatives]
        lines.append(c("32", f"   Fix: {f.tip}"))
        lines.append("")
    if report.hidden:
        lines.append(c("2", f"{report.hidden} lower-confidence finding(s) hidden (see --min-confidence)."))
    lines.append(c("2", DISCLAIMER))
    return "\n".join(lines)


def render_markdown(report: Report) -> str:
    s, k = report.stats, report.cost
    lines = [
        "# Trade bias check",
        "",
        f"**{s['trades']} trades** · {s['first_trade']} → {s['last_trade']}",
        "",
        "| Win rate | Net P&L | Profit factor | Avg win | Avg loss |",
        "|---|---|---|---|---|",
        f"| {s['win_rate']:.0%} | {money(s['net_pnl'])} | {_pf(s)} | {money(s['avg_win'])} | {money(s['avg_loss'])} |",
        "",
    ]
    lines += [f"> ⚠️ {w}" for w in report.warnings]
    if report.warnings:
        lines.append("")
    if not report.findings:
        lines.append("✅ No biases flagged.")
    else:
        lines += [
            "## Behavioural cost",
            "",
            f"Trades involved in a flagged pattern: **{k['flagged_trades']}, net {money(k['flagged_net'])}**. "
            f"All other trades: {k['unflagged_trades']}, net {money(k['unflagged_net'])}.",
            "",
            "| Pattern | Associated P&L | Measured as |",
            "|---|---|---|",
        ]
        lines += [f"| {b['bias']} | {money(b['cost'])} | {b['basis']} |" for b in k["by_bias"]]
        lines += [
            "",
            "<sub>Association, not causation: this is how the flagged trades turned out, not a guaranteed saving.</sub>",
            "",
            f"## {len(report.findings)} pattern(s) flagged",
            "",
            "Severity is how large the effect is. Confidence is how sure we are it isn't chance.",
            "",
        ]
        for f in report.findings:
            lines += [f"### {SEVERITY_ICON[f.severity]} {f.bias}", "",
                      f"**Severity:** {f.severity} · **Confidence:** {f.confidence}", "", f.summary, ""]
            lines += [f"- {e}" for e in f.evidence]
            lines += ["", f"**Evidence:** {f.test}"]
            if f.cost is not None:
                lines.append(f"<br>**Associated P&L:** {money(f.cost)} ({f.cost_basis})")
            lines += ["", f"**Fix:** {f.tip}", "", "**Could also be:**", ""]
            lines += [f"- {a}" for a in f.alternatives]
            lines += ["", "<details><summary>Research</summary>", ""]
            lines += [f"- {r}" for r in f.references]
            lines += ["", "</details>", ""]
    if report.hidden:
        lines += [f"_{report.hidden} lower-confidence finding(s) hidden._", ""]
    lines.append(f"<sub>{DISCLAIMER}</sub>")
    return "\n".join(lines) + "\n"


def render_json(report: Report) -> str:
    return json.dumps(
        {
            "stats": report.stats,
            "behavioural_cost": report.cost,
            "warnings": report.warnings,
            "hidden_findings": report.hidden,
            "findings": [asdict(f) for f in report.findings],
            "disclaimer": DISCLAIMER,
        },
        indent=2,
    )
