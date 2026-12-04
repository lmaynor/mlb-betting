# NBC Sports prose pull: primary corpus for Arm T (2026-11-11/12)

## Bottom line

Per Luc's redirect on Nov 11, 2026 (~23:46 CT), the prose pull switched from
RotoWire to NBC Sports as the primary source (Luc's basis, recorded as his
representation: NBC Sports and RotoWire are the same parent company). The NBC
puller is built, tested, and merged into an open PR (#241, unmerged; merging
is Luc's call). The seed gate passed behaviorally for all three seeds. The
smoke passed exactly (Melton: 612 of 612 verified items banked). Resolution
finished at 386 of 417 case players. The full pull is IN PROGRESS at this
writing: 14 players banked, 4,216 full records, zero HTTP blocks, and it is
checkpointed so any interruption resumes where it stopped. The RotoWire side
stopped cleanly at the redirect with 258 players and 71,193 records banked;
PR #240 stays open and untouched.

## 1. The RotoWire stop

State at the redirect, recorded in
~/workspace/beezy/rotowire-fix-evidence/rotowire_stop_state.json and the
checkpoint files beside it:

- The three fixes (fetcher cursor seeding, void-safe parser, team-calendar
  case builder) had landed and been pushed to PR #240 (branch
  fix/rotowire-resolver-typeahead, remote commit e3634411; local worktree
  ~/workspace/mlb-betting-rotowire-fix clean at 4a6e0f6). The case builder
  reproduced the validated population exactly: 1,318 cases / 417 players,
  zero field diffs against the reference build. That population is
  source-independent and carries over to NBC unchanged; it is the case set
  this pull pages against.
- The fixed-code smoke passed from banked files before the redirect
  (Banchero 5,700: 333 records; Embiid 3,572: 906 records). Note: this smoke
  overwrote the corrupt parsed/5700.jsonl wholesale BEFORE the redirect
  arrived, so that file is now the verified smoke output, not the corrupt
  artifact the redirect assumed was still in place.
- The full RotoWire pull was mid-flight when the redirect landed and was
  stopped at that point: resolution had resolved 370 of 417 names (47
  unresolved, 26 of them generational-suffix names holding 151 of 1,318
  cases, 11.5 percent; flagged as a resolver-matching pattern, not fixed,
  out of scope under the redirect), and phase 2 had banked 258 players /
  71,193 parsed records / 973 requests with 0 failures. Prefix
  NBA/news/rotowire_archive/ holds 1,233 objects (258 parsed + 975 raw),
  289,980,953 bytes. Nothing RotoWire-side is running, and nothing on that
  side has been touched since.

## 2. The NBC build

New module nba/data/nbcsports_archive.py plus guarded runner
scripts/pull_nbcsports_prose.py, in the RotoWire puller's style: the pull
runs only with --execute AND NBCSPORTS_PULL_ENABLED=1; refusal paths are
tested. Banking is to the NEW prefix NBA/news/nbcsports_archive/ (raw pages,
parsed JSONL, mentions JSONL). Nothing writes to the rotowire prefix.

- PR: #241 (branch feat/nbcsports-prose-archive off main 2c20d87f), open and
  unmerged. Two commits: de3e825 (the puller) and d94055e1 (the id
  generalization below).
- Tests: 28 offline tests pass, built on verbatim live captures (Melton
  pages 1, 2, 30; Embiid page 1; full captures in
  ~/workspace/beezy/nbcsports-evidence/). Coverage includes clamp
  termination, window stop, subject-vs-mention marking, timestamp parsing,
  the three dedupe levels, the guard refusals, and the id forms below.
- Surface: GET https://www.nbcsports.com/nba/{slug}/{id}/news[?p=N],
  server-rendered PlayerNewsPost blocks, exactly 10 per page, newest first.
  Past-the-end page requests clamp to the last page. Each block carries its
  subject (name-container link), headline (the stat-line sentence),
  untruncated body, author, a Source line on injury/lineup/transaction
  items, an item type, and a precise data-date timestamp (ISO 8601 UTC).
- Caveat A (tagged feed) confirmed and handled: most items on a player's
  page are teammates' blurbs that mention him (Melton page 2: 2 of 10
  subject, matching Luc's live read). Everything is banked; each item
  records its headline subject and a subject-vs-mention mark. Nothing is
  filtered at banking.
- Caveat B (migration stratum): items dated 2018-09-14 are flagged
  migration_stratum in the parsed output. Case windows start Oct 2021, so
  the stratum should never intersect a case; Melton's banked corpus
  (paged to the bottom) starts 2018-09-15 UTC and carries no flagged rows.

## 3. Resolution: two id forms, three routes

There were no pre-known NBC ids. What the live work established:

- Player ids come in TWO forms: legacy numeric ids and Brightspot UUIDs
  (James Harden: 00000188-9cf0-da6b-abd8-fcfdc2a301c5). Each player's blocks
  consistently use his own form, and both forms serve the identical /news
  feed. Ids are strings throughout the module (PR #241's second commit);
  the ledger reader coerces pre-generalization int ids to strings so the
  smoke's banked state joins the same identity space.
- Route 1, site search (/search?q=), with confident skeleton matching only:
  the three seeds resolved in a single pass (below). Coverage proved
  per-query inconsistent: the first full pass resolved 244 of 417, and a
  checkpointed retry pass resolved 84 more as the results module's
  rendering varied between runs.
- Route 2, the site's published sitemap index (sitemap.xml, 275 monthly
  files): harvested newest-first with extract_player_links; it enumerates
  player pages in both id forms and resolved most of the remainder.
  Multi-id candidates were disambiguated by probing each candidate's live
  /news page 1.
- Final: 386 of 417 resolved (92.5 percent). The 31 unresolved hold 61 of
  1,318 cases (4.6 percent). Four are generational-suffix names (Jimmy
  Butler III 9 cases, Robert Williams III 5, Reggie Bullock Jr. 2, Jeff
  Dowtin Jr. 1; 17 cases) where NBC's slug likely drops the suffix; several
  others are retired players (Carmelo Anthony, Rajon Rondo, LaMarcus
  Aldridge, Kemba Walker) who may have no live NBC page. A suffix-stripped
  retry round was scoped but NOT run: it was not to compete with the pull
  for the pacing budget. The map is at
  ~/workspace/beezy/nbcsports-evidence/nbc_player_map.csv; the full audit
  trail is nbc_resolution.jsonl and nbc_sitemap_harvest.json beside it.

Seed gate (behavioral, from each seed's actual pages, as required):

- Joel Embiid: id 10488 (joel-embiid). Gate evaluated from his banked smoke:
  4 subject items in the Apr 2024 return window (detail in section 6).
- Kawhi Leonard: id 9568 (kawhi-leonard). Probe paged 24 requests to his
  window: 4 subject items Dec 25, 2024 to Jan 4, 2025 (detail in section 6).
- Paolo Banchero: id 11269 (paolo-banchero). Probe paged 16 requests: 6
  subject items Dec 31, 2024 to Jan 10, 2025, ending with the Jan 10 item
  naming him in the starting lineup against Milwaukee on return day.

## 4. Smoke (passed, verified from banked files)

- Melton (10744), paged with NO window cutoff to the archive bottom: 63
  requests, stopped "clamped" (the level-1 page detector caught the
  past-the-end repeat), 612 full records banked, and the items counted
  across his banked raw pages total exactly 612, matching the verified
  live read (62 pages / 612 items). 376 of the 612 are subject items.
- Embiid (10488), window cutoff 2021-10-18: 82 requests, stopped
  passed_oldest_window, 802 full records (740 subject), span
  2021-10-06..2026-11-11, plus 18 mention references (cross-player dedupe
  firing already in the smoke).
- Read-back checks on both files: zero duplicate corpus keys, timestamps
  parsed on every row, subject/mention marks present, max body length
  1,125 characters (no whole-page concatenation).

## 5. Full pull: status at this writing (IN PROGRESS)

Driver: ~/workspace/beezy/nbcsports-evidence/run_pull_nbc.py, checkpointed
(resolution JSONL, ledger checkpoint after every player, progress JSONL).
Posture throughout: anonymized generic-Chrome headers exactly as built, no
login or cookies, 2.6s pacing plus jitter, internal calibration use only.

- Banked so far: 14 players, 431 pull requests, 4,216 full parsed records,
  76 mention references. Prefix NBA/news/nbcsports_archive/: 448 objects
  (430 raw pages, 14 parsed, 4 mentions), 287,533,904 bytes. Banked span
  2018-09-15..2026-11-12. Stopped reasons so far: 13 passed_oldest_window,
  1 clamped.
- Failures so far: 6 player attempts, all transient infrastructure (5
  ReadTimeout, 1 ProxyError when the VM egress proxy dropped a connection);
  ZERO HTTP 403/429 or any block signal. History: the first phase-2 run
  banked 3 players, then hit a timeout cluster and the driver's
  5-consecutive-failure rule aborted it as systematic; the resume (current
  process) added a 60s timeout plus one retry on transient errors and has
  run clean apart from the single proxy failure, which a later resume
  retries automatically (failed players are not marked banked).
- Remaining: about 372 resolved players. At the mandated pacing and the
  observed page volumes this is a multi-hour run. The process is detached
  and keeps banking; if the VM restarts, relaunch the same driver command
  (env gates NBCSPORTS_PULL_ENABLED=1 plus the GCS env) and it resumes
  from the checkpoints: resolution replays from its JSONL in minutes and
  phase 2 skips banked players.
- Dedupe catches so far (streaming, per Luc's three-level design):
  level 1 (page-level clamp/all-seen stops): 1 stop (Melton's clamp; the
  window rule ends most players before an all-seen page occurs);
  level 2 (within-player repeats dropped pre-banking): 0 so far (NBC's
  pages do not overlap within a player in what has been paged);
  level 3 (cross-player items banked once, later appearances recorded as
  mentions): 76 mention references against 4,236 corpus items.

## 6. Verification from banked artifacts (partial; grows with the pull)

- Dedupe sanity across the 14 banked players' parsed files: 4,216 rows,
  ZERO duplicate corpus keys (published_ts, headline, subject).
- Embiid Apr 2024 spot-parse, from banked NBC rows (window Mar 23 to
  Apr 2, 2024): 5 items, 4 subject plus 1 mention (a Tyrese Maxey item
  carrying Embiid's status). The trajectory NBC carried: Apr 1, "expected
  to return this week" (Wojnarowski, via ESPN); Apr 2, "questionable for
  Tuesday's game against the Thunder" (Lauren Rosen); Apr 2, Wojnarowski:
  "expected to make his return on Tuesday"; Apr 2, the 76ers on X: "will
  make his return to the lineup against the Thunder on Tuesday and start."
  Reported as NBC carried it, not graded against RotoWire's blurbs.
- Kawhi Dec 29, 2024 to Jan 5, 2025 spot-parse: his phase-2 banking is
  still ahead in the pull order, so the banked-file spot-parse is PENDING.
  The gate probe (unbanked fetch, saved at gate_results.json) found 4
  subject items in Dec 25 to Jan 4: Dec 27, will not play Friday and will
  not travel; Dec 28, the Clippers set January 4th against Atlanta as the
  target debut; Jan 4, Law Murray: will NOT make his season debut
  Saturday; Jan 4, Chris Haynes: WILL make his season debut Saturday.
  The contradictory pair is both there, which is what the corpus needs;
  the banked confirmation lands when his pull completes.

## 7. Closing state

- The NBC corpus is Arm T's primary prose source and is banking now under
  NBA/news/nbcsports_archive/; the case population it serves is the
  validated team-calendar set (1,318 cases / 417 players).
- Arm T itself remains gated on its own run authorization plus the
  cleansing view (and Arm S frames from the separate minutes
  coordinator). Nothing in this run touched that coordinator's worktree,
  processes, or the NBA/injuries/official/ prefix.
- Open items for Luc: merge calls on PR #240 (RotoWire stack) and PR #241
  (NBC puller); the optional suffix-stripped resolution round for up to
  17 more cases (Butler III, Williams III, Bullock Jr., Dowtin Jr.); the
  31 unresolved players (4.6 percent of cases) stand as the corpus's known
  gap unless that round runs.
- Evidence: ~/workspace/beezy/nbcsports-evidence/ (module captures, gate
  results, smoke results, resolution and harvest checkpoints, ledger
  checkpoint, progress JSONL, pull logs) and
  ~/workspace/beezy/rotowire-fix-evidence/ (the RotoWire record).
