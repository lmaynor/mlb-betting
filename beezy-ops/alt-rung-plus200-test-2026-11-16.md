# LAD-04: Alt-Rung +200 Model-Distribution Test

**Verdict: NO for every stat tested.** Pricing alt rungs from our own production distribution and betting where our fair beats the rung price by 3pp or 5pp lost money in the forward window (banked Oct 16 to Nov 15, 2026) on Novig, the only banked two-sided ladder carrier. The one positive cell worth watching is NHL SOG in the +180 to +220 vicinity at the 5pp gate (n=20, ROI +65.0%, CI [+9.6%, +124.2%]); it sits inside an otherwise negative SOG family and does not meet the confirmation bar. The banking change shipped: OddsAccum now banks the four NBA alternate markets (FanDuel and Hard Rock retail alt ladders included), verified with new banked rows.

## Verdict table (Novig rungs, forward window, 3pp gate, flat stakes)

ROI with game-cluster bootstrap 95% CI. Distance is rung point minus the production main line, in stat units.

| Stat | Pooled ROI (n) | +1 rung | +2 rungs | +3 or more | Verdict |
|---|---|---|---|---|---|
| NBA rebounds | -14.0% [-35.7, +9.9] (123) | +12.7% [-19.2, +46.2] (63) | -37.0% [-69.7, -4.1] (50) | -67.2% (10) | NO |
| NHL shots on goal | -18.4% [-41.5, +7.5] (120) | -17.7% [-40.8, +6.9] (119) | n=1 in band | none in band | NO |
| NBA points | -10.9% [-29.3, +6.4] (264) | -27.7% (7) | -4.6% [-36.4, +24.8] (67) | -12.5% [-32.3, +8.2] (190) | NO |
| NBA threes | -0.5% [-32.7, +30.7] (98) | -5.7% [-34.9, +25.2] (95) | n=3 in band | none in band | NO |
| NBA assists (control) | -17.7% [-54.4, +18.8] (74) | -26.1% (48) | -2.3% (26) | none in band | NO (control, as designed) |

At the 5pp gate the picture does not change: rebounds -23.2% (n=99), SOG -4.1% (n=74), points -3.1% (n=232), threes +12.3% [-24.6, +50.6] (n=69), assists -9.7% (n=57). No stat clears the confirmation bar (pooled forward ROI positive with the CI excluding a material loss, plus sound tail calibration).

### The +200 vicinity slice (+180 to +220), the exact prices Luc named

| Stat | 3pp gate | 5pp gate |
|---|---|---|
| Rebounds | n=24, hit 33.3% vs 33.3% implied, ROI +0.2% [-55.6, +65.6] | n=22, hit 36.4%, ROI +9.3% [-48.9, +80.8] |
| SOG | n=30, hit 40.0% vs 33.4% implied, ROI +20.6% [-27.0, +75.4] | n=20, hit 55.0% vs 33.4% implied, ROI +65.0% [+9.6, +124.2] |
| Points | n=67, ROI -28.8% [-57.3, +1.9] | n=59, ROI -19.1% |
| Threes | n=22, ROI -32.9% | n=16, ROI -26.1% |
| Assists | n=19, ROI -37.8% | n=14, ROI -37.6% |

Rebounds at +200 is a coin flip after vig (hit rate exactly equals implied). SOG at +200 is the single encouraging cell in the run, and it is 20 bets.

## Method

- **Prices**: Novig rungs from OddsAccum raw snapshots (ParlayAPI payloads), banked Oct 16 to Nov 15, 2026. Decision price is the first snapshot sighting of each player-market ladder (the production officials convention; median decision lead 12.5 hours before tip). Closing rung price is the last pre-tip snapshot carrying that rung, used for CLV.
- **Our distribution**: the EVSweep served board archives (engine empirical_ewm_v2), i.e. the production projections exactly as produced at decision time. No distribution was fitted on the window. Each archive row carries proj_mean and p_over_model at the main line; the production dispersion (NegBin alpha for rebounds/assists/threes/SOG, normal sd for points) was recovered per player-game by inverting that row's own (mean, line, p_over_model) triple. Recovered alphas are tight, as expected for a league-fitted parameter: rebounds median 0.120 (IQR 0.105 to 0.127), assists 0.115, threes 0.124, SOG 0.047; points effective sd/mean 0.50. Rungs were then priced from that recovered distribution.
- **Selection**: over bets only, rungs 1+ units above the production main line, decision price +150 to +300, bet when our fair minus the rung's raw implied probability clears the gate (3pp and 5pp reported separately). Flat 1-unit stakes. Outcomes from the NBA and NHL boxscore masters (NBA joined by game, because the master's date column mixes conventions; NHL by date).
- **Population**: 29,391 Novig rung rows extracted; 20,542 joined to a production distribution and an outcome (NBA 15,917 of 22,371; NHL 4,625 of 7,020). Losses: no archive row 2,390 (archives start Oct 20 NBA / Oct 17 NHL), dispersion not identifiable 2,762, no outcome 3,697 (mostly games on Nov 15-16 whose boxscores were not yet banked, plus Nov 15 NHL, whose skater master ends Nov 14). Band population after all filters: 2,808 rungs.
- **Overround actually paid** (mean implied over + implied under minus 1, at selected rungs): rebounds 12.7pp, SOG 15.9pp, points 14.1pp, threes 13.6pp, assists 10.6pp. Across all two-sided rungs, overround at +1/+2 rungs runs 10 to 16pp by stat, versus 8 to 15pp at the main line in this early-decision substrate. The gross model edge at selection (mean fair minus mean implied, about 7 to 13pp) is the same order as the rung vig, which is the arithmetic heart of the negative result.
- **CLV**: mean implied-probability move from decision to closing rung price is between -1.3pp and +0.6pp in every stat cell. Selected rungs did not systematically beat the close.

## Tail calibration (the mechanism check)

Predicted vs realized exceedance over ALL Novig rungs at each distance (not just selected bets):

| Stat | +1 rung pred / realized (n) | +2 rungs pred / realized (n) | +3 or more pred / realized (n) |
|---|---|---|---|
| Rebounds | 0.344 / 0.328 (476) | 0.240 / 0.169 (427) | 0.112 / 0.076 (1,377) |
| SOG | 0.255 / 0.242 (1,090) | 0.119 / 0.106 (1,018) | 0.069 / 0.036 (83) |
| Points | 0.429 / 0.433 (402) | 0.374 / 0.339 (224) | 0.160 / 0.129 (2,293) |
| Threes | 0.244 / 0.244 (836) | 0.117 / 0.121 (849) | 0.055 / 0.041 (878) |
| Assists | 0.321 / 0.306 (330) | 0.177 / 0.148 (447) | 0.086 / 0.039 (875) |

Headline: at +1 our tails are honest (worst miss +1.6pp). The overprediction grows with distance and is worst exactly where the hypothesis needs the tail most: rebounds +2 overpredicts by +7.1pp, and at +3 or more every stat overpredicts (+1.4 to +4.7pp). The selection-region view is sharper: among +1/+2 rungs where our fair is 0.30 to 0.50 (the region the gates select from), realized exceedance runs 3 to 13pp below prediction for rebounds and SOG (rebounds fair 0.50+ bin: predicted 0.555, realized 0.297, n=37; SOG 0.40 to 0.50 bin: 0.430 vs 0.300, n=50). The gate preferentially selects our most overconfident tail calls, a winner's-curse pattern. Because of this, the ROI numbers above are, if anything, flattered relative to what a recalibrated tail would produce; the NO verdicts do not hinge on calibration charity.

One structural finding: Novig's own power-de-vigged fairs at +1/+2 sit well below realized exceedance for SOG (0.171 vs 0.242 at +1; 0.061 vs 0.106 at +2) and threes (0.170 vs 0.244; 0.061 vs 0.121). That gap is the shape Luc hypothesized. It is not bettable on the over side, because Novig loads the rung vig onto the over price: at 15 to 16pp overround, the raw over implied (about 0.31 on selected SOG rungs) already sits above the realized rate (0.25). A diagnostic outside the tested band confirms there is no reservoir above +300 either: gate-selected SOG rungs priced +300 to +700 returned -58.0% (3pp, n=69) and -65.9% (5pp, n=38); rebounds +300 to +700 returned -32.5% (n=169).

## Controls

- **Fade-the-deviation, band-confined** (same rungs, consensus curve fitted per player-game from the decision snapshot's non-DFS, non-Novig books, power de-vig; fade at 3pp/5pp deviation): pooled NBA ROI -14.7% (n=120) at 3pp and -17.1% (n=100) at 5pp. By stat at 3pp: points -22.1% (71), rebounds -12.9% (25), assists +0.6% (15), threes +12.9% (9). This reproduces the Nov 11 audit's null on the same page as the model test: neither direction of the alt-rung idea pays in this band. The fade is not constructible for SOG from this substrate, because no other book posts a multi-point SOG ladder in the main-market payloads, so there is no consensus curve to deviate from.
- **Assists as the model-side negative control**: our assists tails overpredict monotonically with distance and the gate loses at both thresholds (-17.7% / -9.7%), with the +200 vicinity at -37.8%. The pipeline detects hot tails where they are known to exist, which supports reading the rebounds +2 failure as signal rather than noise.
- **Underdog (secondary surface, DFS pick'em, prices as carried in the feed)**: SOG gate ROI -35.8% [-62.7, -10.6] (n=94) at 3pp and -29.5% (n=55) at 5pp; the +200 vicinity is -56.8% / -100%. NBA stats produced almost no in-band gate selections on Underdog (rebounds n=2, points n=4, threes and assists none). Sleeper posted essentially no in-band rungs (3 sightings all window). The DFS surface is worse than Novig for this idea, not better.

## Banking change (shipped and verified)

- Cloud Run job `odds-bank-nba-props` (the live OddsAccum NBA props accumulator, 10 scheduled runs/day) now runs with `--markets` set to the five core markets plus `player_points_alternate`, `player_rebounds_alternate`, `player_assists_alternate`, `player_threes_alternate`. This is banking requirement 2 from the Nov 11 audit, implemented as the audit specified it (4 extra markets at 1 credit per event-market). The code's literal `tier="full"` switch was not used: it bundles six additional unrelated markets (steals, blocks, turnovers, and the three combo alternates), tripling per-event cost and forcing the credit pace cap to cut core coverage mid-month.
- **Verification by banked rows, not config**: manual execution `odds-bank-nba-props-zskz7` banked `OddsAccum/basketball_nba/raw/2026-11-16/props_0201.json` (8 events). The payload carries all four alternate markets (63 book-market entries, 3,067 alternate outcome rows). Carriers: FanDuel (31) and Hard Rock (32). DraftKings posts no *_alternate markets in this feed, so DK alt rungs remain unbanked from every source we have. `latest.json` for the run lists the 9 markets and `credits_spent: 73` (8 events x 9 markets + 1 slate call).
- **Spend estimate**: the four alternate markets add 4 credits per event per run (this slate: +32 credits on an 8-event run, 41 to 73). At the standing 10 runs/day and typical 8 to 13-event slates, the increment is roughly +320 to +520 credits/day, about +10k to +16k/month, inside the existing NBA monthly budget of 34,400 from the shared 100,000-credit ParlayAPI pool. On heavy-slate months the ledger's pace cap trims granted events rather than overspending; core-market coverage should be watched for the first week.
- **Follow-up for the repo**: `deploy/setup_odds_banking.sh` (line 127) still builds the job args without the markets list; the live job and the script diverge until someone lands the one-line script change.
- **Remaining unlock, not attempted**: the BestBook raw-archive fix is gated on the same `bb` cookie as OPS-01, which only Luc can supply. With today's change, true retail alt rungs (FanDuel, Hard Rock) bank from Nov 16 forward anyway; the retail version of this test becomes runnable on accrued data in a few weeks, and the Novig NO verdicts above are the prior it has to beat.

## Caveats

- Forward window only: the archives begin Oct 20 (NBA) and Oct 17 (NHL), so the judged window is those starts through Nov 15, 2026. Distributions are the as-served production boards, never fitted on the window; there is no earlier in-substrate window to walk forward from.
- Points distance is coarse: Novig steps its points ladder by 5, so most points rungs land in the +3-or-more bucket in stat units, and the points prob-bin calibration is noisy at the low end. The points verdict rests on the pooled and vicinity cells, which are negative regardless.
- NBA points fairs use a single-sd normal recovered at the main line; where production used the skew mixture (hier path), this is an effective-dispersion approximation, second-order at +1/+2 rungs.
- Decision prices are first sightings (median 12.5h pre-tip). Rungs first seen closer to tip may price differently; the test follows the production first-sighting convention throughout, and CLV against the closing rung is reported alongside.
- SOG rungs at +2 and beyond are mostly priced above +300, so the in-band SOG test is effectively a +1 test (119 of 120 selections). The +300 to +700 diagnostic covers the rest of the ladder and is also negative.
- Small cells are labeled with their n everywhere; the SOG +200/5pp cell (n=20) is the only one whose CI excludes zero, and it was not a pre-registered standalone hypothesis.

## Bottom line

The model-distribution version of the alt-rung idea fails on the same rungs where the fade version failed, for a measurable reason: our tail is well calibrated one rung out and increasingly overconfident beyond it, and Novig's rung vig (10 to 16pp, loaded onto the over side) is larger than the gap between Novig's curve and reality. If anything is kept alive, it is narrow: SOG overs one rung up in the +180 to +220 pocket at a strict gate, as a paper-tracked watch, not a play. The durable win from this item is the banking: retail alternate ladders now accrue daily, so the next version of this test runs on FanDuel and Hard Rock rungs instead of an exchange's.

Run artifacts: `~/workspace/alt-rung-work/` (extraction and analysis code, joined rung tables, results JSON).
