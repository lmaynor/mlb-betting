# MOD-04 Cluster (f) — NBA Turnovers Venue Probe: Design Note

**Date:** Nov 25, 2026 · **Registry:** MOD-04, Cluster (f) · **Status:** RUNNING (day 1 banked and verified)
**Scope:** Read-only venue availability check only. No orders, no quotes, no account actions. Turnovers MODELING stays frozen regardless of the probe outcome; a pass only makes Cluster (f) eligible for Luc's unlock decision.

## Unlock condition (exact)

From RUL-20261124-sota-models, Cluster (f) (verbatim): *"Unlock Cluster (f) only if turnovers props are posted on ≥ 1 automated exchange or ≥ 3 recreational books on ≥ 5 nights/week with two-way vig ≤ 7% and playable limits."*

Applied to this probe: over the 7 game days below, turnovers props must be posted on (≥1 automated exchange: ProphetX, Novig, or Kalshi) OR (≥3 recreational books) on ≥5 of the 7 game nights, and where posted the two-way vig (sum of both sides' implied probabilities − 1) must be ≤ 7% with limits/depth visible and non-trivial. Anything less: Cluster (f) stays frozen.

## Game-day calendar (7 game days)

Determined from the published NBA schedule (StatMuse / Sportradar listings, cross-checked against the banked EVSweep slate) — the probe script independently confirms each date is a game day from the banked slates and records `is_game_day` + the game list in each day's JSON.

| # | Date | Note |
|---|------|------|
| 1 | Wed, Nov 25, 2026 | 9 games (banked slate confirms) |
| — | Thu, Nov 26, 2026 | Thanksgiving — no NBA games, not counted |
| 2 | Fri, Nov 27, 2026 | |
| 3 | Sat, Nov 28, 2026 | |
| 4 | Sun, Nov 29, 2026 | |
| 5 | Mon, Nov 30, 2026 | |
| 6 | Tue, Dec 1, 2026 | |
| 7 | Wed, Dec 2, 2026 | 7th game day |

**Read date: Thu, Dec 3, 2026** (morning after the 7th game day). The Dec 3 cron run compiles the readout to `~/workspace/beezy/mod04-turnovers-probe/READOUT.md`.

Date correction: the tasking memo said "Tue Nov 25, 2026" — Nov 25, 2026 is a **Wednesday** (verified with `date`). The window is unchanged.

## Per-venue check method

All checks read banked data in `gs://concrete-crow-445205-m4-mlb-data/` only. No venue APIs are called (the VM egress proxy refuses api.elections.kalshi.com in any case), and no stored venue credentials are used.

| Venue | Source | Method |
|---|---|---|
| ProphetX (exchange) | `ProphetX/probe/dt=<date-1>/` and `dt=<date>/` sampler runs (15-min sampler banking through Nov 28) | Parse every NBA market row scheduled on the target date; record all categories seen; a market whose category or name matches "turnover" is a hit. Hits record market_id, market_name, event, line, spread_cents, and per-outcome best_price / touch_qty / depth3_qty (the depth fields are the playable-limits evidence). |
| Kalshi (exchange) | `Kalshi/probe/` — most recent partition on/before the target date | Scan all NBA rows; record families seen; a hit is any row whose series / family / ticker / titles match TOV or TURNOVER. Hits record ticker (copied exactly), best bid/ask, and bid/ask size in contracts. The partition date is recorded as the evidence date and staleness is flagged in the JSON. |
| Novig (exchange) | Primary: EVSweep board per-book rows (book = `novig`). Corroboration: banked `Novig/maker_study/<date>/` + `Novig/shadow_ledger/` | Board: any turnovers-stat row carrying a novig price = posted, with over/under and computed two-way vig. Ledgers are our own quote records (NHL/NFL lanes), not a Novig catalog — scanned for any NBA turnovers row and reported as corroboration only. **Known limitation:** there is no banked Novig market catalog in the bucket; if Novig posted turnovers in a form the EVSweep ingest never carries, this probe would miss it. The board does carry novig prices on 201 of day 1's 852 rows, so the channel is live for the stats it ingests. |
| Recreational books (7): Fanatics, Hard Rock, BetRivers, Caesars, DraftKings, ESPN BET, FanDuel | EVSweep NBA props board `EVSweep/nba_props/odds_board_latest.json` (the BNK-12 canonical source payload) + raw-text scan of `EVSweep/nba_props/latest.json` | Per book: any board row with a turnovers stat carrying that book's over/under = posted; two-way vig computed from the pair. The raw latest.json scan counts literal "turnover" mentions so a stat present in the raw payload but not priced by our board still registers (day 1: 0 mentions). |

For every venue × night the banked JSON records: `posted` (Y/N), exact market identifiers for any hit, both sides' prices where posted, limits/depth where the source carries them, plus evidence counts (rows scanned, categories / families / stats seen, games seen) so a "not posted" verdict is auditable rather than an absence-of-query artifact.

## Banking

- Per-day result: `gs://concrete-crow-445205-m4-mlb-data/MOD04/turnovers_probe/dt=<date>.json`, written by the GCS client and read back in-script for verification (never gsutil — it stalls through the egress proxy).
- Local mirror: `~/workspace/beezy/mod04-turnovers-probe/dt=<date>.json`.
- Code: `~/workspace/beezy/mod04-turnovers-probe/probe.py`, runner `run.sh`, log `probe.log` in the same directory.

## Schedule / durability

- Workspace cron `mod04-turnovers-probe-daily`: daily ~12:52 PM CT (windowed from 12:30), runs `run.sh`, which is window-guarded (Nov 25 – Dec 3, 2026 only) and idempotent. System crontab does not exist on this VM (`crontab: command not found`), so the workspace cron is the durable mechanism; it survives VM reboots, unlike background processes.
- The Dec 3 run compiles the readout and flags the cron for removal. Cost: a few GCS reads/day plus one small agent run/day — within the ~$0–1/mo budget (storage is cents; the cron agent run is the only non-trivial cost).

## Day 1 result (Wed, Nov 25, 2026 — banked and verified)

Game day confirmed: 9 games on the banked slate. **Turnovers posted NOWHERE.**

- **ProphetX:** 835 NBA market rows scanned for the date; categories seen: Game Lines, Points, Rebounds, Assists, Threes, Pts+Reb, Reb+Ast, Pts+Reb+Ast, Pts+Ast, Triple-Double, Double-Double. No Turnovers category, no turnover market. Posted: **N**
- **Kalshi:** partition dt=2026-11-24 (latest banked), 1,217 NBA rows; families: NBA_POINTS, NBA_REBOUNDS, NBA_THREES, NBA_GAME_MONEYLINE, NBA_GAME_SPREAD, NBA_GAME_TOTAL. No turnovers family/series. Posted: **N**
- **Novig:** 0 turnovers rows on the board (novig priced 201 of 852 board rows across other stats); 0 turnover rows in the banked Novig ledgers. Posted: **N**
- **Recreational books (all 7):** board carried 852 rows for the date across 10 stats (points, threes, assists, rebounds, steals, blocks, pa, pr, pra, ra); turnovers rows: **0**; raw latest.json "turnover" mentions: **0**. Posted: **N** at every book.

Running tally after day 1: 0 of 1 game nights with any venue posting. The unlock bar needs ≥5 of 7 — still mathematically open, but day 1 matches the ruling's premise (zero observed panels).
