import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path

from biascheck import Config, analyze, load_journal
from biascheck.cli import main
from biascheck.detectors import (
    averaging_down,
    disposition_effect,
    emotional_language,
    hot_hand,
    loss_chasing,
    overtrading,
    revenge_trading,
    stop_violations,
    winners_cut_short,
)
from biascheck.journal import JournalError, Trade, load_rows, parse_number
from biascheck.stats import confidence_from_p, mann_whitney_greater

SAMPLE = Path(__file__).resolve().parent.parent / "examples" / "sample_journal.csv"
T0 = datetime(2026, 3, 2, 10, 0)
CFG = Config()


def trade(i, start_min, hold_min, pnl_per_share, qty=100, price=100.0, symbol="XYZ", side="long",
          stop=None, notes="", entry_price=None):
    entry = entry_price if entry_price is not None else price
    start = T0 + timedelta(minutes=start_min)
    exit_price = entry + pnl_per_share if side == "long" else entry - pnl_per_share
    return Trade(id=str(i), symbol=symbol, side=side, entry_time=start,
                 exit_time=start + timedelta(minutes=hold_min), entry_price=entry,
                 exit_price=exit_price, quantity=qty, stop=stop, notes=notes)


def disciplined_journal():
    """Balanced journal: one trade a day, equal holds, 2:1 payoff, constant size, stops respected."""
    trades = []
    for i in range(20):
        win = i % 2 == 0
        trades.append(trade(i, i * 1440, 60, 2.0 if win else -1.0, stop=99.0))
    return trades


class CleanJournal(unittest.TestCase):
    def test_no_findings(self):
        report = analyze(disciplined_journal())
        self.assertEqual(report.findings, [], [f.bias for f in report.findings])
        self.assertEqual(report.cost["flagged_trades"], 0)


class Detectors(unittest.TestCase):
    def test_disposition_effect(self):
        trades = [trade(i, i * 1440, 30, 1.0) for i in range(4)]
        trades += [trade(10 + i, (5 + i) * 1440, 600, -1.0) for i in range(4)]
        [f] = disposition_effect(trades, CFG)
        self.assertEqual(f.severity, "high")

    def test_winners_cut_short(self):
        trades = [trade(i, i * 1440, 60, 0.5) for i in range(6)]
        trades += [trade(10 + i, (7 + i) * 1440, 60, -2.0) for i in range(4)]
        [f] = winners_cut_short(trades, CFG)
        self.assertEqual(f.severity, "high")  # 60% win rate < 80% needed

    def test_revenge_trading_needs_bigger_size(self):
        base = [trade(i, i * 1440, 60, 1.0) for i in range(5)]
        loss = trade(10, 10 * 1440, 60, -1.0)
        same_size = trade(11, 10 * 1440 + 70, 30, 1.0)
        self.assertEqual(revenge_trading(base + [loss, same_size], CFG), [])
        bigger = trade(12, 10 * 1440 + 70, 30, -1.0, qty=300)
        [f] = revenge_trading(base + [loss, bigger], CFG)
        self.assertIn("12", f.trade_ids)

    def test_overtrading(self):
        trades = [trade(i, i * 1440, 30, 1.0) for i in range(5)]
        trades += [trade(100 + i, 6 * 1440 + i * 40, 30, -0.5) for i in range(6)]
        [f] = overtrading(trades, CFG)
        self.assertEqual(f.severity, "high")

    def test_hot_hand_and_loss_chasing(self):
        wins = [trade(i, i * 120, 60, 1.0) for i in range(3)]
        big = trade(9, 3 * 120, 60, -1.0, qty=400)
        self.assertEqual(len(hot_hand(wins + [big], CFG)), 1)
        self.assertEqual(loss_chasing(wins + [big], CFG), [])
        losses = [trade(i, i * 120, 60, -1.0) for i in range(3)]
        big2 = trade(9, 3 * 120, 60, 1.0, qty=400)
        self.assertEqual(len(loss_chasing(losses + [big2], CFG)), 1)

    def test_streak_ignores_trades_still_open(self):
        # the 3rd "win" closes after the big trade opens, so it isn't part of the streak
        trades = [trade(0, 0, 60, 1.0), trade(1, 120, 60, 1.0), trade(2, 240, 600, 1.0),
                  trade(9, 360, 60, -1.0, qty=400)]
        self.assertEqual(hot_hand(trades, CFG), [])

    def test_stop_violations(self):
        ok = trade(1, 0, 60, -1.0, stop=99.0)  # exactly -1R
        bad = trade(2, 1440, 60, -2.5, stop=99.0)  # -2.5R
        [f] = stop_violations([ok, bad], CFG)
        self.assertEqual(f.trade_ids, ["2"])

    def test_averaging_down_long_and_short(self):
        first = trade(1, 0, 600, -5.0, entry_price=100)
        add = trade(2, 60, 540, -2.0, entry_price=97)
        [f] = averaging_down([first, add], CFG)
        self.assertEqual(f.trade_ids, ["2"])  # the add, which is what the cost is measured on
        pyramid = trade(3, 60, 540, 2.0, entry_price=103)  # adding to a winner is fine
        self.assertEqual(averaging_down([first, pyramid], CFG), [])
        s1 = trade(4, 0, 600, -5.0, entry_price=100, side="short")
        s2 = trade(5, 60, 540, -2.0, entry_price=104, side="short")
        self.assertEqual(len(averaging_down([s1, s2], CFG)), 1)

    def test_emotional_language(self):
        trades = [trade(1, 0, 60, -1.0, notes="FOMO, everyone was buying"),
                  trade(2, 1440, 60, -1.0, notes="Can’t lose here"),
                  trade(3, 2880, 60, 1.0, notes="Followed the plan")]
        names = {f.bias for f in emotional_language(trades, CFG)}
        self.assertEqual(names, {"FOMO / chasing entries (from your notes)", "Overconfidence (from your notes)"})


class Stats(unittest.TestCase):
    def test_exact_small_sample(self):
        # all of a above all of b: only 1 of C(6,3)=20 arrangements is that extreme
        self.assertAlmostEqual(mann_whitney_greater([4, 5, 6], [1, 2, 3]), 1 / 20)
        self.assertAlmostEqual(mann_whitney_greater([1, 2, 3], [4, 5, 6]), 1.0)

    def test_normal_approximation_large_sample(self):
        a, b = list(range(10, 40)), list(range(0, 30))
        p = mann_whitney_greater(a, b)
        self.assertLess(p, 0.01)
        self.assertGreater(mann_whitney_greater(b, a), 0.99)

    def test_identical_groups_are_not_significant(self):
        self.assertGreater(mann_whitney_greater([1] * 30, [1] * 30), 0.4)
        self.assertIsNone(mann_whitney_greater([], [1, 2]))

    def test_confidence_levels(self):
        self.assertEqual([confidence_from_p(x) for x in (0.01, 0.1, 0.5, None)], ["high", "medium", "low", "low"])


class EvidenceAndPlanning(unittest.TestCase):
    def test_every_finding_carries_evidence_alternatives_and_references(self):
        for f in analyze(load_journal(SAMPLE)).findings:
            self.assertIn(f.confidence, {"low", "medium", "high"})
            self.assertTrue(f.test and f.alternatives and f.references, f.bias)

    def test_planned_tag_excludes_trade(self):
        first = trade(1, 0, 600, -5.0, entry_price=100)
        add = trade(2, 60, 540, -2.0, entry_price=97, notes="Second tranche #planned")
        self.assertEqual(averaging_down([first, add], CFG), [])

    def test_planned_tag_does_not_excuse_stop(self):
        bad = trade(2, 1440, 60, -2.5, stop=99.0, notes="#planned swing")
        self.assertEqual(len(stop_violations([bad], CFG)), 1)

    def test_risk_basis_ignores_more_shares_with_tighter_stop(self):
        # same $1 risk per share x 100 normally; after a loss, 3x the shares but a 3x tighter stop = same risk
        base = [trade(i, i * 1440, 60, 1.0, stop=99.0) for i in range(5)]
        loss = trade(10, 10 * 1440, 60, -1.0, stop=99.0)
        tight = trade(11, 10 * 1440 + 70, 30, -0.33, qty=300, stop=99.67)
        self.assertEqual(revenge_trading(base + [loss, tight], CFG), [])
        notional_cfg = Config(size_basis="notional")
        self.assertEqual(len(revenge_trading(base + [loss, tight], notional_cfg)), 1)

    def test_extra_size_cost(self):
        wins = [trade(i, i * 120, 60, 1.0) for i in range(3)]
        big = trade(9, 3 * 120, 60, -1.0, qty=400)  # loses $400; median size is 100 shares -> $300 is extra size
        [f] = hot_hand(wins + [big], CFG)
        self.assertAlmostEqual(f.cost, -300.0)

    def test_min_confidence_hides_weak_findings(self):
        all_findings = analyze(load_journal(SAMPLE))
        strong = analyze(load_journal(SAMPLE), min_confidence="high")
        self.assertLess(len(strong.findings), len(all_findings.findings))
        self.assertTrue(all(f.confidence == "high" for f in strong.findings))
        self.assertEqual(strong.hidden, len(all_findings.findings) - len(strong.findings))


class Loading(unittest.TestCase):
    def test_parse_number(self):
        self.assertEqual(parse_number("$1,234.50"), 1234.5)
        self.assertEqual(parse_number("(12.50)"), -12.5)
        self.assertIsNone(parse_number(""))

    def test_aliases_and_pnl_only(self):
        rows = [{"Ticker": "spy", "Direction": "Sell", "Open Time": "03/02/2026 09:30",
                 "Close Time": "03/02/2026 10:00", "P&L": "(40)"}]
        [t] = load_rows(rows)
        self.assertEqual((t.symbol, t.side, t.pnl), ("SPY", "short", -40.0))

    def test_short_pnl(self):
        rows = [{"symbol": "X", "side": "short", "entry_time": "2026-03-02T09:30", "exit_time": "2026-03-02T10:00",
                 "entry_price": "50", "exit_price": "45", "qty": "10", "fees": "2"}]
        self.assertEqual(load_rows(rows)[0].pnl, 48.0)

    def test_bad_row_reports_row_number(self):
        with self.assertRaisesRegex(JournalError, "row 1"):
            load_rows([{"symbol": "X", "entry_time": "2026-03-02"}])

    def test_json_journal(self):
        data = {"trades": [{"symbol": "X", "side": "long", "entry_time": "2026-03-02 09:30",
                            "exit_time": "2026-03-02 10:00", "entry_price": 10, "exit_price": 11, "quantity": 5}]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "j.json"
            p.write_text(json.dumps(data))
            self.assertEqual(load_journal(p)[0].pnl, 5.0)


class Sample(unittest.TestCase):
    def test_sample_flags_every_planted_bias(self):
        report = analyze(load_journal(SAMPLE))
        biases = {f.bias for f in report.findings}
        for expected in ["Disposition effect", "Revenge trading", "Overtrading", "Moving or ignoring stops",
                         "Anchoring: averaging down", "Overconfidence after a winning streak (hot-hand)"]:
            self.assertIn(expected, biases)

    def test_cli_fail_on_and_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main([str(SAMPLE), "--format", "json", "--fail-on", "high"]), 1)
        self.assertEqual(json.loads(buf.getvalue())["stats"]["trades"], 30)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(SAMPLE), "--only", "averaging-down", "--fail-on", "high"]), 0)
            self.assertEqual(main(["does-not-exist.csv"]), 2)


if __name__ == "__main__":
    unittest.main()
