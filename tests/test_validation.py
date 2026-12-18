"""Regression guard: detectors must stay quiet on a simulated trader with no biases."""

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validation"))

from simulate import simulate  # noqa: E402

from biascheck.detectors import DETECTORS, Config  # noqa: E402

RUNS = 40
MAX_FALSE_POSITIVE_RATE = 0.10


class FalsePositives(unittest.TestCase):
    def test_unbiased_trader_rarely_flagged(self):
        for basis in ("risk", "notional"):
            cfg = Config(size_basis=basis)
            rng = random.Random(f"guard-{basis}")
            fired = {name: 0 for name in DETECTORS}
            for _ in range(RUNS):
                trades = simulate("unbiased", rng)
                for name, detector in DETECTORS.items():
                    fired[name] += bool(detector(trades, cfg))
            for name, n in fired.items():
                with self.subTest(detector=name, basis=basis):
                    self.assertLessEqual(n / RUNS, MAX_FALSE_POSITIVE_RATE)

    def test_injected_bias_is_detected(self):
        cfg = Config()
        for scenario in ("revenge", "stops", "hot-hand", "disposition"):
            rng = random.Random(f"guard-{scenario}")
            hits = sum(bool(DETECTORS[scenario](simulate(scenario, rng), cfg)) for _ in range(10))
            with self.subTest(scenario=scenario):
                self.assertGreaterEqual(hits, 9)


if __name__ == "__main__":
    unittest.main()
