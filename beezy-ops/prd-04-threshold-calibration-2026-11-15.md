# PRD-04 step a: Beezy Score threshold calibration to replace the officials allowlist — Nov 15, 2026

## Verdict

The allowlist can come out and the Score threshold can carry the volume, but the calibration has to be read on the right scale. The replay is final board state; the ~25/week Luc sees published is a first-sighting (intraday) number, and the gates that published 26 that week replay to only 6 at final state. On a like-for-like final-state basis, **Score 50 in either widened variant reproduces today's volume exactly (6)**. Read literally against 25, the closest single cell is Variant B at Score 40 (32), but that reading mixes states and would publish well above today's volume in practice. The two variants are identical at every threshold from 45 up; they differ only in the 40–44 score band. And the longshot case Luc raised is not gated by the allowlist or the score at all: zero rows at +2000 or longer pass the rest of the stack even with the score floor at zero, because confluence fails first and the 10% EV caps would exclude his example (+20000 against a 2% fair is roughly +302% market EV) at any threshold.

## Data and method (all numbers from runs in this session, Nov 15, 2026)

- Board data: GCS archives `EVSweep/{nba,nhl,nfl}_props/archive/2026-11-{08..14}.json`, pulled fresh today. 14,303 rows. NFL archives exist only on game days (Nov 8, 9, 12), as expected.
- Ledger data: the production picks API via beezy.fyi, system PROPS, paged to completion per day (200-row page clamp), pulled today.
- Gate code: the repo's own `ev.model_picks.qualifies()`, `ev.daily_card.is_official_card_play()` / `build_daily_card()`, `nhl/props/saves_hardening`, at the audit worktree commit 4b5baaa (the code PRD-02 used; PRs #298/#299 touched no gate code). The sweep changes exactly two things, in memory only: `daily_card.CONFLUENCE_MIN_SCORE` (the threshold) and `model_picks.has_measured_signal` (the allowlist variant). No production files were modified. Publication dedupe (max 1 per player, max 2 per game) is the repo's own `build_daily_card()`.
- Timing stage: archived rows carry `mins_to_start` measured at archive capture, after most games have tipped, so the ≥30-minute logging rule cannot be replayed from archives. It is neutralized here (set to 999 in memory), the same treatment as PRD-02, whose funnel counts timing as a logging stage, not a gate. With it left in, every count is zero; with it neutralized, the funnel reproduces PRD-02 exactly (see Sanity).
- State label: every sweep number below is **final board state**. First-sighting state is not replayable for counterfactual gates (the bucket holds no intraday board snapshots; the dated folders hold outlier and grading CSVs). Published-state numbers exist only for the current gates, from the ledger.
- Beezy Score: the gate reads the board-stamped score (`daily_card.parse_beezy_score`, recomputing from the same inputs only when no stamp exists). The score is built from the same three inputs in every market (market edge at 4 points per 1% up to 60, book count up to 20, fair-probability hit points up to 20, with the last two scaled by edge), so one threshold is commensurable across markets by construction. What differs by market is the input distribution: this week NHL shots on goal rows carried the highest scores of any non-allowlist market.

## Sanity (Q5): the baseline reproduces before any variant is trusted

Fresh pulls and a fresh replay in this session reproduce PRD-02's published numbers exactly:

| Check | PRD-02 published | This run |
|---|---|---|
| Ledger officials logged, Nov 8–14 | 26 (0/0/7/5/4/7/3 by day) | 26 (0/0/7/5/4/7/3) |
| Tracked-eligible rows, final state | 1,483 | 1,483 |
| Pass the card gate, final state | 114 | 114 |
| Officials, final state, current gates | 6 | 6 (Nov 11: 3, Nov 12: 1, Nov 13: 1, Nov 14: 1; NBA rebounds 5, threes 1) |

## Q1: Allowlist removed entirely (all other gates unchanged, dedupes applied)

Final board state, officials per week after dedupe (pre-dedupe in parentheses where it differs):

| Score ≥ | Week | Per day (Nov 8–14) | By sport/stat |
|---|---|---|---|
| 40 | 42 (43) | 1, 6, 2, 8, 12, 5, 8 | NHL sog 15, NBA assists 7, NBA rebounds 5, NHL points 4, NBA pra 3, NHL assists 3, NBA points 1, NBA pr 1, NBA threes 1, NFL interceptions 1, NFL rec_yds 1 |
| 45 | 14 | 0, 1, 1, 2, 3, 3, 4 | NHL sog 5, NBA assists 5, NBA rebounds 2, NBA points 1, NBA threes 1 |
| 50 | 6 | 0, 0, 0, 0, 1, 3, 2 | NBA assists 3, NHL sog 2, NBA points 1 |
| 55 | 2 | 0, 0, 0, 0, 1, 1, 0 | NHL sog 1, NBA assists 1 |
| 60 | 0 | all zero | none |
| 65 | 0 | all zero | none |

Notes: NHL saves produces zero officials at every threshold (its rows fail earlier checks this week, as PRD-02 found). The two NFL rows at Score 40 (Stafford interceptions on the legacy empirical engine, Shakir rec_yds on the hierarchical engine) are archive rows; in production `daily_projections` gates hierarchical NFL rows out of the served board entirely, so a production no-allowlist change surfaces NFL only if that serving gate is also revisited.

## Q2: Allowlist widened to fitted-blend markets plus NHL saves

Variant definition: (sport, stat) in `mlb_core/risk/calibration.py` BLEND_C (NBA points, rebounds, assists, threes, pra; NHL sog) plus NHL saves, which keeps its hardening gate. Note BLEND_C includes two fitted weights below the c ≥ 0.08 bar the current allowlist uses (points 0.07, pra 0.05); the variant follows the fitted-weight definition as specified.

| Score ≥ | Week | Per day (Nov 8–14) | By sport/stat |
|---|---|---|---|
| 40 | 32 | 0, 3, 1, 7, 10, 5, 6 | NHL sog 15, NBA assists 7, NBA rebounds 5, NBA pra 3, NBA points 1, NBA threes 1 |
| 45 | 14 | 0, 1, 1, 2, 3, 3, 4 | NHL sog 5, NBA assists 5, NBA rebounds 2, NBA points 1, NBA threes 1 |
| 50 | 6 | 0, 0, 0, 0, 1, 3, 2 | NBA assists 3, NHL sog 2, NBA points 1 |
| 55 | 2 | 0, 0, 0, 0, 1, 1, 0 | NHL sog 1, NBA assists 1 |
| 60 | 0 | all zero | none |
| 65 | 0 | all zero | none |

Variant A minus Variant B is exactly 10 plays, all in the 40–44 score band: NHL points 4, NHL assists 3, NBA pr 1, NFL 2. From Score 45 up the two variants are the same card.

## Q3: Which threshold lands closest to the current published volume (~25/week)?

Two readings, because the target and the replay are in different states:

- **Like-for-like (final state against final state): Score 50, in both variants.** Today's gates replay to 6 at final state and published 26. Score 50 in Variant A and in Variant B also yields 6 at final state, with a wider market mix (assists and sog in, some rebounds out). This is the threshold that holds volume constant while removing the allowlist, assuming the first-sighting dynamic scales roughly as it does today.
- **Literal (final-state count against the number 25): Variant B at Score 40, with 32.** Variant A brackets the target (42 at 40, 14 at 45); Variant B at 45 is also 14. But this reading compares a close-of-day count to an intraday published count: under current gates the published count ran 26 against a final-state 6, so any threshold chosen on this reading would publish materially more than 25 in live running.

The threshold to put in front of Luc: **50** if the goal is today's volume with wider markets; **40 on Variant B** only if he wants the card visibly fuller than today and accepts that the live count will overshoot the final-state 32.

## Q4: Longshots at +2000 or longer

The defined set (rows passing every gate except the allowlist at Score ≥ 40, final state) holds 43 rows. **Rows in that set priced at +2000 or longer on either side: zero.** The longest bet-side price in the set is +199. The power de-vig survival test has no rows to run on; there is nothing to recompute.

Wider scan, so the zero is understood rather than just reported:

- In all 14,303 board rows, exactly 10 carry a bet-side price at +2000 or longer: 9 NHL goals over 0.5 (prices +2000 to +2200, defensemen) and 1 NFL anytime_td. **None of the 10 is even tracked-eligible**: all fail confluence, and all carry a Beezy Score of 0. With the allowlist removed entirely and the score floor set to 0, still zero pass the remaining stack.
- Their claimed market EVs run from −0.3% to +87.4%. That is the phantom-longshot pattern in its pure form: a thin market where one book's price is far from a consensus that barely exists, and the model does not agree with the side.
- The structural point for Luc's example: a 2% fair against a book price of +20000 is a market EV of about +302%. The card gate caps market EV at 10% and the D4 caps cap blended EV at 10%, so that play is excluded by the EV caps at **any** score threshold, allowlist or no allowlist. If that class of play is ever to be reachable, the EV caps are the gates to redesign, and this week's 10 rows are the evidence of what the caps are currently holding back: none of it survives confluence.

## Caveats

- One week, one slate mix. Nov 12 (a heavy NHL night) contributes 12 of Variant A's 42 at Score 40; thresholds will breathe with the slate.
- The first-sighting multiplier for the widened variants is unmeasured. Step b (a shadow week under the new rule) is the honest way to measure it before the threshold is treated as calibrated rather than estimated.
- Environment note: `~/workspace/mlb-betting-main` on disk is at b044e99, not the 5d2dd847 the brief stated. This run used the audit worktree at 4b5baaa, whose gate code is the code PRD-02 verified and which the #298/#299 merges did not touch. No numbers are affected.

---

*Sources: GCS board archives and the production picks API as described above; gate code `ev/model_picks.py`, `ev/daily_card.py`, `mlb_core/risk/calibration.py`, `mlb_core/alerts/beezy_score.py` at 4b5baaa; PRD-02 record `~/workspace/beezy/daily-card-funnel-audit-2026-11-15.md`. Harness and raw results from this run: `/tmp/prd04/replay.py`, `/tmp/prd04/results.json` (ephemeral; the tables above carry the full result).*
