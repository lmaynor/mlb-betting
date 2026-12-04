# MLB Earned Runs revival: from KILLED (ungradeable) to screened

Run Nov 19, 2026, at Luc's direction ("Yes let's do that"), following the RES-15 breadth examination, which killed the earned-runs row because no banked outcome source carries earned runs. This run banks the outcome source the examination named, validates it, joins it to the banked prices, and grades the market with the RES-09 screen's own machinery and standard.

## Verdict up top

**Earned runs is gradeable now, and at the house standard the answer is "too thin to judge," with the below-gate evidence leaning null.** The kill reason is gone: the export's pitching logs settle 6,695 of the 7,026 priced pitcher-games in the bank (95.3%). What blocks a verdict is the same wall RES-09 hit on every MLB cell: the registered screen requires at least 4 books quoting both sides at one line, and earned runs almost never gets 4. Across the whole price bank, 3,907 pitcher-games have one real book, 2,772 have two, 315 have three, and only 32 have four. Those 32 rows (31 settled, all in 2025) cannot form an out-of-sample read, so the screen returns its insufficient-data verdict, not a pass and not a kill.

Below the gate, as diagnostics only, the picture leans the way the other game-adjacent MLB markets went: at 2-book depth (2,981 settled, 1,818 out-of-sample over 140 dates) the fitted blend weight is +0.46 with t = 2.47, but the blend still loses to the de-vigged consensus on log-loss (+0.0136), calibration is far off the doctrine line (ECE 0.102 against a 0.015 bar), and median-book ROI in the gate band is −13.4%. A positive fitted weight that loses out of sample is the familiar AN-panel signature: trailing form does not generalize here. That is a lean, not a registered kill — the gate is part of the standard, and the standard's verdict is insufficient.

Disposition change, recorded on the RES-15 registry row: **KILLED → SCREENED — INSUFFICIENT AT THE REGISTERED GATE.**

## The source, and the earned-runs field

The sports-leader export (WalrusQuant/sportsleader-data, nightly Parquet releases; the same export the Nov 17 evaluation validated for NBA and NHL) publishes `mlb/pitching_game_logs` by season, 2021–2026. The field exists and is real: the schema carries `earned_runs` alongside `runs_allowed`, `outs`, `hits_allowed`, `walks`, and `strikeouts`, keyed by ESPN game_id, game_date, team, and player.

Field verification on the downloaded files (every file's sha256 matches the upstream manifest): 127,959 pitcher-games (125,429 regular season, 2,530 postseason), **zero nulls in earned_runs**, values 0–13, earned runs never exceeding runs allowed on any row, and no duplicate (game, player) rows. Starters per season ≈ 4,940, matching the team-game count.

## Fidelity: what the checks do and do not prove

The export is ESPN-derived. Following the Nov 17 report's framing: agreement with another ESPN-fed source proves the export faithfully reproduces ESPN's record; it does not independently prove the underlying numbers. The checks below therefore lean on the two genuinely independent legs available — our Statcast master (MLB's own tracking feed, not ESPN) and published Retrosheet/AP box scores (official-scorer records, not ESPN).

1. **Internal consistency (export against itself).** For every one of 29,650 team-games, the sum of the pitchers' runs_allowed equals the opponent's final score in the export's games file — 100%, zero total absolute difference — and summed earned runs never exceed the score. Game identification and run accounting are internally exact.
2. **Counting stats against our banked Statcast master.** 70,652 pitcher-games matched on date + normalized name + team (the match count is set by the repo player map's identity bridge, the same ~69% bridge RES-09 used). Exact agreement: hits allowed 99.80%, strikeouts 99.74%, walks 98.22% (counting Statcast's separate `intent_walk` event as a walk, as the box score does). Outs: 91.3% exact after one correction — the house Statcast derivation's event map omits `grounded_into_double_play`, worth 2 outs a time, which alone explains the bulk of the raw gap (the uncorrected map agrees 78.6%). The remaining outs differences are ±1–2 in both directions and are a limit of deriving innings from a plate-appearance master (fielder's-choice outs are ambiguous at that level; basepath outs between plate appearances are absent by construction). The identity and counting fields pin the rows; earned runs rides in the same verified rows.
3. **Earned runs against published box scores (the field itself).** Four spot-checks drawn from the graded panel, all exact: Jack Flaherty at Tampa Bay, Jun 20, 2025 — export 8, Retrosheet 8. Bryce Elder vs Philadelphia, Jun 27, 2025 — export 9, AP reports 9 (10 runs, nine earned). Tarik Skubal vs the Athletics, Jun 24, 2025 — export 4, Retrosheet 4. Yoshinobu Yamamoto at Atlanta, May 2, 2025 — export 0, six scoreless innings per AP/Baseball-Reference.

One side observation for the record: because the screen's Statcast event map omits `grounded_into_double_play`, the screen's derived `pitching_outs` undercounts by 2 outs per grounded-into double play. That is RES-09's own convention for its pitching-outs cell and was not changed here; it is flagged so a future reader of that cell knows.

## Banking

Banked Nov 19, 2026 under `gs://concrete-crow-445205-m4-mlb-data/Research/sportsleader_export/`: the six pitching-log files and six games files (2021–2026), a `banking_manifest.json` (per-file rows, bytes, sha256, upstream URL), and the upstream manifest as retrieved. Local working copies and all run artifacts are in `~/workspace/beezy/er-revival-work/` (data/, work/, outputs/). No standing job was created: the export is a nightly release, but forward banking only matters if a gradeable price panel ever exists, so it is a proposal, not a build (see below).

## The price bank

Action Network `earned_runs` partitions: 285 dates, 2024-03-20 to 2026-06-26; 48,375 quote rows; 7,295 quoted pitcher-games (2024: 2,357; 2025: 2,457; 2026: 2,481). Format: one over/under line per pitcher-game (0.5 to 4.5, overwhelmingly 2.5) with American odds per book. Real books quoting the market: DraftKings, BetMGM, bet365, Caesars (AN's consensus and open series excluded, per the screen's convention).

## The join

Method choices, made deliberately:

- **Identity** is the screen's own: normalized player name, fail-closed. Seven normalized names are shared by two ESPN pitchers (among them Luis Garcia, Logan Allen, Luis Ortiz); they settle only when unique on the date and get no trailing history.
- **Dates:** the panel uses the screen's MLB convention (AN slate date, the local game date). The export's `game_date` is the same local game date — this is not assumed: the settle rate below is the test, and a systematic one-day offset would have collapsed it (the known one-day hazard lives in the NBA box-score master, which keys by UTC tip date; the MLB masters key by local date, as RES-09 established).
- **Teams:** the candidate's team must be one of the event's two teams, after mapping AN's `OAK` to the export's `ATH` (the export uses ATH for all seasons; every other code matches as-is).
- A quoted pitcher with no log row that date stays unresolved (a scratched starter is the typical case); nothing is force-matched.

Result at any real-book coverage (7,026 pre-gate panel rows): **6,695 settled (95.3%)** — 2024: 2,147; 2025: 2,297; 2026: 2,251. Drops: 219 team mismatches (the fail-closed team check catching same-name pitchers on other teams), 112 unresolved, 0 ambiguous, 0 pushes (half-run lines cannot push). Settled population: mean actual 2.42 earned runs, over rate 46.3% at the quoted lines.

## The grade

The grade ran the screen's code unmodified — `scripts/discovery_screen.py` imported as a module; the only addition is the earned_runs outcome column its MLB adapter always lacked. Panel gate, settle, trailing features, walk-forward, scoring, and verdict are the screen's own.

At the registered standard (≥4 books): panel 32 rows, 31 settled, out-of-sample 0 against floors of 1,000 rows / 40 dates / 250 gated bets. **Verdict: insufficient_data.** Diagnostics below the gate (2-book: c +0.46, t 2.47, ΔLL +0.0136, ECE 0.102, median ROI −13.4%, 682 gated; 3-book: c −1.09, ΔLL +0.0153, median ROI −18.7% on 83 out-of-sample rows) lean null but are not verdicts.

What would change the answer: a price panel with real 4-book depth on this market (a different odds source, or AN book depth growing), at which point the same screen re-run grades it immediately — the outcome side is now banked and permanent. Forward-banking the export nightly is only worth wiring if that panel appears; until then the 2021–2026 bank plus a one-command refresh covers any future re-grade.

## Files

- Memo: this file. Registry: RES-15 row correction in `~/workspace/beezy/WORKSTREAMS.md`.
- Run artifacts: `~/workspace/beezy/er-revival-work/outputs/` (er_screen_result.json, er_diagnostics.json, er_settled_panel.parquet, er_oos.parquet, fidelity_result.json, fidelity_corrected.json, banking_manifest.json).
- Code: `~/workspace/beezy/er-revival-work/work/run_er_screen.py`, `work/fidelity_check.py` (research scripts; the repo was not modified).

---

# Addendum — the BettingPros panel (Nov 19, 2026)

Luc's follow-up to the revival: "Betting pros should have all those lines." He is right about raw depth and the gate still cannot be met — for a different reason than on AN. Same screen, same outcome adapter, same join conventions; only the panel source changes.

## The BettingPros bank: ER is there, and it is deep

- **Where:** `Odds/bettingpros/earned_runs/*.csv` — the historical backfill (`mlb-backfill-bettingpros`). Earned runs **is in the crawl's market config**: market_id 290 in `mlb_core.odds.bettingpros.MARKETS`, in the "player" and "all" groups the backfill runs. The same bank is normalized at `Odds/history/market=per_ou/`. There is no live MLB BettingPros crawl — the hourly bp-live jobs cover NFL/NHL/NBA only — so this is a historical bank: **508 date files, 2024-04-01 to 2026-06-29** (written Jun 29, 2026), 12,095 player×line rows, **12,038 pitcher-games** (2024: 4,568; 2025: 4,855; 2026: 2,615). All but 57 pitcher-games carry exactly one line.
- **Books posting ER in the feed** (two-sided rows over three seasons): DraftKings 11,504; BetMGM 10,578; PartyCasino 10,577 (an Entain skin that mirrors BetMGM almost row-for-row — depth, not independence); Caesars 10,041; Hard Rock Bet 7,298; Fliff 4,448; Fanatics 3,878; theScore Bet 2,705. **Zero rows in three seasons: FanDuel, bet365, BetRivers, SugarHouse, PointsBet, ESPNBet** (the legacy theScore column).
- **All-books depth per pitcher-game:** 0: 5 / 1: 68 / 2: 1,320 / 3: 547 / 4: 2,860 / 5: 1,771 / 6: 2,112 / 7: 3,355. **10,098 of 12,038 pitcher-games carry at least four books of some kind.** On raw coverage this bank dwarfs AN's (7,295 quoted pitcher-games).
- **Listed vs held vs posting:** BettingPros' own book registry (the /v3/books map its odds pages are built on, captured in `mlb_core.odds.bettingpros.BOOK_ID_TO_NAME`) lists 14 books for capture, and the crawl's fixed schema holds columns for all 14 — the bank holds every book BettingPros lists for this market. (The live earned-runs-allowed page itself is JS-rendered and out of season — header dated Oct 28, 2026 — and its text fetch returns no odds table; the registry plus three banked seasons are the evidence.) The gap is not crawl coverage: six of the fourteen listed books post no ER lines at all. BettingPros' player-page boilerplate names DraftKings, FanDuel, BetMGM, and Caesars as offering ER props; FanDuel's inclusion is boilerplate contradicted by the offers data — zero FanDuel ER rows in both the BettingPros and AN banks.

## Why the registered gate is unreachable here anyway

The screen's gate counts its own real-book set (AN book ids {68, 69, 75, 79, 123, 71, 49}). The members verifiable from banked AN panels are 68 DraftKings, 69 FanDuel, 75 BetMGM, 79 bet365, 123 Caesars. Ids 71 and 49 **never appear in any of the 8,864 banked AN panel files** and cannot be identified from banked data (in BettingPros' own registry those numbers are PointsBet and Hard Rock Bet, but that is BettingPros' namespace, not AN's — this run does not assume the identity). Of the five identified gate books, only three post ER on BettingPros — DraftKings, BetMGM, Caesars. FanDuel posts on neither source; bet365 posts on AN but not one row in BP's feed. **Gate-set depth per pitcher-game: 0: 59 / 1: 154 / 2: 3,626 / 3: 8,199 — the maximum attainable is 3.**

## Join (same adapter, same conventions)

BP's `Date` is the local game date, proven the revival's way rather than assumed: the ≥1-gate-book panel (11,979 rows) settles **11,369 (94.9%)** at the unshifted date — 2024: 4,305; 2025: 4,607; 2026: 2,457 — and collapses to 0.29% / 0.40% with panel dates shifted −1 / +1 day. Drops: 373 team mismatch, 237 unresolved, 0 ambiguous, 0 pushes. Settled population: mean actual 2.45 ER, over rate 46.7% — consistent with the AN panel's 2.42 / 46.3%.

## Grade

**At the registered gate (≥4 gate books): panel = 0 rows.** The screen's own verdict path returns **insufficient_data** (n_oos = 0 against floors of 1,000 rows / 40 dates / 250 gated bets). The gate is not merely unmet on this panel; it is unreachable in principle.

**Largest gate the panel can meet — 3 books (diagnostic, not a verdict):** panel 8,199 → settled 7,830 → out-of-sample 4,412 rows over 212 dates (the AN 2-book diagnostic had 1,818 over 140). Fitted blend weight **c +0.44, t 1.35** (the pass bar wants t ≥ 2.0); walk-forward ΔLL of the blend vs the de-vigged consensus **+0.0004** (pass requires < 0 — the blend does not beat the consensus); **ECE 0.031** against the 0.015 bar; median-book ROI **−6.9%**, with only 56 gated bets (below the 250 floor — this depth would return insufficient_data on the gated floor alone); control-subtracted best-price ROI **−16.8%** (model selections +5.4% on n=176 vs no-model line shopping +22.2% on n=391 — the model's picks subtract value from plain line shopping, the null signature). At 2 books (diagnostic): c +0.64 (t 2.58), ΔLL −0.0003, ECE 0.031, median ROI +9.8% on 147 gated, ctrl-sub −10.8% — the same shape as the AN diagnostics: a positive fitted weight that does not survive the standard.

## Disposition

**Unchanged in class, sharpened in reason: SCREENED — INSUFFICIENT AT THE REGISTERED GATE.** The AN panel fails the gate on depth (32 rows reach it); the BettingPros panel cannot reach it at all (max 3 gate books) despite being the deeper bank by every raw measure and joining just as cleanly. The binding constraint is the intersection of the gate's book set with the books that actually post this market. The largest-panel diagnostic (7,830 settled) leans null on the same elements as AN. What would change the answer is not more data: it is a standards ruling on which books count as real for non-AN panels (Hard Rock Bet and Fanatics are real US books sitting outside the gate's identified set), or a source where four of the current gate books post ER. Proposal only, no change made: no new crawl work is needed for ER — market 290 already rides the backfill's "all" group, so any future forward MLB BettingPros crawl brings ER with it.

- Artifacts: `~/workspace/beezy/er-bp-work/outputs/` (`bp_er_screen_result.json`, `bp_er_diagnostics.json`).
- Code: `~/workspace/beezy/er-bp-work/work/run_bp_er_screen.py` (research script; the repo was not modified; the revival's outcome adapter is imported verbatim).

---

# Standards amendment — the gate's book set, redefined (Nov 19, 2026)

Luc's decision, Nov 19, 2026: "Redefine which books count for the gate, then re-run formally." This amendment is written and committed to disk **before** the re-run, and it is decided from book-posting evidence only — no outcome, price-performance, or screen result played any part in drawing the sets below.

## The defect being cured

The registered gate counts a fixed set of books inherited from the Action Network panel (AN ids {68, 69, 75, 79, 123, 71, 49}). Two of its identified members do not deal this market at all — FanDuel posts zero earned-runs rows on either source across three seasons, and bet365 posts on AN but not one row in BettingPros' feed — and two more (71, 49) have never appeared in any banked AN panel and cannot be identified from banked data. A ≥4-book gate drawn from that set is unreachable in principle for earned runs on the BettingPros panel (maximum attainable depth 3) no matter how deep the bank is. The gate was measuring the book list, not the market.

## The rule (adopted)

**For a given market, the gate set is the independent real US books that actually post that market on the panel being screened; skins of the same operator count once; a book that posts zero rows for the market across the panel's full history is not a gate member for that market.**

Consequences of the rule, stated once: membership is per (market, panel source), so the AN panel and the BettingPros panel legitimately carry different gate sets for the same market; an aggregate or series that is not a book (AN's consensus series, AN's opening series) is never a member; and membership says nothing about any other market — a book excluded here for posting zero earned-runs rows remains a gate book wherever it does post.

**Scope of this amendment: gate membership only.** Everything else about the standard is untouched — the ≥4-book two-sided gate at one modal line, the RES-09 floors (n_oos ≥ 1,000, ≥ 40 dates, ≥ 250 gated bets), the five candidate elements (fitted c ≥ 0.25 with t ≥ 2.0, blend log-loss beats the de-vigged consensus, blend ECE ≤ 0.015, control-subtracted best-price ROI ≥ +2.0%), and the screen's classification logic. The screen itself runs unmodified, as in both prior runs.

## The earned-runs gate sets under the rule

**BettingPros panel — {DraftKings, BetMGM, Caesars, Hard Rock Bet, Fanatics}.** Judged book by book from the feed's two-sided posting record (2024–2026, 12,095 player×line rows):

- **DraftKings (11,504 rows) — in.** Real licensed US book, independent.
- **BetMGM (10,578) — in.** Real licensed US book, independent.
- **Caesars (10,041) — in.** Real licensed US book, independent.
- **Hard Rock Bet (7,298) — in.** Real licensed US book (the Seminole Tribe's book, live in multiple states), independent of every other member.
- **Fanatics (3,878) — in.** Real licensed US book, independent.
- **PartyCasino (10,577) — out.** An Entain skin of BetMGM; it mirrors BetMGM almost row-for-row. The rule counts an operator once, so it adds no independent quote.
- **Fliff (4,448) — out.** A sweepstakes / social sportsbook: its prices are sweepstakes-coin prices, not real-money wagers, and it is not a licensed real-money US book. It fails the "real book" test on what it is, not on how its prices performed.
- **theScore Bet (2,705) — out.** Not a US book: theScore Bet takes no bets in the United States (the book under this name operates in Ontario; its former US arm is the operation that became ESPN Bet — a separate column in this same feed, posting zero earned-runs rows). The gate counts US books.
- **FanDuel, bet365, BetRivers, SugarHouse, PointsBet (0 rows each) — out for this market on this panel**, under the zero-rows clause. bet365 remains a member on the AN panel, where it posts.

**Action Network panel — {DraftKings (68), BetMGM (75), bet365 (79), Caesars (123)}.** The AN earned-runs feed carries exactly six book ids: those four real books, plus 15 (AN's consensus series — an aggregate, not a book) and 30 (the opening series — not a book), both excluded as non-books. FanDuel (69) does not appear in the feed at all — zero rows — so it is not a member for this market on this panel. The set changes on paper from the registered list; mechanically it does not change the AN panel, because the removed names contributed zero rows and the four members' native ids are already in the screen's membership list.

## How membership reaches the unmodified screen

The screen tests membership by book_id against its own list ({68, 69, 75, 79, 123, 71, 49}) and uses ids only as opaque membership and distinctness tokens — no computed quantity depends on which id a book carries. The formal run's frame therefore encodes the amended BettingPros set as: DraftKings → 68, BetMGM → 75, Caesars → 123 (their verified AN ids, as in the prior run), and Hard Rock Bet → 71, Fanatics → 49 — the two remaining slots in the screen's list, assigned arbitrarily between the two books. This assignment makes **no identity claim in either namespace**: AN ids 71/49 never appear in any banked AN panel and are unidentified there, and the same numerals in BettingPros' own registry (71 PointsBet, 49 Hard Rock Bet) are a coincidence the encoding does not rely on. Every other BettingPros column is assigned an id outside the screen's list, exactly as the prior run treated non-gate books. The AN run needs no encoding: its four members' native ids are already members and its non-members contribute no rows, so the unmodified screen's run on the AN panel is already the amended-gate run; it is re-executed formally below and must reproduce the revival's panel (32 rows) exactly.

Recorded in parallel: a dated note on the RES-15 registry row in `~/workspace/beezy/WORKSTREAMS.md`. The formal re-run follows this amendment; its results are appended after it.

---

# Formal re-run under the amended gate (Nov 19, 2026)

Executed after the amendment above was on disk, with `scripts/discovery_screen.py` imported unmodified, the revival's outcome adapter verbatim, and the same join conventions as both prior runs. Code: `~/workspace/beezy/er-bp-work/work/run_er_formal_redefined.py`. Artifacts: `~/workspace/beezy/er-bp-work/outputs/er_formal_redefined_result.json`, `bp_er_formal_settled_panel.parquet`, `bp_er_formal_oos.parquet`.

## BettingPros panel — the formal run

Amended-set depth per pitcher-game (two-sided members of {DraftKings, BetMGM, Caesars, Hard Rock Bet, Fanatics}): 0: 6 / 1: 98 / 2: 1,854 / 3: 4,479 / 4: 2,117 / 5: 3,484 — **5,601 of 12,038 pitcher-games carry at least four gate members**, against a maximum of 3 under the old book list. The gate is reachable now; what it returns is a different matter.

Panel accounting at ≥4 members: 122,058 long rows in; 35,460 excluded as non-member books (PartyCasino, Fliff, theScore Bet, and the zero-row columns); 12,032 rows pre-gate; 6,430 below the ≥4 gate; **panel 5,602 rows**. Settle: **5,372 settled (95.9%)**, 58 unresolved, 172 team mismatch, 0 ambiguous, 0 pushes. The ≥4 panel is a 2025–2026 panel (3,094 / 2,508 rows by season; in 2024 fewer than four members ever agreed on a modal line for the same pitcher-game). Settled population: mean actual 2.46 ER, over rate 46.7% — consistent with every prior panel.

**The screen's verdict: insufficient_data** — returned by its own classification path, on the third floor: out-of-sample **n = 2,947 (floor 1,000 — met)** across **146 dates (floor 40 — met)**, but **gated bets = 86 (floor 250 — missed)**. The gated count is the number of out-of-sample rows whose blend edge against the median book lands in the standard's 3–12% gate band; at this panel's fitted blend, few rows do.

The graded elements, reported as measured (they are **not** a verdict — the floor binds before the screen reaches them): fitted blend weight **c +0.306** (clears the 0.25 bar) with **t = 1.04** (bar 2.0 — fails); walk-forward ΔLL of the blend vs the de-vigged consensus **+0.00127** (bar < 0 — the blend loses to consensus, fails); blend **ECE 0.0339** (bar 0.015 — fails); median-book ROI **+0.1%** on the 86 gated bets; best-price ROI: model selections **+8.7%** (n = 290) vs no-model line-shopping control **+27.4%** (n = 302), **control-subtracted −18.7%** (bar +2.0% — fails). Four of the five candidate elements fail on the formal panel and the fifth clears on point estimate without significance — the same null signature as the AN 2-book diagnostic and the BP 3-book diagnostic, now measured at full formal scale (2,947 out-of-sample rows) instead of below the gate.

## Action Network panel — formal re-execution

Re-run under the amended AN set {DraftKings, BetMGM, bet365, Caesars}: the feed's raw book ids are {15, 30, 68, 75, 79, 123} (verified in the run — the removed registered names 69/71/49 contribute zero rows, and 15/30 are the non-book series), so the unmodified screen's run is the amended-gate run. It **reproduces the revival exactly**: panel 32 rows, 31 settled, out-of-sample 0 — **insufficient_data** on all three floors. Nothing about the AN panel changes under the amendment, as the amendment itself predicted.

## Disposition

**Earned Runs stands as SCREENED — INSUFFICIENT, with the reason changed a final time.** It is no longer insufficient because the gate cannot be reached: under the amended, posting-based book set the BettingPros panel clears the sample and date floors at full scale. The screen's formal verdict is insufficient_data on the gated-bets floor (86 of 250), and every element the screen can grade on that panel fails or is insignificant, with the model's best-price selections running 18.7 points behind plain line shopping. That is reported as the screen returned it — the classification is insufficient_data, not a formal kill, because the standard's own path stops at its floor. What would change the answer now is not a different book list or a deeper bank; it is a model whose edge against the median book actually lands in the gate band often enough to grade, or a ruling that the gated floor itself should be revisited — neither of which this run presumes. Registry: RES-15 row updated with this result.
