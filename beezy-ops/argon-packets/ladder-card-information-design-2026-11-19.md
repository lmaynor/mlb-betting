# Packet — Ladder card information design: site card and Discord ping

Consult date: Nov 19, 2026. Reviewer: Argon/Neon (web lane). Please hold until you have the complete packet; it is a single message.

## Labeling discipline (standing, agreed Nov 18)

Label every number in your answer one of three ways: traced to this packet by section, "[Argon estimate — basis: ...]", or "[Unverified — not in packet]". An unlabeled number is treated as unverified on our side. If your answer changes any value, threshold, or default from a prior ruling of yours (the card taxonomy, RUL-20261116, in particular), tag it inline [REVISION OF ...] with old value, new value, and basis, and add a Supersedes/Revisions block at the top of the ruling. Stack references (file paths, payload fields, endpoints) that are not in this packet will be treated as unverified until checked against the repo — please do not invent payload fields.

## 1. The decision this consult informs

On Nov 18, 2026 Luc shared a competitor's ladder alert as the information-design reference for our ladder cards and Discord output, with the note that **the information set is the key takeaway**. We need a field-by-field ladder card spec — site card and Discord ping versions — mapped strictly to fields our payload actually emits today, with anything requiring new data listed separately as data asks. This is a design consult; no build is authorized by it, and site work is capped at ~30% of build effort under standing direction.

## 2. The reference (described in full; you cannot see the photo)

AMP Analytics' "Ladders Bot" Discord ping, for a single player ladder (Luguentz Dort, 5+ Threes, ATL @ OKC):

- **Header:** player name, the milestone ("5+ Threes"), and a "Ladder" label.
- **Ranked book prices, top 3**, each with a "Bet now" link: e.g. FanDuel +600, DraftKings +550, BetMGM +550 (the ranking is by price, best first).
- **Novig line:** the Novig price **with available size** (the dollar amount resting at that price).
- **"Playable to"**: the worst price at which the play is still +EV (a floor price for the reader).
- **Model Prob / fair price**: the model's probability and its fair odds.
- **EV at best price**: the edge percentage at the best available price.
- **Units**: a recommended stake size in units.
- **Projection + minutes**: the player's projected stat and projected minutes.
- **Footer:** the game (teams, presumably tip context).

## 3. Binding constraints — the taxonomy (RUL-20261116, your ruling)

- **LadderCard is its own grouped component**, keyed (game, player, stat); rungs are NOT folded into PropCard's 80% projection strip and NOT exploded into one card per rung. It reuses the PropCard shell's header elements (headshot with grey-silhouette fallback, team logo, book marks) and BookComparisonBars, but keeps its own body: MainLineAnchor + interactive RungPillStrip + evidence strip + RungVigBadge.
- **Rung presentation:** interactive rung selector pills in ascending line order, defaulting to the highest-EV qualifying rung; main-line movement anchor in the subheader (Main: Open → Now) is mandatory; placeholder caps (≤ −5000 or ≥ +10000) excluded from the pill strip; consecutive identical-price plateau rungs carry a "Flat rung" tag.
- **Evidence element by stat type:** continuous yardage — survival probability strip P(Over) across rungs drawn strictly within [speak_lo, speak_hi] and ≤ 1.5 model SDs, plus per-book comparison bars for the selected rung and a mandatory "Rung Vig: X.X%" pill; discrete counts (which includes threes milestones) — a discrete integer step strip (no smooth curve), plus per-book bars.
- **Admission, action-grade default feed:** VERIFIED DISLOCATION only — at least one rung with n_two_sided_ref_books ≥ 4 at that exact line, disp ≤ 0.06, fresh consensus (≤ 30m board / ≤ 15m live), not flagged Unmoved since open, not a placeholder cap, Net EV ≥ +2.5% (yards) / ≥ +5.0% (counts). The "All Ladders (Research)" toggle widens to MARKET LADDER cards (2–3 two-sided books, or Novig deep two-sided ladders badged "Novig Exchange Shape · Uncorroborated") showing raw prices, Rung Vig, and peer payout bars with **zero Net EV or Edge claims**.
- **Inline inspector:** the /edge Cockpit Inspector opens a player's full ladder in MARKET LADDER state whenever ≥ 2 rungs exist, suppressing EV/Edge claims on any rung with < 4 two-sided ref books ("N/4 ref books · Prices only"). Cards deep-link the /edge inspector.
- **Milestones:** multi-rung threshold ladders (3+/4+/5+/6+) render as discrete threshold pills inside LadderCard (a 5+ threshold is Over 4.5). Standalone one-sided milestones are directory-only: no card on main boards, no fair price or EV claims ever.
- **Copy rules:** zero hit-rate / streak / recent-form text anywhere; no "pick / recommended / mispriced / verified edge" language on anything in forward shadow (FORWARD SHADOW · UNGRADED governance applies to consensus/distribution pops until the Dec 13, 2026 judgment).

## 4. Verified payload facts (repo-checked; do not assume beyond these)

- All prop sports share **one row builder** stamping **proj_p10 / proj_p90** on every row; the served row also carries the projection mean, our fair probability/price, per-book prices, consensus fields, and a dispersion field (cons_disp).
- The live payload carries **NO projected minutes and NO position**. Nothing may be invented to fill those slots.
- NHL carries every card field the taxonomy requires; **MLB does not work for cards** (its adapter nulls blend/books/EV and never sets percentiles) — MLB is out of scope for this spec.
- The layout parameter is `?layout=` (`?view=` already means props-vs-games). No net-new top-level routes.

## 5. Novig alt-ladder state (measured; from LAD-04, Nov 16, 2026)

Alt-rung model-distribution tests on Novig rungs (banked Oct 16 – Nov 15, 2026) returned **NO for every stat**: NBA rebounds pooled −14.0% (the +2 rung −37.0%, tail overprediction +7.1pp); NHL SOG −18.4% pooled; NBA points −10.9%; threes −0.5%; assists control −17.7%. **The lone live cell: NHL SOG in the +180..+220 price vicinity at the 5pp gate, +65.0% on n=20** — a watch cell, not a validated lane. Separately, on the independent Action Network panel, RES-10's NHL SOG milestone-Yes family replicated the LAD-04 carry-in at its 5pp gate (pooled +30.4% [+4.1, +55.3], n=190). Novig prevents RFQ through its API (Luc, Nov 16) — irrelevant to display, but Novig **available size** (resting depth) is not a field in our served payload.

## 6. Questions

Q1. **Field-by-field mapping.** Produce the ladder card spec as a table: each reference element from §2 → our disposition (serve today / serve derived / omit / data ask), naming the payload field or derivation for each "serve" row. Cover at minimum: ranked top-3 book prices with outbound links; Novig price; Novig available size; "Playable to"; Model Prob / fair price; EV at best price; Units; projection; projected minutes; game footer.

Q2. **"Playable to" derivation.** Define it from our distribution: is it the price at which Net EV at the selected rung crosses zero under our fair, a gate-floor price (e.g., the price at the family's EV floor, +5.0% counts / +2.5% yards), or something else? Specify the exact computation, including which rung it attaches to when the selected rung changes, and how it renders when the current best price is already worse than playable-to.

Q3. **Units.** The reference shows a stake in units. Our sizing doctrine is fractional Kelly on the blended fair. Should the card show a Kelly-derived unit figure at all in the action-grade state, show it only in the inspector, or omit it? Reconcile with the taxonomy's ban on Kelly sizing claims for forward-shadow content.

Q4. **Discord ping vs site card.** Specify the ping's field set separately: what the ping carries (it is a one-shot alert, not an interactive card — no rung pills), what it omits relative to the site card, how many rungs a ping shows (the qualifying rung only, or the full ladder compressed), and what the ping may claim while ladder content sits under forward-shadow governance. Include the ping's ordering when multiple ladders alert in the same window.

Q5. **Grouping and ordering grammar.** Confirm or revise the taxonomy's grammar for this design: rungs ascending inside the card with default = highest-EV qualifying rung; cards ordered VERIFIED DISLOCATION first (Net EV desc) then MARKET LADDER (two-sided book count desc). Does the reference's simpler "rank by best price" ordering have any place — e.g., inside the per-rung book bars — and where exactly?

Q6. **The Novig line without size.** Given Novig size is not in our payload and Novig ladders measured dead except the SOG +200-vicinity watch cell: should the card show a Novig price row at all today? If yes, in which states (action-grade, research, inspector) and badged how, so the display does not imply a validated Novig ladder lane?

Q7. **Data asks.** List, separately and explicitly, every reference element that requires data we do not emit — projected minutes is the known one; Novig resting size is another — each with: what pipeline would have to produce it, and whether you judge it worth building. Nothing in Q1–Q6 may silently depend on these.
