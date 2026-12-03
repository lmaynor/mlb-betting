# MAK-01 Novig Offset Ladder — Build + Launch Note

**Status: BUILT AND RUNNING (paper only).** Built overnight Nov 29, 2026 at Luc's direction, to the ratified pre-registration (`novig-offset-ladder-preregistration-DRAFT-2026-11-24.md`, ratified Nov 24, 2026).

- **Final runner instance started:** Sun Nov 29, 2026, 12:39 AM CT (06:39:32 UTC), PID 4205 on this VM. A first instance started 12:34 AM CT and was restarted once at 12:39 AM CT to ship the stale-kill fix described in ambiguity 4, before any quote had rested. A `--once` smoke poll ran clean end-to-end at 12:32 AM CT.
- **Verified alive and cycling:** polls 1 and 2 of the current instance banked at 06:42 and 06:43 UTC (~62s apart with warm caches); heartbeat rows are in the bank (see Records below). Log: `~/workspace/beezy/novig-offset-ladder/logs/runner.log`.
- **Watchdog:** cron `novig-ladder-watchdog`, every 15 min (America/Chicago), same pattern as the forward-capture watchdogs: restarts the runner via `run.sh` if the process dies (e.g., VM reboot) and reports one line; it is explicitly instructed NOT to clear a lane halt, which is a risk breaker doing its job.
- **Paper only, enforced by construction:** the only trading client the code builds is the Novig PAPER sandbox client (`ev.novig.setup.trading_client`). No production client is constructed anywhere; the corrupt live key ID was never read. The paper key pair came from the paper secrets (`novig-paper-trading-key-id` / `novig-paper-trading-private-key`, the same wiring the NOV-03 job used), materialized to `~/.novig/paper.env` + `~/.novig/paper_trading.pem`, both mode 600, outside the workspace. Paper client verified live before launch (positions/fills/orders all respond; the paper account carries 2 leftover NOV-03 positions and 209 historical fills, which the ladder never touches: it manages only orders it placed itself).

## What was built

All code is new, in `~/workspace/beezy/novig-offset-ladder/`:

- `runner.py` — the continuous runner. 90-second poll cycle: load the three consensus snapshots → news-shock detection on each new snapshot → manage resting quotes (fill sync, band guard, 60-min TTL, T−15m hard stop, peak-window rules) → risk breakers → new placements → settlement sweep (T+2h, second pass T+24h) → bank a heartbeat row.
- `ladder.py` — the pre-registration's constants and pure helpers (strata, side selection, shock test, peak windows, breaker thresholds).
- `ladder_bank.py` — the study bank, adapted from NOV-03's `maker_bank` with its own GCS prefix (below).
- `scorecard.py` — the checkpoint report: per-rung dual-track scorecard (Block A markout / Block B cash reality) from `ev.maker_settlement.scorecard`, fill counts vs the 160-per-rung target, game-day counts, active halts.
- `run.sh` — flock-guarded launcher (single instance), same pattern as the captures.

**Reuse, no reinvention:** rung assignment and rung pricing use the repo's own MAK-01 encoding (`ev.novig.live_maker.assign_rung` / `LiveMakerConfig`: sha256 cluster hash, allocations 30/30/20/20, offsets 1c/2c/3c, clean-arm dispersion pause at 2.0pp). Prices go through `ev.novig.maker.quote_bid`. Control prices come from `ev.novig.maker.decide()` itself, unmodified. Placement uses `MakerPaperVenue` (post-only, reconcile-don't-resend, deterministic client IDs). Settlement uses the merged §8 module `ev.maker_settlement.settle_fill` with `lane_id="MAK-01"`, `rung_id` per rung, `mode="PAPER"`.

**Worktree note:** the task brief pointed at the NOV-03 stack in `~/workspace/mlb-betting-modeling`; that stack does not live there. It lives in `~/workspace/mlb-betting-mak03` (main + the MAK-03 changes). The runner imports it read-only via `sys.path` (env `LADDER_MAK03_ROOT` overrides the path). Nothing in any worktree was modified; the modeling worktree, `~/workspace/beezy/novig-singles-study/`, the Rebounds shadow, and the Discord bot were not touched.

## What it quotes (paper)

The full pre-registration population, pregame only, T−4h to T−15m, $10 notional liability per quote, one resting quote per market at a time:

- **Stratum 1:** NHL shots on goal, Novig spread ≥ 8c.
- **Stratum 2:** NHL shots on goal, Novig spread 5c–7.9c.
- **Stratum 3:** NBA points / rebounds / threes and NFL receiving yards / rushing yards / receptions, Novig spread ≥ 5c.

All four rungs run simultaneously; each (game × stat family) cluster is assigned to exactly one rung for the whole study. Clean rungs (1c/2c/3c) post at LONO consensus minus the rung offset on whichever side sits further from consensus (ambiguity 7), only when LONO dispersion ≤ 2.0pp across ≥ 4 LONO books. Control runs the NOV-03 formula unchanged, including its surcharges and abstentions. Section 5's guard stack (consensus band ±0.5c / ±0.3c on the 1c rung, favorable-move reprice at >1.0c, 60-min quote life, news-shock cancels with 5-min game cooldowns, peak-window widening/pausing, stale-feed kill) and section 7's breakers (UNKNOWN > 2%, 3 consecutive API-error cycles, fill-burst game cancel, rolling drift/NCM rung/family halts, per-market $20 / per-game $40 net caps) are all implemented and banked as control rows when they fire.

**As of this note (12:45 AM CT): zero quotes resting, correctly.** No Sunday game is inside the T−4h window yet. First quoting is expected when the NFL slate enters the window (~8:00 AM CT for noon kicks), then NBA/NHL into the afternoon/evening.

## Where fills and settlements record

GCS bucket `concrete-crow-445205-m4-mlb-data`, prefix **`Novig/offset_ladder/{ET day}/`** (NOV-03's `Novig/maker_study/` bank is untouched, per §9). Chunk kinds:

- `quote_state` — one evolving record per order (rung, stratum, cluster, anchor consensus, Novig book at post, fill quantity/price, +5m/+30m marks, T−15m consensus close and Novig venue close mid, terminal status, cancel reason). Last occurrence per order wins.
- `settlement` — the full §(e) ledger record per filled order from `settle_fill` (fees explicitly recorded: Novig maker fee 0, pregame credit 0, tagged SIMULATED on paper), including `p_novig_close`. Written at the T+2h pass, overwritten by the T+24h reconciliation pass if the first pass could not resolve.
- `control` — cooldowns and halts, last per key.
- `run` — one heartbeat row per poll (counts, snapshot ages, active halts): the liveness record.

Read it back any time with `~/workspace/beezy/novig-offset-ladder/scorecard.py`.

## Ambiguities in the draft, and how each was resolved

1. **DELTA_FLOOR 0.010 vs "Control keeps the exact NOV-03 formula."** Control runs `maker.decide()` completely untouched, including its internal 0.030 floor and surcharges; the successor config's 0.010 floor is realized by the clean arms, whose fixed offsets (the 1c arm posts 1c under consensus) are exactly the sub-3c region the old floor made unobservable. This matches the repo's own live-lane encoding and the WORKSTREAMS note ("DELTA_FLOOR 0.010 in the new config only"). No module was monkeypatched.
2. **"Post at exactly consensus − offset" vs Novig's price grid.** Prices go through `maker.quote_bid`: floored to the 0.005 grid and capped at the existing best bid + 1c unless the book is a stub (>15c below fair). A clean rung therefore sometimes posts at touch+1c instead of exactly consensus − offset, and does not post at all when its price would sit behind the book. Same encoding as `live_maker.rung_bid`.
3. **Cluster key.** The draft says (event_id × stat family); implemented as the repo's `assign_rung` hash over (game_key, league, stat), which is that unit. Allocations are exactly 30/30/20/20.
4. **Heartbeat vs upstream cadence.** The snapshots republish roughly every 30 minutes, so §5's "2 consecutive missed heartbeats (≥ 4 minutes)" cannot mean our 90-second poll against snapshot age; it is keyed to the upstream publication heartbeat: the stale-feed kill fires when a league has no new snapshot for > 65 minutes (≈ 2 missed publications) or its fetch fails 2 consecutive polls. New-quote freshness gates follow NOV-03 assembly practice (NFL ≤ 25 min, NHL/NBA ≤ 45 min); band checks run only against fresh snapshots. The first build keyed the kill to the 25-minute gate and misfired on NFL within two polls (the NFL snapshot was 33–36 min old overnight, normally); fixed and relaunched at 12:39 AM CT, before any quote rested.
5. **Control's own staleness rule.** `decide()` abstains when its reference snapshot is over 300 seconds old, so Control quotes only in the ~5 minutes after each ~30-minute publication. The 90-second poll catches those windows; NOV-03's passes were publication-aligned 30-minute jobs, so this reproduces the incumbent's effective behavior rather than narrowing it.
6. **NBA points plumbing.** The strict repo mapper deliberately leaves NBA POINTS unmapped (taker-path ruling) and `nba_snapshot` strips exclude it. Stratum 3 includes NBA points, so points legs are mapped with the repo's sport-parameterized mapper (`map_prop_market_for_sport`); its "UNVERIFIED" marketType string was verified against the live catalog tonight (541 plain `POINTS` markets). Points LONO strips are built with the identical de-vig construction as the repo's strips. `*_PROTECTED` twins stay unmapped everywhere.
7. **"Whichever side sits further from consensus."** For each side, the rung price is computed; a side is quotable if that price rests inside the book. Among quotable sides, the runner posts the one whose existing best bid sits furthest below that side's consensus (largest gap); ties go to the Over. Over/Under pickoff accounting stays separate in the bank (side is recorded on every quote state and settlement record).
8. **Injury/goalie gates.** NOV-03's availability machinery (NBA injury-report flags: news surcharge, unresolved-Q, tier-2 cleanliness) feeds the Control candidate exactly as in NOV-03's assembly. Clean arms carry no injury flags; §5's shock guard and peak windows are their protection, as the draft specifies. NHL SOG is not goalie-gated (in NOV-03 the goalie gate applies to saves, which are not in the ladder population).
9. **Control quote size.** §3's "$10 notional liability per quote" is applied to all four rungs: Control's price comes from `decide()` unchanged, but contracts are sized at $10 (`quote_contracts(bid, 10.0)`) rather than NOV-03's $5 default.
10. **Settlement resolvers.** NHL SOG resolves from the banked skater box-score master (`~/workspace/beezy/p8-screen-cache/masters/skater_boxscores_master.csv`) via the verified `NHLSogResolver`; every family also resolves from the venue's own settled outcome statuses (Winner/Loser, the `exec.grade` source), tried whenever the box-score route cannot resolve. Anything unresolvable, including FMV voids, stays UNRECONCILED with a stated reason. Never guessed.
11. **Shock-guard timing.** The "≥ 2 books move ≥ 1.5pp within 5 minutes" trigger is evaluated across consecutive snapshots (~30 min apart), the finest granularity the free data offers; cancels plus the 5-minute game cooldown apply on detection at the next poll.
12. **Reprice mechanics.** A band/TTL/peak cancel is followed by a fresh evaluation on the next poll (≤ 90s later), not an in-place repost in the same poll. Detection-to-cancel is immediate within the poll that detects the breach.

## What could block or bear on the Dec 4 checkpoint

- **Nothing structural.** Settlement capture runs from day one (the §8 prerequisite module was already built and merged); the Dec 4 read is `scorecard.py` against the bank.
- **Fill volume is the open risk, as the draft itself anticipates.** The judging sample is 160 settled fills per rung over ≥ 14 game-days; Dec 4 is a checkpoint, not the judging date. The one pre-registration mechanism NOT automated in this build is the **day-7 fill-velocity fallback** (if combined 1c+2c velocity < 8 fills/day at day 7, merge them into a single 1.5c arm at 50% / 3c 30% / Control 20%, logged as an amendment). Day 7 is Dec 6, after the checkpoint. It is a rung-definition change, so it should be applied deliberately at that read with the velocity numbers from `scorecard.py`, not by the runner mid-flight. Flagged here rather than silently dropped.
- **NFL snapshot cadence.** Overnight the NFL consensus sat 30–40 minutes old (slower than its ~30-minute daytime cadence); with NOV-03's 25-minute freshness gate, NFL quoting happens in fresh windows only. Worth watching on Sunday's slate; if the publisher stays slow on game day, NFL fill velocity will lag the other leagues for data reasons, not pricing reasons.
- **Poll duration.** A cold poll (catalog scans for leg mapping, cached 10 minutes) takes ~2.5 minutes; warm polls run ~60–70 seconds. Placement book fetches are capped at 300 per poll, so at peak candidate volume the effective heartbeat can stretch toward §5's 3-minute hard max. It has not exceeded it in testing.
- **Box-score master freshness.** The NHL skater master was last refreshed Nov 24. NHL SOG fills try it first and fall back to the venue-catalog resolver, so settlement does not depend on it; but if both lag, early SOG fills will show UNRECONCILED at the T+2h pass and resolve at T+24h. The §6 targets (≥ 98% settled in 24h, UNKNOWN ≤ 1.0%) are measured by `scorecard.py` from the bank.

## Operating it

- Stop everything: create `~/workspace/beezy/novig-offset-ladder/STOP` (the runner halts the lane and cancels resting quotes on its next poll) or kill the `runner.py` process. The watchdog restarts a dead process, so remove the `novig-ladder-watchdog` cron as well for a permanent stop.
- A banked lane/rung/family halt (risk breaker) is cleared only by removing that `halt:*` control row from the bank; the watchdog is instructed never to clear one.
- Registry: WORKSTREAMS.md MAK-01 step (7) records this launch.

---

## Amendment log

### Amendment 1 — Nov 29, 2026 (RUL-20261129 conformity fixes, applied before the first quoting window)

Neon's conformity review (RUL-20261129, verbatim at `~/workspace/beezy/argon-rulings/RUL-20261129-mak01-ladder-conformity-review-verbatim.md`) ruled the as-built runner did not conform to the ratified pre-registration in substance. Zero quotes had rested at review time, so the fixes below were applied to the runner's own code (never the imported worktrees) before the first quoting window (~8:00 AM CT Nov 29) at no data cost. The runner was restarted on the fixed code at 1:05 AM CT Nov 29 (PID 8944). Detail and verification evidence: `~/workspace/beezy/novig-offset-ladder-fix-note.md`.

1. **Price cap removal (supersedes ambiguity resolution 2).** Clean-rung prices are now the literal fixed offset: `floor(consensus − rung_offset)` to Novig's 0.5c grid, computed by `ladder.clean_price`, with ONLY a post-only ceiling (price at most best_ask − 0.5c, never cross). The repo `quote_bid` best_bid + 1c cap is no longer used for clean rungs, the inside-book gate is removed (a clean quote may rest at or behind the current best bid), and the stub exception is gone with the cap. Control pricing is unchanged (decide() untouched).
2. **Tie-break (supersedes the ties-to-Over half of ambiguity resolution 7).** Exact gap ties in clean-arm side selection are now broken by a deterministic 50/50 hash (`ladder.tie_break_side`, sha256 first byte parity) keyed on (game, league, stat, market_id), instead of deterministically to the Over. The largest-gap side selection itself is unchanged.
3. **Shock guard (supersedes ambiguity resolution 11).** Two parts, both logged here as amendments per the review's faithful-encoding instruction: (a) a fast local proxy now runs on the runner's existing 90-second poll — each quoted market's Novig mid (or touch, when one-sided) is tracked across polls, and a move of ≥ 1.5pp within 5 minutes triggers the same cancel + 5-minute game cooldown as a consensus shock (cancel reason `SHOCK:LOCAL_MID_MOVE`); (b) the cross-snapshot consensus check is kept, but its 1.5pp thresholds (book-move and dispersion-jump) are drift-scaled for the ~30-minute snapshot interval to 3.7pp (1.5pp × 2.45). The books-pulled trigger is unchanged.
4. **Control reposts (supersedes ambiguity resolution 12 for Control).** When a Control quote is cancelled, its market is marked and re-evaluated FIRST in the SAME poll's placement phase (previously: next poll, ≤ 90s later), so a cancel inside decide()'s 300-second publication window does not forfeit the window to the poll lag or the per-poll fetch cap. Clean arms keep next-poll re-evaluation, as before.
5. **Disclosure instrumentation (for the Dec 4 checkpoint, per the review's Q4).** Each `quote_state` row now records the realized offset (`realized_offset_c` = consensus − posted price, alongside the nominal `offset_c`) and the consensus snapshot age at quote creation (`snapshot_age_sec_at_post`); fill detection records the snapshot age at fill (`snapshot_age_sec_at_fill`); each poll's run row counts Control repost evaluations dropped because the 300s window had closed (`control_repost_dropped_300s`). `scorecard.py` now reports realized vs nominal offset by rung and stratum, median/p90 snapshot age at creation and at fill by rung, and the Control repost-drop count.

**Explicitly NOT changed** (per the ruling and owner instruction): Control's $10 sizing (ambiguity 9 — owner ratification pending at this amendment; RATIFIED by Luc Nov 30, 2026, see Amendment 2; left as built), the DELTA_FLOOR resolution (ambiguity 1 — ruled within discretion), cluster allocations (30/30/20/20), strata, all other guards, the bank prefix (`Novig/offset_ladder/`), and the settlement path. Paper only, as before: no production client is constructed and no live credential is read.

**Watchdog repair (same restart).** The `novig-ladder-watchdog` cron finds the runner with `pgrep -f "novig-offset-ladder/runner.py"`, which never matched the original launch (its command line was a bare `runner.py`), so the watchdog would have reported false restarts every 15 minutes. `run.sh` now execs the runner by absolute path; the restarted process matches the watchdog pattern exactly (verified by pgrep after restart). The cron itself was not modified.

### Amendment 2 — Nov 30, 2026 (Control $10 sizing ratified)

Luc ratified Control's $10 sizing on Nov 30, 2026, closing ambiguity 9. The Control arm runs at $10 as built and as run since Nov 29; the figure itself is unchanged — only its status moves from owner-ratification-pending to RATIFIED. Nothing else changes: no sizing value, ladder parameter, allocation, stratum, guard, or settlement path is touched by this amendment. With this item closed, the Dec 4 checkpoint and the Dec 6 merge read proceed with no open owner item on the ladder.
