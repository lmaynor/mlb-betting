# Open-Source Kalshi RFQ Review — Nov 11, 2026

Luc's question: "Anything good here?" Short answer: **no code worth taking, two design ideas worth stealing, and one repo that independently reproduces our central finding.** Nobody in this set models queue priority, reads `contracts_accepted_fp`, handles batch RFQs, or guards post-only penalties — our four known flow gaps stay ours to close. All four repos have 0 stars; three are single-commit dumps.

## Verdict table

| Repo | What it actually is | Verdict |
|---|---|---|
| prpr00007/kalshi-rfq-bot-writeup | Write-up only (source private, 1 commit, README only). Claims a live real-money MM on **non-sports** (15-min crypto basket) combos: Gaussian copula fitted on return series, last-look re-price + re-check at confirm, 436 live confirmations claimed | **READ + STEAL IDEAS** — no code exists to take; three flow disciplines worth adopting; all performance claims unverifiable (no P&L published) |
| pranay123-stack/kalshi-rfq-combo-pricing-engine | Paper-trading **simulator**: real Kalshi book data in, but RFQ flow is constructed and taker acceptance is an invented model (live RFQ feed is auth-gated, their own admission). 162 files, MIT license, claimed ~1,063 tests (README also says 768 in another section — unverified) | **READ ONLY** — honest negative result that corroborates ours; two measurement framings worth borrowing; zero flow code, zero real fills |
| haroldbergner-lang/kalshi-sgp-pricer | Hobby tool (14 commits, no license, no real tests): real Kalshi WS RFQ listener + prices NBA SGPs by scraping FanDuel's SGP endpoint as a correlation oracle. **Never submits a quote** — output goes to a dashboard JSON | **SKIP** (one idea noted) — the FD-as-oracle shortcut is real but single-book, shaded, latency-bound, and legally grey |
| cschwa516-ux/Kalshi-RFQ | Go CLI wrapper over Kalshi's REST RFQ endpoints (1 commit, branch name suggests one-shot AI generation, no license). Manual commands for the full RFQ/quote lifecycle | **SKIP** — a human typing `confirm-quote` cannot operate inside a 3-second window; it is an API tutorial, not a bot |

## Per-repo detail

### 1. prpr00007/kalshi-rfq-bot-writeup — the live bot we cannot see

**What it is.** A design write-up for a bot the author says trades real money on the ~3–4% of combo flow that is non-sports, mostly 15-minute crypto baskets ("BTC up AND ETH up AND SOL up"). No code, no tests, no P&L numbers — parameters and results deliberately omitted. Everything below is claim, weighted accordingly. That said, the write-up has the texture of real operation: specific failure stories, specific numbers where they do not flatter (49 ms median acceptance→confirm across 436 confirmations), and lessons that match our own measured results.

**Pricing.** Leg marginals from Kalshi's own books; joint via Gaussian copula fitted to **correlations of 15-minute return series** (43,237 settled windows), evaluated by 100,000-path Monte Carlo in ~2 ms per RFQ, refit as settlements land. This is a different estimation route from ours: returns-based fitting works because his underlyings repeat every 15 minutes with a continuous price series. Sports props have no return series; our settled-combo realized-lift measurement is the right analogue and he has nothing like it. **Fail-closed, learned the hard way:** his first version silently fell back to independence multiplication for uncovered legs and "lost a large share of the first paper session." Now uncovered = not quoted. Independent corroboration of Argon's cap-and-fail-closed direction, from the bounded-pricing family of mistakes.

**Flow handling — the valuable part.**
- **Last look as full revalidation:** on acceptance he re-prices with fresh leg prices AND re-checks every risk limit before confirming. Not a price-only check. This matches our shield's design intent and is the only external description of confirm-window usage in the set.
- **Exchange-as-truth reconciliation:** every 30 seconds the bot adopts Kalshi's balance and positions; **any fill that does not match what it expected trips the kill switch.** We do not have this. For any live build it is the control that catches the exact failure class we cannot model (queue-priority fills of a quote we did not think was live, partial-fill surprises).
- **Backtest hygiene, stated as scar tissue:** his first good backtest was biased twice — leg prices taken at the moment of fill (a second after the quote decision) and settings tuned on the judged data. Fixes: record leg prices **at RFQ arrival**, lock the pricing policy, judge only on data recorded after the lock. Our replay machinery is stronger than his (real settled combos, real tapes), but the policy-lock discipline is a protocol we have applied informally via Argon's pre-registered tests, not as a standing rule for the shadow tape.
- **Stale-price velocity rules:** legs "sometimes jump 25–50 cents in a second or two"; paper-vs-replay disagreements traced to snapshot timing; this "led directly to new rules about when not to quote." We have staleness gates (age of snapshot); we do not have a **leg-price velocity no-quote rule** (suppress quoting while leg prices are moving faster than X). Different control, aimed at the pickoff window.
- Firehose engineering: classify each RFQ from the message legs against one downloaded series list (no per-RFQ REST lookups), count everything per minute, store full detail only for a hash-based sample. Our flow is sports-scoped and smaller, but the recorder cost lesson transfers directly to the production shadow tape.
- Least-privilege trade-only API key for the live bot. Noted; ours would need the same.

**What he does not do:** sports at all (explicitly avoids our entire segment), bounded/partial-leg pricing (refuses instead), queue priority (never mentioned), `contracts_accepted_fp` (never mentioned), batch RFQs (never mentioned), resting orders (his market has no book — "combos have no order book, so the RFQ is the only way they trade," his claim for his segment).

**License:** none needed — there is no code. Ideas are free.

### 2. pranay123-stack/kalshi-rfq-combo-pricing-engine — the honest simulator

**What it is.** A large, polished paper-trading simulator (FastAPI + Streamlit, SQLite, Docker, CI). Real Kalshi order books, real settled outcomes, real combo definitions — but **the RFQ stream is constructed and taker acceptance is a logistic model the author invented** (informed-taker fraction 0.35, coefficients "fitted to nothing," his words). It never sees a real RFQ and never fills against a real counterparty. Single commit, MIT license (with a paper-trading rider), 0 stars. Test count is claimed inconsistently (1,063 in the header, 768 in the structure listing); treat as "extensive tests claimed, unverified."

**Pricing.** Leg implied prob from the Kalshi book → de-vig (Shin default; proportional and power alternatives implemented) → liquidity haircut → uncertainty σ. Joint via latent-Gaussian copula Monte Carlo, always computed alongside the independence baseline. Fair = joint × 100, then five additive cent adjustments: target edge (default 2.5c), risk premium (k·σ_combo), **adverse-selection charge scaling with leg count** (`base + scaling × (n_legs − 2)`), liquidity, size impact. Quote chosen by grid search maximizing acceptance-probability × EV (or EV − k·σ), not by a fixed edge floor — a genuinely different quoting policy from our 3.5c floor + ROI gate, though tuned against an invented acceptance curve, so the policy's shape is the only transferable part.

**Correlation — the section most worth reading.** Tetrachoric (latent-Gaussian) correlation fitted from real settled outcomes, with the explicit argument that **raw phi is the wrong statistic for a copula** (phi is attenuated by the marginals: on his NFL ML×spread pair, phi = 0.629 vs tetrachoric 0.874, hand prior 0.860). Shrinkage toward the prior with `w = n/(n+k)`, bootstrap CIs per cell, per-cell provenance strings, nearest-PSD repair with the repair size reported, marginal-preservation checks on every MC result, exact bivariate-normal validation at n=2. Caveats: his headline fit rests on **47 settled NFL games**; his pairs are game lines (ML×spread×total), not the same-player prop pairs our tables measure from realized combo lift. The estimator discipline (tetrachoric + shrinkage + CI + provenance) is the steal candidate if we ever fit game-line correlations; it does not displace our prop-pair measurements, which come from the actual combo flow.

**Flow handling.** None — no quotes are submitted, no confirm window, no tape of real flow. Risk limits are simulated (max-loss-based capital accounting, per-event/per-sport/**per-correlation-cluster** exposure caps — the cluster cap, "five RFQs on the same game are one position," is a clean formulation worth borrowing for the resting-seat design).

**Fill economics — honest, and it agrees with us.** Three strategies on identical constructed flow: naive independence believed +4.68c, earned **−2.84c** (AS cost 7.52c); correlation-adjusted earned −1.04c; correlation+AS-overlay earned −0.82c. Every arm loses against real prices; the author says a profit would indicate a bug. This is a simulation reproducing the *shape* of our tape-measured result (−40.6c on real RFQ-window fills, +9.0c at resting) — weaker evidence than ours (his AS is assumed, ours is measured), but an independent codebase landing on "the responder seat loses, correlation-awareness only reduces the loss" is worth one line in the Argon packet. His best measurement framing: **realised edge on declined quotes as the control group** — "if the quotes the taker refused had better edge than the ones they took, the desk is being picked off." Our shadow tape should report this split as a standard diagnostic.

**License:** MIT — code reuse would be permitted with attribution, but there is nothing we need to reuse.

### 3. haroldbergner-lang/kalshi-sgp-pricer — FanDuel as correlation oracle

**What it is.** A hobby project (14 commits since May 2026, 0 stars, **no license = all rights reserved, ideas only**, `test_parser.py` is a manual check script, repo litter includes `config.py.save` and `discover2.py`). Two halves: `rfq_pricer.py` simulates RFQs with hardcoded sample games and random odds; `auto_pricer.py` is real — RSA-PSS signed Kalshi WebSocket, subscribes to the RFQ channel, parses MVE legs — but its handler **only writes the computed quote to a dashboard feed file. It never calls the quote endpoint and never confirms anything.** By the standard of "does it trade," it is a listener with a pricing display.

**Pricing — the one idea.** It outsources correlation entirely: drive FanDuel's (undocumented, Playwright-discovered) SGP endpoint and take FD's SGP price as the correlated fair, strip a flat 5% "vig estimate," shade a symmetric spread (8% default; the auto-pricer uses implied ± 200 bps). No copula, no leg model, no second source, no de-vig of the SGP price itself — and SGP prices are among the most heavily shaded products a book sells, so the "fair" inherits FD's margin and FD's correlation opinions wholesale. Single-book, browser/API latency in the quoting path, US-IP geo-fenced, and ToS-grey (scraping a book's undocumented endpoint to market-make elsewhere). For beezy this is strictly dominated: our consensus is multi-book, leave-Kalshi-out, and audited clean (Nov 10 construction audit). The only transferable thought is as a **cross-check source**: an FD SGP price is an independent, correlation-aware opinion that could sanity-check our copula on NBA SGPs offline. Not worth building; worth remembering if copula calibration is ever in doubt.

**Flow/risk/economics:** none of any kind. SKIP.

### 4. cschwa516-ux/Kalshi-RFQ — a CLI tutorial

**What it is.** A Go CLI wrapping Kalshi's REST RFQ lifecycle (create/list/get/cancel RFQ; create/list/get/accept/confirm/cancel quote) via a generated OpenAPI client. One commit on a branch named `claude/rfq-api-tool-pyrao6`. No license file. The confirm step is a human typing `confirm-quote -id X` — structurally incapable of operating in the 3-second window, and the code makes no attempt at pricing, streaming, risk, or recording.

**Anything relevant to our gaps?** Only incidentally: its create-quote exposes the `rest_remainder` flag (rest the unfilled remainder on the book after execution) and subaccount parameter, because the generated SDK does. That is Kalshi API surface our own mechanics research already documented, not a contribution of this repo. It does not read response fields programmatically, so `contracts_accepted_fp`, partial fills, queue position: untouched. SKIP.

## Cross-cutting: the gaps nobody closes

| Our known gap | prpr (write-up) | pranay (sim) | harold (FD tool) | cschwa (CLI) |
|---|---|---|---|---|
| Queue-priority fills unmodeled | Not mentioned | No (no real flow) | No | No |
| `contracts_accepted_fp` unread / partial fills | Not mentioned | Explicitly out of scope ("no partial fills") | No | Exposed by SDK, never read |
| Post-only penalty guard | N/A (no resting) | N/A | N/A | Exposes `rest_remainder`, no guard logic |
| Batch RFQs | Not mentioned | No | No | No |
| Confirm-window practice | **Yes — re-price + full limit re-check, 49 ms median** | No | No | Manual only |
| Fill economics measured honestly | Claims live, publishes no numbers | **Yes, in simulation; negative result** | No | No |
| Correlation method differing from ours | Returns-fitted copula (crypto only) | **Tetrachoric fit + shrinkage + CI** | **Book's SGP engine as oracle** | None |

## Net takeaways for the resting-seat Argon packet

1. **Add the reconciliation kill switch to the resting design:** adopt exchange balance/positions on a short cycle; any fill that does not match an expected quote trips the kill switch. (From repo 1; it is the control for the fill mechanics we cannot model, including queue-priority surprises.)
2. **Add a leg-price velocity no-quote rule alongside the staleness gate:** suppress or widen when leg prices move faster than a threshold inside a short window. Repo 1 arrived at this from live pickoffs; our staleness work (1500s question) covers age, not velocity.
3. **Make policy-lock a standing shadow-tape rule, not a per-study habit:** leg prices recorded at RFQ arrival; pricing policy locked before the judged window opens; results reported only on post-lock data. Repo 1's two backtest biases (fill-time prices, tuning on judged data) are the failure modes this prevents.
4. **Add the declined-quotes control diagnostic to shadow reporting:** realised edge on fills vs on declined/passed quotes, reported as a pair. Repo 2's framing; cheap on our tape and directly interpretable as a pickoff detector.
5. **One corroboration line:** an independent simulator (repo 2, MIT, real Kalshi books, invented acceptance) reproduces the qualitative shape of our measured result — responder-seat quoting loses even with correlation-awareness; correlation cuts the adverse-selection cost but does not flip the sign. Cite as external consistency, not evidence.
6. **If game-line correlations are ever fitted** (they are not in the current prop-pair tables), use repo 2's estimator discipline: tetrachoric over phi, shrinkage to prior, bootstrap CI and provenance per cell. Do not import his values (n=47, game lines only).
7. **Nothing here weakens the resting thesis or reopens the responder seat.** The only live-money operator in the set works a segment with no order book and no sports flow, refuses uncovered legs outright, and treats last-look revalidation plus reconciliation as survival equipment — all consistent with the packet's direction.

*Method note: README claims without code or tests were treated as claims throughout. Repo 2's test counts are internally inconsistent in its own README (1,063 vs 768) and were not verified by execution. Repo 1 publishes no code and no P&L; its operational details are plausible and internally consistent but unverifiable.*
