# NFL pregame spread ladder measurement: the spec for the VM pass

Dec 27, 2026. A specification, not a measurement. Nothing here was run. No data files are in git.
Governing text: the Dec 27 Neon ruling (beezy-docs/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md, Question 3). Parent programs: OPS-226 (S2) and OPS-223 (control). The registry has no row for this measurement; it is not given an ID here (see section 9).

## 1. Plain language first

**What was asked.** Neon will not let the football key-number rule turn on (key numbers 3, 4, 7, 10; bracket-gap trigger 0.045; landing-mass split) until one clean pregame NFL spread ladder measurement exists on held data. The held data is on the Beezy VM, not on git. This document is the exact recipe for the VM side to run in one pass.

**Does the census document already specify it? No.** NFL-RFQ-CENSUS-2026-12-26.md measures RFQ flow (how many clean cross-game requests arrive per slate against Neon's bar of 25). It says nothing about spread ladders, bracket gaps or landing mass. Its verdict section is still PENDING in this copy. So this spec was needed.

**A prior partial exists and is not on this branch.** Branch beezy-ops/sonnet-nfl-spread-ladder-census (commit c3fd99d9) has a report with the landing-mass table measured from nflverse history and a short ladder spec. I read it. Where this spec and that one differ, this one governs, and section 8 lists the differences, including one internal inconsistency in the earlier spec's control brackets.

**What the VM pass produces.** For each NFL game with a usable pregame ladder: the bracket gap at each key number, and for non-key control numbers; the share of key brackets that exceed 0.045 versus the share of control brackets that do; and the landing-mass table. Then a verdict per key number against the pre-registered 0.045 trigger, using the rule in section 6.

**What it cannot do.** It cannot turn anything on. Football spreads stay unpriced until Luc says go, per the ruling. It also depends on how many NFL games the tape holds; if the count is small the verdict is "insufficient data", which is a valid result.

**Decision for Luc.** Whether to adopt the four proposed parameters in section 6.3 before the data is read (they are mine, not Neon's). Whether to extend NFL capture over the remaining regular-season slates if the tape count is too small is a separate call, taken only after step 1 of the pass reports the count.

## 2. What the ruling fixed, and what it left open

Fixed by the ruling (copied, not interpreted):

- Key-number list {3, 4, 7, 10}, secondary monitor {6, 14}.
- Bracket gap `G = P(over N - 1.5) - P(over N + 0.5) > 0.045` as the general trigger.
- Split rule when triggered: `P(X >= N) = P(over N + 0.5) + G * w_N / (w_{N-1} + w_N)`, with `w_k` "the empirical pre-game point-mass landing frequency at margin/total k".
- Required measurement: "one clean pregame NFL spread ladder measurement on held data". The TEN@LV in-game gap of 0.106 at 3 is not usable.
- Bracket validity standards from Questions 1, 2 and 6: 1+ valid two-sided book per bracket line (2+ distinct books across both when available), de-vig before averaging, reject a bracket whose two-way overround exceeds 8.5%, monotonicity `P(over N - 1.5) > P(over N + 0.5)`, staleness is the worse of the two brackets' ages, bracket timestamps within 120 seconds of each other.
- NBA reference noise: median gap 0.023, 90th percentile 0.050, maximum 0.073.

Left open by the ruling, and fixed here (each is a choice, flagged in section 6.3 or section 7):

- How to define `w_k` (signed or absolute margin, conditional on the spread or not).
- What counts as "clean" and "pregame" in operational terms (snapshot time, book count, freshness).
- What "supports the trigger" means as a decision rule.

## 3. Geometry, so nobody reads the strikes backwards

Everything is in favorite-margin terms. Let `fm` be the favorite's margin (positive when the favorite wins by that many). `fm` is an integer in regulation. For a half-point favorite line `L` (the favorite gives `L` points), the favorite covers when `fm > L`.

- Kalshi `KXNFLSPREAD` strike suffix `N` is floor strike `N - 0.5` (the gate audit proved this on 16,855 floor-bearing catalog entries for the spread, total and game families; row 29 of S2-GATE-INTEGRITY-AUDIT-2026-12-26.md). The favorite-team ticker at strike `N` resolves YES when `fm >= N`, so its fair is `S(N) = P(fm >= N)`.
- Bracket for key number `N`: the two half-point lines `N - 1.5` and `N + 0.5`, which are tickers at strikes `N - 1` and `N + 1`. Gap `G_N = S(N-1) - S(N+1) = P(fm in {N-1, N})`, which is `w_{N-1} + w_N` in landing-mass terms.
- The direct strike `N` (line `N - 0.5`) sits between them. When it also has a valid price it gives a free check of the midpoint rule (section 5.4).

Worked example for N = 3: lines 1.5 and 3.5, tickers at strikes 2 and 4, gap `S(2) - S(4) = P(fm in {2, 3})`, direct strike 3 (line 2.5).

Use only the favorite team's tickers. The underdog's tickers measure the other tail and are not needed for any key number at 3 or above.

## 4. Data and what to read first

All of this lives on the VM under ~/workspace/beezy. None of it is reachable from git. I read the reader code on branch beezy-ops/ops-223-mak02-nearfair-participation-live (beezy-ops/mak02-participation/consensus_tape.py) and the witness model on this branch (witness-src/src/model.rs); I did not see tape rows.

- **Primary source: the books tape**, `live-odds-measurement/bestbook_books.jsonl` plus every rotation segment (the `.jsonl` segments are the only complete copies of their segments; never drop one as a duplicate of a `.gz`). Rows are keyed `(tk, book, side)` with `period == 'full'`, carry `prob`, the tape time `t`, and the `removed` and `is_placeholder_cap` flags. Use the estate's own `TapeConsensus` (consensus_tape.py) to read it. Do not reimplement consensus. It already excludes kalshi, consensus, open and the DFS boards, requires both sides, bounds the pair sum to [0.90, 1.15], de-vigs each book as `p_yes / (p_yes + p_no)`, and takes the median across books. `leg_detail(ticker)` returns `(fair, source_ts, bb_event, n_books)`.
- **Cross-check source: Kalshi's own ladder**, the `KXNFLSPREAD` bid and ask for each strike, from the stream tape or the catalog/market-meta files (`kalshi_market_meta.jsonl`, `bestbook-eval/kalshi_catalog_cache.json`). This is a cross-check only and never enters the verdict (section 6).
- **Kickoff times and game state: the ESPN NFL scoreboard**, which the NFL RFQ capture already uses. A game counts as pregame only while ESPN state is `pre`.
- **Landing mass: nflverse schedules** (`NFL/nflverse/schedules/schedules.parquet` in the held GCS bucket, per the prior branch). The prior branch's `beezy-docs/nfl-ladder-measurement/measure_landing_mass.py` implements the definitions in section 5.5. I read the code and its definitions match; I did not run it.
- **Not a source: bettingpros NFL spread snapshots** (`Odds/bettingpros_nfl_games/spread/`). The prior report found 86.6% of games with 3+ books show more than one distinct "main" line at one timestamp, so they are stale carried-forward quotes, not a ladder. I did not re-check that claim.

Field-name caution: the witness model names a line's fields `event, typ, period, team, player, strike` and a price's `book, side, american, decimal, prob, fee, size, book_ts, since`. The books tape's row-level names were seen only through consensus_tape.py. Before running, print one NFL spread row from each source and confirm the names below; if any differ, fix the name, not the logic.

## 5. The measurement

### 5.1 Step 0, availability census (do this first, report it, then continue)

Replay the books tape and report: first and last tape time; the list of NFL games (by `bb_event` `nfl:YYYY-MM-DD-AWAY-HOME`) that have any `KXNFLSPREAD` ticker; per game the number of distinct spread strikes with at least 2 contributing books at the anchor snapshot. If fewer than 30 games have any key bracket (section 5.3) the pass still runs and reports, but the verdict will be INSUFFICIENT DATA by rule R1 and the report should say so in its first line.

### 5.2 Population and snapshots

Population: every NFL game on the tape that (a) has a kickoff time from ESPN, (b) has ESPN state `pre` at the snapshot time, (c) has an identifiable favorite (section 5.3), (d) is regular season or playoff (tag the week; do not drop any).

Snapshots, one set per game:

- **A1 (primary, the only one used in verdicts): the tape state as of kickoff minus 60 minutes.**
- A2: kickoff minus 180 minutes. A3: kickoff minus 10 minutes. Descriptive only (is the gap stable as kickoff nears).

Reason for one primary snapshot: brackets within a game and across snapshots are correlated, so extra snapshots would look like extra evidence without being so. The 60-minute choice is mine; it is inside S2's 10 to 840 minute window and avoids the thinnest quotes right at kickoff. It was fixed before any data was read.

Replay by receipt order, gating each row on its own timestamp, exactly as the NFL RFQ census does, so the state at the snapshot is what a live reader would have held.

### 5.3 Per-game ladder construction

1. **Favorite.** The team whose `KXNFLGAME` moneyline consensus fair win probability exceeds 0.52. If neither team exceeds 0.52 the game has no favorite for this purpose; exclude it and count it.
2. **Strikes.** For every favorite-team `KXNFLSPREAD` ticker of the game, call `TapeConsensus.leg_detail(ticker)` at the snapshot. Keep strikes whose result has `n_books >= 2` (the clean tier). Record `fair`, `n_books` and `source_ts`.
3. **Staleness.** A strike is valid only if `0 <= snapshot_time - source_ts <= 600` seconds, the same two-sided bound S2 uses at leg build. Read `source_ts` as given. If the price row carries a book-supplied time (`book_ts`), prefer it over the tape `t`: the gate audit (row 31) found that in rotated segments `t` is a witness reprint time, which makes every row in a reprint burst look fresh and simultaneous. Where only `t` is available, flag the game `ts_semantics = reprint` and report the count; do not silently trust the 120-second synchronization test there.
4. **Monotonicity.** The valid strikes must satisfy `S(k)` non-increasing in `k`. If a bracket's own `S(N-1) <= S(N+1)`, that bracket is crossed: reject it, count it, and keep it in the denominator of the rejection table (it is evidence about noise).
5. **Overround.** The tape reader already bounds each book's pair sum to [0.90, 1.15]. The ruling's tighter bound (overround at most 8.5%) is not enforced by the reader. Apply it at row level if the pair sum is available, otherwise record that it could not be applied. See section 8, item 3.
6. **Brackets.** For `N` in the sets below, form `G_N = S(N-1) - S(N+1)` when both strikes are valid at the snapshot and their source times are within 120 seconds of each other (subject to the caveat in step 3).
   - Key class K: N in {3, 4, 7, 10}.
   - Secondary class S: N in {6, 14}.
   - Control class C: N in {2, 9, 12, 13}. These are the numbers whose bracket `{N-1, N}` contains none of the margins 3, 4, 6, 7, 10, 14. Margin 5 and 8 brackets (N = 5 contains 4; N = 8 contains 7) are not controls.
   - Do not compute N = 1 (its bracket touches margin 0, which does not occur in regulation).

Report, per class and per N, how many games had the bracket (availability). Brackets exist only where the books quote alternate lines near the key number, so the measured population is "games whose ladder reaches that number". That matches how the trigger would be used in production, since it can only fire where both bracket lines are quoted.

### 5.4 Midpoint error at key numbers (descriptive, not a verdict input)

Where the direct strike `N` is also valid with `n_books >= 2`:

- `mid_N = (S(N-1) + S(N+1)) / 2`, `err_mid = mid_N - S(N)`.
- `split_N = S(N+1) + G_N * r_N` with `r_N = w_N / (w_{N-1} + w_N)` from the landing-mass table in 5.5, `err_split = split_N - S(N)`.
- Report mean, median, 90th percentile of absolute error, and the share within 0.015 (the ruling's corroboration band, Question 2) for each rule, per key N.

This is the direct test of the ruling's claim that the midpoint understates the favorite's cover probability across 3. It needs the direct line to be quoted, so n will be smaller than the bracket count. Do not use it to tune `r_N`.

### 5.5 Landing mass `w_k` (from nflverse history)

Definitions, fixed before any result was seen:

- `fm = sign(spread_line) * (home_score - away_score)` (nflverse `spread_line` is positive when the home team is favored). Drop games with spread 0 or missing result or spread.
- `w_k(N)`: the share of games with `fm = k` among games whose closing absolute spread is within 1.5 of `N`. This is a signed, conditional definition. It is my reading of the ruling's phrase "pre-game point-mass landing frequency"; Neon should confirm it (section 7).
- `G_N^hist = w_{N-1}(N) + w_N(N)` and `r_N = w_N(N) / (w_{N-1}(N) + w_N(N))`.
- Report for three eras (1999 to 2026, 2015 to 2026, 2021 to 2026) with game-level bootstrap 95% intervals, N = 1 to 15, plus push rates at integer closing spreads.

Reference values the prior branch measured (its numbers, not re-run by me): `G_N^hist` all years is 0.117 at N=3, 0.123 at N=4, 0.096 at N=7, 0.055 at N=10, 0.058 at N=6, 0.071 at N=14; `r_3` 0.789, `r_4` 0.241, `r_7` 0.629, `r_10` 0.840. Use them only to sanity-check the VM run's reproduction (a rerun should match to the third decimal on the same file and seed), not as inputs.

### 5.6 Outputs (stay on the VM; only the report text goes to git)

1. Availability table (5.1) and exclusion counts (no favorite, not pregame, no kickoff, crossed, stale, reprint-flagged).
2. Per game and N: `S(N-1), S(N+1), S(N)` if present, `n_books` of each, `G_N`, snapshot ages, flags. Keep as a local CSV, never in git.
3. Per class and per N: n games, median `G`, mean `G`, 90th percentile, share with `G > 0.045`, with 95% game-cluster bootstrap intervals (2,000 resamples, fixed seed 7).
4. The 5.4 error table.
5. The 5.5 landing-mass table and the comparison `G_N` (market, A1) versus `G_N^hist` per key number.
6. A2 and A3 medians per key number (stability), descriptive.
7. Kalshi cross-check (section 6.4).
8. The verdict lines from section 6.

## 6. The verdict rule against the pre-registered trigger

### 6.1 Unit and population

The unit is the game. Each game contributes at most one bracket per N at snapshot A1, clean tier (both bracket strikes with at least 2 contributing books). The verdict uses only this. All intervals are game-cluster bootstraps.

### 6.2 Rules (fixed before the data is read)

- **R1, evaluable.** A cell (class, N) is evaluable only with at least 30 games. Fewer: that cell is INSUFFICIENT DATA, and no statement about it is a pass.
- **R2, key numbers.** For each N in {3, 4, 7, 10}, with the median `G` and its 95% interval:
  - SUPPORTED at N if the lower bound of the median is above 0.045.
  - NOT SUPPORTED at N if the upper bound of the median is at or below 0.045.
  - Otherwise INCONCLUSIVE at N.
- **R3, false-trigger rate.** On the pooled control class C (cells need not each reach 30; the pool needs 30): the share of control brackets with `G > 0.045`. PASS if the upper bound of the 95% interval is at most 0.20.
- **R4, overall.** The measurement SUPPORTS THE PRE-REGISTERED TRIGGER only if R2 is SUPPORTED at all four key numbers and R3 is PASS. Any other combination: report the per-number results, and state plainly that the trigger is not supported as a whole. Never pool the key numbers into one pass.
- **R5, consequence.** A SUPPORTS result means only that the question of activating the football key-number spec is open for Neon and Luc. It turns nothing on. A NOT SUPPORTED or INSUFFICIENT result is a valid deliverable and leaves football spreads off.

### 6.3 Parameters that are mine, not Neon's (adopt or amend before data is read)

The ruling fixed 0.045 and the key list. These four are proposals, each chosen once and not tuned: the 30-game minimum (R1), the 0.20 false-trigger ceiling (R3), using the median `G` rather than the mean (R2), and the A1 anchor at kickoff minus 60 minutes (5.2). Variants tried: one. If any is changed after the data is read, the report must say how many variants were run and apply a multiple-testing penalty, per the repo's evidence rules. The noise reference for choosing the 0.20 ceiling is the ruling's own NBA tape (90th percentile 0.050, so roughly 10% of NBA brackets exceed 0.045 on noise alone): 0.20 allows twice that.

### 6.4 Kalshi cross-check (never in the verdict)

For the same games and snapshot, form the Kalshi ladder from the favorite-team `KXNFLSPREAD` strikes using the bid-ask midpoint, requiring both sides present and (proposed) a spread of at most 5 cents. Compute `G_N^Kalshi` the same way and report its difference from `G_N` (books) per key number. A large, consistent difference is a finding (exchange noise or a stale book ladder) but is not scored. Reason it is excluded: Kalshi prices include the venue's own bid-ask and fee structure and the books tape excludes Kalshi from its consensus on purpose.

### 6.5 What a result would and would not mean

- Landing-mass spikes at 3 and 7 are known history; the measurement tests whether the market's pregame ladder carries a gap large enough to trip 0.045 reliably at key numbers and rarely at controls. Real tape noise can push controls over 0.045 (the ruling's NBA 90th percentile is 0.050), which is exactly what R3 measures.
- It does not test whether the split rule improves a price (5.4 is descriptive). It does not test edge. It carries no CLV claim. Everything is UNVALIDATED until forward evidence.
- It says nothing about NCAAF or any non-spread market. Totals are out of scope here.

## 7. Questions for Neon and Luc (none block the VM pass, all affect how to read it)

1. **Definition of `w_k`.** Signed favorite margin conditional on the closing spread being within 1.5 of N (used here), or an unconditional or absolute-margin frequency. The ruling's own illustration ("margin 3 carries about 15.5% mass versus about 3% at margin 2") matches the absolute, two-sided margin for 3 (15.1% to 15.4% in the prior branch's data) but the figure for margin 2 does not (4.1% to 5.1% there). The ruling's ratio `w_3 / (w_2 + w_3)` comes out near 0.79 on either basis, so the output barely moves, but the quoted components should not be reused.
2. **Gap threshold is on market gaps, the history is on outcomes.** The 0.045 trigger is applied to a quoted gap; `G_N^hist` is an outcome average. They need not agree, and 5.6 item 5 reports the difference rather than assuming it.
3. **De-vig method.** The ruling says "Power/log de-vig (matching the standing two-way de-vig standard)". The tape reader's standing method is proportional normalization (`p_yes / (p_yes + p_no)`) with median across books. See section 8, item 3.

## 8. Where this spec differs from or flags something in earlier material

1. **Control brackets in the prior spec are inconsistent with its own table.** The prior branch's section 6 lists non-key numbers "5, 8, 9, 12", but its own section 4.4 table marks 5 and 8 as brackets that contain a key margin (4 and 7). A control set built from it would include two brackets that should fire. This spec uses {2, 9, 12, 13} (N=13 and N=2 added, 5 and 8 removed).
2. **The prior spec's pass thresholds (80% of key brackets above 0.045, 20% of non-key) were labeled proposed by its author.** They are not adopted here. This spec's rule uses the median with intervals and a false-trigger ceiling, and the choice is flagged in 6.3.
3. **Ruling versus code on de-vig and overround.** The ruling (Question 2) calls Power/log de-vig the standing standard and rejects brackets above 8.5% overround. The tape reader in the live code branch de-vigs proportionally and bounds the pair sum to [0.90, 1.15] (a 15% overround ceiling), with no 8.5% test. I could not tell from git whether Power de-vig exists elsewhere in the estate. For the gap measurement the method difference is small at these probabilities but it is not zero, and the 8.5% bound is looser than ruled. Verified: the code (consensus_tape.py, header docstring and `_aggregate_from_constituents`). Not verified: whether another component applies Power de-vig before the tape reader.
4. **Reprint timestamps weaken the sync test.** In rotated segments the tape `t` is reprint time (gate audit row 31), so the ruling's 120-second bracket synchronization and the staleness bound may pass trivially. Step 5.3.3 prefers book-supplied times and flags the rest.
5. **The earlier census still reads PENDING.** NFL-RFQ-CENSUS-2026-12-26.md in this branch has no verdict section. Whether the Dec 27 replay has run is not knowable from git.

## 9. What I did not check

- No tape row, ESPN snapshot, Kalshi file or nflverse file was read. Every VM path above is as cited by other documents.
- I did not run or test the prior branch's script, and the landing-mass figures in 5.5 are the prior branch's.
- I did not verify how many NFL games the tape holds. Step 0 exists for that reason. The prior report says 42 regular-season games remain after Dec 27 (9 Dec 27, 1 Dec 28, 1 Dec 31, 15 Jan 2 to 4, 16 in week 18) and that the NFL RFQ capture stopped at Dec 27 02:30Z; taken as reported.
- The books tape's exact row field names (see the caution in section 4).
- The registry (WORKSTREAMS.md, 729 lines) was searched for the key-number and ladder-census items, not read in full; it has no row for this measurement. Registering one is Luc's call (item 14 of this run edits the registry front matter, not rows).

## 10. One-pass checklist for the VM side

1. Confirm field names (section 4 caution). Confirm the books tape span and that no `.jsonl` segment is missing.
2. Step 0 availability census (5.1). Stop and report if fewer than 30 key-bracket games.
3. Build snapshots A1, A2, A3 per game (5.2), ladders (5.3), brackets (5.3.6).
4. Compute 5.4 and the Kalshi cross-check (6.4).
5. Run landing mass (5.5) on the nflverse file, fixed seed 7.
6. Apply R1 to R5 (6.2). Write one report in the beezy-docs style with the outputs in 5.6. Commit only the report. Keep every per-game CSV, tape extract and database local.
