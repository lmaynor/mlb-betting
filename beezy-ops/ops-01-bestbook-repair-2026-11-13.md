# OPS-01 — BestBook feed repair (2026-11-13)

## Verdict

**Root cause proven: BestBook rebuilt its front end in Nov 2026 and moved `bb`-token issuance behind a browser Cloudflare Turnstile check. The old plain-HTTP bootstrap cannot be repaired in place — the server no longer issues the cookie to any non-browser client.** The fix that keeps the existing mechanism alive (persist a browser-issued token, renew it over plain HTTP) is built and in **PR #284** (not merged, per instructions), together with the missing monitor alert and publish history. The feed itself is **not flowing yet**: restoration needs (1) PR #284 merged + the feeds image rebuilt + bb-live-* jobs updated, (2) a one-time seed only a human browser session can produce (Luc: the `bb` cookie value from opening bestbook.app), and (3) a post-seed check that the crawl prices events again, because the Nov 5 stream change could not be re-probed without a token.

## Diagnosis (evidence)

### Timeline

| When (UTC) | State | Evidence |
|---|---|---|
| 2026-11-04 23:20Z run | Last success; wrote latest.json + game_lines_latest.json at 23:22Z | Cloud Run executions (bb-live-nba 24/24 ok on Nov 3–4); GCS object timestamps |
| From 2026-11-05 00:20Z | Every run of every bb-live-* job fails (NBA: 0/24 ok per day, every day, through Nov 14) | Executions list, all four jobs |
| Nov 5–8 failure mode | Bootstrap still worked (slate listed 14 NBA events) but crawls priced nothing: `publish: false, why: "games listed but no prices found", events_priced: 0, quotes: 0`; one retry logged `undecodable SSE line (196432 bytes)` | Cloud Logging, bb-live-nba 2026-11-05T00:21–00:28Z |
| From ~Nov 9 | Bootstrap itself dead: 6 retries of `homepage did not set a bb token cookie`, then `BestBookError: SSE /events: gave up after 6 consecutive failed attempts` | Cloud Logging, bb-live-nba 2026-11-14T02:22Z (identical shape in every recent execution of all four jobs) |

So the "dead since Nov 9" framing was the second stage. Stage one (Nov 5) killed the prices; stage two (~Nov 9) killed token issuance. The last published NBA payload already shows the split: `events_priced: 0, quotes: 0` but `game_lines_quotes: 14,212` — props died on Nov 4's runs too; game lines carried the publish until Nov 5.

### What the site does now (probed live 2026-11-14 ~02:52Z)

- `GET https://bestbook.app/` → 200, **no `Set-Cookie` header at all** (was: sets the `bb` cookie).
- `GET /t` with no cookie → **403** (was: 204 + fresh cookie). `POST /t` with a bogus token → **403**.
- `GET /events?game=all&rows=0&src=direct` with no cookie → `Open https://bestbook.app to see this.` (unchanged refusal).
- The homepage's own inline script (read from the served page) creates `window.bbGate`: it renders a Cloudflare Turnstile widget (interaction-only) and on callback does `fetch('/t', {method: 'POST', body: {ts: <turnstile token>, wd: navigator.webdriver === true}})`; only a 204 there resolves the gate and lets the app open its streams. The app's own comments date the gate work to 11/09–11/12 ("the Turnstile gate (web.mjs tsGate)"; telemetry refusals counted "11/09-11/12"), and note token expiry is now ~1 h (was 24 h) with hourly GET /t renewal in the browser.
- Renewal is the surviving plain-HTTP path: the shipped app renews an existing cookie with plain `GET /t` (403 → full reload → new Turnstile pass). That is what PR #284 builds on.

Nothing on our side changed around Nov 5 or Nov 9 — no repo deploy, job edit, or secret rotation in the window; the jobs' definitions today match `deploy/setup_bestbook_live.sh` (secret reference `mlb-gcs-bucket:latest` resolves normally and is unrelated to BestBook auth; there is no BestBook credential — the cookie was the whole auth model).

### Why it stayed silent for 9 days

- `monitor_ops.py` had **no check on any `Odds/bestbook_live/*` key** (it checks SGO, BettingPros, projections, model picks — not BestBook).
- Its scheduler check sees the Cloud Scheduler trigger call, which succeeds; the failing Cloud Run executions downstream are invisible to it.
- `latest.json` is only ever overwritten by a publishable crawl (`publishable()` correctly refused every empty crawl and exited 1), so the files simply froze at Nov 4 23:22Z — safe behavior, but with no watcher it read as "stale data" downstream instead of an alarm. There is also no history: each publish overwrites the same key.

## What changed — PR #284

Branch `fix/ops-01-bestbook-token-monitor`, https://github.com/lmaynor/mlb-betting/pull/284 (open, unmerged).

1. **`mlb_core/odds/bestbook.py` — token persistence + renewal.** `bootstrap()` first loads a browser-issued token from the GCS state object `Odds/bestbook_live/token_state.json`, sets it, and renews via GET /t; `renew_token()` persists any rotated value back. A dead seed falls back to the homepage path and fails with the gate and the remedy in the error text (verified live from this VM: the new error names the Turnstile gate and the state-object remedy). Token value is never logged; persistence is fully guarded so a storage problem degrades to the old behavior, never a new failure. Module docstring updated to the Nov 2026 transport facts.
2. **`mlb/runners/monitor_ops.py` — `_check_bestbook_live`, wired into `run()`.** In-season (month windows matching the deploy crons), per sport: latest.json older than 3 h → stale failure naming the bb-live job; a fresh file whose counts show upcoming events with 0 priced events and 0 game-line quotes → "feed empty" failure (the Nov 5–8 shape). Bucket-unreadable stays silent, matching the file's existing contract.
3. **`ev/bestbook_events.py` — publish history.** Every publish also writes dated copies under `Odds/bestbook_live/{sport}/history/{day}/latest-{HHMMSS}.json` (and `game_lines-{HHMMSS}.json` when written). History failures are logged and swallowed — evidence, never a publish dependency.
4. **CONTEXT.md** BestBook entry gains the dated token-gate note.
5. **Tests** — token seed renewal / dead-seed gate message / rotation persistence / no-bucket fallback; monitor stale / fresh-but-empty / healthy / offseason / unreadable; the two existing write-set assertions updated for the history copy. **119 targeted tests pass** (test_bestbook, test_bestbook_events, test_bestbook_game_lines, test_bestbook_cbb, test_monitor_ops, test_game_odds_board, test_daily_projections_live).

## Alerting — shown firing

The new check run against the live bucket tonight (2026-11-14 ~03:0x CT) returns exactly the alert that should have fired on Nov 5:

```
4 failure(s):
 - NFL BestBook live lines stale: `Odds/bestbook_live/nfl/latest.json` 219.7h old (bb-live-nfl job)
 - NHL BestBook live lines stale: `Odds/bestbook_live/nhl/latest.json` 219.7h old (bb-live-nhl job)
 - NBA BestBook live lines stale: `Odds/bestbook_live/nba/latest.json` 219.7h old (bb-live-nba job)
 - CBB BestBook live lines stale: `Odds/bestbook_live/cbb/latest.json` 220.2h old (bb-live-cbb job)
```

monitor_ops posts these to the ops Discord webhook on its daily run once the PR is deployed; the check itself is also covered by unit tests for the stale and fresh-but-empty shapes.

## Verification numbers (before / after)

| Measure | Before (now) | After |
|---|---|---|
| latest.json / game_lines_latest.json last write | 2026-11-04 23:22 UTC, all four sports | Pending — no post-repair run is possible until the seed exists |
| Priced output in last write | NBA: events_priced 0 / quotes 0; game_lines_quotes 14,212 (NFL file 1.44 MB, NBA 1.09 MB, NHL 189 KB, CBB 287 KB) | Must be confirmed on the first seeded run (see blockers) |
| bb-live-* executions | 100% failing since 2026-11-05 00:20Z | — |
| Alerting on this state | none (9 days silent) | `_check_bestbook_live` fires 4 failures on the current state (above) |

## Still blocked, and on whom

1. **A browser-issued `bb` cookie — on Luc.** The token is only issued after a Turnstile pass in a real browser. What is needed, exactly: open https://bestbook.app in any browser, read the `bb` cookie value (devtools → Application → Cookies), and plant it as `{"bb": "<value>"}` at `Odds/bestbook_live/token_state.json` in the data bucket (I can plant it if the value is handed over; it is a session token for a free feed and is referred to by name only in this report). Because the token's life is ~1 h, the seed must be planted close to a job run; after merge + deploy, each hourly run renews it and the chain sustains itself. If a run is ever missed past expiry, the monitor alert will say the feed is stale and a re-seed is the fix.
2. **Merge + deploy — normal flow.** PR #284 is unmerged by design. After merge: rebuild the feeds image and update the four bb-live-* jobs (the existing `build_all_images.sh` / `setup_bestbook_live.sh` flow). Until then the deployed image still runs the old bootstrap and keeps failing hourly.
3. **Post-seed stream validation — first run after seeding.** The Nov 5 stage-one change (per-game streams returning nothing parseable, one 196 KB undecodable SSE line) happened behind the old token and cannot be re-probed today without a valid one. The first seeded run's `BESTBOOK_LIVE` log line is the verdict: if `events_priced` is still 0 with a live token, the remaining work is a parser update against the current stream shape, and the new history writes will bank the evidence to do it from.
4. **Not attempted, by design:** defeating the Turnstile check itself (token forgery, webdriver spoofing). The site's token POST explicitly reports automation (`wd`), and the honest routes are the browser-issued seed above or dropping BestBook as a source. A scripted-browser feasibility test from this VM also could not be completed (the sandbox's stock browser is harness-bound and the standalone Chrome attempt could not traverse the egress proxy), so no claim is made either way about automated-browser issuance from Cloud Run egress.
