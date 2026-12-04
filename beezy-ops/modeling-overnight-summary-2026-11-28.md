# Overnight modeling summary, Sat Nov 28, 2026

## The headline, in plain words

One model makes profit on paper. The other three are killed. Nothing went live overnight: no stakes, no serving changes, no merges.

The survivor is NBA Rebounds, betting early opening lines against a predicted closing line. In the clean backtest it fired 77 bets and beat the closing line by enough that the result is unlikely to be luck. The honest expectation is +5.8% per bet measured against the close. The raw win and loss return was +33%, but that figure is luck-inflated at this sample size and is not the expectation.

Verification status: the numbers below were checked by Iggy against the frozen results files (fold_results.json for Phase 1, clean_rerun_results.json for the clean rerun), with transcription, arithmetic, and gate logic cross-checked. That is an independent check of the reported numbers, not a from-scratch refit. The Phase 1 refit was reproduced to the digit in the audit step (Step 0), and the clean rerun carries a hard as-of audit showing 0 leaked rows.

## Per family verdicts and evidence

### NBA Rebounds: makes profit (paper backtest, clean)

- Verdict: passes all 7 recalibrated gates in ruling RUL-20261128 on the clean rerun. This is the only family cleared to ask for a Stage 2 paper shadow.
- Bets: n = 77 bets over G = 55 game days, 2.28 bets per week, win rate 53.2%.
- Realized CLV: EV at close +5.80%, 95% CI [+1.67%, +9.93%]. Probability CLV +1.73pp, 95% CI [+0.28pp, +3.18pp]. Median close price CLV +7.76% (n = 53).
- ROI: +33.05%, 95% CI [+3.21%, +62.89%]. Luck-inflated; do not quote as expectation.
- Calibration and accuracy: gain vs open +0.000671 nats (z = 16.88), gain vs calibration-only +0.000094 nats (z = 7.87), close-target slope 0.9865, close ECE 0.00234, outcome slope 0.937 with CI [0.770, 1.103].
- Attribution: the 67 bets the full model added beyond the calibration-only control earned +2.144% marginal EV at close, clearing the +2.0% Gate 5 bar.
- Caveats: profit concentrates in Over bets (60 of 77; Overs +7.93% EV, Unders -1.71% EV) and in plus-money prices (62 of 77 above +115). By book, FanDuel supplied 48 bets at +3.95% EV; BetMGM supplied 9 bets at -3.67% EV (small sample, watch only). Volume is thin at about 2.3 bets per week in season.
- The Phase 2 winner's-curse filter built for this family was tested and rejected: it vetoed 56 of the 60 Over bets that carry the profit, leaving 21 bets at -1.09% EV at close and -8.24% ROI. The ungated 1pp rule is the shadow candidate. The filter does not ship.

### NBA Points: killed

- Verdict: fails clean Gates 2, 5, 6, and 7, plus the A4 benchmark check. Dead.
- Bets (clean rerun, 1pp rule): n = 36 bets over G = 34 game days, 1.07 bets per week, win rate 44.4%. That sample fails the Gate 7 minimums (n at least 50, G at least 35).
- Realized CLV: EV at close +5.16%, 95% CI [+2.37%, +7.94%], and probability CLV +2.26pp, 95% CI [+1.05pp, +3.48pp], look positive on their own, but they are not the model's edge: the calibration-only control fired 33 bets at +6.03% EV at close, so the full model trails its own control by 0.87pp, and its 7 added bets earned only +0.556% marginal EV, below the +2.0% bar.
- ROI: -3.39%, 95% CI [-38.49%, +31.72%].
- Calibration and accuracy: gain vs open +0.000384 nats, gain vs calibration-only only +0.000016 nats (below the +0.00005 Gate 2 bar), close-target slope 1.1726, close ECE 0.00135, outcome slope 3.503 with CI [2.641, 4.365], and the fired slice trailed the close by -3.63pp, the stale-line trap signature.
- Its Phase 1 apparent edge was the leakage artifact described below, plus the opening book's own shading.

### NHL Shots on Goal: killed

- Verdict: killed in Phase 1 and confirmed dead under the ruling. No gain over the open and negative closing-line value. It stays eligible only for separate multi-book intraday work, not for opening-line betting.
- Bets (Phase 1 Fold 2, 1pp rule): n = 14 bets over G = 12 game days, 0.39 bets per week, win rate 50.0%.
- Realized CLV: EV at close -1.73%, 95% CI [-7.84%, +4.38%]. Probability CLV -1.22pp, 95% CI [-4.40pp, +1.96pp].
- ROI: -14.58%, 95% CI [-67.57%, +38.41%].
- Calibration and accuracy: gain vs open -0.000008 nats, gain vs calibration-only +0.000024 nats, close-target slope 1.011, close ECE 0.0019. The lockbox also failed on size (G = 7, below the 8 minimum).

### NHL Assists: killed

- Verdict: killed, permanently for this build. The open beats the model outright.
- Bets (Phase 1 Fold 2, 1pp rule): n = 5 bets over G = 3 game days, 0.14 bets per week, win rate 0.0%.
- Realized CLV: EV at close -10.29%, 95% CI [-15.92%, -4.66%]. Probability CLV -3.57pp, 95% CI [-4.95pp, -2.19pp].
- ROI: -100.00% on those 5 bets.
- Calibration and accuracy: gain vs open -0.000176 nats, gain vs calibration-only -0.000093 nats (z = -12.21, the hard-kill trigger), close-target slope 0.970, close ECE 0.0031.

## What almost fooled us

The first build showed two NBA winners. The reviewer (Neon, ruling RUL-20261128) flagged that the injury reports feeding the model were stamped later than the opening lines. The audit proved it: on about 97.8% of covered rows the injury data came from a report published after the open (the join used the report as of 30 minutes before tip, a median of about 19.5 hours after the open), and 33 of 34 Points bets and 83 of 92 Rebounds bets in Phase 1 carried that after-the-fact news. The join was fixed so the model only sees the last report published before each open, plus a hard check that no prior boxscore ends after the open. The clean rerun verified 0 violations across 17,926 Rebounds and 18,407 Points eval rows, with 82.2% pre-open injury coverage. Points died under the clean run. Rebounds survived with its accuracy essentially unchanged.

A grading correction also matters: the original accuracy bars were written for a different kind of model and sat at or above what an oracle that knew the exact future close could achieve, so they guaranteed false kills. The reviewer vacated them for close-prediction models and replaced them with the 7-layer gate table used above, pre-registered for the forward shadow so the next grade cannot be negotiated after the fact.

## What remains unfinished, and why

- Stage 2 shadow for NBA Rebounds: not started. It needs Luc's go-ahead below. Nothing else blocks it.
- Recorder 24-hour tape clock: the clean 24 hours that started at 12:58 AM CT Nov 28 completes at 12:58 AM CT Nov 29 if the recorder holds. It is a waiting item, not a failure.
- Recorder code push: the v2/v3 recorder code is deployed and running, but pushing it to PR #390 still needs Luc's approval card. It was not forced overnight.
- NBA Threes volume test: not run. It is an optional reviewer suggestion, not part of the ordered build, and an earlier program killed Threes as a betting family, so it waits for Luc's call.
- No live step of any kind was taken, by design.

## Recorder memory diagnosis

Status: complete, fix built and deployed, sustained verification passed.

- Root cause: at every startup the recorder loaded the entire previous day's tape into memory to build a derived file. That day was about 317 MB on disk and about 1.8 GB as parsed objects, inside a 512 MB container. Two smaller terms stacked on top: follow-up trade-tape work shared the intake thread pool and starved classification, and the idle baseline was already about 225 MB, with a 60-second index reload adding a transient of about 103 MB. The intake queues were exonerated in v2 (about 11 MB retained).
- Fix: v3 streams the startup finalize, gives follow-ups a bounded separate executor, and caps the unbounded accumulators. Deployed Nov 28 at about 12:58 AM CT as image rfq-recorder-v5-20261128fix3.
- Verification: a 45-minute watch showed 152 consecutive chunks, no banking gap, processing keeping pace, and live flow throughout. It is the first recorder build to survive its own startup finalize.
- Caveat and decision: memory climbed to a plateau of about 475 to 500 MB of the 512 MB limit. The caps hold, but headroom is almost zero. The resize decision is Luc's: move the recorder host from e2-micro to e2-small at about $13.50 per month for real headroom, with the numbers above attached.

## Decisions waiting for Luc

1. Stage 2 shadow for NBA Rebounds (the only surviving family): 14 days of paper grading on live opens under the pre-registered shadow bars, no money. Any live step after that is a separate decision. No other family has a shadow decision, because no other family survived.
2. Recorder resize: e2-micro to e2-small, about $13.50 per month, per the diagnosis above.
3. Recorder code push to PR #390: needs his approval card.
4. Optional: test the identical close-predictor build on NBA Threes as a volume scaler (reviewer suggestion, with the caveat above).
5. Still open from before the modeling work: the Sunday verdict rule for the Kalshi fill test, and the Tier B prior call.

## Detail memos

- Phase 1 results: ~/workspace/beezy/modeling-build1-results.md (superseded for NBA by the clean rerun; NHL verdicts stand)
- Audits A1 to A5: ~/workspace/beezy/modeling-build2-results.md
- Clean rerun: ~/workspace/beezy/modeling-clean-rerun-results.md
- Ruling: ~/workspace/beezy/argon-rulings/RUL-20261128-close-prediction-grading-verbatim.md
- Recorder diagnosis: ~/workspace/beezy/recorder-memory-diagnosis-2026-11-28.md
- Program state: ~/workspace/beezy/modeling-overnight-state.md
