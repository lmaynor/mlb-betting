# Novig Singles Price Study — Verdicts & Early Kill-Gate Readout (Nov 28, 2026)

**Status:** Census, Settlement/Conversion Audit, first Synchronized-Edge snapshot, and the Forward Capture / Paper-Quoting pipeline are **COMPLETE and RUNNING** (read-only public API, paper only, zero orders). **PRELIMINARY per Neon N4:** Dec 2 is census + early kill checks only. Nothing is final until (a) the 14-day NBA Rebounds `STACK+E` sportsbook shadow passes AND (b) paper quoting reaches >= 10 slates or >= 100 simulated fills. Forward capture runs through Dec 2, 2026 (hard stop 2026-12-03T08:00:00Z), alongside the Kalshi capture.

**Companion study:** Kalshi singles (`~/workspace/beezy/kalshi-singles-study-verdicts.md`). Same method, same Neon amendments N1–N6. Units match the Kalshi memo: "c" = percent of contract value (a Novig contract pays 1 cent at full value).

---

## 1. Plain-Language Executive Answer

1. **How does Novig price singles? The opposite of Kalshi.** Kalshi's books are tight (2c median) and sit on the sportsbook close, so there is nothing to take and almost no room to make. Novig's prop books are **wide and stale**: where a Novig NBA prop book is two-sided at all, the median spread is 15–43c (rebounds 23.25c), and the mid sits 1.5–13c away from the concurrent sharp consensus. Novig does not track the close on props; it barely tracks the present. NFL books are the exception: real, two-sided (73–100%), and much tighter (median spreads 2–14.5c) even 17 hours before kickoff.
2. **Can taking earn on Novig singles? No on NBA, not yet answerable on NFL.** Novig charges **no pregame taker fee at all** (every in-scope market is `WHEN_LIVE`: the fee applies only in-game), which removes the 1.75c Kalshi taker tax. It does not save NBA taking: the ask is simply too far from fair (best-side take EV vs the sharp consensus averaged **−9.81c on rebounds, 0% of matched markets at +0.5c or better**). On NFL, Novig's far-out books sit off the consensus often enough that 15–57% of matched markets showed a +0.5c-or-better best side at the census instant (passing TDs +1.84c mean) — but all nine NFL prop models failed upstream and the served NFL board is currently unavailable, so there is no fair-value engine of ours to harvest that with. That is a venue fact to re-test on game day (the capture is running), not a route.
3. **Can passive making earn? The Kalshi capacity kill does NOT apply here; adverse selection is the open question.** On Kalshi, only ~2–5% of rebounds books were ever wide enough (>= 5c) to quote. On Novig, **71–100% of two-sided books are >= 5c wide** and depth at the touch is deep (median ~13k–25k contracts on NBA props). The constraint flips: two-sided share is low on NBA props (rebounds 44.4%, pra 23.8%, blocks 3.2%) and the wide touch is often a fishing quote far from fair, so a 1c-inside quote can be stepped over by fair itself. First live evidence (one late NHL game, Nov 28): Book A edge-only posted 147 quotes with **0 fills**; Book B two-sided bled on its first fills (saves −3.89c, SOG −1.30c mean close markout on pessimistic fills). One game proves nothing; it rhymes with Kalshi's Book B failure and is exactly what the Dec 2 sample is for.
4. **Sole provisional candidate: NBA rebounds, Book A edge-only** — the same family as on Kalshi, but for the opposite reason: here the room exists (wide books, deep touch, 0c maker fee, $0 pregame taker fee, FMV voids), and the upstream `STACK+E` model is the program's one clean pass. It stays provisional until the Dec 2 capture sample and the Dec 12 shadow read.

---

## 2. Fees, Settlement Rules & Conversion Audit (N3)

Full audit: `outputs/settlement_audit.json`. Sources: the live catalog's own fields (23,155 open markets checked Nov 28) and Novig's published docs (Event lifecycle, Trading fees, Participation Protection).

### 2.1 Fees (verified from the API `fee` object on every in-scope market)
| Fact | Value |
|---|---|
| Maker fee | **0c, always** ("A maker never pays") |
| Taker fee formula | coefficient × P × (1−P) × N × 1¢; coefficient **0.06** on every in-scope market (= **1.5c** per contract at P=0.50 in this memo's units) |
| When charged | `WHEN_LIVE` on **all 7,649 in-scope markets**: **$0 pregame**, charged only while the event is `OPEN_INGAME` |
| Maker credit | 0.25 × the taker fee on the same fill — but pregame no fee is collected, so **pregame maker credit is $0**; credits exist only on in-game fills |
| Dec 1, 2026 change | A 0.03 pregame taker coefficient starts Dec 1 for **game lines only**; player props are unaffected per the docs, and the per-market `fee` object (banked every capture cycle) governs if that changes |
| Resting-order lifetime | **Every GOLIVE voids every resting order** on the event's markets: pregame quotes cannot leak into the live window |

The `ALWAYS` / 0.5-credit fee tuple exists only on futures and awards markets (1,312 of 23,155), none in scope.

### 2.2 DNP / void settlement
- The catalog `voids` field is **`FMV` on 100% of open markets** (all leagues, no exceptions). A voided market — including a player who never plays — settles at a venue-set **fair market price** (each outcome's status becomes a bare decimal price; the two prices sum to 1.000; contracts pay price × full value). This is the same fair-price structure as Kalshi's scalar DNP settlement, **not** a $0 loss.
- The dangerous case is shared with Kalshi: a player who plays briefly and exits grades on actuals (can pay 0). The paper quoter excludes Out/Doubtful/Questionable players (145 excluded on Nov 28) — player-level only, because Novig markets carry no team code, so the Kalshi study's teammate-of-Q/D-team exclusion cannot be applied here (stated limitation).
- **Protected twins** (`*_PROTECTED`, census-only): if the player records no playing time (NBA) / no snap (NFL) after halftime, the market resolves at its pregame FMV (set at tip/kickoff, or when ruled out if earlier); if he already reached the line, the Over wins. No live trading on protected markets.
- **Empirical DNP check is blocked on the public API** (stated, not hidden): `/v3/public/catalog` serves only OPEN markets — `status=SETTLED` queries return the open catalog unchanged — and settled grades sit behind the signed catalog's history endpoints, which this credential-free study does not use. The audit rests on the API `voids` field + Novig's published rules, per the brief's N3 fallback.

### 2.3 Strike conversion
Novig lists a **ladder of .5 strikes per player** (census median 5 strikes per rebounds player), so the sportsbook main line is normally itself a listed strike and Kalshi's integer-threshold conversion problem mostly disappears. Exact-strike share of sharp-matched markets inside the ±2.1-line grading window (the window includes the alt rungs around the main line by construction): rebounds 44.7%, points 35.2%, assists 28.8%, threes 52.4%, pra 67.6%, pa 78.9%, pr 55.9%, ra 90.0%, saves 66.7%, SOG 29.3%, NFL families 22.5–95.2%. Off-strike repricing uses the Kalshi audit's calibrated parameters where they exist (rebounds r=16.0, assists r=25.0, threes r=12.0, blocks r=10.0, steals Poisson; points/pra Normal, flagged) and the repo default NegBin r=8.0, flagged uncalibrated, for pa/pr/ra, NHL and NFL families. Points/pra keep the Kalshi warning: off-strike grades for those two stay suspect and the quoter reports exact-strike separately in the ledger.

---

## 3. Census & First Synchronized-Edge Read by System

Census Nov 28, ~8:13 PM CT (`outputs/census_2026-11-28.json`). "Take EV" = best-side executable EV vs the sharp consensus (ex-Novig, ProphetX-preferred) repriced to the Novig strike, at the census instant, fee as charged pregame ($0). Kalshi column is the Nov 28 Kalshi census for direct comparison.

| System | Novig mkts / ev / 2-sided% / med spread / >=5c share | Kalshi (mkts / 2s% / med spr) | Take EV mean (best side) / % mkts >= +0.5c | Verdict |
|---|---|---|---|---|
| **`nba/props/rebounds`** | **405 / 8 / 44.4% / 23.25c / 95.0%** | 273 / 91.6% / 2.0c | **−9.81c / 0.0%** (n=47 matched) | **PROVISIONAL CANDIDATE (Book A edge-only)** — upstream PASS; capacity ample; verdict waits on Dec 2 capture + Dec 12 shadow |
| `nba/props/points` | 482 / 7 / 58.7% / 14.5c / 84.8% | 251 / 92.4% / 2.0c | −4.96c / 8.6% (n=105) | **DEAD** (upstream FAIL; the 8.6% is fishing asks, not a route) |
| `nba/props/assists` | 287 / 8 / 52.6% / 16.0c / 90.7% | 221 / 88.2% / 2.0c | −6.41c / 1.9% (n=52) | **DEAD** (upstream FAIL) |
| `nba/props/threes` | 373 / 7 / 29.8% / 18.5c / 88.3% | 294 / 86.1% / 2.0c | −9.91c / 0.0% (n=21) | **DEAD** (upstream FAIL) |
| `nba/props/blocks` | 31 / 6 / 3.2% / 59.1c / 100% | 43 / 97.7% / 7.0c | −5.33c / 0.0% (n=1) | **DEAD** (upstream FAIL; barely exists on Novig) |
| `nba/props/steals` | 51 / 6 / 2.0% / 13.5c / 100% | 102 / 97.1% / 8.0c | −3.26c / 0.0% (n=1) | **DEAD** (upstream FAIL; barely exists) |
| `nba/props/pra` | 361 / 8 / 23.8% / 43.2c / 100% | 193 / 94.8% / 4.0c | −9.03c / 5.4% (n=37) | **DEAD** (upstream FAIL) |
| `nba/props/pa` | 221 / 7 / 10.9% / 26.25c / 100% | 0 (no market) | −9.48c / 0.0% (n=19) | **DEAD** (upstream FAIL) |
| `nba/props/pr` | 332 / 8 / 13.3% / 38.0c / 100% | 0 (no market) | −9.95c / 5.9% (n=34) | **DEAD** (upstream FAIL) |
| `nba/props/ra` | 105 / 8 / 9.5% / 27.0c / 100% | 0 (no market) | −7.08c / 0.0% (n=10) | **DEAD** (upstream FAIL) |
| `nhl/props/saves` | 51 / 11 / 9.8% / 14.5c / 80.0% | 26 / 92.3% / 3.0c | +1.89c / 66.7% (n=3 — one evening, meaningless alone) | **NEEDS MORE DATA** — capture through Dec 2; starter-news adverse selection is the known risk |
| `nhl/props/sog` (maker evidence only; taker cell refused Nov 24) | 855 / 14 / 6.9% / 11.0c / 71.2% | no series | −3.02c / 19.0% fee-free, 6.9% stress (n=58) | **NEEDS MORE DATA, leaning dead** — first Book B fills −1.30c; two-sided share only 6.9% |
| `nfl/props/pass_yds` | 414 / 11 / 86.5% / 14.5c / 83.0% | liquid, 2–3c | −7.08c / 2.5% (n=80) | **NEEDS MORE DATA (venue)** / dead as a system (upstream FAIL, served board unavailable) |
| `nfl/props/pass_cmp` | 47 / 11 / 95.7% / 6.5c / 53.3% | liquid | −1.69c / 22.0% (n=41) | same |
| `nfl/props/pass_att` | 55 / 11 / 100% / 8.0c / 61.8% | liquid | −2.47c / 15.6% (n=45) | same |
| `nfl/props/pass_tds` | 85 / 11 / 76.5% / 2.5c / 16.9% | liquid | **+1.84c / 56.7%** (n=60) | same — the one positive take read anywhere tonight; uncalibrated conversion + 17h-out books; game-day capture is the test |
| `nfl/props/pass_int` | 24 / 11 / 95.8% / 2.0c / 13.0% | liquid | −0.33c / 9.5% (n=21) | same |
| `nfl/props/rec_yds` | 1,779 / 11 / 86.1% / 6.0c / 68.1% | liquid | −1.62c / 26.3% (n=426) | same |
| `nfl/props/receptions` | 816 / 11 / 73.4% / 5.0c / 53.1% | liquid | −0.76c / 23.9% (n=440) | same |
| `nfl/props/rush_yds` | 800 / 11 / 86.4% / 6.0c / 68.0% | liquid | −1.82c / 27.0% (n=211) | same |
| `nfl/props/rush_att` | 75 / 11 / 98.7% / 3.75c / 45.9% | liquid | −1.09c / 28.1% (n=64) | same |
| Protected twins (census only) | NBA 2,680 mkts, **0.0% two-sided**; NFL 4,345 mkts, 47.1% two-sided, 47.45c median spread | thin, 6–15c | n/a | **DEAD / not a route** — NBA protected books are listed but unquoted tonight (docs call protected NBA "coming soon"/QA-first); NFL protected spreads are punitive |
| MOD-02 served blend | covers 5 NBA families (weights 0.03–0.14) | DEAD on Kalshi | bounded above by the census take read, which is negative on every NBA family | **DEAD for Novig taking** (the blend hugs the open; the sharper consensus itself cannot clear Novig's asks). Maker books use sharp fair, not the blend |

Depth at touch (census, two-sided markets): median best-bid size ~13k–25k contracts on NBA props (rebounds 13,190 Over / 17,221 Under), ~20k–126k on NFL props; depth within 3c of the touch is the same order (rebounds median 18,411 contracts sampled). Depth is not the constraint anywhere in scope.

---

## 4. Neon Kill-Gate Scorecard (N5) — Preliminary, Nov 28

| Gate | Threshold | Novig status tonight |
|---|---|---|
| 1. Mean paper markout | < +0.5c kill, < +1.5c presumptive kill | **Book B in the kill zone on first fills, n too small to score:** saves −3.89c (6 pessimistic fills), SOG −1.30c (25 pessimistic fills), all from ONE late NHL game. Book A: 147 quotes, **0 fills** — untested, not passed. Scores at the Dec 2 sample. |
| 2. BBO lead/lag vs sharps | Venue tracking/leading the close kills the open-to-close edge | **Different failure shape than Kalshi:** Novig prop books do not track anything — they are wide and stale (mid −1.5c to −13.4c vs concurrent fair on NBA). The edge is not arbitraged away; for taking it is eaten by the spread itself. NFL mids sit −0.7c to −2.0c vs fair. Close-relative grading accrues in the capture (markout at close) through Dec 2. |
| 3. Conversion + DNP eating the edge | > ~1.5c of the net edge budget | **Mitigated:** FMV voids on 100% of markets (never-plays settles at fair); .5-line ladder makes the main line an exact strike most of the time; calibrated conversion carried from the Kalshi audit; Q/D players excluded. Residual: the brief-play-and-exit case, and uncalibrated conversion on NFL/NHL/pa-pr-ra off-strike rungs. |
| 4. Executable capacity | Too small to matter | **PASSES where Kalshi failed:** >= 5c share is 71–100% of two-sided books (vs 1.5–4.8% on Kalshi rebounds) with five-figure touch depth. The binding constraint is NBA two-sided share (2–59%) and fill quality, not width or size. |
| 5. Upstream 14-day shadow | Shadow failure kills the branch | **PENDING** — Rebounds shadow day 1 is tonight (Nov 28); reads Dec 12. |

### Forward capture & paper quoting status (N6)
- Code in `~/workspace/beezy/novig-singles-study/scripts/` (`common.py`, `run_census.py`, `audit_settlement.py`, `forward_capture.py`, `paper_quoter.py`, `run_forward_daemon.sh`); outputs in `outputs/`; capture data in `data/forward_capture/`.
- The daemon is **running detached** (flock-guarded, hard stop 2026-12-03T08:00:00Z), polling REST at **120.0s** — Novig's streaming API is signed-websocket (keys required), so polling is the credential-free route; the interval is stamped on every snapshot and grade.
- First evening (Nov 28, from ~8:17 PM CT): 330 book snapshots and 859 trade prints banked, all from one late NHL game (66 markets; the NBA slate had already tipped and Sunday's NFL games enter the window Sunday morning). NBA rebounds coverage starts with the Nov 29 slate.
- Paper quoter verified end-to-end on that sample: Book A 147 quotes / 0 fills; Book B 294 quotes, 1 trade-through fill, 31 pessimistic fills, close markouts negative (Section 4, gate 1). `outputs/paper_quoting_summary.json` + `outputs/paper_quotes_ledger.parquet` regenerate on every quoter run.

---

## 5. What Decides This (No Live Enablement)
1. **Through Dec 2:** capture runs untouched. Re-run `scripts/paper_quoter.py` after each slate. The questions, in order: (a) does Book A on rebounds fill at all, and at what close markout; (b) does Book B's bleed hold across slates or was it one game; (c) on Sunday, do Novig's NFL books still sit off-consensus inside T-4h..T-15m, or do they tighten into the close like Kalshi's.
2. **Dec 2 checkpoint (N4):** score the kill gates on the accumulated sample. If Book A rebounds fails markout (< +1.5c) or stays near-zero fills across the five slates, the Novig singles branch joins Kalshi's as a one-candidate-or-dead venue read and effort concentrates on the sportsbook shadow.
3. **Dec 12 gate (N4):** no live pilot proposal until the Rebounds shadow passes AND paper quoting reaches >= 10 slates or >= 100 simulated fills. Production trading stays refused in the client regardless; the corrupt live key ID is untouched and this study never needed it.
