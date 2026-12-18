# Trade Bias Checker

A bot that reads your trading journal and points out behaviour consistent with known biases: revenge trading, holding losers, sizing up after a hot streak, moving stops, and more. Each finding shows the trades behind it, how strong the evidence is, what else could explain it, and a concrete fix.

It doesn't diagnose your psychology. A journal records what you did, not why, so the checker reports **patterns** and grades the evidence for each:

- **Confidence** from a significance test (Mann-Whitney U) or, for direct rule breaks, from how often it happened.
- **"Could also be"**: innocent explanations that produce the same pattern.
- **Research references** for every bias.
- **Behavioural cost**: how the flagged trades turned out compared with the rest.

The detectors are [validated on simulated traders](docs/VALIDATION.md): **≤ 4% false positives** on a disciplined trader, and a regression test in CI keeps it that way. The full reasoning is in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

It's pure Python with no dependencies. Run it as a CLI, import it as a library, or add it to a GitHub Actions workflow.

```text
$ biascheck examples/sample_journal.csv --brief

TRADE BIAS CHECK
30 trades  2026-03-02 09:45:00 → 2026-03-18 15:00:00
Win rate 57%  ·  Net -$1,311.00  ·  Profit factor 0.56  ·  Avg win $98.62 / avg loss -$229.81
Flagged trades: 15, net -$2,813.50  ·  Other trades: 15, net $1,502.50

2. Moving or ignoring stops  [severity high, confidence high]
   Losses regularly run past the stop you planned.
   - 6 of 29 trades with a planned stop lost more than 1.25R.
   - #29 GOOGL: planned -1R, realised -2.01R (-$361.00).
   Evidence: directly observed: 6 loss(es) beyond 1.25R
   Associated P&L: -$955.50 (money lost beyond the planned 1R on these trades)
   ...
7. Disposition effect  [severity high, confidence low]
   On average you hold losing trades 23.7x longer than winning trades.
   - Median hold: winners 1.0h, losers 1.2h.
   Evidence: Mann-Whitney U, losers' holding times > winners' (13 vs 17 trades), p = 0.575
```

In that last finding the average looks dramatic, but the medians are almost the same: three long holds drive the average, and the test says so. The full report for the sample journal is in [docs/sample-report.md](docs/sample-report.md).

## What it detects

| Detector (`--only` name) | Pattern | Evidence |
|---|---|---|
| `disposition` | Losers held ≥ 1.5x longer than winners on average | Mann-Whitney U on holding times |
| `payoff` | Average win < 0.8x average loss (small wins, big losses) | Mann-Whitney U on win vs loss size |
| `revenge` | A sized-up trade opened within 60 min of a loss, or post-loss trades doing clearly worse | Mann-Whitney U on size (or P&L) |
| `overtrading` | Days with ≥ 2x your typical trade count where P&L per trade is worse | Mann-Whitney U on P&L |
| `hot-hand` | Sizing up right after 3+ consecutive wins | Mann-Whitney U on size |
| `loss-chasing` | Sizing up right after 3+ consecutive losses | Mann-Whitney U on size |
| `stops` | Losses worse than −1.25R against the planned stop | Count |
| `averaging-down` | Adding to the same position at a worse price while it's still open | Count |
| `notes` | FOMO, revenge/tilt, overconfidence, hope or fear language in your notes | Count |

**Severity** is how big the effect is; **confidence** is how sure we are it isn't chance. They're reported separately.

**Position size** is compared by **$ risk to the stop** when every trade has a stop, and by notional value otherwise. A trade only counts as "sized up" if it stands out from how much your sizes normally vary. Comparing by notional value is much less accurate (see [why](docs/METHODOLOGY.md#position-size-by-risk-not-by-notional-value)), so record a stop on every trade.

**Intentional?** Write `#planned` in a trade's notes or setup (e.g. a planned scale-in) and it's left out of the behaviour checks. The stop check still applies.

## Install

```bash
pip install git+https://github.com/kinetic-100/trade-bias-checker
```

Or clone the repo and run it in place with `python3 -m biascheck`. Python 3.10+.

## Usage

```bash
biascheck journal.csv                         # full terminal report
biascheck journal.csv --brief                 # without the "could also be" lines
biascheck journal.csv --min-confidence medium # hide weak evidence
biascheck journal.csv -f markdown -o report.md
biascheck journal.json -f json                # machine-readable
biascheck journal.csv --only revenge,stops    # run specific detectors
biascheck journal.csv --fail-on high          # exit 1 on any high-severity finding shown (for CI)
```

Thresholds can be tuned: `--revenge-window MIN`, `--size-jump X`, `--streak N`, `--stop-overshoot R` and `--size-basis auto|risk|notional`. Run `biascheck --help` for the full list.

Exit codes: `0` ok, `1` a finding met `--fail-on`, `2` the journal couldn't be read.

### As a library

```python
from biascheck import analyze, load_journal, Config

report = analyze(load_journal("journal.csv"), Config(revenge_window_minutes=30), min_confidence="medium")
for f in report.findings:
    print(f.bias, f.severity, f.confidence, f.p_value, f.cost)
print(report.cost["flagged_net"], report.cost["unflagged_net"])
```

## Journal format

One row per **closed** trade, as CSV (comma, semicolon, tab or pipe separated) or JSON (a list of objects, or `{"trades": [...]}`). Headers are case-insensitive and many broker export names are recognised:

| Field | Required | Also accepted as |
|---|---|---|
| `symbol` | recommended | ticker, instrument, asset, pair |
| `side` | default long | direction (long/short, buy/sell) |
| `entry_time` | yes | entry_date, open_time, opened, date_in |
| `exit_time` | recommended | exit_date, close_time, closed, date_out |
| `entry_price`, `exit_price`, `quantity` | yes, unless `pnl` is given | entry/exit, open_price/close_price, qty/size/shares/contracts |
| `pnl` | optional | p&l, profit, net_pnl, realized_pnl (overrides the computed P&L) |
| `fees` | optional | commission, costs |
| `stop` | **strongly recommended**: enables the stop check and risk-based sizing | stop_loss, sl, initial_stop |
| `target`, `setup` | optional | take_profit / strategy, tag |
| `notes` | optional, enables the notes check and `#planned` | comment, journal, reason, emotions |

Dates can be ISO (`2026-03-02 09:45`, `2026-03-02T09:45Z`), `MM/DD/YYYY HH:MM` or `DD.MM.YYYY`. Numbers can carry `$`, commas, or accounting-style parentheses for negatives. If you scale into a position, log each add as its own row; that is what lets the averaging-down check see it.

See [examples/sample_journal.csv](examples/sample_journal.csv) for a complete example.

## Run it as a GitHub bot

Keep your journal in a repo and get a bias report on every push. The report lands in the workflow's job summary:

```yaml
# .github/workflows/bias-check.yml
name: Bias check
on:
  push:
    paths: ["journal/**"]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: kinetic-100/trade-bias-checker@main
        with:
          journal: journal/trades.csv
          fail-on: none        # or high, to turn the run red when a serious pattern shows up
          args: --min-confidence medium
```

The action runs on Linux and macOS runners with the runner's built-in `python3`, so no extra setup is needed. It also exposes `steps.<id>.outputs.report`, the path to the Markdown report.

## Validation and development

```bash
python3 -m unittest discover -s tests -v   # unit tests + false-positive regression guard
python3 validation/simulate.py             # regenerate docs/VALIDATION.md (about 90 s)
```

Adding a detector means writing a function `(trades, cfg) -> list[Finding]` in `biascheck/detectors.py`, registering it in `DETECTORS`, and adding a scenario to `validation/simulate.py` so its false-positive and detection rates are measured.

## Disclaimer

This is an educational tool. It finds behavioural patterns in your own records and suggests process habits. Patterns don't prove their psychological cause, and the associated P&L figures are associations, not guaranteed savings. It is not financial or investment advice, and it says nothing about what or when to trade.

## License

MIT
