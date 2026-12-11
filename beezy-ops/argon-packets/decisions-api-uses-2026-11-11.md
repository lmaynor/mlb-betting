# ARGON CONSULT — Decisions API uses across beezy (Nov 11, 2026)

## SEND TEXT (send verbatim with this file attached)

Attached is a list of 15 candidate uses for Google's Decisions API across the beezy project, with the API facts and our doctrine stated in the file. Item 1 (the chat sentinel classifier) is already adopted and smoke-tested live; evaluate items 2 through 15. For each: verdict KEEP, DEFER, or KILL, with your reasons in your usual format. Judge against the doctrine in the file: deterministic code beats a model where the signal is numeric; the market is the anchor; measurement before officials; cost is negligible at our volumes, so judge on value and risk, not price. Flag any item where the classifier would be grading its own homework, where a wrong probability could silently change a price or a published claim, or where the input text is adversarial by design. End with: your top 3 build order, anything we missed, and any item you would merge with another.

## API FACTS (verified from Google's docs Nov 11, 2026, plus one live smoke test)

- Decisions API, model gemini-decision-1 (v1beta). Typed questions over a shared input; returns calibrated probabilities + a confidence per question; generates ZERO text tokens.
- Question types: noul (yes/no probability, 0.01–0.99), choice (picked option + full probability distribution over 2–255 options), score (probability-weighted rating over 2–255 ordered rubric levels).
- One call = shared input + up to 1,000 questions, all scored in one forward pass, questions isolated from each other; latency nearly flat in question count (vendor claim; our single cold call via a proxied VM took 12.9s end to end, not a benchmark).
- Input billed ONCE per call regardless of question count. Paid tier $0.10 per 1M input tokens; output always 0 tokens. Context window 262,144 tokens across input + questions. Input modalities: text, image, audio, video, PDF.
- Auth: a Gemini API key we already hold in Secret Manager. Smoke test (Nov 11): the key called the production endpoint with a synthetic rule/state-anomaly chat window and three questions (one of each type): noul 0.96, choice rule_state 0.73 (ordinary 0.02), score 2.64/3; 539 input tokens, ~$0.00005.
- Paid tier: content NOT used to improve Google's products. Free tier exists but allows training use; we use paid.

## STANDING DOCTRINE (do not relitigate)

- beezy.fyi: pre-launch quant sports-betting analytics; models are market-anchored residual systems; the market (de-vigged multi-book consensus) is the anchor and standalone models have repeatedly failed to beat it.
- Officials (published picks) are gated by measured evidence; measurement infrastructure (CLV banking) outranks new model surfaces.
- Deterministic code owns numeric signals. A probabilistic text classifier is proposed ONLY where the input is prose or images that code cannot consume today.
- No new paid sources as a budget rule; this API's cost at our volumes is pennies/day, inside existing spend.
- A Decisions probability must never flow directly into a price or a published claim without a downstream deterministic gate.
- Classifiers in this stack are never autonomous decision-makers; a human or a deterministic gate acts on the probability.

## THE 15 CANDIDATES

1. **Chat sentinel classifier — ADOPTED, not under review.** Kalshi event-chat windows promoted by a deterministic prefilter: noul (recorded state may be wrong), choice (anomaly class: rule/state, injury, weather, ordinary, other), score (severity). Replaces the planned Jev leg; same adapter contract.

2. **Starter confirmation reconciliation (NHL saves).** The saves hardening requires starters dual-confirmed (RotoWire Confirmed AND ESPN not scratched); the ESPN side is a fail-closed stub today. Proposal: noul over the paired reports per goalie — "do these reports agree this goaltender starts?" Disagreement stays fail-closed.

3. **Scratch/status extraction.** Replace keyword parsing of RotoWire/ESPN blurbs with a choice per blurb: confirmed / questionable / scratched-out / no change, each with probability. Consumed by prop availability and board stamping.

4. **Weather-bot forecast classifier.** The Kalshi Chicago high-temp bot reads NWS forecast discussions (prose). noul: guidance shifting warmer vs prior cycle; score: forecaster confidence. Same adapter family as item 1; the bot's current design names Jev for this leg.

5. **Game-day weather severity for outdoor totals.** Score rubric over forecast text (wind/precip/cold, ordered levels) as a typed input to the NFL totals weather layer, vs today's hand-coded thresholds over raw numeric fields.

6. **News-wire relevance gate.** noul stage-1 over the ESPN/RotoWire wire: "does this item affect any market we currently price?" Upstream of items 2/3/7; replaces per-sport keyword lexicons.

7. **Injury return-timeline scoring.** Score rubric over beat-reporter text (this week / 1–2 weeks / extended) as an availability prior for prop pricing and injured-player handling in the discovery screen. Today these windows are hand-estimated and have decided real pricing calls.

8. **Social draft compliance gate.** Choice over drafted @Beezy_fyi posts: compliant / banned trend-streak-recent-form language / claim the graded ledger does not support. Posting stays manual; this grades drafts only.

9. **Pick-explanation support check.** noul over each generated pick explanation vs the model output it cites: "is every named factor present in the model output?" Guards the public ledger's credibility against invented rationale.

10. **Support and Discord triage.** Choice routing + score urgency over support mail and Discord messages (billing / access / data question / bug report / abuse / picks request). Goal: bug reports surface same-day; humans stop reading everything.

11. **Screenshot and bet-slip verification (multimodal).** noul set over book screenshots and submitted slips: all legs present? slip total matches leg prices? ticket implies a correlation charge vs the leg product? Feeds a parlay-dispersion view (per-book ticket comparison). Nothing else in the stack reads images.

12. **Promo and boost fine-print grading.** Score over book promo terms (value after caps, opt-in traps, expiry, restrictions) for a subscriber-facing promo screen.

13. **Book settlement-rules divergence check.** noul over each book's prop settlement text: does this book grade differently from the consensus assumption (OT included, must-start, stat source)? Divergence silently corrupts cross-book fairs and CLV grading; checked by hand today, if at all.

14. **Kalshi settlement-source check.** noul over Kalshi market rules: could this market settle on a source/timestamp/definition diverging from the book consensus it is priced against? A named pickoff surface for any Kalshi seat.

15. **Feed-incident classification.** Choice over job log windows: auth failure / rate limit / upstream outage / schema break / healthy, attached to ops alerts. Motivating incident: our BestBook crawler's session bootstrap has failed since Nov 9, 2026, silently, unclassified.

## WHAT WE NEED BACK

Per item 2–15: KEEP / DEFER / KILL + reasons. Then: top 3 build order across the KEEPs, any mergers, anything missed. If you judge an item's probability output too unreliable for its proposed consumer, say what validation fixture or threshold would make it acceptable, or kill it outright.
