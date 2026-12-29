# January and February reads pack (fleet item D3)

Prepared Dec 28, 2026 (CT evening; last live check 2026-12-29T02:19Z). Worker: Claude Sonnet 5.5, fleet item D3.
Branch: beezy-ops/sonnet-fleet-d3-january-reads, based on origin/beezy-ops/reference-docs-2026-12-27 at 30553be0.
Registry copies read: origin/beezy-ops/sonnet-registry-comb-notes at 513fcb3a (the freshest copy per the brief) and the docs-branch copy at 30553be0. They differ on two rows that matter here (see flag 2).

No read was executed. No grade, journal, bank or scheduler was touched. The only live checks were read-only `gcloud storage ls/cat` listings (named where used).

## What this document is, in plain language

Ten dated reads fall between Jan 1 and Feb 28, 2027. For each one this pack gives: the exact bar in the governing document's own words (with the file path), where the evidence lives, who runs it, and whether the evidence is banked yet. Nothing here decides anything. Where a governing document does not name who runs a read, the pack says "not recorded" and offers a PROPOSED owner that Luc has not confirmed.

Short version of what it found: of the ten reads, none has its evidence fully verifiable from this Mac, because the Mac has no ~/workspace and no VM or desktop banks. Three reads cannot produce an answer from the evidence that exists today (OPS-225 on Jan 20, OPS-226 on Jan 20, and the Feb 14 hurdle). Several more (Jan 18, Feb 15, Feb 28) have named prerequisites that other fleet items or Luc still owe. About a dozen of the governing documents that carry bars are not on git at all; for those the bar is quoted from the registry row that restates it and labelled as a second-hand quote.

## Stop-and-flag items (read these first)

1. **OPS-225 S1 is permanently paused, so its Jan 20 read has no evidence to read.** The item lists "Jan 20 OPS-225 descriptive read" as a live read. The registry row OPS-225 (WORKSTREAMS.md, identical in both copies) records: "PAUSED PERMANENTLY by Luc's decision, Dec 25, 2026, 23:34 CT" and "S1 is not relaunched unless Luc says otherwise", with "0 quotes, $0 moved". The prereg (beezy-docs/OPS-225-S1-PREREG-2026-12-25.md, Amendment 1) still schedules the read. Unless Luc relaunches S1, the Jan 20 read can only report zero fills. Decision needed: Luc confirms whether this read stays on the calendar as a "no data, arm paused" statement or is formally dropped.
2. **The "freshest" registry copy is older than the docs branch for two rows I depend on.** On comb-notes (513fcb3a), the OPS-223 row lacks the Dec 27 "JAN 17 QUOTE STOP NOW ENFORCED IN CODE" step note, and the MOD-35 row still says "The Neon ruling for this row is still owed" (it is not owed; the ruling file is on the docs branch and the docs-branch row cites it). I used the docs-branch rows for OPS-223 and MOD-35, and the comb-notes copy for everything else (the other rows I used are byte-identical in the two copies; checked by hashing each row). Whoever merges the registry lineages should know the comb-notes branch would roll those two rows back.
3. **Most governing documents for the Jan and Feb bars are not on git.** Searched: every remote ref (about 382; all paths ever added on any ref, 9,253 unique paths, via `git log --all --name-only`), and `find` (depth 7) over ~/Desktop, ~/Downloads, ~/Documents, the main mlb-betting checkout with all its worktrees, and the session scratchpad, by file name for each item below. Not found by either method: MAK-03-NOVIG-ASTRA-2026-12-24 (and its packet), POLYMARKET-NEON-RULING-2026-12-17, NHL-SOG-ROUND2-ASTRA-2026-12-20, NBA-OVERREACTION-ASTRA-2026-12-21, RUL-20261207-live-models-consult, the NHL-14 preregistration, freeze record and G-2 amendment, the RES-52 and CBB-UNDERDOGS-CONFIRM preregistrations, lane3_clock.json, and the whole nhl-sog-v2-refinement-2 and goalie-confirm-sog trees. Their bars are therefore known here only through what the registry rows and the Dec 28 rulings quote. Fleet item A1 is the rescue for these.
4. **The Feb 15 projection-source lock is still owed.** The MOD-27 closure note requires one named frozen projection artifact locked before Feb 15. The Dec 28 identity check (beezy-docs/RES52-MODEL-IDENTITY-CHECK-2026-12-28.md) settles model identity for the Dec 19 confirmation (MOD-06 v1) but says in its own words the RES-52 frame change "is flagged for the parent/Luc, not executed", and it records no code SHA. The RES-52 registry row still names two feeds. So the lock is open.

## Section 1: reads whose evidence is not yet banked (date order)

Flag meanings used throughout:
- **BANKED**: evidence exists and I verified it exists (named how).
- **BANKED-OFF-MAC**: the registry says it exists on the VM or desktop; I could not check it from here. Not assumed banked.
- **NOT YET BANKED**: the evidence does not exist yet, or cannot accrue as things stand.
- **NOT LOCATED**: a cited source was searched for and not found.

| # | Date | Read | Why evidence is not yet banked |
|---|---|---|---|
| 1 | Jan 1 | Novig gate (MAK-01 paper cohort) | Restarted-clock settled counts (lane3_clock.json) are VM-only and not located. The ladder bank itself is banked: shards in GCS through 2026-12-29T01:00:52Z. The Astra ruling that defines the Jan 1 gate is NOT LOCATED. |
| 2 | Jan 18 | SOG interim gate (v5) and MOD-35 futility-only look | Prospective bank is VM-only; post-freeze paired-row counts are "recorded blank" in the MOD-35 ruling. Prerequisites still owed: ECE function audit, p_v2 fit provenance, same-game leakage tripwire, PEEK-LOG.md, RUL-20261207 commit, MOD-35 consolidation (fleet items B4, C1, C2). |
| 3 | Jan 20 | OPS-223 control feasibility read, as-of pinned to Jan 17 | Journal is VM-only. Known state: 0 quotes in 445,903 decisions (registry), so the code will return INCONCLUSIVE on economics unless something changes. |
| 4 | Jan 20 | OPS-225 S1 descriptive read | NOT YET BANKED and cannot accrue: S1 is paused permanently, 0 quotes (flag 1). |
| 5 | Jan 20 | OPS-226 S2 read | NOT YET BANKED: S2 has 0 executions as of the Dec 27 trace; the bar needs 100 settled fills. Evaluable only if the send-boundary freshness fix is applied (a Luc call, unapplied). |
| 6 | Jan 21 | NBA overreaction confirmation window closes | Capture ledger is desktop/VM-only; registry records the Dec 21-23 pilot and a restarted supervisor but nothing after. Status of the confirmation capture since Dec 24: UNPROVEN. The governing Astra ruling is NOT LOCATED. |
| 7 | Feb 8 | NHL-14 decision | Collection ledger (goalie-confirm-sog/data) is VM-only; code and all three governing NHL-14 documents are NOT LOCATED on git. Accrual since Dec 23 is UNPROVEN from here. |
| 8 | Feb 14 | Hurdle deadline | NOT YET BANKED in the sense that matters: Month 1 (Dec 14 to Jan 14) has not closed and the only recorded realized figure is $2.20 (as of Dec 6). Ledger records are off-git. |
| 9 | Feb 15 | CBB underdogs counts check; RES-52 projection-source lock | Banks are VM-only. The Python extractor froze the frame at the Dec 21 build (162 snapshots, 42 pocket) after five failed runs; the Rust fix is shadow-only and its adoption is Luc's call. The lock is unmade (flag 4). |
| 10 | Feb 28 | SOG three-way decision (v2 vs v5 vs MOD-35) | Prospective bank VM-only; p_ref is not yet appended beside p_v2 (fleet item C1); the standalone scorer and the Q5 cron disable are owed. |

Every read is therefore flagged. The two with the strongest case for "evidence is being banked right now" are Jan 1 (verified shard growth in GCS) and the NHL SOG settlement feed that Jan 18 and Feb 28 depend on (NHL skater master refreshed 2026-12-28T12:31Z through Dec 27 games; checked with `gcloud storage cat .../NHL/last_refresh.json`).

## Section 2: master table (date order)

"Runs" and "Decides" are as recorded in the governing text. Where nothing is recorded the cell says so and gives a PROPOSED owner (my suggestion, not a ruling).

| Date | Read | Governing artifact for the bar | Evidence source | Runs | Decides | Flag |
|---|---|---|---|---|---|---|
| Jan 1 | Novig gate, MAK-01 | beezy-ops/novig-offset-ladder-preregistration-DRAFT-2026-11-24.md sec 7 (git, status RATIFIED); registry MAK-01 (Dec 18 money plan; Dec 24 Astra note) | GCS Novig/offset_ladder (checked); lane3_clock.json (VM, NOT LOCATED) | Not recorded. Instrument: beezy-ops/novig-offset-ladder/scorecard.py (git). PROPOSED: parent session on the VM. | Not named; ruling says "no automatic promotion". CLAUDE.md: real-money step needs Luc's chat go. | BANKED (bank) / BANKED-OFF-MAC (clock) |
| Jan 18 | v5 SOG interim gate | registry MOD-24 (Astra Dec 20, quoted); registry NHL-09 | nhl-sog-prospective-bank on VM | Not recorded. PROPOSED: parent session. | Not named | BANKED-OFF-MAC |
| Jan 18 | MOD-35 futility-only look | beezy-docs/argon-rulings/2026-12-28-mod35-nhl-sog-v2-refinement-2-NEON-RULING.md Q4 (iii) | same bank, plus shadow bank until C1 lands | Not recorded. PROPOSED: parent session. | Neon ruling binds; no early promotion | BANKED-OFF-MAC |
| Jan 20 | OPS-223 control feasibility read | beezy-docs/OPS-223-LAUNCH-2026-12-23.md; registry OPS-223 (docs-branch copy); beezy-docs/OPS-223-STOP-AMENDMENT-2026-12-27.md | journal.sqlite3 and funnel/availability stores on VM | Not recorded. Instrument: final_read.py (git, live branch). PROPOSED: parent session. | Window cap is "left for Luc" (stop amendment) | BANKED-OFF-MAC |
| Jan 20 | OPS-225 S1 descriptive read | beezy-docs/OPS-225-S1-PREREG-2026-12-25.md (Read bar; Amendment 1) | S1 journal and CLV store (VM); empty | Not recorded. Instrument: s1_read.py (git, live branch) | Luc (relaunch word reserved) | NOT YET BANKED |
| Jan 20 | OPS-226 S2 read | beezy-docs/OPS-226-S2-PREREG-2026-12-25.md ("Dates and read") | S2 journal and CLV store (VM) | Not recorded. Instrument: s2_read.py (git, live branch) | Luc (launch and fix calls) | NOT YET BANKED |
| Jan 21 | NBA overreaction confirmation close | registry MOD-58 (quotes Astra NBA-OVERREACTION-ASTRA-2026-12-21) | capture ledger and tape on desktop/VM | Not recorded. Instruments: beezy-ops/mod58-replacement/capture/{capture,replay}.py (git) | Not named; lane "not promoted", any pass earns only consideration | BANKED-OFF-MAC, status UNPROVEN |
| Feb 8 | NHL-14 decision | registry NHL-14 (restates GOALIE-CONFIRM-PREREG-2026-12-19 and the G-2 amendment) | goalie-confirm-sog/data/confirmations_*.jsonl on VM | Not recorded. PROPOSED: parent session. | Not named | BANKED-OFF-MAC, UNPROVEN |
| Feb 14 | Hurdle deadline | beezy-ops/MISSION.md; beezy-ops/argon-rulings/RUL-20261116-mission-refined-verbatim.md; registry OPS-12 | ev/hurdleledger records (off-git); beezy-docs/retro/WRONG-LIST.md for last figure | The ledger (ev/hurdleledger, git) computes it; no runner recorded. | Luc (MISSION.md changes only when Luc changes it) | NOT YET BANKED |
| Feb 15 | CBB underdogs counts-only check | registry RES-52 row (restates RES-52 prereg); registry MOD-66 Dec 19 step note (restates CBB-UNDERDOGS-CONFIRM prereg) | forward_projections_2027.jsonl, bestbook_openers.jsonl, executable_snapshots.jsonl (all VM) | Not recorded. PROPOSED: parent session. | Counts only; verdict is Apr 15 | BANKED-OFF-MAC, partial |
| Feb 15 | RES-52 projection-source lock | beezy-docs/argon-rulings/2026-12-28-mod27-cbb-gl-v3-NEON-CLOSURE-NOTE.md Note 3 item 4; beezy-docs/RES52-MODEL-IDENTITY-CHECK-2026-12-28.md | the lock is a decision record, not a bank | Not recorded. PROPOSED: parent, then Luc signs. | Luc (frame change under the Dec 7 prereg amendment rule) | NOT YET DONE |
| Feb 28 | SOG three-way decision | MOD-35 ruling Q1 to Q4 (git); registry MOD-24; registry NHL-09 | nhl-sog-prospective-bank (VM) | Not recorded. PROPOSED: parent session. | Ruling binds the bar; promotion needs Luc | BANKED-OFF-MAC |

## Section 3: per-read detail

### 3.1 Jan 1: Novig gate (MAK-01, paper cohort)

**Bar, as written.** Three layers, in order of authority:

1. Preregistration, beezy-ops/novig-offset-ladder-preregistration-DRAFT-2026-11-24.md section 7 (header: "RATIFIED by Luc Nov 24, 2026"). Promotion table, "all must pass; n >= 160 usable settled fills, >= 14 game-days": NCM >= +0.50c with lower 95% CI >= +0.13c on every rung; pickoff drift <= +0.50pp (1.0c), <= +1.00pp (2.0c), <= +1.50pp (3.0c); winner's-curse gap <= +0.75pp (1.0c, 2.0c), <= +1.25pp (3.0c); news pickoff <= 10%; settlement Z_cal > -2.0. Early kill at n >= 40 fills and >= 5 game-days, for example "NCM <= 0.00c (upper 90% CI < +0.25c)".
2. Neon money plan Dec 18 (registry MAK-01, quoting POLYMARKET-NEON-RULING-2026-12-17 Q4, file NOT LOCATED): "promotion gate: >= 160 fills across >= 14 game-days with NCM >= +0.50c (lower 95% CI >= +0.13c, closing markout >= +1.50c, pickoff drift <= +1.50pp)". Contingent fallback: "if the fill floor fails (< 30 fills over 14 days, pickoff drift > +2.00pp, or 30m markout <= -0.50c at n >= 50), Novig prop making stops and Novig is kept strictly as a zero-cost consensus witness".
3. Astra Dec 24 (registry MAK-01, quoting MAK-03-NOVIG-ASTRA-2026-12-24, file NOT LOCATED): "the Jan 1 gate belongs to MAK-01 (paper cohort + restarted Lane 3 clock); Jan 1 = mandatory measurement, conditional decisions, no automatic promotion; Astra correction: archived 2c rung necessarily cleared 160 settlements (162-170 possible) though archive stays excluded from restarted clock."

So the Jan 1 event is a measurement against layers 1 and 2, not a promotion. Nothing live is authorized by the registry text ("Paper sandbox only"; CLAUDE.md: execution stays paper until Luc turns it on in chat).

**Evidence.**
- Ladder bank, BANKED: `gcloud storage ls gs://concrete-crow-445205-m4-mlb-data/Novig/offset_ladder/` lists a folder per day through 2026-12-28. Spot counts at the check: 233 shards on 12-18, 260 on 12-20, 162 on 12-24, 327 on 12-27, 53 on 12-28; last object 2026-12-28/20261229T010020Z-2047-0019_d42122e8.jsonl.gz, written 2026-12-29T01:00:52Z. This proves capture is running; it does not prove settled-fill counts.
- Restarted Lane 3 clock and settled counts: lane3_clock.json and lane3_pre_integrity_cohort.json (registry: novig-offset-ladder/). NOT LOCATED on git (0 hits) and not in the GCS prefixes listed. VM-only. Registry last figures: archived cohort 375 settled of 383, +$187.47 paper; restarted-clock counts "untouched", none stated. WRONG-LIST.md (git) says lane3_clock.json was unchanged since the Dec 19 04:24Z quarantine lift.
- Instrument on git: beezy-ops/novig-offset-ladder/scorecard.py (reports "160 settled fills per rung over >= 14 game-days"), ev/maker_settlement.py.

**Runs / decides.** Not recorded (see table). 

**Readiness.** BANKED for capture, BANKED-OFF-MAC for settlement counts. One arithmetic note, mine and unverified against lane3_clock.json: the clock restarted at the Dec 18 00:00Z cutover (WRONG-LIST.md, Dec 18 evening retro), which leaves at most 14 calendar days before Jan 1. If every day counts as a game-day the 14 game-day floor is met exactly; any day without qualifying fills puts a 14 game-day read out of reach on the restarted clock alone. Luc should expect the read to be reported against the floors as they stand, which the Astra wording ("mandatory measurement") allows.

### 3.2 Jan 18: SOG interim gate (v5) and MOD-35 futility-only look

These two share one bank and one date. The MOD-35 ruling caps scheduled interim reads at one between Dec 28 and Feb 28 ("Cap scheduled interim reads at one (Jan 18)"). My reading, not a ruling: run both as one read and log it once in PEEK-LOG.md. Luc or the parent should confirm.

**Bar A, v5 (MOD-24).** Registry MOD-24 (identical in both copies), quoting Astra NHL-SOG-ROUND2-ASTRA-2026-12-20 (file NOT LOCATED): "JAN 18 INTERIM GATE for the adjudicated absolute kill rule (|B5| <= 0.5 x |B2| in EACH of broad and strict, on identical paired rows; report B2, B5 and D = |B5| - 0.5|B2| in pp, no ratio or denominator floor)". Counts: "Below any floor (broad >= 150, strict >= 50, pooled >= 3,000) the read is DESCRIPTIVE ONLY." Futility: "with floors met and >= 20 contributing dates, early rejection is permitted only when a simultaneous 99% lower bound establishes violation of a preregistered requirement; NO early promotion under any interim result, and v5 stays frozen and unserved." Blend weight: "Jan 18 retains 0.20 provisionally".

**Bar B, MOD-35.** beezy-docs/argon-rulings/2026-12-28-mod35-nhl-sog-v2-refinement-2-NEON-RULING.md, Question 4: "Jan 18 mid-course check (OPS-71): FUTILITY-ONLY, NO EARLY PROMOTION ... MOD-35 may NOT be promoted early on Jan 18 under any positive interim read. Early termination on Jan 18 is triggered ONLY if post-freeze n >= 1,500 AND a simultaneous 99% game-clustered bound confirms clear inferiority (blended LL at w = 0.20 worse than v2 at 99% LB, or catastrophic calibration breakdown ECE >= 0.035 / |bias| >= 2.5pp at 99% LB)." Population: "STRICTLY POST-FREEZE SLATES DATED >= 2026-12-04". Peek rule: "Maintain an append-only PEEK-LOG.md".

**Third document.** The OPS-71 four-part Jan 18 mid-course gate (registry OPS-71: "MOD-35 stays a Feb 28 input unless the four-part Jan 18 mid-course gate clears") lives in RUL-20261207-live-models-consult.md, NOT LOCATED. The MOD-35 ruling itself says to commit that file "before Jan 18 to verify no conflict with this futility-only rule". Until it is on git, a conflict cannot be ruled out.

**Evidence.**
- nhl-sog-prospective-bank: code on main (beezy-ops/nhl-sog-prospective-bank/code/prospective_bank.py; it hard-codes BANK_ROOT under /home/hatch/workspace/beezy). The bank itself is VM-only. SCHEMA.md is not on git.
- Counts: the MOD-35 ruling records "exact post-Dec-3 banked slate counts, and nhl-sog-pricing scheduler state after Dec 3" as blank. I did not find a count anywhere. UNPROVEN whether the 1,500-row floor (MOD-35) or the 150/50/3,000 floors (v5) are reachable by Jan 18. Scale check, mine: the first banked MOD-35 slate (2026-11-14) had 281 priced rows over 14 games (registry MOD-35); at that size 1,500 rows is about 5.3 full slates, which is small against the 46 days from Dec 4 to Jan 18, so the floor is plausible only if slates are in fact being banked and settled.
- Settlement feed: NHL skater master in GCS refreshed 2026-12-28T12:31Z for games Dec 26-27 (`NHL/last_refresh.json`, `NHL/skater_boxscores_master.csv`, 45,442,042 bytes). BANKED.
- MOD-35 shadow bank (p_v2, p_v5, p_ref side by side): per the ruling, p_ref is not in the prospective bank until the Q5 consolidation (fleet item C1). Until then the Jan 18 MOD-35 look reads from the standalone shadow bank (cron nhl-sog-refinement-shadow-daily per registry), which is also VM-only.

**Prerequisites owed before Jan 18 (per the MOD-35 ruling):** ECE function audit of beezy-ops/mod48-ece-function-fix (fleet B4; I note that branch, at 7434551f, changes beezy-ops/mod03e and beezy-ops/mod-tps-v1 files, not anything under nhl-sog-prospective-bank, so whether it is the right artifact to audit is itself a B4 question); p_v2 fit provenance (n = 141,855 versus n = 141,963; fleet B4); same-game leakage tripwire (fleet C2; the ruling ties replay backfill to it); PEEK-LOG.md (fleet C1).

**Readiness.** BANKED-OFF-MAC; counts unproven; four prerequisites open.

### 3.3 Jan 20: OPS-223 control feasibility read (as-of pinned to Jan 17)

**Bar, as written.** The control's read is mechanized in final_read.py (live branch beezy-ops/ops-223-mak02-nearfair-participation-live, tip 7dad7311). Registry OPS-223 (docs-branch copy): "availability at least 95% with unobserved time excluded rather than scored zero, opportunity funnel with denominators by band, zero unexplained sends/duplicates/cap breaches as a hard integrity bar, 100% fee reconciliation for the financial read, net economics clustered by slate, the one-contract selection comparison alongside, INCONCLUSIVE an allowed verdict". Code constants quoted from final_read.py: `AVAILABILITY_TARGET_PCT = 95.0`, `MIN_PRIMARY_CONTRACTS_FOR_STOP = 77`. Verdict ladder in `compute_verdict` (read lines 1219-1275): integrity FAIL gives STOP_AND_REPAIR; availability under 95% gives QUALIFY_AND_REPAIR_AVAILABILITY; economics not estimable gives INCONCLUSIVE; lower bound above 0 across at least 2 clusters gives CONSIDER_WIDENING_REQUIRES_LUC; upper bound below 0 with at least 77 settled contracts gives STOP_OR_REDESIGN_CANDIDATE; otherwise INCONCLUSIVE. "Luc minimum-meaningful-edge threshold is not set" appears in the code's own reasons, so no numeric edge bar exists beyond the CI sign tests.

"Feasibility read" is the OPS-225 prereg's name for it (beezy-docs/OPS-225-S1-PREREG-2026-12-25.md: "The control arm's Jan 20 feasibility read proceeds exactly as frozen").

**The as-of pin.** beezy-docs/OPS-223-STOP-AMENDMENT-2026-12-27.md, "Flagged remainder": the read sets its window end to "end_ts = time.time() if as_of is None else float(as_of)"; "Capping it (for example, running the Jan 20 read with `--as-of` set to the stop, or to Jan 20, 2027 23:59Z as the launch text names the final read) is a separate read-side decision and change, left for Luc." I confirmed the CLI flag: `p.add_argument("--as-of", type=float, default=None, help="Epoch timestamp end of read window.")`. The stop instant is 2027-01-17T23:59Z (code constant QUOTES_STOP_UTC), which is epoch 1800230340 (my computation: python datetime, UTC). The launch text's Jan 20 23:59Z would be 1800489540. The item's "pinned to Jan 17" matches the stop-amendment's first example, but the amendment leaves the choice to Luc, so the pin value is a Luc decision, not a recorded ruling.

**Evidence.** journal.sqlite3, funnel.sqlite3, availability.sqlite3 under ~/workspace/beezy/mak02-participation on the VM. Not on this Mac. Known state from the registry: 0 quotes in 445,903 decisions, 0 executions, $0 moved; kill switch untripped; the Jan 17 stop is now enforced in code (Dec 27). Instrument and tests are on git at the live branch (final_read.py and tests/test_final_read.py). Because the registry puts the control's quote count at zero, `compute_verdict` will return INCONCLUSIVE (economics not estimable) unless integrity fails or availability is under 95%. That is my reading of the code, not a run.

**Readiness.** BANKED-OFF-MAC. Expected to be an empty-economics read.

### 3.4 Jan 20: OPS-225 S1 descriptive read

**Bar, as written** (beezy-docs/OPS-225-S1-PREREG-2026-12-25.md, "Read bar"): "1. Volume and fillability: at least 100 settled fills across at least 10 distinct slate dates. If the fill rate is under 5% or fewer than 50 fills settle across the whole window, 1-contract quoting is operationally dead and the read says so. 2. Adverse selection (primary): mean leg CLV at close at or above -0.5c AND mean (fill settle minus P_fair_NO) above zero. 3. Safety: zero cap breaches; zero missed last-look confirm penalties; largest single game's PnL at most 35% of total PnL. 4. Integrity: zero unexplained sends, duplicates, or accounting mismatches". Amendment 1 (Luc, Dec 25): "The January 20, 2027 read is a DESCRIPTIVE read over the population S1 actually measures ... It is not the decisive read the original text described". INCONCLUSIVE remains allowed. The 35% criterion is reported "only when total PnL is positive".

**Evidence.** S1 journal and CLV store (VM). Registry OPS-225: S1 "remains kill-paused on the pre-fix code, 0 quotes, $0 moved"; the round 4 fixes were built but "NOT deployed". Instrument: s1_read.py at the live branch tip (git).

**Readiness.** NOT YET BANKED and cannot be unless Luc relaunches (flag 1). A relaunch would also have to clear the unmet Astra sign-off history (refused in R1 to R3) or be a Luc override like S2's.

### 3.5 Jan 20: OPS-226 S2 read

**Bar, as written** (beezy-docs/OPS-226-S2-PREREG-2026-12-25.md, "Dates and read"): "S2 justifies continued capital only if it projects at least $250/month net run-rate on at least 100 fills, with the lower 95% confidence bound on the projection above zero. The bar is evaluated when the fills exist: if fewer than 100 fills have settled by the read, the read reports the projection on the fills that exist, marks the bar NOT YET EVALUABLE, and states the run-rate and interval plainly." Also reported: adverse selection "(mean leg CLV at close at or above -0.5c ...)", "zero cap breaches, zero missed last-look confirm penalties, largest single game's PnL at most 35% of total", and "INCONCLUSIVE and NOT YET EVALUABLE are allowed verdicts." Code check, s2_read.py docstring: `NOT YET EVALUABLE if n_settled < 100`; `INCONCLUSIVE if ci_95_monthly is None or G < 5`; `MET if projected_monthly_net >= 250.0 and ci_95_monthly[0] > 0.0`.

**Evidence.** S2 journal (VM). Registry OPS-226 and beezy-docs/S2-NO-QUOTE-TRACE-2026-12-27.md (git): S2 launched Dec 26 13:38 CT; as of Dec 27 it "has decided QUOTE 15 times since launch and sent none", all stopped at the 250.0 ms send-boundary freshness guard (s2_config.py:46); 0 quotes, 0 executions, $0 moved; "Diagnosis only, fix unapplied for Luc's call." Quotes stop Jan 17 23:59Z, so fills must arrive and settle in at most about three weeks.

**Readiness.** NOT YET BANKED. The bar needs 100 settled fills; with zero executions recorded as of Dec 27, the read is NOT YET EVALUABLE by construction unless the guard issue is resolved and flow materializes quickly. I did not check the journal after Dec 27 (VM-only).

### 3.6 Jan 21: NBA overreaction confirmation close

**Bar, as written.** Registry MOD-58 (identical in both copies), quoting Astra ruling ~/workspace/beezy/astra-rulings/NBA-OVERREACTION-ASTRA-2026-12-21.md (NOT LOCATED): "the confirmation window is Dec 24, 2026 00:00 UTC through Jan 21, 2027 00:00 UTC exclusive, scored once, no extension until significance." Note the close is Jan 20 6:00 PM CT, not a Jan 21 daytime event. "Advancement bars (ALL must pass): at least 200 base filled entries, at least 50 games, at least 10 UTC slate dates; Net120 LB95 (game-clustered bootstrap, 10,000 draws, seed 20261221) above +1.00c after exact costs, and still strictly above zero after an additional 1.00c per round trip; mean Net60 and mean Net180 both positive; at least 90% of eligible attempts fill under each latency assumption; missing/unproved exits at most 5% at each horizon ...; concentration: largest game at most 20% and largest three games at most 45% of gross positive game PnL ...; zero future-version reads, zero unknown-fee entries, 100% signal accounting. At the deadline any unmet bar kills advancement of this implementation". Also "a shadow pass earns only consideration of a separately authorized execution experiment." The registry's later Dec 24 Astra note (MOD58-R2-MA, GAM freeze by Jan 10, 2027) is labelled "Proposal only; nothing frozen or changed", so it does not alter this bar.

**Evidence.** Fox/CBS state capture ledger and the exchange quote tape (BestBook NBA tape), on the desktop/VM. Capture code on git: beezy-ops/mod58-replacement/capture/capture.py and replay.py. The registry records the Dec 21-23 instrumentation pilot, a supervisor "found dead and restarted Dec 20", and nothing after; whether the Dec 24 confirmation capture has run continuously is UNPROVEN. The registry also names a restart-safe supervisor requirement (">= 99% uptime, recovery within 10s, gaps logged") that is a bar-adjacent readiness item.

**Readiness.** BANKED-OFF-MAC, status UNPROVEN. No preregistration file for this forward test is named in the registry, only the ruling text.

### 3.7 Feb 8: NHL-14 decision

**Bar, as written.** Registry NHL-14 (identical in both copies; restates GOALIE-CONFIRM-PREREG-2026-12-19.md sha256 a228694b9b3ef8797782a194486dc90a878438b318ea9cf6c1670800ebc64957, and the signed G-2 amendment NHL-14-G2-AMENDMENT-2026-12-22.md sha256 171ed1bb9c2fdd6d581d876726331e273fea3a248ee9765f48eb45788df4d013): "co-primary bars (net-return lower bound > 0 at the slot's one-sided alpha=0.005 in the ten-slot Holm family, observed net ROI >= 5%, positive paired proper-score gain of the goalie-aware forecast over the counterfactual AS AMENDED Dec 22, 2026 (policy-level pairing: the same player's served forecast in matched primary-goalie control games; no model change), >= 40 games / 20 dates, >= 90% capture completeness, certified depth)". Timeline: "freeze Dec 22, 2026, collect Dec 23-Feb 7, Jan 10, 2027 operational check, decide Feb 8, 2027". Policy: fire the frozen NHL-09 SOG-v2 policy 60 seconds after the first authoritative public confirmation of a non-primary opposing goalie; "no stakes in the window".

**Evidence.** Confirmation poller (cron nhl14-confirmation-poller-15m, every 15 minutes; self-gated to Dec 23 to Feb 7) writes goalie-confirm-sog/data/confirmations_<date>.jsonl on the VM. Registry shakedown (Dec 22): 14 confirmations banked, 5 eligible non-primary. Code and all three governing documents: NOT LOCATED on git (0 path hits for goalie-confirm-sog and NHL-14 across all refs). Certified depth: the registry itself says "certified depth exists nowhere yet (gap G-4b)" as of Dec 19; the freeze note does not record it closed, so the "certified depth" co-primary bar has no recorded evidence source. Goalie-starts data: gap G-5 closed Dec 19 (registry); the daily mirror sync cron nhl-masters-sync-daily is VM-side.

**Readiness.** BANKED-OFF-MAC, UNPROVEN. The Jan 10 operational completeness check is the first point where this becomes verifiable; it is not itself in the requested list.

### 3.8 Feb 14: hurdle deadline

**Bar, as written.** beezy-ops/MISSION.md: "The hurdle, adopted November 16, 2026: within 90 days, combined net profit of at least $500 a month, from automated Kalshi betting, Luc's logged recreational book bets, and paid subscriptions together, sustained for two consecutive months." The 90 days from Nov 16 end Feb 14, 2027 (my date arithmetic; registry OPS-12 also states "deadline Feb 14, 2027"). Restated in beezy-docs/retro/WRONG-LIST.md line 248: "$500/month combined net, sustained 2 consecutive months by Feb 14, 2027. Month 1 opens Dec 14, 2026." Source ruling: beezy-ops/argon-rulings/RUL-20261116-mission-refined-verbatim.md (Option 2, Self-Funding Engine Bar). Counting rule from registry OPS-12: Kalshi P&L counts "live mode only; paper is reported, never counted".

**Evidence.** The ledger code is on git (ev/hurdleledger/, also branch feat/ops-12-mission-hurdle-ledger); it computes the monthly rollup "from source records only (never hand-entered totals)". The record files (Kalshi audit settlement records, Luc's logged bets, subscription revenue) are not on git and not on this Mac. Last recorded realized figure: $2.20 "(MEMORY.md; no disk source contradicts it)" as of Dec 6 (WRONG-LIST.md line 248). Month 1 ends about Jan 14, so there is no recorded Month 1 figure yet.

**Readiness.** NOT YET BANKED. The pass condition needs two consecutive months at or above $500 and the only recorded figure is $2.20, so this read cannot pass on the evidence that exists; I state that as arithmetic on a recorded number, not as a forecast. Owner: Luc.

### 3.9 Feb 15: CBB underdogs counts-only check and RES-52 projection-source lock

**Counts-only check, bar as written.** Registry RES-52 (identical in both copies): "Counts-only check Feb 15, 2027 (no returns computed before the read); verdict read Apr 15, 2027." The verdict bar the counts check is positioned against: "(1) n >= 100 settled candidate bets on forward 2026-27 data; (2) date-clustered 95% CI on ROI at the open price entirely above zero; (3) point-estimate ROI positive in both halves of the settled population split by tip date." The Dec 19 executable-price confirmation shares the date: "counts-only check Feb 15, 2027 shared with this candidate; dated decision Apr 15, 2027; NO automatic extension" (registry RES-52 and MOD-66 step note, restating CBB-UNDERDOGS-CONFIRM-PREREG-2026-12-19.md sha256 6c9dc6d353b8385f09c132b174d269c94169a60515dc0dd2ee8c848b9567f2b5, NOT LOCATED). The registry states no numeric pass bar for the Feb 15 check itself; it reports counts only. Do not confuse it with the unrelated MLB-03 game-line audit also dated Feb 15 (registry scan table).

**Projection-source lock, bar as written.** beezy-docs/argon-rulings/2026-12-28-mod27-cbb-gl-v3-NEON-CLOSURE-NOTE.md, Note 3 item 4: "Must be resolved and locked to ONE exact, named, frozen projection artifact BEFORE the Feb 15, 2027 counts-only check, with zero mid-season switching ... Log the exact model ID (MOD-27-Rank1 frozen vs. V3_0 vs. MOD-06), frozen code SHA, and strict < t_open feature cutoff immediately. If MOD-06 is what actually feeds the forward opener frame, re-label the forward test explicitly as a MOD-06 moderate-dog test". Status: beezy-docs/RES52-MODEL-IDENTITY-CHECK-2026-12-28.md (git) found "(b) the Dec 19 preregistration locks MOD-06 v1 as the pocket generator" and separately that RES-52's own frame "still has a projection gap for post-Nov-28 games" and its refresh "is flagged for the parent/Luc, not executed". It records no frozen code SHA and the registry row is unchanged. So the lock is open. What a closed lock needs: model ID, code SHA, cutoff rule, and the frame pointed at one artifact. Whether that artifact is the static preds_2027.parquet (ends Nov 28) or the daily forward_projections_2027.jsonl is exactly the open choice.

**Evidence.**
- forward_projections_2027.jsonl (VM): per the identity check "last written Dec 27, 2026, with rows banked for games through Dec 28, 2026".
- bestbook_openers.jsonl (VM): the banking code is on branch origin/beezy-ops/res-52-cbb-opener-banking (36704809), which I verified is not an ancestor of main (not merged); main's extract_bestbook_closes.py has 2 lines mentioning "opener" versus 25 lines on that branch. The registry says the opener banking is "BUILT and live in the daily run", which cannot be checked here.
- executable_snapshots.jsonl (VM): registry OPS-234 says the Python extractor "failed five straight runs (four OOM exit 137, one disk quota) and froze the frame at the Dec 21 build (162 snapshots, 42 pocket)"; the Rust shadow run would give "242 snapshots, 54 pocket if adopted", and adoption is "Luc's decision; NOT done". beezy-docs/OPS-232-SOAK-RESTART-2026-12-27.md line 50 confirms "The CBB underdogs daily pipeline still runs the Python extractor." So the Feb 15 counts for the confirmation will undercount unless that is fixed.
- Capture code for the Dec 19 confirmation (bank_forward_projections.py, refresh_forward_data.py, extract_executable_snapshots.py): NOT LOCATED on git (0 path hits). The model code beezy-ops/cbb/model/cbb_model.py is on git.
- Whether the capture cron is currently paused: the identity check speaks of "the paused capture", but I found no record of which cron is paused or since when. UNPROVEN.

**Readiness.** Counts check: BANKED-OFF-MAC, partial. Lock: NOT YET DONE.

### 3.10 Feb 28: SOG three-way decision (v2 vs v5 vs MOD-35)

**Bar, as written.** beezy-docs/argon-rulings/2026-12-28-mod35-nhl-sog-v2-refinement-2-NEON-RULING.md, Question 1, item 2 (git): "Exact Feb 28, 2027 forward promotion bar for MOD-35 (ALL conditions required; otherwise v2 at w = 0.20 stands)":
- Floor: "Floor (minimum forward sample): >= 3,000 unique paired player-game observations AND >= 30 unique slate dates in the strictly post-freeze prospective window (>= 2026-12-04; Q4). If unmet on Feb 28, allow one pre-registered extension through March 31, 2027 ... after which an unmet floor defaults to keeping v2."
- Guardrails on standalone p_ref: "a. Pooled |bias| <= 1.25pp; b. Line-1.5 |bias| <= 1.25pp; c. ECE < 0.030 (under the locked Sec. 6.4 definition ...); d. Logistic calibration slope in [0.85, 1.15]."
- Superiority: "Mean paired log-loss improvement of blend(p_ref, 0.20) over blend(p_v2, 0.20) >= 0.00010 nats, with simultaneous one-sided 95% game-clustered bootstrap lower bound > 0 (adjusted across the family comparisons run on Feb 28 ...)", plus standalone p_ref pooled log loss point-better than or non-inferior to p_v2 with no major slice regression (lines 1.5, 2.5, 3.5+, home/away).
- Three-way: "If only one challenger clears, promote it at w = 0.20. If BOTH clear, promote the arm with the better paired blended log loss at w = 0.20 on the exact overlapping rows ... do NOT blend v5 and MOD-35 ad hoc without a new preregistration."
- ECE definition (Q2): v5 Section 6.4, "10 equal-frequency (quantile) bins on p ... ECE = sum_{k=1}^{10} (n_k / n) |mean(y_k) - mean(p_k)|".
- v5's own Feb 28 bar is in registry MOD-24: "|B5| <= 0.5 x |B2| in EACH of broad and strict", "Final read keeps the original hard point-estimate bars (pooled and line-1.5 |bias| <= 1.25pp, ECE < 0.030, slope 0.85-1.15); insufficient counts use the single authorized extension through Mar 31, 2027". v2's incumbent weight and challenger family: registry MOD-24 and NHL-09, "a Feb 28 forward challenger among w in {0, 0.10, 0.20, 0.25} ... must clear 30 dates / 3,000 unique paired player-game observations, mean log-loss improvement >= 0.00010 nats over 0.20, simultaneous one-sided 95% lower bound > 0".
- Documentation duty (Borrow 1): the exact bar and an "every-priced-prop paired witness scorecard (reporting p_v2, p_v5, p_ref, and de-vigged consensus close on every row carrying all four)" must be written into the shadow README or PREREG addendum before Feb 28. Not yet done (fleet item C1; no such file on git).

**Evidence.** nhl-sog-prospective-bank (VM), with p_ref to be appended via the consolidated scorer sog_refinement2_model.py (NOT LOCATED on git; C1). The 1,732 Nov 14 to Dec 3 rows are appendix-only and "may NEVER be pooled to clear the 3,000-row floor". The ruling records as blank, pending VM commit: Variant B forward slope and per-slice biases, post-Dec-3 slate counts, nhl-sog-pricing scheduler state, and lists nhl-sog-v2-refinement-2/{PREREG,FENCED-DATES,BUILD-REPORT,model_params,stage2} as "[PENDING GIT COMMIT]". Frozen artifact hash: SHA-256 d10e1e33ea63c754e9449139c96336cb91f69be310a220b65f48020d494877be (quoted by the ruling; not recomputed because the file is not here).

**Prerequisites owed (named by the ruling):** p_v2 fit provenance (n = 141,855 versus 141,963), ECE function audit, RUL-20261207 commit, scorer consolidation and cron disable ("the Q5 cron disable" is a Luc/parent step, not a worker step), PEEK-LOG.md.

**Readiness.** BANKED-OFF-MAC; floor reachability UNPROVEN (3,000 rows and 30 dates strictly post Dec 4; at 281 priced rows per slate, my illustration only, about 11 slates would reach the row floor).

## Section 4: evidence-source ledger (what exists where)

Each line says how I checked.

On git, verified by reading the file in this worktree (docs branch 30553be0) unless a branch is named:
- beezy-docs/WORKSTREAMS.md (docs-branch copy); comb-notes copy via `git show origin/beezy-ops/sonnet-registry-comb-notes:beezy-docs/WORKSTREAMS.md`.
- beezy-docs/OPS-223-LAUNCH-2026-12-23.md; OPS-223-STOP-AMENDMENT-2026-12-27.md; OPS-225-S1-PREREG-2026-12-25.md; OPS-226-S2-PREREG-2026-12-25.md; S2-NO-QUOTE-TRACE-2026-12-27.md; OPS-232-SOAK-RESTART-2026-12-27.md; OPS-223-S2-CENSUS-2026-12-28.md; RES52-MODEL-IDENTITY-CHECK-2026-12-28.md; retro/WRONG-LIST.md.
- beezy-docs/argon-rulings/2026-12-28-mod35-nhl-sog-v2-refinement-2-NEON-RULING.md; 2026-12-28-mod27-cbb-gl-v3-NEON-CLOSURE-NOTE.md.
- beezy-ops/MISSION.md; beezy-ops/argon-rulings/RUL-20261116-mission-refined-verbatim.md; beezy-ops/novig-offset-ladder-preregistration-DRAFT-2026-11-24.md; beezy-ops/novig-offset-ladder/scorecard.py; ev/hurdleledger/; ev/maker_settlement.py.
- beezy-ops/nhl-sog-prospective-bank/code/prospective_bank.py (also on origin/main 6f90a2cc); beezy-ops/mod58-replacement/capture/{capture,replay}.py; beezy-ops/cbb/model/cbb_model.py; beezy-ops/cbb/benchmark/build_forward_open_frame.py.
- On branch origin/beezy-ops/ops-223-mak02-nearfair-participation-live (tip 7dad7311), read with `git show`: beezy-ops/mak02-participation/final_read.py, s1_read.py, s2_read.py, s1_config.py, s2_config.py. These are not on the docs branch or main.
- On branch origin/beezy-ops/res-52-cbb-opener-banking (36704809, unmerged): opener-banking extension of extract_bestbook_closes.py.
- origin/beezy-ops/mod48-ece-function-fix (7434551f): exists; diff against main touches mod03e and mod-tps-v1 only.

Banked data confirmed by read-only GCS listing (bucket gs://concrete-crow-445205-m4-mlb-data, checked 2026-12-29T02:17Z to 02:19Z):
- Novig/offset_ladder day folders through 2026-12-28, last shard 2026-12-29T01:00:52Z.
- NHL/last_refresh.json (timestamp 2026-12-28T12:31:55Z, end 2026-12-27) and NHL/skater_boxscores_master.csv.

Not located on git, this Mac, or the GCS prefixes I listed (VM or desktop only, per registry paths under ~/workspace/beezy):
- Journals and stores: mak02-participation/{journal,funnel,availability}.sqlite3; S1 and S2 CLV stores.
- Banks: nhl-sog-prospective-bank (data), nhl-sog-v2-refinement-2 shadow bank, goalie-confirm-sog/data, the MOD-58 capture ledger and BestBook NBA tape, CBB forward_projections_2027.jsonl / bestbook_openers.jsonl / executable_snapshots.jsonl, hurdle ledger record files, lane3_clock.json, lane3_pre_integrity_cohort.json.
- Governing documents: MAK-03-NOVIG-ASTRA-2026-12-24 and its packet; POLYMARKET-NEON-RULING-2026-12-17; NOVIG-LADDER-PERSISTENCE-2026-12-18; NHL-SOG-ROUND2-ASTRA-2026-12-20; NHL-SOG-ASTRA-REVIEW-2026-12-18; RUL-20261207-live-models-consult; NBA-OVERREACTION-ASTRA-2026-12-21; GOALIE-CONFIRM-PREREG-2026-12-19; NHL-14-G2-AMENDMENT-2026-12-22 and FREEZE-RECORD; RES-52-MODERATE-DOG-FORWARD-PREREG-2026-12-07; CBB-UNDERDOGS-CONFIRM-PREREG-2026-12-19; nhl-sog-v2-refinement-2/PREREG.md.
- Code: goalie-confirm-sog/; sog_refinement2_model.py; sog_v5_model; bank_forward_projections.py; refresh_forward_data.py; extract_executable_snapshots.py.

## Section 5: adjacent dated items I found while reading (not in the requested list)

Cited to the registry epic scan table (WORKSTREAMS.md, "Next milestone" column) and rows. Listed so the calendar is complete; not analysed.
- Dec 29, 2026 18:00 UTC and Jan 5, 2027 18:00 UTC: MAK-02 capture-repair status read and re-read.
- Jan 10: NHL-14 operational completeness check; MOD58-R2-MA GAM freeze date proposed by Astra (proposal only).
- Jan 15: BNK-05 checkpoint ("early kill only if mean CLV <= 0 with n_clv >= 20; binding at n=200").
- Jan 17 23:59Z: quotes stop for OPS-223, OPS-225, OPS-226.
- Feb 1: first screens for NFL and MLB markets (NFL-12, MOD-67, MLB-01, MLB-02).
- Feb 7: NHL-14 collection ends.
- Feb 8: SGP-02 preregistered decision date, "If it ran" (registry scan table; no outcome recorded).
- Feb 15: MLB-03 game-line audit (different from the CBB check).
- Mar 31: the single authorized extension for the SOG floors (MOD-24, MOD-35).
- Apr 15: RES-52 and CBB-UNDERDOGS-CONFIRM verdict reads.

## Section 6: what I did and did not do

Did: read the fleet brief and list; read the registry rows MAK-01, OPS-12, OPS-71, OPS-223, OPS-225, OPS-226, OPS-234, NHL-09, NHL-14, RES-52, MOD-24, MOD-35, MOD-58, MOD-66 with grep, fold and cut (no whole-row dumps into this document); read the listed governing files above; hashed each row in both registry copies to find differences; built an index of every path ever added on every ref to test whether cited files exist anywhere on git; read `final_read.py`, `s1_read.py`, `s2_read.py` at the live branch tip; ran read-only GCS listings; computed two epoch values with python.

Did not: run any read, grade, scorecard, final_read invocation or bank query; touch any scheduler, cron, journal or bank; contact anyone; merge, deploy, delete or tag. I did not edit the registry or any file other than this report. No secret or credential appeared in anything I read or committed.

Quotes from governing documents are verbatim except that I replaced dash characters inside quotes with plain hyphens to keep this file ASCII. Everything labelled "my computation", "my reading" or "PROPOSED" is mine and unconfirmed.
