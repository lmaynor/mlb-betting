# Full-Surface Map — everything we price or could trade, crossed with Kalshi / Novig / ProphetX

Built Nov 24, 2026, at Luc's challenge ("we seem so narrow now"). Read-only inventory and evidence audit. Sources are cited per section; every cell classification rests on a file or dataset named in §6.

## The plain-language picture

**The board is much wider than tonight's lanes, but most of the width is not where tonight's work sits — and the narrowness is three different problems wearing one coat.**

Our models price **27 prop stats daily** across NBA, NHL, and NFL (10 per the projections pipeline for NBA and NFL, 7 for NHL), plus the double-/triple-double constructs, first basket, first TD, the MLB ledger-era families, and two soccer game markets. The research program has dispositioned 47 markets (RES-15): 1 proven edge (NHL saves), 1 near-edge (NHL shots on goal), 10 more active in dated judgment pipelines, 4 candidates, 7 screened-clean, 11 never banked, 13 killed. Tonight's maker/taker lanes touch **7 families on Novig, 6 probed families on Kalshi, and (as of tonight's first probe) the game-line ladders on ProphetX**. That is the narrow part Luc sees, and it is real.

But the map shows the narrowness decomposes:

1. **Earned narrowness.** The sportsbook game-line direction is a measured null in every sport (killed twice, two instruments), the NFL passing family is clamped to consensus by design, and the combo-stat constructs (PRA/PR/PA, double-/triple-double) were screened and found empty. That width is closed on evidence, not neglect.
2. **Venue-shaped narrowness.** Our single most active NHL family, shots on goal, **does not exist on Kalshi at all** (full catalog scan, AUT-11) — so the NHL maker lane can only ever live on Novig. Conversely, ProphetX lists families we cannot bank anywhere else (rebounds+assists has no Action Network folder; double-doubles have no sportsbook price series) — width that exists only on the newest lane.
3. **Unexamined width.** This is the actionable part. NBA steals and blocks are priced by the pipeline every day (distributions exist, blend weights zeroed) yet were never in the 47-market exam and never screened. Kalshi's NFL game books have never been probed (AUT-13 was NBA-only). Kalshi's NHL saves series exists but has never had a depth read. The entire Kalshi futures board — 195 series banked daily since Nov 19 — is available and unpriced because the simulation that would price it (P_sim) was never built. And ~43,700 NBA period-prop legs flow through Kalshi combos with no sportsbook panel and no period model behind them.

**Biggest ready-but-untraded chunks:** ProphetX's pre-game game-line ladders (checked tonight: NFL spreads 100% two-sided, off-main rungs carrying 8,000–11,700 units within 3¢ of the touch); Kalshi NBA points, the one Kalshi prop both probed and named in Neon's shadow ladder; the Novig offset ladder's untested breadth (NBA/NFL props at 1–3¢ offsets, where the study only ever quoted deep discounts in 7 families).

**Biggest priced-but-unavailable chunks:** NHL SOG on Kalshi (absent, full stop); NBA period props (flow exists, panel and model do not); the five MLB families whose prices have banked since 2024 but whose prediction banks do not exist until Feb 1, 2027; soccer player props (no price panel anywhere until the Dec 1 trial).

**One source gap, stated plainly:** tonight's quoting-targets memo (`quoting-targets-2026-11-24.md`) had not landed when this map was built. Kalshi/Novig book characterizations below rest on the AUT-13 probe bank and the maker diagnosis §6 inventory instead; when the targets memo lands, the Kalshi/Novig depth cells should be refreshed from it.

## How to read the matrix

Cell codes, per family × venue:

- **QTD** — we have quoted or traded there (paper counts; evidence pointer in the family row).
- **CHK** — the venue's book/prices for this family are in our own data (probe bank, feed ledger, or tonight's probe), but we have never quoted there.
- **PRC** — priced by our models, venue lists it (series/catalog evidence), never exchange-checked by us.
- **AVL** — available on the venue, not priced by us.
- **ABS** — absent on the venue (verified, not assumed).
- **UNV** — unverified: no source in hand settles it.

Evidence grades are RES-15 dispositions plus the standing scoreboard and tonight's venue cut (`novig-picks-record-2026-11-24.md`), which refined one claim: the NHL SOG soft-layer edge holds on non-Novig prices (+3.92%) and is significantly negative at Novig prices (−9.90%, n=678) — a taking warning, not a making one (the maker anchor is leave-Novig-out by construction).

## The matrix — NBA

| Family | Evidence grade | Kalshi | Novig | ProphetX | Lane that fits | Missing piece |
|---|---|---|---|---|---|---|
| Points | ACTIVE (Tier-1; RES-11 judgment Dec 13) | CHK — KXNBAPTS probed (AUT-13: $23 median ask, 2¢ spread); Neon's only Kalshi prop for the shadow ladder | CHK — priced-at in ledger (n=627); executor leaves points display-only by allowlist | CHK — 78 markets in tonight's probe | Take (officials) · Make (Kalshi shadow, Novig ladder) | Kalshi fee-rounding/LIP check + Dec 2 checkpoint |
| Rebounds | ACTIVE (Tier-1; Dec 13) | CHK — KXNBAREB probed; thin ($2 median ask), excluded at launch by Neon | QTD — maker-study quotes (of 7 NBA quotes); taker-mapped | CHK — 73 markets | Take · Make (Novig) | Kalshi depth too thin to matter; nothing blocks Novig |
| Assists | CANDIDATE (BetMGM unders, Bonferroni-grade; overs dead) | PRC — KXNBAAST in our series mapping, never probed | CHK — priced-at (n=239, +6.21%); executor bans assists as a fair input (Argon D3) | CHK — 66 markets | Take (sportsbook unders) | Forward confirmation of the under family (accruing ~1 day in 3) |
| Threes | ACTIVE (Tier-1; Dec 13) | CHK — KXNBA3PT probed; $1 median ask, excluded at launch | QTD — maker-study quotes; taker-mapped | CHK — 68 markets | Take · Make (Novig) | Nothing on Novig; Kalshi too thin |
| Steals | UNMEASURED — priced daily (distributions exist, blend c = 0.00), never in the 47-market exam, never screened | PRC — KXNBASTL in series mapping | UNV | CHK — 8 markets (thin) | None yet | A first screen — the family has never had one |
| Blocks | UNMEASURED — same shape as steals | PRC — KXNBABLK in series mapping | UNV | CHK — 2 markets (very thin) | None yet | A first screen |
| Turnovers | UNMEASURED — **not priced at all** (absent from the projections pipeline) | UNV | UNV | UNV — no turnovers category in tonight's probe sample | None | Everything: no model, no venue evidence |
| PRA | SCREENED-CLEAN (RES-10 full grid, zero pops) | PRC — KXNBAPRA in series mapping | CHK — combo market types exist on Novig, deliberately unmapped; priced-at in ledger combos | CHK — 42 markets | None (screened) | — |
| PR | SCREENED-CLEAN (RES-09: negative blend weight) | PRC — KXNBAPR in series mapping | CHK — as PRA | CHK — 46 markets | None (screened) | — |
| PA | SCREENED-CLEAN (RES-09: fails registered standard) | UNV — no KXNBAPA in our mapping | CHK — as PRA | CHK — 42 markets | None (screened) | — |
| Rebounds+Assists | NEEDS-BANKING (P1, Dec 1: add to AN banking; never screened) | UNV | CHK — combo types exist, unmapped | CHK — 42 markets; ProphetX lists what our own banking lacks | None yet | Banking (P1), then a first screen |
| Double-Double | SCREENED-CLEAN (repricing test, n=12,818: every variant overpredicts) | CHK — KXNBA2D exists only as combo legs (1,285 leg occurrences); no standalone book | UNV | CHK — 35 standalone markets | RFQ combo (legs only) | No banked DD price series exists to fade — ProphetX is the first place one could be built |
| Triple-Double | SCREENED-CLEAN (same test) | CHK — KXNBA3D combo legs only (99 occurrences) | UNV | CHK — 4 markets | RFQ combo (legs only) | Same as DD |
| First Basket | ACTIVE (DEC-08 banking live; DEC-09 grader built; judged at n=300) | ABS — no first-basket series known | UNV | UNV — no first-basket category in probe | Take (sportsbook) | BNK-09 play-by-play mirror refresh (P6) — settlement currently blocked |
| Period props (1Q/1H, player + team) | UNMEASURED — never banked on the sportsbook side (verified zero); no period model | CHK — ~43,700 period leg occurrences in combo flow (KXNBA1Q/1QSPREAD/1QTOTAL/1H/…); KXNBA1Q excluded from the Window 1 denominator (no panel) | UNV | CHK — period game lines exist on ProphetX (half/quarter categories sampled in NFL/NCAAF; NBA period depth unverified) | RFQ combo (legs) | Sportsbook panel banking (P2, Dec 1) + a period model that does not exist |

## The matrix — NHL

| Family | Evidence grade | Kalshi | Novig | ProphetX | Lane that fits | Missing piece |
|---|---|---|---|---|---|---|
| Shots on Goal | NEAR-EDGE (RES-11 soft layer +5.1% [+0.2, +10.0], Dec 13; tonight's cut: edge holds off-Novig, −9.90% at Novig prices) | **ABS — no series exists** (full catalog scan, AUT-11; only soccer SOG series on the venue) | **QTD — the maker study's home: 336 quotes, 31 fills, all SOG; settled backfill +$4.73 realized, Z_cal +1.26** | UNV — no SOG category in tonight's one-event NHL sample | Make (Novig) · Take (sportsbook, off-Novig prices) | ProphetX daytime re-probe (running); Novig settlement capture (module built Nov 24, verification is the gate) |
| Goalie Saves | **PROVEN EDGE** (trained blend c +0.75, t 7.3; promotion decision Dec 21 at n=400) | PRC — KXNHLSAVE listed but thin (3 markets / 2 events, Nov 16); twin KXNHLSAVES dormant; never depth-probed | QTD — 14 maker-study quotes, 0 fills; taker-mapped (wired Nov 12) | UNV — no saves category sampled | Take (sportsbook, Dec 21) · Make (Novig) | A Kalshi depth probe for KXNHLSAVE — one run answers whether the proven family has a second venue |
| Goals (anytime scorer) | CANDIDATE (RES-10: +13.8% [+5.1, +23.7] @3pp, positive all 3 seasons) | PRC — KXNHLGOAL in series mapping | CHK — market type exists on Novig, unmapped in executor; priced-at in ledger (−0.25% vs +15.04% rest — venue-cut caution) | CHK — 38 anytime-goalscorer markets in one event | Take | Forward confirmation; Novig executor mapping if the lane is wanted there |
| Assists | CANDIDATE (BetMGM unders +17.3% @3pp, Bonferroni survivor; overs dead) | PRC — KXNHLAST in series mapping | CHK — market type exists, unmapped; priced-at in ledger | CHK — 24 markets in one event | Take (unders) | Forward confirmation |
| Points | CANDIDATE (weakest of the three; BetMGM unders, not Bonferroni-grade) | PRC — KXNHLPTS in series mapping | CHK — market type exists, unmapped; priced-at in ledger | UNV — no points category in the NHL sample | Take (unders) | Forward confirmation |
| Blocked Shots | ACTIVE (first-ever screen ran Nov 24, RES-01) | PRC — KXNHLBLK in series mapping | UNV — not in study, not in taker map | UNV | Take (sportsbook screen) | The Nov 24 screen's own read |
| Power-Play Points | NEEDS-BANKING (outcomes banked; prices exist in no pull) | UNV | UNV | UNV | None yet | Price banking (P3, Dec 1) |
| Game markets (ML / spread / total) | KILLED as a sportsbook direction (game-line null, two instruments) | UNV — NHL game series never probed by us (AUT-13 was NBA-only) | UNV — listed by the venue; our book scan not yet run | CHK — one live event only: ML fine (0.96¢), spread/total thin and lopsided, no upcoming games listed at sample hour | Make (ProphetX two-sided, per Neon) | Full-slate probe (the 4-day probe now running covers this) |

## The matrix — NFL

| Family | Evidence grade | Kalshi | Novig | ProphetX | Lane that fits | Missing piece |
|---|---|---|---|---|---|---|
| Receiving Yards | ACTIVE (NFL-02 holdout judged Nov 24) | PRC — KXNFLRECYDS in series mapping, never depth-checked | QTD — maker-study quotes; taker-mapped | CHK — 77 markets | Take · Make (Novig) | Kalshi depth check |
| Rushing Yards | ACTIVE (same holdout) | PRC — KXNFLRSHYDS in mapping | QTD — maker-study quotes; taker-mapped | CHK — 36 markets | Take · Make (Novig) | Kalshi depth check |
| Carries (rush attempts) | ACTIVE (RES-01 screen Nov 24, incl. NFL-08 arm) | UNV — no attempts series in our mapping | CHK — priced; not in taker map (map carries rush_yds, not attempts) | CHK — 24 markets | Take | Kalshi series verification |
| Receptions | Priced; inside the NFL-02 program, no standalone RES-15 disposition (UNMEASURED standalone) | PRC — KXNFLREC in mapping | QTD — maker-study quotes; taker-mapped | CHK — 79 markets | Take · Make (Novig) | A standalone disposition |
| Passing Yards | KILLED (capability mask clamps passing overs to consensus-only by design; panels void) | PRC — KXNFLPASSYDS in mapping | CHK — taker-mapped (one of the 5 NFL stats) despite the family kill | CHK — inside Pass Props (52 markets) | None | — (killed on design, not data) |
| Passing TDs | Priced (pipeline); no RES-15 row (UNMEASURED standalone) | PRC — KXNFLPASSTDS in mapping | CHK — taker-mapped (5th NFL stat) | CHK — Passing TDs category sampled (NCAAF 10; NFL inside Pass Props) | None yet | A disposition |
| Pass Completions | KILLED (mask clamp family) | UNV | UNV — not in taker map | UNV — inside Pass Props aggregate | None | — |
| Pass Attempts | KILLED (mask clamp family) | PRC — KXNFLPASSATT in mapping | UNV — not in taker map | CHK — 12 markets | None | — |
| Interceptions | KILLED (mask clamp family) | PRC — KXNFLPASSINT in mapping | UNV | CHK — Defensive INT, 38 markets | None | — |
| Anytime TD | KILLED as a sportsbook program (only mode was the RES-08-killed consensus-outlier form); priced by the pipeline's anytime family | CHK — KXNFLTD/KXNFLANYTD legs are live taker combo flow | UNV — not in taker map | CHK — TD Scorers 228 markets; deepest ProphetX prop books (thousands of units within 3¢ at ~2¢ spreads) | RFQ combo (Kalshi legs) · Make (ProphetX, if a pricing route is chosen) | A surviving pricing program — the family has prices and books but no live model claim |
| First TD | ACTIVE (DEC-09 accrual; interim n=150 read unreachable until ~Sep 2027 at current accrual) | UNV | UNV | CHK — 161 First TD markets (+225 Last TD) | Take (accrual) | Time — accrual rate is the blocker |
| Kicking Points | NEEDS-BANKING (prices bank in AN; panel void historically; first screen Feb 1, 2027 — P7) | UNV — and named absent as a *leader future* (see Futures) | UNV | CHK — 10 markets | None yet | Accrual + first screen (P7) |
| Game markets (ML / spread / total + 33-rung ladders) | KILLED as a sportsbook direction (game-line null) | UNV — game series exist and carry RFQ legs, but **never probed** (AUT-13 was NBA-only) | UNV — listed; book scan not run | **CHK — tonight's strongest surface: spreads 100% two-sided, main-rung spreads 0.4–1.6¢, off-main depth 8,000–11,700 units within 3¢** | Make (ProphetX lead per Neon; Kalshi on ≥1.5¢ dislocation only) | Kalshi NFL probe (Neon requires a 2-slate AUT-13-style probe before quoting); ProphetX fee verification |

## The matrix — MLB (off-season; ledger-era families)

| Family | Evidence grade | Kalshi | Novig | ProphetX | Lane that fits | Missing piece |
|---|---|---|---|---|---|---|
| Pitcher Strikeouts | NEEDS-BANKING (prices banked 2024+; no walk-forward prediction bank — P8, Feb 1, 2027) | UNV | CHK — Novig-priced MLB picks were fine-to-good in the ledger (+11.05%, n=564, all MLB families pooled) | UNV (off-season, not sampled) | Take (2027) | Prediction bank (P8) |
| Pitcher Outs | ACTIVE (RES-01 screen Nov 24 is the deciding read) | UNV | CHK — as above | UNV | Take | The Nov 24 screen read |
| Home Runs | NEEDS-BANKING (P8) | UNV | CHK — as above | UNV | Take (2027) | Prediction bank (P8) |
| Total Bases | NEEDS-BANKING (P8; RES-09 settled 184, zero out-of-sample) | UNV | CHK — as above | UNV | Take (2027) | Prediction bank (P8) |
| Hits | NEEDS-BANKING (P8; RES-09 settled 229, OOS 0) | UNV | CHK — as above | UNV | Take (2027) | Prediction bank (P8) |
| Stolen Bases | NEEDS-BANKING (P8) | UNV | CHK — as above | UNV | Take (2027) | Prediction bank (P8) |
| Earned Runs | KILLED (ungradeable: no outcome source in our banks) | UNV | UNV | UNV | None | An external outcome source, if ever revived |
| NRFI / F5 / Full Game | KILLED (game-line null) | CHK — KXMLBRFI exists as combo legs (283 occurrences) | UNV | UNV | RFQ combo (legs only) | — |

## The matrix — Soccer

| Family | Evidence grade | Kalshi | Novig | ProphetX | Lane that fits | Missing piece |
|---|---|---|---|---|---|---|
| Totals (EPL/UCL) | SCREENED-CLEAN (SOC-04: model beat Dixon-Coles, blend weight vs Pinnacle close ≈ 0) | UNV | UNV | UNV — soccer not in tonight's probe | None | — |
| 1X2 | SCREENED-CLEAN (SOC-04 log-loss tie) | UNV | UNV | UNV | None | — |
| BTTS / Double Chance / Asian Handicap / Team Totals | KILLED (never screened; only assigned mode killed by RES-08; DC/AH inherit the 1X2 null) | UNV | UNV | UNV | None | — |
| Shots | NEEDS-BANKING (prices banked nowhere — verified; outcomes banked via understat) | UNV — Kalshi's only SOG series are World Cup (KXWCSOG/KXWCTEAMSOG) | UNV | UNV | None yet | Price banking trial (P4, Dec 1) |
| Shots on Target | NEEDS-BANKING (P4; outcome source itself unconfirmed) | UNV — as above | UNV | UNV | None yet | P4 trial + an outcome source |
| Anytime Goal | NEEDS-BANKING (P4; outcomes certain, sportsbook price panel missing) | CHK — KXEPLGOAL (733) and KXUCLGOAL (1,235) legs trade inside combos | UNV | UNV | RFQ combo (legs) | Sportsbook price panel (P4) |

## The matrix — Game markets & college (cross-sport rows)

| Family | Evidence grade | Kalshi | Novig | ProphetX | Lane that fits | Missing piece |
|---|---|---|---|---|---|---|
| NBA game markets (ML/spread/total + alt ladders) | KILLED as sportsbook direction (null); the maker question is separate and open | CHK — AUT-13: KXNBAGAME $3,512 median ask at 1¢ spreads; KXNBASPREAD $34, KXNBATOTAL $28 | UNV — listed; 3-day book scan prescribed by Neon, not yet run | CHK — full ~33-rung ladders, two-sided pre-game (totals 100%, spreads 87%) | Make (Kalshi dislocation-only; ProphetX two-sided) | Kalshi LIP/fee check; Novig book scan; ProphetX fee verification |
| NCAAF/NCAAB game markets | No model program (UNMEASURED); KXNCAAFGAME excluded from Window 1 denominator by ratified rule | CHK — game series carry RFQ combo legs; books never probed by us | UNV | CHK — tonight: NCAAF spreads ~99% two-sided; NCAAB totals median touch 213 units | RFQ combo · Make (ProphetX) | A decision on whether college game lines get a maker-only (consensus-anchored) lane — no prop model is needed for that question |

## The matrix — Futures (BNK-14: Kalshi banked daily since Nov 19, 195 series / 7,189 markets at first capture)

| Family | Evidence grade | Kalshi | Novig | ProphetX | Lane that fits | Missing piece |
|---|---|---|---|---|---|---|
| Team outrights — champion / conference / division / make-playoffs / win-total ladders (NBA, NFL, NHL, MLB, NCAAB; NCAAF partial) | UNMEASURED — prices banked, **no P_sim exists** (NullFuturesFairProvider stands in its place per RUL-20261119) | CHK — full fields, 1¢ median spreads on headline boards (KXSB vol 254.6M contracts); banked daily | UNV — named as a source in the sleeve spec (RUL-20261117 Module 8), never banked | UNV | Take (futures sleeve, if priced) | **P_sim itself** — first real version is the NFL remaining-season Monte Carlo, gated on 5-season walk-forward ECE ≤ 0.020 |
| Player awards (MVP/DPOY/ROY/… per league, Heisman) | UNMEASURED — same P_sim gap | CHK — every BP award family listed; two-sided only on contenders (6–15 of 18–86 candidates) | UNV | UNV | Take (sleeve) | P_sim |
| Stat-leader futures | UNMEASURED — same gap; note Kalshi's NBA leaders are per-game averages, a different contract from books' season totals | CHK — NBA 693 markets across leader series; NFL/MLB/WNBA leader series listed (MLB broader than BP: 15 categories) | UNV | UNV | Take (sleeve) | P_sim + the averages-vs-totals definition split kept separate in the bank |
| Named Kalshi absences | — | **ABS — NCAAF national champion and conference winner (no series exists); the Wooden Award (Kalshi lists the Naismith instead); NFL most-receptions / most-tackles / most-kicking-points leaders** | UNV | UNV | — | BettingPros is the only route for those boards, if ever wanted |

## Counts

Per-venue cell classifications across the 56 matrix rows (machine-counted from the tables above):

- **Kalshi:** QTD 0 · CHK 14 · PRC 17 · AVL 0 · ABS 3 · UNV 22
- **Novig:** QTD 7 · CHK 18 · PRC 0 · AVL 0 · ABS 0 · UNV 31
- **ProphetX:** QTD 0 · CHK 30 · PRC 0 · AVL 0 · ABS 0 · UNV 26

Reading of the counts: ProphetX went from 0 checked cells to 30 in one evening probe — it is now the most *observed* venue per family, with the thinnest depth per book. Novig is the only venue with quotes (7 QTD cells, all from the one maker study — and fills in only one of them, NHL SOG) and the least observed beyond the feed ledger (31 UNV — mostly "does it list / how deep is the book," answerable by the prescribed book scan). Kalshi's profile is the inverse of ProphetX's: deep where checked, but 17 priced families have never had a single book read.

Evidence grades across the 47 RES-15 markets (memo's own counts): ACTIVE 12 · CANDIDATE 4 · SCREENED-CLEAN 7 · NEEDS-BANKING 11 · KILLED 13 — plus, outside the 47: 1 proven edge and 1 near-edge inside the ACTIVE set (saves, SOG), and 4 priced families the exam never covered (NBA steals, NBA blocks, NFL receptions standalone, NFL passing TDs standalone) and 1 family nobody prices (NBA turnovers).

## The five wide-open opportunities

Available + priced (or consensus-anchorable) + unblocked or one small step away, in order:

1. **ProphetX game-line ladders (NFL/NCAAF/NBA).** Checked tonight, two-sided, deep off-main (8,000–11,700 units within 3¢ on NFL off-main rungs at 1.6–2.9¢ spreads). Making needs the consensus anchor, not a prop model — the anchor exists. One step: direct fee verification (the 2%-of-net-gains figure is still secondhand) + the running 4-day probe's readout. Neon's ruling already assigns ProphetX the two-sided game-line lead.
2. **Kalshi NBA Points (KXNBAPTS).** A Tier-1 ACTIVE family, probed ($23 median ask, 2¢ median spread — the only Kalshi prop with both depth and a fee-clearing spread), named in Neon's Kalshi shadow ladder (1.5¢/2.5¢/3.5¢/5¢ rungs, post-Dec 2). One step: the fee-rounding and LIP desk checks.
3. **Novig offset-ladder breadth (NBA points/rebounds/threes + NFL's five mapped stats at 1–3¢ offsets).** The study proved clean fills at 3–6¢ discounts in a narrow slice; the ladder pre-registration (drafted Nov 24) widens both the offsets and the families, and the executor maps for NBA reb/3pt and the NFL five already exist. One step: settlement-capture verification, then the Nov 29 start.
4. **ProphetX's NBA prop catalog — including the families nobody else lists for us (RA, DD/TD, steals, blocks).** All priced by our distributions (RA/DD screened or unbanked only for lack of a price series — ProphetX *is* a price series, with books). As a making surface it needs no new banking program; as a taking surface it needs a screen first. One step: the probe readout already in motion + a screen design for the never-screened pair (steals/blocks).
5. **Kalshi NHL Saves (KXNHLSAVE).** Our one proven-edge family has a listed series on a second venue that has simply never been looked at (3 markets / 2 events on Nov 16 — thin then, unmeasured since). One step: a single AUT-13-style depth probe on the series. If it is dormant, that is a cheap, final answer; if it has books, the proven family gains a maker venue.

*The largest available-but-unpriced chunk, deliberately not in the five because its missing piece is a build, not a step:* **Kalshi futures** — 195 series banked daily, full fields, 1¢ headline spreads, and no P_sim to price any of it. The gate is known (NFL Monte Carlo, 5-season walk-forward ECE ≤ 0.020). It is the only row on the board where the venue, the data, and the banking are all done and only the model is missing.

## Sources

1. Pricing surface: `ev/daily_projections.py` PROJECT_STATS (worktree `~/workspace/mlb-betting-aut10`) — NFL 10 stats, NHL 7, NBA 10 priced; NBA steals/blocks carry distributions with blend c = 0.00; turnovers absent.
2. Research evidence: `~/workspace/beezy/market-breadth-examination-2026-11-18.md` (RES-15, all 47 dispositions and proposals P1–P8) + standing scoreboard (saves proven, Dec 21; SOG near-edge, Dec 13).
3. Kalshi singles: `~/workspace/beezy/aut-11-kalshi-prop-mapping-2026-11-16.md` (KXNBAPTS/REB/3PT live slates; KXNHLSAVE thin; NHL SOG absent on full catalog scan) + AUT-13 probe results in `~/workspace/beezy/maker-diagnosis-2026-11-24.md` §2/§6 + series mapping in `ev/kalshi_props.py` / `ev/kalshi_rfq_props.py`.
4. Kalshi combos/futures: RES-15 fresh-work C (period legs ~43,700; KXNBA2D 1,285 / KXNBA3D 99; KXEPLGOAL 733 / KXUCLGOAL 1,235; KXMLBRFI 283) + `~/workspace/beezy/kalshi-futures-inventory-2026-11-19.md` (195-series catalog, named absences) + BNK-14 live daily banking (first capture Nov 19: 195 series, 7,189 markets).
5. Novig: NOV-03 study bank via `~/workspace/beezy/maker-diagnosis-2026-11-24.md` §1 (quoted families: NHL SOG/saves, NFL rec/rush/receptions, NBA 3pt/reb) + executor maps in `ev/novig/map.py` (NFL 5 stats; NHL sog/saves; NBA reb/3pt; other market types present but unmapped) + priced-at evidence in `~/workspace/beezy/novig-picks-record-2026-11-24.md`.
6. ProphetX: `~/workspace/beezy/prophetx-first-light-2026-11-24.md` + `~/workspace/beezy/prophetx-probe-2026-11-24/` (`books.jsonl`, `markets_<league>.jsonl`, `analysis.json`) — category counts quoted in the matrix are market counts from tonight's sample (one evening, ~9:26–9:30 PM CT; NHL = one live event, so every NHL ProphetX cell carries that caveat).
7. Governance: `~/workspace/beezy/argon-rulings/RUL-20261124-maker-lane-verbatim.md` (lane roles, ladder design, Dec 4 gate) — the map's "lane that fits" column follows it where it speaks.
