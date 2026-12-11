# Argon verbatim — Decisions API uses consult (Nov 11, 2026)

Session: new chat in the "Beezy fyi" Gemini notebook, Nov 11, 2026 (browser run 1:42–1:47 PM CST). Packet: ~/workspace/beezy/argon-packets/decisions-api-uses-2026-11-11.md (attached; send text verbatim). Saved verbatim first per Luc's Nov 10 rule; summaries live in the chat report and the dated memory note.

---

Summary Verdict Matrix (Items 2–15)

| Item | Candidate | Verdict | Risk Flags | Merger / Disposition |
|---|---|---|---|---|
| 2 | Starter confirmation reconciliation (NHL saves) | KEEP | Silent Price/Official Impact | Merge with Item 3 into one status/starter batch pass |
| 3 | Scratch/status extraction | KEEP | Silent Price/Official Impact | Merge with Item 2; deterministic gate suppresses rows on low confidence |
| 4 | Weather-bot forecast classifier (Kalshi CHI temp) | KEEP | Silent Price Impact (if ungated) | Shares adapter contract with Item 1; alert/telemetry only until backtested |
| 5 | Game-day weather severity for outdoor totals | KILL | Silent Price Impact | Violates numeric-signal doctrine; NWS hourly grids are structured numbers |
| 6 | News-wire relevance gate | KILL | Silent Miss Risk | Deterministic entity/roster matching beats a model; one-pass batching makes stage-1 redundant |
| 7 | Injury return-timeline scoring | DEFER | Silent Price Impact + Adversarial Text | Coach-speak is adversarial by design; defer until shadow calibration + usage backtest |
| 8 | Social draft compliance gate | KEEP | Grading Own Homework (if unsplit) | Merge with Item 9; split numerical ledger checks into deterministic Python |
| 9 | Pick-explanation support check | KEEP | Grading Own Homework | Merge with Item 8 into a single post-generation publishing gate |
| 10 | Support and Discord triage | DEFER | Adversarial Input (Prompt Injection) | Defer until PRE_LAUNCH = false; untrusted user text requires strict sandboxing |
| 11 | Screenshot & bet-slip verification (multimodal) | DEFER | Adversarial Input + Math Extraction | gemini-decision-1 emits 0 text tokens; cannot extract raw odds without an OCR stage |
| 12 | Promo and boost fine-print grading | DEFER | Silent Claim Impact | Outranked by CLV measurement infra; numeric EV belongs in deterministic code |
| 13 | Book settlement-rules divergence check | KEEP | Silent CLV/Fair Corruption | Merge with Item 14 into a unified Contract & Settlement Divergence Auditor |
| 14 | Kalshi settlement-source check | KEEP | Adversarial Contract Risk | Merge with Item 13; directly protects Kalshi execution and cross-venue CLV |
| 15 | Feed-incident classification | KILL | Over-Engineered Numeric/Code Signal | HTTP status codes, row counts, and exception types belong in deterministic monitor_ops.py |

Item-by-Item Evaluation (Items 2–15)

2. Starter confirmation reconciliation (NHL saves)

Verdict: KEEP (Merge with Item 3)

Flags: Silent Price / Official Claim Risk (unconfirmed goalies corrupt saves projections and official card eligibility).

Reasons:

RotoWire goalie notes and ESPN injury/starter blurbs arrive as unstructured prose where regex stubs currently fail-closed. Using a noul question over the paired text reports is a textbook prose-to-gate use case.

Because one API call scores up to 1,000 isolated questions for a single input billing, all slate goalie pairs can be evaluated in a single pass.

Validation Fixture & Gate: Never blend the noul probability into the saves projection. Enforce a strict deterministic gate: require deterministic RotoWire status == "Confirmed" AND Decisions API noul >= 0.90 (with confidence above threshold) on the paired ESPN prose; any noul < 0.90 stays fail-closed (no bet / excluded from OFFICIAL_CARD). Validate against a fixture of 100 historical paired goalie blurbs (50 confirmed starters, 30 backups/unconfirmed, 20 late scratches) requiring 0 false positives (0 backups/scratches scored ≥0.90).

3. Scratch/status extraction

Verdict: KEEP (Merge with Item 2)

Flags: Silent Price / Official Claim Risk (if probabilities weight usage redistribution directly).

Reasons:

Beat-writer and RotoWire/ESPN blurbs frequently bury availability changes in idiomatic prose ("participated in morning skate in a non-contact jersey," "game-time decision, leaning toward sitting") that brittle keyword parsers miss.

A choice distribution (confirmed / questionable / scratched_out / no_change) across all active slate blurbs batched into one call replaces fragile regexes.

Validation Fixture & Gate: Do not feed the raw probability distribution into model usage redistribution. Map the output through a deterministic threshold gate: if P(scratched_out) >= 0.80, mark the player OUT and trigger deterministic usage/board suppression; if P(questionable) >= 0.40 or 1 - P(no_change) >= 0.35, stamp status_uncertain = True on the board and hard-block the player's props from OFFICIAL_CARD. Validate on a 200-blurb labeled fixture requiring ≥98% recall on true scratches and ≤2% false-scratch rate.

4. Weather-bot forecast classifier (Kalshi Chicago high-temp)

Verdict: KEEP

Flags: Silent Price Impact (if wired directly into Kalshi quote offsets).

Reasons:

NWS Area Forecast Discussions (AFDs) are pure meteorologist prose discussing lake-breeze timing, cloud-deck erosion, and model ensemble spread (HRRR vs. GFS/ECMWF) before those adjustments hit the hourly NDFD numerical grid.

Replaces the planned Jev leg using the exact same adapter contract already proven live in Item 1.

Validation Fixture & Gate: Per standing doctrine (the market is the anchor; a Decisions probability must never flow directly into a price), this classifier's noul (guidance shifting warmer) and score (forecaster confidence) must only drive a deterministic quote-widening or pause gate (e.g., if noul contradicts our resting Kalshi quote direction with probability ≥0.75, pull or widen quotes), never shift the fair temperature price on its own. Backtest on 90 archived Chicago NWS AFD cycles paired with subsequent NDFD grid revisions before allowing it to gate live orders.

5. Game-day weather severity for outdoor totals

Verdict: KILL

Flags: Doctrine Violation (Numeric Signal) + Silent Price Impact.

Reasons:

Directly violates the core doctrine: "Deterministic code owns numeric signals. A probabilistic text classifier is proposed ONLY where the input is prose or images that code cannot consume today."

Game-day wind speed, wind gusts, precipitation probability, quantitative precipitation forecast (QPF), and temperature are available as structured numeric fields from NWS/Open-Meteo hourly APIs. Moreover, our NFL confidence-gated evaluation (nfl_confidence_gated_eval_2026-11-05.md) already showed the NFL totals engine loses to the closing line (-0.0418 nats ungated, -0.1483 when confident). Replacing numeric weather inputs with a prose rubric score adds noise to an unvalidated layer.

6. News-wire relevance gate

Verdict: KILL

Flags: Silent Miss Risk (false negatives silently drop real injury/scratch blurbs before downstream extraction).

Reasons:

Determining whether an ESPN/RotoWire wire item affects a priced market is a deterministic join against our active slate's player_id, player_norm, and team_abbr tables (OddsAccum/{sport}/latest_props.json), not a prose reasoning problem.

Furthermore, because gemini-decision-1 bills input tokens once per call ($0.10/1M tokens) and evaluates up to 1,000 questions in a single forward pass with flat latency, a Stage-1 model filter saves neither money nor latency. Filter the wire deterministically by active roster/slate entities in Python, then pass all matching blurbs directly to the merged Item 2/3 classifier in one batch call.

7. Injury return-timeline scoring

Verdict: DEFER

Flags: Adversarial Input by Design + Silent Price Impact.

Reasons:

Beat-reporter injury timelines derive from coach pressers and team PR, which are adversarial by design—NFL and NHL coaches routinely obfuscate return timelines ("day-to-day" for a 4-week high-ankle sprain; "week-to-week" for a player returning Sunday) for gamesmanship.

Feeding a prose rubric score directly as an availability prior to decide prop pricing calls violates the rule that a Decisions probability must never flow directly into a price without a deterministic gate.

Preconditions to Revisit: Run in read-only shadow mode for 60 days logging the score rubric against actual return dates and official T-60 injury PDFs (Direction 3 in our measurement roadmap) to prove calibration before letting it touch discovery or pricing.

8. Social draft compliance gate

Verdict: KEEP (Merge with Item 9)

Flags: Grading Its Own Homework + Silent Claim Risk (if the classifier checks numerical ledger math).

Reasons:

Using gemini-decision-1 to catch subtle prose violations in @Beezy_fyi drafts—such as disguised trend/streak/recent-form tout language, implied guarantees, or tone drift—is a high-value guardrail on top of tweet_drafter.py's regex banned-word list.

Homework & Ledger Split: Since tweet_drafter.py already uses Gemini (gemini-2.5-flash) to generate the copy, having gemini-decision-1 verify whether a cited ROI/unit figure is supported by the graded ledger is both grading its own family's homework and using a model for a numeric check. Split the responsibility strictly:

Deterministic Python verifies every number, odds price, EV%, unit figure, and W-L record in the draft against card_locked.json and the Postgres bets ledger.

Decisions API (choice / noul) grades the prose for banned trend/streak/hype framing and verify-against-payload alignment (merged with Item 9).

9. Pick-explanation support check

Verdict: KEEP (Merge with Item 8)

Flags: Grading Its Own Homework (mitigated by structured JSON grounding and distinct zero-generation endpoint).

Reasons:

Hallucinated rationale (e.g., citing weather, pace, or injury redistribution when the model output only has proj_mean, market_prob, and l10_hit_rate) destroys public credibility.

Pairing the exact serialized JSON of the model row with the drafted explanation text and asking a noul question ("Does this explanation cite any factor, injury, weather condition, or trend not explicitly present in the attached JSON row?") is a clean, deterministic-gated entailment check.

Validation Fixture & Gate: Any draft with P(unsupported_claim) > 0.15 is rejected automatically and falls back to the deterministic template in tweet_drafter.py or blocks card explanation rendering. Validate on 50 clean explanations and 50 synthetic hallucinated explanations (injected weather/injury/trend claims) requiring 100% rejection of injected hallucinations.

10. Support and Discord triage

Verdict: DEFER

Flags: Adversarial Input by Design (untrusted public Discord messages / prompt injection).

Reasons:

While gemini-decision-1 outputs zero text tokens (eliminating generative jailbreak replies), Discord raid bots or malicious users can still craft adversarial messages to spoof urgency scores or flood the bug-report alert queue.

More importantly, the platform is currently pre-launch (PRE_LAUNCH = true) with low support volume, and discord-bot/ (antispam.js and automod.js) already handles spam/raid moderation deterministically.

Preconditions to Revisit: Defer until PRE_LAUNCH flips to false and human triage exceeds 15 minutes/day.

11. Screenshot and bet-slip verification (multimodal)

Verdict: DEFER

Flags: Adversarial Input (Doctored Slips) + Silent Price/Math Mismatch.

Reasons:

Architectural mismatch: gemini-decision-1 generates ZERO text tokens. To verify whether "the slip total matches leg prices" or "the ticket implies a correlation charge vs the leg product", you must extract the exact numeric leg odds and payout from the image and run deterministic multiplication in Python. Asking a zero-token classifier to mentally multiply four American odds strings inside an image and return a noul probability violates the numeric-signal doctrine and will hallucinate math on SGP pricing.

Additionally, user-submitted bet-slip screenshots on Discord/social are frequently Photoshopped/inspected-element fakes (adversarial input).

Preconditions to Revisit: Only build if paired with a structured OCR/extraction step first (where deterministic Python computes the independent-leg product vs. stated payout), using gemini-decision-1 solely for visual authenticity/tamper flags and leg-presence checks.

12. Promo and boost fine-print grading

Verdict: DEFER

Flags: Silent Claim Impact (if a bad score surfaces a negative-EV trap on a subscriber screen).

Reasons:

Doctrine puts CLV measurement infrastructure ahead of new subscriber surfaces.

Furthermore, calculating the true value of a promo after max-wager caps ($10/$25 limits), minimum odds legs (-200 per leg), and site-credit vs. cash return is a deterministic math calculation (which belongs in /tools Boost EV calculator code), not a holistic prose rubric. Prose classification is only useful for extracting structured restriction flags (is_bonus_bet_payout, requires_sgp, opt_in_required), which can wait until post-launch.

13. Book settlement-rules divergence check

Verdict: KEEP (Merge with Item 14)

Flags: Silent CLV & Cross-Book Fair Corruption (protects against this exact failure mode).

Reasons:

This directly serves our highest-priority doctrine: the market is the anchor, and measurement (CLV banking) outranks new model surfaces.

When one book grades an MLB batter prop on "plate appearances >= 1" vs. "must start in lineup" (CONTEXT.md §10), or grades NHL/NFL overtime differently, pooling that book into the de-vigged multi-book consensus silently corrupts market_prob, ev_pct, and CLV grading.

Book house rules are dense legal prose that deterministic code cannot parse. A batched noul check per rule dimension (includes_overtime, requires_starter, voids_on_dnp, stat_provider_diverges) across all 14+ books' house-rule texts surfaces divergences for human lock-in into a deterministic rules matrix.

14. Kalshi settlement-source check

Verdict: KEEP (Merge with Item 13)

Flags: Adversarial Contract Risk / Pickoff Surface.

Reasons:

Kalshi contract rule PDFs/texts routinely specify subtle resolution cutoffs, official box-score vs. live-feed sources, or postponement/cancellation void timings that diverge from DraftKings/FanDuel/Pinnacle house rules.

In kalshi_vs_books.py and our Kalshi RFQ pricer (ev/kalshi_rfq_pricer.py), any unflagged settlement divergence is a direct pickoff surface for adverse selection.

Validation Fixture & Gate: Run automatically whenever a new Kalshi series/market ruleset is ingested. If any noul divergence question (stat source, overtime inclusion, postponement window, starter requirement, tie-breaking rule) scores ≥0.20, deterministically quarantine the ticker (REJ_SETTLEMENT_DIVERGENCE) until an operator reviews and whitelists the mapping in ev/kalshi_map.py.

15. Feed-incident classification

Verdict: KILL

Flags: Doctrine Violation (Deterministic Code Owns Structured Signals).

Reasons:

The motivating incident—the BestBook crawler's session bootstrap failing silently since Nov 9, 2026—is a deterministic observability failure, not an unstructured prose ambiguity.

Job logs contain explicit HTTP status codes (401/403 = auth failure, 429 = rate limit, 5xx/timeout = upstream outage, KeyError/ValidationError/0 rows = schema or bootstrap break). Putting a probabilistic LLM in front of ops logs violates the deterministic-code rule and introduces a dependency where a Gemini API outage or quota error could mask a feed alert. Fix monitor_ops.py and the BestBook crawler to assert session_ok and len(rows) > 0 and emit typed deterministic failure codes directly to #ops-alerts.

Mergers

Merge Items 2 + 3 → PlayerAvailabilityClassifier (ev/decisions_availability.py):

Both consume the exact same RotoWire and ESPN injury/starter blurbs. Concatenate the active slate's matched player/goalie blurbs into a single shared context and fire both the paired goalie noul reconciliation questions (Item 2) and the skater/player choice status questions (Item 3) in one batched forward pass (billed once for input tokens, flat latency).

Merge Items 8 + 9 → PublicationComplianceGate (mlb_core/alerts/compliance_gate.py):

Both inspect generated outbound copy (@Beezy_fyi tweets from tweet_drafter.py and pick explanations on the Daily Card) immediately after generation and before persistence/queueing. Run deterministic numeric verification in Python first, then pass the draft + serialized model JSON into a single Decisions API call combining the compliance choice (Item 8) and the factor-entailment noul (Item 9).

Merge Items 13 + 14 → SettlementRulesAuditor (ev/settlement_auditor.py):

Both evaluate whether venue settlement prose diverges from our canonical market consensus definition. Unify them into one schema of orthogonal noul questions (overtime_included, dnp_or_starter_rule, stat_source_mismatch, postponement_cutoff_mismatch, tie_push_grading) applied to both sportsbook house rules (Item 13) and Kalshi contract specifications (Item 14).

Top 3 Build Order (Across the KEEPs)

Build #1: Merged Items 13 + 14 (SettlementRulesAuditor — Kalshi & Book Settlement-Rule Divergence Gate)

Why First: Directly protects our two highest-priority pillars—CLV measurement integrity and Kalshi execution/alert safety. A single unflagged rule mismatch between Kalshi and sportsbooks silently corrupts cross-venue EV and exposes Kalshi quotes to pickoff risk. It also has the lowest runtime risk (runs on contract/rule ingestion or daily audit, failing closed into a quarantine list).

Build #2: Merged Items 2 + 3 (PlayerAvailabilityClassifier — NHL Goalie Starter Reconciliation & Multi-Sport Scratch Extraction)

Why Second: Immediately unblocks the fail-closed ESPN stub on NHL saves (our strongest validated trained prop model) and hardens board stamping against late scratches across NBA/NFL/NHL in a single batched call per cycle.

Build #3: Merged Items 8 + 9 (PublicationComplianceGate — Pick-Explanation Grounding & Social Draft Gate)

Why Third: Low-effort, zero-price-risk defense of public ledger credibility. Prevents gemini-2.5-flash in tweet_drafter.py or card rationale generators from slipping banned trend/streak language or ungrounded narrative claims into #tweet-queue or the public site. (Item 4 follows closely as Build #4 since it reuses the live Item 1 adapter.)

What You Missed (High-Leverage Candidates & Blind Spots)

Official NBA / NFL Injury Report PDF & Image Ingestion (Multimodal noul/choice — Solves Measurement Direction 3):

In our recent measurement audit (Direction 3: NBA Backtest Injury Bracketing), we noted that official NBA T-60 injury reports are published as NBA.com PDFs (and beat writers routinely tweet images/screenshots of team injury sheets 10 minutes before wire text updates). Because gemini-decision-1 natively accepts PDF and image inputs at $0.10/1M tokens, we can feed the raw official NBA injury PDF (or beat-writer injury sheet image) with one batched choice question per slate player (Available / Probable / Questionable / Doubtful / Out) to stamp exact, leak-free T-60 availability into our forward CLV and confluence ledgers.

Entity-Alias & Name-Collision Disambiguation on Unmatched Feed Rows (noul):

In our NFL BettingPros coverage audit, we discovered a massive silent sample drop caused by player-name/team join mismatches across feeds (nflverse vs. BettingPros vs. ParlayAPI vs. Kalshi). When deterministic fuzzy-matching scores in the gray zone (e.g., 0.70–0.92 similarity, Jr./Sr./III suffixes, or traded players), a batched noul pass ("Do these two feed records refer to the exact same athlete and game?") can propose verified alias pairs for deterministic lock-in in our ID mapping table.

Latency & Timeout Guardrail on the 12.9s Cold Call:

Your smoke test noted a 12.9s end-to-end call latency. Any runner on a 15-minute schedule (fast_alert_loop, daily_projections) must never call the Decisions API serially per player or per market. Enforce a strict repo rule: one batched Decisions API call per job run (packing all 50–500 questions into a single request) with a hard timeout=20.0s that fails closed to the deterministic baseline if the API times out.
