# RES-40 NFL wind study — PRE-REGISTRATION

Written Dec 3, 2026, BEFORE the grading code was run. The inventory that
forces this design is in STUDY-REPORT.md. Any deviation from this document
in the final report must be named as a deviation.

## Hypothesis

Takeable NFL passing-prop lines under-adjust for forecast wind. At archived
day-1 forecast wind >= 15 mph, closing UNDER prices on QB passing yards,
QB completions, QB passing TDs, WR/TE receiving yards and WR/TE receptions
carry positive expected value once the Spielman production effect is
applied, because books shade the line by less than the production effect.

## Population

- NFL regular-season games, 2024-09-01 .. 2026-11-26 (the overlap of the
  BettingPros bank and the Open-Meteo previous-runs forecast archive).
- Roof outdoors or open (per-game, from nflverse games.csv). Domes, closed
  retractable roofs and SoFi excluded.
- Day-1 archived forecast (Open-Meteo previous-runs, wind_speed_10m
  previous_day1 at the kickoff hour, stadium coordinates) must be non-null.
- Markets: passing-yards, passing-completions, passing-touchdowns,
  receiving-yards, receptions (BettingPros library v1, CORE series).
- Books: sportsbook rows only (book_kind = 'book'). Consensus is a witness,
  never a taken price. DFS and exchange rows are excluded from taking.

## Effect-size priors (Spielman / smartprophq, Dec 2026; production effect
vs calm baseline, applied as a mean shift to the player's trailing
expectation)

Primary banding is 15+ combined (power); sub-bands descriptive.

| Market | 10-14 | 15-19 | 20+ | 15+ (primary) |
|---|---|---|---|---|
| QB passing yards | -2.8% | -8.6% | -18.0% | -10.7% |
| QB completions | -2.3% | -4.9% | -16.8% | -7.6% |
| QB passing TDs | -8.4% (flagged non-monotone by author) | -6.2% (CI incl 0) | n/a | -7.9% (CI incl 0, weak) |
| WR/TE receiving yards | -1.2% | -8.5% | -13.6% | -9.7% |
| WR/TE receptions | n/a (use 15-19 value) | -3.9% | n/a | -5.0% |

## Player expectation and distribution frame (bottom-up, trailing only)

- Expectation mu: weighted mean of the player's stat over prior games —
  current-season games weight 1.0, previous-season games weight 0.5.
  Minimum 4 weighted prior games, else the player-game is excluded from
  the betting grade (counted in coverage). NO full-season or future
  information: this kills the outside study's second look-ahead flaw.
- Dispersion: per market, sigma_m = sd of standardized residuals
  (actual - mu)/mu over calm-band (forecast < 10 mph) outdoor player-games
  in the population.
- Adjusted P(under at line L) = Phi( (L - mu*(1+e_band)) / (mu*sigma_m) ),
  normal approximation on the ratio scale, threshold at the .5 line.

## Frames

- FRAME C (primary): the book's final pre-kickoff row (the closing panel
  as banked; one row per book/player/side by construction). Stamp audit
  on the pulled bank: 62% of close stamps sit within minutes of the
  scheduled kickoff (the banker's closing capture), 81% within 6h; the
  tail is books whose price never moved after posting. Decision time is
  therefore just before kickoff and the price is the takeable close.
  Information set: day-1 forecast (a conservative subset of what a bettor
  at that moment knew). Bet UNDER, 1 unit flat, at that row's odds, when
  adjusted P(under) - breakeven(odds) >= 0.03. One bet per (player,
  market, game): the best qualifying odds across books. Both sides of
  the book's quote must exist. Sensitivity (pre-registered): Frame
  C-fresh restricts to rows stamped within [kickoff-6h, kickoff+15min].
- CONTROL ARM: identical, with e = 0 everywhere. The wind arm minus the
  control arm isolates the adjustment's contribution.
- FRAME M (secondary): Frame C restricted to (book, player, market) whose
  final line equals its open line and whose final odds are within 0.10
  decimal of the open odds — the price that was live at kickoff-24h.
  Decision time kickoff-24h, forecast day-1.
- FRAME O (descriptive only, no betting grade): line shading at the open
  vs the day-N archived forecast, N = days from open stamp to kickoff.

## Shading measurement (co-primary descriptive)

Per (player, market), consensus closing line: shading = close/mu - 1 by
forecast band, against the full-adjustment benchmark e_band.
Gap = shading - e_band (positive gap = books shaded less than the full
production effect). Game-clustered bootstrap CIs. Same for open lines.

## Witnesses (never gates)

- CLV: taken unders vs consensus closing de-vigged P(under).
- Raw under hit rate by band, no model.

## Verdict bars (set now, not after seeing results)

- PROMOTE to a forward live-shadow candidate: Frame C wind arm, pooled
  five markets, 15+ band: n_bets >= 100, ROI > 0 with game-clustered 95%
  CI lower bound > -2%, wind-arm ROI >= control-arm ROI + 3pp, and QB
  passing yards shading gap in 15+ >= 3pp.
- LEAD: n_bets 40-99 in band, or CIs straddle the promote bars.
- KILL: pooled 15+ ROI CI upper bound < 0, or QB-yards shading gap < 2pp
  with CI excluding 3pp (books already shade fully).

## Amendment (Dec 3, 2026, before any grading run)

Minimum trailing-expectation floors for a player-game to enter the
betting grade or the sigma pool (mirrors the outside study's minimum
baselines; keeps ratio statistics off tiny denominators):
passing yards mu >= 100, completions mu >= 10, passing TDs mu >= 0.8,
receiving yards mu >= 20, receptions mu >= 2. Player-games below the
floor are counted in coverage and excluded from grades. Receiving
markets are restricted to WR/TE player-games (the prior is a WR/TE
estimate; the outside study found no RB receiving effect).

## Sensitivity arms (labeled, never the headline)

(a) recorded wind (nflverse games.csv) in place of the forecast;
(b) effect sizes shrunk 50%; (c) day-2 forecast as the Frame C signal.

## Forward arm (pre-registered here)

2026 Week 13 (from Dec 3) through the playoffs, same population/market/
rule definitions, forecasts captured LIVE at T-24h and T-6h by
code/capture_forward.py, lines from the BestBook recorder tape and the
BettingPros daily banker. First forward grade: Dec 8, 2026 (after Week
13 settles). A forward
verdict needs >= 30 band bets before any live-money conversation; the
historical result, whatever it is, does not skip that gate.
