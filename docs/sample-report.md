# Trade bias check

**30 trades** · 2026-03-02 09:45:00 → 2026-03-18 15:00:00

| Win rate | Net P&L | Profit factor | Avg win | Avg loss | Discipline score |
|---|---|---|---|---|---|
| 57% | -$1,311.00 | 0.56 | $98.62 | -$229.81 | **0/100** |

## 13 bias(es) flagged

### 🔴 Disposition effect · high

You hold losing trades 23.7x longer than winning trades.

- Average hold: winners 1.1h, losers 1.1d.
- Median hold: winners 1.0h, losers 1.2h.
- Longest-held losers: #13 GOOGL (4.1d, -$331.00), #16 TSLA (3.0d, -$481.00), #29 GOOGL (2.2d, -$361.00)

**Fix:** Set the exit before you enter. A losing trade gets closed at the stop, not held until it 'comes back to even'.

### 🔴 Loss aversion: small wins, big losses · high

Your average win is only 0.43x your average loss.

- Average win $98.62 vs average loss -$229.81.
- At this payoff you need a 70% win rate to break even; yours is 57%.
- Largest win #14 NVDA $143.00; largest loss #24 NVDA -$502.00.

**Fix:** Let winners run to the planned target or trail the stop; take partial profits if you must, but don't exit a working trade at the first wobble.

### 🔴 Revenge trading · high

3 time(s) you jumped back in right after a loss with a bigger position.

- 6 trade(s) opened within 60 min of closing a loss: win rate 0% (vs 71% otherwise), net -$711.00.
- #7 META opened 15 min after #6 META lost -$227.00, at 3.0x your normal size → -$212.00.
- #8 NVDA opened 15 min after #7 META lost -$212.00, at 1.8x your normal size → -$182.00.
- #25 TSLA opened 20 min after #16 TSLA lost -$481.00, at 1.8x your normal size → -$162.00.

**Fix:** After a losing trade, take a fixed cool-down (e.g. 30 min) and never increase size on the next trade. Consider a daily max-loss rule that ends the session.

### 🔴 Overconfidence after a winning streak (hot-hand) · high

You increased size 2 time(s) after 3+ straight wins.

- #6 META: after 4 wins in a row, sized 2.3x normal → -$227.00.
- #24 NVDA: after 5 wins in a row, sized 2.5x normal → -$502.00.
- Net result of those upsized trades: -$729.00.

**Fix:** Past wins don't raise the odds of the next trade. Keep risk per trade fixed (e.g. 1% of account) regardless of recent results.

### 🔴 Moving or ignoring stops · high

Losses regularly run past the stop you planned.

- 6 of 29 trades with a planned stop lost more than 1.25R.
- Money lost beyond your planned risk: -$955.50.
- #29 GOOGL: planned -1R, realised -2.01R (-$361.00).
- #16 TSLA: planned -1R, realised -2.00R (-$481.00).
- #13 GOOGL: planned -1R, realised -1.84R (-$331.00).
- #2 MSFT: planned -1R, realised -1.71R (-$213.50).
- #6 META: planned -1R, realised -1.68R (-$227.00).

**Fix:** Place a hard stop order at entry and never widen it. Slippage happens; repeated -2R losses mean the stop is being moved.

### 🔴 Revenge / tilt (from your notes) · high

Your own notes show Revenge / tilt language on 3 trade(s).

- 3 trade(s) with this language in the notes, net -$556.00.
- #7 META (-$212.00): "Need to make it back"
- #8 NVDA (-$182.00): "Angry. Got to get it back"
- #25 TSLA (-$162.00): "Frustrated, wanted to win it back"

**Fix:** Name the emotion and step away. Strong negative emotion is a stop-trading signal, not an entry signal.

### 🔴 Hope / denial (from your notes) · high

Your own notes show Hope / denial language on 4 trade(s).

- 4 trade(s) with this language in the notes, net -$1,386.50.
- #2 MSFT (-$213.50): "Stop hit but held, should bounce"
- #13 GOOGL (-$331.00): "Holding, hoping it comes back"
- #16 TSLA (-$481.00): "It'll turn, just hold"
- #29 GOOGL (-$361.00): "Below stop, hoping for a bounce"

**Fix:** Hope is not a stop. If the reason for the trade is gone, so is the trade.

### 🟠 Overtrading · medium

On high-activity days your results get worse (typical day: 2 trades).

- Busy days: 2026-03-04 (7 trades, -$681.00).
- Average P&L per trade: -$97.29 on busy days vs -$27.39 on normal days.

**Fix:** Cap yourself at around 3 trades a day and only take A+ setups from your playbook.

### 🟠 Loss chasing (gambler's fallacy) · medium

You increased size 1 time(s) after 3+ straight losses.

- #25 TSLA: after 3 losses in a row, sized 1.8x normal → -$162.00.
- Net result of those upsized trades: -$162.00.

**Fix:** A losing streak doesn't make a win 'due'. Cut size, or stop for the day, after a run of losses.

### 🟠 Anchoring: averaging down · medium

You added to a losing position 1 time(s) instead of respecting the original plan.

- #17 TSLA: added at 232 while #16 TSLA (entered 240) was still open and under water.
- Combined result of these positions: -$642.00.

**Fix:** Your entry price is irrelevant to the market. Only add to positions that are working, and only if it was in the plan.

### 🟠 FOMO / chasing entries (from your notes) · medium

Your own notes show FOMO / chasing entries language on 2 trade(s).

- 2 trade(s) with this language in the notes, net $22.00.
- #10 TSLA (-$57.00): "chasing the bounce"
- #28 MSFT ($79.00): "Jumped in late, didn't want to miss the move"

**Fix:** Write the entry trigger in your plan before the open. If price has already left the zone, the trade is gone.

### 🟠 Overconfidence (from your notes) · medium

Your own notes show Overconfidence language on 2 trade(s).

- 2 trade(s) with this language in the notes, net -$729.00.
- #6 META (-$227.00): "On fire this week, sized up. Easy money"
- #24 NVDA (-$502.00): "Can't lose this week. Sized up big"

**Fix:** Certainty is a warning sign. Size every trade by your fixed risk rule, never by conviction.

### 🟡 Fear / exiting early (from your notes) · low

Your own notes show Fear / exiting early language on 1 trade(s).

- 1 trade(s) with this language in the notes, net $95.00.
- #5 AMD ($95.00): "Took it off at +1, nervous"

**Fix:** Use a predefined target or trailing stop so fear doesn't decide the exit.

<sub>Educational tool only. It looks for behavioural patterns in your own journal; it is not financial advice.</sub>
