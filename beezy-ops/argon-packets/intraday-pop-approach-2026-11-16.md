# Argon consult packet: bake out the intraday distribution-pop approach (+ 3 open items)

Date: 2026-11-16. Requested by Luc. Main item: fully spec the intraday form of the
distribution-pop screen (registered RES-11). Three secondary items follow, each
self-contained. Evidence below is everything the rulings need; no repo access assumed.

## The governing principle (Luc, 2026-11-16, verbatim in substance)

Design systems backward from the goal. The goal is a bet worth placing: a price that
pops outside our distribution. Screens and tests are built from that decision outward.
Luc's extension, same morning: closing lines make the pop hunt hard because books have
converged by the close; the closing-line screen's value is showing WHERE anomalies live;
the actual bet trigger is an anomaly in a soft line seen INTRA DAY, while fresh odds and
context are still arriving through the day.

## What we already know (today's evidence)

1. **At the close, there is almost nothing to catch.** RES-08 (consensus-outlier replay
   on the Action Network closing panel, 987,215 player/market/line groups): only 13.9%
   of groups had >= 4 two-sided books at one line; the median within-group implied
   range at the close is 2.7pp against a ~3pp vig offset, so books have converged.
   The closing-board form was killed today under its pre-registered bars.
2. **Intraday, dislocations exist and partly persist.** The AUT-01 funnel (first-sighting
   records, post-Nov 13 regime) shows roughly +5% gross entry dislocation on filled
   intents and a gross dislocation retention of 0.64 to the close on the re-derived
   Nov 1-15 bank. BUT the adverse-selection signature is also measured in the same
   data: all-intent consensus drift -0.03pp vs filled-intent drift -0.89pp, a
   fill-selection diagnostic of -0.86pp. The bets you actually get are the ones that
   were about to move against you.
3. **Our distributions are honest on average, wrong where they disagree most.**
   LAD-05 (NBA milestones vs closing prices, 1.6M rows): production distributions are
   calibrated to ~1pp overall against realized exceedance, but in the gated slice
   (where predicted exceedance clears the price by >= 3pp) realized runs 6-16pp BELOW
   prediction. LAD-04 found the same signature at decision time on Novig ladders.
   Any pop screen must therefore prove its fired slice is not just our worst rows.
4. **Closing prices embed information a frozen pre-game distribution lacks**
   (injuries, lineups, starter confirmations). Intraday this cuts both ways: it is
   exactly why soft early lines exist, and exactly why the largest apparent pops will
   often be news, not error.

## The intraday capture that actually exists today

- **OddsAccum (ParlayAPI) snapshot banking**: NBA props incl. two-sided FanDuel/Hard
  Rock alternate ladders (banking daily since Nov 16), NHL props; snapshots through
  the day, not a continuous tape.
- **AUT-01 funnel records**: first-sighting intents for NBA rebounds, NBA threes,
  NHL SOG under the post-Nov 13 regime; a live shadow window runs Nov 16-30, scored
  Dec 1 under RUL-20261116-autopilot-clv-drift. This window must NOT be altered.
- **PRD-04 shadow tapes + opener cohorts**: running since Nov 16; opener windows
  NBA 22:30-01:30 CT and 09:00-13:00 CT; day-8 CLV read Nov 24, day-30 Dec 16.
  This shadow must NOT be altered either.
- **Distributions**: frozen pre-game production forms. NBA Form A (points, rebounds,
  assists, threes, PRA). NHL trained (SOG, saves, skater goals/assists/points).
- Starting scope the parent proposed and Luc accepted: NBA trio (points/rebounds/
  threes) + NHL SOG and saves, because those are the streams with real first-sighting
  capture. Budget rule: reallocate existing spend only; no new paid sources.

## MAIN ASK: fully bake the RES-11 approach

Specify, at build-ready depth:
1. **Anomaly definition.** A pop = a book's intraday price whose implied probability
   sits at least delta below our frozen distribution's fair for that side. Set the
   delta grid, the minimum quote freshness, whether first sighting only or any
   snapshot, and whether the comparison is against the single book, the softest book,
   or each book separately.
2. **Guards.** What context disqualifies a pop as news rather than error: injury and
   availability reports, lineup/starter confirmation state, line-move velocity in
   the surrounding snapshots, time to tip. Which guards are hard vetoes vs flags.
3. **Judgment metrics and bars.** Parent's proposal to evaluate or replace: judge
   primarily on dislocation RETENTION to the close (the amended AUT-01 frame), with
   settled ROI and the fill-selection diagnostic as co-requirements. Set numeric
   pass/kill bars, per-slice floors, minimum n and game days, and the staging:
   offline replay on banked intraday snapshots first, then a forward shadow, with
   dates/durations for each stage.
4. **Winner's-curse control.** What in the design proves a fired slice is a book
   error rather than our distribution's worst rows (cf. item 3 above)? E.g. require
   the pop to persist across two snapshots, require a second book to corroborate
   the level, cap the delta, or a calibration condition on the fired slice.
5. **Relation to running programs.** Does a validated pop feed PRD-04 officials,
   feed AUT-01, or stand alone as a watch/alert surface? State the boundary so the
   Nov 24 and Dec 1 judgments stay clean.
6. **What would kill it.** Pre-registered kill criteria for the replay stage and
   for the forward shadow.

## SECONDARY ITEM A: AUT-01 criterion 7 needs a bar or a ruling

RUL-20261116-autopilot-clv-drift listed seven live-window criteria; criterion 7
(Moved-Quote Same-Book) was rendered with NO pass-bar value. The merged evaluator
(PR #317) treats it as diagnostic only and Dec 1 scoring proceeds on bars 1-6.
Question: set criterion 7's bar now, or confirm it stays diagnostic-only for the
Nov 16-30 window. (No mid-window runner change either way; this governs scoring.)

## SECONDARY ITEM B: the Dec 15 NBA gate cannot execute as specified (NBA-05)

Forward window Oct 21-Nov 15, 2026 (22 game days, 2,212 priced, never fitted on):
the production gate fired 9 times pooled (points 5, rebounds 4, threes 0). At that
rate the Dec 15 judgment arrives at roughly n=12/9/0-2 per market against the
specified n=75 per market; 75 per market needs ~330-410 game days. The blend itself
is calibrated (beats market log loss slightly; forward-fit c: points +0.005,
rebounds +0.117, threes +0.198); what loses is the gate's joint-disagreement slice.
Historical walk-forward (2022-2025): gated rebounds significantly NEGATIVE at the
median book under both blend forms (Form A -30.0% [-47.5, -16.5], n=106). Your paths
ruling reframed this as a broken gate cadence rather than a data problem.
Question: specify the replacement judgment for Dec 15. Pooled across markets?
Sequential monitoring with stated alpha spending? A time-boxed read with per-market
floors and an explicit insufficient-n verdict? And what happens to rebounds, which
carries the historical contradiction: redesign its gate, keep it frozen, or judge
it on the historical record now?

## SECONDARY ITEM C: scope of the discovery freeze, if it triggers

Your paths ruling's engine kill: RES-09 zero passing candidates (now a fact: 0 of
84 cells) AND RES-01 fails on Nov 24 => model discovery freezes 90 days. Question:
if the freeze triggers, does it cover the distribution-pop direction (RES-10 closing
screen, RES-11 intraday screen)? Those screen prices against EXISTING production
distributions; they build no new models. State the boundary so Nov 24's aftermath
is not improvised.
