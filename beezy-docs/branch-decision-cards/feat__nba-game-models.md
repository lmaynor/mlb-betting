# Decision card: feat/nba-game-models

Dec 27, 2026. Read-only verification. Nothing was deleted, tagged, moved or pushed on the audited branch.

## Plain language first

This branch is a self-contained research project from Oct 20, 2026: models that try to predict NBA moneylines, spreads and totals, a test of them against the betting market, a "games board" that would show our line next to the market on the website, and the crawler that downloaded the historical game lines. The answer it found was "no edge": the market beat the model on every market. It was never merged, never had a pull request, and its code was never deployed.

The decision: whether to delete it. Almost none of its code is on main (22 of 30 files do not exist there at all). Main does not need the models, but main's own documents and code comments point at this branch by name as the home of the NO EDGE evidence and of the crawler that wrote the historical NBA game-line data. So the sensible move is to keep a permanent pointer (a tag) before deleting the branch name.

## Contradiction with the audit (read this first)

The audit says: "NBA game models and a board that were explicitly never deployed; NBA work continued on other lines." Never deployed: consistent with the branch's own handoff, but I could not check deployment state. "NBA work continued on other lines": true in part. Main has a different NBA game engine (nba/game/, PR #142, Oct 30) and a gated NBA eval adapter (PR #183, Nov 5), and the PR #183 review packet says explicitly that this branch "reached the same NO EDGE verdict on a different feature set". So the conclusion is corroborated, but the branch's code, its research writeup and its crawler are not duplicated anywhere on main. The audit's action (archive as a tag, then delete) is supported; the audit does not mention that main refers to the branch by name in at least four places (see below), which is the strongest reason for the tag.

## Facts

| Item | Value |
|---|---|
| Tip SHA | dc17957d0bf30f62e75cfeee67d1ff439f9af1ed |
| Tip date | 2026-10-20 |
| Commits ahead of origin/main | 5 |
| Merge-base with origin/main | 13fd7d7b6d386814eb4963e0f1faccaa8399e7f5, dated 2026-10-19 |
| Files changed vs merge-base | 30 files, +2681 / -3 |
| PR | none |

Commits: ec28a1da (ML/spread/totals models + BettingPros game-line crawl), a41027f3 (availability ceiling features + injury-bank provisioning notes), 4076cd14 (soft-line audit for spreads/totals), f5d9dabb (games board payload, API route, gated Discord digest), dc17957d (beezy-vip games board tab). None of the five is an ancestor of origin/main (tested).

## What it actually holds (read from the diff and the research doc)

- nba/games/ (12 Python files): bp_games.py (BettingPros game-line crawler), data.py, features.py, models.py, market.py, evaluate.py (walk-forward vs the market), availability.py, soft_lines.py, score.py, board.py, board_post.py (Discord digest, off by default).
- Two test files (tests/test_nba_games.py, tests/test_nba_game_board.py), plus a Jest test and 5 front-end files for a /picks/nba/games board and an /api/nba-games proxy.
- A Flask route /api/public/nba-games and a board reader in mlb/runners/public_api.py and main.py (read-only, labelled unvalidated, no edge or EV fields by design).
- deploy/setup_nba_game_board.sh: would create a Cloud Run job and 3 schedulers. It refuses to run unless CONFIRM_IMAGE_HAS_NBA_GAMES=1 and has a PAUSE=1 mode. Discord posting is off and needs separate secrets.
- docs/analysis/nba_game_models_2026-10-20.md (116 lines): the result. Walk-forward 2021-2025 on 6,604 priced games: market log-loss 0.597 vs model 0.620 on the moneyline; model blend weight about -0.04; flat-stake ROI -5.1% (moneyline), -6.3% (spread), -3.7% (totals) at median price. An availability "ceiling" test narrows but does not close the gap (spread coefficient +0.094, se 0.057, not significant). An addendum on "soft book quotes" reports +7.1% (se 3.4, n=1,889) for spreads at estimated EV >= 4% but the doc itself says this is a LEAD, not an edge, and that stale quotes (not necessarily bettable) drive it; fresh quotes (<= 30 min) show spread +4.4% (se 6.3) and totals -8.9% (se 5.3). I am quoting the doc's numbers; I did not reproduce them.
- A handoff and a solutions doc (docs/solutions/integration-issues/bettingpros-nba-game-lines-not-in-props-backfill.md), plus a CONTEXT.md entry and a small NO_SLOP_CHECKLIST.md addition.

## Already on main?

- Nothing of nba/games/, the board, the route, the deploy script, the research doc, the handoff or the solutions doc exists on main: all 22 files that exist only on the branch were confirmed ABSENT with git ls-tree against origin/main. The remaining 7 files (CONTEXT.md, NO_SLOP_CHECKLIST.md, sport-tabs.tsx, betting-api.ts, multisport-hub.test.tsx, main.py, public_api.py) exist on main in different (later) versions; the branch's edits to them are the board wiring, not present on main.
- Same functionality under another path, partially: main has nba/game/ (singular; PR #142 state-space engine for ML, spread, total; PR #183 gated eval adapter) which is a different codebase with a different feature set, so the models are not duplicated line for line. Main also has /picks/games and /ev/games pages (game-lines board and deep-dive) which cover the "our line vs market" idea for the sports main prices; I did not compare them to this branch's NBA board. The injury bank the branch describes IS on main under a separate path (deploy/setup_nba_injury_bank.sh, nba/data/injury_bank.py, tests/test_nba_injury_bank.py), so that part landed separately and is not in this diff.
- BettingPros NBA game-line crawl: main's mlb_core/odds/bettingpros_games.py has an "NBA" entry in its sport table and its docstring says the NBA copy was written by nba/games/bp_games.py on this branch with the same schema. Whether main's crawler reproduces the branch's NBA data exactly is unproven by me. The historical data itself (the branch says 1,366 days x 3 markets, 475k rows, at Odds/bettingpros_nba_games/ in the data bucket) is in GCS, not in this branch; deleting the branch does not touch it. I did not look in GCS.
- Main references this branch by name: CONTEXT.md (line near 459: "written by nba/games/bp_games.py on feat/nba-game-models"), mlb_core/odds/bettingpros_games.py (docstring), nba/game/market_eval.py (module comment), beezy-ops/argon-packets/pr-183.md and pr-201.md, docs/analysis/game_line_harness_2026-11-04.md, docs/analysis/nhl_game_line_harness_2026-11-05.md and several Argon review packets under beezy-ops. Deleting the branch with no tag leaves those references dangling.

## Registry link

beezy-docs/WORKSTREAMS.md: no row names feat/nba-game-models, nba/games, or "NBA game models" (greps returned no match). The nearest rows are different lanes and I do not link them: OPS-25 (nba-game-line-canary, a bounded live canary at a different location) and RES-42 (NBA event-to-reprice lag). No ID is assigned to this branch; I did not invent one.

## Money-adjacent?

Not on a money path. Verified from the diff: the code is read-only research and display. The route returns a board with `validated: false` and no edge or EV fields; the Discord digest is off by default and gated; the deploy script is guarded (confirm flag, PAUSE mode, scheduler-invoker invoker binding mentioned) and only does anything when a person runs it. No order placement, quoting, risk caps or execution code. Live data spend: the crawler (bp_games) calls BettingPros per day per market and is documented as not scheduled; the board job would read banked odds from GCS. Unproven: nothing was run, and I did not check whether the nba-game-board job or schedulers exist in GCP (the handoff says "NOT deployed"; I did not read GCP).

## Risk of archiving it as a tag

Low. The branch diff is 165,638 bytes, all text: Python, TypeScript, shell, markdown. No data files and no parquet or csv in the file list. A scan of added lines for cloud keys, private-key headers, sk-/ghp_/xox tokens and quoted key/secret/password assignments matched nothing. The files mention the GCP project ID, bucket name and secret names (for example DISCORD_WEBHOOK_CARD_NBA, mlb-gcs-bucket) as identifiers; those names appear throughout main already, and no secret values appear. Nothing here should be kept out of the repository object store.

## The audit's recommendation and my own

Audit: archive the tip as a tag, then delete.

My recommendation: archive as a tag, then delete the branch. The evidence supports the audit. Reasoning: the work reached a clear negative result, is unmerged and unwanted as a product, but it is the only copy of the research writeup (docs/analysis/nba_game_models_2026-10-20.md), the NBA game-line crawler, and the code that main's docs cite by branch name. A tag preserves all of it for about 165 KB.

An alternative for Luc to consider, not my call: land just the two documentation files (the research doc and the solutions doc) on main through a docs-only research PR, so the evidence is readable without checking out a tag. That is a separate piece of work; this card does not do it.

## The one-line action Luc would tap

`git tag archive/feat-nba-game-models-2026-12-27 dc17957d0bf30f62e75cfeee67d1ff439f9af1ed && git push origin archive/feat-nba-game-models-2026-12-27 && git push origin --delete feat/nba-game-models`

(Tag name follows the existing archive/<branch-with-dashes>-<date> convention seen on origin. Local copies of the branch, if any, are not covered.)

## Not checked

- I did not run any test or any code; the "NO EDGE" numbers are the research doc's, not reproduced here.
- I did not check GCP (whether the nba-game-board job, its schedulers or the /api/public/nba-games route exist in any deployed revision) or GCS (whether Odds/bettingpros_nba_games exists and matches the doc's description).
- I did not compare this branch's NBA games board with main's /picks/games and /ev/games pages, or main's nba/game/ engine, beyond file listings and the PR #183 packet's statement.
- I did not verify that main's mlb_core/odds/bettingpros_games.py can reproduce the NBA crawl output exactly.
- I did not read all 30 files line by line; the code description is from file list, commit messages, headers, the research doc and the handoff.
- I did not check local-only same-name branches or worktrees on other machines.
