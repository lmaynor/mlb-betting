# Funnel Autopsy — Nov 30, 2026 slate (games of Dec 1, 00:00Z–03:45Z)

Read-only decomposition of every trading lane's zero, from banked audit data only.
Categories: **(a)** evaluated and rejected on price · **(b)** never actually measured
(aborts, downtime, coverage gaps) · **(c)** killed by gate conjunction or a circular fair.
Every count names its source file. Where a funnel stage was not logged, it says so.

Headline: across 2,416 lane evaluation passes and 64 in-play fair evaluations, only
**76 passes (about 3%) ever reached a price verdict**. The night's zero is mostly
(b) and (c). Detail by lane below; the screener cross-check is in §6; the verdict is §7.

---

## 1. OPS-25 game-line canary (NBA moneylines, armed live)

Source: `live-sniper-signals/nba/game_line_canary/canary_audit.jsonl`
(338 rows: 2 reconcile + 336 evaluation passes, 2026-12-01T00:09:46Z → 03:10:08Z). Candidates: **0**.

| Outcome | Count | Class |
|---|---|---|
| NO_EDGE | 12 | (a) |
| ABORT_PANEL_BOOKS | 140 | (b) |
| ABORT_ASK_DRIFT | 104 | (b) |
| ABORT_TIP_WINDOW | 72 | (b) |
| ABORT_FEED_HEARTBEAT | 6 | (b) |
| ABORT_PANEL_HISTORY | 2 | (b) |

- **(a) = 12 passes, but only 2 distinct evaluations.** All 12 NO_EDGE passes are
  NOPSAC, all between 02:50:13Z and 02:54:22Z (the last 10 minutes before the 03:00Z
  tip), and they are the same two panel snapshots repeated 6 times each. The panel
  fair never moved: NOP p_panel 0.5346 vs ask 0.54, SAC p_panel 0.4654 vs ask 0.47.
  Net edge after the exact taker fee (~1.74c at these prices): **NOP −2.28c,
  SAC −2.20c**. Best net edge of the night for this lane: **−2.20c**. That is a
  genuine price rejection, and it is the only one the lane produced.
- **(b) = 324 of 336 passes (96.4%) never reached the price test.**
  - ABORT_ASK_DRIFT (104): in **104 of 104** rows the logged candidate has
    `yes_ask: null` and zero depth — the fastml tape held no touch at all. Despite
    the outcome's name, no drift was measured; the touch was absent. This is the
    tape-gap abort, not a price event.
  - ABORT_PANEL_BOOKS (140): the panel K≥4 two-sided book check failed.
  - ABORT_TIP_WINDOW (72): passes outside the pre-tip window. DENDET and WASCHA
    (2 passes each) tipped at 00:00Z, before the canary's first pass at 00:09:46Z —
    they were never in a window at all.
  - ABORT_FEED_HEARTBEAT (6): all at 01:34–01:36Z, the VM reboot window.
- **Per game, price verdicts reached:** NOPSAC 12; BOSDAL 0 of 32 passes;
  SASMIL 0 of 32; LALHOU 0 of 14; OKCBKN 0 of 14; DENDET 0 of 2; WASCHA 0 of 2.
  For 5 of 7 games the lane cannot say the market was priced right; it never got
  a pass to the stage where price is tested.
- (c): no pass is logged as killed by gate conjunction beyond the sequential
  aborts above; the conjunction effect is implicit — a pass needed panel, tape
  touch, and window simultaneously, and the three coincided only in NOPSAC's
  final 10 pre-tip minutes.

## 2. OPS-26 spreads/totals canary (built locked, dry scans only)

Source: `live-sniper-signals/nba/game_line_canary_st/canary_st_audit.jsonl`
(127 rows: 1 reconcile, 2 coverage snapshots, 124 evaluation passes,
2026-12-01T01:50:15Z → 02:08:05Z — an 18-minute pre-tip scan window). Candidates: **0**.

| Outcome | Count | Class |
|---|---|---|
| ABORT_ASK_DRIFT | 61 | (b) |
| ABORT_PANEL | 34 | (b) |
| ABORT_PANEL_BOOKS | 28 | (b) |
| ABORT_KALSHI_BOOK | 1 | (b) |

- **(a) = 0 in the audit funnel.** No pass reached an edge verdict; the audit has
  no NO_EDGE rows. The lane's `BUILD-REPORT.md` reports an offline panel-vs-REST
  sweep over the same 62 markets with best net edge −0.68c and 0 of 62 clearing
  the +2.5c floor — that is a lane-reported sweep result, not an audit-logged
  funnel stage, and it is the only price evidence this lane produced.
- **(b) = 124 of 124 passes.** ABORT_ASK_DRIFT: in **61 of 61** rows the logged
  candidate again has `yes_ask: null` — the v2 Kalshi books tape carried no
  NOPSAC spread/total touch rows during the scan. The remaining 63 passes died
  on panel or book availability.
- **Scope:** the 124 passes cover 62 distinct tickers (33 spreads + 29 totals),
  all NOPSAC. The night's NBA slate listed 7 games × 62 spread/total markets =
  **434 markets** (per the coverage snapshots in the same audit file). Evaluated
  share: **62 of 434 = 14.3%**. The other six games' 372 spread/total markets
  were never in scope; the lane shipped after they had tipped.

## 3. In-play executor (learned WP fair, shadow until 03:12Z, then armed on NOPSAC)

Sources: `live-sniper-signals/nba/executor/learned_fair_audit.jsonl` (64 rows),
`nba_exec_state.json`, `nba_exec_summary.json`. Note: `nba_exec_signals.jsonl`
**does not exist**; the executor's signal layer is not separately logged.

Fair decisions (64 rows): QUOTE 5 · SUPPRESS/STATE_INCOMPLETE 35 ·
SUPPRESS/CONCORDANCE_FAIL 10 · SUPPRESS/DIVERGENCE_BREAKER 6 ·
SUPPRESS/UNTRADEABLE_NO_ANCHOR 6 · SUPPRESS/COOLDOWN 2.

- **Big-jump plays:** 23 audit rows carry `dwp_c`, and all 23 have |ΔWP| ≥ 5c —
  the audit only logs plays at or above the jump threshold (plus suppressions
  without a logged ΔWP). The audit logs **no period or clock field**, so the
  Q3/Q4 subset of these plays is **not logged** and cannot be counted from
  banked data.
- **What the gate stack did to the 23 big jumps:** QUOTE **5** ·
  CONCORDANCE_FAIL **10** · DIVERGENCE_BREAKER **6** · COOLDOWN **2**.
  The binding killer was the **Stern concordance co-gate: 10 of 18 suppressions
  (43% of all big jumps)**. Its pattern is consistent: learned jumps of 5–10c
  where Stern moved only 0.5–2.7c (e.g. ΔWP +7.14c vs ΔStern +1.26c at 03:01:00Z),
  plus one sign disagreement (ΔWP +6.36c vs ΔStern −8.68c). The divergence
  breaker killed 6 more, several on restart-burst rows where |ΔWP − ΔStern|
  exceeded 10c. Class: **(c)** — the learned fair's jumps were overridden by
  agreement gates against the simpler model, per the RUL-20261130 canary
  adjustments; whether those kills were correct is not measurable from the logs.
- **Burst caveat:** 21 of the 23 big-jump rows sit in a single 9-second burst,
  02:43:55Z–02:44:03Z, immediately after the shadow's post-reboot restart at
  02:42:01Z — the adapter re-evaluating accumulated state across four games at
  once, not live-cadence detection. Only 3 big-jump rows occur outside the
  burst (02:54:34Z, 03:00:34Z, 03:01:00Z), all CONCORDANCE_FAIL.
- **Downstream of the fair: nothing, and it is not logged.** The 5 QUOTE rows
  produced **zero** executor signals: `nba_exec_state.json` counters show
  signals 0, taken 0, fills 0, and `skips: {}` — no skip reasons recorded. The
  stage between a fair QUOTE and an executor signal has no banked trace, so
  which of depth / band / stale-gap / EVENT-play-type stopped those 5 is
  **not logged**.
- **Coverage window (b):** audit rows span 01:21:47Z → 03:10:38Z, but the
  01:21–01:34Z rows are pre-adapter UNTRADEABLE_NO_ANCHOR suppressions, and
  there is a **69-minute hole, 01:34:23Z → 02:43:49Z** (VM reboot at 01:32Z
  plus the adapter build). Genuine learned-fair coverage is **02:43:49Z →
  03:10:38Z**, on 4 games (gids …063, …064, …065, …066). NOPSAC (gid
  401910067) has **zero** shadow audit rows; its live coverage began only when
  the armed instance started at 03:12:10Z.

## 4. Props taker desk / verification layer (NBA rebounds, paper slate 1)

Source: `live-sniper-signals/nba/props_taker_desk/verification_audit.jsonl`
(1,765 evaluations, 2026-11-30T15:34:40Z → 23:59:12Z, all date 2026-11-30).

| Outcome | Count | Class |
|---|---|---|
| VERIFIED (fires) | 23 | — |
| EXCLUDED_OVER_BAND | 940 | (c) |
| ABORT_PANEL_BOOKS | 363 | (b) |
| ABORT_TIP_WINDOW | 187 | (b) |
| ABORT_MODEL_PANEL_DEVIATION | 74 | (c) |
| ABORT_CONSENSUS_FLOOR | 33 | (a) |
| ABORT_PANEL_DISPERSION | 30 | (b) |
| EXCLUDED_UNDER_BAND | 28 | (c) |
| ABORT_DEPTH | 27 | (b) |
| ABORT_PANEL_HISTORY | 26 | (b) |
| ABORT_EV_FLOOR | 17 | (a) |
| ABORT_MARKET_STATUS | 9 | (b) |
| ABORT_STEAM | 4 | (b) |
| ABORT_ASK_DRIFT | 3 | (b) |
| ABORT_SPREAD | 1 | (b) |

- **(a) = 50** (EV floor 17 + consensus floor 33): fully evaluated, rejected on
  price. **(b) = 650**: panel books, tip window, dispersion, depth, history,
  market status, steam, drift, spread — measurement never completed.
  **(c) = 1,042 (59% of the funnel)**: the band hard-excludes (968) removed
  every Over below p_blend 0.48 by design (the RUL-20261130 option-(b) fix for
  the mid-band Over bias), and the model-panel deviation abort (74) killed
  every evaluation where |p_model − p_panel| > 12c — i.e., the largest
  disagreements with consensus were excluded by construction, before price.
- The 23 VERIFIED fires (BOSDAL 14, DENDET 6, LALHOU 2, OKCBKN 1) are the
  night's only verified candidates in any lane — paper annotations on a desk
  that was never armed.
- **Downtime / lost coverage:** `fleet/fleet_log.jsonl` records
  `nba-props-taker-desk` status **DOWN in 210 of 210 checks**,
  2026-11-30T04:22:05Z → 2026-12-01T03:39:34Z, `proof_age_s: null` throughout —
  the desk's health proof never verified once on slate day, even while its
  verification layer was writing audit rows. The verification audit itself
  stops at **23:59:12Z**, 48 seconds before the first tip; no verification rows
  exist for the final pre-tip minutes of the early games.

## 5. NHL props canary (shadow, never armed)

Source: `live-sniper-signals/nhl/props_canary/verification_audit.jsonl`
(191 evaluations, 2026-12-01T00:17:19Z → 01:31:36Z). Candidates: **0**
(`candidates.json`, updated 02:44:39Z, confirms an empty candidate list).

| Outcome | Count | Class |
|---|---|---|
| ABORT_PANEL_BOOKS | 106 | (b) |
| EXCLUDED_ASK_BAND | 60 | (c) |
| ABORT_EV_FLOOR | 14 | (a) |
| ABORT_PANEL_DISPERSION | 11 | (b) |

- **All 191 evaluations are the goals family.** Saves and SOG produced **zero
  audit rows**: saves had no paired two-sided panel all night and Kalshi lists
  no NHL SOG series, so those families were never measured at all — there is
  nothing in the bank to decompose.
- (b) detail: 82 of 191 rows had exactly 2 panel books against the K≥4 gate.
  (a) = 14 genuine EV-floor rejections. (c) = 60 ask-band exclusions.
- Coverage: MTLUTA 188 evals, PHITOR 3; the audit ends 01:31:36Z while games
  ran later; `candidates.json` lists all 5 slate games as past window by
  02:44Z.

## 6. Screener cross-check — did staleness exist tonight while lanes reported zero?

Source: `kalshi-staleness/episodes_nba_pregame_2026-11-30.jsonl` and
`kalshi-staleness/episodes_nba_live_2026-12-01.jsonl`. An episode is the
screener's record of a Kalshi price lagging its panel. "Strict" below means
the episode's own logged fields satisfy gap_devig_open_c ≥ 3c **and**
gap_devig_open_c > fee + 1c.

- **Pregame, this slate:** **19,907 episodes** (19,805 live-origin + 95 replay)
  with opens 2026-11-30T03:39:27Z → 23:51:56Z, covering all 7 games
  (DENDET 3,919; LALHOU 3,117; OKCBKN 2,875; WASCHA 2,582; SASMIL 2,461;
  BOSDAL 3,144; NOPSAC 1,794; 15 unattributed). Game lines only
  (moneyline/spread/total): **6,200 episodes**. Meeting the strict devig bar:
  **362 episodes overall, 319 on game lines**. All 19,907 episodes lasted
  ≥ 3.0s. So yes — on this slate's pregame surface, Kalshi lagged the panel by
  tradeable-looking margins hundreds of times. **But every one of those
  episodes opened before 23:51:56Z** — during hours when OPS-25 was not yet
  built/armed (first pass 00:09:46Z) and OPS-26 did not exist. The pregame
  bank contains **zero episodes opening inside the lanes' operating window**
  (no `episodes_nba_pregame_2026-12-01.jsonl` exists), and 6 of 7 games had
  tipped by 00:30Z. The dislocations and the lanes were never awake at the
  same time.
- **In-play:** **317 episodes**, all opening in a 3-minute burst,
  **03:29:25Z → 03:32:23Z** — immediately after the 03:23:11Z boot recorded in
  `fleet/fleet_log.jsonl`, the signature of a screener restart catching up,
  so the burst's timing should be read with that caveat. Games: NOPSAC 225,
  BOSDAL 92. Markets: totals 179, spreads 133, moneylines 5. Median duration
  20.09s; **143 of 317 meet the strict devig bar** (max devig gap 91.64c).
  These are real banked records of Kalshi lagging the panel in-play, on
  spreads and totals — a surface no live lane was evaluating at 03:29Z (the
  armed executor trades moneylines only). The 5 moneyline episodes all fail
  the strict bar (devig gaps −1.13c to +1.70c).
- Plainly: **episodes existed tonight while every lane reported zero
  candidates — 19,907 pregame episodes for this slate (319 strict on game
  lines) and 317 in-play episodes (143 strict)**. The lanes' zeros and the
  screener's episodes do not contradict each other; they barely overlapped
  in time or surface. Episode counts are not candidate counts — the screener
  logs every strike and side at a ≥3c raw lag, while the lanes demand a
  +2.5c net edge against a verified touch — but the strict subsets (319 +
  143) clear a devigged, fee-aware bar on the screener's own logged fields.

## 7. Verdict

Tonight's zero was not primarily a market verdict. Of 2,416 lane evaluation
passes, only **76 (3.1%) reached a price decision at all — (a)**: OPS-25's 12
NO_EDGE passes (2 distinct evaluations, best net edge −2.20c), the props
desk's 50 price-floor aborts, and the NHL canary's 14 EV-floor aborts; on
those 76, the market genuinely sat at or inside the fee, and OPS-26 adds only
a lane-reported offline sweep (−0.68c best) with zero audit-logged price
verdicts. **(b) Never measured is the largest bucket: 1,215 passes** (OPS-25
324, OPS-26 124, props 650, NHL 117) died on absent tape touches logged as
"drift" (165 of 165 drift aborts across both canaries had no ask in the
tape at all), thin panels, closed windows, and a reboot — plus whole
surfaces that were never in scope (372 of 434 spread/total markets, NHL
saves and SOG, the props desk's unverifiable health proof across 210 of 210
fleet checks) and a 69-minute hole in the in-play shadow's coverage.
**(c) Gate conjunction killed most of what survived measurement: 1,102
passes** (props band/deviation gates 1,042, NHL ask band 60) and, in-play,
16 of the learned model's 23 logged ≥5c jumps died on the Stern concordance
gate and divergence breaker, the remaining 5 QUOTEs produced no signal for
reasons that are not logged. Against all of this, the screener banked
19,907 pregame staleness episodes for this slate (319 strict on game lines,
all before the lanes existed) and 317 in-play episodes at 03:29Z (143
strict, on surfaces no live lane covered). "The market was priced right" is
supported only for the 76 verdicts actually reached; as a claim about the
whole slate, the banked data does not support it — the dominant failure was
that measurement, gates, and timing kept the lanes from ever testing the
prices the screener saw.
