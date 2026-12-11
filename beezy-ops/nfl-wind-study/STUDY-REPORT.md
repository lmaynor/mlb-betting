# RES-40: NFL Wind Study — Do Takeable Passing-Prop Lines Under-Adjust for Forecast Wind?

Built Dec 3, 2026 on the owner's order. Design pre-registered in
PREREG.md before any grading. All numbers below come from
outputs/results.json (code/grade.py) and are reproducible from the code
in this folder.

## Verdict in one paragraph

The under-adjustment is real and large. In outdoor games where the
archived day-before forecast called for wind of 15 mph or more, closing
under bets on the five passing-prop markets, selected by a simple
trailing-average distribution shifted by the Spielman effect sizes,
returned +34.0% on 203 bets (game-clustered 95% CI +15.2% to +53.5%).
Unders beat the consensus closing line in 67% of player-games at
15-19 mph and 75% at 20+ mph, against 51% in calm games. Books shade
windy-game QB passing lines only about 1.6 points of percentage relative
to their own calm-game baseline, against a measured production effect of
10.7% — a differential under-adjustment gap of +12.3pp (CI +8.1 to
+16.1). BUT the pre-registered promotion bar also required the
wind-adjusted arm to beat a no-adjustment control arm by 3pp of ROI, and
it did not (+34.0% vs +38.3%): the closing lines in windy games sit so
far above even an unadjusted expectation that the naive model finds most
of the same bets. The wind adjustment's value shows up as volume, not
accuracy: its 68 extra bets (the control's 135 are a strict subset)
earned +27.2% themselves. Verdict per the bars as written: **strong
LEAD, not a promotion.** The forward arm (below) is the path to a
promotion decision, and it started capturing on Dec 3.

## 1. Inventory (what we actually have)

### Historical lines
- **BettingPros library (ours, in GCS)** is the line source. NFL player
  props span Sep 1, 2021 to Nov 26, 2026 with opening rows, closing rows,
  and consensus rows, each stamped with a last-update time; about 9
  sportsbooks per player-game at the close. Study markets over the full
  span: passing yards 81k rows, completions 71k, passing TDs 76k,
  receiving yards 466k, receptions 404k. Verified by sampling: exactly
  one close row and one open row per (event, player, book, side). Close
  stamps: 62.5% land within minutes of kickoff (the closing capture),
  81% within 6 hours; the tail is books whose price never moved after
  posting. Open stamps sit a median 104 hours before kickoff.
- **BestBook**: live recorder running since about Nov 29-30, 2026.
  Forward only, no history. It is the forward arm's price source.
- **ParlayAPI**: live API only; nothing banked historically (partnership
  paused per their Nov 10 reply).
- **Kalshi NFL props**: no banked prop tape. Kalshi's API keeps
  candlestick history for settled markets, but liquidity there is thin;
  flagged as a possible extension, not used.

### Forecasts
- **Open-Meteo Previous-Runs API (free)** serves true archived
  day-ahead forecasts (previous_day1..7 model runs) — but only from
  about the 2024 season onward; the same fields are null for 2021 and
  2023 test windows. That caps the honest historical window at
  2024-2026, which is what this study uses. The Historical-Forecast API
  returns numbers for earlier years but they are not genuine day-ahead
  forecasts and were not used as such.
- nflverse recorded game-time wind exists for only 392 of 535 outdoor
  games in 2024-26, so even the fallback design has coverage holes.
  Recorded wind is used here only as a labeled sensitivity.

### Distribution machinery
The repo's generative NFL prop engine (mlb-betting-combined/nfl) has
full probability distributions and already takes wind as an input, but
its hierarchical passing variants were rejected in the Nov 1, 2026
adoption eval. This study therefore uses its own empirical frame:
a trailing-only player expectation (current season weight 1.0, prior
season 0.5, minimum 4 weighted prior games — no look-ahead, unlike the
outside study's full-season baseline) and a per-market dispersion
measured on calm outdoor games.

## 2. Design (as pre-registered; amendments logged in PREREG.md)

- Population: NFL regular-season outdoor/open-roof games, Sep 1, 2024 to
  Nov 26, 2026, with a non-null day-1 forecast: 473 games. Bands by
  day-1 forecast wind at kickoff: under 10 (339 games), 10-14 (105),
  15-19 (23), 20+ (6). Only 29 games at 15+ across three seasons — the
  historical sample is inherently thin, which is why the verdict bars
  and the forward arm matter.
- Bet rule: 1 unit flat on the UNDER at the best available book price
  when the effect-adjusted under probability beats the price's breakeven
  by at least 3 points. One bet per player/market/game. Pushes graded
  as losses (conservative). Juice is inside the taken price.
- Frame C (primary): the final closing row per book, decided just
  before kickoff with the day-1 forecast as the information set (the
  forecast was public a day earlier; this is the conservative subset of
  what a T-24h bettor knew). Frame M (secondary): the subset of prices
  that never moved from open to close — those were genuinely takeable
  at T-24h at that exact price. Frame C-fresh sensitivity: only books
  whose closing stamp falls within 6 hours of kickoff.
- Control arm: identical rule with zero wind effect. Sensitivities:
  recorded wind, effects shrunk 50%, day-2 forecast.
- Shading measurement: consensus close line vs trailing expectation by
  band, against the full-adjustment benchmark.

## 3. Results

### Betting grade, pooled 15+ band (primary frame C)
| Arm | Bets | Games | Win rate | ROI | 95% CI |
|---|---|---|---|---|---|
| Wind-adjusted | 203 | 28 | 68.0% | **+34.0%** | +15.2% to +53.5% |
| Control (no adjustment) | 135 | 26 | 70.4% | +38.3% | +12.8% to +62.9% |
| Wind-only incremental bets | 68 | — | 64.7% | +27.2% | — |

Per market (wind arm, 15+): completions +64% (34 bets), passing yards
+53% (39), passing TDs +36% (12), receptions +22% (69), receiving yards
+14% (49).

### Other frames and sensitivities (wind arm, 15+)
| Frame | Bets | ROI | 95% CI |
|---|---|---|---|
| M: price unchanged since open (T-24h takeable) | 123 | +41.2% | +18.1% to +61.8% |
| C-fresh: stamps within 6h of kickoff | 197 | +33.3% | +13.0% to +53.7% |
| Effects shrunk 50% | 166 | +35.4% | +17.1% to +54.5% |
| Day-2 forecast instead of day-1 | 201 | +21.3% | +5.3% to +38.5% |
| Recorded wind (weaker design, labeled) | 199 | +32.5% | +13.9% to +50.2% |

### 10-14 mph band
Wind arm +7.4% ROI on 583 bets, CI −3.7% to +18.5%; control +8.1%.
No separable wind effect at 10-14 — consistent with the outside study's
near-zero production effect there. Not tradeable on this evidence.

### Shading (how much do books move the line for wind?)
Differential vs each market's own calm-game baseline (post-hoc
diagnostic; the absolute version in the prereg shows the same ordering
with larger numbers):

| Market | Differential shading, 15+ | Full-effect benchmark | Gap | 95% CI |
|---|---|---|---|---|
| QB passing yards | +1.6pp | −10.7pp | **+12.3pp** | +8.1 to +16.1 |
| QB completions | +0.5pp | −7.6pp | +8.1pp | +4.8 to +11.4 |
| QB passing TDs | +1.7pp | −7.9pp | +9.6pp | +3.6 to +15.5 |
| WR/TE receiving yards | −2.7pp | −9.7pp | +7.0pp | +3.7 to +10.4 |
| WR/TE receptions | −2.8pp | −5.0pp | +2.3pp | −2.2 to +6.7 |

Books shade windy lines a little (receiving) or not at all (passing),
against production effects of 5-11%. Four of five gaps exclude zero.

### Placebo check (post-hoc validity diagnostic)
Applying the same wind effect sizes in CALM games (where no effect
exists) loses money: 2,548 bets, ROI −5.2% (CI −10.5% to −0.3%). The
frame does not manufacture under profits; the windy-game result is not
an artifact of the rule.

### Raw under rates vs consensus close (no model at all)
Calm 50.7% (n=6,107) · 10-14: 49.5% (1,952) · 15-19: 67.0% (436) ·
20+: 74.8% (107).

### Verdict bars (pre-registered)
1. At least 100 bets in the pooled 15+ wind arm: 203. PASS.
2. ROI positive with CI lower bound above −2%: +34.0%, lower +15.2%. PASS.
3. Wind ROI at least control ROI + 3pp: +34.0% vs +38.3%. **FAIL.**
4. QB-yards shading gap at least 3pp in 15+: +12.3pp differential
   (+16.8pp absolute). PASS.

Three of four bars pass. Bar 3 fails for an instructive reason: when
under-adjustment is this large, the anomaly is visible in the line
itself (windy-game closes sit ~6% above the trailing mean, vs ~4.5% in
calm games), so an unadjusted model harvests most of it too. The
adjustment buys breadth (50% more bets at +27%), not a higher win rate
on the shared core. Under the bars as written, that is a LEAD. The bar
itself is flagged for redesign in the forward pre-registration (the
forward read should judge the wind arm on its own ROI and on the
incremental bets' ROI, not on beating a control that free-rides on the
same mispricing).

## 4. Limits, stated plainly

- 28-30 windy games in three seasons. The CIs are honestly wide and a
  handful of weather systems drive the result. This is the main reason
  the verdict is a lead rather than a promotion, alongside bar 3.
- The trailing expectation is crude (no opponent, injury, or pace
  adjustments). The placebo and the differential shading guard the main
  confounds, but a richer expectation would change bet selection at the
  margin.
- Closing prices are the BettingPros banker's capture across ~9 books;
  best-available-odds selection assumes the bettor can reach the best
  book. Prices are real and juice is charged, but this is a panel
  close, not a single-book execution guarantee. Frame M (unchanged
  prices) is the strictest takeability read and it is the strongest
  frame, which cuts in the study's favor.
- Effect sizes are the outside study's, taken as priors. The shrunk-50%
  sensitivity (+35.4%) says the conclusion does not depend on taking
  them at full strength.

## 5. Forward arm (running)

- code/capture_forward.py snapshots the live Open-Meteo forecast for
  every upcoming outdoor game, append-only. First snapshots banked
  Dec 3, 2026 (10 games). Spec: run every ~3 hours so each game gets
  captures bracketing T-24h and T-6h (the parent wires the schedule).
- Population: 2026 Week 13 (from Dec 3) through the playoffs, same
  markets, bands, and bet rule. Lines from the BestBook recorder tape
  and the BettingPros daily banker.
- **First forward grade: Dec 8, 2026** (after Week 13 settles).
- Promotion path: at least 30 forward band bets at 15+ before any
  live-money conversation; the forward verdict judges the wind arm's
  own ROI plus the incremental-bet ROI (bar-3 redesign, noted above).

## Files
- PREREG.md — pre-registration with amendment log.
- code/pull_forecasts.py, code/pull_lines.py, code/build_dataset.py,
  code/grade.py, code/capture_forward.py, code/stadiums.csv.
- outputs/results.json (full numbers), outputs/game_forecasts.csv,
  outputs/player_games.csv, outputs/frameC_wind_bets.csv,
  outputs/frameC_control_bets.csv.
