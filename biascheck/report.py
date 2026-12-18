"""Run all detectors and render the results as text, Markdown or JSON."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from statistics import mean

from .detectors import DETECTORS, Config, Finding, money
from .journal import Trade

DISCLAIMER = (
    "Educational tool only. It looks for behavioural patterns in your own journal; "
    "it is not financial advice."
)
SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}
SEVERITY_PENALTY = {"high": 15, "medium": 8, "low": 3}


@dataclass
class Report:
    stats: dict
    findings: list[Finding]
    discipline_score: int
    warnings: list[str]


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
        "first_trade": min(t.entry_time for t in trades).isoformat(sep=" ") if trades else None,
        "last_trade": max(t.exit_time for t in trades).isoformat(sep=" ") if trades else None,
    }


def analyze(trades: list[Trade], cfg: Config | None = None, only: list[str] | None = None) -> Report:
    cfg = cfg or Config()
    findings: list[Finding] = []
    for name, detector in DETECTORS.items():
        if only and name not in only:
            continue
        findings.extend(detector(trades, cfg))
    findings.sort(key=lambda f: -f.rank)
    score = max(0, 100 - sum(SEVERITY_PENALTY[f.severity] for f in findings))
    warnings = []
    if len(trades) < 20:
        warnings.append(f"Only {len(trades)} trades: treat these results as low-confidence. 30+ trades is better.")
    return Report(summary_stats(trades), findings, score, warnings)


def _pf(stats: dict) -> str:
    return "n/a" if stats["profit_factor"] is None else f"{stats['profit_factor']:.2f}"


def render_text(report: Report, color: bool = True) -> str:
    def c(code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if color else s

    sev_color = {"high": "31;1", "medium": "33;1", "low": "36"}
    s = report.stats
    lines = [
        c("1", "TRADE BIAS CHECK"),
        f"{s['trades']} trades  {s['first_trade']} → {s['last_trade']}",
        f"Win rate {s['win_rate']:.0%}  ·  Net {money(s['net_pnl'])}  ·  Profit factor {_pf(s)}  ·  "
        f"Avg win {money(s['avg_win'])} / avg loss {money(s['avg_loss'])}",
        c("1", f"Discipline score: {report.discipline_score}/100"),
        "",
    ]
    lines += [c("2", f"! {w}") for w in report.warnings]
    if not report.findings:
        lines.append(c("32", "No biases flagged. Nice, disciplined journal."))
    for i, f in enumerate(report.findings, 1):
        lines.append(c(sev_color[f.severity], f"{i}. [{f.severity.upper()}] {f.bias}"))
        lines.append(f"   {f.summary}")
        lines += [f"   - {e}" for e in f.evidence]
        lines.append(c("32", f"   Fix: {f.tip}"))
        lines.append("")
    lines.append(c("2", DISCLAIMER))
    return "\n".join(lines)


def render_markdown(report: Report) -> str:
    s = report.stats
    lines = [
        "# Trade bias check",
        "",
        f"**{s['trades']} trades** · {s['first_trade']} → {s['last_trade']}",
        "",
        "| Win rate | Net P&L | Profit factor | Avg win | Avg loss | Discipline score |",
        "|---|---|---|---|---|---|",
        f"| {s['win_rate']:.0%} | {money(s['net_pnl'])} | {_pf(s)} | {money(s['avg_win'])} | "
        f"{money(s['avg_loss'])} | **{report.discipline_score}/100** |",
        "",
    ]
    lines += [f"> ⚠️ {w}" for w in report.warnings]
    if report.warnings:
        lines.append("")
    if not report.findings:
        lines.append("✅ No biases flagged.")
    else:
        lines.append(f"## {len(report.findings)} bias(es) flagged")
        lines.append("")
        for f in report.findings:
            lines.append(f"### {SEVERITY_ICON[f.severity]} {f.bias} · {f.severity}")
            lines.append("")
            lines.append(f.summary)
            lines.append("")
            lines += [f"- {e}" for e in f.evidence]
            lines.append("")
            lines.append(f"**Fix:** {f.tip}")
            lines.append("")
    lines.append(f"<sub>{DISCLAIMER}</sub>")
    return "\n".join(lines) + "\n"


def render_json(report: Report) -> str:
    return json.dumps(
        {
            "stats": report.stats,
            "discipline_score": report.discipline_score,
            "warnings": report.warnings,
            "findings": [asdict(f) for f in report.findings],
            "disclaimer": DISCLAIMER,
        },
        indent=2,
    )
