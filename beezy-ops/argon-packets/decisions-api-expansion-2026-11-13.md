# ARGON CONSULT — Expanding the Gemini Decisions-API routes (Nov 13, 2026)

## SEND TEXT

Question for the notebook: on November 11 you adjudicated 15 proposed uses for Google's Decisions API. You kept seven, folded into Builds #1-#4; you killed three; and you deferred four with named preconditions. None of the four builds is built yet. Luc's direction tonight (Nov 13, 2026, ~00:08 CT): "And push our Gemini decisions routes for anything else we can dream on."

So this packet asks three things. First, re-argue the four deferred uses against what has actually changed since November 11, with the honest cases included: two of them have not changed at all, and one has changed against itself. Second, judge six new candidate routes dreamed out of the live workstreams: the ladder sink, the product-alignment program, the SGP line-mate build, the NBC prose corpus, the public record, and the paper executor. Third, rule on sequencing against a known dependency: the repo's Decisions client shipped with the wrong request envelope, the fix exists only in open PR #243, and every route built on that client inherits the bug until it merges.

Judge against the standing doctrine, which is not up for relitigation: deterministic code owns numeric signals; the market is the anchor; measurement before officials; a Decisions probability never flows directly into a price or a published claim without a deterministic gate; one batched Decisions call per job run, hard 20-second timeout, fail closed. Cost is not the constraint: the paid tier is $0.10 per 1M input tokens, input billed once per call, output always zero tokens, 262k context, key already held as the `gemini-api-key` secret. At our volumes every route in this packet costs cents per day or less. Judge on value, risk, and evidence.

For every use, old and new, give a verdict in exactly this form: **ADOPT** (state standalone, as a merge into a named existing build, or shadow-only), **DEFER** (name the missing evidence and the trigger that reopens it), or **KILL**. If a probability output is too unreliable for its proposed consumer, say what fixture or threshold would make it acceptable, or kill it outright.

---

## 0. Facts and dependencies (verified, not under review)

**The API.** Decisions API, model `gemini-decision-1`. Typed questions over a shared input: `noul` (yes/no probability), `choice` (distribution over options), `score` (rubric levels). One call carries up to 1,000 isolated questions over one shared context. It generates zero text tokens; it cannot write, extract free text, or do arithmetic. Anything a route needs in structured form must arrive as a question, and anything numeric must be computed by deterministic code before or after the call.

**The November 11 verdicts.** KEEP: item 2 (starter confirmation reconciliation), item 3 (scratch/status extraction), item 4 (weather-bot forecast classifier), item 8 (social draft compliance gate), item 9 (pick-explanation support check), item 13 (book settlement-rules divergence), item 14 (Kalshi settlement-source check). KILL: item 5 (game-day weather severity from prose), item 6 (news-wire relevance gate), item 15 (feed-incident classification). DEFER: item 7 (injury return-timeline scoring), item 10 (support and Discord triage), item 11 (screenshot and bet-slip verification), item 12 (promo and boost fine-print grading). Verbatim record: `profitability/argon-decisions-api-uses-VERBATIM-2026-11-11.md`.

**The unbuilt builds.** Build #1, SettlementRulesAuditor (`ev/settlement_auditor.py`): items 13+14. Build #2, PlayerAvailabilityClassifier (`ev/decisions_availability.py`): items 2+3. Build #3, PublicationComplianceGate (`mlb_core/alerts/compliance_gate.py`): items 8+9. Build #4: item 4, the weather-bot forecast classifier, reusing the sentinel adapter. Your November 11 "what you missed" items, official injury-report PDF ingestion and entity-alias disambiguation, are tracked separately in our backlog; they are not re-proposed in this packet.

**The client dependency.** The Decisions client shipped in PR #231 sent `{"model", "context", "questions": [...]}` and parsed `answers` as a list. The live API takes `{"model", "input", "questions": {"<id>": {...}}}` and returns `answers` as a map keyed by question id. The shipped client was rejected with HTTP 400 ("Unknown parameter 'context'"). PR #243 fixes the envelope, aligns the band criteria text, and is proven live: three NBC smoke cases returned real classifications with full distributions, each call inside the 20-second timeout. PR #243 is open, stacked on PR #242, unmerged. The November 11 sentinel smoke was unaffected (it used its own request construction). **Until #243 merges, any new route built on the repo client inherits a client that cannot complete a call.** Design, fixture, and shadow-logging work that does not call the client is not blocked by this; say in your sequencing answer whether you judge that distinction real.

**Program state the new candidates draw on.**

- **Ladder sink (live, Nov 12).** Rung-level quotes extracted every 15 minutes from the raw ParlayAPI payloads the NFL sweep already saves: 182,985 rows, Oct 4 to Nov 12, 2026, 74 games, 618 players, 2,913 (player, game, stat) groups; 44.6% two-sided. Dirt measured in the sink: `player_id` null on 100% of rows (joins run on normalized names), the sink's `alt` flag false on 100% of rows (it carries no signal), Novig placeholder cap prices (-99900 on 993 rows), plateau rungs in 16.1% of multi-rung snapshots, non-monotonic mid-ladder curves. A separate consult on the ladders tab itself is already in front of you; this packet does not ask you to re-rule the tab.
- **Product alignment (audited Nov 12-13).** The canonical information architecture already exists in code (`beezy-vip/lib/ia.ts`: five questions, five sections; "Picks is the tracked, graded record; unvalidated estimates live in the Scanner"). Tonight's audit measured the drift: Top Signals has no record of its own (it links to Graded History, which grades the Daily Card, a different population); a winter official play on Top Signals wears an "Official play" chip beside the text "SHADOW - CALIBRATING, not tracked in the public results yet" while in fact being logged, paper-staked, and graded; the site's copy of the outlier gate omits the backend's dispersion ceiling because the served row carries no dispersion field; Results could not answer the Daily Card question at all until a Daily Picks filter was added in the pass. Populations now have one-sentence definitions (candidate, tracked pick, official play, +EV outlier) in the alignment map.
- **SGP line mates (diagnosed Nov 12, build authorized).** The NHL SGP proxy engine exists twice (Python and a TypeScript port). Its "LINEMATE PTS" archetype contains no line information: it sorts a team's skaters by individual P(1+ point) and pairs the top three. Traced live example: it paired Draisaitl with Hyman, who were not line mates. Nothing we bank records shared ice time; the missing input is per-game shift charts from an NHL stats API endpoint our code already calls for TOI splits. Luc approved the full build: suppress the false shapes first, bank shift charts, build a trailing-10-games 5v5 lines artifact, restrict both engines to real line mates. That build is in flight; no lines artifact exists yet.
- **NBC prose corpus and Arm T (machinery built, graded run gated).** The NBC Sports prose pull is the only corpus that can feed the Arm T graded run. At packet preparation the progress files showed 312 of 386 resolved players banked (72,985 records in the latest banked rows); a stage-1 merge at 185 players (40,782 records) is done, the backfill at 386 is not. The Arm T loader in PR #243 implements your Q4 input contract exactly (subject items primary, sentence-level mentions at 0.25x weight, zero subject items = abstain before any API call, run-time cleansing with per-case token logging) and its `--graded` mode mechanically refuses until the corpus reads 386/386.
- **Novig paper executor (live, still zero fills).** NFL: 45 plans across the pre-NHL runs, all rejected at the EV gate, zero orders. NHL wiring (PR #244, open) produced the first paper orders any run has sent: 8 signed orders, all NO_FILL, because the paper book held no fillable liquidity at those limits. The execution program still has no fill sample. Execution-adjacent proposals in this packet are priced with that fact in view.
- **The site remains pre-launch.** `PRE_LAUNCH` is still true in every sense that mattered to your November 11 deferrals: no subscriber volume, no support load, gating off.

---

## 1. The deferred four, re-argued

### D7 (was Item 7). Injury return-timeline scoring

**The use.** A `score` rubric over beat-reporter text (returns this week / 1-2 weeks / extended absence) as an availability prior for prop pricing and injured-player handling in the discovery screen. Today these windows are hand-estimated and have decided real pricing calls.

**Your defer reason, quoted.** "Beat-reporter injury timelines derive from coach pressers and team PR, which are adversarial by design." Precondition: "Run in read-only shadow mode for 60 days logging the score rubric against actual return dates and official T-60 injury PDFs (Direction 3 in our measurement roadmap) to prove calibration before letting it touch discovery or pricing."

**What has changed since Nov 11.**

- A graded measurement harness for exactly this kind of prose now exists. The Arm T machinery (PR #243) classifies workload bands from prose under your Q4 contract, with decision-time slicing, run-time cleansing, per-case token audit, and fail-closed abstention, and its bars are pre-registered (Q1: at least 10% relative and 0.4 min MAE improvement on the missed>=4 injury cohort, n>=150, log-loss prong with a date-clustered paired test). The graded run has not run; it is gated on the NBC corpus completing.
- The corpus that would feed a timeline shadow log is real and growing: NBC prose at 312/386 players at packet preparation, with full timestamps, pooled across teammates' pages by the loader. On Nov 11 the shadow log you demanded had no clean input source; now it has one, and the loader's decision-time discipline is the same discipline a shadow log needs (score frozen at decision time, never revised with hindsight).
- Two limits on that progress, stated honestly. First, Arm T's cohort and question are not this use: Arm T grades workload in the return game for the missed>=4 injury cohort at T-60. A multi-week return *timeline* for discovery/pricing is a different prediction, on a broader population, against a more adversarial text source. A passed Arm T grade would be evidence about prose classification in this stack, not calibration evidence for timeline scores. Second, your named comparison source, official T-60 injury PDFs, is still not ingested; the PDF ingestion item sits unbuilt in the backlog.

**What has not changed.** No 60-day shadow log has run. No usage backtest exists. Coach-speak is exactly as adversarial as it was on Nov 11. Nothing in tonight's product work (alignment, ladders, SGP) bears on this use at all.

**The specific proposal put to you.** Not adoption. A shadow start, built on the Arm T loader's slicing, logging timeline scores frozen at decision time against eventual return dates and, where the wire carries it, T-60 status, with no consumer in discovery or pricing. Question D7 in Section 3 asks whether that shadow, plus a passed Arm T grade if it comes, can discharge part of your 60-day precondition, or whether the timeline use stands or falls on its own full shadow regardless.

### D10 (was Item 10). Support and Discord triage

**The use.** `choice` routing plus `score` urgency over support mail and Discord messages (billing / access / data question / bug report / abuse / picks request), so bug reports surface same-day and humans stop reading everything.

**Your defer reason, quoted.** "Defer until PRE_LAUNCH flips to false and human triage exceeds 15 minutes/day." Flags: untrusted public Discord messages are adversarial input by design (prompt injection against urgency scores and the alert queue), and the deterministic antispam/automod already handles raid moderation.

**What has changed since Nov 11.** Nothing that touches either precondition, and this packet will not pretend otherwise. The site is still pre-launch. Support volume is still effectively zero; there is no human triage burden to relieve, let alone a measured 15 minutes per day. No sandboxing design for untrusted text has been written. Tonight's alignment work cuts, if anything, the other way: a meaningful share of early support questions would have been "what is this surface" questions, and the fix for those is the alignment itself, not a triage classifier in front of an empty inbox.

**The honest status.** Both of your triggers are absent and neither is close. The only question worth your ruling is whether this stays deferred against its named triggers or should be killed outright as a route we can simply re-propose if launch ever creates the load. Question D10 asks exactly that.

### D11 (was Item 11). Screenshot and bet-slip verification (multimodal)

**The use.** A `noul` set over book screenshots and user-submitted slips: all legs present? slip total matches leg prices? ticket implies a correlation charge versus the leg product? Intended to feed a parlay-dispersion view. Nothing else in the stack reads images.

**Your defer reason, quoted.** "gemini-decision-1 emits 0 text tokens; cannot extract raw odds without an OCR stage." Precondition: "Only build if paired with a structured OCR/extraction step first (where deterministic Python computes the independent-leg product vs. stated payout), using gemini-decision-1 solely for visual authenticity/tamper flags and leg-presence checks." You also flagged the input as adversarial: submitted slips are frequently doctored.

**What has changed since Nov 11.** Nothing on the load-bearing point. No OCR or extraction stage has been built, scoped, or spiked. No labeled set of genuine versus doctored slips exists. No intake surface exists: the site is pre-launch, there is no Discord/social slip flow at any volume, and the parlay-dispersion view this was meant to feed was never built either. The new workstreams (SGP proxies, ladders, Novig) all price from structured feeds; none produces or consumes an image.

**The honest status.** Your architectural objection stands untouched, and the consumer is as hypothetical as the input pipeline. As with D10, the live question is defer-versus-kill: whether the narrowed version you described (authenticity and leg-presence flags behind a future OCR stage) is worth keeping on the deferred list, or whether the whole use should be killed and re-proposed from zero if an OCR stage ever lands for another reason. Question D11 asks that.

### D12 (was Item 12). Promo and boost fine-print grading

**The use.** A `score` over book promo terms (value after caps, opt-in traps, expiry, restrictions) for a subscriber-facing promo screen.

**Your defer reason, quoted.** "Doctrine puts CLV measurement infrastructure ahead of new subscriber surfaces." And: "calculating the true value of a promo after max-wager caps, minimum odds legs, and site-credit vs. cash return is a deterministic math calculation... Prose classification is only useful for extracting structured restriction flags (is_bonus_bet_payout, requires_sgp, opt_in_required), which can wait until post-launch."

**What has changed since Nov 11.** One thing, and it cuts against the use. Your ruling pointed at the deterministic Boost EV calculator in `/tools` as the natural home for the math, with prose extraction feeding it flags. **The Tools tab was deleted tonight (PR #249, open): all seven tools routes, including the boost and odds calculators, are removed at Luc's direction ("unusable and not a feature").** The deterministic consumer your deferral assumed no longer exists as a site surface. What Luc parked for post-launch instead is a bet tracker that grades the user's own bets against closing lines; no promo screen is on any roadmap. Meanwhile your priority objection also stands unmet: the CLV banker (PR #221) is still open and unprovisioned, so the measurement infrastructure you ranked ahead of this surface is still not live.

**The honest status.** The use now lacks both of the things a deferral needs: a dated trigger and a surviving consumer. If it is ever revived, the only defensible shape is the one you specified, extraction-only restriction flags feeding a deterministic calculator that must exist first, never a holistic value score, and never a subscriber claim. Question D12 asks whether that conditional shape stays deferred against a named future consumer, or whether you kill the use now that its consumer has been deleted.

---

## 2. New candidate uses

Six candidates. Each is stated with the decision it makes, the inputs that actually exist at decision time, its fail-closed behavior, planning-estimate volume and cost at $0.10/1M input tokens, what it replaces or unblocks, and the measurement that would kill it. None duplicates a KEEP in Builds #1-#4. None resurrects a killed use: no candidate classifies numeric weather (item 5), no candidate is a model relevance pre-filter over the wire (every candidate consumes items a deterministic join has already matched; item 6), and no candidate classifies ops logs, HTTP codes, or job health (item 15).

### N1. Ladder raw-payload market-identity adjudicator

**Decision.** For book market labels in the raw ParlayAPI payloads that the deterministic parser cannot map with certainty, is this quote actually the canonical market (this player, this stat, this rung, this side, this scope), or should the row be quarantined?

**Why rules do it badly today.** The ladder sink's own measured dirt: the `alt` flag is false on 100% of rows, `player_id` is null on 100% of rows, and market identity rides on label strings that vary by book (milestone versus alternate phrasing, stat synonyms, scope words). The deterministic parser handles exact matches; the residue is label archaeology done by hand or silently misjoined.

**Inputs at decision time, all banked or generated by the extractor.** The raw payloads at `EVSweep/nfl_props/raw/{day}/` (the same objects the ladder extractor already reads), the extractor's ambiguity set (rows the parser flags with a named ambiguity reason: conflicting stat token, missing rung, unknown scope word, label variant), and a canonical taxonomy context (stat names, modal lines from the served odds board, scope definitions). Only the ambiguity set is ever sent; exact deterministic matches never touch the API.

**Questions.** Per ambiguous label: `choice` over canonical stat; `noul` that the label denotes the same player/stat/rung as the parser's best candidate; `choice` over scope where the label carries one (full game including overtime / regulation / period-scoped / unknown).

**Fail closed.** Any `noul` below 0.90, any scope of unknown on a row whose canonical market is scope-sensitive, or any disagreement between the stat choice and the parser candidate quarantines the row from the sink and from serving. The classifier never invents a mapping and never touches a price.

**Volume and cost.** Hourly batching (not per 15-minute extractor run): planning estimate 100-800 ambiguous labels on game days, 20k-60k input tokens per call, 24 calls/day worst case, roughly $0.05-$0.15/day, near zero on non-game days.

**Replaces / unblocks.** Hand label archaeology and silent misjoins in the sink that every future ladder surface and the eventual ladder pricing test will inherit.

**Kill criterion.** A hand-labeled fixture of at least 500 historical labels across books. Kill if false canonicalization exceeds 0.5%, if scope disagreement with hand labels exceeds 1%, or if the quarantine rate falls by less than 30% versus parser-only (i.e., it is not actually resolving the residue).

**Stated difference from the kills.** Not item 15: the input is market prose labels, not logs or status codes. Not Build #1: settlement rules are venue grading contracts read once per book; this is per-quote market identity at ingest.

### N2. Game-event state prose gate

**Decision.** Has a scheduled game's event state materially changed in prose (postponed, suspended, relocated, format changed, shortened) before the structured schedule feed catches up?

**Why rules do it badly today.** Schedule status is a structured field that lags exactly the events that matter: weather postponements, venue problems, league rulings. The prose (league and team items carried on the same wires we already consume) moves first, and today nothing reads it at the game level; the failure mode is a board, a Daily Card, or a paper executor serenely pricing a game that is not happening as scheduled.

**Inputs at decision time.** The active slate (game keys, teams, commence times) from the schedule and board files; game-level items from the RotoWire/ESPN wires after a deterministic slate join (team and game matching in code, never a model relevance pass); the schedule feed's own status field at decision time, supplied as context; the Novig executor's candidate game list from its shadow ledger run.

**Questions.** Per slate game with matched prose: `choice` over event state (no_change / postponed / suspended / venue_change / format_change / completed_early) and a `noul` that a material change has been reported.

**Fail closed.** A material-change choice or `noul` at or above 0.70 moves the game to witness/off for the executor and flags the board row as event-unconfirmed until the deterministic schedule source confirms or contradicts. The output never creates a candidate, never changes a fair, and expires at the next cycle.

**Volume and cost.** One batched call per job run in the cycles that already exist (projections cycle, executor pre-runs): planning estimate 3-10 calls/day, 15k-40k tokens each, under $0.04/day.

**Replaces / unblocks.** Manual monitoring and the schedule-lag blind spot shared by the boards, the Daily Card, and the paper executor.

**Kill criterion.** A 45-day shadow: kill if the median lead time over the schedule feed is zero or worse, if false material-change flags exceed 2% of slate games, or if it misses any actual postponement in the sample.

**Stated difference from the kills.** Not item 6: the deterministic join runs first and owns relevance; the classifier only reads state out of already-matched prose. Not item 3 in Build #2: that is player availability; this is the game itself.

### N3. Research-claim evidence auditor (internal)

**Decision.** Is each load-bearing factual claim in an internal research packet, consult packet, or build brief actually supported by the artifact it cites?

**Why rules do it badly today.** They do not do it at all. This program runs on delegated summaries, and its evidence discipline ("every count traces to a saved file") is enforced by vigilance. It has already failed in both directions: summaries that dropped thresholds, caveats, and reasoning a principal expected to survive, and, in the RotoWire work, a checker that fabricated quotes mid-run (caught against saved artifacts and withdrawn). The failure is semantic, claim against evidence, which is why grep cannot catch it.

**Inputs at decision time.** A claims manifest authored with the packet (each load-bearing claim as a discrete statement, with a pointer to its source artifact), and the cited excerpts themselves: the tables, verbatim passages, ledger summaries, and file sections the claims rest on, attached as the shared context. The route audits listed claims; it does not go hunting through free text, and it receives no claim without a citation to check.

**Questions.** Per claim: `noul` that the attached evidence supports the claim as stated; if unsupported, a `choice` over failure class (unsupported / contradicted / stale / wrong_scope).

**Fail closed.** Any load-bearing claim scoring below 0.90 supported, or classified contradicted at any score, blocks the packet or brief from being sent or built on until a human fixes the citation, narrows the claim, or deletes it. The route never edits text, never supplies a fact, and its output is a gate, not a grade anyone publishes.

**Volume and cost.** One call per packet or report: 20-150 claims, 50k-200k input tokens depending on excerpt size, $0.005-$0.020 per audit, a few per week.

**Replaces / unblocks.** Spot-checking by whoever happens to be awake; directly protects the Argon consult process itself, whose packets carry full evidence precisely because Argon has no repo access and cannot check a claim himself.

**Kill criterion.** A seeded fixture of 100 claims with 25 planted flaws (unsupported, contradicted, stale, wrong-scope). Kill if recall on contradicted claims is below 100%, overall planted-flaw recall below 90%, or the false-block rate on clean claims exceeds 10%.

**Stated difference from a KEEP.** Build #3 checks public pick explanations and social drafts against the model row and the ledger. N3 checks internal research claims against their cited evidence, before a decision is taken on them. Same entailment shape, different object, different stakes, different consumer.

### N4. Surface identity and population-claim auditor

**Decision.** Does a beezy surface's own label, header, or helper text accurately describe the population it actually serves, under the canonical architecture?

**Why rules do it badly today.** Tonight's alignment audit is the evidence. The defects were semantic, not syntactic: an official play labelled both "Official play" and "not tracked in the public results yet" on the same row; a signals page whose linked "history" grades a different population than the page shows; a gate description in the site's own docs quoting a threshold the backend had recalibrated days earlier. Deterministic snapshot tests can pin strings; they cannot judge whether a true-looking string describes the right population.

**Inputs at decision time.** `beezy-vip/lib/ia.ts` (the canonical five-question architecture and its rule that Picks is the tracked, graded record); the alignment map's population manifests, generated deterministically from the backend and site code (population name, gate, record location, and current counts for Daily Card, Top Signals, Graded History, Results, and the Scanner modes); and the rendered string inventory for those surfaces (labels, headers, helper text, chips, footnotes) extracted from source.

**Questions.** Per string: `choice` over accuracy class (accurate / wrong_population / undefined_term / unsupported_record_claim / stale_gate_claim) and a `noul` that the string accurately describes its population manifest.

**Fail closed.** The route is an audit gate only. A string classified wrong_population at 0.80 or above, or scoring below 0.90 on the accuracy `noul`, becomes a blocking defect on the UI change that introduced it (or a filed defect on the nightly run). It never rewrites copy and never reaches a user.

**Volume and cost.** Nightly or per UI pull request: one call, 100-400 strings, 40k-120k input tokens, $0.004-$0.012 per run.

**Replaces / unblocks.** The owner clicking through his own site at midnight as the only stranger test. It turns the alignment map from a one-time repair into a maintained invariant.

**Kill criterion.** A seeded fixture built from tonight's real findings (F1-F7 of the alignment audit) plus clean controls. Kill if it misses any seeded wrong-population claim, if the false-flag rate on clean strings exceeds 10%, or if the team can express the same checks as deterministic tests with no semantic residue left over (in which case the tests should own it and the route is unnecessary).

**Stated difference from a KEEP.** Build #3 gates generated copy (tweets, pick explanations) against model rows and ledger numbers. N4 gates the interface's identity claims about itself against the architecture and the population manifests. If you judge this a merge into Build #3 rather than a route of its own, say so in the verdict; the packet's claim is only that the object being checked is different.

### N5. Post-settlement correction sentinel

**Decision.** Does a postgame prose item report a scoring change, stat correction, completion ruling, or official-source revision that could change a settled prop or a graded ledger result?

**Why rules do it badly today.** Deterministic snapshot diffs catch a stat that changes between two banked box scores. They cannot catch the announcement that a stat *will* be revised, a scoring play re-credited in a league review, or a completion ruling reported in prose before any structured source moves. Today the public record's integrity on corrections rests on someone noticing.

**Inputs at decision time.** The settled ledger rows for the day (the Results and Graded History populations, with player, stat, line, and result); the banked PBP and boxscore snapshots and the deterministic first-final versus latest stat diffs, supplied as context; postgame items from the ESPN/RotoWire wires after a deterministic player/game join; league correction notices where those wires carry them.

**Questions.** Per matched postgame item: `noul` that it reports a correction affecting a named settled market; `choice` over correction class (stat_correction / scoring_play_rescored / game_completion_ruling / source_revision / no_correction).

**Fail closed.** A flag quarantines the affected grades for review. It never flips a result and never moves P&L: a grade changes only when a deterministic boxscore or PBP diff confirms the exact stat delta, applied by the existing settler.

**Volume and cost.** One nightly call per sport in season (at most four): 20k-60k input tokens each, under $0.025/day.

**Replaces / unblocks.** Hope as a correction-detection strategy; protects Graded History, Results, and the CLV record from silently stale grades, which matters more as the record becomes the product's public claim.

**Kill criterion.** Historical reconstruction on known correction days plus a 60-day live shadow. Kill if it produces no incremental detections beyond the deterministic snapshot diff, or if false quarantines exceed 1% of settled rows.

**Stated difference from a KEEP.** Build #1 audits settlement *rules* before pricing (how a venue says it will grade). N5 watches for revisions to the *facts* after grading (what the official source later says actually happened). Rule divergence cannot catch a stat revised after settlement.

### N6. NHL late line-change prose verifier (for SGP line mates)

**Decision.** Does current prose report a forward-line change that makes the banked trailing-window lines artifact stale for tonight's SGP line-mate eligibility?

**Why rules do it badly today.** The lines artifact the SGP build will produce is backward-looking by construction: trailing 10 games of shared 5v5 time. Lines also change on game day (a winger promoted, a center returning, a morning-skate shuffle), and the first structured proof is that night's shift chart, which arrives after the combos would have been shown. The prose moves first; the current proxy engine, recall, does not even have the artifact yet and pairs skaters by individual probability.

**Inputs at decision time.** The lines artifact once the SGP build lands (team, trios, pair shared-TOI, as-of date); tonight's NHL board rows for the team (points lines per skater); lineup and beat items from the RotoWire/ESPN wires after a deterministic team/player join, the same feeds Build #2 will consume for availability. Until the artifact exists, this route can only run in shadow against the next game's realized shift chart, and the packet does not propose otherwise.

**Questions.** Per team: `choice` over line state (no_change / line_shuffle / promotion_demotion / pp_only_change / insufficient_evidence); per reported trio, a `noul` that the prose says these skaters are expected to play together tonight.

**Fail closed.** A line-change verdict at 0.80 or above suspends the affected skaters' line-mate eligibility for that game (combos become ineligible, not repriced) until the shift chart or a second deterministic source confirms the new unit. The route never invents a replacement line from prose and never lets a power-play change alter even-strength eligibility (pp_only_change is a separate class for exactly this reason).

**Volume and cost.** One call per NHL slate cycle, one to two per day: 100-300 questions, 25k-60k input tokens, under $0.012/day. If it runs inside Build #2's job, its questions ride that job's single batched call and the marginal call count is zero.

**Replaces / unblocks.** The gap between a trailing-window artifact and game-day reality; it is the difference between line-mate combos that are true as of last week and combos that are true tonight.

**Kill criterion.** Score the flags against realized shift charts over 100 team-games. Kill if prose flags do not improve line accuracy over the artifact alone, if the false-shuffle rate exceeds 10%, or if power-play changes leak into even-strength eligibility in the fixture.

**Stated merge risk, put to you directly.** This candidate shares its feeds with Build #2 and its output is relational (units) where Build #2's is individual (availability). If you judge it a question pack inside the PlayerAvailabilityClassifier rather than a sixth route, the verdict form in Section 3 lets you say ADOPT AS MERGE into Build #2.

---

## 3. Questions (rulings required)

**On the deferred four.** For each, one verdict: ADOPT (state the mode), DEFER (name the missing evidence and the reopening trigger), or KILL.

- **D7.** Injury return-timeline scoring. Does the proposed shadow start (scores frozen at decision time on the Arm T loader's slicing, logged against realized return dates) plus a passed Arm T grade, if it comes, discharge part of your 60-day precondition? Or does the timeline use require its own full shadow and usage backtest regardless of Arm T, because the prediction and the population differ? If it stays deferred, name the exact evidence set that reopens it.
- **D10.** Support and Discord triage. Both of your triggers are absent (pre-launch, no measured triage burden, no sandboxing design). Does it stay deferred against those triggers, or do you kill it as a route to be re-proposed from zero if launch creates the load?
- **D11.** Screenshot and bet-slip verification. Your OCR precondition is unmet and unscoped, and neither an intake surface nor the parlay-dispersion consumer exists. Does the narrowed version (authenticity and leg-presence flags behind a future OCR stage) stay deferred, or do you kill the use outright?
- **D12.** Promo and boost fine-print grading. Its assumed deterministic consumer, the `/tools` Boost EV calculator, was deleted tonight; the CLV infrastructure you ranked ahead of it is still unprovisioned; no promo surface exists on any roadmap. Does extraction-only flagging stay deferred against a named future consumer (name it), or do you kill the use?

**On the new six.** For each of N1-N6, one verdict: ADOPT (standalone / as a merge into a named build / shadow-only), DEFER (missing evidence named), or KILL. Where you adopt, confirm or tighten the proposed threshold and kill criterion; a candidate whose kill criterion you judge unmeasurable should not survive as an adopt.

- **N1.** Ladder raw-payload market-identity adjudicator (hourly batch, ambiguity set only, quarantine on doubt).
- **N2.** Game-event state prose gate (deterministic join first; witness/off on a material-change verdict; expires each cycle).
- **N3.** Research-claim evidence auditor (internal; manifest-listed claims only; blocks packets, publishes nothing).
- **N4.** Surface identity and population-claim auditor (audit gate over interface strings versus `ia.ts` and the population manifests; or, if you judge it so, a merge into Build #3).
- **N5.** Post-settlement correction sentinel (flags and quarantines only; grades move only on a deterministic stat diff).
- **N6.** NHL late line-change prose verifier (shadow until the lines artifact exists; suspends eligibility, never invents a line; or, if you judge it so, a question pack inside Build #2).

**Sequencing (one question, ruling required).** PR #243 carries the only working repo client and is unmerged, stacked on PR #242. Builds #1-#4 are unbuilt, in your order: SettlementRulesAuditor, PlayerAvailabilityClassifier, PublicationComplianceGate, weather classifier. Given that: (a) does anything in this packet, adopted or re-argued, justify jumping that queue, and if so what and why? (b) Is merging #242/#243 a hard prerequisite for all adopted route *code*, with only design, fixture, and shadow-log work permitted before it, or can a route with its own request construction (the sentinel precedent) legitimately go first? (c) For any use you adopt as shadow-only, name the shadow's start condition: does it wait for #243, or does it start logging inputs now so the evidence clock is already running when the client lands?
