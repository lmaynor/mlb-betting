# Decision card: feat/confidence-gated-engine-eval

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved or pushed on the audited branch.

## CONTRADICTS THE AUDIT (read this first)

The audit says this branch holds a "finished methodology record" that "never landed" and needs a tag to be preserved. That is not what the PR record shows. **PR #196 was closed on Nov 5, 2026 by Luc, with the comment "Superseded: split by concern ... Replacements: #197 (infra), #198 (NFL), #199 (NBA)." All three replacements merged on Nov 7, 2026 and their merge commits are ancestors of origin/main.** The protocol code, the leak tests, the verdict docs and the result JSON are on main under split paths. I compared the result numbers cell by cell (below): they are identical. The Dec 27 premise check filed this branch under "genuinely unmerged (PR closed)"; that was true of the PR and wrong about the work.

## Plain language

What it is: a research study that asked "does the NFL / NBA game model beat the closing line when it is confident?" It fixed the testing rules in code before looking at any outcome, ran the model on 2021-2023 to set thresholds, then scored 2024-2025 once. The answer was no for NBA, inconclusive for NFL, and no data leakage in either replay.

The decision: whether to keep this branch. It is the original single-PR version. Luc split it into three smaller PRs the same night, and those are on main. So the branch is a redundant copy of work that already landed.

## Facts

- Tip: 95e9073e1492c0ab116ce9b24dbf9c5f72c31e74, dated 2026-11-05.
- Commits ahead of origin/main: 2 (c7cfbbd7 protocol commit "before any outcome is scored", 95e9073e results, doc, CONTEXT entry). Merge-base 273cdf6a, dated 2026-11-05.
- Diff vs merge-base: 18 files, +6,711 / -14. About 631 KB across the changed blobs (whole-file sizes, so an upper bound on what a tag would add).
- PR: #196, CLOSED unmerged Nov 5, head equals tip. Superseded by #197 (merge 0712598a), #198 (merge 955b893d), #199 (merge ddd46c23). I confirmed all three merge commits are ancestors of origin/main with `git merge-base --is-ancestor`.

## What it actually holds (from the diff, not the audit's one-liner)

- `mlb_core/eval/gating.py` (+365), `gated_run.py` (+143), `garble.py` (+54): a closed family of 6 gates (EDGE, SD, AGREE, PHASE, DQ, COMBO), one dev-quantile threshold each, a dev screen, held-out scored once (a lock file refuses a second look), Holm plus a date-clustered max-T sign-flip over the whole family, and a post-kickoff garble leakage test.
- `nfl/game/leak_check.py`, `nba/game/leak_check.py`: leakage tests for the two replay loops. `nba/game/market_eval.py`, `nfl/game/market_eval.py`, `nba/game/evaluate.py`: additive export of confidence inputs.
- `tests/test_gated_eval.py` (+344): protocol statistics (planted signal found, null world has no winner), pre-registration guards, injected-leak power tests.
- `docs/analysis/confidence_gated_engine_eval_2026-11-05.md` plus a results folder: dev and held-out JSON and reports, frozen thresholds, garble results, held_scored.lock. The doc is the combined NFL+NBA write-up.
- `CONTEXT.md`: 2 added lines.
- Verdict recorded in the branch: 0 of 29 cells pass the dev screen, 0 positive held-out log-loss gain, max-T adjusted p = 1.0 everywhere; NBA = NO, NFL = INCONCLUSIVE.

## Is any of it already on main?

Yes, all of it, split across sport paths. Blob comparison at origin/main vs the branch tip, per changed file:

- Byte-identical on main: `mlb_core/eval/garble.py`, `nba/game/leak_check.py`, `nba/game/market_eval.py`, `nfl/game/leak_check.py` (4 files).
- Differ on main (expected, they were refactored in the split): `gating.py` and `gated_run.py` (made sport-agnostic: `PHASE_MIN` dict and sport-specific loader removed, replaced by a `GatedSource` adapter and a `phase_min` argument; docstring and naming changes only in the sampled diff), `nba/game/evaluate.py` and `nfl/game/market_eval.py` (a local variable rename `engine` to `nba_engine` / `nfl_engine`), `CONTEXT.md` (main has per-PR entries instead).
- Differ by path: the combined doc and result folder. Main has `docs/analysis/nba_confidence_gated_eval_2026-11-05.md`, `nfl_confidence_gated_eval_2026-11-05.md`, a shared `gated_eval_methodology_2026-11-05.md`, and per-sport result folders with dev_results, held_results, garble_results, frozen, held_scored.lock and reports.
- `tests/test_gated_eval.py` is absent on main; replaced by `tests/test_gating_core.py`, `tests/test_nba_gated_eval.py`, `tests/test_nfl_gated_eval.py`.
- Result equivalence, checked by loading the JSON: all 21 dev cells for NBA and all 21 for NFL are equal to the branch's corresponding cells; all 42 held-out cells in main's two per-sport files (the 29 gate cells plus the ungated NONE control cells) are equal to the branch's corresponding cells. Verdicts match (NBA NO, NFL INCONCLUSIVE, 0 survivors). One real difference: the branch ran the max-T penalty over one family of 29 cells; main runs it per sport (15 and 14). Both give 0 survivors and no positive held-out gain, so no conclusion changes. The only thing not preserved on main is that exact 29-cell max-T number.

## Registry link

I searched beezy-docs/WORKSTREAMS.md for "confidence-gated", "gated eval" and "#196/#197/#198/#199": no row names this branch or its PRs. The only related text is in MOD rows that reuse the same garble leakage test (a MOD-58 NBA frozen-model row mentions "garble leakage test PASS"). The results are recorded in main's docs and in CONTEXT.md lines for "Gated-eval core", "NFL gated eval" and "NBA gated eval", not in the registry. I did not invent an ID.

## Money-adjacent?

No. I read the added lines: research and evaluation code only (scoring a model against closing lines). The one added line that mentions flat-stake ROI is a metric description in a docstring. No order placement, no Kalshi or exchange code, no stake sizing used by a live path, no env flags, no deploy files. The PR body says research only, nothing deployed, no serving engine changed. I did not run any of the code.

## Risk of archiving it as a tag

- Size: about 631 KB of changed blobs at most; most of it is two result JSONs (about 2,500 lines each). Much of the object data already exists in the repo via main's per-sport copies, so a tag adds little. Not measured exactly.
- Secrets: a regex scan of all added lines (cloud keys, private-key headers, sk_live, Slack and GitHub tokens, quoted api_key/secret/token strings, Discord webhook URLs) found nothing. Regex only, not a full audit.
- Redundancy risk: a tag would preserve a copy of work already on main, plus the single combined 29-cell run.

## The audit's recommendation, and whether the evidence supports it

Audit: "Archive the tip as a tag, then delete. A finished methodology record (protocol plus verdicts); the tag preserves it."
Evidence: partly. The record is real, but it is already preserved on main (protocol, verdicts, result numbers, tests). The premise that the tag is the only copy is false.

## My recommendation: abandon (delete the branch, no tag needed)

Reasoning: every result cell is byte-equal on main, the verdicts are documented, and the code and tests are on main in refactored form. PR #196's description and Luc's close comment preserve the combined 29-cell headline. The sole loss is the combined max-T number across 29 cells, which changed nothing. One caution: Luc's Nov 5 close comment says "This branch is kept, not deleted." That was a same-night instruction while the replacements were open; the replacements merged two days later. If Luc wants zero loss anyway, a tag is cheap, but I do not see a reason.

## The one-line action Luc would tap

Delete branch `feat/confidence-gated-engine-eval` (no tag): `git push origin --delete feat/confidence-gated-engine-eval`

## Not checked

- I did not run the tests or re-run the evaluation; "identical results" means identical numbers in the committed JSON, not a recomputation.
- I did not diff the refactored `gating.py` / `gated_run.py` line by line for hidden behaviour changes beyond the diff head; the PR #197 to #199 reviews are the authority on that.
- I did not verify the audit's other claims about this branch, or whether any local-only commits exist on a same-named local branch.
- I did not check whether the results are cited elsewhere (for example in Neon or Argon rulings stored outside this repo).
