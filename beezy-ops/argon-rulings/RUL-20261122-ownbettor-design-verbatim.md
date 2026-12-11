# RUL-20261122-ownbettor-design — Gemini 4 Neon (AI Studio) ruling on the AUT-09/10/11 own-bettor stack

Consult run: Sun Nov 22, 2026, 12:29 PM CST, Google AI Studio (temporary chat, signed in as lmaynor21@gmail.com, PRO). Model verified active: Gemini 4 Neon (gemini-4-neon). Grounding OFF (verified). Attachments: MISSION.md (510 tokens), pack-2026-11-22.md (3,839), aut-bettor-design-brief-2026-11-22.md (1,467), aut11-max-coverage-design-2026-11-22.md (4,637). System instructions: ~/workspace/beezy/aistudio/MASTER-PROMPT.md. Response generated in ~3m 13s.

VERBATIM RESPONSE BELOW. Iggy's grading notes are in the separate summary delivered to Luc in chat (Nov 22); two fidelity notes from the browser capture: (1) the Evidence Check's per-day split of the 589 signals is the reviewer's own arithmetic and is garbled — 589 is the Nov 16–21 cumulative, 208 is the Nov 20+21 two-day total (92 + 116); the derived ratios (92.0%, 5.3%) still check out. (2) The Q3 phrase "1–5 per fill" appears in the rendered page without dollar signs.

---

## Executive Ruling

Luc is right: the own-account paper bettor stack (AUT-09, AUT-10, AUT-11) is tripping over its own design, not over bad luck. Across six days (Nov 16–21) and roughly 288 scheduled runs (6 days × 48 runs/day), the pipeline consumed 589 signals, recorded 0 fills, 0 settlements, $0 profit or loss (P&L), and a persistently missing state file (state.json).

**Ruling:**

1. Stop patching and invert the architecture from sportsbook-first to exchange-first. Disconnect AUT-09 from AUT-01's morning shadow ledger, retire the AUT-11 daily mapping snapshot, and close the in-flight AUT-11 mapping pull request without merging (its PR number is not in pack). That pull request recovers at most 11 of 208 signals over two days (5.3%)—every one of which still hits Kalshi's empty resting order book and produces zero fills.
2. Pause the 48-runs-per-day AUT-10 schedule today and run a 48-hour Kalshi liquidity probe before rebuilding anything. If Kalshi single-leg player props do not return live, executable counterparty prices—either via resting order book or a live request-for-quote (RFQ)—do not rebuild a Kalshi prop paper bettor at all. Redirect automated Kalshi execution to Kalshi markets that actually have liquidity.
3. Never simulate paper fills. A paper fill must mean a real, live executable price returned by Kalshi at decision time. With 84 days remaining on the 90-day self-funding hurdle adopted Nov 16, 2026 (90 days minus 6 days elapsed), the burn rate of zero validated fills per day is the only number that matters.

## 1. Decomposition: Is the Three-Piece Split the Root of the Self-Tripping?

**Verdict: Yes.** Splitting the stack into AUT-09 (bettor logic), AUT-10 (paper runner), and AUT-11 (mapping) is the root of the self-tripping. The pieces are wired backwards: they start from morning sportsbook signals and try to translate them into Kalshi contracts, instead of starting from live Kalshi contracts and pricing them at decision time. Five specific seams hurt the system:

1. **AUT-01 shadow ledger → AUT-09 bettor (wrong direction, wrong venue, stale prices).** AUT-01 is a subscriber sportsbook autopilot that refreshes once a morning. Feeding its FILLED rows into AUT-09 makes the bettor a tail of a stale, once-daily sportsbook signal in a market (Kalshi) that requires live, decision-time quotes. Every downstream step inherits that staleness.
2. **AUT-10's 48x/day cadence ↔ AUT-01's 1x/day signals and AUT-11's drifting daily snapshot.** AUT-10 runs 48 times a day against signals produced once a morning and a mapping table rebuilt once a day, so 47 of 48 runs re-check the same stale inputs. Worse, when AUT-11's snapshot changes mid-day, AUT-10 can silently switch from one mapping to another within the same trading day.
3. **AUT-11's mapping table as an unnecessary translation seam.** A standalone daily snapshot table (OwnBettor/mapping/kalshi_props.json) only exists because the pipeline starts from AUT-01's sportsbook rows and must translate them into Kalshi tickers. A Kalshi-first pipeline would never need it: Kalshi's own market list is the catalog.
4. **AUT-11 bundling market mapping with a resting-book fill assumption.** Embedding a resting-order-book check inside the mapping layer hid the real binding constraint: on Nov 20–21, 100% of mapped props failed on REJ_NO_BOOK (56 of 56 on Nov 20; 15 of 15 on Nov 21). The mapping work was a distraction from the fact that the exchange simply had no resting counterparty.
5. **AUT-09 risk logic ↔ AUT-10 runner state seam.** Ownership of state.json fell between the bettor logic and the scheduled runner, leaving the file absent for all six days. A bettor with $200/day and $50 loss-stop caps that never writes state cannot enforce those caps.

**What would change my mind:** Only if AUT-01 were rebuilt as a real-time, Kalshi-native pricing stream. That would conflict with AUT-01's stated design as a subscriber sportsbook autopilot and would cost more than building the exchange-first pricer in Q6, so it is not a realistic alternative.

## 2. Signal Source: Keep AUT-01's Shadow Ledger or Generate Signals at Decision Time?

**Verdict: Cut the AUT-01 shadow ledger completely. The own-bettor must generate its own signals at decision time.**

The freshness evidence makes this non-negotiable:

- AUT-01's morning batch is dead on arrival for live trading. A prior reviewer proposal (ruling/registry ID not in pack) requires a 30-minute signal-freshness limit, and AUT-01's signals are hours old before AUT-10's first run. No amount of downstream mapping (AUT-11) can restore freshness that was lost at the source.
- Exchange-first pricing eliminates 92% of the unmapped problem by construction. Over Nov 20–21, 126 of 137 unmapped signals (92.0%) failed because Kalshi either did not offer the market (NOT_OFFERED) or did not list the exact line (LINE_MISS). Starting from Kalshi's own live catalog removes those two failure modes entirely—there is nothing to map.
- **Gap noted honestly:** The exact internal interface of Beezy's prop pricing library—specifically whether it already produces a distribution over outcomes or only a point price—is not in pack. Even if a small distribution wrapper is needed to price Kalshi's exact rungs from Beezy's player prop distributions, that is a pricing-side adapter with no dependency on AUT-01 or AUT-11, and it is the correct place to spend engineering effort.

A same-day example from the pack: Beezy's model priced Domantas Sabonis: 10+ rebounds, i.e., over 9.5, at a price that was live and tradeable at decision time—not a stale morning row. That is the shape of a decision-time signal: the model prices the contract Kalshi is actually offering, at the moment the bettor can act on it.

**What would change my mind:** Nothing can rescue tailing a once-daily sportsbook shadow ledger under a 30-minute freshness rule. The ledger is the wrong signal source in the wrong venue at the wrong cadence. The only change that would matter is a full rebuild of AUT-01 into a real-time, decision-time Kalshi-native pricer—which is the ruling I just gave, not a defense of the ledger.

## 3. Paper Fills: What Should a Paper Fill Mean in a Quote-Driven Market?

**Verdict: Choose live quoted prices only—never simulated quotes, and stop running a resting-book-only paper bettor that measures empty air.** Specifically, a paper fill must record **only a real, live executable counterparty price returned by Kalshi at decision time** (either a live resting order-book ask with size, or a live executable RFQ quote returned by Kalshi's API), gated first by a 48-hour liquidity probe.

Evaluating the three options against the mission test:

1. **Simulated quotes — REJECT.** Filling paper bets against invented prices or assumed spreads manufactures fake profit on trades no counterparty ever offered. That breaks the mission's core rule ("the record of what each method actually earned is the only scoreboard") and risks sending Luc live into an unexecutable or high-vig market.
2. **Keep the resting-book-only rule as a standing paper job — REJECT.** Six days of AUT-10/AUT-11 already gave the answer: 0 fills across 589 signals, including 100% REJ_NO_BOOK on mapped props (56 of 56 on Nov 20; 15 of 15 on Nov 21). Separate Kalshi evidence from the Nov 19 probe (registry ID not in pack) showed only 62 of 3,000 open multi-leg markets (2.1%) had any open interest and banked traded combo tickers had empty resting books. Keeping a resting-book taker running 48 times a day generates zero validated learning.
3. **Fill against live Kalshi executable prices (resting book OR live RFQ quote), gated by a 48-hour probe — CHOSEN.**
   - **What is not in pack:** We do not yet know whether Kalshi's API allows non-binding RFQ quote inquiries on single-leg NBA props, what spreads/sizes market makers return on those RFQs, or whether single-leg props gain resting-book liquidity 1–3 hours before tip-off (when AUT-10's morning-anchored workflow was not testing fresh signals).
   - **How this works:** Run a 48-hour pre-game probe first. If Kalshi returns real, executable quotes (via RFQ or near-tip resting book) whose spreads leave positive EV after fees, a paper fill records that exact live quoted price, timestamp, size, and quote source (RFQ vs. BOOK).
   - **If the probe shows Kalshi single-leg props return neither competitive RFQ quotes nor resting books: kill the Kalshi prop taker bettor.** Do not build around an illiquid market. Pivot either to Kalshi market families that *do* carry executable liquidity (such as game moneylines/spreads/totals—their live Kalshi liquidity is not in pack and should be tested in the same probe), or to a separate maker-side study (posting resting limit orders and validating fills against actual subsequent trade prints, analogous to NOV-03's falsification design on Novig, PR #294).

**What would change my mind:** If Kalshi's RFQ API is strictly binding (meaning you cannot request a quote without committing live funds—not in pack), then paper-filling against non-binding RFQs is impossible. In that case, I would rule for tightly capped **micro-stake live probing** (for example, 1–5 per fill under a strict total loss cap) to collect real fill truth, rather than falling back to simulated quotes.

## 4. State: Minimal Durable State and Why the Stack Shipped Without It

**Verdict: Consolidate state into one small, atomically written state.json owned by the bettor core, with exactly five fields and hard fail-closed behavior.** State is not a log or a diagnostic; it is the single record of what the bettor owns, owes, and is allowed to risk next.

### Minimal Durable State (5 fields, nothing else)

1. **Bankroll & Exposure:** Virtual cash balance (starting at $1,000.00) and dollars currently locked in unsettled open paper bets. Together these define the bettor's real capital position.
2. **Open Positions:** Unsettled paper fills (fill ID, Kalshi ticker, side, contract count, fill price, fee, quote source, fill timestamp). This is what the settler needs to score bets at game end.
3. **Daily Risk Counters (keyed by trading date):** Today's bet count (toward the 20-bet cap), today's dollars staked (toward the $200 cap), and today's realized P&L (toward the $50 loss stop). Reset by date, never by run.
4. **Active-Contract Deduplication:** Set of Kalshi tickers already filled or open for the current game day. Crucially, dedupe **only filled/open tickers**, never skipped/unquoted opportunities—so a contract with no quote at 2:00 PM can still fill if liquidity arrives at 4:00 PM.
5. **Heartbeat Metadata:** schema_version, last_run_id, and last_run_utc—proving the state file was read and committed on the most recent run. If these are stale, the run failed.

Everything else (per-run quote diagnostics, rejection counts, daily retrospectives) belongs in append-only logs, not in state.

### Why a 48-Runs-Per-Day System Shipped Without state.json

The exact code line that skipped writing state.json is **not in pack**. Structurally, however, three design failures visible in the brief explain how this happened:

1. **Write-only-on-fill behavior:** In a system that had 0 fills across 6 days, state persistence was almost certainly triggered only when a fill occurred. With no fills, the file was never created—so a zero-fill outcome and a broken-state outcome looked identical.
2. **Split ownership across AUT-09 and AUT-10:** AUT-09 defined the stateful caps ($1,000 bankroll, $200/day, $50 loss stop) while AUT-10 ran the schedule, and neither owned the every-run write. The daily retrospectives prove the miss was visible (state.json absent on all six days), but the miss was treated as a diagnostic note, not a fatal error.
3. **Green jobs masking a safety failure:** Every daily retrospective noted state.json was missing, yet all 48 daily runs reported success. In any real-money-adjacent system, a missing or unwritable state file must be a hard, non-zero exit—otherwise "success" means "we ran and learned nothing."

**What would change my mind:** Nothing. Fail-closed state persistence is a non-negotiable safety requirement.

## 5. Scope: What to Stop Ingesting Today and the Family Admission Bar

**Verdict: Stop ingesting NHL shots on goal (NHL SOG) and NHL goalie saves (KXNHLSAVE) today. Do not ingest any new market family—including Kalshi game sides/totals—until it passes the 4-part admission bar below.**

### Immediate Family Rulings

- **NHL Shots on Goal (SOG) — CUT IMMEDIATELY.** Kalshi does not offer this series (verified Nov 16 and re-verified Nov 22 across 16,775 series; KXNHLSOG returned 0 markets). Every SOG signal is a guaranteed NOT_OFFERED miss. Continuing to ingest it is pure compute waste.
- **NHL Goalie Saves (KXNHLSAVE/KXNHLSAVES) — CUT TODAY.** KXNHLSAVES had no per-game events, and KXNHLSAVE carried only 29 markets across 14 games on Nov 21 (~1 rung per starting goalie). Even if the exchange lists it, ~2 markets per game cannot support a systematic bettor.
- **NBA Points (KXNBAPTS), NBA Rebounds (KXNBAREB), NBA Threes (KXNBA3PT) — HOLD FOR PROBE ONLY.** Kalshi lists all three across every game (1,614 NBA entries across 9 games on Nov 20; 1,138 entries across 9 games on Nov 21), so catalog existence is satisfied. But listing is not liquidity: the Nov 20–21 record shows 100% REJ_NO_BOOK on every mapped NBA prop, so they are admitted to the probe only—not to live paper betting—until they pass Bar 2 below.
- **All other families (including Kalshi game sides/totals) — DO NOT INGEST** until probed and admitted.

### Mandatory 4-Part Venue Admission Bar

Before any market family is enabled in the own-bettor, a lightweight probe must verify all four bars. Each bar is a hard gate—failure on any one blocks admission:

1. **Catalog Existence:** Active Kalshi series ticker with open game-day contracts on at least 50% of scheduled games across a 2-day sample.
2. **Executable Liquidity:** Across at least 2 game days sampled in the actual pre-game window (T-4h to T-15m before start), at least 50% of sampled contracts must show an executable resting ask or RFQ quote for at least $25 of size (estimate: 25% of the $100 per-bet cap / 2.5% of the $1,000 virtual bankroll, set as the smallest size worth testing; label as estimate, basis shown). A family that fails this bar on both days is not admitted.
3. **Spread / Fee Viability:** Observed median spread plus Kalshi fees is narrow enough that Beezy's validated model edge for that family (edge magnitude not in pack) still leaves positive expected value (EV) after fees. If the spread consumes the edge, the family is not admitted—even if it is liquid.
4. **Decision-Time Model Coverage:** Beezy's pricing path can price Kalshi's exact listed lines with ≤30-minute freshness.

**What would change my mind:** If Kalshi launches an NHL SOG series or adds liquid depth to NHL saves, re-running the 4-part probe could re-admit them. Until then, cutting them is not a loss of opportunity—it is the removal of guaranteed misses. The only other change that would matter is if the probe shows NBA props have genuine pre-game RFQ liquidity, which would move them from HOLD to ADMITTED under the same bar.

## 6. Target Design, Build Order, Mission Test, and Verdict on the In-Flight PR

### Verdict on the In-Flight AUT-11 Mapping Fix (PR number not in pack)

**CLOSE / DO NOT MERGE.** It fails the mission test. By the AUT-11 memo's own measured numbers:

- NAME_MISS is **0** across both measured days—so the proposed append-only identity layer fixes a failure mode that has never occurred.
- 126 of 137 unmapped signals (92.0%) are impossible on Kalshi (NOT_OFFERED+LINE_MISS).
- At its absolute ceiling, the PR recovers 11 of 208 total signals over two days (5.3%), and all 11 immediately hit the same empty resting book and produce zero fills.
- Merging a few hundred lines of code plus ~20 tests locks in the broken AUT-01-first seam.

**What survives from the AUT-11 diagnosis:** Only (1) the existing deterministic Kalshi market metadata parser (ev/kalshi_props.py, already in the repo), which was never the bottleneck; (2) the measured failure taxonomy (NOT_OFFERED, LINE_MISS, NAME_MISS, REJ_NO_BOOK), which is genuinely useful as a probe diagnostic, not as a mapping-fix backlog; (3) the per-contract, T-4h-to-T-15m pre-game probe methodology itself, reused in Step 1 below.

### Corrected Target Architecture (One Page): Exchange-First Kalshi Own-Bettor

**Data flow:** Kalshi Live Admitted Contracts → Live Executable Quote Check → Decision-Time Beezy Pricing → Bettor Gates (EV / Kelly / Caps) → Atomic state.json → Settlement

| Component | What It Owns | Key Rule |
|---|---|---|
| 1. Venue Discovery & Quote Reader (replaces AUT-11 table) | Pulls open Kalshi markets for admitted series only; parses (player/team, stat, exact_line, start_time, ticker) via ev/kalshi_props.py; fetches live executable ask price & size (resting book and/or live RFQ). | No GCS mapping table, no daily snapshot diff, no unmapped-signal retry queue. Unquoted contracts log NO_QUOTE and are simply checked again on the next pre-game pass. |
| 2. Decision-Time Pricer (replaces AUT-01 ingestion) | For quoted contracts only, calls Beezy's pricing path at decision time (≤30 min fresh) on Kalshi's exact lines, computes edge vs. live quote, and applies AUT-09's EV floor (1.5%–10%), price floor (0.25), and 0.15 Kelly sizing. | Zero dependency on AUT-01's shadow ledger. If no fresh model price exists, drop with NO_FRESH_MODEL. |
| 3. Bettor Core & Atomic State (consolidated AUT-09 + state) | Enforces EV floor (1.5%–10%), price floor (0.25), 0.15 Kelly sizing, $100/bet cap, 20 bets / $200 daily cap, $50 loss stop; owns state.json (bootstrap if missing, atomic-write every run, fail-closed on missing/corrupt state, dedupe on filled/open tickers only). | Keeps AUT-09's four live locks intact. Missing or unwritable state.json aborts the run non-zero (fail-closed). |
| 4. Pre-Game Runner & Settler (streamlined AUT-10) | Runs only during active pre-game windows (not 48 blind runs/day), executes Components 1→2→3, settles open positions at game end using Kalshi's official results, and writes append-only diagnostics. | Consistent with OPS-13 / OPS-15 Google Cloud Platform (GCP) cost discipline—no empty off-hours compute. |

**Explicitly Deleted / Retired:**

- Delete the AUT-01 shadow ledger consumer inside AUT-09/AUT-10.
- Delete OwnBettor/mapping/kalshi_props.json, the daily snapshot builder, and the once-only unmapped deduplication.
- Close the in-flight AUT-11 mapping PR without merging.
- Remove NHL SOG and NHL saves from ingestion; pause 48x/day blind scheduling.

### Build Order, Effort Estimates, and Mission Test

(All effort sizes below are **estimates** based on the scope described in the brief and AUT-11 memo; exact codebase line counts outside ev/ownbettor are not in pack.)

1. **Step 0 — Stop the Bleeding (Estimate: 0.5 day; config + PR close only)**
   - Close the in-flight AUT-11 PR. Pause the current 48x/day AUT-10 scheduler.
   - **Mission test: PASS.** Immediately stops compute burn and engineering drift on a zero-fill, stale-signal pipeline.
2. **Step 1 — 48-Hour Kalshi Liquidity & Quote Probe (Estimate: 0.5–1 day build + 2 game days run; standalone read-only script)**
   - Measure live resting-book depth and RFQ quote availability/spreads during pre-game windows (T-4h to T-15m) for admitted families only.
   - **Hard Gate:** Only proceed to Steps 2–4 for families that pass the bar. If no Kalshi prop family passes, **do not rebuild the prop bettor**—pivot automated Kalshi work to whichever market family passed (or to a maker-quote falsification study analogous to NOV-03).
   - **Mission test: PASS.** Prevents building a clean engine for an empty exchange segment.
3. **Step 2 — Atomic state.json & Settlement Core (Estimate: 0.5 day; ~100 lines + tests)**
   - Implement bootstrap, every-run atomic writes, hard fail-closed check on missing/corrupt state, and Kalshi result-based settlement for open positions.
   - **Mission test: PASS.** Required for trustworthy paper P&L and mandatory capital safety before live execution.
4. **Step 3 — Exchange-First Discovery + Decision-Time Pricing Loop (Estimate: 1.5–2.5 days if Beezy's pricing path already prices arbitrary ladder rungs; add 1–2 days if a distribution wrapper is required—model API internals not in pack)**
   - Wire admitted Kalshi series discovery (ev/kalshi_props.py) + live executable quote reader + fresh (≤30 min) pricing + AUT-09 gating into a single run.
   - **Mission test: PASS.** Produces fresh, genuinely executable paper fills that can actually clear the 30-minute freshness gate and be validated for profit.
5. **Step 4 — 14-Day Paper Validation Soak (Estimate: 0.5 day reporting setup + 14 calendar days soak)**
   - Track real executable fill rate, realized paper P&L, quote spreads, and zero state-file faults. Use it to decide whether the bettor earns the right to graduate to live money (AUT-12).
   - **Mission test: PASS.** Directly supplies the validated profit proof required before putting Luc's bankroll at risk.

**What would change this build order:** Only if Step 1 reveals that Kalshi props have no usable RFQ or resting-book liquidity at any pre-game window. Then cancel Steps 2–4 entirely and reallocate the effort to the liquid Kalshi family that passed (if any) or to a maker-quote falsification study.

---

## Evidence Check (Numbers Used vs. Numbers Not in Pack)

**Numbers I used and verified against the pack:**

- 589 total signals over Nov 20–21: 208 on Nov 20 + 381 on Nov 21 (sum shown).
- 0 fills / 0 settlements / $0 P&L across six days (Nov 16–21).
- 48 runs/day × 6 days ≈ 288 scheduled runs (arithmetic shown; runs did not fail, the ledger was simply never written).
- 126 of 137 unmapped = 92.0%; 11 of 208 = 5.3%; 56 of 56 and 15 of 15 = 100% REJ_NO_BOOK; 62 of 3,000 = 2.1% (all arithmetic shown).
- 84 days remaining = 90-day hurdle adopted Nov 16, 2026 − 6 days elapsed.
- 29 markets / 14 games ≈ 2.1 markets per game for KXNHLSAVE.

**Numbers I did not use because the pack does not contain them:**

- No AUT-01 shadow-ledger row count (Nov 20–21)—so I did not assert that the PR would have recovered all of it.
- No exact line-by-line breakdown of which lines failed LINE_MISS on Nov 21 (I did not re-diagnose that day).
- No Kalshi fee schedule, no RFQ spread/sizes, no NOV-03 #294 design beyond its falsification label—so I ruled these as unknowns with a probe, not as design inputs.

**One flag for Luc:** The pack's self-funding hurdle adopted Nov 16, 2026 and the Q6 answer's 84 days remaining both depend on the same arithmetic. If the hurdle clock started a different day, the remaining-days count moves with it.
