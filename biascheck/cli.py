"""Command-line entry point: ``biascheck journal.csv``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .detectors import DETECTORS, SEVERITY_RANK, Config
from .journal import JournalError, load_journal
from .report import analyze, render_json, render_markdown, render_text


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="biascheck",
        description="Read a trade journal (CSV or JSON) and flag behavioural biases.",
    )
    p.add_argument("journal", help="path to a .csv or .json trade journal")
    p.add_argument("-f", "--format", choices=["text", "markdown", "json"], default="text")
    p.add_argument("-o", "--output", help="write the report to this file instead of stdout")
    p.add_argument("--only", help=f"comma-separated detectors to run ({', '.join(DETECTORS)})")
    p.add_argument("--fail-on", choices=["none", "low", "medium", "high"], default="none",
                   help="exit with status 1 if any finding is at least this severe (for CI/bots)")
    p.add_argument("--min-confidence", choices=["low", "medium", "high"], default="low",
                   help="hide findings whose evidence is weaker than this (default: show all)")
    p.add_argument("--brief", action="store_true", help="text output without the 'could also be' explanations")
    p.add_argument("--no-color", action="store_true", help="disable ANSI colours in text output")
    g = p.add_argument_group("thresholds")
    d = Config()
    g.add_argument("--revenge-window", type=float, default=d.revenge_window_minutes, metavar="MIN",
                   help="minutes after a loss that count as a quick re-entry (default %(default)s)")
    g.add_argument("--size-jump", type=float, default=d.size_jump, metavar="X",
                   help="size multiple of your median that counts as sizing up (default %(default)s)")
    g.add_argument("--streak", type=int, default=d.streak_length, metavar="N",
                   help="consecutive wins/losses that count as a streak (default %(default)s)")
    g.add_argument("--stop-overshoot", type=float, default=d.stop_overshoot, metavar="R",
                   help="loss in R beyond which a stop counts as ignored (default %(default)s)")
    g.add_argument("--size-basis", choices=["auto", "risk", "notional"], default=d.size_basis,
                   help="compare position size by $ risk to the stop or by notional value; auto uses risk "
                   "when every trade has a stop (default %(default)s)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    only = [x.strip() for x in args.only.split(",")] if args.only else None
    if only:
        unknown = [x for x in only if x not in DETECTORS]
        if unknown:
            print(f"biascheck: unknown detector(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
    try:
        trades = load_journal(args.journal)
    except JournalError as exc:
        print(f"biascheck: {exc}", file=sys.stderr)
        return 2

    cfg = Config(
        revenge_window_minutes=args.revenge_window,
        size_jump=args.size_jump,
        streak_length=args.streak,
        stop_overshoot=args.stop_overshoot,
        size_basis=args.size_basis,
    )
    report = analyze(trades, cfg, only, args.min_confidence)

    if args.format == "json":
        out = render_json(report)
    elif args.format == "markdown":
        out = render_markdown(report)
    else:
        use_color = not args.no_color and not args.output and sys.stdout.isatty() and "NO_COLOR" not in os.environ
        out = render_text(report, color=use_color, details=not args.brief)

    if args.output:
        Path(args.output).write_text(out if out.endswith("\n") else out + "\n", encoding="utf-8")
    else:
        print(out)

    if args.fail_on != "none" and any(f.rank >= SEVERITY_RANK[args.fail_on] for f in report.findings):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
