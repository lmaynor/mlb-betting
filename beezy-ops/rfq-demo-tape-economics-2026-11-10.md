# Kalshi RFQ demo tape economics — 2026-11-10

Question (Luc, Nov 10, 2026): the Kalshi demo/test environment is identical to production, so the demo RFQ outputs should be enough to test the pricer's money-making ability on. This analysis locates the demo tape, verifies that claim against the artifacts, and extracts every economic measurement the tape supports. No code changed.

Companion docs: `~/workspace/beezy/rfq-status-audit-2026-11-10.md`; design doc `docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md` (repo).

## 1. The tape: location, size, shape

- **Location:** `gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/demo/` (bucket name from Secret Manager `mlb-gcs-bucket`; prefix per `deploy/setup_kalshi_rfq_recorder.sh`, demo variant). 546 chunk objects (518 under `2026-10-26/`, 28 under `2026-10-27/`), 5.5 MB total. Downloaded in full for this analysis (GCS JSON API; gsutil listing stalls on this prefix).
- **Records:** 5,443 JSONL lines = **2,730 `rfq` records + 2,713 `followup` records**. No heartbeat lines in the tape (they go to logs only).
- **Window:** 2026-10-26 00:19:56 UTC to 2026-10-27 00:06:50 UTC (23.8 h, one recorder day; ~1.9 RFQs/min). The demo job's 4 executions (design doc) produced this single continuous tape.
- **Fields per rfq record:** `ts`; the raw RFQ payload (`id`, `market_ticker`, `mve_collection_ticker`, `mve_selected_legs[]` with ticker/side/event, `contracts_fp`, `target_cost_dollars`, `creator_id`, `created_ts`, `status`); the decision (`plan`, `reason`, `yes_bid`, `no_bid`, `p_yes_true`, `p_yes_cons`, `ev_per_contract`, `roi`); per-leg snapshots for priced legs only (`ticker`, `side`, `p_leg`, `p_true_yes`, `n_books`, `game_key`, `player_norm`); and `notes` (`legs_status[]` per-leg gate outcome on 2,353 of 2,730 records, `fee_reserve`, `k`, `bounded`, `n_priced`, `n_unpriced`, `same_game`).
- **What is NOT in the tape:** any accept, fill, confirm, or quote-sent field. The recorder runs `--mode record`: quotes are never sent, so no RFQ carries an execution outcome. The only post-decision market data is the `followup` record: the public trade tape for the RFQ's combo market pulled ~15 s later (2,713 records; 490 contain exactly one trade, 2,223 are empty).

## 2. Decision funnel (reconstructed from the tape; matches the audit)

| Decision | Count | Share |
|---|---:|---:|
| QUOTE (reason `PLAN`) | 16 | 0.59% |
| `REJ_COMBO_LEG_UNVALIDATED` | 2,636 | 96.56% |
| `REJ_COMBO_NOT_LONGSHOT` | 58 | 2.12% |
| `REJ_SINGLE_LEG_OFF` | 10 | 0.37% |
| `REJ_SGP_DISABLED` | 10 | 0.37% |

The audit's "97% / 0.6%" is verified (96.56% / 0.59%). All 10 single-market RFQs were rejected by design (`REJ_SINGLE_LEG_OFF`).

Combo sizes: 2,055 two-leg; 219 three-leg; 234 fourteen-leg; the rest 4–18 legs. Total legs across all RFQs: **9,516**. On the 2,353 records carrying `legs_status`, the mean priced-leg share is **2.9%** — coverage, not risk gates, is the binding constraint, exactly as the design doc concluded. Leg-failure histogram (top): `unknown_series` 2,866; unmapped with no reason 1,557; `sport_not_covered` 545; `no_rung` 531; stale consensus 399; `not_a_prop_ticker` 319; low books 101. Leg sport mix: NBA 4,571; NFL 3,900; NCAAF 473; NCAA women's basketball 178; NHL 93; the rest scattered (Serie A, MLS, EPL, CS2, Liga MX, MLB…).

One inconsistency worth noting: the demo job config sets `ALLOW_SAME_GAME=1`, yet 10 records are `REJ_SGP_DISABLED` (late on Oct 26, 23:16–23:38 UTC), so at least one execution appears to have run without same-game enabled.

## 3. The 16 QUOTE decisions

All 16 are combo LAYs (`yes_bid = 0`). **No quoted leg carries a model input**: every leg snapshot has `p_leg == p_true_yes` (pure de-vigged book consensus; all quoted legs are game moneylines). Creators: three bot IDs account for all 16 (5 + 9 + 2). Structure:

- **Quotes 1–5** (creator `876194da`, 100 contracts each): two-leg cross-category combos. Four of the five are **`bounded`**: only ONE leg priced, the other dropped as unpriced (`max_unpriced_legs` effect, §5). Their `p_yes_true` is a single game's win probability, not a combo probability.
- **Quotes 6–14** (creator `101704e8`): nine quotes timestamped within **2 milliseconds** of each other, each `target_cost_dollars = 1.00`, covering 2- and 3-leg subsets of the same four NFL moneylines (BAL@BUF, CHI@SEA, DAL@PHI, CAR@GB) at the same four leg fairs.
- **Quotes 15–16** (creator `7c12ce35`): the identical NBA combo (CLE + CHA moneylines) twice, 1.3 s apart, target cost $10 and $1.

Distinct leg sets: 15. Economically independent clusters: **~7** (quotes 1, 2, 3, 4, 5, the 6–14 burst as one 4-game slate, and 15/16 as one position).

## 4. Settlement grading (as if filled at our `no_bid`)

Method: we hold NO of the combo; per contract, P&L = (1 if the combo fails, 0 if it hits) − `no_bid` − fee. Fee uses the tape's own recorded `fee_reserve` (the repo's `taker_fee` at the `fee_mult = 1.0` in force on Oct 26; the current default 0.5 is shown as a variant). Every leg was settled from the production Kalshi public API (`result` field, all `finalized`) — the same real-world games the demo markets mirror. Contract counts are the RFQ's own size (`contracts_fp`, else `target_cost / (1 − no_bid)`, the pricer's own formula).

| # | Legs (side YES) | no_bid | p_true | Contracts | Collateral | Combo | P&L/ct | P&L |
|---|---|---:|---:|---:|---:|:---:|---:|---:|
| 1 | TEN (NFL) + Hawai'i (NCAAWB, unpriced) | 0.77 | 0.178 | 100.0 | $77.00 | fail | +0.2176 | +$21.76 |
| 2 | LAR + CHI (NFL) | 0.64 | 0.309 | 100.0 | $64.00 | **HIT** | −0.6561 | −$65.61 |
| 3 | PHI (NFL) + Grambling (NCAAWB, unpriced) | 0.61 | 0.341 | 100.0 | $61.00 | fail | +0.3734 | +$37.34 |
| 4 | LAC (NFL) + Indiana St (NCAAF, unpriced) | 0.69 | 0.261 | 100.0 | $69.00 | fail | +0.2950 | +$29.50 |
| 5 | PHX (NBA) + Brasileiro draw (unpriced) | 0.73 | 0.226 | 100.0 | $73.00 | fail | +0.2562 | +$25.62 |
| 6 | BAL + CAR | 0.82 | 0.134 | 5.6 | $4.56 | fail | +0.1697 | +$0.94 |
| 7 | BAL + SEA + DAL | 0.79 | 0.152 | 4.8 | $3.76 | fail | +0.1984 | +$0.94 |
| 8 | DAL + CAR | 0.72 | 0.235 | 3.6 | $2.57 | fail | +0.2659 | +$0.95 |
| 9 | BAL + DAL + CAR | 0.86 | 0.088 | 7.1 | $6.14 | fail | +0.1316 | +$0.94 |
| 10 | BAL + DAL | 0.70 | 0.248 | 3.3 | $2.33 | fail | +0.2853 | +$0.95 |
| 11 | BAL + SEA | 0.72 | 0.231 | 3.6 | $2.57 | fail | +0.2659 | +$0.95 |
| 12 | SEA + CAR | 0.73 | 0.218 | 3.7 | $2.70 | fail | +0.2562 | +$0.95 |
| 13 | SEA + DAL + CAR | 0.80 | 0.144 | 5.0 | $4.00 | fail | +0.1888 | +$0.94 |
| 14 | BAL + SEA + CAR | 0.86 | 0.082 | 7.1 | $6.14 | fail | +0.1316 | +$0.94 |
| 15 | CLE + CHA (NBA), $10 target | 0.62 | 0.326 | 26.3 | $16.32 | **HIT** | −0.6365 | −$16.75 |
| 16 | CLE + CHA (NBA), $1 target (dup of 15) | 0.62 | 0.326 | 2.6 | $1.63 | **HIT** | −0.6365 | −$1.67 |

**Totals (as-if-filled, own sizes): 572.7 contracts, $396.73 collateral, net +$38.69 (+9.8% on collateral). Mean realized net +6.91c/contract vs +3.79c expected at quote time (`ev_per_contract` − fee reserve). At the current `fee_mult = 0.5`, +$42.87.** Calibration on the 16: mean `p_yes_true` 0.219 vs 3/16 realized hits (0.188); expected combo failures 12.5 vs 13 realized — the joint probabilities were not visibly miscalibrated; the P&L sign is variance, not measured edge.

**How the total decomposes (the honest part):**

- The five 100-contract quotes net +$48.61. One genuine fully-priced combo (quote 2) lost $65.61; the other four "wins" include three bounded single-leg prices (quotes 3, 4, 5) plus quote 1 (also bounded).
- The 9-quote burst nets +$8.50 on $34.77 collateral. It won because BAL, SEA and CAR all lost; every subset contained at least one losing leg. It is one slate outcome, not nine observations.
- The only other genuine fully-priced combo (quotes 15/16, counted once or twice) **hit and lost** −$18.43 combined.
- **Both times the pricer priced a complete, real combo at a genuine joint probability, the combo hit and the lay lost ~64c per contract.** n = 2 (plus the bounded/burst artifacts) proves nothing statistically — per-contract outcomes are ±(0.13…0.66), so with ~7 clusters the standard error on the mean is on the order of ±13c against a +6.9c mean — but the tape's positive headline is entirely carried by pricing artifacts, and the two clean observations point the other way.

## 5. The `max_unpriced_legs = 16` effect

The demo recorder ran with `KALSHI_RFQ_MAX_UNPRICED_LEGS=16` and `ALLOW_SAME_GAME=1` (setup script demo defaults; record-only configs). It touched the quotes directly: **4 of the 16 quote records (quotes 1, 3, 4, 5 — including 3 of the 5 large ones) exist only because one unpriced leg was dropped.** Under the pricer's strict default (`max_unpriced_legs = 0`) all four are `REJ_COMBO_LEG_UNVALIDATED`. Dropping a leg is a sound upper bound on P(YES) (the recorded joint is the priced leg alone), so these lays were safer than a true combo price — and indeed every dropped leg (Hawai'i, Grambling St., Indiana St., the Brasileiro draw) also resolved NO, so the priced leg alone decided each one. Grading them as "combo lays" overstates what the pricer did: they are single-game moneyline lays wearing a combo's clothes. Across the wider funnel, 89 of the 2,636 unvalidated rejects had at least one priced leg, so bounded pricing at 16 would not have moved the quote rate materially beyond cases like these.

## 6. Markout: what the tape supports (almost nothing)

The only post-quote price data is the follow-up print ~15 s after each RFQ. For quotes 1–5 the print is NO at 0.55 against our `no_bid` of 0.61–0.77 (we bid 6–22c above it); for quotes 15/16 the print is YES 0.09 (implied NO 0.91) against our 0.62; quotes 6–14 have no follow-up trade at all. None of this is usable markout evidence:

- **477 of the 490 follow-up trades print at exactly YES 0.45 / NO 0.55 for exactly 100.00 contracts**, across unrelated markets — a canned demo print, not price discovery. The exceptions are fractional-count prints (10.43, 2.13, 21.39, 213.94 contracts) of the same synthetic character.
- Every followup record contains at most one trade; there is no price path, no book, and no competing maker quotes.
- The design doc's warning stands and is confirmed from the tape: "Do not compare our `no_bid` to those prices."

The tape does **not** support: fill probability (quotes were never sent; demo requesters never saw them), competitiveness/queue position (no other makers recorded), adverse selection conditional on being filled (the production replay's would-fill result, −21c/contract, remains the only evidence on that question and it comes from production data), or confirm-path behaviour (`accepted_side`, latency, tick grid — never exercised).

## 7. Does the demo flow mirror production flow?

The claim splits in two:

- **Mechanics: yes.** Same wire format (verified against the live Kalshi docs 2026-10-25), same client/pricer code paths, and the demo job proved the Cloud Run → WS → tape → GCS plumbing end to end, including that Kalshi accepts this egress on the demo hosts.
- **Flow: no, and the tape itself proves it.** 19 creator IDs in 23.8 h; the top creator alone is 1,436 of 2,730 RFQs (53%); the second produced 483 RFQs including a 9-quote burst inside 2 ms; the 234 fourteen-leg RFQs are **3 distinct combos** (one repeated 228 times); follow-up prints are the flat 0.45/0.55 × 100 canned trade on 477 of 490; target costs are $1.00 on the burst quotes. The repo's own verdicts agree: the setup script calls the demo variant "a plumbing test only… the demo exchange has little RFQ flow, so it says nothing about edge," and the design doc attributes the prints to a demo bot. Production RFQ flow, per the Nov 1–3 replays of the public settled-combo tape, is thousands of distinct retail combos per day (169,186 settled combos sampled over ~2.5 weeks) — different requesters, different mix, real money. The demo tape's sport mix (NBA/NFL moneyline-heavy among the priced sliver; NCAA and soccer legs unpriceable) also differs from settled production combo flow, where props dominate.

## 8. Verdict: what confidence this buys

**Bought:**
1. Plumbing confidence, complete: stream ingestion, pricing, tape durability in GCS, and the recorder design all work as built, on the real Kalshi wire protocol.
2. A verified funnel: the pricer would quote 0.59% of demo flow, and the binding constraint is leg coverage (2.9% of legs priced), not gates or risk. Any production economics work starts with coverage.
3. A settlement-graded micro-sample of the pricer's actual outputs, honestly decomposed (§4).

**Not bought:**
1. **Production profitability confidence.** The as-if-filled headline (+$38.69, +6.9c/contract) rests on ~7 independent clusters; its wins come from bounded single-leg artifacts and one 4-game slate, and the only two genuine fully-priced combo lays both lost ~64c/contract. The sample is as consistent with a −EV pricer as a +EV one. Nothing here moves the production gate.
2. **Fill-side economics.** Fill rate, competition, and adverse selection — the terms that decide market-making P&L — are entirely absent from the demo tape, by construction (record mode) and by environment (bot flow, canned prints).
3. **Calibration of the UNVALIDATED defaults.** Sixteen quotes (seven clusters) cannot calibrate edge ladders, the 0.35 longshot cap, or copula defaults; the joint probabilities looked sane on this sample and that is all that can be said.

**Bottom line:** Luc's premise holds for the environment's mechanics and fails for its flow. The demo outputs are sufficient to test the pricer's plumbing, funnel, and coverage — and were used for exactly that in October. They are not sufficient to test its money-making ability: the demo exchange's requesters are bots, its prints are canned, no quote was ever exposed to it, and the pricer effectively quoted seven times, losing both genuine combo lays. The profitability question still rests on the production settled-combo replays (lay-at-market +10.9c per contract on fully-priced combos, day-cluster 95% CI [−1.6c, +17.7c]; would-fill −21c — i.e., unproven and adverse-selection-dominated) and, prospectively, on the production shadow tape that has not been provisioned.

## Appendix: method notes

- Tape downloaded in full from GCS (546 objects) and parsed record-by-record; all counts above are from the tape, not the design doc (which they match).
- Settlements: production Kalshi public API `GET /markets/{ticker}` (`result`, `status=finalized`) for all 16 quoted legs plus the 4 dropped legs and the quote 15/16 combo market itself (result `yes`, confirming the leg-level grading). Declared User-Agent used for all direct calls.
- P&L convention follows the pricer: we buy/hold NO at `no_bid`; collateral per contract = `no_bid`; fee per the repo's `mlb/execution/kalshi/fees.py` `taker_fee` as recorded in the tape (`fee_mult` 1.0 on 2026-10-26; current code default 0.5 changes the total to +$42.87).
- The as-if-filled assumption is the tape's best case, not a neutral one: it grants every quote a fill at our price with no competition, no partial fills, and no adverse selection — the same assumption the design doc flags in the replay studies.
