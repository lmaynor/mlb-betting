# RFQ analysis audit: are the "laying loses" conclusions sound? (Nov 10, 2026)

Luc's challenge: "This seems like flawed analysis because the house always wins." Audit of the two pillars under the negative RFQ verdicts, run on the rebuilt persistent inputs (`~/workspace/argon-evidence/`: 208,272-combo corpus, composite snapshot store) and the repo replay machinery (`ev/kalshi_rfq_replay.py`). All numbers below are from audit runs on Nov 10, 2026, unless labeled as the original study's.

## Verdicts

| Pillar | Verdict | One-line reason |
|---|---|---|
| **P1 — marginal bias** ("consensus fairs run low, +6.8pp/leg, +9–13 pts in the 0.35–0.80 band") | **BROKEN as stated; survives only as a property of the RFQ flow, not of the consensus** | The same consensus priced on ALL settled prop markets is calibrated-to-high (−2.95pp overall, −0.30pp at ≥4 books). The low bias exists only inside traded combos (+3 to +5.5pp). That is requester selection, not a construction defect. |
| **P2 — would-fill simulation** (−21.5c all-sport) | **SURVIVES — and the original construction was flattering** | Every conservative variant grades worse (−29 to −36c). Decomposed by trade tape: genuine RFQ-window fills grade **−40.6c**; the last-print rule added ~65 phantom fills grading ~0c that diluted the pooled figure. |

**Reconciliation with Luc's prior (both are true, about different seats):** laying at *resting* traded prices wins — reproduced again here: fully priced lay-at-market **+9.0c/contract, day-cluster 95% CI [+0.1, +16.4]** (Nov 2: +10.9c; same-game +12.5c; same-player +5.92c). The **RFQ responder seat** loses: you quote a 3.5–6c improvement over that resting price and get crossed only when the improvement is wrong. The house wins by posting the price and letting retail cross it; an RFQ responder inverts the seat, and the measured cost of the inversion is roughly 50c/contract on the fills that actually happen in the RFQ window (−40.6c at our bid vs +9.0c at the resting price, on their respective populations).

---

## Test 1 — selection vs global miscalibration (decides P1)

Same consensus builder, same window (Oct 16 – Nov 1, 2026), two populations:

| Population | n (unique legs) | Overall bias (realized − fair) | Band 0.35–0.80 | ≥4 books |
|---|---|---|---|---|
| **A: every settled prop market** in the covered series universe, priced pre-commence (commence − 120s, snapshot ≤ 40 min old) | 5,919 | **−2.95pp** | **−4.66pp** | **−0.30pp** |
| **B: legs inside traded combos**, priced at combo creation (leg records, 120-min window, per-ticker median) | 13,623 | **+3.18pp** | **+5.47pp** | +1.92pp (band +3.18pp) |
| B rebuilt at the replay's own 40-min window (independent rebuild) | 9,767 | +2.77pp | +5.10pp | band +4.82pp |

By sport (band): A — NBA −3.91pp, NFL −5.52pp, NHL −1.34pp. B — NBA +6.0 to +7.0pp (two builds; +11.4pp per-occurrence under the raw-index store), NFL +2.5 to +3.2pp, NHL +10.4 to +11.2pp (small n). Game legs are calibrated in B too (−1.3 to −2.5pp).

**Reading:** the consensus is not miscalibrated low in general — on the full market universe it runs slightly *high*, and at ≥4 books it is essentially exact. Legs that retail actually bundles into combos realize 6–10pp above what the same consensus says about the full universe. The bias is in the flow (which legs get requested, and when), not in the builder. Two confounds, both bounded: (i) A is priced at commence − 120s vs B at combo-creation — but B's bias is unchanged when B is rebuilt at a strict 40-min snapshot window, so snapshot age does not manufacture B's number; (ii) A/B composition differs by rung (A includes deep alternate rungs: NFL rec_yds is −11.41pp in A vs +0.94pp in B), which is itself a selection statement.

**Consequence for the quoted magnitudes:** the "+6.8pp corpus-wide" figure is a B-population statistic mislabeled as a consensus property. The NBA-segment "+15 to +27 pts" figure is **not reproducible**: two independent rebuilds put NBA band bias at +6–7pp per-ticker (+11.4pp per-occurrence). Direction (segment > pooled) is consistent; the 15–27 magnitude should be retired.

## Test 2 — would-fill construction sensitivity (decides P2)

Replay rebuilt: 42,537 records, 6,448 quotes, **196 fills** under the original rule (this corpus/pull differs from the original study's 169k-combo frame; original: n=450).

| Variant | n | Grade (c/contract) | Day-cluster 95% CI |
|---|---|---|---|
| V0 original (fill if our NO bid ≥ traded NO at the combo's **last** print) | 196 | **−27.12** | [−41.1, −13.3] |
| V1 bid must clear the last print by +1c / +2c / +3c | 178 / 170 / 164 | −28.98 / −30.72 / −32.60 | all exclude 0 |
| V2 volume ≥ 25 / ≥ 100 / ≥ 500 contracts | 180 / 134 / 59 | −29.61 / −35.72 / −34.78 | all exclude 0 |
| V3a **tape-verified RFQ-window fills** (a print ≥ our bid within 10 min of creation; 107 of them within 60s — median first print 30s after creation, i.e. the RFQ trade itself) | 131 | **−40.58** | [−56.1, −26.5] |
| V3b fills that crossed only on prints > 10 min after creation | 65 | **+0.01** | [−6.0, +13.7] |
| V4 sustained crossing (≥2 prints ≥ bid spanning ≥ 120s in the first hour) | 11 | −60.90 | [−69.1, −33.7] |
| Exact-priced fills only | 70 | −8.22 | [−16.0, +12.0] |
| Bounded fills (≥1 unpriced leg) | 126 | −37.62 | [−54.8, −29.5] |

Queue-share haircuts (25%/50% win share) scale total P&L, not the per-contract mean, unless win probability is adversarially correlated with value — in an RFQ auction it is (you win when your bid is the most wrong), so a real responder's expectation is at or *below* these means, never above.

**How much of −21.5c is assumption-driven?** None in the direction that would rescue it. The last-print rule is genuinely flawed — it manufactures ~50% extra fills (65/196) out of prints a median 4.2 hours after the quote — but those phantom fills grade ~0c, so they *diluted* the pooled estimate. The fills that survive every tightening are the toxic core. If anything, −21.5c **understates** RFQ-moment toxicity by ~19c.

## Test 3 — consensus construction audit

Construction (both builders: `ev/props.py:build_consensus` for the NFL sweep, `ev/kalshi_rfq_props.py:build_sport_prop_index` for the raw ParlayAPI index): per book, proportional two-way de-vig of the over/under pair; consensus = **median across books**. DFS books (sleeper, underdog, prizepicks, dabble, betr, fliff) excluded; **Kalshi excluded** (leave-Kalshi-out verified in code and in payloads). Books present in payloads: fanduel, pinnacle, draftkings, betmgm, caesars, bet365, betrivers, fanatics, parx, bovada, prophetx. One-sided rungs (anytime TD, alternates) get fair = implied × hold factor (learned per book/stat, priors 0.85–0.93).

Timestamp alignment: **clean.** `SnapshotStore.book_at` uses `bisect_right(ts, t) − 1` — a snapshot stamped after the combo is never used; measured snapshot ages at combo times: 0–2400s, median 1206s. Snapshot stamps are object write times / sweep cycle times, i.e. content precedes the stamp.

Variant repricing of population-B legs (per-occurrence, raw-index store; band bias):

| Variant | Band bias | Reading |
|---|---|---|
| Base (as shipped) | +3.61pp | — |
| Drop soft books (bovada, prophetx) | **+4.24pp** | Soft books do **not** drag the median down; removing them makes B bias worse |
| One-sided hold factor forced to 1.0 | +3.17pp | The factor explains ≤ ~0.5pp; the +14.6pp bias on one-sided stats (TD/goals) survives its removal (those legs price via curve/ladder and selection) |
| Pinnacle-only | −3.15pp (n=9,303 occ.) | Sign flips on the subset Pinnacle quotes two-sided — main-line legs; directional only, subset-confounded |

**No hypothesized mechanical channel (de-vig method, soft-book drag, one-sided factor, timestamp leakage) accounts for more than ~0.5pp.** Combined with Test 1's population flip, the construction is exonerated: the B-population bias is flow selection (including, plausibly, selection on intraday staleness — requesters bundling legs whose books have not yet moved), not a builder defect. One residual suspect remains open: strike semantics on exact rungs (B exact-rung band bias +6.79pp vs curve +4.07pp) — worth a dedicated check before any pair-level verdicts are drawn from B.

## What falls, what stands

**Falls:**
- "Fix the 0.35–0.80 marginal bias" as a global program (this morning's convergence headline). There is no global bias to fix: the same fairs are calibrated on the full universe (≥4 books: −0.30pp). A blanket upward correction would overprice the general book and game legs. Any correction must be conditioned on the combo/RFQ context (seat-side), not applied to the fairs.
- The long-parlay study's stated *mechanism* ("bias correction is the binding fix", segment bias +15–27 pts). Its *conclusion* (do not quote that segment from the responder seat) stands on Test 2 grounds — the segment's would-fill toxicity is the same selection phenomenon, worse — but the fix list's item 1 should be reframed as seat-side defenses (edge scaled to uncertainty, bounded caps, disagreement kills), not fair correction.
- Pair-level calibration verdicts drawn from population B alone — including Argon's same-player kill criterion "realized joint exceeds copula price by > 1.5pp" and the +9.2pp calibration fail. NBA threes: −5.64pp in population A vs +9.94pp in B. The rho table is not impeached by B-side calibration; the prong needs a population-A control before it can kill a pair (e.g. NBA pts×threes, whose promotion case now rests on its lay-at-market +5.92c and the A-side control, not on B calibration).

**Stands (strengthened where noted):**
- Lay-at-market segment economics everywhere they were measured (+9.0c fully priced here; same-game +12.5c; same-player +5.92c lay-at-market prong of Argon's Direction 2 test still passes).
- Argon's gate directions: the would-fill-based thresholds survive — the −21.5c baseline they reference is conservative for genuine RFQ-window fills (−40.6c). The max_unpriced_legs cap of 3 is supported independently here (bounded fills −37.6c vs exact −8.2c, CI including 0).
- The profitability gate itself: the evidence now says precisely *why* it stays closed for the RFQ seat and *where* the house edge actually lives — at resting prices, which is a market-making posture the current RFQ design (improvement quoting) does not occupy.

## Method notes and limits

- This rebuild's corpus (208,272 pulled combos, 42,537 replayed records) differs from the original studies' frames (capped API pull windows); fill n=196 vs the original 450, so day-cluster CIs are wide. All Test 2 variants are paired on the same records, so variant *differences* are tighter than the CIs suggest.
- Population A covers settled prop markets in games the banked snapshots cover (5,919 priced of ~28,500 sampled across 21 series; markets in uncovered games are skipped by construction — they are also unpriceable live, so A matches the "banked legs" definition). A is priced at commence − 120s; a fully timing-matched A/B (both at combo-creation time) is not constructible for markets no combo referenced.
- Trade tapes fetched for all 196 fills (public Kalshi trades endpoint); "crossing" = any print with no_price ≥ our simulated bid. RFQ fill mechanics (best-quote-wins) make this an approximation of win probability, addressed via the haircut discussion above.
- Support files: `~/workspace/argon-evidence/audit_popA.json`, `audit_replay_recs.jsonl`, `audit_trade_tapes.json`, `audit_variants.json`, scripts `audit_main.py` / `audit_b40.py` / `audit_variants.py` / `fetch_tapes.py`.
