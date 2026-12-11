# RUL-20261119 — Ladder card information design (Neon, web lane)

Packet: ~/workspace/beezy/argon-packets/ladder-card-information-design-2026-11-19.md
Chat: "Ladder Card Information Design Spec", https://gemini.google.com/app/d79893249e93721c (notebook "Beezy fyi", verified present in Search chats after delivery)
Model: Neon, High thinking ("Deeper analysis 4 Neon"). Per Luc's Nov 19, 2026 direction, Neon in the web browser is interchangeable with Argon for consults.
Delivered: Nov 19, 2026, ~00:39–00:46 CT. Answer collected complete in one generation, no truncation.

Iggy's verification flags (Nov 19, 2026):
- Labeling discipline followed: numbers are traced to packet sections or labeled "[Argon estimate — basis: ...]" / "[Unverified — not in packet]" throughout.
- The three changes to RUL-20261116 are declared in the answer's own Supersedes/Revisions table with basis (Novig badge gains "· Depth n/a"; Novig barred as hero best-price EV target; book-bar sort specified as best-price descending).
- Q2 worked arithmetic spot-checked and correct: d_floor = 1.05 / 0.160 = 6.5625 → +557 (EV +5.12% at +557, +4.96% at +556); yardage 1.025 / 0.600 = 1.7083 → −141 (EV ≈ +2.55%).
- No invented payload fields: outbound "Bet now" URLs, projected minutes, Novig size, and position are all carried as data asks / omissions, matching the packet's verified payload facts.
- Fidelity note: equations were rendered as math in the chat and are transcribed in standard notation in this copy; the chat is authoritative.

---

## Supersedes / Revisions (vs. RUL-20261116)

| Parameter / Rule | Prior Ruling & Value (RUL-20261116) | New Value (Nov 19, 2026) | Basis |
|---|---|---|---|
| Novig badge in Research / Inspector | Novig Exchange Shape · Uncorroborated [Packet §3] | Novig Exchange Shape · Uncorroborated · Depth n/a | Novig resting size is absent from the served payload [Packet §5]; explicit depth warning prevents readers from treating thin stubs as executable liquidity. |
| Novig eligibility as hero best-price EV target (VERIFIED DISLOCATION) | Not explicitly barred if rung cleared ≥ 4 two-sided ref books [Packet §3] | Barred from serving as the hero best-price target for VERIFIED DISLOCATION Net EV badges and Discord pings; shown only as a muted peer bar (Novig · Exchange · Depth n/a) inside BookComparisonBars | LAD-04 alt-rung tests returned NO for every stat on Novig (−14.0% NBA rebounds, −18.4% NHL SOG, −10.9% NBA points, −0.5% threes, −17.7% assists) [Packet §5], and resting depth is unemitted [Packet §5]. |
| Book-bar sort inside BookComparisonBars | Unspecified in RUL-20261116 | Best price descending (highest decimal payout first; tie-break freshest quote), with stale/exchange-demoted bars below active sportsbooks | Adopts the actionable scan clarity of AMP's ranked top-3 price block [Packet §2] without disturbing ascending rung order or EV-first card order |

All other RUL-20261116 constraints — grouped LadderCard (game, player, stat), ascending RungPillStrip, mandatory MainLineAnchor, ≥ 4 two-sided ref-book / disp ≤ 0.06 / freshness (≤ 30m board, ≤ 15m live) / EV-floor (≥ +2.5% yards, ≥ +5.0% counts) gates, FORWARD SHADOW · UNGRADED governance through Dec 13, 2026, ?layout= handling, and MLB exclusion — are confirmed unchanged [Packet §3, §4].

## Q1. Field-by-Field Mapping (Site Card & Discord Ping)

Scope covers all non-MLB prop sports served by the shared row builder (NHL verified complete [Packet §4]; MLB explicitly out of scope [Packet §4]). Nothing in the "Serve today" or "Serve derived" rows depends on Q7 data asks.

| Reference / Taxonomy Element | Site Card (LadderCard) Disposition | Discord Ping Disposition | Served Payload Source or Exact Derivation |
|---|---|---|---|
| Header: player, milestone/stat, "Ladder" label [Packet §2] | Serve today | Serve today | Keyed (game, player, stat) [Packet §3]; reuses PropCard shell header elements (player name, headshot with grey-silhouette fallback, team logo). Discrete milestones map deterministically (5+ = Over 4.5). Label carries state pill (VERIFIED DISLOCATION / MARKET LADDER + FORWARD SHADOW · UNGRADED until Dec 13, 2026). |
| Ranked top-3 book prices [Packet §2] | Serve derived | Serve derived | Derived from served per-book prices [Packet §4]: strip placeholder caps (≤ −5000 or ≥ +10000 [Packet §3]), sort active sportsbooks by decimal payout descending, render top 3 at top of BookComparisonBars [Packet §3] with book marks [Packet §3] (and top 3 lines in Discord). |
| Outbound "Bet now" links [Packet §2] | Data ask (omit; card header deep-links /edge Inspector [Packet §3]) | Data ask (omit; footer deep-links /edge Inspector [Packet §3]) | Outbound sportsbook URLs are not in §4 verified payload facts [Unverified — not in packet]. Do not invent or hardcode sportsbook deep-link fields. |
| Novig price (standalone callout row) [Packet §2] | Omit as standalone callout; Serve today (conditional) inside BookComparisonBars only | Omit | Available inside served per-book prices [Packet §4] where quoted. Never given a standalone hero callout; badged Novig · Exchange · Depth n/a or Novig Exchange Shape · Uncorroborated · Depth n/a per Q6. |
| Novig available size (resting depth) [Packet §2] | Data ask (omit) | Data ask (omit) | Not emitted in served payload [Packet §5]. |
| "Playable to" (floor price) [Packet §2] | Serve derived (VERIFIED DISLOCATION / ≥ 4-book rungs only; Omit on < 4-book / MARKET LADDER rungs [Packet §3]) | Serve derived (VERIFIED DISLOCATION pings only) | Derived from selected rung's served fair probability/price [Packet §4] and family EV floor (+2.5% yards / +5.0% counts [Packet §3]): (see Q2). Badged Gate floor during forward shadow until Dec 13, 2026 [Packet §3]. |
| Model Prob / fair price [Packet §2] | Serve today (strictly gated to rungs with n_two_sided_ref_books ≥ 4 and cons_disp ≤ 0.06 [Packet §3, §4]; suppressed on < 4-book rungs [Packet §3]) | Serve today | Served row's fair probability/price and consensus fields [Packet §4]. Labeled Consensus Fair (not standalone model prob) to reflect exact-rung consensus anchoring [Packet §3]. |
| EV at best price [Packet §2] | Serve derived (strictly gated to VERIFIED DISLOCATION rungs [Packet §3]; zero EV/Edge claims on MARKET LADDER, < 4-book rungs, 1-sided milestones, or Novig-only best prices [Packet §3, §5]) | Serve derived (badged shadow/ungraded until Dec 13, 2026 [Packet §3]) | Derived from served fair probability/price (p_fair) and top qualifying sportsbook decimal odds (d_best) from per-book prices [Packet §4]: Net EV = p_fair × d_best − 1 [Argon estimate — basis: standard expected-value identity]. Shown only when clearing ≥ +2.5% (yards) / ≥ +5.0% (counts) [Packet §3]. |
| Units (recommended stake) [Packet §2] | Omit (barred under forward shadow [Packet §3, §6 Q3]; post-Dec 13 [Packet §3] optional in /edge Inspector only) | Omit | Not in §4 verified payload [Unverified — not in packet]; barred from forward-shadow surfaces by taxonomy governance [Packet §3, §6 Q3] (see Q3). |
| Projection (stat mean + range) [Packet §2] | Serve today | Serve today | Served row's projection mean and proj_p10 / proj_p90 [Packet §4]. Rendered as main-line model context (Proj <mean> · 80%: <proj_p10>–<proj_p90> [Packet §3, §4]), never as standalone alt-rung fair value. |
| Projected minutes [Packet §2] | Data ask (omit; zero placeholder) | Data ask (omit; zero placeholder) | Explicitly absent from live payload (NO projected minutes and NO position) [Packet §4]. |
| Game footer (matchup, tip context) [Packet §2] | Serve today | Serve today | Keyed (game, player, stat) and PropCard header/footer metadata [Packet §3] (NHL carries every required card field [Packet §4]; exact tip-timestamp field name [Unverified — not in packet]). |
| Required LadderCard additions (not in AMP §2): MainLineAnchor, RungPillStrip (+ Flat rung), evidence strip, RungVigBadge, cons_disp / ref-book count | Serve today / Serve derived (all required by RUL-20261116 [Packet §3]) | Partial serve (MainLineAnchor, Rung Vig, cons_disp, ref-book count carried as compact metadata; pills & strips omitted [Packet §6 Q4]) | MainLineAnchor (Main: Open → Now), RungPillStrip, [speak_lo, speak_hi] / ≤ 1.5 SD survival strip (yards) or discrete step strip (counts), RungVigBadge Rung Vig: X.X% [Packet §3]; cons_disp and consensus fields from served row [Packet §4]. |

## Q2. "Playable to" Derivation

Definition: "Playable to" is the gate-floor price — the worst executable price at which Net EV at the selected rung is still at least the family's admission floor (+2.5% for continuous yardage ladders; +5.0% for discrete count/milestone ladders [Packet §3]), not the 0.0% [Argon estimate — basis: break-even definition] break-even price.

Why gate-floor rather than zero-EV break-even: Zero-EV break-even (1 / p_fair) duplicates the already-displayed Fair Price and contradicts our own noise-floor gate by telling us a +0.3% [Argon estimate — basis: illustrative sub-floor value] count rung is "playable" inside a +5.0% [Packet §3] quantization/noise floor. Defining it at the admission floor guarantees exact consistency: a rung clears admission iff its best price is at least as good as Playable to.

Forward-shadow label discipline: Until the Dec 13, 2026 judgment clears [Packet §3], render the label as Gate floor (+5.0%) (counts) or Gate floor (+2.5%) (yards) rather than "Playable to" so copy does not imply a bet recommendation under FORWARD SHADOW · UNGRADED [Packet §3]. Switch the label to Playable to only if ladders graduate post-Dec 13, 2026 [Packet §3].

### Exact Computation

Let p_fair ∈ (0, 1) [Argon estimate — basis: probability domain] be the selected rung's exact-rung consensus fair probability from the served row's fair probability/price [Packet §4], and let e_floor be the family's admission Net EV floor (0.025 for yardage, 0.050 for counts [Packet §3]):

d_floor = (1 + e_floor) / p_fair

Convert d_floor to integer American odds with conservative rounding (always rounding toward a higher decimal payout so a displayed floor still guarantees Net EV ≥ e_floor [Argon estimate — basis: standard decimal-to-American conversion with floor-preserving ceiling]):

If d_floor ≥ 2.0 [Argon estimate — basis: plus-money boundary]: A_floor = +⌈(d_floor − 1) × 100⌉
If 1.0 < d_floor < 2.0 [Argon estimate — basis: minus-money boundary]: A_floor = −⌊100 / (d_floor − 1)⌋

Placeholder-cap bound: If A_floor ≥ +10000 or A_floor ≤ −5000 [Packet §3], suppress the rung under the placeholder-cap exclusion rule [Packet §3].

Illustrative worked check [Argon estimate — basis: arithmetic verification of rounding direction]: Count rung (e_floor = 0.050 [Packet §3]): Suppose p_fair = 0.160 (Fair +525). Then d_floor = 1.050 / 0.160 = 6.5625 ⟹ +⌈556.25⌉ = +557. At +557 (d = 6.57), Net EV = 0.160 × 6.57 − 1 = +5.12% ≥ +5.0% [Packet §3]; at +556, Net EV drops to +4.96%, below gate.

Yardage rung (e_floor = 0.025 [Packet §3]): Suppose p_fair = 0.600 (Fair -150). Then d_floor = 1.025 / 0.600 = 1.7083… ⟹ −⌊100 / 0.7083…⌋ = −141. At -141 (d ≈ 1.7092), Net EV ≈ +2.55% ≥ +2.5% [Packet §3]; at -142, Net EV drops to +2.25%, below gate.

### Rung Attachment & Below-Floor Rendering

Dynamic per-rung attachment: Gate floor / Playable to attaches strictly to the currently selected rung in RungPillStrip [Packet §3]. On initial card render, it binds to the default highest-EV qualifying rung [Packet §3]. When the user taps another rung pill, it recomputes from that rung's served fair probability/price [Packet §4].

Uncorroborated rung suppression: If the newly selected rung has n_two_sided_ref_books < 4, cons_disp > 0.06, stale consensus (> 30m board / > 15m live), Unmoved since open, or is in MARKET LADDER state [Packet §3, §4], suppress Gate floor / Playable to completely (display N/4 ref books · Prices only [Packet §3]).

When best live price is already worse than Playable to (d_best < d_floor on a valid ≥ 4-book rung): Strip all green/action EV badge styling and render the threshold in muted neutral text with e.g. Gate floor (+5.0%): +557 · Below floor (Best: +520) [Argon estimate — basis: illustrative numbers from worked example above]. This preserves price-shopping transparency when a user explores adjacent rungs or when a line steams past the gate while open, without implying actionability.

## Q3. Units

Ruling: Omit units on the site LadderCard and Discord ping today — and omit them inside the /edge Cockpit Inspector while ladders remain under forward-shadow governance (through Dec 13, 2026 [Packet §3]).

Reconciliation with forward-shadow ban: RUL-20261116 prohibits "pick / recommended / mispriced / verified edge" claims and Kelly sizing claims on forward-shadow content until the Dec 13, 2026 judgment [Packet §3, §6 Q3]. Printing a Kelly unit stake on an ungraded ladder card is an implicit bet recommendation and directly violates that ban.

Post-Dec 13, 2026 path (if ladders pass forward-shadow judgment [Packet §3]): Site LadderCard (Action-Grade & Research) and Discord Ping: Continue to omit units. Ladder tails carry high variance and the rung's fair is an exact-rung consensus estimate, not a full-distribution Kelly input — printing a fractional-Kelly unit on the card would overstate precision. /edge Cockpit Inspector only (graduated VERIFIED DISLOCATION rungs only): May expose an opt-in, explicitly labeled Reference Fractional Kelly sizing helper derived from the rung's served fair probability and best qualifying sportsbook price [Packet §4] (exact standing Kelly fraction is [Unverified — not in packet]; pull from existing sizing config rather than hardcoding). Never show units on MARKET LADDER rungs, < 4-ref-book rungs, standalone 1-sided milestones, or Novig-only quotes [Packet §3, §5].

## Q4. Discord Ping vs. Site Card

The Discord ping is a one-shot, text-first alert triggered strictly by VERIFIED DISLOCATION ladders (n_two_sided_ref_books ≥ 4, cons_disp ≤ 0.06, fresh consensus ≤ 30m board / ≤ 15m live, not Unmoved since open, not placeholder cap ≤ −5000 / ≥ +10000, Net EV ≥ +2.5% yards / ≥ +5.0% counts, and best qualifying price from a non-Novig sportsbook per Q6 [Packet §3, §4, §5]). Never ping MARKET LADDER or standalone 1-sided milestones [Packet §3].

### 1. Rung Count per Ping

One ping per (game, player, stat) ladder per alert window — never fire separate pings for individual rungs on the same player (preserve [Packet §3] grouping). Show the single highest-EV qualifying rung as the primary alert, plus a single compressed sibling line for other qualifying VERIFIED DISLOCATION rungs (capped at 2 [Argon estimate — basis: preserves mobile Discord readability] additional qualifying rungs inline, e.g., Other qualifying rungs: 4+ (+240, +5.8% shadow EV) · 6+ (+1100, +6.1% shadow EV) [+N more in /edge]). Never dump non-qualifying or < 4-book rungs into the ping; users click the /edge deep-link to inspect the full ladder [Packet §3].

### 2. Ping Field Set (Carried vs. Omitted Relative to Site Card)

| Included in Discord Ping | Omitted Relative to Site Card |
|---|---|
| Governance Tag: [FORWARD SHADOW · UNGRADED] + LADDER [Packet §3] | Interactive RungPillStrip and all non-qualifying rungs [Packet §3, §6 Q4] |
| Headline: Player name + qualifying rung (e.g., 5+ Threes / Over 4.5 [Packet §2, §3]) | Survival probability curve ([speak_lo, speak_hi], ≤ 1.5 SDs) & discrete step strip [Packet §3] |
| Main-Line Anchor: Main: Open X → Now Y [Packet §3] | Full BookComparisonBars beyond top 3 sportsbooks [Packet §2, §3] |
| Top-3 Ranked Sportsbooks: Best decimal payout first (from per-book prices [Packet §2, §4]) | Flat rung plateau tags & placeholder-cap hidden counts [Packet §3] |
| Pricing Block: Consensus Fair (prob + fair odds [Packet §4]), Gate floor (+5.0% / +2.5%) (Q2), Shadow EV @ Best (%, derived) | Standalone Novig row and Novig available size [Packet §5] (Q6, Q7) |
| Verification Line: Ref books: N (2-sided) · Disp: 0.0XX (cons_disp [Packet §4]) · Rung Vig: X.X% [Packet §3] | Units / Kelly sizing [Packet §3, §6 Q3] |
| Model Context: Proj: <mean> (80%: <proj_p10>–<proj_p90>) [Packet §4] | Projected minutes & position [Packet §4], outbound sportsbook URLs (Q7) |
| Optional Sibling Line: Up to 2 [Argon estimate — basis: readability cap] additional qualifying rungs | Hit-rate, L5/L10, streak, or recent-form text [Packet §3] |
| Footer: Matchup + tip context [Packet §2, §3] + /edge Inspector deep-link [Packet §3] | Headshot / full visual shell assets (not load-bearing in Discord) |

### 3. Permitted vs. Prohibited Claims Under Forward Shadow (Through Dec 13, 2026 [Packet §3])

May claim (factual telemetry only): Observed sportsbook prices and rank order; exact-rung Consensus Fair probability/odds; two-sided ref-book count (≥ 4), cons_disp (≤ 0.06), and Rung Vig: X.X%; main-line open-to-now movement; model projection mean and [proj_p10, proj_p90]; and numeric Shadow EV + Gate floor strictly paired with FORWARD SHADOW · UNGRADED (Judgment: Dec 13, 2026) [Packet §3, §4].

Must NEVER claim: Zero "pick", "play", "recommended", "mispriced", "verified edge", or "official" phrasing [Packet §3]; zero Kelly/unit stake amounts [Packet §3, §6 Q3]; zero hit-rate, streak, or recent-form copy [Packet §3]; zero implied endorsement of Novig alt ladders [Packet §5].

### 4. Ordering When Multiple Ladders Alert in the Same Window

Sort qualifying (game, player, stat) ladders deterministically by: Highest qualifying rung Net EV % descending (matches site feed sort [Packet §3]). Tie-break 1: Soonest tip/commence time ascending [Argon estimate — basis: aligns with RUL-20261116 soonest-kickoff urgency ordering]. Tie-break 2: n_two_sided_ref_books descending, then cons_disp ascending [Argon estimate — basis: prioritizes deeper, tighter consensus on equal-EV ties]. If more than 3 [Argon estimate — basis: prevents multi-embed channel spam on peak slates] ladders qualify in the same alert window, post the top 3 [Argon estimate — basis: scan ceiling] as individual embeds in the order above and collapse remaining qualifying ladders into 1 [Argon estimate — basis: single overflow digest] compact summary embed linking to the site feed.

## Q5. Grouping and Ordering Grammar

Verdict: Confirm RUL-20261116's grouping, intra-card rung order, and feed-level card order unchanged; adopt AMP's "rank by best price" only inside per-rung book bars and the Discord top-3 block.

Confirmed RUL-20261116 grammar (unchanged [Packet §3]): Card grouping: One grouped LadderCard per (game, player, stat) [Packet §3]. Intra-card rung pills (RungPillStrip): Ascending line order (3+, 4+, 5+, 6+ or ascending yards), defaulting to the highest-EV qualifying rung [Packet §3]. On MARKET LADDER cards (where EV is suppressed [Packet §3]), default to the rung with the highest two-sided ref-book count, tie-breaking to the rung nearest the main line [Argon estimate — basis: deterministic non-EV fallback]. Across-feed card order: VERIFIED DISLOCATION cards pinned first sorted by Net EV % descending, followed by MARKET LADDER cards sorted by two-sided book count descending [Packet §3].

Exact home for "rank by best price" ([Packet §2]): Inside BookComparisonBars for the selected rung (Site Card & /edge Inspector): Rank active sportsbooks by decimal payout descending (best price at the top, visually echoing AMP's ranked top-3 list [Packet §2]), breaking ties by freshest quote timestamp first [Argon estimate — basis: minimizes stale-quote priority]. Demote stale (Unmoved since open) bars and muted exchange rows (Novig · Exchange · Depth n/a) below active sportsbooks or visually badge them so they cannot masquerade as actionable top-price entries. Inside the Discord Ping's top-3 sportsbook block [Packet §2]: Strictly decimal payout descending for the alerted qualifying rung.

Where "rank by best price" is prohibited: Never use raw best price to order rungs inside a card (breaks ascending-line scan and EV-default logic [Packet §3]) and never use it to order cards across the feed (turns the feed into a raw longshot list instead of a dislocation-ranked feed [Packet §3]).

## Q6. The Novig Line Without Size

Ruling: Do NOT render a standalone "Novig line" callout row (per AMP §2) on any surface today. [REVISION OF RUL-20261116: tightens Novig Research/Inspector badge from "Novig Exchange Shape · Uncorroborated" [Packet §3] to "Novig Exchange Shape · Uncorroborated · Depth n/a" [Packet §5]; also bars Novig as hero best-price EV trigger in VERIFIED DISLOCATION and Discord pings.]

| Surface / Card State | Show Novig Price Row? | Placement & Mandatory Badge | Claims Permitted |
|---|---|---|---|
| Action-Grade Default Feed (VERIFIED DISLOCATION) | Peer bar only (never standalone callout; never hero best-price EV trigger) | Inside BookComparisonBars only when the rung independently passes ≥ 4 external two-sided ref books and cons_disp ≤ 0.06 [Packet §3, §4], muted and badged Novig · Exchange · Depth n/a. | Raw price comparison only. May not generate a card's headline Net EV badge or qualify a ladder into the default feed on its own. |
| Research Toggle (All Ladders (Research) — MARKET LADDER) | Yes (peer bar / exchange ladder) | Inside BookComparisonBars (and on Novig-only deep two-sided ladders [Packet §3]), badged Novig Exchange Shape · Uncorroborated · Depth n/a. | Raw prices, Rung Vig: X.X%, and peer payout bars only. Zero Net EV, zero Edge, zero Gate floor / Playable-to claims [Packet §3]. |
| /edge Cockpit Inspector (MARKET LADDER when ≥ 2 rungs [Packet §3]) | Yes (peer bar / full ladder) | Inside BookComparisonBars, badged Novig · Exchange · Depth n/a (or Novig Exchange Shape · Uncorroborated · Depth n/a when < 4 ref books [Packet §3]). | Raw prices and Rung Vig: X.X% only; < 4-ref-book rungs carry N/4 ref books · Prices only [Packet §3]. |
| Discord Ping | No — omit completely | Excluded from both standalone slots and Top-3 sportsbooks. | None. |

Handling the NHL SOG +180..+220 watch cell (+65.0%, n=20 [Packet §5]): Do not carve out an exception or badge this cell as validated. Section 5 explicitly classifies it as a watch cell, not a validated lane [Packet §5], while RES-10's replication (+30.4% [+4.1, +55.3], n=190 [Packet §5]) was measured on the independent Action Network panel rather than depth-verified Novig fills. Any NHL SOG milestone ladder that independently clears ≥ 4 external two-sided ref books on retail sportsbooks already qualifies on its own merits without invoking Novig.

## Q7. Data Asks (Explicitly Decoupled from Q1–Q6)

Every reference element from §2 (and noted gap from §4) that requires data our served payload does not emit today is listed below. Nothing in Q1–Q6 depends on these items.

| Missing Element | Required Pipeline / Producer | Worth Building? | Rationale (Inside ~30% [Packet §1] Site-Work Cap) |
|---|---|---|---|
| 1. Projected Minutes [Packet §2, §4] | Upstream sport projection pipelines (NBA minutes / NHL expected TOI) joined into the shared prop row builder [Packet §4] as a nullable numeric field (null for NFL where minutes do not apply). (Exact producer module paths [Unverified — not in packet].) | YES — Post-v1 (Medium-High Value) | High signal-to-noise context alongside projection mean and [proj_p10, proj_p90] [Packet §4]; tiny UI surface (one token in card footer and ping context line), respecting the site-work cap. Non-blocking for v1. |
| 2. Novig Available Size (Resting Dollar Depth) [Packet §2, §5] | Novig market-data ingestion pipeline capturing L1/top-of-book resting bid/ask size per exact rung from Novig's exchange book ([Packet §5]), propagated through the row builder onto Novig per-book quote entries. | NO for ladder cards today — DEFER | LAD-04 returned NO for every stat on Novig alt rungs (−14.0% rebounds, −18.4% NHL SOG, −10.9% points, −0.5% threes, −17.7% assists [Packet §5]). Building depth plumbing purely to display a dead alt-ladder venue is negative ROI; only surface if main-line Novig execution depth instrumentation supplies it at near-zero marginal cost or a Novig ladder lane later validates. |
| 3. Outbound Sportsbook "Bet Now" Deep-Link URLs [Packet §2] (not verified in §4 [Unverified — not in packet]) | Odds-ingestion adapter preserving per-book/per-outcome bet-slip URLs from upstream odds feeds (if supplied [Unverified — not in packet]) and exposing them alongside per-book prices [Packet §4]. | CONDITIONAL (Pass-Through Only) | Yes only if the upstream feed already returns clean deep links requiring a trivial pass-through; No if it requires new affiliate/redirect plumbing, deep-link maintenance, or material site work (would breach the ~30% site cap). /edge Cockpit Inspector deep-links [Packet §3] cover v1 cleanly. |
| 4. Player Position (noted absent [Packet §4]; not in AMP §2) | Roster/player-metadata join in the shared row builder [Packet §4]. | NO — Omit | Not required by AMP's reference [Packet §2] or RUL-20261116's LadderCard [Packet §3]; zero incremental decision value on ladder cards. |
| 5. MLB Ladder Card Fields (out of scope [Packet §4]) | MLB adapter update to populate blend, books, EV, and proj_p10 / proj_p90 percentiles [Packet §4]. | DEFER (Out of Scope [Packet §4]) | Tracked separately under MLB adapter unification; keep MLB excluded from LadderCard and Discord ladder pings until fields populate [Packet §4]. |

No specification in Q1–Q6 relies on any item above; both the site LadderCard and Discord ladder ping can be built strictly on verified §3–§4 fields once authorized.
