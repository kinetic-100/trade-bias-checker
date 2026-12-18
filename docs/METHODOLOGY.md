# Methodology

This document explains what each detector measures, how strongly the evidence is graded, what else could explain a flagged pattern, and how the detectors were checked. The validation results are in [VALIDATION.md](VALIDATION.md).

## Pattern, not diagnosis

A trade journal records behaviour, not intent. The checker can show that *after a loss you opened a trade three times your usual size within 15 minutes*. It cannot show that you did it out of a wish for revenge. The setup might really have been better, or the stop might have been tighter. So every finding is worded as a pattern that is *consistent with* a bias, and it comes with:

| Field | Meaning |
|---|---|
| **Severity** (low / medium / high) | How big the effect is: how much longer losers are held, how many times you sized up, how far past the stop. |
| **Confidence** (low / medium / high) | How sure we are that the pattern isn't chance. Separate from severity: a large effect seen in three trades can be high severity and low confidence. |
| **Evidence** | The test or count the confidence comes from, with sample sizes and the p-value. |
| **Could also be** | Innocent explanations that produce the same pattern. |
| **Research** | Papers that describe the bias. |
| **Associated P&L** | How the flagged trades turned out (see [Behavioural cost](#behavioural-cost)). |

You can mark a trade as intentional by writing `#planned` in its notes or setup column, for example a planned second tranche or a deliberate swing hold. Planned trades are left out of every behaviour check except the stop check, because a broken stop breaks the plan by definition.

## How confidence is graded

**Comparisons** (disposition, payoff, revenge, overtrading, hot-hand, loss chasing) use a one-sided **Mann-Whitney U test** (Mann & Whitney, 1947). It asks whether values in one group tend to be larger than values in the other; for example, whether holding times of losing trades tend to be longer than those of winning trades. It was chosen because:

- it is rank-based, so one extreme trade can't drive the result. The sample journal shows why this matters: losers are held 23.7x longer *on average*, but the median holds are about the same, the test gives p = 0.58, and the finding is reported at low confidence;
- it makes no normality assumption, and P&L, holding times and sizes are all skewed;
- for small groups the exact permutation distribution is enumerated (when C(n₁+n₂, n₁) ≤ 20,000). Larger groups use the normal approximation with tie and continuity corrections.

| p-value | Confidence |
|---|---|
| < 0.05 | high |
| 0.05 – 0.20 | medium |
| ≥ 0.20 | low |

**Direct observations** (stops, averaging down, emotional notes) have no chance model, because a −2R loss against a −1R stop is a fact, not an estimate. Here confidence reflects how often it happened: once = low, twice = medium, three or more times = high.

**Multiple comparisons.** Nine detectors are run on every journal, so with several tests at p < 0.05 the chance that *some* finding is a fluke is higher than 5%. The simulation in [VALIDATION.md](VALIDATION.md) measures this directly: on an unbiased trader, every detector fires on 5% of journals or fewer.

## Position size: by risk, not by notional value

Revenge trading, hot-hand and loss chasing are all about *sizing up*. Size can be measured two ways:

- **Risk**: money lost if the stop is hit, `|entry − stop| × quantity`.
- **Notional**: `entry × quantity`.

A trader who risks a fixed $100 a trade buys four times as many shares when the stop is four times tighter. In notional terms that looks like sizing up; in risk terms nothing changed. In the simulation, comparing by notional value flagged a disciplined trader as sizing up in **93–100%** of journals. So:

1. When **every** trade has a stop, size is compared by risk (`--size-basis auto`, the default).
2. In all cases, a trade only counts as sized up if it is at least `--size-jump` (1.5x) your median size **and** 3 robust standard deviations above it (1.4826 × the median absolute deviation of log size). A trader whose sizes normally vary a lot needs a bigger jump to be flagged.

With both rules in place, the notional false-positive rate fell to 5%. The cost is weaker detection when size is measured by notional value: 24–65% instead of 100% (VALIDATION.md, table 2). Recording a stop on every trade is the single biggest accuracy improvement a user can make.

## Detectors

| Detector | Pattern flagged | Evidence test | Associated P&L measured as | Key references |
|---|---|---|---|---|
| `disposition` | Mean holding time of losers ≥ 1.5x that of winners (needs 3+ wins and 3+ losses) | MWU: losers' holds > winners' | Net P&L of losers held longer than your longest winner | Shefrin & Statman (1985); Odean (1998) |
| `payoff` | Average win < 0.8x average loss | MWU: loss sizes > win sizes | — (an aggregate property) | Kahneman & Tversky (1979) |
| `revenge` | A trade opened ≤ 60 min after a loss at a "sized up" size; or post-loss trades doing clearly worse (p < 0.05) | MWU: post-loss sizes > other sizes (or other P&L > post-loss P&L) | Share of P&L from the size above your median: `pnl × (1 − median/size)` | Thaler & Johnson (1990); Coval & Shumway (2005) |
| `overtrading` | Days with ≥ 2x (and +3) your median daily count where P&L per trade is worse | MWU: normal-day P&L > busy-day P&L | Net P&L of trades beyond your typical daily count on busy days | Barber & Odean (2000); Odean (1999) |
| `hot-hand` | Sized up right after 3+ consecutive wins | MWU: size after streak > size otherwise | Share of P&L from the extra size | Gervais & Odean (2001); Gilovich, Vallone & Tversky (1985) |
| `loss-chasing` | Sized up right after 3+ consecutive losses | MWU: size after streak > size otherwise | Share of P&L from the extra size | Tversky & Kahneman (1971); Thaler & Johnson (1990) |
| `stops` | Loss worse than −1.25R against the planned stop | Count | Money lost beyond the planned −1R | Kahneman & Tversky (1979); Odean (1998) |
| `averaging-down` | New entry on the same symbol and side, at a worse price, while the first is still open | Count | Net P&L of the added trades | Tversky & Kahneman (1974) |
| `notes` | Emotional keywords in your notes (FOMO, revenge/tilt, overconfidence, hope, fear) | Count | Net P&L of those trades | Lo & Repin (2002); Lo, Repin & Steenbarger (2005) |

Streaks only count trades that had **closed** before the next one opened, so a position that is still open can't affect the result.

## Behavioural cost

The report gives two figures:

1. **Flagged vs other trades**: net P&L of every trade involved in a flagged pattern (each counted once), next to the net P&L of all the others.
2. **Associated P&L per pattern**, measured as in the table above. Where possible this is the part that can be traced to the behaviour, not the whole trade. For revenge trading it is the P&L from the size above your median, and for stops it is the loss beyond −1R.

Both are **associations, not causal estimates**. Without the behaviour you might have taken a different trade that also lost. They show where your money went, not what you would have earned.

## Why the discipline score was removed

Version 1.0 reported a 0–100 "discipline score" that deducted 15, 8 or 3 points per finding. Those weights had no empirical basis, and the score counted the same behaviour twice when, for example, the notes and the sizing check both caught it. It has been replaced by the behavioural-cost figures, which are in money terms and traceable to specific trades.

## How the detectors were validated

[`validation/simulate.py`](../validation/simulate.py) generates synthetic journals of about 100 trades:

- An **unbiased** trader whose behaviour never depends on past results, sizes by fixed risk with stops of varying width, and respects every stop. Any finding here is a **false positive**.
- Nine **biased** traders, each identical to the unbiased one except for one injected behaviour at a known rate. These give **detection rate** (sensitivity) and **cross-talk** (other detectors firing).
- A **dose-response** table: detection rate at medium confidence or higher when the behaviour occurs on 5%, 10%, 25% or 50% of eligible occasions.

Main results (300 journals per cell):

- **False positives:** at most 4% for every detector at any confidence, with size compared by risk. Before this validation, revenge trading had a false-positive rate of about 13%, because its "underperforms after a loss" branch fired at p < 0.20. It now requires p < 0.05.
- **Detection:** 99–100% at any confidence for strong injected biases (overtrading is the weakest: 81% at medium confidence or higher). Rare behaviour is harder to catch: a hot-hand trader who sizes up after 10% of streaks is caught 31% of the time.
- **Known weaknesses:** overtrading is measured against your own typical day, so if you overtrade on most days it stops being detected. Revenge trading and loss chasing overlap by design.

`tests/test_validation.py` reruns a small version of this simulation in CI. It fails if any detector's false-positive rate on the unbiased trader rises above 10%.

## Limitations and next steps

- **No real-data validation yet.** The simulation shows the detectors work when the truth is known, but real traders don't follow simulated rules. The next step would be a study on anonymised journals in which traders label their own trades (e.g. "this was revenge"), so detector output can be compared with self-reports. That would give real precision and recall.
- **Keyword matching** can't read negation ("not chasing this time") or context. A language model could interpret notes better, at the cost of transparency and reproducibility.
- **Thresholds** (60-minute window, 1.5x size, 3-trade streak, 1.25R) are conventional choices, not fitted values. All can be changed from the command line, and the validation script can be rerun to see how changing them affects false-positive and detection rates.

## References

- Barber, B. M. & Odean, T. (2000). Trading is hazardous to your wealth: The common stock investment performance of individual investors. *Journal of Finance*, 55(2), 773–806.
- Coval, J. D. & Shumway, T. (2005). Do behavioral biases affect prices? *Journal of Finance*, 60(1), 1–34.
- Gervais, S. & Odean, T. (2001). Learning to be overconfident. *Review of Financial Studies*, 14(1), 1–27.
- Gilovich, T., Vallone, R. & Tversky, A. (1985). The hot hand in basketball: On the misperception of random sequences. *Cognitive Psychology*, 17(3), 295–314.
- Kahneman, D. & Tversky, A. (1979). Prospect theory: An analysis of decision under risk. *Econometrica*, 47(2), 263–291.
- Lo, A. W. & Repin, D. V. (2002). The psychophysiology of real-time financial risk processing. *Journal of Cognitive Neuroscience*, 14(3), 323–339.
- Lo, A. W., Repin, D. V. & Steenbarger, B. N. (2005). Fear and greed in financial markets: A clinical study of day-traders. *American Economic Review*, 95(2), 352–359.
- Mann, H. B. & Whitney, D. R. (1947). On a test of whether one of two random variables is stochastically larger than the other. *Annals of Mathematical Statistics*, 18(1), 50–60.
- Odean, T. (1998). Are investors reluctant to realize their losses? *Journal of Finance*, 53(5), 1775–1798.
- Odean, T. (1999). Do investors trade too much? *American Economic Review*, 89(5), 1279–1298.
- Shefrin, H. & Statman, M. (1985). The disposition to sell winners too early and ride losers too long: Theory and evidence. *Journal of Finance*, 40(3), 777–790.
- Thaler, R. H. & Johnson, E. J. (1990). Gambling with the house money and trying to break even: The effects of prior outcomes on risky choice. *Management Science*, 36(6), 643–660.
- Tversky, A. & Kahneman, D. (1971). Belief in the law of small numbers. *Psychological Bulletin*, 76(2), 105–110.
- Tversky, A. & Kahneman, D. (1974). Judgment under uncertainty: Heuristics and biases. *Science*, 185(4157), 1124–1131.
