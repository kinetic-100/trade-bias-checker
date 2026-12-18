# Trade Bias Checker

A small bot that reads your trading journal and points out the behavioural biases hiding in it: revenge trading, holding losers, sizing up after a hot streak, moving stops, and more. Every finding comes with the trades that triggered it and a concrete fix.

It's pure Python with no dependencies. Run it as a CLI, import it as a library, or drop it into a GitHub Actions workflow so every journal update gets checked automatically.

```text
$ biascheck examples/sample_journal.csv

TRADE BIAS CHECK
30 trades  2026-03-02 09:45:00 → 2026-03-18 15:00:00
Win rate 57%  ·  Net -$1,311.00  ·  Profit factor 0.56  ·  Avg win $98.62 / avg loss -$229.81
Discipline score: 0/100

3. [HIGH] Revenge trading
   3 time(s) you jumped back in right after a loss with a bigger position.
   - 6 trade(s) opened within 60 min of closing a loss: win rate 0% (vs 71% otherwise), net -$711.00.
   - #7 META opened 15 min after #6 META lost -$227.00, at 3.0x your normal size → -$212.00.
   ...
   Fix: After a losing trade, take a fixed cool-down (e.g. 30 min) and never increase size on the next trade.
```

The full report for the bundled sample journal is in [docs/sample-report.md](docs/sample-report.md).

## What it detects

| Detector (`--only` name) | Bias | What triggers it |
|---|---|---|
| `disposition` | Disposition effect | Losers held ≥1.5x longer than winners on average |
| `payoff` | Loss aversion: small wins, big losses | Average win < 0.8x average loss; flags when your win rate is below break-even for that payoff |
| `revenge` | Revenge trading | A trade opened within 60 min of a loss at ≥1.5x your median size, or post-loss trades clearly underperforming |
| `overtrading` | Overtrading | Days with ≥2x your typical trade count (and +3) where P&L per trade is worse |
| `hot-hand` | Overconfidence after a winning streak | Sizing up ≥1.5x after 3+ consecutive wins |
| `loss-chasing` | Loss chasing / gambler's fallacy | Sizing up ≥1.5x after 3+ consecutive losses |
| `stops` | Moving or ignoring stops | Losses worse than -1.25R against the planned stop |
| `averaging-down` | Anchoring: averaging down | A new entry on the same symbol/side at a worse price while the first is still open |
| `notes` | FOMO, revenge/tilt, overconfidence, hope/denial, fear | Tell-tale language in your own trade notes ("make it back", "can't lose", "hoping it comes back"...) |

Streaks only count trades that had **closed** before the next one opened, so a still-open position can't leak into the result. Ratio-based checks wait for at least 3 wins and 3 losses, and you get a low-confidence warning under 20 trades.

The **discipline score** starts at 100 and loses 15 / 8 / 3 points per high / medium / low finding. It's a rough way to track progress month to month, not a grade.

## Install

```bash
pip install git+https://github.com/kinetic-100/trade-bias-checker
```

Or clone the repo and run it in place with `python3 -m biascheck`. Python 3.10+.

## Usage

```bash
biascheck journal.csv                      # coloured terminal report
biascheck journal.csv -f markdown -o report.md
biascheck journal.json -f json             # machine-readable
biascheck journal.csv --only revenge,stops # run specific detectors
biascheck journal.csv --fail-on high       # exit 1 if any high-severity bias (for CI)
```

Every threshold can be tuned: `--revenge-window MIN`, `--size-jump X`, `--streak N` and `--stop-overshoot R`. Run `biascheck --help` for the full list.

Exit codes: `0` ok, `1` a finding met `--fail-on`, `2` the journal couldn't be read.

### As a library

```python
from biascheck import analyze, load_journal, Config

report = analyze(load_journal("journal.csv"), Config(revenge_window_minutes=30))
for f in report.findings:
    print(f.severity, f.bias, f.trade_ids)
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
| `stop` | optional, enables the stop check | stop_loss, sl, initial_stop |
| `target`, `setup` | optional | take_profit / strategy, tag |
| `notes` | optional, enables the notes check | comment, journal, reason, emotions |

Dates can be ISO (`2026-03-02 09:45`, `2026-03-02T09:45Z`), `MM/DD/YYYY HH:MM` or `DD.MM.YYYY`. Numbers can carry `$`, commas, or accounting-style parentheses for negatives. Scaling into a position? Log each add as its own row, which is what lets the averaging-down check see it.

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
          fail-on: none        # or high, to turn the run red when a serious bias shows up
          args: --revenge-window 30
```

The action runs on Linux and macOS runners with the runner's built-in `python3`, so no extra setup is needed. It also exposes `steps.<id>.outputs.report`, the path to the Markdown report, if you want to post it somewhere else.

## Development

```bash
python3 -m unittest discover -s tests -v
```

Adding a detector means writing a function `(trades, cfg) -> list[Finding]` in `biascheck/detectors.py` and registering it in `DETECTORS`.

## Disclaimer

This is an educational tool. It finds behavioural patterns in your own records and suggests process habits; it is not financial or investment advice, and it says nothing about what or when to trade.

## License

MIT
