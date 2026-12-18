# Trade bias check

**30 trades** · 2026-03-02 09:45:00 → 2026-03-18 15:00:00

| Win rate | Net P&L | Profit factor | Avg win | Avg loss |
|---|---|---|---|---|
| 57% | -$1,311.00 | 0.56 | $98.62 | -$229.81 |

> ⚠️ Position size is compared by notional value because not every trade has a stop. Add a stop to every row so size can be compared by risk, which is more accurate.

## Behavioural cost

Trades involved in a flagged pattern: **15, net -$2,813.50**. All other trades: 15, net $1,502.50.

| Pattern | Associated P&L | Measured as |
|---|---|---|
| Disposition effect | -$1,547.50 | net P&L of losers held longer than your longest winner |
| Hope / denial (from your notes) | -$1,386.50 | net P&L of trades with this language in the notes |
| Moving or ignoring stops | -$955.50 | money lost beyond the planned 1R on these trades |
| Overconfidence (from your notes) | -$729.00 | net P&L of trades with this language in the notes |
| Revenge / tilt (from your notes) | -$556.00 | net P&L of trades with this language in the notes |
| Overtrading | -$549.00 | net P&L of trades beyond your typical daily count on busy days |
| Overconfidence after a winning streak (hot-hand) | -$428.12 | P&L from the size above your median on these trades |
| Revenge trading | -$294.45 | P&L from the size above your median on these trades |
| Anchoring: averaging down | -$161.00 | net P&L of the added trades |
| Loss chasing (gambler's fallacy) | -$74.28 | P&L from the size above your median on these trades |
| FOMO / chasing entries (from your notes) | $22.00 | net P&L of trades with this language in the notes |
| Fear / exiting early (from your notes) | $95.00 | net P&L of trades with this language in the notes |

<sub>Association, not causation: this is how the flagged trades turned out, not a guaranteed saving.</sub>

## 13 pattern(s) flagged

Severity is how large the effect is. Confidence is how sure we are it isn't chance.

### 🔴 Loss aversion: small wins, big losses

**Severity:** high · **Confidence:** high

Your average win is only 0.43x your average loss.

- Average win $98.62 vs average loss -$229.81.
- At this payoff you need a 70% win rate to break even; yours is 57%.
- Largest win #14 NVDA $143.00; largest loss #24 NVDA -$502.00.

**Evidence:** Mann-Whitney U, loss sizes > win sizes (13 vs 17 trades), p = 0.007

**Fix:** Let winners run to the planned target or trail the stop; take partial profits if you must, but don't exit a working trade at the first wobble.

**Could also be:**

- Some strategies (mean reversion, option selling) are built for a high win rate with small wins and occasional large losses. Judge this against your strategy's expected payoff.
- Large losses may come from gaps or slippage rather than reluctance to exit.

<details><summary>Research</summary>

- Kahneman, D. & Tversky, A. (1979). Prospect theory: An analysis of decision under risk. Econometrica, 47(2), 263-291.
- Shefrin, H. & Statman, M. (1985). The disposition to sell winners too early and ride losers too long: Theory and evidence. Journal of Finance, 40(3), 777-790.

</details>

### 🔴 Moving or ignoring stops

**Severity:** high · **Confidence:** high

Losses regularly run past the stop you planned.

- 6 of 29 trades with a planned stop lost more than 1.25R.
- Money lost beyond your planned risk: -$955.50.
- #29 GOOGL: planned -1R, realised -2.01R (-$361.00).
- #16 TSLA: planned -1R, realised -2.00R (-$481.00).
- #13 GOOGL: planned -1R, realised -1.84R (-$331.00).
- #2 MSFT: planned -1R, realised -1.71R (-$213.50).
- #6 META: planned -1R, realised -1.68R (-$227.00).

**Evidence:** directly observed: 6 loss(es) beyond 1.25R
<br>**Associated P&L:** -$955.50 (money lost beyond the planned 1R on these trades)

**Fix:** Place a hard stop order at entry and never widen it. Slippage happens; repeated -2R losses mean the stop is being moved.

**Could also be:**

- Gaps, halts and fast markets can fill well beyond a stop.
- The stop written in the journal may differ from the order actually placed.

<details><summary>Research</summary>

- Kahneman, D. & Tversky, A. (1979). Prospect theory: An analysis of decision under risk. Econometrica, 47(2), 263-291.
- Odean, T. (1998). Are investors reluctant to realize their losses? Journal of Finance, 53(5), 1775-1798.

</details>

### 🔴 Revenge / tilt (from your notes)

**Severity:** high · **Confidence:** high

Your own notes show Revenge / tilt language on 3 trade(s).

- 3 trade(s) with this language in the notes, net -$556.00.
- #7 META (-$212.00): "Need to make it back"
- #8 NVDA (-$182.00): "Angry. Got to get it back"
- #25 TSLA (-$162.00): "Frustrated, wanted to win it back"

**Evidence:** keyword match in 3 note(s)
<br>**Associated P&L:** -$556.00 (net P&L of trades with this language in the notes)

**Fix:** Name the emotion and step away. Strong negative emotion is a stop-trading signal, not an entry signal.

**Could also be:**

- Keyword matching can't see negation or sarcasm ('not chasing this time').
- Writing an emotion down is good practice; the flag is about what happened next, not about noticing it.

<details><summary>Research</summary>

- Lo, A. W. & Repin, D. V. (2002). The psychophysiology of real-time financial risk processing. Journal of Cognitive Neuroscience, 14(3), 323-339.
- Lo, A. W., Repin, D. V. & Steenbarger, B. N. (2005). Fear and greed in financial markets: A clinical study of day-traders. American Economic Review, 95(2), 352-359.

</details>

### 🔴 Hope / denial (from your notes)

**Severity:** high · **Confidence:** high

Your own notes show Hope / denial language on 4 trade(s).

- 4 trade(s) with this language in the notes, net -$1,386.50.
- #2 MSFT (-$213.50): "Stop hit but held, should bounce"
- #13 GOOGL (-$331.00): "Holding, hoping it comes back"
- #16 TSLA (-$481.00): "It'll turn, just hold"
- #29 GOOGL (-$361.00): "Below stop, hoping for a bounce"

**Evidence:** keyword match in 4 note(s)
<br>**Associated P&L:** -$1,386.50 (net P&L of trades with this language in the notes)

**Fix:** Hope is not a stop. If the reason for the trade is gone, so is the trade.

**Could also be:**

- Keyword matching can't see negation or sarcasm ('not chasing this time').
- Writing an emotion down is good practice; the flag is about what happened next, not about noticing it.

<details><summary>Research</summary>

- Lo, A. W. & Repin, D. V. (2002). The psychophysiology of real-time financial risk processing. Journal of Cognitive Neuroscience, 14(3), 323-339.
- Lo, A. W., Repin, D. V. & Steenbarger, B. N. (2005). Fear and greed in financial markets: A clinical study of day-traders. American Economic Review, 95(2), 352-359.

</details>

### 🔴 Revenge trading

**Severity:** high · **Confidence:** medium

3 time(s) you jumped back in right after a loss with a bigger position.

- 6 trade(s) opened within 60 min of closing a loss: win rate 0% (vs 71% otherwise), net -$711.00 (worse than your other trades: p = 0.046).
- #7 META opened 15 min after #6 META lost -$227.00, at 3.0x your median size → -$212.00.
- #8 NVDA opened 15 min after #7 META lost -$212.00, at 1.8x your median size → -$182.00.
- #25 TSLA opened 20 min after #16 TSLA lost -$481.00, at 1.8x your median size → -$162.00.

**Evidence:** Mann-Whitney U, size of post-loss trades > size of other trades (6 vs 24 trades, size = notional value (price x quantity)), p = 0.196
<br>**Associated P&L:** -$294.45 (P&L from the size above your median on these trades)

**Fix:** After a losing trade, take a fixed cool-down (e.g. 30 min) and never increase size on the next trade. Consider a daily max-loss rule that ends the session.

**Could also be:**

- The next setup may genuinely have been higher quality, or used a tighter stop (more shares for the same risk). Record a stop on every trade so size is compared by risk instead of notional value.
- If the size change was part of your plan, tag the trade #planned.

<details><summary>Research</summary>

- Thaler, R. H. & Johnson, E. J. (1990). Gambling with the house money and trying to break even: The effects of prior outcomes on risky choice. Management Science, 36(6), 643-660.
- Coval, J. D. & Shumway, T. (2005). Do behavioral biases affect prices? Journal of Finance, 60(1), 1-34.

</details>

### 🔴 Overconfidence after a winning streak (hot-hand)

**Severity:** high · **Confidence:** medium

You increased size 2 time(s) after 3+ straight wins.

- #6 META: after 4 wins in a row, sized 2.3x your median → -$227.00.
- #24 NVDA: after 5 wins in a row, sized 2.5x your median → -$502.00.
- Net result of those upsized trades: -$729.00.

**Evidence:** Mann-Whitney U, size after 3+ wins > size otherwise (9 vs 21 trades, size = notional value (price x quantity)), p = 0.195
<br>**Associated P&L:** -$428.12 (P&L from the size above your median on these trades)

**Fix:** Past wins don't raise the odds of the next trade. Keep risk per trade fixed (e.g. 1% of account) regardless of recent results.

**Could also be:**

- Growing size with a growing account (fixed-fractional sizing) is a sound rule, not a bias; it shows up gradually, not as a jump right after a streak.
- The setups after the streak may have had tighter stops. Record a stop on every trade so size is compared by risk.

<details><summary>Research</summary>

- Gervais, S. & Odean, T. (2001). Learning to be overconfident. Review of Financial Studies, 14(1), 1-27.
- Gilovich, T., Vallone, R. & Tversky, A. (1985). The hot hand in basketball: On the misperception of random sequences. Cognitive Psychology, 17(3), 295-314.
- Thaler, R. H. & Johnson, E. J. (1990). Gambling with the house money and trying to break even: The effects of prior outcomes on risky choice. Management Science, 36(6), 643-660.

</details>

### 🔴 Disposition effect

**Severity:** high · **Confidence:** low

On average you hold losing trades 23.7x longer than winning trades.

- Average hold: winners 1.1h, losers 1.1d.
- Median hold: winners 1.0h, losers 1.2h.
- 5 loser(s) were held longer than your longest winner (1.5h).
- Longest-held losers: #13 GOOGL (4.1d, -$331.00), #16 TSLA (3.0d, -$481.00), #29 GOOGL (2.2d, -$361.00)

**Evidence:** Mann-Whitney U, losers' holding times > winners' (13 vs 17 trades), p = 0.575
<br>**Associated P&L:** -$1,547.50 (net P&L of losers held longer than your longest winner)

**Fix:** Set the exit before you enter. A losing trade gets closed at the stop, not held until it 'comes back to even'.

**Could also be:**

- Your strategy may deliberately give some trades more time (e.g. swing setups with wide stops). Tag those #planned.
- A few long-held losers can come from overnight or weekend gaps rather than a decision to hold. If the median holds are close, the average is being driven by a handful of trades.

<details><summary>Research</summary>

- Shefrin, H. & Statman, M. (1985). The disposition to sell winners too early and ride losers too long: Theory and evidence. Journal of Finance, 40(3), 777-790.
- Odean, T. (1998). Are investors reluctant to realize their losses? Journal of Finance, 53(5), 1775-1798.

</details>

### 🟠 Overtrading

**Severity:** medium · **Confidence:** medium

On high-activity days your results get worse (typical day: 2 trades).

- Busy days: 2026-03-04 (7 trades, -$681.00).
- Average P&L per trade: -$97.29 on busy days vs -$27.39 on normal days.
- Trades beyond your typical 2 on busy days: 5, net -$549.00.

**Evidence:** Mann-Whitney U, P&L on normal days > P&L on busy days (23 vs 7 trades), p = 0.071
<br>**Associated P&L:** -$549.00 (net P&L of trades beyond your typical daily count on busy days)

**Fix:** Cap yourself at around 3 trades a day and only take A+ setups from your playbook.

**Could also be:**

- Busy days may coincide with volatile sessions that are harder for everyone.
- Your strategy may simply produce more signals on some days; compare results by setup, not just by day.

<details><summary>Research</summary>

- Barber, B. M. & Odean, T. (2000). Trading is hazardous to your wealth: The common stock investment performance of individual investors. Journal of Finance, 55(2), 773-806.
- Odean, T. (1999). Do investors trade too much? American Economic Review, 89(5), 1279-1298.

</details>

### 🟠 FOMO / chasing entries (from your notes)

**Severity:** medium · **Confidence:** medium

Your own notes show FOMO / chasing entries language on 2 trade(s).

- 2 trade(s) with this language in the notes, net $22.00.
- #10 TSLA (-$57.00): "chasing the bounce"
- #28 MSFT ($79.00): "Jumped in late, didn't want to miss the move"

**Evidence:** keyword match in 2 note(s)
<br>**Associated P&L:** $22.00 (net P&L of trades with this language in the notes)

**Fix:** Write the entry trigger in your plan before the open. If price has already left the zone, the trade is gone.

**Could also be:**

- Keyword matching can't see negation or sarcasm ('not chasing this time').
- Writing an emotion down is good practice; the flag is about what happened next, not about noticing it.

<details><summary>Research</summary>

- Lo, A. W. & Repin, D. V. (2002). The psychophysiology of real-time financial risk processing. Journal of Cognitive Neuroscience, 14(3), 323-339.
- Lo, A. W., Repin, D. V. & Steenbarger, B. N. (2005). Fear and greed in financial markets: A clinical study of day-traders. American Economic Review, 95(2), 352-359.

</details>

### 🟠 Overconfidence (from your notes)

**Severity:** medium · **Confidence:** medium

Your own notes show Overconfidence language on 2 trade(s).

- 2 trade(s) with this language in the notes, net -$729.00.
- #6 META (-$227.00): "On fire this week, sized up. Easy money"
- #24 NVDA (-$502.00): "Can't lose this week. Sized up big"

**Evidence:** keyword match in 2 note(s)
<br>**Associated P&L:** -$729.00 (net P&L of trades with this language in the notes)

**Fix:** Certainty is a warning sign. Size every trade by your fixed risk rule, never by conviction.

**Could also be:**

- Keyword matching can't see negation or sarcasm ('not chasing this time').
- Writing an emotion down is good practice; the flag is about what happened next, not about noticing it.

<details><summary>Research</summary>

- Lo, A. W. & Repin, D. V. (2002). The psychophysiology of real-time financial risk processing. Journal of Cognitive Neuroscience, 14(3), 323-339.
- Lo, A. W., Repin, D. V. & Steenbarger, B. N. (2005). Fear and greed in financial markets: A clinical study of day-traders. American Economic Review, 95(2), 352-359.

</details>

### 🟠 Loss chasing (gambler's fallacy)

**Severity:** medium · **Confidence:** low

You increased size 1 time(s) after 3+ straight losses.

- #25 TSLA: after 3 losses in a row, sized 1.8x your median → -$162.00.
- Net result of those upsized trades: -$162.00.

**Evidence:** Mann-Whitney U, size after 3+ losses > size otherwise (6 vs 24 trades, size = notional value (price x quantity)), p = 0.789
<br>**Associated P&L:** -$74.28 (P&L from the size above your median on these trades)

**Fix:** A losing streak doesn't make a win 'due'. Cut size, or stop for the day, after a run of losses.

**Could also be:**

- A deliberate scaling or recovery plan would look the same; tag those trades #planned.
- The setups after the streak may have had tighter stops. Record a stop on every trade so size is compared by risk.

<details><summary>Research</summary>

- Tversky, A. & Kahneman, D. (1971). Belief in the law of small numbers. Psychological Bulletin, 76(2), 105-110.
- Thaler, R. H. & Johnson, E. J. (1990). Gambling with the house money and trying to break even: The effects of prior outcomes on risky choice. Management Science, 36(6), 643-660.

</details>

### 🟠 Anchoring: averaging down

**Severity:** medium · **Confidence:** low

You added to a losing position 1 time(s) instead of respecting the original plan.

- #17 TSLA: added at 232 while #16 TSLA (entered 240) was still open and under water.
- Combined result of these positions: -$642.00.

**Evidence:** directly observed: 1 add(s) at a worse price
<br>**Associated P&L:** -$161.00 (net P&L of the added trades)

**Fix:** Your entry price is irrelevant to the market. Only add to positions that are working, and only if it was in the plan.

**Could also be:**

- Scaling into a position in planned tranches looks identical; tag planned adds #planned.

<details><summary>Research</summary>

- Tversky, A. & Kahneman, D. (1974). Judgment under uncertainty: Heuristics and biases. Science, 185(4157), 1124-1131.
- Shefrin, H. & Statman, M. (1985). The disposition to sell winners too early and ride losers too long: Theory and evidence. Journal of Finance, 40(3), 777-790.

</details>

### 🟡 Fear / exiting early (from your notes)

**Severity:** low · **Confidence:** low

Your own notes show Fear / exiting early language on 1 trade(s).

- 1 trade(s) with this language in the notes, net $95.00.
- #5 AMD ($95.00): "Took it off at +1, nervous"

**Evidence:** keyword match in 1 note(s)
<br>**Associated P&L:** $95.00 (net P&L of trades with this language in the notes)

**Fix:** Use a predefined target or trailing stop so fear doesn't decide the exit.

**Could also be:**

- Keyword matching can't see negation or sarcasm ('not chasing this time').
- Writing an emotion down is good practice; the flag is about what happened next, not about noticing it.

<details><summary>Research</summary>

- Lo, A. W. & Repin, D. V. (2002). The psychophysiology of real-time financial risk processing. Journal of Cognitive Neuroscience, 14(3), 323-339.
- Lo, A. W., Repin, D. V. & Steenbarger, B. N. (2005). Fear and greed in financial markets: A clinical study of day-traders. American Economic Review, 95(2), 352-359.

</details>

<sub>Educational tool only. Findings are patterns in your journal that are consistent with known biases; they don't prove the cause. Not financial advice.</sub>
