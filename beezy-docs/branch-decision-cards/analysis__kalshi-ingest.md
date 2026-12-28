# Decision card: analysis/kalshi-ingest

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved or pushed on the audited branch.

## Plain language first

This branch is an old working branch from July 2026. Its headline commit is the first version of the Kalshi price ingest (reads Kalshi exchange prices and saves them as a "sharp reference" in the odds history). That ingest is already on main, in a cleaner commit made the same day, and has had later fixes there. The branch also carries earlier bake-off analysis work and a pair of home-run (HR) feature experiments ("Lever B" and "Lever C").

The decision: whether to delete it. The ingest part and the bake-off tooling are on main. The one piece that is not on main is the HR Lever B/C feature code, and that same code also sits on a different branch (analysis/hr-model-bakeoff), which has its own card.

## Contradiction with the audit (read this first)

The audit's one-liner describes this branch as "Kalshi exchange-mids ingest ... plus shared old analysis ancestors" and calls it "early Kalshi mids ingest, superseded". The ingest part is correctly called superseded. But the audit understates what else is in the 8 commits: three of them are HR modelling work (Lever A scorecard, Lever B features, Lever C xHR target). Lever A and the Lever C bake-off candidate reached main through a curated commit; Lever B and the Lever C target-building code did NOT reach main. So the branch is not only "superseded ingest". The audit's action (archive as tag, then delete) is still safe, but its stated reason is incomplete.

## Facts

| Item | Value |
|---|---|
| Tip SHA | 4d77100b94d86e1a68bb69dc33d52c1e678ec5e4 |
| Tip date | 2026-07-23 |
| Commits ahead of origin/main | 8 |
| Merge-base with origin/main | 341788bf7fd020c86c204372f89558fd7ab60f74, dated 2026-07-06 |
| Files changed vs merge-base | 8 files, +1199 / -3 |
| PR | none (`gh pr list --state all --head analysis/kalshi-ingest` returns nothing) |

The 8 commits (oldest to newest): b91fb2d6 HR model bake-off; e4c11e00 all-system model bake-off; 2f64b8f9 bake-off holdout-index fix; f47b578c Lever A (YES/NO side split in the scorecard); 091453b6 Lever B (HR features); 0b83a143 Lever C (xHR target + xhr_poisson candidate); ae969291 CONTEXT.md timestamp; 4d77100b Kalshi ingest. None of the 8 commit SHAs is an ancestor of origin/main (tested for each).

## What it actually holds (read from the diff against the merge-base)

1. Kalshi ingest (commit 4d77100b): mlb_core/odds/kalshi.py (+148, exchange client and parser for the public API at api.elections.kalshi.com/trade-api/v2, no API key; the added text says "we do not place orders here"), mlb/analysis/kalshi_to_history.py (+209, captures active MLB markets into odds_history with book "kalshi" and fair_prob = order-book mid), deploy/setup_kalshi_capture.sh (+82, creates two Cloud Run jobs and 8 scheduler entries per day; only does anything if someone runs it), small edit to mlb/analysis/odds_history.py.
2. Bake-off tooling: mlb/analysis/model_bakeoff.py (+337), mlb/analysis/hr_model_bakeoff.py (+304).
3. HR feature work: mlb/runners/build_hr_features.py (+113: add_lever_b_features with expected plate appearances, top-of-order flag, directional wind using APPROXIMATE park orientations the commit itself says must be verified, arsenal-matchup interactions; build_xhr_target for the expected-HR target) and mlb/training/retrain_hr_v6.py (+3: keeps game_xhr out of the feature set).
4. mlb/analysis/odds_history.py (+6/-2): adds player_id to the dedup keys.

## Already on main?

Part by part, comparing blobs and searching for the same functionality (main's blobs differ for every one of the 8 files, because main moved on; "differs" is expected, so I compared content):

- Kalshi ingest: ON MAIN, in a different commit. 5af8e7bf (2026-07-23, "feat(kalshi): sharp-reference ingest + soft-book +EV scanner + capture jobs") carries mlb_core/odds/kalshi.py and kalshi_to_history.py. The branch's kalshi.py is byte-identical to the 5af8e7bf copy (empty diff). The branch's kalshi_to_history.py and setup script differ from the 5af8e7bf copy only in two series-name lines (the branch writes total_ou / runline; the main copy writes game_total / game_rl, which matches the names the soft-book scanner reads) and two comment lines in the setup script. Main's kalshi.py has since gained 22 lines over the 5af8e7bf copy, and main's setup script has the later run.invoker fix (commit bcd0cfbd). Conclusion: the branch's ingest is an earlier, slightly worse version of what main has.
- Bake-off tooling (commits 1-4): ON MAIN via the curated commit a71c764c (2026-08-16) plus the dedup refactor e28eeef1. main's hr_model_bakeoff.py contains the xhr_poisson candidate (Lever C model side) and the YES/NO scorecard split (Lever A).
- odds_history dedup-key fix: ON MAIN (main's DEDUP_KEYS includes player_id).
- NOT ON MAIN: add_lever_b_features, build_xhr_target, PARK_CF_AZIMUTH, the game_xhr line in retrain_hr_v6 (git grep on origin/main finds none of the first three; game_xhr appears on main only in the consumer code and handoffs). Main's handoff handoffs/handoff_2026-08-16_bakeoff_tuning_cloud_run_job.md says this feature work was deliberately held back on `analysis/hr-model-bakeoff` "until it clears that bar" (bake-off validation).
- Where else the not-on-main part lives: commits 091453b6 (Lever B) and 0b83a143 (Lever C) are both ancestors of origin/analysis/hr-model-bakeoff (tested), so they survive there. Commit 4d77100b (the older ingest) and ae969291 are not on that branch, and are the least valuable ones.

## Registry link

beezy-docs/WORKSTREAMS.md: no row names analysis/kalshi-ingest, kalshi_to_history, hr-model-bakeoff or "Kalshi ingest" (greps returned no match). No ID is assigned to this branch; I did not invent one. Loosely related existing rows I did not link: BNK-14 (Kalshi futures banking) is a different, later pipeline.

## Money-adjacent?

Barely. I verified by grepping added lines: the Kalshi client uses public market-data endpoints only, with no Authorization header, no API key variable and no order or trade calls (the only hit on "order" words is "order book"). The setup script would create Cloud Run jobs and schedulers (a small recurring cost and data-spend surface) but only when run by a person; it was not run by me and the branch cannot trigger it. No execution, quoting or risk-cap code. Unproven: I did not run any of it.

## Risk of archiving it as a tag

Low. The branch diff is 64,101 bytes of text, no data files. A scan of added lines for cloud keys, private-key headers, sk-/ghp_/xox tokens and quoted key/secret/password assignments found no matches. The setup script and one bake-off line contain the GCP project ID and bucket name (concrete-crow-445205-m4); these are identifiers, not credentials, and the same ID appears in many files already on main (for example deploy/*.md). A tag would hold no secrets and add nothing large.

## The audit's recommendation and my own

Audit: archive as a tag, then delete.

My recommendation: abandon (delete), sequenced after the decision on analysis/hr-model-bakeoff. Reasoning: the ingest is on main in a better version; the bake-off tooling is on main; the only not-on-main material (Lever B and C features) is also on analysis/hr-model-bakeoff, and main's own handoff names THAT branch as its home. A tag here would duplicate it. One condition: if Luc decides to delete analysis/hr-model-bakeoff WITHOUT a tag, then tag this branch instead (same commands as below), because it is then the only other copy of the Lever B/C commits. The audit's tag-then-delete is a safe fallback and costs only about 64 KB; I rate it as safe, not necessary.

## The one-line action Luc would tap

Default (abandon): `git push origin --delete analysis/kalshi-ingest`

If hr-model-bakeoff is not being kept (tag instead): `git tag archive/analysis-kalshi-ingest-2026-12-27 4d77100b94d86e1a68bb69dc33d52c1e678ec5e4 && git push origin archive/analysis-kalshi-ingest-2026-12-27 && git push origin --delete analysis/kalshi-ingest`

(Tag name follows the existing archive/<branch-with-dashes>-<date> convention seen on origin.)

## Not checked

- I did not run any code or tests on the branch.
- I did not check whether the Lever B/C features were ever validated; main's handoff says no one-by-one validation had happened as of Aug 16, and I did not look for later work. The all-NO_EDGE bake-off verdict is from the handoff text, unproven by me.
- I did not read the full diff of model_bakeoff.py and hr_model_bakeoff.py line by line, only structure and the features named above; "tooling is on main" rests on file-level comparison and the curated commit's description.
- I did not check whether the Kalshi capture Cloud Run jobs are currently deployed or running.
- I did not check local-only same-name branches, worktrees on other machines, or the contents of the hr-model-bakeoff branch beyond the two ancestor tests.
