# MANIFEST — data extracts in this package

Built Nov 18, 2026 by `build/build_extracts.py` (included under `build/`, with
the full machine-readable build log at `build/build_log.json`). The extracts
are the only data the three jobs read; nothing else needs to be downloaded.

## data/board_panel.csv — 55,446 rows, 36 columns, ~14 MB

**What it is.** Every player-prop board row our system priced between
Oct 17 and Nov 17, 2026, with the production model's probability, the best
Over price on the board, the peer-book median, sharp-book flags, the
production mask's routing for the row, and a settled win/loss outcome where
one could be verified.

**Source.** Re-extracted from the EVSweep board archives in the GCP bucket
`gs://concrete-crow-445205-m4-mlb-data/EVSweep/{nba,nhl,nfl}_props/archive/{day}.json`
(NBA 28 archive days, Oct 20–Nov 17 — no Nov 3 file exists; NHL 32 days,
Oct 17–Nov 17; NFL 14 game days), using exactly the RES-12 Run 2 census
filters (row has a line, a production `p_over_model`, and a `best_over_odds`),
then merged back to the census per-row verdicts in
`~/workspace/beezy/res12-run-outputs/run2/per_row_results.csv`.

- Census reconciliation: 55,446 of 55,446 census rows reproduced;
  55,438 (99.99%) merged to their census routing/stage. The other 8 census
  rows sit under 4 (player, stat, line) keys that appear twice in the census
  itself (NFL anytime-TD, Nov 15) with indistinguishable keys; those keys
  were dropped from the merge and their panel rows carry no census stage.
- Peer fields follow the census's own sourcing: `p_peer_med` = the
  vig-included consensus Over probability where the archive carried one,
  else the archive's market probability; `n_peer_books` likewise.

**Settlement.** Outcomes were settled against the banked box-score masters
in `~/workspace/beezy/p8-screen-cache/masters/` (NBA hoopR mirror, NHL
skater/goalie mirrors, nflverse 2026 + schedules). A row settles only when
the matched game's teams verifiably contain the row's team and opponent:
rows are matched on the game's own date derived from the row's tip time
(NBA mirror dates are the UTC date of tip; the NHL mirror and nflverse use
the local game date; ±1 day fallback), NBA tricodes mapped (PHX→PHO,
NOP→NOR, UTA→UTH). Rows verifying on two dates with different stat lines
(same-opponent back-to-backs) are left unsettled as ambiguous.

- Settled outcomes: **41,107** of 55,446 (74.1%) — NHL 22,369 of 25,096
  (89.1%), NBA 14,923 of 25,242 (59.1%), NFL 3,815 of 5,108 (74.7%).
  Plus 86 NBA pushes (actual recorded, outcome blank by design).
- NBA conflict-dropped as ambiguous: 204 rows.
- Why NBA settles lower: the box-score mirror ends Nov 16, 2026, so board
  rows for games tipping after that (1,612 rows with tip dates ≥ Nov 17)
  cannot settle yet, and the board prices many players who never enter the
  game (no box-score row exists). Unsettled rows are excluded from every
  fit; they are not treated as losses.
- NFL settlement in the Job 2 population is 78.7% (under the pre-registered
  90% floor), so NFL is excluded from the Job 2 fit and that exclusion is
  reported by the script (2,042 stage-3 settled NFL rows excluded).
- Job 2's fit population after all filters: **27,721** settled NBA+NHL
  stage-3 rows (fit window ≤ Nov 3: 16,428; validation ≥ Nov 4: 11,293).

**Trimming.** Only the columns the jobs need were kept (identifiers, prices,
peer/sharp fields, census verdicts, settlement). Dropped from the archive
rows: book-by-book price arrays, alternate lines, timestamps other than tip
time, and display metadata. No rows were trimmed beyond the census filters
and the settlement rules above.

## data/screen_panel.csv — 5,400 rows, ~0.7 MB

**What it is.** The RES-12 Run 3 input panel (RES-09 lineage): settled
out-of-sample player-prop rows with the screen model's probability and the
median-book market probability, game dates Mar 31, 2025 – Nov 16, 2026.

**Source.** `~/workspace/beezy/res12-run-outputs/run3/res12_input.csv`,
renamed only (`league`→`sport`, `p_cons`→`p_mkt`). NBA 3,689 rows, NHL
1,634, MLB 77. Outcomes were settled upstream by the RES-09/RES-12 pipeline;
no re-settlement was done here. Note (also in the README): this panel's
`p_model` is the RES-09 screen model, not the production engine.

## build/

`build/build_extracts.py` is the exact script that produced both extracts
(coordinator-side only; the jobs never call it), and `build/build_log.json`
is its full log: archive files used per sport, census reconciliation counts,
and settlement counts by sport and method.
