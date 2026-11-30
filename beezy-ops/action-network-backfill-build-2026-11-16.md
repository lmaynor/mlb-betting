# BNK-11 — Action Network harvest: build + backfill memo

**Status at 2026-11-16 ~03:50 CT:** the harvest is built, proven, and banking.
As of the coverage snapshot (09:40Z): **~65,500 normalized parquet partitions
and ~15.5M rows banked across 14 leagues**, raw gzipped JSON banked first for
every partition (~73,000 raw partitions). NBA 2026-27, the NBA proving window,
NHL 2026-27, NHL 2025-26 first half, NHL 2024-25 first half, NCAAB 2026-27 to
date, all six soccer competitions' current-season game lines, and NCAAW
2025-26 game lines are **complete**. The remaining GCP shards (NBA 2025-26 /
2024-25 remainders, NHL second halves, NFL, NCAAB history, NCAAF, MLB, WNBA)
are mid-range and keep running under the execution chainer with the ETAs
below. One shard (NBA b3) is stuck and flagged. The PR is staged but not yet
pushed — connector write approvals time out on this subagent surface (see
Follow-ons); the parent lane has the exact push steps.

Storage: `gs://concrete-crow-445205-m4-mlb-data/Odds/actionnetwork_{league}/{market}/{date}.parquet`
with raw at the same key as `.json.gz`; checkpoints at
`Odds/actionnetwork_{league}/checkpoints/{shard}.json`. Spike: BNK-10
(`action-network-discovery-2026-11-16.md`).

## What was built

Repo `lmaynor/mlb-betting`, worktree `~/workspace/mlb-betting-bnk11`, branch
`feat/bnk-11-action-network-backfill` (4 local commits, off main):

- `nba/odds/action_network.py` — client + normalizers. One customPickType per
  call (multi-type calls 400, per BNK-10). Declared User-Agent
  `Beezy Research (beezy.fyi; research@beezy.fyi)` — **accepted** (all probes
  HTTP 200). Raw response is banked byte-for-byte (gzip) before any parsing.
  The props normalizer emits one row per (date, event, player, market, book,
  side) with line/odds/line_status, player name + team resolved from the
  payload, and milestone rows flagged one-sided (`side="noside"`, line =
  threshold from the type key, since milestone outcomes carry value=0).
  AN's own edge/projection/bet_quality fields are deliberately dropped from
  normalized rows (preserved in raw). The scoreboard normalizer emits game
  lines (total/spread/moneyline/team totals per book, incl. the book-30
  opening series and bet_info ticket/money percentages). The scoreboard call
  doubles as the per-date probe: an empty slate costs 1 call and skips all
  prop calls for that date.
- `scripts/bank_action_network.py` — guarded runner (plan-only unless
  `--execute` AND `ACTION_NETWORK_BANK_ENABLED=1`). Shardable by league /
  date range; idempotent partitions (banked set from one bucket listing at
  start); per-shard checkpoint in the bucket saved after every date;
  adaptive pacing (base 1.0 s/stream; on 429/latency/empty-response spikes
  the stream steps down and recovers gradually; every adjustment logged);
  hard stop only on a 403 wall (3 consecutive) or a 10-failure streak.
  A verified-markets manifest in the bucket narrows each league's candidate
  table to types proven to return rows.
- `scripts/probe_action_network_league.py` — per-league light proving pass:
  verifies every candidate type on a probe date, measures game-lines volume,
  and runs a date-depth ladder on the league's marquee type, recording which
  real books (excluding 15 consensus / 30 open) appear at each depth.
- `deploy/setup_action_network_backfill.sh` + `..._tail_jobs.sh` — 36 Cloud
  Run **jobs** (one-off executions; **no schedulers created**; forward daily
  banking stays a separate provisioning decision). Image
  `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:bnk11-an-20261116`;
  the Dockerfile gained the house-pattern COPY line for the runner.
- `tests/test_action_network.py` — 18 tests, all passing, against live
  captured fixtures (main board, milestone, game lines).
- Local supervisors: `~/workspace/beezy/an-backfill/run_shard.sh`
  (restart-on-exit, resumes from the bucket checkpoint) and
  `gcp_chainer.sh` (sweeps every ~10 min; re-executes any GCP job whose
  checkpoint is not "complete" and which has no active execution).

## Proving window validation (NBA, 2026-11-09 → 2026-11-16, all 57 markets)

Read back from the bucket after completion (partition listing is ground
truth): **448 parquet partitions, 396,977 rows** (main boards 201,518;
milestones 195,459). Rows per date 51.8k / 51.9k / 54.9k / 65.0k / 74.2k /
62.0k / 34.1k / 3.1k (Nov 16 is a partial live-day snapshot).

| Check | Result |
|---|---|
| Null line rate | 0.008% (31 rows) |
| Null odds rate | 0% |
| Player-name resolution | 99.76% |
| Team resolution | 99.92% |
| Main-board player-markets with an Open (book 30) row | 94.15% (35,536 / 37,744) |
| Main-board player-markets with a DraftKings row | 84.20% |
| Pacer adjustments during proving | 0 (no throttling) |

Per-book rows (proving): consensus 103,162; open 101,449; DraftKings 76,273;
bet365 75,237; FanDuel 22,158; Caesars 12,028; BetMGM 6,670. bet365 (book 79)
returns real rows and is kept. Per-book coverage is uneven by date exactly
as BNK-10 warned (e.g., FanDuel thin/absent on some dates, BetMGM thin on
milestones) — coverage is reported as observed, never assumed.

**Trust diff: PASSED (BNK-10).** Rebounds 2025-01-15 vs the banked
BettingPros panel: 88.1% exact line agreement, mean signed diff +0.049
overall; DraftKings 97% exact / mean 0.000; opener series 90.7% exact / mean
0.000; consensus 82.7% / +0.003. The normalized panel is presentable as a
trusted second source, citing BNK-10. **Two-sided alt ladders do not exist
on Action Network (BNK-10 NO-GO)** — milestone stacks are the only alt
surface, and they are one-sided Yes prices (no de-vig possible).

## League × market matrix (probe-verified)

Verified = returned real rows on the probe date; the manifest in each
league's bucket prefix is the authoritative list.

| League | Verified prop markets | Game lines | Observed real-book horizon |
|---|---|---|---|
| NBA | 56 (7 main + 49 milestones) | yes | Jan 2025 → today (2024 = consensus-only, per BNK-10) |
| NHL | 19 (saves, SOG, points, assists, scorer markets, SOG milestones 1+–8+, assists milestones 2+/3+) | yes | saves rows with real books at every ladder date to Oct 2024 (thin early: Caesars/bet365-led) |
| NFL | 87 (full keyspace incl. milestone groups 524–534) | yes | passing yards: all 5 real books at every ladder date to Sep 2024 |
| NCAAB | 41 (points/rebounds/assists/threes + PR/PA + milestone subsets) | yes | real books Jan 2025 + Nov 2024; bet365 at every ladder date |
| NCAAF | 70 (shares the NFL keyspace) | yes (67 games, 3,848 rows on probe date) | FD/BetMGM/bet365 at every ladder date to Sep 2024 |
| MLB | 45 (harvested keyspace: hits/HR/RBI/K/stolen bases/total bases… + milestones) | yes | strikeouts: real books Sep 2024 → Sep 2026; **Jul 2023 empty** |
| WNBA | 55 (NBA keyspace + first-basket/double/triple) | yes | real books 2025 + 2026; **Sep 2024 empty** |
| EPL, MLS, LaLiga, Bundesliga, Serie A, Ligue 1 | none found (no prop keyspace on the public props pages) | yes — banked | current season |
| NCAAW | none probed (gamelines only tonight) | yes — banked | 2025-26 season |
| UCL, golf, MMA, NASCAR, Euroleague | — | **out of scope**: scoreboard slug returns 400 on this surface | — |
| PGA, UFC, ATP, WTA, tennis | — | slug returns 200 but 0 games on in-season probe dates — event shape/calendar differs; unconfirmed, not banked | — |

Probed-empty cells (findings, not gaps): NHL `_*_b` duplicate scorer keys
(316/314/315) returned 0 rows; NCAAB PRA (`85`) and double/triple-double did
not verify; NCAAB threes milestones verify only to 7+.

**NCAAB framing (standing):** this banking is a data/screening grab — a
consensus panel plus opener movement for future discovery screens. It is
**not** a reopening of NCAAB game-line betting, which stays closed on the
two-instrument null.

## Coverage at snapshot (2026-11-16 09:40Z, from checkpoint date records + listings)

Rows are summed from the shards' per-date records (NBA game-lines for
Nov 9–15 are double-counted by ~2.5k rows where shard A and proving overlap;
immaterial at this scale). Parquet counts are exact listings.

| League | Parquet partitions | Rows | Shards complete | Still running (ETA at current pacing) |
|---|---|---|---|---|
| NBA | 20,183 | ~4.83M | proving, topup, A (2026-27), b4, c4 | b1, b2, c1, c2, c3 (~1 execution each, ~1–1.5 h); **b3 stuck (below)** |
| NHL | 7,301 | ~3.75M | nhl-a (2026-27), nhl-b1, nhl-c1 | nhl-b2, nhl-c2 (in their final stretch, ~1 execution) |
| NFL | 12,780 | ~4.74M | — | all 5 (~2 executions each, ~2–3 h) |
| NCAAB | 8,976 | ~775k | ncaab-26, ncaab-25b, ncaab-24b | ncaab-25a, ncaab-24a (~1 execution) |
| NCAAF | 2,378 | ~286k | — | ncaaf-26a, ncaaf-25a (~3–4 executions) |
| MLB | 1,547 (+4,863 raw; many milestone partitions return 0 rows) | ~887k | — | mlb-26, mlb-25, mlb-24 (~5 executions; long ranges) |
| WNBA | 2,210 | ~127k | — | wnba-26, wnba-25 (~4 executions) |
| Soccer ×6 | 248 | ~48k | all 6 current-season gamelines | — |
| NCAAW | 90 | ~12.9k | ncaaw-25 gamelines | — |

Per-book row totals to date — NBA: open 1.33M, consensus 1.17M, DraftKings
922k, bet365 709k, Caesars 283k, FanDuel 265k, BetMGM 134k, ESPN Bet 19k,
Fliff 0.5k. NHL: open 1.03M, consensus 901k, bet365 647k, DraftKings 645k,
FanDuel 308k, Caesars 107k, BetMGM 68k. NFL: open 1.14M, consensus 1.11M,
DraftKings 1.01M, bet365 725k, BetMGM 396k, FanDuel 296k, Caesars 54k.
NCAAB: open 238k, consensus 215k, bet365 141k, DraftKings 103k, FanDuel 30k.
(Books 71/49 — ESPN Bet/Fliff — appear in game-lines payloads only; the
props calls request 15/30/68/69/75/123/79.)

## Run log — incidents and adaptations (all logged in the shard records)

- **First GCP wave failed fast (07:47–07:49Z):** the feeds image did not
  contain the new runner (the Dockerfile COPYs scripts individually). Fixed
  with the house-pattern COPY line, image rebuilt (46 s, layer cache), all
  executions re-fired. No data impact.
- **403 burst (07:35Z):** 7 unpaced ad-hoc local probe calls (second-date
  confirmations for tail leagues) all returned 403 while shard A's paced
  stream continued on 200s. No further ad-hoc local probing was done while
  shards run; those confirmations remain open (PGA/UFC/tennis rows above).
- **Adaptive pacing worked as designed:** the only step-downs were NHL
  nhl-b2 and nhl-c2, each stepping 1.0 s → 1.8 s on an "empty-response spike
  (10 consecutive)" at ~08:19Z and recovering stepwise to 1.0 s by ~08:29Z.
  No 429s and no 403 walls were hit by any shard stream all night.
- **Local connection failures (status None) in two windows (~08:32–08:39Z,
  ~09:17–09:20Z):** shard A stopped once on a 10-failure streak and was
  restarted from its checkpoint (resume was exact — it picked up at the
  failed partitions); NHL-A stopped once the same way and completed after
  relaunch. A service restart at ~09:15Z also killed the local supervisors
  and the chainer; all were relaunched and verified. GCP executions are
  server-side and were unaffected throughout. Note: 2026-11-03 is a
  genuinely empty NBA date (Election Day — no games scheduled), confirmed
  across three independent probes; it is not a failure artifact.
- **NBA b3 is stuck:** its checkpoint has not advanced past the All-Star
  break (2026-02-16 → 02-18, all empty) since 07:58Z. The chainer
  re-executes it whenever no execution is active; if it hangs again on
  2026-02-19, that date needs a manual look (possible pathological payload)
  and a skip-and-continue. All other shards are healthy.
- **Checkpoint `totals` anomaly (cosmetic):** under concurrent shards, the
  `totals` block in a checkpoint can aggregate beyond its own shard (four
  NFL checkpoints showed identical totals at one reading). The per-date
  `dates` records and the partition listings — used for every number in
  this memo — are correct and shard-distinct. Fix candidate: recompute
  totals from the shard's own dates dict at save time.

## How to check progress / resume

- Checkpoints: `Odds/actionnetwork_{league}/checkpoints/{shard}.json` in
  `concrete-crow-445205-m4-mlb-data` (status, per-date records, totals,
  adjustments). A shard is done only when its status reads `complete`.
- GCP: `~/google-cloud-sdk/bin/gcloud run jobs executions list --job=<job>
  --region=us-central1 --project=concrete-crow-445205-m4`.
- The chainer (`~/workspace/beezy/an-backfill/gcp_chainer.sh`, log beside it)
  is running detached and re-executes incomplete jobs every ~10 min; it
  exits when every checkpoint is complete. Local shard logs:
  `~/workspace/beezy/an-backfill/shard_*.jsonl` + `*.supervisor.log`.
  A full re-snapshot is one command:
  `~/workspace/.pra-venv/bin/python ~/workspace/beezy/an-backfill/coverage_snapshot.py`
  (with the standard GCS env exported).

## Follow-ons

1. **PR (needs the parent lane):** the code is committed locally (4 commits
   on `feat/bnk-11-action-network-backfill` in `~/workspace/mlb-betting-bnk11`).
   Two connector `create_branch` attempts from this subagent timed out on
   write approval (30 min each) and the branch does not exist remotely.
   Push steps: create the branch from current main via the GitHub
   connector, `push-files` the 11 changed paths (Dockerfile, nba/config.py,
   nba/odds/action_network.py, scripts/bank_action_network.py,
   scripts/probe_action_network_league.py, deploy/setup_action_network_backfill.sh,
   deploy/setup_action_network_tail_jobs.sh, tests/test_action_network.py,
   3 test fixtures), open the PR, leave it **unmerged** for Luc.
2. **b3 watch** (above).
3. **Forward daily banking is NOT provisioned** — no schedulers were
   created. Standing up a daily job is a separate decision for Luc.
4. No two-sided alt surface exists on AN (BNK-10); milestone stacks are the
   alt data, already banked as one-sided markets.
5. Tail confirmations still open: PGA/UFC/ATP/WTA/tennis scoreboard shape
   (200 but no games on probe dates); soccer props keyspace (none found on
   the public props pages); a `champions-league` slug retry for UCL.
