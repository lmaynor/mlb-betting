# RotoWire resolver fix + historic prose pull — 2026-11-11

## Bottom line

The resolver is fixed, verified live, and sits in open PR #240; the seed gate passed with exact ID matches on all three seeds. The historic prose pull did **not** run. A one-player smoke pull exposed two further live defects in the shipped fetcher/parser (not the resolver) that silently corrupt the parsed output: the run banked one garbage record for Paolo Banchero and reported it as a clean finish. Because this task's scope fence limits changes to the resolver and its tests and forbids altering the puller's paging or parsing, I stopped before the full pull rather than bank corrupted prose for 417 players. The archive surface itself is proven good when driven the way the Nov 11 prose check drove it (probe 5 below). The only blocker is a small, fully specified fetcher/parser fix, which needs Luc's go-ahead because it widens the authorized scope.

Everything below traces to a saved file under `~/workspace/beezy/rotowire-fix-evidence/`.

## 1. The live resolver route

**Route:** `GET https://www.rotowire.com/frontend/ajax/search-players.php?searchTerm=<name>&sport=NBA`, the site search box's own typeahead endpoint (found in the nav bundle, `probe2_nav_js.js`; it appears twice in the bundle as `url: "/frontend/ajax/search-players.php"`).

**Response shape (verified live):** HTTP 200 JSON `{"success": true, "players": [{"rotoPlayerID": "3572", "link": "/basketball/player/joel-embiid-3572", "name": "Joel Embiid", "span": "C", "text": "PHI", ...}]}`. The `link` path carries both the slug and the ID, and `rotoPlayerID` repeats the ID.

Verification evidence (all with the puller's anonymized headers: generic Chrome UA, no project identifiers, no login, no cookies):

- `probe3_embiid.json` / `probe3_leonard.json` / `probe3_banchero.json`: each seed name returns exactly one player, with IDs 3572 / 3195 / 5700.
- `probe4_luka_doncic.json`: "Luka Doncic" → one match, 4396 (RotoWire stores the name ASCII-folded; slug equality still works).
- `probe4_pj_tucker.json`: "P.J. Tucker" → one match, 2708, link slug `pj-tucker` (punctuation dropped, not hyphenated — this is why the resolver matches slugs on their alphanumeric skeleton; the module's `slugify` alone produces `p-j-tucker` and would have failed this name).
- `probe4_zzzqqq_nnnexist.json`: a nonsense name returns 200, `success: true`, `players: []` — a clean empty shape, no error.

Dead ends recorded: the shipped `/search?query=` route 404s (the original defect), and a guessed `/players.php` guess from probe 1 is not the route. No 403 or 429 was encountered anywhere in this session.

## 2. The fix PR

- **PR #240** — https://github.com/lmaynor/mlb-betting/pull/240 — branch `fix/rotowire-resolver-typeahead`, off main `2c20d87f`, OPEN and unmerged (merging stays Luc's call). Remote commit `59e9954`; both pushed files verified byte-identical to the worktree by git blob SHA (`4c346ca3…` for the module, `0bfd02c2…` for the tests). Worktree: `~/workspace/mlb-betting-rotowire-fix`.
- **Change:** `resolve_player` in `nba/data/rotowire_archive.py` now queries the typeahead endpoint. A resolution counts only on a confident match: exactly one returned player whose `link` parses, whose `rotoPlayerID` agrees with the link's ID, and whose link slug matches the query name on the alphanumeric skeleton. Zero or ambiguous matches return `None`; a non-200 or non-JSON response raises, so a blocked or changed route fails loudly instead of silently emptying the map. The dead `SEARCH_URL` constant is replaced by `TYPEAHEAD_URL` / `TYPEAHEAD_SPORT`. Paging, windowing, banking, pacing, and header posture are untouched.
- **Tests:** `tests/test_rotowire_archive.py` — 26 passed (the resolver tests were rebuilt on the probed live payload shape: exact match + request shape, exact-slug selection among several results, the punctuation slug, empty/ambiguous → None, ID-field/link disagreement → None, non-200 raises). With the adjacent suites (`test_nba_injury_bank.py`, `test_nba_espn_injuries.py`): 41 passed.

## 3. Seed gate (hard gate — passed)

The fixed resolver, run live from the PR branch code through `seed_gate.py`, returned (saved verbatim in `seed_gate.json`):

| Player | Expected | Returned | Slug |
|---|---|---|---|
| Joel Embiid | 3572 | **3572** | joel-embiid |
| Kawhi Leonard | 3195 | **3195** | kawhi-leonard |
| Paolo Banchero | 5700 | **5700** | paolo-banchero |

All three exact. The gate authorized proceeding to pull preparation.

## 4. Case population: built, with one more build-vs-design deviation found

The banked hoopR box scores were downloaded from `NBA/hoopr/player_boxscores/player_box_{2022..2026}.parquet` (173,098 rows; game dates 2021-10-19 → 2026-06-13; combined frame at `boxscores/player_boxscores_2022_2026.parquet`).

**The shipped `build_case_set` does not produce the design population.** It walks each player's own box-score rows looking for consecutive DNP rows, but ESPN omits long-term injured players from box scores entirely: Kawhi Leonard has **zero** `did_not_play` rows in five seasons of banked data, Banchero one, and their signature absences are simply missing rows. The shipped builder emits 182 cases over 129 players (`cases.json`, `case_stats.json`) — and **zero cases for all three seeds**, so the runner as shipped would not even fetch the seed players' archives.

The spike's method (minutes-restriction-unders-spike, section 2) walks the **team game calendar**: a spell is consecutive team games the player did not play, bounded by played games, with UNLISTED absences (no box-score rows at all) as the largest class. Rebuilt that way at the module's own thresholds (missed ≥ 4, prior-8 baseline ≥ 18, same non-injury exclusion rule; builder at `build_gap_cases.py`):

- **1,318 cases, 417 distinct players** (`cases_gap.json`, `gap_case_stats.json`); by season 265 / 230 / 217 / 309 / 297 (2022–2026); return dates 2021-11-20 → 2026-05-18; 876 cases are UNLISTED (no DNP reasons recorded). Overlap with the shipped builder's set: 169 of its 182 (13 of its cases fall outside the calendar walk, mostly cross-team stints).
- Seed cases now present and recognizable: Kawhi Leonard — 2024-01-01, 2024-04-23, **2025-01-04** (the verified return), 2025-11-23. Paolo Banchero — 2022-11-25, **2025-01-10** (oblique return), 2025-12-05. Joel Embiid — 12 cases including 2024-04-02 (post-surgery return) and 2024-11-12 (2024-25 debut).

The checkpointed pull driver is written and ready (`run_pull.py`: paced map resolution with abort-on-block, then per-player pulls through the module's own gated `run_historic_pull`, delay 2.6s + jitter 0.5, per-player progress JSONL). The 417-name resolution phase was deliberately **not** spent once the pull was blocked upstream.

## 5. The pull: stopped at the smoke run — two fetcher/parser defects

Before the full run, a smoke pull for Banchero alone (his real cases, full walk to his 2022-11-25 window) executed through the gated entry point. Result (`pull_progress.jsonl`): status "banked", 2 requests, stopped `no_more_updates`, **1 record**. That record is corrupt: its headline and body are a concatenation of the entire player page's text (saved record reviewed in full from `parsed/5700.jsonl`). Two defects, both in the shipped fetcher/parser, neither in the resolver:

1. **The cursor is never seeded.** `fetch_player_archive` makes its first AJAX call with no `lastUpdateTime`. The live server rejects that: the banked `raw/5700/ajax_0001.json` is the 49-byte body `{"error":"The Last Update Time cannot be empty."}`. The fetcher then treats the error payload as a clean end of archive (no `newLastUpdateTime` → break, stopped = `no_more_updates`) instead of raising — a silent truncation recorded as success. The initial cursor actually lives on the player page itself: the banked page carries `data-last-update-time="2026-10-21 19:24:13.360"` and `data-num-updates="25"`.
2. **The fragment parser collapses live markup into one record.** `_UpdateHTMLParser` tracks container depth by counting start/end tags, but live `news-update` blocks contain void elements (`<img>`, `<br>`) with no end tags, so the depth never returns to zero and every block nests inside the first. (The live blocks otherwise match the parser's landmark design: `.news-update__headline`, `.news-update__timestamp` in "October 23, 2026" form, `.news-update__news` body, `.news-update__inj` tag, gated `.news-update__analysis`.) The test fixtures were hand-built without void elements, so the suite never saw this — the same fake-only testing failure class as the resolver.

**Proof the archive surface itself works** (`probe5_ajax_cursor.py`, `probe5_summary.json`, payloads saved): seeding `lastUpdateTime` from the banked page's attribute, two paced calls returned 200 with exactly **100 updates each** (`updatesHTML` with 100 headline/timestamp pairs per call, `numUpdates=100` honored), threading `newLastUpdateTime` 2025-04-25 22:57:42.090 → 2024-02-14 08:48:03.647, `noMoreUpdates: false` both times. That is precisely the flow the Nov 11 prose check documented; the shipped fetcher just does not implement its first step.

**Live request accounting for this session:** 18 RotoWire requests total (probe 1: 3, probe 2: 2, probe 3: 3, probe 4: 3, seed gate: 3, smoke: 2, probe 5: 2), all at polite pacing with the anonymized headers. No 403/429, no objection signal from the site. The full pull (417 players; the plan's own estimate is 3 requests/player average, with deep-archive veterans running ~10) was never started.

## 6. Banked-output state (verification, partial by necessity)

The prefix `NBA/news/rotowire_archive/` currently holds exactly three objects, all from the smoke run:

| Key | Bytes | State |
|---|---|---|
| `raw/5700/page.html` | 644,256 | Genuine live capture, reusable as a real parser fixture |
| `raw/5700/ajax_0001.json` | 49 | The server's error payload, kept as defect evidence |
| `parsed/5700.jsonl` | 17,050 | **Corrupt** — one concatenated mega-record; do not use |

Nothing else was written to GCS. A corrected re-run self-heals the prefix: banking rewrites `parsed/{id}.jsonl` wholesale and raw pages by sequence number. Full step-5 verification (row counts, date span, seed windows) cannot be performed because the pull did not run; it is owed after the fix.

## 7. What the fix needs to be (for Luc's authorization)

Contained to `fetch_player_archive` + `_UpdateHTMLParser` in the same module, plus fixtures:

1. Seed the first AJAX cursor from the player page's `data-last-update-time` attribute; keep threading `newLastUpdateTime` after that.
2. Raise on AJAX payloads carrying an `error` key or missing the expected keys, instead of treating them as end-of-archive.
3. Fix parser depth accounting for void elements, and classify the `__news` segment as the body field.
4. Rebuild the parser fixtures from real captures (the banked Banchero page and the two probe-5 payloads are on disk now) and re-gate live on a full seed archive walk (Embiid ≈ 9–10 requests to 2021) before the full pull.

Once that lands, everything else is ready: case set built (1,318 cases / 417 players), driver written and checkpointed, resolver proven. Estimated full-pull cost stays ~1,700–2,400 requests at ≥2.5s pacing.

## 8. Closing state

- **Done and durable:** the resolver route discovery, PR #240 (open, unmerged, Luc's call), the live seed gate, the design case population, and a ready-to-fire pull driver.
- **Not done:** the historic prose pull itself — stopped at smoke on the two defects above, with the corrupt single-player bank flagged rather than dressed up.
- **Arm T is therefore still blocked on the prose side** (not unblocked, as a completed pull would have made it); it remains additionally gated on Arm S prediction frames from the minutes coordinator and the cleansing view, untouched by this run. Nothing in the minutes coordinator's worktree, processes, or the `NBA/injuries/official/` prefix was touched.
