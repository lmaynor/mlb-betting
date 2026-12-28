# Decision card: claude/odds-api-evaluation-YKFJ8

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved, pushed to or merged on the audited branch. Main checked at 6f90a2cc (Dec 27, 2026).

## Notes that differ from or add to the audit

- The audit's one-liner is right about the content (one commit wiring sprint speed into the BATTER_HITS feature builder), but the branch NAME is misleading: nothing in it is about an odds API evaluation. Do not keep it on the strength of its name.
- Contrary to "no consequence either way", one other repo document refers to this commit: `handoffs/scope_stolen_base_model_2026-08-20.md` (on main) says "Commit `4a0545c` already wired it into BATTER_HITS ... This is the direct template to copy." But main's BATTER_HITS builder does not contain that wiring (verified below). The stolen-base builder on main copied the pattern. So that scope document points at a commit that exists only on this branch. This does not change my recommendation, but it is why the tip SHA is worth recording.

## What it is, in plain language

A single May 25, 2026 commit, written by a Claude web session, that adds Baseball Savant sprint speed as a new input to the BATTER_HITS model (batter hit-count prop, log-only). It was never opened as a PR and never merged. Decision: keep as a record or drop. BATTER_HITS has since been tested and has no demonstrated edge, and the file it edits has moved, so I recommend dropping it.

## Facts

- Tip: 4a0545c3267787111d4a6026c6e3d2a76cfe92e5, May 25, 2026 (06:19 UTC), author "Claude".
- Commits ahead of origin/main: 1. Behind: 1684.
- Merge-base: 76fcedd9, May 25, 2026 00:28 CDT.
- Pull request: none (`gh pr list --head`, state all).
- Only branch containing the tip: itself.

## What it holds (diff read)

2 files, +83 / -2:

- `runners/build_batter_hits_features.py` (+82/-2): a new `_load_sprint_speed()` that reads the Savant `sprint_speed` leaderboard, and a join in `build_model_features()`: exact-year match, then prior-year fallback, then league-median fill, producing `sprint_speed_ft_sec`.
- `training/retrain_batter_hits_v1.py` (+1): adds `sprint_speed_ft_sec` to `BATTER_HITS_FEATURES` (takes effect on next retrain).

The commit message claims the leaderboard is already fetched nightly, so no new pipeline work. I did not verify the claim as of May 2026; main has the loader `mlb_core/data/savant_leaderboards.py` today.

## Is any of it on main?

- Neither file exists at those paths on main: both moved to `mlb/runners/build_batter_hits_features.py` and `mlb/training/retrain_batter_hits_v1.py` (pillarize refactor, June 2026), so the diff would not apply as is.
- The BATTER_HITS wiring is NOT on main: `git grep sprint` in `mlb/runners/build_batter_hits_features.py`, `mlb/training/retrain_batter_hits_v1.py` and `mlb/systems/BATTER_HITS_System/` returns nothing. (The BATTER_HITS feature list now lives in `mlb/systems/BATTER_HITS_System/config_batter_hits.py`.)
- The same join DOES exist on main for a different model: `mlb/runners/build_sb_features.py` has `sprint_speed_ft_sec` with the same exact-year, prior-year fallback and median-fill design (shipped Aug 20, 2026, commit d0928e3e, stolen-base model, verdict NO_EDGE, log-only per the handoff). So the idea survives on main in the SB system, not in BATTER_HITS.

## Registry link

No hit for the branch name, "odds-api-evaluation" or "YKFJ8" in `beezy-docs/WORKSTREAMS.md`, `docs/`, `handoffs/` or `CONTEXT.md`. The only repo mention of the commit is the SB scope handoff (`handoffs/scope_stolen_base_model_2026-08-20.md`, section 1e, by SHA 4a0545c). No workstream ID; none invented.

## Money-adjacent?

No. Verified from the diff: feature-engineering and training-contract code for a log-only prop model. No API calls, no credits, no order placement, no deploy scripts. (The branch name mentions "odds api" but the diff has no odds API code at all.)

## Risk of archiving as a tag

- Size: 2 files, about 4 KB of diff; negligible.
- Data files: none.
- Secret-looking strings: none in added lines (pattern scan for cloud keys, private-key headers, `sk_live_`, Slack/GitHub tokens, quoted key/secret/token assignments).
- The commit message carries a claude.ai session URL; harmless but not private-looking data.

## The audit's recommendation and whether evidence supports it

Audit: "Abandon. One feature-builder commit from May 2026." Supported. Added nuance: the SB scope handoff cites the SHA as a template, but the SB system already has its own copy of the join on main, and the BATTER_HITS system is log-only with no demonstrated edge, per `CONTEXT.md` ("Live (log-only, 200-bet gate)") and my notes; I did not re-run any BATTER_HITS evaluation. Adding a feature without held-out CLV evidence would not meet this repo's shipping rules in any case.

## My recommendation: abandon (delete, no tag)

The code is small, easy to rewrite against today's paths, and the SB system on main already holds a working copy of the same join. If Luc wants a pointer for the scope handoff's SHA reference, a tag costs nothing; I do not think it is needed.

## One-line action for Luc

Delete remote branch `claude/odds-api-evaluation-YKFJ8` (no tag).

## Not checked

- Whether the BATTER_HITS model would improve with sprint speed (no model run, no backtest). Unproven either way.
- Whether the May 2026 leaderboard-already-fetched claim was true at the time.
- The Claude web session link in the commit message (not opened).
- Whether a local copy of the branch or a worktree exists on this machine.
- The correctness of the join code beyond reading it (not executed).
