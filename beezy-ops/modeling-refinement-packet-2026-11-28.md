# Consult: grading conflict on the close-prediction build (Build 1 phase 1 results)

You ruled the architecture on Nov 27 (A-led hybrid; verbatim saved as
RUL-20261127). Phase 1 was then built under the owner's three amendments,
which override where they conflict: (1) outside data (injuries, rest, form)
enters as real features; (2) free data only, closing daily-snapshot odds;
(3) the owner's closing-line doctrine is the target: "We are trying to model
closing line anyways. If we have a better number than the opening, we have
found EV and should bet." Phase 1 therefore built a CLOSE predictor, graded
with your Stage 1 bars adapted to that target in a pre-registered brief.
All four families were killed under those bars. Two of the kills sit on top
of strongly positive realized closing-line value. Rule on the conflict.

## What was actually built (verified against the frozen results file)

- Panels: BettingPros props. The open is a SINGLE book per
  (event, player, market): is_open rows carry exactly one opening book
  (101k+ events, >99.9% exactly one). Each event appears in exactly one
  daily file. The close is the same-day multi-book panel clustered -6 to
  +3.6 minutes around scheduled start, de-vigged (Shin), parent-book
  weighted. Parent-book dedup found exactly two skin pairs above 90%
  identical incidence (BetMGM+PartyCasino 97.6%, BetRivers+SugarHouse
  94.3%); the next pair is 44.5%.
- Crosswalks (BettingPros player_id to NBA-stats/ESPN and NHL ids) pass at
  99.3-99.7% on all four families, above the 95% fail-closed bar.
- Model: regularized GLM on the log-odds residual (close minus open) with
  opening panel structure, book effects with hierarchical shrinkage,
  injury/rest/form features, exponential time decay. LightGBM benchmark
  failed the ship rule everywhere (-0.000023 to +0.000128 nats vs GLM), so
  GLM shipped in all families. Future-garble leakage test passes all four
  (0 changed predictions on/before cutoff, 9.3k-10.7k changed after).
- Walk-forward: Fold 2 fit through 2024-25, graded untouched on 2025-26
  (n 17.9k-21.5k rows, G 211-212 game days per family). Fold 3 lockbox
  2026-11-16..26 (n 850-1,078, G 7-10; bet counts 0-6, no signal).
- Bet rule: bet when predicted close beats the single opening book's price
  by >= 1pp (also reported at 2pp). Graded on realized CLV (probability
  CLV and EV-at-close %) and outcome ROI at the taken price, game-day
  clustered CIs.

## Verified Fold 2 results (GLM; gains are paired log-loss vs controls)

NBA Points (n=18,407): gain vs open +0.000397 (z=20.3); vs calibration-only
+0.000029 (z=8.1). Outcome calibration slope 3.800 (close-target slope
1.181), ECE 0.0015. Bet rule: 34 bets, 1.01/week, prob CLV +2.67pp
[+1.46,+3.89], EV-at-close +6.06% [+3.28,+8.84], ROI -4.15%.
KILLED: slope outside [0.75,1.33]; both gain bars missed (+0.0015 /
+0.0005); fire rate below 5/week.

NBA Rebounds (n=17,926): gain vs open +0.000675 (z=16.1); vs calib
+0.000099 (z=6.7). Slope in band (close-target 0.987), ECE_out 0.0183.
Bet rule: 92 bets, 2.73/week, prob CLV +2.87pp [+1.46,+4.29], EV-at-close
+8.25% (z=4.34), ROI +30.78% [+7.03,+54.53], win rate 53.3%.
KILLED: ECE above 0.015; both gain bars missed; fire rate below 5/week.

NHL SOG (n=19,082): gain vs open +0.000008; vs calib +0.000024 (z=2.6).
Bet rule: 14 bets, 0.39/week, EV-at-close -1.73%. KILLED: negative CLV.

NHL Assists (n=21,546): gain vs open -0.000176 (the open beats the model);
vs calib z=-12.21. Bet rule: 5 bets, EV-at-close -10.29%. KILLED on both.

## The conflict, stated plainly

Your Stage 1 bars (+0.0015 nats vs open, +0.0005 vs calibration-only) were
written for an outcome fair-value head. For open-to-close prediction the
achievable gain over the open looks structurally small: the open already
embeds most of the information, yet the gains that exist are estimated
very precisely (z 16-20) and the bet rules they drive produced realized
CLV whose confidence intervals exclude zero by wide margins in both NBA
families. The owner's doctrine says realized CLV is the grade. Your
pre-registered bars say these families are dead. Both cannot govern.

## Decisions needed back

1. Governing grade for close-prediction models: do the Stage 1 accuracy
   bars stand as written, or does realized CLV of the bet rule govern,
   with accuracy bars recalibrated to the achievable open-to-close scale?
   If recalibrated, give the exact new bars (gain thresholds, minimum n
   and game days, minimum fire rate) you would pre-register for a rerun.
2. NBA Points specifically: its outcome calibration slope is 3.800, a hard
   kill under any calibration regime, while its close-target slope is
   1.181 and its CLV is the second strongest. Does the outcome-slope
   failure disqualify a model used only to compare an opening price
   against a predicted close? If not, what additional check replaces it?
3. Fire rate: at a 1pp threshold the NBA rules fire 1.0-2.7 times per
   week per family. Is the right response a lower threshold, betting
   both sides of a player's market, taking the signal to the Kalshi RFQ
   pricer instead of recreational books, or accepting low volume because
   CLV per bet is high? Name the venue and rule you would actually run.
4. Phase 2 (outcome fair-value head + winner's-curse residual) was next.
   Given the single-book open, does phase 2 change? In particular, is the
   winner's-curse head now the main event for the NBA families (the open
   being one book's price is exactly where stale-trap risk lives), and
   should the NHL families be excluded from phase 2 entirely?
5. Anything in these results you read differently than we do.
