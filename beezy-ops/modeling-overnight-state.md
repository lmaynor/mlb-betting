# Modeling overnight program — state (started Fri Nov 27, 2026, 11:56 PM CT)

Luc's directive: "Iterate through all night. Come back with polished models
and backtests completed. Summarize which models make profit and refine with
argon and neon as needed." Nothing goes live tonight: no pricer weights, no
stakes, no serving changes, no merges. Deliverable by morning: the summary
memo below + a chat summary leading with which models make profit.

## Governing docs
- Brief: ~/workspace/beezy/modeling-build1-brief-2026-11-27.md
- Architecture: ~/workspace/beezy/argon-rulings/RUL-20261127-modeling-architecture-verbatim.md
- Luc's amendments (in the brief): outside data as real inputs; free data
  only, closing odds; closing-line doctrine (target = the close; bet when
  our number beats the open; grade on realized CLV).
- Pre-registered bars are in the brief. Killed families are reported killed.

## Pipeline (advance one step per wake; update this file each step)
1. [x] Phase 1 agy build in ~/workspace/mlb-betting-modeling
   (branch feat/modeling-build1): schema answer, parent-book dedup,
   crosswalks, joined datasets, close predictor, Fold 2 + lockbox
   walk-forward with controls. Results memo:
   ~/workspace/beezy/modeling-build1-results.md — COMPLETE (1:00 AM log).
2. [x] Iggy verification: independently re-run phase 1 headline numbers
   (close log-loss gains, calibration, CLV) from the frozen SHAs; record
   verdict here. Coder numbers are advisory until this passes. — DONE
   (1:00 AM log; verified against frozen fold_results.json).
3. [x] Phase 2 dispatch to agy (same worktree): outcome-anchored
   fair-value head + winner's-curse residual head per Argon, consuming
   phase 1 artifacts; same walk-forward + bars; results memo
   ~/workspace/beezy/modeling-build2-results.md — RESTRUCTURED by
   RUL-20261128: audits A1-A5 first (COMPLETE 1:35 AM), then clean
   rerun; Phase 2 H2 head built only for clean survivor NBA Rebounds
   and REJECTED (2:15 AM log).
4. [x] Iggy verification of phase 2 numbers. — DONE (2:15 AM log;
   verified against clean_rerun_results.json, 0 as-of violations).
5. [x] Refinement loop (max 2 iterations): if a family is near a bar or a
   design question opens, consult Argon/Neon (Gemini web UI, packet
   self-contained, save verbatim to ~/workspace/beezy/argon-rulings/
   BEFORE summarizing), then dispatch the refinement to agy, re-verify.
   Do not tune past a hard kill bar; a killed family stays killed.
   — DONE, 1 iteration used: Neon consult RUL-20261128 (verbatim saved
   before summary) + clean as-of rerun, re-verified. No further
   iteration warranted: Rebounds passes clean, Points/NHL hard-killed.
6. [x] Morning summary memo: ~/workspace/beezy/modeling-overnight-summary-2026-11-28.md
   — plain language first: per family (NHL SOG, NHL Assists, NBA Rebounds,
   NBA Points) the verdict (makes profit / promising but unproven /
   killed), the evidence (CLV, ROI, calibration, n, game days, CIs), what
   the models are, and the decisions waiting for Luc (Stage 2 shadow
   go-ahead per surviving family; recorder resize after the memory
   diagnosis). Then a short chat summary to Luc with the memo linked.

## Parallel lanes (not part of the pipeline, note status in the summary)
- Recorder memory diagnosis: COMPLETE (memo at
  ~/workspace/beezy/recorder-memory-diagnosis-2026-11-28.md). Root cause:
  the startup previous-day finalize loads the whole prior day (~317MB
  JSONL, ~1.8GB parsed) into the 512MB container; follow-up trade pulls
  starve the intake thread pool; idle baseline 225MB; 60s props reload
  transient +103MB. Queues exonerated in v2. Fix v3 built (commits
  5e2d937/a536f43/0695808/10b7257; my suite spot-check green) and DEPLOYED
  as image rfq-recorder-v5-20261128fix3 on Nov 28 ~12:58 AM CT.
  SUSTAINED VERIFICATION PASSED (45-min watch, 152 consecutive chunks,
  no banking gap, processed tracking enqueued, live flow throughout) —
  the first recorder build to survive its startup finalize. Tape clock
  therefore runs from the v5 boot, 12:58 AM CT Nov 28; a clean 24h
  completes 12:58 AM CT Nov 29 if it holds. Caveats for the morning:
  memory climbed to a plateau of ~475-500MiB of the 512MiB limit (caps
  binding, but almost no headroom — the resize question comes back
  with these numbers attached), and the bounded follow-up executor
  sheds a large share of trade-tape follow-ups under load (banked tape
  follow-up coverage is partial in heavy flow, by design).
- Recorder watchdog cron keeps rebooting the recorder on stalls.
- Recorder v2 code still needs pushing to PR #390's branch (needs Luc's
  approval card; do not force it overnight).

## Standing guidance
- Luc (Nov 27, 11:57 PM): search GitHub for resources to leverage whenever a
  step hits a gap (crosswalk tooling, de-vigging/calibration libraries,
  datasets) instead of hand-rolling by default. Vet anything found the same
  way as the named repos: maintenance, license, point-in-time safety.

## Step log
- 11:56 PM CT: program created. Phase 1 agy running since ~11:50 PM.
- 1:00 AM CT: Phase 1 COMPLETE (commits 89e80de, e3c1aad; results memo
  modeling-build1-results.md). All 4 families KILLED under the brief's
  bars. Iggy verification DONE against the frozen fold_results.json:
  transcription faithful, arithmetic consistent (GLM vs calib = GLM vs
  open minus calib vs open, checks to the digit), verdict logic matches
  the brief, garble tests pass in-file for all 4. A from-scratch refit
  was NOT re-run (agy's run OOM'd the dev VM at the end; metrics were
  recomputed from the frozen results file and cross-checked, not
  refit). Key tension for the consult: NBA Points and Rebounds bet rules
  show strongly positive realized CLV (EV-at-close +6.06% [+3.28,+8.84]
  n=34; +8.25% z=4.34 n=92) yet fail the accuracy bars and fire-rate
  bar; NHL SOG and Assists are dead under any reading (no gain,
  negative CLV). Structural fact: the panel's open is a SINGLE book per
  event/player/market (is_open rows), close is the same-day parent-book
  panel near start. Consult pulled forward to before phase 2: do
  Argon's fair-value bars govern a close-prediction model, or does
  Luc's CLV doctrine govern with recalibrated bars?
- 1:10 AM CT: Consult ANSWERED (Neon, chat
  https://gemini.google.com/app/7f2f8db41c93967f; verbatim saved at
  ~/workspace/beezy/argon-rulings/RUL-20261128-close-prediction-grading-verbatim.md).
  Ruling: CLV governs close-prediction promotion; the Stage 1 accuracy
  bars are VACATED for close predictors (they sit at/above the
  clairvoyant oracle ceiling for open-to-close moves) and replaced with
  a 7-layer recalibrated gate table pre-registered for the rerun and
  forward shadow. NHL SOG + Assists stay hard-killed. NBA Rebounds
  advances conditionally on Fold 2 diagnostics. NBA Points is HOLD /
  diagnostic quarantine (Fold 2 already inspected, no retroactive pass).
  Five mandatory audits before phase 2 code, incl. an intraday
  timestamp-leakage check whose fingerprint math matches the observed
  feature gains uncomfortably well. Phase 2 restructured: single
  Open-Bet Outcome-Residual Head for NBA (winner's-curse head is the
  main event at a single-book open); NHL excluded from the open track.
- 1:12 AM CT: Audits + phase 2 dispatched to agy (prediction export
  first, families sequential to avoid another OOM; memo target
  ~/workspace/beezy/modeling-build2-results.md).
- 1:35 AM CT: Audits COMPLETE (commits ede2e6d, ff3c523; memo
  modeling-build2-results.md). Step 0 refit reproduced the frozen
  headlines to the digit. A1 VERDICT: the phase 1 injury join used the
  tip-minus-30min report version, which postdates the open quote on
  ~97.8% of eval rows; 33/34 Points and 83/92 Rebounds fired bets are
  leakage-tainted; Points's entire feature gain lives on leaked rows
  (clean-row gain -0.000029, z=-1.38). Phase 1's NBA CLV was a leakage
  artifact. A2: Points also fails Gate 5 attribution (calib-only ties
  it). A4: Points not clearable (slope CI excludes 1.0, fired-slice
  check fails). A5: Rebounds ECE excess passes (+0.00448 <= +0.005).
  A3: opens are FanDuel ~53%, Fanatics, DraftKings, BetMGM, Caesars.
  Phase 2 head NOT built: zero clean survivors, per the ruling.
- 1:40 AM CT: Clean rerun dispatched (iteration 1): injury features
  joined as of the open (last report version <= is_open_ts), hard
  as-of assert on all features, Fold 2 rerun for the two NBA families
  only, full recalibrated gate grid, Phase 2 head only for a family
  that passes clean. Memo target
  ~/workspace/beezy/modeling-clean-rerun-results.md.
- 2:15 AM CT: Clean rerun COMPLETE (commits 8034691, d330ebe; memo
  modeling-clean-rerun-results.md). Iggy verified against
  clean_rerun_results.json: as-of audit shows 0 violations of every
  kind, 82.2% pre-open injury coverage. NBA REBOUNDS PASSES all 7
  recalibrated gates clean: gain vs open +0.000671 (z=16.9), vs calib
  +0.0000945 (z=7.87), close slope 0.9865, 77 bets at 2.28/wk,
  EV-at-close +5.80% [+1.67,+9.93], prob CLV +1.73pp, ROI +33.05%
  (luck-inflated, do not quote as expectation), Gate 5 marginal EV
  +2.144%. Phase 2 H2 head built for Rebounds and REJECTED: it vetoed
  56/60 Over bets (the profit slice) on a 2022-24 Over penalty; the
  ungated 1pp rule is the Stage 2 shadow candidate. NBA POINTS FAILS
  clean (Gates 2, 5, 6, 7 + A4): dead. NHL verdicts stand.
- 2:20 AM CT: Morning summary memo written:
  ~/workspace/beezy/modeling-overnight-summary-2026-11-28.md. Program
  complete except the 7:30 AM delivery. Decisions teed up for Luc:
  Stage 2 shadow go, recorder resize, Sunday verdict rule + Tier B
  prior (pre-existing), optional NBA Threes test.
- 3:00 AM CT: Advance check verified program completion on disk: all
  memos present (build1, build2/audits, clean-rerun, overnight summary,
  RUL-20261128 verbatim), commits 89e80de/e3c1aad/ede2e6d/ff3c523/
  8034691/d330ebe in ~/workspace/mlb-betting-modeling, no agy/modeling
  process running. Checkboxes updated to reflect completed steps 1-6.
  No next build step exists before the 7:30 AM delivery; nothing
  dispatched, nothing went live.
