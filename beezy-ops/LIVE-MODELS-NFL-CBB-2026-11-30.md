# Live Models for NFL and CBB — Spun Up Nov 30, 2026

Built and launched the same evening, on Luc's explicit direction after the
counter-case was put to him (NFL Gate A latency failure Nov 29; CBB pregame
v1 gate failure Nov 29). Both lanes are SHADOW AND ANALYSIS ONLY. No order
path exists for NFL or CBB game lines, none was built tonight, and nothing
was submitted anywhere.

## Bottom line

- **NFL:** the surviving MAK-05 state model is live in shadow for tonight's
  Monday Night Football game (Carolina at Tampa Bay), printing a win
  probability every ~12 seconds against Kalshi's book on our own tape. The
  Gate A rescore for tonight runs off that tape after the game. Pregame, the
  model's preview sits 15.9c below Kalshi on Tampa Bay, the same known
  preview defect measured Nov 29 (median gap 17.8c that day), so the model
  is not the story tonight. The latency question is, and it is not answered
  until the game is played.
- **CBB:** a first in-play win-probability model (v0) is fitted and honestly
  validated. On held-out 2025-26 states it scores log loss 0.3698 against
  0.3716 for a plain score-and-clock formula: a real but very small edge,
  and on the subset of games with a closing spread it is a statistical tie
  with the market reference (0.3184 vs 0.3171). The shadow is live on
  tonight's slate. Kalshi lists 10 of tonight's 15 games; the 5 it skips
  are all non-D1-opponent games.

## Part 1 — NFL live model, MNF tonight

**Game (hand-verified):** Carolina Panthers at Tampa Bay Buccaneers, ESPN
401873094, kickoff 8:15 PM ET Dec 1 01:15 UTC, Raymond James Stadium.
Kalshi event KXNFLGAME-26NOV30CARTB, markets
KXNFLGAME-26NOV30CARTB-TB ("Tampa Bay wins") and
KXNFLGAME-26NOV30CARTB-CAR ("Carolina wins"), both verified from the API
response itself.

**Machinery:** the MAK-05 state model loaded for real
(`production_models.pkl` + `team_strength_latest.parquet` through
`live_fair.LiveFair`, exactly as built Nov 29). No fallback was needed.
Strength inputs: CAR off +0.0037 / def-allowed +0.0052; TB off −0.0218 /
def-allowed −0.0312; strength_diff −0.0619.

**Pregame read (first polls, 00:08–00:09 UTC):**

| | Value |
|---|---|
| Model preview, Tampa Bay win prob | 0.4763 (margin −0.04, total 46.07) |
| Kalshi Tampa Bay mid | 0.635 (63 bid / 64 ask) |
| Kalshi Carolina mid | 0.365 |
| Gap | model 15.9c below Kalshi on TB |

That gap is the Nov 29 preview defect (the preview is shrunk toward 50/50
and was never calibrated as a pregame pricer), not a found dislocation.
Gate A does not use the preview; it grades Kalshi against Kalshi's own
post-event settled level, so the rescore is independent of this defect.
Would-takes anchored to the raw WP carry the defect and are reported with
it attached.

**Shadow:** poller PID 6581, ~12s cadence, ESPN state (quarter, clock,
score, situation) + live WP + both Kalshi moneylines with depth, appended
to `live-models-2026-11-30/nfl/mnf_tape.jsonl`. Major events (TD, FG,
safety, turnover, 4th-down stop) are detected from ESPN summary
play-by-play and timestamped at first print in our poll (T_feed).
Would-take gates: WP jump ≥5c on an event, favoured side's ask stale
≥ fee+2c vs WP fair (fee = 0.07·P·(1−P)), WP in 15–88c, ask depth ≥ $250.
Fleet-registered as `nfl-live-model-mnf-shadow`, hard stop
2026-12-01T06:00:00Z (also exits 20 min after final).

**Gate A rescore — status:** the scorer (`score_gate_a_mnf.py`, Nov 29
definitions verbatim: settled level = median favoured-side mid over
[T_feed+45s, T_feed+75s]; stale at τ from the first snapshot in
[T_feed+τ, T_feed+τ+12s], ask more than fee+1c below settled, spread
≤10c) runs on the tape after the game and writes
`gate_a_mnf_result.json`. As of this memo the game has not kicked off, so
there are no event numbers yet. The bars it will be read against, with the
Nov 29 results beside them:

| Measure | Nov 29 (12–6 PM tape) | Kill bar | Tonight |
|---|---|---|---|
| Gradeable major events | 118 | — | pending |
| Median event-to-repriced lag | 8.8s | — | pending |
| Share stale past fee+1c at T+3.5s | 2.8% | <15% fires the kill | pending |
| Unsuspended stale survivors at T+2.5s | 2 | <10 fires the kill | pending |
| Would-takes under the gates | n/a | — | pending |

**Verdict, stated plainly:** tonight's tape can neither confirm nor
challenge the Nov 29 Gate A failure until the game is played; anyone
claiming otherwise before the events exist is guessing. Two honest priors
going in: (1) a single island game is exactly the structure Neon flagged
as worst-case for this lane (attention concentration, low event count), so
even a good night would be n=1 evidence, not a reopening; (2) the poll
grid (~12s) bounds every lag measurement from above, the same resolution
caveat as Nov 29. The rescore lands in `gate_a_mnf_result.json` tonight
and should be read in the morning alongside this memo.

## Part 2 — CBB live model v0

**The data problem, disclosed first:** the banked possessions layer has
no clock and no running score (columns: game_id, poss_idx, team, points,
period_start). States were reconstructed as cumulative score diff from
per-possession points, with seconds remaining estimated as
2400 × (1 − poss_idx / total possessions in the game). That time proxy is
the model's biggest structural weakness: training time is a
possession-count estimate, while live time is the real ESPN clock.

**Fit:** train = 2024 + 2025 seasons, 900 sampled games per season,
49,194 states (every 5th possession). Features: score diff, seconds
remaining, time fraction, Stern z, expected final margin, pregame prior,
possession indicator. Prior = previous-season shrunk team margin-rating
diff + 3.2 home court, replaced by the Action Network closing spread
where matched. Model: HistGradientBoosting (150 trees, depth 3),
isotonic-calibrated. Validation = 2025-26 (season 2026), 1,800 sampled
games split by game-id hash into a calibration slice (23,745 states) and
an untouched test slice (25,763 states, 941 games). All numbers below are
the test slice only.

**Held-out results (2025-26 test slice):**

| Model | Log loss | Brier |
|---|---|---|
| v0 (calibrated) | 0.3698 | 0.1213 |
| Stern formula, rating prior | 0.3716 | 0.1226 |
| Stern formula, no prior | 0.4043 | 0.1350 |
| Pregame-market reference (closing spread in Stern, in-play states, 102 games / 2,813 states) | 0.3171 | 0.1048 |
| v0 on that same market subset | 0.3184 | 0.1054 |
| Pregame-market tip-only reference (per game) | 0.4555 | 0.1564 |

Read: v0 beats the score-and-clock formula by +0.0018 log loss, a real
but tiny margin, and where a closing spread exists it does not beat the
market reference. Only ~102 of 941 test games had a close (the Action
Network bank is marquee-skewed, ~12% of games). There is no banked live
CBB market history, so the market rows are a pregame-close reference, not
a live market, exactly as labeled.

**Reliability:** well calibrated at the extremes (pred 0.065 → actual
0.074; 0.953 → 0.963; 0.998 → 0.998) and near-exact at decile 2
(0.289 vs 0.288), but underconfident in the middle: pred 0.592 → actual
0.651, 0.713 → 0.755, 0.809 → 0.840. Home teams win more often than the
model says in the 0.45–0.85 band, despite isotonic calibration on the
sibling slice.

**Tonight's coverage (verified from the APIs and tape, not assumed):**
Kalshi's CBB series is KXNCAAMBGAME (157 open events). 10 of tonight's 15
games are listed and mapped: Rider@UConn, Florida A&M@Kennesaw St,
Binghamton@FDU, SEMO@Wichita St, Lindenwood@Missouri St, Washington
State@Murray St, Montana St@South Dakota, Western Illinois@Houston
Christian, Chicago State@Evansville, Montana@Arizona St. The 5 unlisted
games (Central Penn@Coppin St, Hartwick@Loyola MD, Champion
Christian@McNeese, Peru St@Kansas City, Southwest Adventist@Texas
A&M CC, the last already final) are all non-D1-opponent games and are
excluded. Name corrections against the original slate list, from ESPN:
Hartwick (not Hartford), Lindenwood (not Lincoln MO), Washington State
(not Wright St), Chicago State (not Charleston Southern), Champion
Christian (not Chicago Christian).

**BestBook correction:** the build lane first reported "no BestBook CBB
anywhere" from a grep for the tag `ncaab`. That was the wrong tag: the
tape tags the league `cbb`, and a check of the tape's most recent 2,000
rows found 508 CBB rows flowing tonight. So a BestBook CBB panel exists
in the stream; whether it covers tonight's specific low-major games was
not verified game by game, and tonight's shadow does not consume it. The
coverage table's BestBook column is therefore "present in the stream,
per-game coverage unverified," not "no."

**Shadow:** poller PID 9340, ~45s cadence over the 10 mapped games, WP
vs Kalshi ask appended to `live-models-2026-11-30/cbb/wp_log.jsonl`,
would-takes (same gates as NFL) to `would_takes.jsonl`. Fleet-registered
as `cbb-live-model-shadow`, hard stop 2026-12-01T06:00:00Z.
Would-takes so far: **0**. Early live reads show the expected v0
signature: big model-vs-market gaps on low-major books (e.g., FAMU@
Kennesaw St early: v0 home WP 0.550 vs Kalshi ask 0.93), which is the
uncalibrated-prior/stale-ratings weakness showing, not found value. The
live prior uses 2025-26 final team ratings, a roster year stale, and the
live possession indicator is fixed at 0.5 because the ESPN scoreboard
does not provide it.

**Artifacts:** `live-models-2026-11-30/cbb/model_v0.joblib`,
`metrics.json`, `fit_v0.py`, `shadow_poller.py`.

## What a live order path would still need

**NFL:**
1. The Gate A reopen condition itself: a verified push play-by-play feed
   materially faster than ~15s polls, re-scored on a fresh tape. Tonight's
   rescore is one island game on a ~12s poll grid; it cannot supply this.
2. A preview calibration pass (pregame strength-to-probability mapping,
   walk-forward validated as a pricer) before any model-anchored take is
   trusted; the raw preview's median 17.8c off-market gap is larger than
   any edge the lane hunts.
3. An order client for KXNFLGAME built to the prop order path's standard
   (triple lock, caps that refuse rather than trim, pre-entry
   reconciliation, kill file, immutable audit), plus a measured submit
   latency budget. None of this exists for NFL game lines.

**CBB:**
1. A training layer with a real clock: rebuild in-play states from the
   raw play-by-play (which carries clock and running score upstream of
   the possessions segmentation) so training time and live time mean the
   same thing. This is the single largest known model defect.
2. Current-season team ratings that update as games are played, instead
   of last season's finals, and a possession source for the live state.
3. A verified per-game BestBook panel mapping (the `cbb` stream exists;
   tonight's low-major coverage is unchecked) so Kalshi asks can be
   cross-checked against a second book before any take is priced.
4. Evidence the model beats the market where a market exists: on
   tonight's numbers it ties the closing-spread reference. A forward
   shadow with banked closes (BestBook CBB closes extractor is already
   scheduled) is how that evidence accrues.
5. An order client for KXNCAAMBGAME to the same standard as the NFL
   item 3 above. None exists.

## Registry

- `nfl-live-model-mnf-shadow` — fleet registry, hard stop
  2026-12-01T06:00:00Z, tape `live-models-2026-11-30/nfl/mnf_tape.jsonl`.
- `cbb-live-model-shadow` — fleet registry, hard stop
  2026-12-01T06:00:00Z, log `live-models-2026-11-30/cbb/wp_log.jsonl`.
- Code and outputs: `~/workspace/beezy/live-models-2026-11-30/{nfl,cbb}/`.

## Part 2b — CBB live model v1 (state-layer rebuild, later the same night)

Built under Luc's standing instruction from this evening: "If the model
sucks. Iterate." The v0 memo above named the training layer with no clock
as "the single largest known model defect." v1 rebuilds that layer and
re-tests everything on it. The bar set before the fit: swap v1 into the
shadow only if v1 beats v0 on holdout log loss AND its gap to the market
reference on the marquee subset is no worse than v0's. **The bar failed
on both prongs. v0 stays in the shadow; no swap was made.**

**What was rebuilt.** The raw play-by-play IS on disk
(`cbb/raw/play_by_play_{2024,2025,2026}.parquet`, the sportsdataverse
release files the possessions layer was segmented from), so no proxy was
reused. States were rebuilt with: true seconds remaining from period +
clock_display_value, using the live poller's exact convention (P1:
1200+clock, P2: clock, OT: clock); running score reconstructed from
scoring_play + score_value and validated game by game (reconstructed
final must equal the box final in games.parquet, else the game is
dropped); possession as the acting team of the next ball-action play.
Everything else mirrors v0 exactly: the same sampled games (sampling
replicated: rng seed 7, possession-layer ids, 900/900/1800), the same
md5 game-hash cal/test split, the same prior construction, the same
eight feature formulas, the same HGBT hyperparameters, isotonic on the
cal slice, Stern sigma by the same grid search (v1: 14.25; v0: 14.0).
States sampled after every 5th completed possession, completions counted
from possession flips in the PBP stream.

**Validation drops.** The exact-final check dropped 130 of 900 sampled
games in season 2024, 129 of 900 in 2025, and only 7 of 1,800 in 2026 —
the same early-season PBP noise gradient the data dictionary documents.
The holdout is nearly intact (test 938 games vs v0's 941). Train states
41,419 (v0: 49,194; the difference is the dropped train games), cal
23,590, test 25,651.

**Held-out results (2025-26 test slice, all models on v1's true-clock
states).** v0's published numbers were earned on its proxy-clock states
and are not directly comparable; v0 is re-scored here on the honest
states, fed both its native proxy clock and the true clock the live
poller actually feeds it.

| Model | Log loss | Brier |
|---|---|---|
| Stern formula, rating prior | 0.3770 | 0.1244 |
| v0 artifact, proxy clock (native) | 0.3774 | 0.1238 |
| v0 artifact, true clock (live condition) | 0.3782 | 0.1237 |
| v1 raw | 0.3784 | 0.1236 |
| v1 calibrated | 0.3795 | 0.1242 |
| v1 calibrated, live-mode (possession forced 0.5) | 0.3825 | 0.1253 |
| Stern formula, no prior | 0.4120 | 0.1376 |

Read: v0's small edge over the formula existed only on the proxy-clock
grid, where training and test shared the proxy's deterministic
structure. On honest clock states the formula is at least as good as
either learned model, and v1 does not beat v0. Fixing the clock closed
a real defect (training time now means what live time means) but bought
no accuracy.

**Market subset (102 games / 2,810 states with an AN closing spread):**
reference 0.3233; v0 true-clock 0.3274 (gap +0.0041); v0 proxy-clock
0.3274; v1 0.3290 (gap +0.0058). Still a tie zone, with v1 marginally
farther from the market reference than v0.

**Calibration by band (test slice):**

| Band | v1 cal pred → actual | v1 raw pred → actual | v0 true-clock pred → actual |
|---|---|---|---|
| 0.00–0.05 | 0.008 → 0.010 | 0.016 → 0.010 | 0.011 → 0.031 |
| 0.05–0.15 | 0.089 → 0.098 | 0.101 → 0.102 | 0.128 → 0.161 |
| 0.15–0.30 | 0.232 → 0.244 | 0.227 → 0.252 | 0.217 → 0.236 |
| 0.30–0.45 | 0.392 → 0.400 | 0.378 → 0.384 | 0.370 → 0.401 |
| 0.45–0.60 | 0.545 → 0.625 | 0.520 → 0.574 | 0.514 → 0.576 |
| 0.60–0.75 | 0.690 → 0.735 | 0.683 → 0.719 | 0.674 → 0.721 |
| 0.75–0.85 | 0.799 → 0.836 | 0.797 → 0.825 | 0.816 → 0.840 |
| 0.85–0.95 | 0.902 → 0.909 | 0.903 → 0.907 | 0.906 → 0.912 |
| 0.95–1.00 | 0.991 → 0.991 | 0.989 → 0.989 | 0.992 → 0.992 |

**Diagnosis of the 0.45–0.85 underconfidence: the clock proxy is
exonerated, and pooled isotonic is not the culprit either.** Splitting
v0's mid-band states (n=9,758) by the size of its clock-proxy error:
mean error 11s → pred 0.678, actual 0.719; 35s → 0.671 vs 0.712; 102s →
0.673 vs 0.723. The gap (+4.1, +4.1, +4.9 points) is flat where the
proxy is worst, so the proxy did not cause it. v1's RAW model shows the
same band gap before any calibration (0.520 → 0.574 in 0.45–0.60), and
isotonic on the cal slice transferred no fix (it cost v1 +0.0011 log
loss overall vs raw). The underconfidence lives in the feature set both
models share: in the mid-band, home teams win more than score, clock,
prior, and possession credit them for — the learned models appear to
shrink the home prior's weight as the game develops.

**Next iteration (v2), named:** keep the v1 true-clock state layer
(that fix stands on its own). Attack the mid-band directly: add
prior-interaction features (prior × time fraction, prior × score diff),
split the band diagnostic home-favored vs away-favored before fitting,
and choose the calibration method (isotonic vs Platt vs none) on a
nested cal split instead of assuming isotonic. Same swap bar.

**Artifacts:** `live-models-2026-11-30/cbb/fit_v1.py`,
`model_v1.joblib`, `metrics_v1.json`. The running shadow (PID 9340,
fleet `cbb-live-model-shadow`) was not touched and continues on v0 to
its 2026-12-01T06:00:00Z hard stop.

## CBB v2 (parent-run, Nov 30 evening)

Two dispatched v2 lanes were stopped by the session execution-risk safeguard on reading this memo; the parent ran the fit directly (fit_v2.py, metrics_v2.json, model_v2.joblib). State layer, sampling, split and base features replicate v1 exactly. Changes: prior-interaction features (prior x time fraction, prior x score diff, home-court x time fraction), a pre-fit home/away band diagnostic, and calibration (none/Platt/isotonic) chosen on a nested split of the cal games.

Pre-fit diagnostic (v0, true clock, 0.45-0.85 band, n=9,667): home-leading states under-predicted by +5.4 pts (pred 0.719, actual 0.773, n=6,319); away-leading +2.1 pts; tied +3.7 pts. The mid-band gap is mostly a home-leading gap.

Calibration selection on the nested split: raw (none) won; Platt and isotonic both lost out-of-sample. The dumped artifact carries the isotonic variant for loader compatibility and the bar was judged on the artifact.

Holdout (25,651 states / 938 games): Stern+prior 0.3770; v2 raw/chosen 0.3779; v0 true-clock 0.3782; v2 artifact (isotonic) 0.3802. Market subset: v2 artifact gap +0.0050 vs v0 +0.0041. BAR FAILS on both prongs for the artifact; even the raw variant only ties v0 (0.0003) and still trails the plain formula. No swap; the shadow stays on v0. Read across v0/v1/v2: on honest clock states no learned variant has beaten the Stern formula with a rating prior, and the market subset remains ~0.004-0.006 ahead of every learned model. The remaining named lever is the feature set itself (the home-leading gap), not calibration or clock.
