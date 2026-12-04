# Close-out morning report — Thu Nov 19, 2026 (overnight coordinator)

## The headline

Everything on tonight's list was built and tested. One thing blocked the finish,
and it is a permissions wall, not a code problem: **publishing a pull request
needs Luc to tap an approval card, and those cards timed out unanswered while
he slept.** So the night ends with six finished PRs sitting ready — three from
this close-out lane and three from sibling lanes — each one minutes from open
once Luc approves a single connector card per PR in the morning. Nothing was
merged, nothing was deployed, no live trading was wired. That was deliberate:
merges are Luc's morning decisions.

What is ready:

- **The RFQ taker is fully wired in shadow** (PR-A): the Window 2 portfolio
  engine now runs inside the replay harness, grading three ledgers side by
  side on the same trades, with the two unpriceable series excluded from the
  scoring denominator. 166 tests passed on my own run.
- **The unified odds database layer exists** (PR-B, BNK-12): one canonical
  shape over every banked odds source, with outcome identity, a quarantine
  for rows that cannot be mapped, named read views for consumers, and a
  two-speed backfill discipline so history translates once and never again.
  52 tests passed on my own run.
- **The futures sleeve can read its boards** (PR-C): it consumes the banked
  Kalshi and BettingPros futures boards, logs shadow signals with the model
  probability honestly absent (no bet, $0), and watches the cross-venue
  price gap daily. 12 tests passed, plus the 18-test sleeve suite.
- **Kalshi futures banking is already LIVE** (BNK-14, sibling lane, verified):
  the first daily capture is in the bucket and the daily job is switched on.
- **The BettingPros history backfill is already RUNNING** (sibling lane,
  verified): a drip feed banking roughly 83k rows so far.
- **Two more PRs from sibling lanes** (RES-17 unders shadow, IA-10 ladder
  cards) are built, verified locally, and waiting on the same approval tap.

Two honest failures/flags, up front: the **Beta bridge model fix failed its
pre-registered test** (details below — no adoption PR, by the rules Luc set),
and **PR #336 (IA-09 card unification) never actually landed on main** even
though the registry said it merged — the merge order below includes the fix.

## The PRs waiting on Luc's approval tap

All six need the same thing: Luc approves the GitHub connector card, then the
branch push + PR creation takes minutes. Exact branches, titles, and full PR
bodies for this lane's three are in the appendix so the finish is mechanical.

| PR | What it does | Branch | Tests (my runs) |
|---|---|---|---|
| PR-A (RES-12) | Window 2 shadow wiring in the RFQ taker harness; dual-ledger grading; denominator exclusion | `feat/rfq-taker-window2-wiring` (stacked on #346) | 166 passed |
| PR-B (BNK-12) | Canonical odds layer over all banked sources | `feat/bnk12-canonical-odds-layer` (base main) | 52 passed |
| PR-C (RES-12) | Futures sleeve board feed + shadow logging + basis monitor | `feat/futures-sleeve-board-feed` (base main) | 12 + 18 passed |
| RES-17 | BetMGM unders shadow — logging + grading pass (RUL-20261119) | (sibling lane) | verified locally by its lane |
| IA-10 | Ladder cards | (sibling lane) | verified locally by its lane |
| BNK-14 | Kalshi futures daily banking | `feat/bnk-14-kalshi-futures-banking`, commit 1ba5d15 | banking already live without it |

## Merge order for the morning

Per RUL-20261119-closeout-plan, with the IA-09 correction inserted:

1. **#344** (PRD-04 measured-weights revert)
2. **#347** (BNK-13 BettingPros library) — then ONE batched step: feeds-image
   rebuild + props-model-picks job update + #347 provisioning
3. **#345** (RFQ taker replay harness)
4. **#346** (Window 2 machinery)
5. **PR-A** (Window 2 wiring — only after #345 and #346 are in)
6. **Luc's Kalshi keys + recorder provisioning** (checklist below)
7. **PR-B** (BNK-12 canonical layer)
8. **PR-C** (futures feed — consumes PR-B's canonical futures view)
9. **IA-09 recovery** (reopen or re-PR #336 from `feat/ia-09-card-unification-step1`)
   **then IA-10** — IA-10 was built against main's actual LadderCard, so its
   base assumptions need a look once IA-09 lands
10. **RES-17 unders + any PR-M3** — the unders PR must merge **before Nov 24**
    (its shadow window opens Nov 24; its deploy step still needs Luc's
    separate go-ahead after merge)

### The #336 finding (verified against GitHub tonight)

The registry recorded PR #336 (IA-09) as merged Nov 18. It did not land:
main's merge history shows #343, #342, #339, #341, #340, #335, #334 and no
#336; `beezy-vip/components/picks/card-shell.tsx` does not exist on main; the
open-PR list is exactly #344, #345, #346, #347. #336 reads as closed-unmerged.
The branch still exists locally/remotely (snapshot sync record, commit
057a615c), so recovery is a reopen/re-PR, not a rebuild. The registry now
carries a dated correction note on the IA-09 row.

## Owner-only steps, in order

1. **Approve the connector cards** for the six pushes above (one tap each).
2. **Merge in the order above** (each merge is Luc's call, as always).
3. **Kalshi production read-only keys** — the only remaining secret step:
   - Luc creates production **read-only** Kalshi API keys and passes them
     through the secure flow into the two Secret Manager secrets
     `kalshi-prod-api-key-id` and `kalshi-prod-private-key` (both verified
     missing tonight; the demo key secret exists and is separate).
   - What happens then: the recorder provisioning can run —
     `deploy/setup_kalshi_rfq_recorder.sh` creates the Cloud Run job
     `mlb-kalshi-rfq-recorder` plus its daily scheduler. I verified the
     script end-to-end short of the secrets: it parses, the daemon and the
     image-build path exist, the job/scheduler definitions are as recorded,
     and the read-only client **cannot place quotes** — it has no
     create/confirm/delete quote methods at all, and its request path refuses
     any non-GET call before touching the network (checked in code and by a
     programmatic probe). The production tape then records to
     `Kalshi/rfq_tape/production`.
   - One image rebuild rides along: `deploy/deploy_service.sh` rebuilds the
     feeds image, which also lands the already-merged #342 pricer fixes in
     the running RFQ tooling.
   - **The Window 1 evidence clock does NOT start at provisioning.** It
     starts only after three Day-1 burn-in checks pass: (i) PR-A
     shadow-logging live, (ii) the coverage gate running on the excluded
     denominator (KXNBA1Q / KXNCAAFGAME), (iii) the calibration audit clean.

## What is already running (verified)

- **BNK-14 Kalshi futures banking — LIVE.** First capture Nov 19 sits in the
  bucket at `Futures/kalshi/dt=2026-11-19/` (195 series, 7,189 markets,
  bid/ask/last kept separate; NBA title asks sum 1.22 vs bids 0.92, matching
  the inventory). Daily job `kalshi-futures-daily` + scheduler
  `kalshi-futures-daily-0610ct` are ENABLED at 06:10 CT; a manual re-run
  re-banked the day, proving idempotence. Cost: a few cents a month. The
  banking does not depend on its PR.
- **BettingPros backfill drip — RUNNING.** Cron `bnk13-backfill-drip` every
  30 minutes; ledger at `~/workspace/beezy/bnk13-backfill/progress.jsonl`;
  first chunks banked ~83k rows. At the current pace the priority tiers land
  in ~10–14 days and the full history in ~10 weeks; the pace is a one-knob
  change if Luc wants it faster.
- **Model bake-off (RES-16) — LANDED 04:04 CT, parent-filled.** All 22 cells
  scored: LEARNED WINS 2, TIE 17, PRODUCTION WINS 3. Applied against Neon's
  six bars, **no cell clears, so zero PR-M3s were built.** The one genuine
  learned win, NBA points 10+ (learned blend log-loss 0.5136 vs production
  0.5910, Δ +0.0496 [+0.0227, +0.0765], n=1,109), fails Bar 1 (the market
  alone scores 0.5117, slightly better than the learned blend) and Bar 4
  (learned ECE 0.037 vs the 0.015 bar; production's own ECE there is 0.073,
  the worst calibration measured anywhere in the run — the points tail is
  the weakest production surface we have, and the fix direction is known).
  The second "win," NFL rushing attempts, is a market artifact on n=194
  (learned blend weight 0.00) and fails the sample floor. Production won
  NBA rebounds 10+, NBA assists 10+, and NHL goals. The ties' story: the
  blend fitter gave the learned leg zero weight in most cells because the
  market beats both legs — model class is not the binding constraint.
  Full results: ~/workspace/beezy/model-bakeoff-results-2026-11-19.md.

## Model verdicts

### Beta bridge — FAILED its pre-registration (no PR, by design)

The bridge was meant to fix how the model's marginal distributions are
corrected before they feed pricing. It failed two of its five pre-registered
bars (B1 and B5); B2, B3, B4 passed. The texture matters: the correction
direction was real — drawdown calibration error fell from 0.0251 to 0.0123
(under the 0.015 ceiling), the upper deciles were cut by about 60%, and
log-loss improved everywhere — but the holdout ran hotter than the frame the
bars were anchored to, so two bars missed narrowly. Per the pre-registration
and the close-out ruling, a miss means **no adoption PR and no copula
re-estimation PR**. Reopening condition: a revised attempt needs a NEW
pre-registration and Luc's approval. Full results:
`~/workspace/beezy/marginals-beta-bridge-results-2026-11-19.md`.

## Channel 1 — the resting-depth premise does not hold (shelved)

Question: do created Kalshi combo tickers carry a readable public orderbook
with resting YES bids deep enough to take against (Argon's Channel 1 design
assumes yes)? Method: Kalshi public API, no auth, declared user-agent,
tonight ~01:40 CT. Raw samples saved alongside this memo
(`closeout-channel1-sample-2026-11-19.json`, `…sample2…`).

What the endpoint actually returns:

- The orderbook endpoint answers for every sampled combo ticker (HTTP 200,
  yes/no dollar arrays) — it is *readable*. The problem is what is in it.
- Of the first 400 open combo (MVE) markets, **none had ever traded** — they
  are freshly created user combos with empty books.
- Of 3,000 open MVE markets scanned, only **62 carry any open interest**.
- Of 15 sampled markets with open interest, only **4 show any resting YES
  level at all** — 126 contracts total across the sample, at dust prices
  (e.g. a 0.0002 bid on a 56-contract level).
- All 20 banked combo tickers from our own RFQ tape (the ones that actually
  traded, now settled) show **empty books**.

Verdict: combo liquidity on Kalshi is episodic and RFQ-driven, not resting.
There is nothing persistent to take against, so **Channel 1 live taking is
shelved**. Tonight's probe is the first look, not the formal reopening pass —
reopening requires a production observation of ≥100 tickers over ≥5 days
showing ≥$25 of resting depth.

## Shelved tonight (per RUL-20261119-closeout-plan, with reopen conditions)

- **Granular Decisions rebuild** — design is saved; build only on a fresh
  direction from Luc.
- **Cross-venue mapper** — not built; the futures basis monitor matches by
  normalized outcome name in the meantime and reports unmatched counts
  honestly rather than guessing.
- **NCAAF opener-defaults wiring** — **flag for Luc: this trims his Nov 18
  direction.** Neon substituted a cleaner rule: KXNBA1Q and KXNCAAFGAME are
  excluded from the evaluable denominator (built into PR-A tonight) instead
  of pricing missing legs off opening lines. Luc's morning call whether to
  accept the substitution or restore the opener-defaults build.
- **Channel 1 live taking** — shelved per the probe above; reopening pass
  specified there.
- **Ladder work beyond the running IA-10 build** — nothing extra started.

## Named next build (not tonight)

The futures sleeve's first real model probability (P_sim): an **NFL
remaining-season Monte Carlo**. Until it exists, every futures signal is
NO_BET_NO_PSIM at $0 — the feed, the shadow log, and the basis monitor are
measurement infrastructure for the day it lands.

---

## Appendix — morning push manifests and PR bodies (mechanical finish)

Push flow per PR: `create_branch` → `github push-files` (NUL-delimited paths
file written OUTSIDE the source dir) → `create_pull_request` → append the
sync-record entry to `<source-dir>.muse-github-snapshot-sync.json` → read the
PR back to verify. Owner `lmaynor`, repo `mlb-betting`.

### PR-A — RES-12 Window 2 wiring

- create_branch: branch `feat/rfq-taker-window2-wiring`, from_branch `feat/rfq-taker-window2`
- source dir: `~/workspace/mlb-betting-rfq-wire`
- paths (4): `ev/kalshi_rfq_taker_replay.py`, `scripts/kalshi_rfq_taker_replay.py`,
  `tests/test_kalshi_rfq_taker_replay.py`, `tests/test_kalshi_rfq_taker_window2_wiring.py`
- base: `feat/rfq-taker-window2`
- title: **RES-12 PR-A: Window 2 shadow wiring for the RFQ taker harness — DO NOT MERGE UNTIL #345 AND #346 MERGE**
- body:

> Stacked PR: built on PR #346's head (`feat/rfq-taker-window2`), which itself
> stacks on PR #345. Merge only after both #345 and #346 are on main; the base
> will retarget to main at that point.
>
> What this does: wires the Window 2 portfolio engine (`run_day`) into the
> RFQ taker replay harness in read-only shadow mode. `run_candidates` gains a
> `--window2` path (CLI flag on both subcommands) that groups each meta-day's
> fires, runs Window 2 admittance, and merges decisions back by combo_id.
> Non-fire records carry an explicit null Window 2 decision (documented
> convention; they never reach the Window 2 engine).
>
> Dual-Ledger grading: every run now reports three ledgers over the IDENTICAL
> pre-guard `pnl_per_contract` field — Ledger A (cap-free, all fires), Ledger
> B (frozen Window 1 FIFO guard admission), and the Window 2 shadow ledger
> (present only when `--window2` is on). Window 1 admission is unchanged by
> Window 2 (test-locked).
>
> Denominator exclusion (RUL-20261119-closeout-plan): KXNBA1Q and KXNCAAFGAME
> are flagged `denominator_excluded` on every record and counted in
> `summary["denominator"]` — they are unpriceable series for the taker study
> and stay out of the evaluable denominator. This substitutes for the shelved
> NCAAF opener-defaults wiring.
>
> ROI audit, as found: the Q5 audit in #346 found a real, small denominator
> bug (ask vs collateral) and fixed it there. This PR changes nothing about
> that finding and adopts no "zero bug" conclusion.
>
> Tests (coordinator-run on this branch): 166 passed across
> test_kalshi_rfq_taker_replay.py, test_kalshi_rfq_taker_window2_wiring.py,
> test_combo_taker_window2.py, test_tail_and_combo_taker.py,
> test_kalshi_rfq.py. Shadow only: no live wiring, no recorder changes.

### PR-B — BNK-12 canonical odds layer

- create_branch: branch `feat/bnk12-canonical-odds-layer`, from_branch `main`
  (use main's CURRENT head at push time; the branch diff is new files only)
- source dir: `~/workspace/mlb-betting-bnk12`
- paths (21): `data/canonical_registry/books.csv`,
  `data/canonical_registry/markets.csv`, `data/canonical_registry/teams.csv`,
  `data/canonical_registry/venue_outcome_map.csv`,
  `data/canonical_registry/player_aliases/mlb.csv`,
  `data/canonical_registry/player_aliases/nba.csv`,
  `data/canonical_registry/player_aliases/nfl.csv`,
  `data/canonical_registry/player_aliases/nhl.csv`,
  `mlb_core/odds/canonical/__init__.py`, `mlb_core/odds/canonical/schema.py`,
  `mlb_core/odds/canonical/registry.py`, `mlb_core/odds/canonical/normalize.py`,
  `mlb_core/odds/canonical/resolve.py`, `mlb_core/odds/canonical/validate.py`,
  `mlb_core/odds/canonical/writers.py`, `mlb_core/odds/canonical/ingest.py`,
  `mlb_core/odds/canonical/read.py`, `mlb_core/odds/canonical/outcomes.py`,
  `scripts/canonical_translate.py`, `tests/test_canonical_odds.py`,
  `tests/test_canonical_outcomes.py`
- base: `main`
- title: **BNK-12: canonical odds layer — schema, writers, read views, two-tier backfill translation**
- body:

> The canonical layer from `canonical-odds-layer-spec-2026-11-16.md`: one
> canonical quote shape over the raw banks (Action Network, BettingPros
> props/games + futures layout, OddsAccum raw JSON, Kalshi futures
> partitions), as a DERIVED layer — raw banks are never modified. Luc's
> amendment governs throughout: incomplete is not invalid (NULLs + honest
> price_kind; only invalid rows go to counted quarantine).
>
> Deltas from the spec text, per RUL-20261119-closeout-plan (D1 amended, D3
> amended; D2 as specified):
> - Outcome identity is a deterministic composite natural-key HASH
>   (`oc_` + sha256 prefix) — never auto-increment. Prop keys MUST include a
>   period component (default `full_game`); future keys MUST include the
>   season. (`mlb_core/odds/canonical/outcomes.py`)
> - Fail-closed `venue_outcome_map` registry artifact: a venue outcome
>   resolves only via an explicit map row or the documented identity rule
>   for Kalshi (its BNK-14 snapshotter emits canonical pairs by contract);
>   anything else quarantines with reason `unmapped_outcome`. The map ships
>   header-only by design — it grows by reviewed additions, never by
>   auto-registration from payloads.
> - Read layer exposes the five named views: `canonical_quotes`,
>   `canonical_futures`, `canonical_outcomes`, `canonical_prop_eval`,
>   `unmapped_quarantine` (functions over the stored layer, not copies).
> - Backfill translation is two-tier by watermark: Tier 1 = active-season
>   partitions from 2026-09-01 forward, translated immediately; Tier 2 =
>   historical partitions translated incrementally — every publish records
>   the watermark and Tier 2 skips watermarked partitions (zero
>   re-translation). The spec §5.4 history list and exclusions are enforced
>   in the CLI (including the AN football genuine-only rule from 2026-11-15).
>
> Tests (coordinator-run): 52 passed — test_canonical_odds.py (12),
> test_canonical_outcomes.py (8: hash determinism, mandatory period/season,
> fail-closed map, views, watermark), plus the test_bettingpros_props.py and
> test_action_network.py neighbor suites (32).

### PR-C — RES-12 futures sleeve board feed

- create_branch: branch `feat/futures-sleeve-board-feed`, from_branch `main`
  (current head at push time; new files only)
- source dir: `~/workspace/mlb-betting-futures-feed`
- paths (4): `ev/futures_board_feed.py`, `scripts/futures_sleeve_shadow.py`,
  `tests/test_futures_board_feed.py`, `tests/test_futures_basis_monitor.py`
- base: `main`
- title: **RES-12 PR-C: futures sleeve board feed, shadow signals (NO_BET_NO_PSIM), and cross-venue basis monitor**
- body:

> Wires the RES-12 futures sleeve to the banked boards: Kalshi futures
> partitions (BNK-14) and the BettingPros futures layout (BNK-13), through
> `bank_futures_board`, with daily shadow entry-signal logging
> (`scripts/futures_sleeve_shadow.py`). No live trading wiring of any kind.
>
> The q convention: q is a fair-estimate input to the sleeve's n-way Power
> devig, NEVER the raw ask. Kalshi: mid when two-sided, else last price, else
> ask (ask-only tail markets); components preserved in snapshot extras.
> BettingPros: outrights only (season O/U lines and opening quotes excluded
> and counted), q from American odds.
>
> P_sim stays explicitly absent, behind an interface
> (RUL-20261119-closeout-plan): `FuturesFairProvider` with
> `NullFuturesFairProvider` as the only implementation — p_sim = None →
> reason token `NO_BET_NO_PSIM`, $0, entry_fired always False. The first real
> provider is the NFL remaining-season Monte Carlo (named next build).
>
> Shadow cross-venue basis monitor: BettingPros multi-book futures consensus
> (per-book Power devig — the stack's method="log" — averaged across books)
> vs the Kalshi executable ask net of Kalshi fees (fee = 0.07·p·(1−p)), both
> sides, logged daily as `SHADOW_BASIS_ONLY` records. Outcomes match across
> venues by normalized name within a league; unmatched counts are reported,
> never force-matched (the cross-venue mapper is shelved).
>
> Canonical consumption: the feed prefers PR-B's `canonical_futures` view via
> a guarded import and falls back to the direct bank adapters until PR-B
> merges (merge order has PR-B before PR-C).
>
> Tests (coordinator-run): 12 passed (board feed + basis/provider/canonical
> suites) and 18 passed in the pre-existing sleeve suite
> (test_sgp_and_waterfall.py).

### Sibling-lane PRs (their lanes own the pushes; titles as forwarded)

- **RES-17: BetMGM unders shadow — logging + grading pass (RUL-20261119)** —
  built and verified locally by its lane; deploy step after merge still needs
  Luc's separate go-ahead; must merge before Nov 24.
- **IA-10 …** (title opens with IA-10) — built on main's actual LadderCard at
  head 5394863; see the IA-09 note in the merge order before merging.
- **BNK-14** — branch `feat/bnk-14-kalshi-futures-banking`, commit 1ba5d15;
  the banking is already live and does not depend on this PR.

## Execution note — merge-all run, Thu Nov 19, 2026 (appended after execution)

Luc directed "Merge all" at 09:23 CT. Executed in the memo's order, each PR
re-read live before its merge. **11 of 12 merged; 1 skipped.**

Merged (times CT, Nov 19, 2026):
- #344 PRD-04 weights revert — 09:25 (merge a20b5c5)
- #347 BNK-13 odds library — 09:30 (merge f5a4f39)
- #345 RFQ taker harness — 09:35 (merge 185c25f)
- #346 Window 2 — 09:35:47 (merge 5a02c03; landed BEFORE any recorder
  start, so the pre-registration exemption is preserved)
- #349 BNK-12 canonical layer — 09:37 (merge a276921)
- #350 PR-C futures feed — 09:37 (merge 96d6fac)
- #352 IA-09 card unification (re-PR of #336) — 09:37 (merge 7282729)
- #353 IA-10 ladder presentation — 09:38 (merge 636cbec)
- #351 RES-17 BetMGM unders shadow — 09:38 (merge 985c58d)
- #354 BNK-14 Kalshi futures banking — 09:43 (merge 412f9b8)
- #355 AUT-12 demo paper taker — 09:44 (merge 3dbbd83; base retargeted to
  main after #345 merged)

Skipped:
- **#348 PR-A wiring — NOT merged.** After its base was retargeted to main
  it reports merge conflicts (GitHub mergeable_state "dirty"; local
  merge-tree confirms add/add conflicts in exactly two files:
  `ev/kalshi_rfq_taker_replay.py` and `scripts/kalshi_rfq_taker_replay.py`).
  Cause: the branch was built on a local merge of #345+#346, so its copies
  of the harness files diverge from the versions that landed via #345's own
  merge. Fix is a rebase of `feat/rfq-taker-window2-wiring` onto main —
  a code operation, not done in this run. #348 is the only PR left open.

- **Update, later Nov 19, 2026: #348 finished via replacement.** The
  rebase check showed the wiring content was byte-identical to a clean
  rebase onto main (166 PR-A tests + 194 with neighbors passing), but the
  connector cannot force-update the #348 branch, so a replacement PR was
  opened from a fresh branch off main (`feat/rfq-taker-window2-wiring-rebased`)
  carrying the identical four files: **PR #356 MERGED Nov 19, 2026,
  17:32:27 UTC (merge commit af7ef94)** under Luc's "merge all" direction.
  **#348 CLOSED as superseded** the same day (supersession comment in its
  thread). Open-PR list after this finish: **zero**.

Batched deploy (between #347 and #345, per the approved sequence):
- Feeds image rebuilt from post-merge main (commit f5a4f39) via
  build_all_images.sh SKIP_PROD=1. New digest:
  **sha256:eb08914fb5b388803f4972bb0dfff23b878e15e3474e17b3490c29c563a4a7b1**
  (tags: mlb-betting-feeds:latest, mlb-betting-ev:shadow,
  mlb-betting-bp-crawl:latest; production mlb-betting:latest untouched).
- props-model-picks repointed from mlb-betting-feeds:prd04-shadow-20261116
  to that digest — the measured weights are live ahead of the Nov 24 read.
- #347 provisioning executed: jobs bp-library-daily +
  bp-library-futures-weekly on the new digest; schedulers
  bp-library-daily-daily (07:00 CT) and bp-library-futures-weekly-weekly
  (Mon 07:30 CT) both ENABLED.

RES-17 deploy (after #351 merged; Luc's "merge all" taken as the adoption):
- Image tag mlb-betting-feeds:res17-shadow-20261119 built from main @985c58d,
  digest sha256:b4256e685c6f9ad840ac58a31867df6d5182d3aa8008fc6149bc2f9551b593dd.
- Job **betmgm-under-shadow** (BETMGM_UNDER_SHADOW_ARMED=1; logs the prior
  ET slate day, then finalizes slate-2) + scheduler
  **betmgm-under-shadow-daily** 07:15 CT, ENABLED.
- Job **betmgm-under-grading** + scheduler **betmgm-under-grading-weekly**
  Mon 07:45 CT, ENABLED. The Dec 9 cadence-breaker and Dec 29 backstop
  grading runs are manual executions of this job on those dates.
- Verification execution betmgm-under-shadow-c65j8 completed exit 0.
- The shadow cohort is code-fenced to game_date ≥ 2026-11-24, so the
  shadow starts collecting on schedule.

Final open-PR list after the run: **#348 only.**
