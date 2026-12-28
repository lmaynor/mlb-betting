# Registry refresh, Dec 27, 2026 (shopping-list item 14)

## Plain language

The front matter and the "In-flight epics rollup" in beezy-docs/WORKSTREAMS.md still read Nov 13, 2026. I re-derived the rollup from the rows as they stand through Dec 27, 2026 (the newest row text is OPS-235, Dec 27 evening), added a refresh paragraph to the front matter, and fixed the one standing checker citation in the OPS-231 row. No other row was touched: the diff changes exactly one definition row (OPS-231), and OPS-226 is byte-identical to before. All statements in the new rollup come from row text; where a dated judgment has no recorded outcome the rollup says so instead of guessing.

The rollup grew from 17 to 20 lines. New lines: MAK (maker lane), MOD (model operationalization), AEO (AI-engine discoverability). Every other prefix kept its line. The old lines were rewritten because their "in flight" and "next milestone" cells described Nov 13 state (for example, the NHL "saves + skater judgments (Dec 21 / Dec 28)" and "OPS ... nothing pending").

## What changed in the file (git diff --stat: one file, 25 insertions, 20 deletions)

1. Front matter: one added paragraph after the Status line (refreshed Dec 27, 2026; 500 definition rows; 20 prefixes: the seven in rule 1 plus MAK, BNK, VND, PRD, RES, NBA, NFL, NHL, MLB, MOD, SOC, AUT, AEO). The original "Created Nov 13, 2026" and "Status: ADOPTED" paragraphs are unchanged.
2. Rollup heading and intro: now "refreshed Dec 27, 2026; first written Nov 13, 2026"; intro says each line cites row IDs; the 277-PR count is marked as of Nov 13 and not refreshed (I did not and could not recount PRs).
3. Rollup table: all 17 old lines replaced, 3 added (below).
4. OPS-231 citation fix (below).

Table integrity: the rollup is still a 4-column table (same header, every line has 5 pipe characters). Definition-row set is identical before and after (500 rows, same IDs, no duplicates). The only changed definition row is OPS-231, and its pipe count is unchanged (5). The new rollup lines do not start with a PREFIX-NN id, so the checker's row regex does not see them. All new text is ASCII with no em dashes.

## Before / after for each rollup line, with sources

### MIN
Source rows: MIN-01 to MIN-08

Before: Status: chapter closed | In flight: MIN-02 killed on its grade; MIN-01 is the serving reference; ingestion backlog (MIN-06 alias, MIN-07 injury PDF, MIN-08 official T-60) MERGED Nov 13, 2026 in the final batch (#282, #286, #288; main 682e5315) | Next: MIN-07 backfill remainder resumes losslessly on the gated command; MIN-08 provisioned live Nov 13, 2026 (job + scheduler `nba-official-capture`)

After: Status: chapter closed | In flight: MIN-01 live reference (pooled grade FAIL stands); MIN-02 and MIN-05 killed; MIN-03, MIN-06, MIN-07 merged; MIN-04 closed as primary source; MIN-07 backfill COMPLETE Nov 14, 2026 (full 1,300-request grid); MIN-08 live Nov 13, 2026 (job + scheduler `nba-official-capture`) | Next: none recorded in the rows

### DEC
Source rows: DEC-00 to DEC-09

Before: Status: merged Nov 13, 2026 (complete) | In flight: DEC stack + replacements all on main 682e5315: client #263, DEC-01 #271, DEC-02 via replacement #290 (#274 closed superseded), DEC-03 via replacement #292 (#278 closed superseded), join-audit cleanup via #293 (#287 closed superseded), DEC-04 #272 + #279, DEC-05 #277, DEC-06 #275 | Next: eval record mixed (DEC-01/DEC-04 pass, DEC-03 gate FAIL with the two-stage build awaiting Luc's go, DEC-05 frozen as diagnostic, DEC-06 near miss)

After: Status: merged (complete) except DEC-09 | In flight: DEC-00 to DEC-06 and DEC-08 merged Nov 13, 2026; DEC-07 deferred (reopening trigger failed Nov 13); DEC-08 first-basket / first-td banking accumulator live; DEC-09 first-scorer grader built + first grade run Nov 16, 2026, PR #318 recorded OPEN UNMERGED (no later merge recorded in the row) | Next: DEC-08 grade at n>=300 priced+settled; DEC-09 projects NBA ~late Dec 2026 only if settlement unblocks (First Basket judged at n=300; NBA settlement was blocked on the BNK-09 PBP mirror refresh per the Nov 18 note); NFL First TD interim n=150 unreachable until ~Sep 2027

### LAD
Source rows: LAD-01 to LAD-05

Before: Status: merged | In flight: LAD-02 fully landed Nov 13 (#265 + #280; #270 closed superseded) | Next: LAD-03 deferred to v1.1

After: Status: merged | In flight: LAD-01 live; LAD-02 merged Nov 13, 2026; LAD-04 (alt-rung +200 model-distribution test) and LAD-05 (milestone arm test) DONE Nov 16, 2026 with a NO result in every stat / market tested; LAD-03 deferred | Next: LAD-03 deferred to v1.1

### IA
Source rows: IA-01 to IA-10

Before: Status: merged | In flight: IA-01 stack landed Nov 13 (main e9617dcb), production smoke verified | Next: IA-03 per-page design pass is the open IA thread

After: Status: merged | In flight: IA-01 to IA-04, IA-06, IA-07 merged Nov 13 to Nov 15, 2026 (IA-03 per-page design pass merged Nov 13 via PR #283, so it is no longer the open thread); IA-08 (#335), IA-09 (#336) merged Nov 18; IA-10 ladder presentation (#353) merged Nov 19, 2026 | Next: IA-05 locktopus feed patterns is the only IA row not merged (backlog, added Nov 14, 2026)

### NOV
Source rows: NOV-01 to NOV-06 (NOV-03 row)

Before: Status: live, gated by fills | In flight: NOV-01 executor live (0 fills); NOV-02 NBA wiring MERGED Nov 13 (#281); NOV-03 maker study LAUNCHED Nov 14, 2026 (PR #294 MERGED Nov 14, merge commit 88d4eb99; job novig-maker-study rolled to merged-main image nov03-main-20261114; scheduler novig-maker-study-30m ENABLED, every 30 min CT; first paper fill banked Nov 14) | Next: NOV-03 scheduler has no end date: DISABLE after the Nov 28, 2026 window close; NOV-05 measurement packet unlocks as the fill sample grows

After: Status: live, maker work moved to MAK | In flight: NOV-01 paper executor live; NOV-02 merged Nov 13; NOV-03 maker study launched Nov 14, 2026 (scheduler `novig-maker-study-30m`); NOV-04 killed Nov 11; NOV-05 and NOV-06 backlog | Next: NOV-03 row says the scheduler has no end date and to disable it after Nov 28, 2026; no row records that the disable happened. Maker lane continues under MAK-01

### MAK
Source rows: MAK-01 to MAK-08 (MAK-01 and MAK-02 tails)

Before: (no line)

After: Status: ratified Nov 24, 2026 (MAK-01); the section header still reads PROPOSED | In flight: MAK-01 three-lane program (Novig offset-ladder paper lane: halt cleared Dec 15, NHL box-score backfill Dec 18); MAK-02 Kalshi RFQ lane: Lane 1B gate read scored Dec 27, 2026 as INVALID / REFINEMENT-evidence (6 admissible sessions vs 7 required, 0 episodes scored), policy not retired; MAK-03 Novig live maker and MAK-04 ProphetX quoter BUILT DARK Nov 26 (MAK-03 row records an unfixed 1-byte Novig key-id secret and no open PR as of Nov 26); MAK-05 live NFL sniper STOPPED Nov 29 (Gate A failed); MAK-06 COMPLETE Dec 4 (no arm passes); MAK-07 CBB live betting: overreaction study done Dec 22, 2026; MAK-08 ProphetX replay Dec 11 | Next: MAK-02 capture-repair status read Dec 29, 2026 18:00 UTC; re-read Jan 5, 2027 18:00 UTC (needs a depth + trades capture design)

### SGP
Source rows: SGP-01, SGP-02, BNK-08

Before: Status: live | In flight: complete | Next: nightly shift-chart retries continue

After: Status: live | In flight: SGP-01 live; SGP-02 teammate-points parlays preregistered Dec 19, 2026 but capture qualification BLOCKED Dec 19 (needs Luc's own FanDuel client; Luc away until Dec 29); BNK-08 shift-chart retries continue | Next: SGP-02 row says it closes as capture-infeasible on Dec 23 absent a Luc decision; no outcome recorded in the rows. If it ran, the preregistered decision date is Feb 8, 2027

### BNK
Source rows: BNK-01 to BNK-27

Before: Status: live | In flight: CLV banker (#221), NCAAF banker (#213), NHL loggers (#222) live; DEC-08 accumulator LIVE Nov 13, 2026: fix #289 merged, feeds image rebuilt (digest sha256:c5361353), all four schedulers ENABLED, manual executions green with banked output (priced rows await the first in-window scheduler runs) | Next: Nov 24 CLV coverage test presupposes a 14-day live run (11 days actual; no bar adjusted)

After: Status: live | In flight: BNK-01, BNK-02, BNK-04, BNK-06 to BNK-09 live (BNK-03 provisioned); BNK-05 NHL early-market logger live; BNK-10 spike DONE, BNK-11 Action Network harvest banking; BNK-13 BettingPros library and BNK-14 Kalshi futures live Nov 19; BNK-15 to BNK-26 COMPLETE Dec 1 to Dec 3 (DUCK data layer and repair, CBB/NHL/NBA advanced banks, NST, id bridge); BNK-27 SGP menu bank LIVE Dec 11 | Next: BNK-05 checkpoint Jan 15, 2027 (early kill only if mean CLV <= 0 with n_clv >= 20; binding at n=200); BNK-27 captures run through Feb 14, 2027

### OPS
Source rows: OPS-12, OPS-207 to OPS-211, OPS-213, OPS-218 to OPS-235, OPS-223, OPS-225, OPS-226 (also OPS-01, OPS-21 for the conflict)

Before: Status: no open blocker | In flight: OPS-01 BestBook CLOSED Nov 16, 2026 at Luc's direction (dropped as a source: the Nov 16 restore attempt proved the Cloudflare-bound token is refused from our egress; the six bb-live schedulers stay paused at $0 cost); OPS-02 canary merged | Next: nothing pending

After: Status: many threads, no single blocker row | In flight: RFQ participation arms (MAK-02 program): OPS-223 control runner live under systemd since Dec 24, OPS-225 S1 kill-paused (Astra refused R1 to R3), OPS-226 S2 LAUNCHED LIVE Dec 26, 2026 13:38 CT on Luc's tap, superseding the Astra sign-off precondition. Witness / tape: OPS-219, OPS-220, OPS-228 fixes live; OPS-231 Rust read-back ADOPTED LIVE Dec 26; OPS-232 witness CUT OVER to Rust Dec 27, 2026 (Python fallback kept 24 h, follower still catching up). Rust shadow builds (OPS-230, OPS-233, OPS-234): swaps are Luc's call. OPS-235 BestBook v2: report landed Dec 27, REST + contest pricing moved to /v2 (PR #512 merged), stream recorder and witnesses stay on v1 for lane 2. Contest: OPS-227 and OPS-229 deployed Dec 26; OPS-218 diagnosed (merge/deploy Luc's call). Also open: OPS-211 SOG card capture fix, OPS-213 master resolver (dormant, fix 2 of 11 next), OPS-224 forecast locks (backlog), OPS-207 to OPS-210 engineering programs (backlog) | Next: S2 census completes Dec 28, 2026 (OPS-225 row); OPS-12 mission hurdle 90-day window from Nov 16, 2026; OPS-232 24 h Python-fallback window from Dec 27 cutover

### VND
Source rows: VND-01 to VND-07

Before: Status: waiting on soak clock | In flight: PropLine + OddsPapi soaks running | Next: judgments Nov 25

After: Status: waiting on judgments | In flight: VND-01 ParlayAPI live feed (partnership track dormant since Nov 10); VND-02 PropLine and VND-03 OddsPapi backlog; VND-04 to VND-07 backlog | Next: VND-02 / VND-03 soak judgments were dated Nov 25, 2026; no outcome recorded in the rows

### PRD
Source rows: PRD-01 to PRD-05

Before: Status: shipped | In flight: Play Call v1 live as a Space; historical feature builds all merged (68 PRs) | Next: IA-03 per-page design pass is the open product thread

After: Status: shipped | In flight: PRD-01 Play Call live; PRD-02, PRD-03 done / merged; PRD-04 officials scope ruled Nov 15; PRD-05 play-money bankroll contest merged Nov 18, 2026 (#337, #338, #339); contest follow-ons are filed under OPS (see OPS line) | Next: none dated in the PRD rows

### RES
Source rows: RES-01 to RES-55 (RES-01 to RES-05, RES-47, RES-48, RES-53, RES-55 read)

Before: Status: dated tests queued | In flight: residual training + calibration/shrinkage (Nov 20); discovery screen (Nov 24); H1 audit frozen | Next: Nov 20

After: Status: scattered dated tests, most outcomes unrecorded | In flight: 31 of 55 rows have a head status of COMPLETE; RES-47 NHL SOG book channel standing (Luc places bets himself); RES-48 github comb adopted; RES-53 edge hunt BUILDING since Dec 7; RES-55 change-grading discipline registered Dec 24; RES-04 H1 audit frozen until Dec 21 (never run) | Next: RES-01 (Nov 24), RES-02 and RES-03 (Nov 20) are still marked scheduled with no outcome recorded in the rows

### NBA
Source rows: NBA-01 to NBA-05

Before: Status: dated judgment queued | In flight: decay-blend offline fit | Next: judged Nov 16

After: Status: dated judgments, outcomes unrecorded | In flight: NBA-01 judged Nov 16; NBA-02 live trim (threes, rebounds); NBA-03 deferred; NBA-05 judged Nov 16 (keep Dec 15 for all three); model builds now ride MOD | Next: NBA-04 confluence judgment was scheduled Dec 15, 2026 at n=75; no outcome recorded in the rows

### NFL
Source rows: NFL-01 to NFL-12

Before: Status: dated judgments queued | In flight: Kalman totals (Nov 17); holdout + kneel ablation (Nov 24); forward gate (Dec 15, n=100); live judgment (Dec 22) | Next: Nov 17

After: Status: dated judgments, outcomes unrecorded | In flight: NFL-05 and NFL-07 live keeps; NFL-10 and NFL-11 COMPLETE Dec 3 (no shadow wired); NFL-12 depth plan written Dec 3; NFL-01 to NFL-04 still marked scheduled (Nov 17, Nov 24, Dec 15, Dec 22) | Next: NFL-03 forward gate (Dec 15, n=100) and NFL-04 live judgment (Dec 22) passed with no outcome recorded in the rows; NFL kicking points first screen Feb 1, 2027 (NFL-12, MOD-67)

### NHL
Source rows: NHL-01 to NHL-16, BNK-05

Before: Status: dated judgments queued | In flight: skater holdout (Nov 25); saves + skater judgments (Dec 21 / Dec 28); early-market logger checkpoint (Jan 15) | Next: Nov 25

After: Status: collecting and judging | In flight: NHL-01 SOG blend live; NHL-02 saves frozen in shadow (the Dec 21 / Dec 28 reads were superseded Dec 2 by the Dec 6 gate read; no outcome recorded in the rows); NHL-04 skater shadow live; NHL-14 goalie-confirmation timing frozen Dec 22 and collecting from Dec 23; NHL-15 early-warning layer built Dec 22; NHL-16 goalie covariate package queued Dec 24; NHL-06 to NHL-13 complete, built, graded or killed Dec 2 | Next: NHL-04 judgment Dec 28, 2026 at n=150; NHL-14 operational check Jan 10, 2027, decision Feb 8, 2027 (collection ends Feb 7); BNK-05 checkpoint Jan 15, 2027

### MLB
Source rows: MLB-01 to MLB-04, MOD-60, MOD-62 to MOD-64

Before: Status: parked to February | In flight: re-admission pack (Feb 1); game-line audit (Feb 15) | Next: Feb 1, 2027

After: Status: parked to February | In flight: MLB-01 re-admission and MLB-02 returning-starter revisit deferred; MLB-04 deferred to the Feb 2027 harness window; MLB thick builds (MOD-60, MOD-62 to MOD-64) sit in light / heavy phase | Next: Feb 1, 2027 (MLB-01, MLB-02); game-line audit Feb 15, 2027 (MLB-03)

### MOD
Source rows: MOD-01 to MOD-68 (head and tail of the Dec rows)

Before: (no line)

After: Status: thick-model queue, heavy phases partly held | In flight: MOD-02 and MOD-03 shipped Nov 24 to Nov 25; MOD-04 ratified Nov 25; MOD-01 still reads building (Nov 24); MOD-05 to MOD-41 built, graded, killed or in refinement Nov 29 to Dec 4; thick-model queue: the last slot (#25, MOD-67) reached light phase Dec 18; heavy phase RUN for MOD-48 and MOD-59 (Dec 15), MOD-60 code complete, MOD-61 built and dispatched, MOD-54 stage 1 run; heavy phase HELD on the memory gate (or other gates) for MOD-49, MOD-50, MOD-57, MOD-62 to MOD-65 and MOD-67; MOD-68 registered Dec 24 | Next: Feb 1, 2027 first screens for the NFL / MLB markets named in MOD-67 and MLB-01; no other dated milestone in the MOD rows

### SOC
Source rows: SOC-01 to SOC-04

Before: Status: probing | In flight: Gate 1 probes (EPL Nov 21; UCL Nov 24-25) | Next: Nov 21

After: Status: probing, no surviving model | In flight: SOC-01 killed; SOC-02 backlog; SOC-04 spike done Nov 15, no promotion (1X2 and Totals screened-clean, other markets killed per the Nov 18 RES-15 note) | Next: SOC-03 gate 1 probes were dated Nov 21 and Nov 24 to 25, 2026; no outcome recorded in the rows

### AUT
Source rows: AUT-01 to AUT-13

Before: Status: design ruled Nov 15, 2026 | In flight: tech solution first (AUT-01); the legal, entity, pricing, and sequencing blockers are separated and backlogged (AUT-02 to AUT-08) at Luc's direction Nov 15, 2026 | Next: AUT-01 step c captures live Nov 15, 2026 (executor schedulers + closing panel; scheduler review Nov 29); Phase 0 shadow built and merged Nov 15, 2026 (PR #309); 14-day live shadow ARMED Nov 16, 2026 (job autopilot-shadow + scheduler autopilot-shadow-daily, PR #314 runner; first live firing banked 174 verified rows; window Nov 16-30, 2026, scheduler review Dec 1)

After: Status: design ruled Nov 15, 2026; blockers backlogged | In flight: AUT-01 tech solution building (Phase 0 shadow merged Nov 15 via #309; 14-day live shadow armed Nov 16 with PR #314 runner recorded OPEN, window Nov 16 to Nov 30, final scoring pass Dec 1); AUT-02 to AUT-08 backlog / deferred, blocked on Luc; AUT-09 own-account bettor and AUT-10 paper operation registered Nov 16 (AUT-10 review / disable dated Dec 2); AUT-11 (#328) and AUT-12 (#355) merged; AUT-13 liquidity probe hard-stopped Nov 24 by design | Next: no outcome recorded in the rows for the Dec 1 AUT-01 scoring or the Dec 2 AUT-10 review; AUT-02 to AUT-08 await Luc

### AEO
Source rows: AEO-01 to AEO-04

Before: (no line)

After: Status: live | In flight: AEO-01 (#341) merged Nov 18; AEO-02 five PRs merged Nov 23; AEO-03 monthly retest registered Nov 23, Perplexity added Dec 7; AEO-04 fact-density pass registered Dec 7 | Next: AEO-03 first retest was due ~Dec 22, 2026; no outcome recorded in the rows

## OPS-231 citation resolution

The OPS-231 row listed NOTES.md inside the file list of ~/workspace/beezy/tape-readback-rs/ in its artifacts cell, and the shopping list says that was the one standing checker violation.

What I searched: git ls-files on this branch (no NOTES.md for tape-readback-rs; the only NOTES-named files are unrelated: WINDOW2_BUILD_NOTES.md, beezy-ops/rebounds-shadow-arms/RUNBOOK-NOTES.md, deploy/RETRAIN_NOTES.md and similar); a whole-filesystem find for names containing READBACK (nothing); grep of the whole repo for "tape-readback" (only WORKSTREAMS.md). ~/workspace/beezy does not exist on this machine, so I could not look at Luc's live directory. None of the three report names the row cites (RUST-TAPE-READBACK-2026-12-26.md, RUST-TAPE-READBACK-LIVE-SWAP-2026-12-26.md, NOTES.md) is in git.

What I changed: removed "NOTES.md" from the file list, and added RUST-TAPE-READBACK-LIVE-SWAP-2026-12-26.md (the swap report the row's own status text names) to the artifacts cell after RUST-TAPE-READBACK-2026-12-26.md.

Why this is safe, and what is inference: the checker scans the whole definition row, and the shopping list names NOTES.md as the only violation, so the two report names already in the row resolved on Luc's machine. That is my inference from the shopping list, not something I could verify here. Adding the live-swap name to the artifacts cell cannot create a new violation, because the status text already cited it. Luc should rerun check_registry.py locally to confirm the row is clean. If a NOTES.md was meant to exist in tape-readback-rs/, it does not appear to; the row no longer claims it.

## The checker

beezy-docs/text-audit/checks/check_registry.py is on git (it is the only file in text-audit/checks/). It enforces two things on definition rows (a row whose first cell is PREFIX-NN): IDs are unique, and every .md path cited in a definition row exists (resolved through ~ expansion, beezy root, workspace root, a basename match anywhere under the beezy root, and sibling mlb-betting-* worktrees; template tokens with braces, asterisks, YYYY or MM-DD are skipped). It imports a sibling common.py that is not on git, so I could not run it. What I did instead: confirmed no duplicate IDs (500 definition rows, all unique) and confirmed the set of definition rows is unchanged. I could not check path existence for any cited file (the documents live in ~/workspace/beezy, not in this repo).

## Inconsistencies found and left for Luc (not changed)

Rows disagreeing with each other or with the old rollup:

1. OPS-01 vs OPS-21 and later rows. The old rollup said OPS-01 BestBook was CLOSED Nov 16, "dropped as a source". The OPS-01 row still says that. But OPS-21 (bestbook-price-layer) says Luc subscribed to BestBook ($22/mo) and reopened the stop on Nov 29, and OPS-217, OPS-219, OPS-220, OPS-228, OPS-232 and OPS-235 all run on BestBook feeds (OPS-235 moved REST and contest pricing to /v2). The new rollup does not repeat the "dropped" claim. The OPS-01 row text was left as is; it reads as stale and could get a "superseded by OPS-21" note.
2. MAK section header vs MAK-01. The header says the prefix is "PROPOSED ... pending Luc's ratification at the Dec 4 gate"; MAK-01 says "RATIFIED by Luc Nov 24, 2026". I used the row and noted the header in the rollup.
3. OPS-232 row order. The head says "SHADOW ONLY: no cutover"; later in the same row it says CUT OVER TO LIVE Dec 27, 2026 (Luc 13:58 CT) with a 24 h Python fallback. The rollup uses the later text. A reader who stops at the head gets the wrong state.
4. OPS-235 row. The head says "SHADOW ONLY, NO PRODUCTION CHANGE"; the Dec 27 20:02 CT step in the same row records the contest pricing as DEPLOYED (PR #512, merge 6f90a2cc; the git log of this branch shows that merge). The rollup says REST and contest moved to /v2 with the stream recorder and witnesses still on v1.
5. OPS-231 row. The head says ADOPTED LIVE; a later segment in the same row says "SHADOW ONLY, live guard untouched (Luc's call pending)". The head is the newer state (this row has newest-first ordering, OPS-232 has oldest-first). I used ADOPTED LIVE.
6. OPS-226 launch time. The row says launched 13:38 CT; the launch record (OPS-226-S2-LAUNCH-2026-12-26.md) says Luc's decision was 13:10 CT. Probably decision versus launch time; I did not verify and did not touch the row. Used as written in the row.

Dated judgments whose dates have passed with no outcome in any row (the rollup says "no outcome recorded in the rows"): NBA-04 (Dec 15), NFL-03 (Dec 15), NFL-04 (Dec 22), NFL-01 and NFL-02 (Nov 17, Nov 24, still "scheduled"), RES-01 (Nov 24), RES-02 and RES-03 (Nov 20), SOC-03 (Nov 21, Nov 24 to 25), VND-02 and VND-03 (Nov 25), AEO-03 first retest (~Dec 22), AUT-01 Dec 1 scoring pass and AUT-10 Dec 2 review/disable, NHL-02 Dec 21 / Dec 28 reads (the row says they were superseded by the Dec 6 gate read, whose outcome is not in the row), NOV-03 scheduler disable after Nov 28, SGP-02 closing as capture-infeasible on Dec 23 absent a Luc decision. RES-04 H1 audit "frozen until Dec 21 (never run)" also passed.

Other open items that depend on Luc, taken from rows: OPS-218 merge/deploy; OPS-230, OPS-233, OPS-234 Rust swaps (shadow only); MAK-03 PR never opened and the Novig key id secret was a 1-byte payload as of Nov 26 (no later row says it was fixed); DEC-09 PR #318, IA-05 backlog, AUT-01 PR #314 recorded OPEN; OPS-207 to OPS-210 were ranked "below the money lanes through Dec 26", a date that has now passed.

Pre-existing table shape: 61 definition rows count as other than 4 cells when counted by pipe characters (rows with 5 to 36 cells counted this way, from literal pipes in the text). This predates my edit and I did not change it; the only definition row I edited (OPS-231) has the same count before and after.

## What I could not verify

- Any claim about live systems (services running, PRs merged, deploys). I only read row text. The one external check: git log on this branch shows the OPS-235 PR #512 merge commit 6f90a2cc and the OPS-227 and OPS-229 merges (fa35f81, 308ec2a5), matching the rows. The Dec 27 cutover is also described in beezy-docs/OPS-232-CUTOVER-2026-12-27.md, which I read.
- The PR counts in the rollup intro (277 PRs, 21 open); they are kept as "as of Nov 13".
- Whether the files cited in any row exist on Luc's machine (OPS-231 in particular, see above).
- The rollup lines are summaries of very large rows (some rows are 20 to 40 KB of text). I read the head, tail and every bold step header of the busiest rows (MAK-01, MAK-02, OPS-223, OPS-225, OPS-226, OPS-232, OPS-235) and heads/tails of the rest; a fact buried in the middle of a long row could be missing. Counts such as "31 of 55 RES rows have a head status of COMPLETE" are mechanical counts of the first word of the status cell.
- The 4-column rollup has long cells; the OPS and MAK lines in particular are dense. Luc may want them split into sub-lines; I kept one line per epic to match the table's existing form.
