# OSS Review — Atlas PR #12 (tyrollclimaco09-oss/Atlas)

Date: Nov 11, 2026. Read-only web review of the repo and the PR #12 diff (2,036 diff lines, read in full). No clone, no PR comment, no author contact.

## Verdict: SKIP

One genuinely well-built guardrail component inside an AI-scaffolded personal research project that has no main branch, no license, no live data, and no calibrated model. The PR's own conclusion is that its headline case is not a bet. Nothing here changes beezy's roadmap; the two patterns worth remembering are hygiene we already practice in stronger form.

| Item | What it actually is | Verdict |
|---|---|---|
| tyrollclimaco09-oss/Atlas | One-author "decision OS" research repo for NBA prop betting; main branch has **1 commit and contains only a `docs/` directory** — all code lives on stacked, unmerged draft PR branches (#11 → #12). 0 stars, 0 forks, created Aug 9, 2026. No LICENSE file anywhere. | SKIP |
| PR #12 "NBA Opportunity Variance" | A scenario **price-envelope comparator** (81 lines) + integration into an existing shadow slate + a retrospective mechanism-audit script + a long research doc. Draft, stacked on PR #11, not merged. CI green on its own guardrail tests. | SKIP (patterns noted below) |

## What the repo is (evidence)

- The public repo is a documentation shell. The root of `main` @ `be38a56` lists a single `docs` directory; the "system" described in the About text (Scout, Oracle, Edge Thief, Sentinel, Tactician, Forensics, Shadow, Ledger, Archivist, Calibrator) exists only as doctrine prose and as `.shadow.cjs` scripts on review branches.
- The PR's own continuity handoff file states the operating reality plainly: one human operator, DraftKings-only execution, **$10 maximum daily personal exposure**, no tickets placed during the research pass, prices taken from "old published" third-party boards and Reddit (explicitly *not* authenticated executable odds), and a protected Supabase intake function whose "signed operator end-to-end" round trip is "unproved."
- This is the single-purpose AI-scaffolded pattern at larger scale: elaborate named-module doctrine, frozen-schema JSON artifacts, and handoff documents written for the next chat session. The engineering *discipline* is unusually self-critical for the genre (see below), but there is no production system, no feed, and no settled track record.

## What PR #12 does, and whether it is sound on its own terms

**The core component** (`nba-scenario-price-envelope.shadow.cjs`, ~81 lines) takes four precomputed scenario hit-frequencies for one exact market (Day'Ron Sharpe 9+ rebounds, CHA@BKN, Oct 21, 2026) from an existing 12k-world coupled rebound simulation (role cases RESTRICTED / MIXED / COMPETITION / STARTER: 35.30% / 43.77% / 52.34% / 65.38%), and compares the full min–max envelope against a reference price (+113, break-even 46.95%):

- It **refuses to emit a probability or an EV**: output carries `independent_fair_probability: null`, `expected_value: null`, `approved_bet: null`, `execution_authority: false`, `production_influence: false`, plus an explicit `unproven[]` list (scenario weights, prospective calibration, executable price).
- It hard-rejects anything except a `REFERENCE_ONLY` third-party quote whose event/player/stat/operator/threshold/settlement identity matches the market exactly, and enforces quote chronology: captured within 15 minutes of the `as_of` cutoff and before tipoff, else `QUOTE_STALE_OR_CHRONOLOGY`.
- It requires all four named scenarios with `calibrated: false` and `probability_source: 'SCENARIO_ASSUMPTION'` — a scenario claiming to be calibrated is rejected as untrusted.
- Headline result: the envelope straddles the price (two scenarios below break-even, two above) → verdict `DISAGREEMENT_ACROSS_SCENARIOS`; the worst-case zero-margin price would be ~+184. The PR description states in caps that this is **not a calibrated probability or a recommended bet**.

**Soundness:** as a comparator, yes — the arithmetic (American ↔ implied, worst-case fair price) is correct and the tests are real `node:test` suites covering identity mismatch, staleness, scenario completeness, and self-attested-odds refusal; GitHub Actions runs them plus the pre-existing coupled/100-Worlds suites. As a *general* tool, no: the validator hardcodes the single event (`20261021-CHA-BKN`), player (`dayron-sharpe`), stat, operator, threshold, and the four scenario names. It is a one-case proof harness, not a library. The companion `nba-retrospective-mechanism-audit.shadow.cjs` is similarly hardcoded to two Oct 20, 2026 games; its one methodological nicety is grading opportunity (attempts) separately from conversion (shooting) postgame, with temporal fences that reject after-the-fact evidence masquerading as pregame analysis.

**The research doc** (`NBA_VARIANCE_GITHUB_INTEGRATION_20261021.md`) is the most substantive artifact: a stat-by-stat decomposition of what points/rebounds/assists modeling actually requires (possessions × usage × shot mix; missed-shot → rebound conservation inside the possession; potential assists bounded by teammate made FGs), a read-only survey of 21 GitHub research repos with integrate/shadow/reject decisions and rights caveats, and a P0/P1/P2 plan whose P0 is "obtain an authorized, prospectively timestamped feed and score forecasts against held-out examples." Competent research hygiene — and an explicit admission that the project currently has none of the inputs (no feed, no calibration, no executable prices).

## Relevance to beezy's open threads

- **NBA rebounds modeling (Pack 4 D4):** the only topical overlap. Atlas's coupled-worlds idea (team rebound pool conservation, role/minutes scenarios) is the same family as our rebounds-via-rotation-minutes design, but with uncalibrated scenario weights and zero held-out validation. Our D4 already specifies the stronger version: residual training on banked data, 180-day decay, 21-day centering, Nov 24 holdout gate (c ≥ 0.20, t ≥ 3.5). Atlas adds nothing measurable to it.
- **Pricing / scenario envelopes:** worst-case-over-scenarios pricing is a stress display, not a pricing method. Our pricers compare a de-vigged consensus fair (population-A calibrated, per the Nov 10 audit) against price with pre-registered thresholds. An assumption-bound envelope whose own author forbids calling it a probability does not improve on that, and importing the pattern would blur the line our audit just re-established between measured fairs and assumed ones.
- **Guardrail patterns:** fail-closed identity matching and quote-age refusal are things our RFQ pricer and fair book already enforce (exact-market leg validation, 1500s staleness gate). The one crisp formulation worth noting is the 15-minute quote-capture-to-cutoff chronology window tied to tipoff — a tidy way to express a rule we implement less explicitly in board code. Hygiene, not a steal.
- **Data banking / schemas:** nothing. The repo banks hand-frozen JSON evidence files for single games; our banking program is automated and population-scale.
- **Kalshi / RFQ / resting / sentinel:** no overlap at all. No exchange code, no order handling, no chat or feed monitoring.

## Maturity and license

- 0 stars, 0 forks, 0 watchers; repo created Aug 2026; `main` is one commit of docs. All substance sits in two stacked **draft** PRs that have never merged.
- **No LICENSE file** in the repo. Code reuse is off the table regardless of merit; idea-level reading is all that was done here.
- Author is transparent about limitations throughout (uncalibrated weights, unproved intake, no executable odds), which raises confidence in the *description* but does not change the verdict: there is no validated artifact to take.

## Closing line

Nothing changes: not the model queue (D4's rebounds design already dominates the coupled-worlds approach and carries a holdout gate Atlas lacks), not the banking/schema program, not the RFQ seat work, not the sentinel. File Atlas as the best-disciplined example yet of the genre tonight's other batches kept producing — elaborate AI-scaffolded process wrapped around an uncalibrated core — with one memorable proof of the genre's ceiling: after 21 surveyed repos and a 12,000-world simulation, its own envelope verdict on its best lead was `DISAGREEMENT_ACROSS_SCENARIOS`, which is the honest answer our measurement program exists to replace with graded numbers.
