# NHL SGP line-mates build: done, one push blocked on an approval click

**Bottom line:** The full fix Luc approved is built and verified. PR-A (suppression) is open as **PR #248**. PR-B (the real fix) is complete, committed, and its nightly jobs are already provisioned and proven in Cloud Run, but the PR-B push itself is blocked: the GitHub connector's egress approval card timed out three times (nobody clicked it), so the branch is not on GitHub yet. The one remaining step is at the end of this file. Everything else, including the live-data proof that both engines now emit only true same-line pairs, is done.

Code authorship: **agy (gemini-3.8-flash-high, via agy-coder) wrote all implementation code in both PRs.** No quota fallback was used anywhere. My direct edits were two small cleanups in `ev/odds_board.py` (a simplified cache-TTL check and collision-safe annotation keys, noted below). I reviewed every diff line by line and ran all verification myself.

---

## PR-A: PR #248 (open, awaiting Luc's merge)

https://github.com/lmaynor/mlb-betting/pull/248 — branch `fix/sgp-suppress-bad-nhl-shapes`

- `nhl_goal_ast_vs_pts` removed entirely (archetype definition and generation) from `ev/sgp_book_pricer.py`, `ev/sgp_proxy_builder.py`, and `beezy-vip/lib/odds-screen.ts`. That shape paired a player's own Over 0.5 Goals with his own Over 0.5 Assists and sold it as a combo.
- `nhl_linemate_pts_stack` generation deleted in both engines. The archetype constants stay in both tables so PR-B can re-enable the shape against real data. No relabel-and-keep: while it was disabled, the product showed nothing rather than a false claim.
- The fiction test `test_build_sgp_proxy_teammate_stacks` is replaced by `test_nhl_sgp_shapes_suppressed`; the two TS twin tests became suppression guards.
- Verification (my runs): `tests/test_sgp_book_pricer.py` 24 passed; jest `tests/odds-screen.test.ts` 54 passed; `npx tsc --noEmit` clean; grep confirms zero `nhl_goal_ast_vs_pts` references left in `ev/`, `beezy-vip/lib/`, `scripts/`.
- Other sports and other NHL archetypes untouched.

## The redirect: the goalie-starters source does NOT carry lines

Luc's challenge ("We should have line mate in NHL data right. Wherever we got the goalie starters from") was investigated before building deeper. **Branch taken: the shift-chart plan proceeded as briefed.** Evidence:

- Confirmed goalie starters come from the **RotoWire NHL lineups page** (`rotowire.com/hockey/nhl-lineups.php`), scraped by `nhl/data/rotowire_lineups.py` under the verbal-agreement access (one request per refresh). The pipeline already banks confirmed goalies, power-play units, and injuries from it; the `nhl-lineups-refresh` job runs every 30 minutes.
- **That page carries no even-strength lines.** I captured the raw text-node stream live (1,232 nodes, Nov 13 ~00:05 CT). Per team, the stream is exactly: goalie name, status, "POWER PLAY #1" (5 skaters), "POWER PLAY #2" (5 skaters), "INJURIES", then the next team. No forward lines, no defense pairs, anywhere on the page. The parser's per-player position tags inside the PP units are grid artifacts (forwards tagged LD/RD); unit membership is reliable, positions are not.
- RotoWire's power-play units are real and already banked, but power-play units are out of scope for this build by the brief (a separate labeled archetype is a later decision). No reconciliation sample was possible: only one source carries even-strength lines, and it is the shift charts. The banking spec did not change.

## PR-B: the real fix (committed locally, push blocked)

Branch `feat/sgp-real-linemates`, local commit `ec92be8`, worktree `~/workspace/mlb-betting-sgp-lines`. 12 files, 1,869 insertions. Contents:

1. **Shift-chart banking** — `nhl/data/shiftcharts_bank.py` (new). Mirrors the repo's PBP banking pattern, reuses the `StatsClient` from `nhl/data/toi_splits.py` with its existing 1.0s pacing untouched. Sink: `NHL/raw/shiftcharts/<game_id>.json.gz` (the `raw_shiftchart_key` helper was added to `nhl/data/settings.py`).
2. **Lines builder** — `nhl/data/lines.py` (new). Reuses `toi_splits` (`shifts_frame`, `roster_frame`, `timeline`, `anchor_to_pbp`) to accumulate shared 5v5 seconds per skater pair over each team's trailing 10 games, then derives lines greedily: forward trios seeded by a pair with at least 900s shared, third member at least 600s summed against the pair, leftover pairs at 1800s, max 4 forward lines; defense pairs at 1200s, max 3. Identity is NHL player ids via PBP `rosterSpots`. Publishes a versioned artifact to `NHL/lines/lines_latest.json` plus a dated copy. Even-strength only.
3. **Board annotation** — `ev/odds_board.py`. NHL rows get a `line_id` at board production (TTL-cached artifact load, fail-closed). Matching is exact on (team, player_norm) when the row carries a team; a unique-name fallback fills the team only when the row has none, and never overwrites a hint. A name key claimed by two different lines annotates nothing. This matters in practice: Vancouver has two players named Elias Pettersson (center, id 8480012; defenseman, id 8483678), and his board row now correctly gets no line rather than a guessed one.
4. **Engine restriction** — both engines collect only points-0.5 skaters whose row has a truthy `line_id`, group by `line_id`, and emit all unordered pairs inside a group. Legs ("each 1+ point"), the copula pricing (rho 0.32), the EV screen, and deeplinks are unchanged. `BoardRow` in the TS port gained `line_id?: string | null`.
5. **Tests rewritten on real lines** — both suites use the same fixture from the real artifact (EDM game `nhl:2026-10-30:EDM@CGY`): McDavid, Draisaitl, and Podkolzin carry `EDM-F1`; Nugent-Hopkins carries `EDM-F2`; Hyman carries no line. Both engines must emit exactly the three pairs inside EDM-F1 and nothing involving Hyman or Nugent-Hopkins. The Draisaitl + Hyman pair from the diagnosis is now impossible by construction.
6. **Nightly wiring** — `deploy/setup_nhl_lines_jobs.sh`, modeled on `deploy/setup_nhl_jobs.sh` with the branch-tagged image note from the ladder-sink script. Jobs `nhl-shiftcharts-bank` (13:00 UTC) and `nhl-lines-build` (13:30 UTC), after the 12:30 UTC NHL refresh, with the scheduler-invoker `run.invoker` binding; the repo's deploy IAM contract tests cover it (86 passed).

### Backfill and builder coverage (real numbers)

- **Backfill:** the trailing-10 window was 180 games by run time (the Nov 12 slate had landed). **130 banked, 50 missing, 0 failed.** All 50 missing are Oct 22–29, 2026 games where the NHL stats API itself returns an empty shift payload (`{"data": [], "total": 0}`, verified directly against the API; it is not pagination and not our client). Every team has at least 6 of its 10 window games usable; 20 teams have 8 or more. The nightly bank retries missing games and writes nothing for them, so the mirror self-heals if the NHL backfills that week.
- **Builder:** 130 games used, 50 no-chart, 0 no-PBP. Artifact as of 2026-11-11: **228 lines (130 forward, 98 defense), 567 players indexed, 33 team keys.** The 33rd key is a PBP abbreviation quirk: Utah appears under both ARI and UTA keys, each carrying real derived lines.

### Worked example, traced to shift data

Edmonton's first line in the artifact is **EDM-F1: Connor McDavid + Leon Draisaitl + Vasily Podkolzin.** Over Edmonton's 9 usable window games, McDavid and Draisaitl shared **6,608 seconds** of 5v5 ice, the seed pair; Podkolzin cleared the third-member bar against them. EDM-D1 is Ekholm + Bouchard at **8,123 seconds** shared. Zach Hyman appears in **no** derived Edmonton line: his shared 5v5 time in the window does not clear the thresholds, so the builder fails closed and he simply cannot be paired. Under the old code he was half of the flagship "LINEMATE PTS" candidate.

### Live-board proof

Against tonight's real board (195 NHL rows) and the real artifact:

- 167 of 195 rows annotated with a line; 42 of the 52 points-0.5 rows carry one.
- The Python engine emitted 17 linemate candidates; **every pair shares exactly one line id, zero cross-line violations** (for example VGK-F1 Barbashev + Stone; the NSH-F1 triangle O'Reilly / Stamkos / Bourque; NYR-D1 Fox + Gavrikov).
- The TypeScript engine, run over the same annotated board, produced **the identical set of 17 pairs**. The two engines agree on real data, not just on the fixture.

### Test evidence (my runs, PR-B branch)

- Python, all touched areas: **249 passed** across `test_sgp_book_pricer`, `test_sgp_harvest`, `test_sgp_proxy_scanner`, `test_kalshi_sgp_rho`, `test_odds_board`, `test_game_odds_board`, `test_nhl_lines`, `test_nhl_shiftcharts_bank`, `test_nhl_toi_splits`, `test_rotowire_lineups`, `test_nhl_ingest`, `test_deploy_scripts_iam`.
- beezy-vip jest, full suite: **78 of 78 suites, 1,204 passed + 7 skipped = 1,211 total**, matching the baseline exactly; no timing flake appeared this run.
- `npx tsc --noEmit`: clean.

### Provisioning: done and proven, with one workaround to know about

- Branch-tagged image built: `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:sgp-lines-20261112` (Cloud Build `9bef9a7f`, SUCCESS).
- Both Cloud Run jobs created pinned to that image, both `run.invoker` bindings granted, both schedulers created and enabled (13:00 and 13:30 UTC daily).
- Both jobs were executed once and **succeeded** (`nhl-shiftcharts-bank-7kf4x`, `nhl-lines-build-pk855`). The lines job republished `NHL/lines/lines_latest.json` itself at 2026-11-13T09:37:50Z (130 games, 33 teams, 567 players), so the nightly chain is live, not just defined.
- Workaround: `deploy/setup_nhl_lines_jobs.sh` could not run end to end because its opening service-account describe call times out against `iam.googleapis.com` through the VM egress proxy (300s read timeout, three attempts; every other Google API, including Cloud Run, Scheduler, Cloud Build, and GCS, answered in seconds). The service account demonstrably exists (every NHL job runs as it), so I ran the script's own gcloud commands directly, with identical flags. The script is in the PR and should work from any healthy network; after PR-B merges and a main image roll runs, repoint the two jobs at the untagged feeds image (the jobs currently pin the branch tag on purpose, per house convention).

### Merge sequencing

PR-B follows PR-A and re-enables what PR-A disables, with real data. Merge PR-A (#248) first. PR-B was branched off main before PR-A, so the teammate sections of `ev/sgp_proxy_builder.py`, `beezy-vip/lib/odds-screen.ts`, and the two test files will conflict when PR-B is merged after PR-A. Resolution: keep PR-A's `nhl_goal_ast_vs_pts` removal (PR-B's branch still generates that shape, because it predates PR-A) and keep PR-B's line-restricted linemate generation. Nothing else overlaps. Note the NHL odds board being produced by main's code does not emit `line_id` until PR-B merges, so the linemate stack stays dark in production until then, which is the honest interim state PR-A created.

---

## The one remaining step (blocked on an approval click)

The PR-B push failed three times with `approval_expired` from the GitHub connector: each attempt raised an egress approval card and the card timed out unapproved. The action was not performed; the branch is not on GitHub. To finish:

1. Approve the GitHub connector card when it appears (or tell me to retry), then push the 12 files of local commit `ec92be8` from `~/workspace/mlb-betting-sgp-lines` to branch `feat/sgp-real-linemates` in `lmaynor/mlb-betting`.
2. Open the PR against main with the body below. Leave it unmerged; Luc merges.

### PR body (ready to paste)

Title: `NHL SGP: real even-strength lines for the linemate stack`

Body:

> Backs `nhl_linemate_pts_stack` with derived even-strength lines instead of top-probability teammates.
>
> - `nhl/data/shiftcharts_bank.py`: nightly bank of NHL shift charts to `NHL/raw/shiftcharts/<game_id>.json.gz` (trailing-10-games-per-team window, reuses toi_splits StatsClient pacing). Backfill: 130 of 180 window games banked; the 50 missing are Oct 22–29 games the NHL stats API itself returns empty for (retried nightly).
> - `nhl/data/lines.py`: shared 5v5 TOI pair graph via `toi_splits.timeline`, greedy forward trios + defense pairs, publishes a versioned artifact to `NHL/lines/lines_latest.json` (130 games, 228 lines). Even-strength only; power-play units are out of scope.
> - `ev/odds_board.py`: annotates NHL board rows with `line_id` at board production (same (team, player_norm) resolver as the confirmed-goalie join; ambiguous name keys fail closed).
> - Both SGP engines restrict `nhl_linemate_pts_stack` to skaters sharing a `line_id`; legs, copula rho 0.32, EV screen and deeplinks unchanged. Cross-checked on the live board: both engines emit the identical 17 same-line pairs, zero cross-line.
> - `deploy/setup_nhl_lines_jobs.sh`: `nhl-shiftcharts-bank` (13:00 UTC) and `nhl-lines-build` (13:30 UTC) Cloud Run Jobs + schedulers. Already provisioned pre-merge on the branch-tagged image `sgp-lines-20261112` and executed successfully; repoint at the untagged image after the first main roll.
>
> Follows PR-A (#248, suppression): this re-enables the linemate archetype with real data. Merge after PR-A; the teammate sections of `ev/sgp_proxy_builder.py`, `beezy-vip/lib/odds-screen.ts` and the two test files will conflict. Resolution keeps PR-A's `nhl_goal_ast_vs_pts` removal and this branch's line-restricted linemate generation.
>
> Verification: 249 Python tests across the touched suites; beezy-vip jest 78/78 suites (1,211 tests); `tsc --noEmit` clean. Full build report: `~/workspace/beezy/sgp-linemates-build-2026-11-12.md`.
