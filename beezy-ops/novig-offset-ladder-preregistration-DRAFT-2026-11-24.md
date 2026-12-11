# Novig Offset-Ladder Successor Study — Pre-Registration (RATIFIED)

**Status: RATIFIED by Luc Nov 24, 2026 — written Nov 24, 2026 as a draft for the Dec 4, 2026 maker-lane gate; Luc ratified early, the same day. Nothing in this document is armed beyond its own terms. The Dec 4 gate is now a checkpoint on a running study, not a ratification gate: the study starts on the start rule in §2 (Nov 29, 2026).**

Authority: RUL-20261124-maker-lane (Neon, Nov 24, 2026; verbatim at `~/workspace/beezy/argon-rulings/RUL-20261124-maker-lane-verbatim.md`), sections (b), (c), (e), (f), (g). This draft encodes that ruling for the Novig lane. Where the ruling gives a number, this draft uses that number unchanged. Governance basis: RUL-20261124 §(g) amends and supersedes RUL-20261112 for all post-Nov 28 work; NOV-03 itself remains governed by RUL-20261112 until it closes Nov 28, untouched.

Registry: work item **MAK-01** (maker lane program; RATIFIED by Luc Nov 24, 2026 — see WORKSTREAMS.md). This study is MAK-01 step a (Novig lane).

## 1. Question

NOV-03 proved that one-sided passive bids 3–5c under a multi-book consensus on Novig are not adversely selected (pickoff drift −0.19pp; closing markout +4.93c) but fill too rarely to compound (31 fills, $5.60 deployed, volume bar failed). Sub-3c offsets were never quoted — `DELTA_FLOOR = 0.030` in `ev/novig/maker.py` made the region unobservable. This study measures the offset curve directly: at 1.0c, 2.0c, and 3.0c under consensus, how much fill volume arrives, and does the no-pickoff result survive?

## 2. Window and start rule

- **Start: Nov 29, 2026** (the day after NOV-03 closes), conditional on the §8 prerequisite: the shared settlement-capture module is built and verified before the first quote posts. No window — paper, shadow, or live — opens without settlement capture (RUL-20261124 overarching verdict, rule 1). If settlement capture is not verified by Nov 29, the start slides day-for-day; the design does not change.
- **End:** per rung, when the rung reaches its judging sample (§6) or trips a kill bar (§7), with a hard review at 30 calendar days from start. The fill-velocity fallback in §7 applies at day 7.
- Mode: paper, on the Novig paper venue, same as NOV-03. Real money is not authorized by this document at any point; the live step is governed by §9 and requires Luc's explicit go.

## 3. Design: four rungs, cluster-randomized

Four arms run **simultaneously**, assigned by deterministic hash at the **(event_id × stat family)** cluster level: each eligible market belongs to exactly one rung for its full pregame window, so rungs never compete for the same flow (same-contract layering would let the 1c rung absorb all benign flow and leave toxic sweeps for the deeper rungs; sequential windows would confound rungs with slate changes).

| Rung | Offset under leave-Novig-out consensus | Allocation |
|---|---|---|
| 1.0c | consensus − 1.0c | 30% |
| 2.0c | consensus − 2.0c | 30% |
| 3.0c | consensus − 3.0c | 20% |
| Control | NOV-03 incumbent formula, unchanged (incl. its surcharges) | 20% |

- The 1c/2c/3c arms post at exactly consensus − rung offset whenever cross-book dispersion ≤ 2.0pp **and** ≥ 4 leave-Novig-out reference books exist. If dispersion > 2.0pp, the market is paused for that arm — no variable surcharges on the clean arms, so rung boundaries stay interpretable. Control keeps the exact NOV-03 formula.
- **Config change (new study only):** `DELTA_FLOOR` lowered from 0.030 to **0.010** in the successor study's config. NOV-03's code and config are not edited before Nov 28.
- Quoting is **opportunistic one-sided** (RUL-20261124 §(d)): post whichever side — bid or ask — sits further from consensus with genuine edge, not NOV-03's bid-only rule. Over-side and Under-side pickoff are tracked separately. Two-sided quoting on Novig is out of scope until both sides independently clear §7's promotion bars on wide (≥8c spread) markets.

## 4. Population and strata

Pregame only, T−4h to T−15m (hard stop T−15m). Three logged strata:

1. **NHL SOG, Novig spread ≥ 8c** — direct NOV-03 continuity.
2. **NHL SOG, Novig spread 5c–7.9c** — medium-width books, untested by NOV-03.
3. **NBA points / rebounds / threes + NFL receiving yards / rushing yards / receptions, Novig spread ≥ 5c** — observed in NOV-03 with zero fills at 4.9c–13.7c average discounts; they enter under the 1–3c ladder.

Novig game lines (ML, spreads, totals) are **excluded** until a 3-day read-only book scan verifies their spreads and liquidity (RUL-20261124 §(c)); adding them mid-window would require an amendment note, not a silent config change. Live (in-game) quoting is excluded entirely at launch — no fast feed exists, and the Novig live Maker Credit (~0.37c) does not compensate for latency pickoff risk.

Quote size: paper/shadow sizing per RUL-20261124 §(f) — **$10 notional liability per quote** (up from NOV-03's ~$5 test size, to measure realistic fill-through).

## 5. Quote lifetime and guards (replaces the NOV-03 15-minute TTL)

NOV-03 cancelled 290 of 315 quotes on stale snapshots (median quote life 14.4 min). The successor policy:

- **Reference heartbeat:** multi-book consensus polled every 60–120 seconds, hard maximum 3 minutes. (Prerequisite check at build time: if the upstream consensus source cannot refresh faster than 15 minutes, the ≤2-minute poll must be established before quote life is extended.)
- **Price-band persistence:** a resting quote lives up to **60 minutes** (hard stop T−15m) while refreshed consensus stays within ±0.5c of its anchor (±0.3c on the 1.0c rung).
- Consensus moves > 0.5c **against** the quote → cancel/reprice within 5 seconds. Moves > 1.0c **in our favor** → cancel/reprice to capture the better price.
- **Stale-feed hard kill:** 2 consecutive missed heartbeats (≥ 4 minutes without fresh data) → cancel all resting quotes on affected markets within 15 seconds.
- **News & lineup shock guard:** cancel the game/player's quotes and apply a 5-minute cooldown whenever (i) cross-book dispersion jumps > +1.5pp in a single poll, (ii) ≥ 2 reference books move the same direction by ≥ 1.5pp within 5 minutes, (iii) any reference book pulls/suspends the market, or (iv) inside peak lineup windows (NBA T−35m to T−20m; NHL warmups T−30m to T−15m) sub-3c quotes widen +1.0c or 1.0c quoting pauses until dispersion settles ≤ 1.5pp.

## 6. Measurement: settlement capture and the dual-track scorecard

Settlement capture is wired from day one (§8). Every fill banks the full per-fill ledger of RUL-20261124 §(e): identity (fill/order/venue/lane/rung/event/market/family/side/window/mode), execution and reference fields (post/fill timestamps, fill price, filled contracts, notional, consensus at post and at fill, venue touch and spread at post, reference book count), markout fields (+5m, +30m, T−15m consensus close, **venue close mid — p_novig_close, fixing NOV-03's 0-of-31 capture**), and settlement fields (status, timestamp, outcome source, settlement price, gross realized P&L, fee assessed, credit/rebate, net realized P&L, net closing markout). Fees/credits are tagged ACTUAL (live) or SIMULATED from the verified formula (paper/shadow); on Novig the maker fee is 0 and pregame credit is 0, recorded explicitly rather than omitted.

Reconciliation: automated T+2h and T+24h passes against venue order history; targets ≥ 98% of fills settled within 24 hours and UNKNOWN order rate ≤ 1.0% (the NOV-03 leak was 19 of 336, 5.7%).

**Reporting is dual-track, never merged into one headline number:**

- **Block A — Price Quality (Markout):** gross closing markout, fee/credit load, Net Closing Markout (NCM, c/contract and % of turnover), pickoff drift, winner's-curse gap. Footnoted verbatim: "Model-expected value assuming unbiased closing consensus; NOT cash profit."
- **Block B — Cash Reality (Settlement):** settled fill %, actual win rate vs expected (mean consensus close), gross realized P&L, fees & credits, net realized P&L ($ and % of turnover), and Z_cal = Σ(settlement_price − consensus_close) / √[Σ consensus_close·(1 − consensus_close)]. **Z_cal < −2.5 on ≥ 100 settled fills freezes promotion and triggers an anchor audit.**

Primary estimator for rung selection is NCM (settlement outcomes are ~20× noisier; separating a 0.125c edge on settlement alone would need ~990,000 fills). Settlement's job is calibration enforcement. Sample-size basis (from NOV-03's dispersion, σ_eff = 2.5c/fill): **160 fills per rung** separates a +0.625c net rung from the 0.25%-of-turnover hurdle (0.125c at 50¢) at 80% power; a rung landing in the thin +0.25c to +0.50c net band extends to **400 fills across ≥ 21 game-days**.

## 7. Per-rung promotion and kill bars

Promotion (all must pass; n ≥ 160 usable settled fills, ≥ 14 game-days):

| Rung | NCM | Pickoff drift | Winner's-curse gap | News pickoff | Settlement |
|---|---|---|---|---|---|
| 1.0c | ≥ +0.50c, lower 95% CI ≥ +0.13c | ≤ +0.50pp | ≤ +0.75pp | ≤ 10% | Z_cal > −2.0 |
| 2.0c | ≥ +0.50c, lower 95% CI ≥ +0.13c | ≤ +1.00pp | ≤ +0.75pp | ≤ 10% | Z_cal > −2.0 |
| 3.0c | ≥ +0.50c, lower 95% CI ≥ +0.13c | ≤ +1.50pp | ≤ +1.25pp | ≤ 10% | Z_cal > −2.0 |
| Control | concurrent drift/volume benchmark only (no fill quota) | — | — | — | — |

Early kill (any one trips; evaluated at n ≥ 40 fills, ≥ 5 game-days):

| Rung | Kill conditions |
|---|---|
| 1.0c | drift ≥ +1.50pp, OR NCM ≤ 0.00c (upper 90% CI < +0.25c), OR winner's-curse gap ≥ +2.00pp |
| 2.0c | drift ≥ +2.00pp, OR NCM ≤ 0.00c (upper 90% CI < +0.25c), OR winner's-curse gap ≥ +2.00pp |
| 3.0c | drift ≥ +2.50pp, OR NCM ≤ 0.00c, OR winner's-curse gap ≥ +2.50pp |
| Control | drift ≥ +2.00pp (signals a broken consensus feed or regime shift affecting all rungs — halts the study, not just the rung) |

**Sub-3c unsafe rule:** sub-3c quoting is declared unsafe at any size on this venue/family if, with the §5 guards live, both the 1.0c and 2.0c rungs (≥ 60 usable fills each, ≥ 7 game-days) show mean NCM ≤ +0.125c **and** drift ≥ +1.25pp (1.0c) / ≥ +1.75pp (2.0c) — or winner's-curse gap ≥ +1.50pp on both — while the 3.0c/Control benchmark stays clean (drift ≤ +0.50pp).

**Fill-velocity fallback:** if combined 1.0c + 2.0c velocity is below 8 fills/day after 7 days, the two arms merge into a single 1.5c arm (allocation 50% / 3.0c 30% / Control 20%) to halve time-to-decision. This is the only mid-window design change pre-authorized by this document, and it is logged as an amendment when invoked.

Risk breakers during the window (RUL-20261124 §(f), paper-applied): rolling 30-fill mean drift > +1.50pp or rolling 50-fill NCM < 0.00c auto-halts the rung/family; ≥ 3 fills in the same game within 60 seconds cancels that game's quotes for 10 minutes; UNKNOWN rate > 2.0%, feed stall > 4 minutes, or 3 consecutive API errors halts the lane. Inventory caps at paper sizing: per-market net ≤ 2× quote size, per-game correlated net ≤ 4× quote size.

## 8. Prerequisite and dry-run evidence

The shared settlement-capture module must be built and verified before the first quote (§2). The dry run already exists: the NOV-03 settlement backfill (Nov 24, 2026; `~/workspace/beezy/nov03-settlement-backfill-2026-11-24.md`) settled 28 of NOV-03's 31 fills from the banked NHL box-score master — realized paper P&L +$4.78, Z_cal +1.91 (n = 27 with closes), no sign of anchor overconfidence — and exposed the one gap this study's reconciliation job must close: the 3 unsettled fills were unsettleable only because the box-score master had not yet refreshed past the Nov 24 game.

## 9. What this study does not do

- It does not authorize live money. A rung that clears §7 becomes a *candidate* for the first live micro-stake gate (RUL-20261124 §(g): all seven entry bars, ≥ 98% settled, UNKNOWN ≤ 1.0%, p_novig_close capture ≥ 90%, 14-day live window capped at $250 allocation / $5 quote liability / $50 cumulative stop) — and that gate opens only on Luc's explicit go.
- It does not touch NOV-03, its scheduler, its config, or its bank.
- It does not cover the Kalshi singles shadow ladder (1.5c / 2.5c / 3.5c / 5.0c, post-Dec 2 checkpoint) or the ProphetX lane; those are sibling steps under the same proposed MAK-01 program with their own pre-registrations.
- Amendments after ratification are appended to this document as dated notes; silent config changes void the read.

*Drafted Nov 24, 2026. Ratification checkpoint: Dec 4, 2026 maker-lane gate.*
