# Decision card: feat/nba-skewed-points-marginal

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved or pushed on the audited branch.

## CONTRADICTS THE AUDIT (read this first)

The audit says this branch holds "a real model artifact ... that never landed" and recommends a tag to keep it "revivable." That is wrong. **PR #189 was closed on Nov 6, 2026 as "Superseded by PR #207", which merged (merge commit e46ce2c2, an ancestor of origin/main).** The closing comment says #189's complete change set, including the PR #191 review fixes at this branch's tip 8f33e83, was re-landed on a replacement branch off current main, with the test and code files "byte-identical." I verified it independently: every one of the 154 non-blank lines this branch adds to `ev/daily_projections.py` is present on main, and `tests/test_nba_skewed_points.py` and `nba/props/engine_eval.py` are byte-identical on main. The Dec 27 premise check filed this as "genuinely unmerged (PR closed)"; true of the PR, wrong about the work.

## Plain language

What it is: a change to how NBA player points over/under probabilities are priced. Instead of a symmetric bell curve it uses a right-skewed shape (three times the threes made, plus the non-three points), with guards that fall back to the plain bell curve on bad inputs. It has a kill switch, NBA_SKEWED_POINTS (accepts 0, false, no, off, empty).

The decision: whether to keep this branch. The code is already on main through the replacement PR #207, because the original PR could not be merged from the automation environment (a CONTEXT.md append conflict). The branch is a leftover original.

## Facts

- Tip: 8f33e83b7d98afdd5ca46a801a6964f4dcbe14d7, dated 2026-11-06.
- Commits ahead of origin/main: 2 (554cc032 the feature, 8f33e83b the four PR #191 fixes). Merge-base 273cdf6a, dated 2026-11-05. The branch is 1,293 commits behind main.
- Diff vs merge-base: 4 files, +463 / -9 (`CONTEXT.md` +9, `ev/daily_projections.py` +178/-, `nba/props/engine_eval.py` 1 line, `tests/test_nba_skewed_points.py` +283).
- PR #189: CLOSED unmerged. Replacement PR #207 (head `feat/nba-skewed-points-marginal-v2`) MERGED Nov 7, 2026, merge e46ce2c2, ancestor of main (verified). Related: PR #191, a docs-only held-out verification of #189, MERGED Nov 7 (merge 3a1411fd, ancestor of main); its doc `docs/analysis/nba_skewed_points_verification_2026-11-05.md` is on main. PR #186 (joint game simulator, source of the calibration study) merged Nov 5.

## What it actually holds (from the diff)

- `ev/daily_projections.py`: skewed points marginal built from the player's threes projection (mu3, sd3) and the non-three residual; `nba_points_skew_cdf`, `p_over`, `proj_range` and a pmf helper route through it; refusal rules return the exact Normal (non-finite or non-positive inputs; residual mean below 5% of mu; variance split below 35% of the residual mean; lines below mu minus 1 sd); points rows carry mu3/sd3; `nba_skewed_points_enabled()` kill switch, default ON.
- `tests/test_nba_skewed_points.py`: 20 tests (per the PR comment) including the NaN guard, residual-floor refusal, low-line guard and kill-switch parsing.
- `nba/props/engine_eval.py`: a 1-line change. `CONTEXT.md`: one new section.
- Evidence claims in the branch's comments (agent's and Argon's, not re-run by me): the clean split gains about +0.0055 to +0.0069 log score on held-out player-games; the degenerate ladders it deletes lost -0.0058 to -0.0101.

## Is any of it already on main?

Yes.

- Byte-identical blobs on main: `tests/test_nba_skewed_points.py`, `nba/props/engine_eval.py`.
- `ev/daily_projections.py` differs only because main moved on (a 484-line / 19-line drift from other work, for example engine ids, NHL trained-model labels, PRD-04 blend table). My line-presence test: all 154 added lines in the branch's diff exist verbatim in main's file. Main has the kill switch at `nba_skewed_points_enabled` reading `NBA_SKEWED_POINTS`, default "1", off on `0/false/no/off/""`.
- `CONTEXT.md`: the same section is on main as "## 27" (the branch has it as "## 26", the renumbering the #207 comment describes; the number "26" on main is the NHL section from PR #201).
- Caveat: a later registry row (MOD-04 cluster (d), "points NegBin ships over Skew-Normal on synthetic sanity", Nov 25) shows the NBA points shape was later revisited. I did not check which pricer is live now or whether the skew path is still the one serving. That does not change the archive decision, since the branch has no content main lacks.

## Registry link

Searched beezy-docs/WORKSTREAMS.md for "skew", "#189", "#191", "#207", "NBA_SKEWED": no row names this branch or its PRs. The nearest rows are MOD-04 (point (d) scoring clusters, mentions Skew-Normal and NegBin for points) and MOD-03(d) (NBA points feature research); I did not confirm either is the same work. No ID invented. The record lives in CONTEXT.md section 27 and the verification doc on main.

## Money-adjacent?

Yes, adjacent but not an order path. It changes how NBA points prop probabilities are priced in `ev/daily_projections.py`, which feeds the props board and tracked picks (probabilities, edge, and so who gets surfaced). I read the diff: no order placement, no Kalshi/exchange execution, no stake sizing, no network or GCS writes added. Because the code is already on main and defaults ON, any pricing effect is already live or already decided; archiving or deleting this branch changes nothing. Whether the live default should stay ON is a separate question I did not evaluate.

## Risk of archiving it as a tag

- Size: tiny. Only the two commits' objects; changed files are about 527 KB whole-file but nearly all of that object data exists on main already. Not measured exactly.
- Secrets: regex scan of added lines found nothing (cloud keys, private-key headers, sk_live, Slack/GitHub tokens, quoted key/secret/token strings). Regex only.
- Redundancy: a tag would store a copy of code that is already on main, minus the later drift.

## The audit's recommendation, and whether the evidence supports it

Audit: "Archive the tip as a tag, then delete. A real model artifact that never landed; the tag keeps it revivable."
Evidence: does not support it. The artifact landed through #207; the tag would be redundant.

## My recommendation: abandon (delete the branch, no tag needed)

Reasoning: nothing on the branch is missing from main (code lines 154 of 154 present, tests identical), the replacement merge commit is on main, and the review/verification trail (#189 comments, #191, the verification doc) is preserved on GitHub and in main. The only history lost is the branch's own two-commit authorship trail, which PR #207's body and the closed PR #189 keep.

## The one-line action Luc would tap

Delete branch `feat/nba-skewed-points-marginal` (no tag): `git push origin --delete feat/nba-skewed-points-marginal`

## Not checked

- I did not run `tests/test_nba_skewed_points.py` or any pricing code; "byte-identical" and "present on main" are file and line comparisons.
- I did not verify the held-out log-score numbers; they come from the PR comments and the #191 verification doc.
- I did not check what NBA points pricer is currently serving or whether the skew path is still the live default after later MOD-04 work.
- I did not read PR #207's own diff beyond confirming the merge commit is on main and the blobs match.
