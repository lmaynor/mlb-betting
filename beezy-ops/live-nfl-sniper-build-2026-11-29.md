# Live NFL Sniper v1 — Build Report and Gate A Verdict (MAK-05)

**Date:** November 29, 2026
**Lane:** MAK-05 live-nfl-sniper. Branch `feat/live-nfl-sniper` (worktree `~/workspace/mlb-betting-live-sniper`, off a02a536), local only, unmerged.
**Mode:** PAPER ONLY throughout. No orders, no account actions, nothing live. The Kalshi quoter host, the recorder, the forward captures, and the MAK-01 ladder were not touched.

## Bottom line

**Gate A failed. The lane stops here, per RUL-20261129-live-nfl-sniper-design.**

On today's recorded 12:00–18:00 CT tape, Kalshi had already repriced by the time our event feed printed the play in almost every case. Only **2 of 118 gradeable major events** were still stale past the taker fee plus 1c at T_feed+2.5s, and only **2.8%** were still stale at T_feed+3.5s. Two of Neon's four kills fire: the latency wall (a) and the volume floor (c). Per the ruling, no detector, no window-gated poller, and no Dec 6/13 shadow machinery were built. The state model, the injury module, and the scorers are kept: they are reusable fundamental machinery, and the state model is the live-fair engine any future event-driven lane would need.

Two further findings matter beyond the verdict:

1. **The pregame preview is badly calibrated against liquid prices** (Section 4). It disagrees with Kalshi's pregame price by a median of 17.8c across today's games, and by more than 10c on every priced game, while Kalshi and DraftKings agree with each other within about 1c. BAL@HOU's headline 21.9c gap is the median case, not an outlier. Any paper result that trades the preview against pregame prices (the signal lane's VALUE class) carries this defect.
2. **The injury "stale survivors" on the tape dissolve under inspection** (Section 5). They are ESPN summary-refresh artifacts clustered around scoring plays, not injury repricings. No credible injury exception was found to bring back to Luc; the defense-only injury rule stands untested rather than contradicted.

**Latency honesty, stated once here and applicable everywhere below:** every number in this memo is a paper read against recorded quotes. Our order-submit path is unproven at live speed (the known submit age on the quoter is ~1.7s, and this lane never submitted anything). Paper results are an upper bound on what live execution would capture; the Gate A verdict is, if anything, generous to the lane, because it grades staleness at our feed's print time rather than at order-arrival time.

---

## 1. The state model (the fair-price engine)

Built bottom-up per the ratified doctrine: no market odds as features or targets anywhere inside the model. Code: `nfl/live_sniper/state_model.py`, `team_strength.py`, fit artifacts in `nfl/live_sniper/artifacts/` (`production_models.pkl`, `team_strength_latest.parquet`).

- **Team strength** from banked nflverse play-by-play: rolling offensive/defensive EPA per play with a 0.85-per-game decay, a 6-game shrinkage prior, and 0.6 season carry. `strength_diff = (off_h − defa_a) − (off_a − defa_h)`.
- **Win probability**: logistic model on score differential, time structure (seconds fraction, log-seconds, score-diff × time interaction), with an extended variant adding possession, down, yards-to-go, field position value, and timeout differential.
- **Margin and total**: regression means with residual standard deviations bucketed by time remaining, giving full distributions for spread and total fairs, not just point estimates.

### Walk-forward validation (fit on prior seasons only, scored on the held-out season)

| Fold | Core WP log loss | Climatology | nflverse shipped home_wp (reference) | Extended WP | Margin RMSE (80% coverage) | Total RMSE (80% coverage) |
|---|---|---|---|---|---|---|
| 2024 | 0.4681 | 0.6913 | 0.4692 | 0.4634 | 9.84 (0.800) | 9.57 (0.831) |
| 2025 | 0.5355 | — | 0.5000 | 0.5292 | — | — |

Full detail: `nfl/live_sniper/validation_2026-11-29.json`.

Reading it honestly:

- The 2024 fold is respectable: the core model ties nflverse's own shipped win-probability model (0.4681 vs 0.4692), the extended model is a touch better (0.4634), and the margin/total intervals are close to their nominal coverage.
- The 2025 fold is clearly worse than the reference (0.5355 vs 0.5000; extended 0.5292). Reliability by decile wobbles ±5–11 points in the mid deciles (e.g. predicted 0.307 vs empirical 0.421 in one bin; 0.666 vs 0.565 in another).
- **Honest accuracy limit:** in mid-game states the fair can be off by several cents. That error band is larger than the fee+1c staleness threshold the sniper hunts for, which is one more reason continuous model-disagreement firing was never on the table: only event-anchored staleness, graded against the market's own post-event level, separates signal from model error. Gate A's design already reflects this — it measures Kalshi against Kalshi's own settled level, not against our fair — so the verdict does not depend on the model's accuracy.

### The preview shape (Luc's design clarification)

The live fair is built exactly as specified: a fundamental pregame **preview**, edited by game state into the live fair.

- The preview is our own EPA-strength fair at the kickoff state. The market open is never a model input; it appears in this memo only as an outside witness (Section 4).
- Live state (score, clock, and in the extended model down/distance, field position, possession, timeouts) edits the preview play by play into live fairs for moneyline, spread, and total (`live_fair.py`: `Preview`, `LiveFair.live_fair()`, `decompose()`).
- **How close the original fit already was:** the state model's strength term already decays with seconds remaining (scaled by sec/3600), so the model's kickoff-state output *is* a preview in structure. What was added to match Luc's shape exactly: the explicit `Preview` object (strength components + provenance + a logged edit history), the injury edits applied to the preview rather than to the live state (Section 5), and `decompose()` so every live fair can be audited as preview + state edit.

### Decomposition samples (preview → state edit → live fair)

BAL@HOU, the worked game. Committed preview (injury-adjusted, Section 5): HOU win probability **0.506**, margin +0.9, total 46.0. Raw preview before the injury edit: 0.534 / +1.7 / 46.5. The samples below run off the raw preview so the arithmetic is traceable to the strength components (off_h +0.026, defa_h −0.037, off_a −0.022, defa_a +0.018):

| Moment | Preview WP (HOU) | State edit | Live WP | Preview margin | Live margin | Preview total | Live total |
|---|---|---|---|---|---|---|---|
| Q2 2:00, HOU up 3 (10–7) | 0.534 | +9.4 pp | 0.629 | +1.7 | +3.9 | 46.5 | 43.4 |
| Q4 5:00, BAL up 7 (23–16) | 0.534 | −37.9 pp | 0.155 | +1.7 | −6.1 | 46.5 | 44.8 |
| OT 8:00, tied 23–23 | 0.534 | −2.6 pp | 0.508 | +1.7 | +0.4 | 46.5 | 55.0 |

Slate samples from live scoreboard states (injury-adjusted previews):

| Moment | Preview WP (home) | State edit | Live WP | Preview margin | Live margin |
|---|---|---|---|---|---|
| ATL@MIN, end Q1, MIN up 14–0 | 0.457 | +32.8 pp | 0.785 | −0.6 | +13.3 |
| TEN@JAX, Q1 4:45, TEN up 7–0 | 0.471 | −14.2 pp | 0.329 | −0.2 | −7.1 |
| SEA@SF, Q3 1:00, SEA up 17–3 | 0.673 (SF) | −60.1 pp | 0.072 | +6.1 | −11.4 |

The mechanism does what it is supposed to do: the preview contributes the team-strength prior, the state edit does the heavy lifting as the game develops, and late in games the preview's influence is small by construction.

---

## 2. Gate A scoring on today's tape

Scorer: `nfl/live_sniper/gate_a.py`. Full output: `nfl/live_sniper/artifacts/gate_a_full_2026-11-29.json`.

**Tape:** the measurement lane's recordings in `~/workspace/beezy/live-odds-measurement/` (303,169 Kalshi snapshots, 13,224 book snapshots, 412 ESPN event rows across 10 games / ~470 markets). Window: 2026-11-29 18:00 UTC to 2026-11-30 00:00 UTC (12:00–18:00 CT), per the ruling.

**Definitions** (the ruling's, implemented as written): T_feed is our ESPN feed's print time. A major event is a Touchdown/Safety scoring play or a turnover candidate. The post-event settled level is the median Kalshi moneyline mid over [T_feed+45s, T_feed+75s]. An event is *stale at τ* if, at the first snapshot in [T_feed+τ, T_feed+τ+12s], the favoured side's executable ask still sits more than fee(ask)+1c below the settled level, the market is active, and the quoted spread is ≤10c. Fee = 0.07·P·(1−P).

**Data cleaning that matters:** the measurement poller keeps its event-diff state in memory, and the dev VM rebooted three times today; each restart re-emitted already-printed plays in a burst (one burst: 45 events in ~1.2 seconds). 129 of 413 raw event rows are such duplicates and are dropped by payload identity (code + kind + scoring type + text/blob), keeping the first print. Raw and deduped counts are both reported; the verdict is identical either way (pre-dedupe run: 135 gradeable, same 2 survivors, same two kills).

**Tape gaps (all disclosed, none at a slate boundary):** 10:46–11:57 AM CT (pregame only; kickoffs were 12:00 PM CT, so no in-play data lost); ~12:32–12:33 PM CT; ~2:33–2:35 PM CT; ~4:44–4:45 PM CT (the three VM reboots; supervisors relaunched within ~2 minutes each time). The poller also logged intermittent Kalshi 429 rate-limit errors, which may thin individual cycles. LV@CLE was an 7:20 PM CT kickoff and contributes no in-window events.

### Results

| Measure | Value | Kill threshold | Verdict |
|---|---|---|---|
| Major events seen (deduped) | 119 (118 gradeable, 1 ungradeable) | — | — |
| Median event-print-to-repriced lag | 8.8s (p25 3.6s, p75 21.6s, p90 25.2s) | (a) median < 3.0s | not this prong |
| Share stale past fee+1c at T_feed+3.5s | **2.8%** | (a) < 15% | **KILL (a) FIRES** |
| Unsuspended stale survivors at T_feed+2.5s | **2** | (c) < 10 | **KILL (c) FIRES** |
| Share suspended (or spread >10c) at print | 0.0% | (b) ≥ 80% | not hit |
| Median executable depth at survivors | $60,012 | (d) < $25 | not hit |
| Total theoretical gross slate EV at survivors | $3,498.89 | (d) < $50 | not hit (n=2, see below) |

The two survivors: a Jonathan Taylor 30-yard TD in NYG@IND (repricing lag 37.9s, only **$138** of recorded depth at the stale touch) and a 1-yard TD in TEN@JAX (lag 53.2s, $119,886 recorded depth). Two events out of 118, one of them economically trivial. Kill (d) does not fire, but on n=2 it proves nothing about depth in general; the lane is dead on (a) and (c) before depth matters.

**Resolution honesty:** Kalshi snapshots are on-change writes from a 10s poll and ESPN events from a 15s poll, so every lag here is an upper bound quantised to the poll grid, and survival at T+2.5s is observed at the first poll print at or after T+2.5s. Two consequences, in opposite directions:

- The measured 8.8s median lag overstates Kalshi's true repricing time; the market is likely faster than the tape can prove.
- The suspension read (0.0%) is bounded by the same grid: any suspension that opened and lifted inside our feed's ~15s print delay is invisible to this tape. The operative fact for a sniper trading on *this* feed is the one measured: at the moment our feed printed the event, the market was never suspended and was already repriced 97.2% of the time.

That second point is the whole game. Gate A grades the window relative to the feed we would actually trade on, as the ruling specifies. A materially faster event feed would move T_feed earlier and is the only thing that could reopen this question; Section 6 sizes that with the ParlayAPI evidence (spoiler: the faster feed we tested today is the same order of magnitude, ~6–17s event age, not a different regime).

**Consequence, per the ruling:** the event-driven detector, the window-gated feed poller, and the Dec 6/13 paper shadow are **not built**. The first-grading deliverable from the original brief (replay the tape through the detector) is superseded by Gate A itself: there is no detector to replay through, because the tape says the window it would hunt does not survive to our feed's print plus 2.5s.

---

## 3. What the two survivors do and do not mean

For completeness: had a detector existed, the slate's entire fee-net opportunity at our feed's speed was two events, one with $138 of depth. At the recorded depth and the measured edges, the theoretical gross EV was $3,498.89, but 99.7% of it sits in the single TEN@JAX event, whose 53.2s "lag" on a 1-yard TD plunge is itself suspect on a 10s poll grid (a goal-line stand sequence produces several near-settled states before the score). No sizing of this lane survives contact with n=2.

---

## 4. Preview calibration check (owner-requested)

Question: is BAL@HOU's 21.9c preview-vs-Kalshi gap (our preview: HOU 0.506, a coin flip; Kalshi pregame: Baltimore 27/28c, i.e. HOU ≈ 0.725) an outlier, or does the preview routinely sit far from liquid pregame prices?

Method (`nfl/live_sniper/preview_calibration.py`, output in `artifacts/preview_calibration_2026-11-29.json`): for all 10 of today's games, the committed injury-adjusted preview P(home win) against (i) Kalshi's pregame moneyline mid for the home team, median over the last 30 minutes before kickoff, from the tape; (ii) DraftKings' de-vigged closing moneyline implied probability from the scoreboard capture (witness only).

| Game | Preview | Kalshi pregame | DK de-vigged | Preview − Kalshi | Kalshi − DK |
|---|---|---|---|---|---|
| ATL@MIN | 0.457 | 0.735 | 0.730 | −27.8c | +0.5c |
| BAL@HOU | 0.506 | 0.725 | 0.729 | −21.9c | −0.4c |
| LV@CLE | 0.468 | — (7:20 PM CT kickoff) | 0.690 | — (−22.3c vs DK) | — |
| NE@LAC | 0.522 | 0.375 | 0.385 | +14.7c | −1.0c |
| NO@CIN | 0.681 | 0.805 | 0.803 | −12.4c | +0.2c |
| NYG@IND | 0.491 | 0.355 | 0.346 | +13.6c | +0.9c |
| NYJ@MIA | 0.446 | 0.275 | 0.278 | +17.1c | −0.3c |
| SEA@SF | 0.673 | 0.495 | 0.477 | +17.8c | +1.8c |
| TEN@JAX | 0.421 | 0.875 | 0.875 | −45.4c | −0.0c |
| WAS@ARI | 0.529 | 0.275 | 0.272 | +25.4c | +0.3c |

**Distribution of |preview − Kalshi| (9 priced games): median 17.8c, p90 31.3c, max 45.4c. Games over 5c: 9 of 9. Games over 10c: 9 of 9.**

Answers, plainly:

- **BAL@HOU's 21.9c is not an outlier. It is the median case.**
- **The preview has a defect, and here it is:** it is heavily shrunk toward 50/50 relative to liquid prices. It under-rates nearly every favourite (MIN by 27.8c, JAX by 45.4c — our preview had Jacksonville at 42.1% in a game the market priced at 87.5c with a −13.5 spread — HOU by 21.9c, CIN by 12.4c) and flips large the other way on a few home teams the market rates poorly (ARI +25.4c, SF +17.8c, MIA +17.1c). Kalshi and DraftKings, meanwhile, agree within ~2c on every game: the two liquid prices are glued to each other, and the preview is the outlier on all ten games.
- The cause is structural, not a bug: the preview is the state model's kickoff-state output. Between the 6-game shrinkage prior, the 0.6 season carry, and the strength term's in-game scaling, team strength is compressed far harder than the market prices it. The state model was validated for in-game win-probability *shape* (Section 1), never as a calibrated pregame pricer, and it shows.
- **Consequence for the signal lane's VALUE class:** its headline BAL@HOU paper result (+34c/contract) is a trade of this preview against a liquid price. On today's evidence, a double-digit preview-vs-market gap is the preview's *normal state*, not a found dislocation. The VALUE class's paper results must be reported with this defect attached: they measure the preview's systematic off-marketness at least as much as any tradeable value. Before that class can be trusted, the preview needs its own calibration pass (a pregame-specific strength-to-probability mapping fit and walk-forward validated as a pricer), which is a separate build decision for Luc.

Note what this does *not* touch: Gate A never uses the preview (it grades Kalshi against Kalshi's own settled level), so the Gate A verdict is independent of the preview defect.

---

## 5. Injury handling (Luc: "we do need to be careful with injuries"; "it's usually priced in")

Implemented as its own module, `nfl/live_sniper/injuries.py`, in the three places specified, with the defense-only refinement as a code constant (`INJURY_TRIGGER_ENABLED = False`):

1. **Pregame preview on the confirmed active roster.** Availability loads from the MOD-05 archiver's parsed captures (league reports + game-day rosters). QB identity is a first-class preview input. Measured position deltas, derived from banked PBP/player data 2021–2025 by this lane: QB starter-vs-backup pass EPA gap 0.0826/play (106 team-seasons) → offensive EPA delta 0.0477 at the league pass rate; RB1 absence 0.0266 (46 team-seasons); WR1 absence 0.0215 (25 team-seasons). A roster-validity rule guards the evidence: core-roster data counts only for a genuine T-85m capture (kickoff − capture ∈ [0.5h, 3h]); pre-T-85 partial rosters produced false QB-out flags in testing (Sam Darnold, DJ Uiagalelei — both Active on the league report) and are rejected. Today's applied edits included: Drake Maye (NE) Out on the league report, priced into NE@LAC (0.472 → 0.522 for LAC); HOU's top RB inactive (BAL@HOU 0.534 → 0.506); JAX's top RB *and* top WR both on the confirmed inactive list (TEN@JAX 0.471 → 0.421).
2. **In-game, suppression first.** The `InjuryGuard` state machine freezes firing in a game on any suspected injury (NORMAL → FROZEN) and resumes only on resolution: a confirmed exit applies the measured preview edit first (`resume_after_edit`), a cleared player restores the prior preview value. No firing on unconfirmed injury information in either direction — the dangerous direction is our own fair going stale while Kalshi's new price is correct.
3. **Defense only in v1.** An injury repricing never triggers a snipe, not even a confirmed QB exit, and that held for the shadow design as well. Grading tags injury-adjacent triggers as their own class (120s pad) so toxicity would be visible if the lane ever ran.

### Gate A injury section (as specified: report injury events separately)

The tape's injury signal is ESPN summary `injury_blob_change` rows (the tape cannot confirm the injured player is a starter). Deduped: **101 events** in the window. For each, the scorer measured how much of the ensuing moneyline move had already happened before our feed printed the blob change, and whether a stale window past fee+1c survived to T_feed+2.5s at real depth:

- Kalshi had already repriced (≥50% of the move, itself > fee+1c, before our print) on **2 of 101**.
- Apparent stale survivors at T_feed+2.5s: **14** (6 in BAL@HOU, 4 in WAS@ARI, 2 in NYG@IND, 1 each in NO@CIN and NE@LAC), edges 2.0c to 11.5c at recorded depths up to ~$126k.

**Assessment: those 14 are not credible injury exceptions, and no exception is brought back to Luc.** Three reasons, all checkable in the artifacts: (i) the blob signal is noisy by construction — 101 deduped "injury" events across 9 games in one afternoon is not 101 injuries; the blob changes whenever the summary's injury section text changes, including status wording on already-known injuries; (ii) the BAL@HOU flags cluster tightly around scoring plays (the largest, +11.5c at 12:24 PM CT, sits inside the summary-refresh cycle that delivered the Justice Hill TD printed 90 seconds later), so the "settled level" the scorer compares against is the ensuing *scoring* repricing, not an injury repricing; (iii) ParlayAPI's capture for BAL@HOU contains no play mentioning an injury (Section 6). The defense-only assumption ("it's usually priced in") is therefore neither confirmed nor contradicted by tonight's tape: the tape's injury channel is too noisy to test it. That is a measurement limit, stated plainly, not a quiet pass.

---

## 6. BAL@HOU worked test and the ParlayAPI cross-check

Full companion memo: [live-odds-balhou-timeline-2026-11-29.md](sandbox://workspace/beezy/live-odds-balhou-timeline-2026-11-29.md) (75 tape events for the game; structured JSON alongside it). BAL@HOU finished 26–23 Houston in overtime — a close, contested game with lead changes, so per the instruction no second timeline was needed (NO@CIN, a 19–9 Saints win, was the designated fallback).

What the single game shows, tick by tick: every scoring play and turnover in the game was repriced by Kalshi before or within seconds of our feed's print; nothing was suspended at any print; **no major event in BAL@HOU was stale at T_feed+2.5s**. The only stale flags in the game are the injury-blob rows discussed in Section 5. The game's repricing lags (0.7s to ~5s on the poll grid) were at the fast end of the slate, consistent with the slate-wide median of 8.8s being a poll-grid artifact as much as a market property.

**ParlayAPI cross-check** (owner-authorized; key from GCP Secret Manager `parlay-api-key`, used via header/env only, never written to disk; spend logged in `parlay_usage.jsonl`): the plan was to arbitrate event times with ParlayAPI's timestamped play-by-play. What actually happened, plainly:

- The PBP SSE stream (`/v1/sports/americanfootball_nfl/live/sse`, 5 credits per connect) delivered **zero per-play update frames** on this key's Pro tier: of 1,466 frames received across the slate, 1,462 were keepalives and 4 were connect-time `initial_state` snapshots (one per supervisor reconnect after the VM reboots).
- The connect snapshots do carry millisecond event timestamps (`last_event_at_ms`) with self-reported event ages of ~6–17s at receipt on live snapshots — the same order of magnitude as our poller's 15s cadence. ParlayAPI's clock is somewhat sharper than our ESPN poll prints, not a different regime, and four snapshots cannot arbitrate a 75-event timeline. **No clock substitution was made**; the timeline runs on our feed's prints, labeled as such.
- ParlayAPI's `primary_source` is `espn_nfl` in any case: the play content would never have been an independent source, only the timestamping.
- One useful by-product: the snapshots confirm the BAL@HOU score progression independently (0–0 at 12:04 PM CT connect, BAL 7–3 HOU at 12:33 PM, BAL 23–16 HOU at 2:35 PM, final 23–26 at the 4:45 PM reconnect).
- **Spend, auditable:** 24 credits logged by the capture (4 SSE connects × 5, 4 `/live/points` snapshots × 1) + 1 credit for a manual `/live/points` test during setup + a free `/v1/sports` call = **25 credits total**, all under the testing-fund authorization. The key was not wired anywhere else.

If a future lane wants a genuinely sharper event clock, the evidence tonight says it has to come from a true streaming play-by-play source with per-play push delivery, verified frame-by-frame before reliance — a REST-polled or snapshot-only feed does not move T_feed enough to matter against a 2.8% survival rate.

---

## 7. The Dec 6 / Dec 13 shadow plan — stood down by Gate A

The ruling's shadow design is recorded here verbatim for the record. **It does not run**: Gate A failed, and the ruling's instruction on any kill is to build no detector/shadow machinery. Nothing in this section is scheduled, coded, or armed.

From RUL-20261129-live-nfl-sniper-design (verbatim):

> Paper Shadow Length: 2 full Sunday 12-6 CT slates (Dec 6 and Dec 13) covering ≥12 distinct games.
>
> Snipe Frequency: ≥15 latency-adjusted executable triggers per Sunday 12-6 CT slate (≥45 total across the shadow; extend to Dec 20 if 2 slates land at 30 to 44).
>
> 60-Second Net Markout (after 0.07*P*(1-P) taker fee, vs mid at T0+60s): Median ≥+2.0c, Mean ≥+1.5c, 95% game-clustered LCB >+0.5c. Left-tail guard: p10 ≥−8.0c and ≤10% of fills printing <−5.0c.
>
> Settlement Markout: Mean net settlement P&L ≥+1.0c/contract, with 95% game-clustered LCB ≥−1.5c AND mean settlement P&L within 1.5 standard errors of mean 60s markout.
>
> Minimum Executable Depth: Median ≥$100 resting at or better than limit price at T0+Δt, with ≥70% of triggers having ≥$50.
>
> Single-Game Concentration: ≤25% of total cumulative 60s net markout from any single game (≤30% for settlement P&L) and ≤50% from any single slate.
>
> Gate B — Early Hard Kill (After Slate 1, Dec 6): Mean latency-adjusted 60-second net markout is <−1.0c across ≥15 triggers, OR fewer than 5 latency-adjusted executable triggers fire across the entire 12-6 CT slate.
>
> Gate B — Full Shadow Kill (After Slate 2, Dec 13): Cumulative latency-adjusted executable triggers <30 across both Sundays; Mean 60-second net markout ≤+0.5c, OR 95% game-clustered lower confidence bound ≤0.0c; Toxic adverse-selection tail: >15% of latency-adjusted fills print 60-second net markout <−5.0c; Capacity collapse: Median executable depth at T0+Δt is <$50; Order-Path Latency Wall: if the surviving window is narrow (3.0s to 4.5s) and an API submit-path audit before Dec 13 cannot cut order submission RTT from 1.7s down to <0.8s, kill the lane.

Grading would have been latency-adjusted as primary (every trigger graded at the executable book at T0+Δt, Δt ≈ 2.7–3.0s; suspended or vanished at T0+Δt = MISSED), with T0 grading kept only as a labeled upper-bound diagnostic. Triggers would have been event-driven only, inside 0–20s after whitelist events (TD, FG, safety, turnover, 4th-down conversion/failure, red-zone explosive ≥25 yards), suppressed on flag/review/incomplete-confirmation payloads, with exact state-sequence continuity required, IOC/FOK limits at fair − fee − 1c, and injuries excluded as triggers per the defense-only rule.

**What would have to change to reopen the lane:** a verified event feed that prints plays materially faster than ~15s polls (push-delivered play-by-play, frame-audited), re-scored under Gate A on a fresh tape. Nothing else in the design was the binding constraint: the model exists, the injury machinery exists, the scorers exist.

---

## 8. Portability note

Only five regular-season Sundays remain after today, and Month 2 of the hurdle (Jan 15 – Feb 14, 2027) contains no Sunday slates, so even a passing NFL lane was a December bridge. The build was shaped so the architecture ports to NBA live markets later, and those choices survive the Gate A stop because they live in the kept machinery: the event/feed/detector interfaces are sport-agnostic (events are typed records with a feed print time; the fair engine consumes state, not NFL-specific payloads); the preview → state-edit → live-fair decomposition is a general pattern (a pregame fundamental prior edited by game state); the InjuryGuard is a generic freeze/edit/resume state machine keyed on roster identity; and the Gate A scorer grades any venue's tape against its own settled levels without reference to the model. No NBA anything was built.

---

## 9. Inventory

Code (branch `feat/live-nfl-sniper`, worktree `~/workspace/mlb-betting-live-sniper`): `state_model.py`, `team_strength.py`, `live_fair.py`, `injuries.py`, `previews_today.py`, `gate_a.py`, `game_timeline.py`, `preview_calibration.py`, `parlay_capture.py`, `parlay_crosscheck.py`; artifacts in `nfl/live_sniper/artifacts/` (production model fits, team strengths, measured injury deltas, today's previews, walk-forward validation, Gate A debug + full outputs, preview calibration table).

Memos: this memo; the BAL@HOU companion timeline (`live-odds-balhou-timeline-2026-11-29.md` + JSON; ParlayAPI cross-check JSON alongside). Registry: MAK-05 row in `WORKSTREAMS.md`. Ruling: `argon-rulings/RUL-20261129-live-nfl-sniper-design-verbatim.md`.

Not built, by the ruling's instruction: the snipe detector, the window-gated Sunday poller, the Dec 6/13 shadow runner. Not done: any order, quote, or account action (none, all day); any change to the quoter, recorder, captures, or ladder (none).
