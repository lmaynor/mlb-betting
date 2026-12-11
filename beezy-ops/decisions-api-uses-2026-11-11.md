# 15 ways to use the Decisions API in beezy — Nov 11, 2026

**The API:** Google Decisions API, model `gemini-decision-1`. Typed questions over a shared input, answered with calibrated probabilities and a confidence score, zero generated text. Three question types: `noul` (yes/no probability), `choice` (one option + full probability distribution), `score` (probability-weighted rubric rating). One call carries the shared input plus up to 1,000 questions, scored in one forward pass; the input is billed once regardless of question count. Paid tier: $0.10 per 1M input tokens, output always 0 tokens. Context window 262,144 tokens. Input can be text, image, audio, video, or PDF. Auth: the `gemini-api-key` already in Secret Manager (smoke-tested live Nov 11, 2026).

**Why it fits this project:** every item below is a place where the stack currently either (a) parses text with brittle keyword/lexicon rules, (b) waits on a human to read something, or (c) cannot consume the input at all (images). Where the signal is numeric and already in code, a classifier adds nothing and none of these propose that.

---

**1. Chat sentinel classifier — ADOPTED Nov 11, 2026.**
Kalshi event-chat windows promoted by the deterministic prefilter get one call: `noul` "does this window indicate the recorded game state may be wrong?", `choice` for anomaly class (rule/state, injury, weather, ordinary, other), `score` for severity. Smoke test on a synthetic rule/state window: 0.96 / rule_state 0.73 / severity 2.64 of 3, 539 input tokens. This is the Jev slot; the adapter contract (Choice/Noul/Score) is unchanged.

**2. Starter confirmation reconciliation (saves pack).**
The D1 saves hardening requires a dual-confirmed starter gate (RotoWire Confirmed AND ESPN not scratched); the ESPN side is currently a fail-closed stub because no fetcher/reconciliation exists. A `noul` over the paired reports for a goalie ("do these two reports agree this goaltender starts tonight?") is the reconciliation layer: disagreement stays fail-closed, agreement stamps the row.

**3. Scratch and status extraction from news blurbs.**
Replace keyword parsing of RotoWire/ESPN player blurbs with a `choice` per blurb: confirmed starter / questionable / scratched or out / no status change, each with a probability. Prop availability and board stamping consume typed statuses instead of regex hits.

**4. Weather-bot forecast-discussion classifier.**
The Kalshi Chicago high-temperature bot (Jev-powered by design) reads NWS forecast discussions, which are prose. `noul` "does this discussion describe guidance shifting warmer than the previous cycle?" plus a `score` for forecaster confidence gives the bot a typed read of the text forecasters actually argue in, on the same adapter contract as item 1.

**5. Game-day weather severity for outdoor totals.**
`score` rubric over forecast text for outdoor NFL games (wind, precipitation, cold severity in ordered levels) as a typed input to the totals weather layer, instead of hand-coded thresholds over raw numeric fields that miss what the discussion text knows (timing of a front, gusts vs sustained wind).

**6. News-wire relevance gate.**
A `noul` stage-1 over the ESPN/RotoWire wire: "does this item affect any market we currently price?" Cheap first pass upstream of items 2, 3, and 7, replacing per-sport keyword lexicons. Same doctrine as the sentinel: lexicons cannot enumerate what matters; a typed probability can rank it.

**7. Injury return-timeline scoring.**
`score` rubric over beat-reporter text (returns this week / 1–2 weeks / extended absence) as an availability prior for prop pricing and for handling injured players in the discovery screen, where today return windows are hand-estimated (the Nov 10 McMillan/Adams repricing turned on exactly this number).

**8. Social draft compliance gate.**
`choice` over drafted @Beezy_fyi posts: compliant / contains banned trend, streak, or recent-form language / asserts a claim our graded ledger does not support. Mechanical enforcement of the standing copy rules before anything is posted. Posting stays manual; this only grades drafts.

**9. Pick-explanation support check.**
`noul` over each generated pick explanation against the model output it cites: "is every factor named in this explanation present in the model output provided?" The public graded ledger is the product's credibility; an explanation that invents a factor is a silent liability.

**10. Support and Discord triage.**
`choice` routing plus `score` urgency over hello@/support@ mail and Discord messages: billing / access / data question / bug report / abuse / picks request. Bug reports surface same-day instead of sitting in a channel; picks requests get deflected by the confidence threshold, not by a human reading everything.

**11. Screenshot and bet-slip verification (multimodal).**
`noul` set over book screenshots and submitted bet slips: all legs present? does the slip total match the displayed leg prices? does this book's ticket show a correlation charge versus the leg product? Feeds the parlay-dispersion view (the Locktopus-style card) and any subscriber-submitted slip checking. Nothing else in the stack can read an image; this is the API's one capability with no in-house substitute.

**12. Promo and boost fine-print grading.**
`score` over book promo terms (true value after wagering caps, opt-in traps, expiry, market restrictions) for a subscriber-facing promo screen. Promo terms are prose designed to be misread; a rubric score with the criteria spelled out is the honest summary.

**13. Book settlement-rules divergence check.**
`noul` over each book's prop settlement text: "does this book grade this prop differently from the consensus assumption (overtime included, must-start rule, official stat source)?" A book that settles differently silently corrupts cross-book fairs and CLV grading; today this is checked by hand, if at all.

**14. Kalshi settlement-source check.**
`noul` over Kalshi market rules text: "could this market settle on a source, timestamp, or definition that diverges from the book consensus it is priced against?" Settlement divergence is a named pickoff surface for any Kalshi seat and the same divergence class the sentinel hunts in chat.

**15. Feed-incident classification.**
`choice` over job log windows: auth failure / rate limit / upstream outage / schema break / healthy, to route ops alerts with a probable cause attached. Motivating incident: the BestBook bootstrap has been failing since Nov 9, 2026 with no alert and no classification; the first diagnostic step is always a human reading logs.

---

**Cost shape, all items:** sentinel-scale volumes are pennies per day (a full three-question window classification cost ~$0.00005 in the smoke test). The paid tier does not use content to improve Google's products; the free tier may, so paid is the standing choice.

**Known limits:** probabilities are claimed calibrated by Google but are unvalidated on our fixtures until each use is measured; one cold call through the VM proxy took 12.9s (not a benchmark; fine for minute-scale pipelines, disqualifying for anything latency-critical). No item here puts a Decisions probability directly into a price without a downstream gate.
