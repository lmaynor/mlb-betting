# D5: Contest odds-source audit, round 2 (read-only)

Item D5 of the Dec 28, 2026 fleet list. Branch `beezy-ops/sonnet-fleet-d5-contest-odds-audit`, based on `origin/beezy-ops/reference-docs-2026-12-27` at `30553be0` (full sha 30553be01713b11a959d056f33067682fb0b823d). The `contest/`, `contest-app/`, `Dockerfile`, `deploy/` and `tests/` trees on that base are byte-identical to `origin/main` at `6f90a2cc` (`git diff --stat origin/main HEAD -- contest contest-app Dockerfile deploy tests` is empty); the last commit touching `contest/` is `150c4a03` (OPS-235, Dec 27). All file:line citations below are against this tree.

Nothing was changed, deployed, fixed or contacted. No secret was read or printed. Fixes are listed for the parent at the end and are not shipped.

## 1. Plain-language result

I read where every contest price comes from, in code, then checked the live board against the sources I could reach without a key.

- The board has 17 games with prices and 3 "TBD" placeholders. Every one of the 17 shows all three markets (spread, total, moneyline). Nothing is missing on the display, so "source missing" is not what is wrong today.
- Of the 51 market pairs on those 17 games, 32 equal a source I could read exactly (ESPN DraftKings or the ParlayAPI seed) and 19 equal neither. Those 19 are, by elimination, BestBook prices (or a source value that moved in the 58 minutes between my ParlayAPI read and the display). I could NOT read BestBook (its key is a secret I must not use), so the 19 are UNPROVEN, not verified.
- Three real defects, each proven offline with a short repro and each consistent with the live board (details in section 3):
  1. The once-a-minute pass rewrites today's games with ESPN's DraftKings line, over BestBook's and the seed's. The three games inside that window (29, 30, 31) show ESPN DraftKings on 9 of 9 market pairs.
  2. The ParlayAPI seed's "6 hour" spend gate does not hold: the banked raw archive shows 600 seed fetches from Dec 13 to Dec 29 01:20Z (about 1,800 credits at the module's 3 per call), against a design that capped it near 12 credits a day.
  3. The name matcher misses a game that every source carries: "Ohio @ N Dakota St" (game 44). The feed spells it "North Dakota State", and the matcher expands "N" to "northern". This is the same class of failure as the Dec 18 FAU game.
- Decision needed: whether Luc wants the three fixes (section 8) built as separate PRs, and whether he will supply the two read-only inputs that would close the 19 unproven cells (section 7).

## 2. Contradictions and premise problems (read these first)

| # | Claim (where it is written) | What the code or data says | Evidence |
|---|---|---|---|
| C1 | Price order is "BestBook first, ESPN's carried DraftKings line second, and this seed last"; BestBook "supersedes structurally" (`contest/parlayseed.py:3-4`, `:9-11`; registry OPS-110 row) | Write order, not priority, decides. Full refresh: ESPN sync, then BestBook, then seed (`contest/api.py:361-383`). The seed overwrites ESPN wherever the stored quote is not BestBook's (`parlayseed.py:296-306`). Then the every-minute pass re-syncs ESPN and overwrites everything, BestBook included, for games on today's ESPN date (`contest/refresh.py:96-99`, `contest/sync.py:75-85`, `contest/store.py:144-156` is an unconditional upsert). | Repro A (section 3.1): a BestBook spread (3.0, -105/-108) became espn:DraftKings (3.5, -110/-110) after one `halftime_refresh`. Live: games 29-31 are ESPN on 9 of 9 pairs; on Dec 14 games 29 and 31 were BestBook-sourced (snapshot, section 4). |
| C2 | The seed's 6 h gate "caps standing spend ~12 credits/day" (registry OPS-110 row; `parlayseed.py:52`, `:267-273`) | The gate reads the newest stored quote whose source is `parlayapi` (`parlayseed.py:226-240`). The ESPN sync that opens every refresh overwrites seed quotes, so the gate sees no fresh seed and fetches again. | Repro B: 4 ParlayAPI fetches in 4 cycles over one hour with the ESPN sync in front, 1 fetch without it. Banked archive: 600 fetches Dec 13 to Dec 29 01:20Z (table in section 5). |
| C3 | "Ohio @ N Dakota St genuinely unlisted" (registry OPS-110 row, Dec 7) | Now listed: ParlayAPI at Dec 29 01:20Z carries "Ohio Bobcats @ North Dakota State Bison (FBS)", kickoff 2027-01-02T21:30Z, 16 books, same kickoff as contest game 44. The matcher still refuses it: tokens `['northern','dakota','state']` vs `['north','dakota','state','bison','fbs']` (`contest/teamnames.py:17`, `:34-43`). | Section 3.3. The Dec 7 statement may have been true then; it is not true now, and the matcher would miss it anyway. |
| C4 | "Contest pricing DEPLOYED" for the OPS-235 v2 path, proof "Vercel success on both projects, contest.beezy.fyi HTTP 200" (registry OPS-235 row; `FEED-SOURCES.md` lines 202-218) | `contest/` ships in the Cloud Run image (`Dockerfile:50`), and the Cloud Run service deploys only through `deploy/deploy_service.sh`. A Vercel success does not deploy `contest/bestbook.py`. | UNPROVEN whether Cloud Run serves the /v2 code (needs `gcloud run services describe` image vs main `6f90a2cc`; not run here). The lane report the row cites, `BESTBOOK-V2-REST-CONTEST-CUTOVER-2026-12-27.md`, is not in git on this lineage (`git ls-files | grep REST-CONTEST-CUTOVER` is empty). |
| C5 | `CONTEXT.md:4632` says `contest_game` holds "ESPN event id + BettingPros key"; the design doc prices from BettingPros | The `bp_key` column exists (`contest/schema.py:54`) but nothing writes it (`sync_events` calls `upsert_game` without it, `contest/sync.py:72`) and nothing in `contest/` reads BettingPros. The pregame base is ESPN DraftKings. | `grep -n bp_key contest/*.py` shows only the schema and the optional `store.upsert_game` argument. |
| C6 | Item premise: layers are "ESPN/DraftKings base, BestBook, ParlayAPI seed, Kalshi where listed" | Kalshi has no pregame role. It prices only in-play (`contest/live.py:11-29`, source `kalshi-live`) and the halftime window (`contest/halftime.py`, OFF: `halftimeEnabled` is false in the served rules). | Served rules on the live page: `halftimeEnabled:false`, `liveEnabled:true`. |
| C7 | Registry OPS-124 / OPS-163: BestBook in-play "has NEVER been positively proven"; code comments (`teamnames.py:6-8`, `bestbook.py:17`): BestBook "carried the game live all game" on Dec 18 | Both are assertions; no banked BestBook tape is in git or reachable here to settle it. No registry row records the Dec 18 FAU fix or the Dec 14 audit. | The Dec 18 and Dec 14 audit reports are not in git; they exist only as code comments (`contest/freshness.py:7-8`, `contest/refresh.py:117`). Their numbers are UNPROVEN from here. |
| C8 | OPS-163 row cites `bestbook_live_pass (def line 289)` | Now line 344 of `contest/bestbook.py`. Line drift only, not a behaviour contradiction. | `grep -n "def bestbook_live_pass" contest/bestbook.py`. |

Verified, not contradicted: OPS-60's description of BestBook matching and main-rung selection matches `bestbook.py:110-135` and `:184-203`; OPS-124's "pregame-only is our adapter's filter" matches `bestbook.py:316-322`; OPS-124's wiring brief (live pass after Kalshi, source `bestbook-live`, no margin) matches `refresh.py:123-128` and `bestbook.py:394`; OPS-235's "composed v2 quotes equal v1 quotes" holds on the checked-in fixtures (I recomputed both: identical on all 6 quote cells for ARIZ-DUKE, all 6 floored).

## 3. Three defects, with the offline proofs

### 3.1 The minute pass overwrites BestBook with ESPN (C1)

Code path, in order:
- The scheduler job `contest-halftime` fires every minute with `halftime:true` (`deploy/setup_contest_scheduler.sh:127`; ENABLED per the OPS-110 row, current scheduler state not checked here).
- `halftime_refresh` fetches ESPN for yesterday and today (UTC dates) and calls `sync_events` for every returned game (`contest/refresh.py:96-99`). It does this whatever the halftime switch says.
- `sync_events` writes ESPN's DraftKings quotes for every still-scheduled game with odds (`contest/sync.py:75-85`) through an unconditional upsert (`contest/store.py:152-156`).
- BestBook's pregame pass runs only in the 20-minute-to-hourly full refresh (`contest/api.py:378-383`), never in the minute pass; the minute pass runs BestBook only for LIVE games (`refresh.py:126-128`).

So on a game day, any game on today's ESPN date shows ESPN DraftKings after the next minute pass (300 s on the GAME_DAY tier, 60 s on LIVE and IMMINENT; `contest/cadence.py:65`), and BestBook's price comes back only at the next full refresh (3,600 s on GAME_DAY, 1,200 s on LIVE and IMMINENT; `cadence.py:66`).

Repro A (script in Appendix A, offline temp SQLite, no repo file touched). Output:
```
after bestbook write      : spread home (3.0, -105, 'bestbook'), away (-3.0, -108, 'bestbook')
after halftime_refresh    : spread home (3.5, -110, 'espn:DraftKings'), away (-3.5, -110, 'espn:DraftKings')
```
Live consistency check (not proof of cause): on the board at 02:18Z, games 29, 30 and 31 are exactly the ones whose ESPN date is Dec 29 (inside the minute window), and all 9 of their market pairs equal ESPN DraftKings, including non-round pairs such as total 46.5 -118/-102 and moneyline -588/+425. On the Dec 14 snapshot, games 29 and 31 were `bestbook` on all three markets. No game outside the window is ESPN on all three markets except game 44, which BestBook and the seed may simply not carry.

Why it matters: the display is "correct" to its stored source in every one of these cases, which is exactly the trap of the Dec 18 lesson. The board is not wrong about ESPN; it quietly drops the best-price layer for the games players bet on today.

### 3.2 The seed's spend gate is defeated by the ESPN sync (C2)

`parlay_seed_pass` fetches only if some market is not BestBook's AND the newest `parlayapi` quote is older than 6 hours (`parlayseed.py:266-273`). That newest-seed time is read from the stored quotes (`_coverage`, `:226-240`). The ESPN sync at the top of every full refresh overwrites those quotes first, so the gate sees no fresh seed.

Repro B (Appendix B): four full cycles 20 minutes apart (ESPN sync then seed pass) made 4 ParlayAPI fetches (3 credits each by `parlayseed.py:51`); the same four seed passes without the ESPN sync in front made 1.

Banked evidence, `gs://concrete-crow-445205-m4-mlb-data/contest/parlay-seeds/` (read-only listing at 02:18Z Dec 29). One object is written per successful seed fetch (`parlayseed.py:285-286`; the archive is best-effort, so these counts are a floor):

| UTC day | fetches | | UTC day | fetches | | UTC day | fetches |
|---|---|---|---|---|---|---|---|
| Dec 8 | 3 | | Dec 15 | 72 | | Dec 22 | 16 |
| Dec 9 | 4 | | Dec 16 | 72 | | Dec 23 | 27 |
| Dec 10 | 4 | | Dec 17 | 72 | | Dec 24 | 27 |
| Dec 11 | 4 | | Dec 18 | 73 | | Dec 25 | 10 |
| Dec 12 | 4 | | Dec 19 | 68 | | Dec 26 | 16 |
| Dec 13 | 49 | | Dec 20 | 12 | | Dec 27 | 8 |
| Dec 14 | 48 | | Dec 21 | 19 | | Dec 28 | 7 |
| | | | | | | Dec 29 (to 01:20Z) | 4 |

Total 619 objects; 600 of them from Dec 13 on. Dec 8-12 matches the design (about 4 a day); Dec 13 onward does not. At 3 credits a call that is about 1,800 credits since Dec 13. The credits-per-call figure is the module constant and one recon pull in the OPS-110 row, not a measured ParlayAPI invoice. The step change at Dec 13 and the 20-minute cadence through Dec 19 (72 a day), then the drop after the Dec 19 cadence policy, fit the mechanism but do not prove it: UNPROVEN as the production cause.

### 3.3 The matcher misses a game every source carries (C3)

Game 44, "Ohio @ N Dakota St" (kickoff 2027-01-02T21:30Z). ESPN's name is "N Dakota St" (ESPN `shortDisplayName`); the feed's is "North Dakota State Bison (FBS)". `names_match("N Dakota St", "North Dakota State Bison (FBS)")` returns False because `_EXPAND` maps the token `n` to `northern` (`contest/teamnames.py:17`) and the feed token is `north`. The seed pass reports it only in `res["unmatched"]` (`parlayseed.py:289-291`) with no log line; BestBook's matcher uses the same function (`bestbook.py:125`), so it would refuse the game too if BestBook spells it out the same way (BestBook spelling UNPROVEN, not checked).

What the display shows for game 44 is correct against ESPN DraftKings on all 3 markets (spread -10 -112/-108, total 44.5 -105/-115, moneyline -403/+310; I read ESPN at 02:20Z). Against the 16-book ParlayAPI event: spread -10.0 is posted by 5 books and -10.5 by 10; total 44.5 by 15 of 15. So the display is plausible; the miss is that no best-price layer can ever attach to this game.

Other alias gaps from a spelling probe with plausible feed spellings (UNPROVEN as real: I did not verify how BestBook spells these): `names_match` returns False for NC State vs North Carolina State and N.C. State, Ole Miss vs Mississippi, USC vs Southern California, Southern Miss vs Southern Mississippi, UL Monroe vs Louisiana Monroe, Hawai'i vs Hawaii.

## 4. The Dec 14 snapshot, for context

`gs://concrete-crow-445205-m4-mlb-data/contest/snapshots/bowls-2026/snap-20261214T191801Z-post-deploy.json` (contest id 1, taken Dec 14 19:18:01Z, before the Dec 18 FAU fix). I read only its `games` and `quotes` sections. 48 games: 47 scheduled, 1 final. Source of the 246 stored quotes: bestbook 150 (25 games), espn:DraftKings 84 (14 games), parlayapi 6 (1 game, Oklahoma St @ Clemson), bestbook-live 6 (the Army-Navy game). Seven scheduled games had no quote (TBD placeholders). The 14 ESPN-only games included UConn @ FAU, Boise St @ Texas, App State @ MTSU, W Michigan @ Texas St, Toledo @ GA Southern, Louisiana @ Jax State, Marshall @ C Michigan and Ohio @ N Dakota St: abbreviations the pre-fix matcher could not expand. That fits the `teamnames.py` docstring about the FAU game; it does not prove why each game was ESPN-only (BestBook may not have carried some).

## 5. What was checked, and the limits

Times (UTC): public contest page read 02:18:31Z (header `X-Vercel-Cache: MISS`, `Cache-Control: no-store`, so it is the live feed, not a cached page; 02:18:48Z re-check same headers); ESPN public scoreboard, 6 one-off requests for Dec 29 to Jan 3, 02:20:19Z to 02:20:33Z, identified as an audit; ParlayAPI archive objects `2026-12-29T004014Z`, `T010024Z`, `T012025Z` (newest, 58 minutes before the display read).

Compared:
- Displayed board: the games array embedded in the public page for `contest.beezy.fyi` (no login, no key). Convention: spread line is the home handicap, prices home/away; total line then over/under; moneyline home/away.
- ESPN DraftKings: parsed with the repo's own `contest.espn.parse_event` and `contest.sync.quotes_from_odds_marked`, so the overround floor repair is applied exactly as the board applies it.
- ParlayAPI seed: the archived raw payload run through the repo's `parlayseed.match_event` and `quotes_from_event_marked`.

NOT done, and why:
- BestBook: no key available to me (Secret Manager, not to be read), and the recorder tape lives on the VM or desktop, not on this Mac. BestBook cells are inferred by elimination only.
- Kalshi: no pregame role (C6); in-play only, and no live game is on the board now.
- Per-market source and age on the live board: the feed does not expose them (`contest/service.py:109-160` returns only line and price), so source attribution above is by exact equality. Equality on a common pair (for example -110/-110, or a floor output) can be a coincidence; only games 29, 30, 31 and 44 are strong, because their pairs are unusual and match on all three markets.
- Cloud Run revision and scheduler state: not checked (no `gcloud run` or `gcloud scheduler` calls were made).

Floor repair: every market the seed composed in my replay was overround-floor repaired (48 of 48: the 16 matched games x 3 markets), and the BestBook fixture game is repaired on all 6 cells. The board therefore rarely shows a raw source best price by design (`contest/pricing.py:26`, `:75-88`; floor 1.045). Example from the banked BestBook v2 board for ARIZ-DUKE (`tests/fixtures/bestbook_v2_cfb_ariz_duke_lines.json`, a Dec 28 capture): raw best spread ARIZ -9.5 -105 / DUKE +9.5 +105 (overround 1.000) is stored as -115 / -105; raw best total -100/-100 is stored -115/-105. A "displayed differs from source" count must exclude these.

## 6. The board, game by game (checked 02:18Z to 02:20Z, Dec 29)

Attribution key: E = displayed equals ESPN DraftKings exactly; S = equals the ParlayAPI seed (01:20Z) exactly; E=S = both; ? = equals neither (BestBook inferred, UNPROVEN). Order is spread / total / moneyline. "Seed match" = the ParlayAPI event was matched by the repo matcher.

Coverage denominator: 20 scheduled games on the board = 17 priced + 3 TBD (ids 46, 47, 48, no prices, expected). 28 games are final (not audited). ESPN carried DraftKings odds for 17 of 17. ParlayAPI matched 16 of 17.

| id | kickoff (UTC) | game | attribution | seed match |
|---|---|---|---|---|
| 29 | 12-29 19:00 | East Carolina @ South Carolina | E / E / E | yes |
| 30 | 12-29 22:30 | Oklahoma St @ Clemson | E / E / E | yes |
| 31 | 12-30 02:00 | Houston @ Oregon | E=S / E / E | yes |
| 32 | 12-30 16:30 | Louisville @ Auburn | ? / ? / ? | yes |
| 33 | 12-30 20:00 | Penn State @ Kentucky | ? / S / S | yes |
| 34 | 12-31 00:30 | Miami @ Utah | ? / S / S | yes |
| 35 | 12-31 17:00 | Florida @ Nebraska | E=S / ? / E=S | yes |
| 36 | 12-31 19:00 | SMU @ UCLA | S / S / S | yes |
| 37 | 12-31 20:45 | USC @ Ole Miss | ? / ? / ? | yes |
| 38 | 01-01 00:30 | Baylor @ Missouri | ? / ? / ? | yes |
| 39 | 01-01 17:00 | Iowa @ Notre Dame | S / E=S / S | yes |
| 40 | 01-01 21:00 | BYU @ Georgia | ? / ? / ? | yes |
| 41 | 01-02 01:00 | Texas @ Wake Forest | E / S / S | yes |
| 42 | 01-02 17:00 | Oklahoma @ Wisconsin | ? / S / S | yes |
| 43 | 01-02 20:30 | Memphis @ Louisiana Tech | ? / S / ? | yes |
| 44 | 01-02 21:30 | Ohio @ N Dakota St | E / E / E | NO |
| 45 | 01-03 00:30 | Iowa State @ LSU | E / ? / S | yes |

Totals over the 51 market pairs: ESPN only 13, ESPN=seed 4, seed only 15, neither 19. Zero display cells missing.

Per-game verdicts (categories from the item):
- Display correct to a checked source, layering suspect: 29, 30, 31 (ESPN on 9 of 9; BestBook not checked, and section 3.1 says the minute pass would put ESPN here regardless).
- Display correct to a checked source: 36 (seed on 3 of 3), 39 (seed/ESPN on 3 of 3), 44 (ESPN on 3 of 3).
- Mixed provenance inside one game, partly unattributed: 33, 34, 35, 41, 42, 43, 45 (some markets equal ESPN or the seed, others equal neither). One game priced from different sources market by market is a design consequence of per-market overwrite (`contest/freshness.py:3-6` says so), and it matters for same-game parlays and teasers.
- Unattributed on all three markets (BestBook inferred, UNPROVEN): 32, 37, 38, 40.
- Matcher suspect: 44 (seed cannot match a game the source carries; C3).
- Display stale: none provable. The feed carries no quote age; the only age evidence is the 58 minute gap between my seed read and the display, which cannot be called stale because the cells it affects are the unattributed ones.
- Source missing: none. ESPN covers all 17.

Two specific lines worth the parent's eye (both UNPROVEN as BestBook-sourced): game 33 spread -5 (ESPN -4.5; posted by 0 of 16 ParlayAPI books, which are at -5.5, -4.5 and -4) and game 34 spread -0.5 (ESPN +1.5; posted by 0 of 15 ParlayAPI books, which are at -1.5, +1.0 and +1.5).

### Full market table (51 rows)

Columns: game | market | displayed | ESPN DraftKings at 02:20Z (floor-repaired as the board does) | ParlayAPI seed composed from the 01:20Z archive | attribution.

| game | market | displayed | ESPN DK | seed | attribution |
|---|---|---|---|---|---|
| 29 East Carolina @ South Carolina | spread | -14 -108/-112 | -14 -108/-112 | -14 -105/-115 | ESPN |
| 29 East Carolina @ South Carolina | total | 46.5 -118/-102 | 46.5 -118/-102 | 47.5 -106/-114 | ESPN |
| 29 East Carolina @ South Carolina | ml | -588/+425 | -588/+425 | -559/+400 | ESPN |
| 30 Oklahoma St @ Clemson | spread | -3 -110/-110 | -3 -110/-110 | -2.5 -120/+100 | ESPN |
| 30 Oklahoma St @ Clemson | total | 50.5 -118/-102 | 50.5 -118/-102 | 51.5 +100/-120 | ESPN |
| 30 Oklahoma St @ Clemson | ml | -157/+130 | -157/+130 | -142/+118 | ESPN |
| 31 Houston @ Oregon | spread | -3.5 -102/-118 | -3.5 -102/-118 | -3.5 -102/-118 | ESPN+SEED |
| 31 Houston @ Oregon | total | 60.5 -110/-110 | 60.5 -110/-110 | 60.5 -109/-110 | ESPN |
| 31 Houston @ Oregon | ml | -176/+145 | -176/+145 | -190/+150 | ESPN |
| 32 Louisville @ Auburn | spread | -10.5 -117/-103 | -10.5 -115/-105 | -10.5 -109/-110 | NEITHER |
| 32 Louisville @ Auburn | total | 50 -109/-110 | 49.5 -115/-105 | 49.5 -115/-105 | NEITHER |
| 32 Louisville @ Auburn | ml | -425/+320 | -388/+300 | -390/+300 | NEITHER |
| 33 Penn State @ Kentucky | spread | -5 -109/-110 | -4.5 -110/-110 | -4.5 -115/-105 | NEITHER |
| 33 Penn State @ Kentucky | total | 44.5 -115/-105 | 44.5 -105/-115 | 44.5 -115/-105 | SEED |
| 33 Penn State @ Kentucky | ml | -205/+168 | -208/+170 | -205/+168 | SEED |
| 34 Miami @ Utah | spread | -0.5 -110/-109 | +1.5 -123/+102 | +1.5 -119/-101 | NEITHER |
| 34 Miami @ Utah | total | 60.5 -105/-115 | 60.5 -108/-112 | 60.5 -105/-115 | SEED |
| 34 Miami @ Utah | ml | -108/-111 | -110/-110 | -108/-111 | SEED |
| 35 Florida @ Nebraska | spread | +2.5 -102/-118 | +2.5 -102/-118 | +2.5 -102/-118 | ESPN+SEED |
| 35 Florida @ Nebraska | total | 47 -110/-110 | 47.5 -102/-118 | 47.5 -102/-118 | NEITHER |
| 35 Florida @ Nebraska | ml | +120/-145 | +120/-145 | +120/-145 | ESPN+SEED |
| 36 SMU @ UCLA | spread | -7.5 +100/-120 | -7.5 -105/-115 | -7.5 +100/-120 | SEED |
| 36 SMU @ UCLA | total | 48.5 -120/+100 | 48.5 -115/-105 | 48.5 -120/+100 | SEED |
| 36 SMU @ UCLA | ml | -295/+235 | -288/+230 | -295/+235 | SEED |
| 37 USC @ Ole Miss | spread | -1 -110/-110 | -1.5 +100/-120 | -1.5 +100/-120 | NEITHER |
| 37 USC @ Ole Miss | total | 66 -110/-110 | 66.5 -105/-115 | 66.5 -109/-110 | NEITHER |
| 37 USC @ Ole Miss | ml | -120/+100 | -118/-102 | -119/-101 | NEITHER |
| 38 Baylor @ Missouri | spread | -3 -105/-115 | -3 -108/-112 | -2.5 -120/+100 | NEITHER |
| 38 Baylor @ Missouri | total | 42.5 -108/-111 | 42.5 -110/-110 | 42.5 -109/-110 | NEITHER |
| 38 Baylor @ Missouri | ml | -145/+120 | -157/+130 | -175/+140 | NEITHER |
| 39 Iowa @ Notre Dame | spread | -10 -110/-109 | -10 -115/-105 | -10 -110/-109 | SEED |
| 39 Iowa @ Notre Dame | total | 43.5 -115/-105 | 43.5 -115/-105 | 43.5 -115/-105 | ESPN+SEED |
| 39 Iowa @ Notre Dame | ml | -450/+340 | -403/+310 | -450/+340 | SEED |
| 40 BYU @ Georgia | spread | -17.5 -115/-105 | -16.5 -118/-102 | -17.5 -104/-116 | NEITHER |
| 40 BYU @ Georgia | total | 50 -109/-110 | 49.5 -110/-110 | 49.5 -120/+100 | NEITHER |
| 40 BYU @ Georgia | ml | -1050/+640 | -922/+600 | -952/+600 | NEITHER |
| 41 Texas @ Wake Forest | spread | +3 +100/-120 | +3 +100/-120 | +3.5 -120/+100 | ESPN |
| 41 Texas @ Wake Forest | total | 46.5 -105/-115 | 46.5 -108/-112 | 46.5 -105/-115 | SEED |
| 41 Texas @ Wake Forest | ml | +150/-182 | +140/-170 | +150/-182 | SEED |
| 42 Oklahoma @ Wisconsin | spread | +3 -120/+100 | +3 -118/-102 | +2.5 +100/-120 | NEITHER |
| 42 Oklahoma @ Wisconsin | total | 37.5 -105/-115 | 37.5 -110/-110 | 37.5 -105/-115 | SEED |
| 42 Oklahoma @ Wisconsin | ml | +120/-145 | +124/-150 | +120/-145 | SEED |
| 43 Memphis @ Louisiana Tech | spread | +10 -112/-108 | +10.5 -112/-108 | +10.5 -116/-104 | NEITHER |
| 43 Memphis @ Louisiana Tech | total | 55.5 -115/-105 | 55.5 -112/-108 | 55.5 -115/-105 | SEED |
| 43 Memphis @ Louisiana Tech | ml | +303/-394 | +295/-381 | +320/-425 | NEITHER |
| 44 Ohio @ N Dakota St | spread | -10 -112/-108 | -10 -112/-108 | (unmatched) | ESPN |
| 44 Ohio @ N Dakota St | total | 44.5 -105/-115 | 44.5 -105/-115 | (unmatched) | ESPN |
| 44 Ohio @ N Dakota St | ml | -403/+310 | -403/+310 | (unmatched) | ESPN |
| 45 Iowa State @ LSU | spread | -7 -110/-110 | -7 -110/-110 | -7 -107/-113 | ESPN |
| 45 Iowa State @ LSU | total | 52.5 -104/-116 | 52.5 -108/-112 | 52.5 -110/-109 | NEITHER |
| 45 Iowa State @ LSU | ml | -275/+220 | -281/+225 | -275/+220 | SEED |

## 7. What would close the 19 unproven cells (run sheet, not run)

Both are read-only and need an owner input; neither is in this report.
1. Source and age per market straight from the store: `SELECT g.id, q.market, q.side, q.line, q.price, q.source, q.fetched_at FROM contest_quote q JOIN contest_game g ON g.id = q.game_id WHERE g.contest_id = 1 AND g.status = 'scheduled' ORDER BY g.id, q.market, q.side;` against the production contest database (contest id 1 per the Dec 14 snapshot, slug `bowls-2026`). This turns every "?" into a named source with a fetch time and also settles C1 directly (a `bestbook` source on games 29-31 would refute it; `espn:DraftKings` would confirm it).
2. BestBook: with the owner's key supplied through the environment (never pasted anywhere), call `GET /v2/events?league=cfb`, then `GET /v2/events/{id}/lines` per game, and run the repo's `bestbook.match_event`, `bestbook.team_sides` and `bestbook.quotes_from_lines_marked` with each game's contest names. Compare to the displayed cells. Record the call time.
3. Deployed revision: `gcloud run services describe mlb-betting` image digest and the tree it was built from, against main `6f90a2cc` (settles C4).

## 8. Fixes flagged for the parent (none shipped; each is a design call for Luc)

- F1 (C1): make quote writes source-aware so ESPN cannot overwrite BestBook, or stop the minute pass from writing pregame quotes. Today's behaviour may be intended for fairness; the code comments say the opposite order.
- F2 (C2): base the seed gate on a stored last-fetch time (the `contest_pass_state` table already exists), not on the source of stored quotes.
- F3 (C3): fix the `n` expansion (or add a `n dakota` alias) in `contest/teamnames.py`; log unmatched games at warning level and surface the unmatched count where an operator can see it.
- F4: expose per-market source and fetched-at (admin-only if needed) so an audit needs no inference.
- F5: correct the registry and docs: the OPS-110 credit and "unlisted" statements, the OPS-235 deploy evidence, `CONTEXT.md:4632`; add registry rows for the Dec 14 and Dec 18 audits and put their reports in git.
- F6: confirm Cloud Run runs the /v2 BestBook path (section 7 item 3).

## 9. Hazards found by reading code (UNPROVEN, not observed on the live board)

- Seed spread and total are dropped silently when the per-side modal lines disagree (`parlayseed.py:203`, `:207`; modal picked per side by `_best_at_line`, `:133-138`, ties by first seen).
- Finals display their last stored in-play quote (game 28 shows a 38.5 total and a +1718 moneyline after the game ended); `shown()` filters only live games (`contest/service.py:127-139`). Cosmetic.
- Pregame display has no age cutoff while placement refuses a quote older than 1,800 s (NCAAF, `contest/rules.py:28`, `contest/slips.py:296`); placement re-verifies a quote older than 300 s first (`contest/freshness.py:30`, `:142-172`).

## Appendix A: Repro A (overwrite), offline, run from the repo root

```python
import sys, tempfile, pathlib
from datetime import datetime, timedelta, timezone
sys.path.insert(0, ".")
import sqlalchemy as sa
from contest import refresh, store
from contest.rules import ContestRules
from contest.schema import ensure_schema
from contest.slips import Quote
NOW = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc); KICK = NOW + timedelta(hours=3)
eng = sa.create_engine(f"sqlite:///{pathlib.Path(tempfile.mkdtemp())/'c.db'}"); ensure_schema(eng)
cid = store.create_contest(eng, "bowls", "Bowl", ContestRules(sport="ncaaf"), NOW)
gid = store.upsert_game(eng, cid, "E1", KICK, "Duke", "Arizona")
def raw_event():  # one pregame ESPN event with DraftKings odds
    odds = [{"provider": {"name": "DraftKings"},
      "pointSpread": {"home": {"close": {"line": "+3.5", "odds": "-110"}}, "away": {"close": {"line": "-3.5", "odds": "-110"}}},
      "total": {"over": {"close": {"line": "o50.5", "odds": "-110"}}, "under": {"close": {"line": "u50.5", "odds": "-110"}}},
      "moneyline": {"home": {"close": {"odds": "+150"}}, "away": {"close": {"odds": "-180"}}}}]
    comp = {"odds": odds, "competitors": [
      {"homeAway": "home", "team": {"id": "1", "abbreviation": "ARIZ", "shortDisplayName": "Arizona"}},
      {"homeAway": "away", "team": {"id": "2", "abbreviation": "DUKE", "shortDisplayName": "Duke"}}]}
    return {"id": "E1", "date": KICK.strftime("%Y-%m-%dT%H:%MZ"), "season": {"slug": "postseason"},
            "status": {"type": {"name": "STATUS_SCHEDULED", "state": "pre", "completed": False}}, "competitions": [comp]}
store.write_quotes(eng, gid, {("spread", "home"): Quote(3.0, -105, NOW), ("spread", "away"): Quote(-3.0, -108, NOW)}, NOW, source="bestbook")
refresh.halftime_refresh(eng, "bowls", NOW + timedelta(minutes=1), http=lambda url, params=None: {"events": [raw_event()]})
print({k: (v.line, v.price, v.source) for k, v in store.load_board(eng, cid).items() if k[1] == "spread"})
```

## Appendix B: Repro B (seed gate), outline

Same engine setup; a fake ParlayAPI callable returning one event with two bookmakers (Arizona Wildcats / Duke Blue Devils, h2h, spreads +/-3.5, totals 50.5) and counting calls. For each of four times 20 minutes apart: `sync_events(eng, cid, [parsed ESPN event], t)` then `parlayseed.parlay_seed_refresh(eng, "bowls", t, http=fake, api_key="x")`. Result: 4 calls. Control: the same four `parlay_seed_refresh` calls with no `sync_events` in front: 1 call. Files used for the live comparison were kept in the session scratch folder, not committed.

## Appendix C: Method notes

- Reads: GCS listing and two object reads in the project bucket, one public page GET, six public ESPN GETs. No writes, no secrets, no scheduler, Cloud Run or database access.
- The Dec 14 snapshot contains member data; only its `games` and `quotes` sections were used and the local copy was removed.
- Not done in this item by design: no deploy, no config change, no matcher fix.
