# Sonnet Fleet Verification, Batch 3: The Wave 2 Combs, Registry Notes, Item 12, MOD-03 Pack (2026-12-27)

## What was checked, and the headline

The wave 2 fleet produced 53 GitHub model combs (one per owed MOD row), a registry-notes branch stacking comb notes onto the registry refresh, a git-side triage of the checkout-blocked branches (item 12), and a Neon pack for MOD-03. This batch read every deliverable through the GitHub API and checked it mechanically, checked the registry notes line by line against the refresh branch, deep-checked six combs' repo claims against the GitHub API (a different six from the Mac session's own sample), and read item 12 and the MOD-03 pack against their sources.

Headline: **53 of 53 combs pass the mechanical pass. The registry notes are exact: zero citation mismatches, all 508 row IDs preserved, only the 54 expected rows changed. The deep sample is clean: 36 of 36 repos exist, 36 of 36 license claims match the API, and every sampled report treats unlicensed code as ideas only. Item 12 and the MOD-03 pack both verify, each with a premise correction or evidence flag recorded below. Three combs raise a decision for Luc; they are listed in section 5.**

Nothing was merged, no worker branch was edited, and no repo owner was contacted.

## 1. Mechanical pass over the 53 combs: 53 of 53 pass

Every branch `beezy-ops/sonnet-comb-mod<id>` exists (53 refs confirmed). On every branch, `REPORT.md` and `INVENTORY.md` exist at `beezy-docs/research_notes/mod<id>-comb/` (all 106 file reads returned 200). Every REPORT leads with a plain-language prose summary, states an explicit pass or skip verdict, and either lists borrows with a settling test on our banks for each one or states the pass/skip plainly. Every INVENTORY records the queries run and the repos seen, each with a verdict. All 53 reports include a "what I did not check" section.

Two structural notes, neither a failure:

- MOD-64 states its settling tests as a table column ("Settling test on our banks") rather than repeating the phrase per borrow; all six of its borrows carry a filled test in that column.
- The two skip notes state their reasons at the top, as required:
  - **MOD-01: SKIP.** The row is an operationalization row (get trained artifacts loadable in production, prove NHL trained serving on the live board, demote the EWM engine to a labeled fallback). It is serving plumbing, not a probability model with a Brier or log-loss bar a public repo could be graded against; the model families it serves are separate rows with their own combs.
  - **MOD-05: SKIP for model borrowing.** The row is a data foundation (a timestamped archiver banking raw ESPN injury and game-day roster payloads under an as-of rule), not a model family. Nothing public publishes a forward, timestamped archive of NFL injury reports or inactive lists, and nothing replaces what the row built; the report records two small process borrows and one downstream-model pointer alongside the skip.

## 2. Registry notes branch: verified, zero mismatches

Branch `beezy-ops/sonnet-registry-comb-notes` sits at 513fcb3a, exactly the commit the Mac session reported, stacked on `beezy-ops/sonnet-registry-refresh` (60c00dce). Diffing its WORKSTREAMS.md against the refresh branch's:

- **All 508 row IDs are present in both versions; none added, none dropped.**
- **Exactly 54 row lines changed: the 53 owed rows plus MOD-58.** No other row line and no non-row line changed (the only other diff-region lines are unchanged blank separator lines caught inside the changed blocks).
- **Every note's citation matches reality.** Each of the 53 notes cites `research_notes/mod<id>-comb/` and branch `beezy-ops/sonnet-comb-mod<id>`, which are the exact directory and branch verified in section 1, including the lowercase forms for MOD-45a and MOD-45b. MOD-58's note cites `research_notes/mod58-live-nba-winprob-comb/` and branch `beezy-ops/sonnet-mod58-comb`, matching the item 9 comb verified in batch 1. **Zero mismatches.**
- Each note states the comb outcome (pass, or skip for MOD-01 and MOD-05) and that the Neon ruling stays owed.

One merge note, not a defect: the refresh/notes stack predates four step notes that later lanes pushed to the docs branch (the OPS-37, OPS-223, OPS-231, and OPS-232 rows differ between the refresh branch and the current docs tip). The stack must land as a real line-level merge, never a file overwrite, or those four step notes would be reverted.

## 3. Deep sample (MOD-04, 12, 26, 41, 54, 63): clean

Deliberately a different six from the Mac session's sample (theirs was MOD-17, 30, 59, 23, 45b, 27, 32, 61). Up to six repos per comb were taken from each INVENTORY's inspected-in-depth table and checked against the GitHub API: **36 repos, all 36 exist, and all 36 license claims match the API license field exactly** (including two NOASSERTION claims, for eduardo00-fv/nba-props-model in MOD-04 and MOD-54, which the workers recorded exactly as the API reports them, with the note that a LICENSE file is present in the tree but unclassified). On the six MOD-04 repos, stars and last-push dates also matched the API.

Treatment matches the license facts in all six reports:

- Unlicensed repos are treated as ideas only, and every borrow is specified as a reimplementation from our own banks (MOD-04: "All reimplementations from our own banks. No license restricts us because no code is taken.").
- MOD-12 treats a GPL-3.0 repo as "ideas only; no code adapted," and specifies reimplementation even for the MIT repos where adaptation would be legal.
- MOD-26 flags its one serious find (Risky-Scout/cbb-originator, unlicensed) as ideas only, and includes the four-part owner-contact brief only as a contingency, stating the reimplementation route is the plan and no one was or will be contacted by the worker.
- The NOASSERTION repo's borrows in MOD-04 and MOD-54 are process and measurement ideas (a parity check, an availability-stamp audit, an ablation), specified as our own tests on our own banks, not code adaptation.

## 4. Item 12 and the MOD-03 pack

**Item 12 (checkout triage): verified, with a premise correction the worker itself caught.** Branch `beezy-ops/sonnet-checkout-triage` (1a109dd5) carries `beezy-docs/CHECKOUT-TRIAGE-2026-12-27.md`. The brief's "173 blocked branches" decomposes as 142 from one cleanup run plus 31 from another; 29 of the 31 were already resolved on Dec 26 (deleted or cleared), so the live set is **144**, and all 144 still exist on origin. The deliverable gives all 142 a full per-branch evidence row (tip SHA, tip date, how the content landed, PR), and verdicts for the 2 kept branches in its counts table: all 144 branches' content is on main (133 ancestors with merged PRs, 9 tree-identical, and the 2 kept also landed). Spot checks against the API confirm the method: PR #351 (feat/res17-betmgm-under-shadow) is merged, and for two table rows the PR head SHA equals the branch tip exactly (#495 / d1e0553; #334 / 627ae05). Two disclosures stand as the worker left them: the 29 already-resolved branches are carried from the cleanup doc's addenda, not independently re-verified; and the git-side verdict (all 144 delete-safe from git's evidence) still needs the one-pass read-only VM contents check, whose spec the deliverable includes. Nothing was deleted.

**MOD-03 Neon pack: verified, with two evidence flags the pack itself raises, both confirmed.** Branch `beezy-ops/sonnet-neon-pack-mod03` (c3f54818) carries `beezy-docs/retro/neon-queue/2026-12-27-mod03-neon-pack.md`. MOD-03's row does not carry one bar; it carries several, and the pack quotes each from its source rather than choosing:

- Registry row, item (a): "holdout ECE 0.061-0.095 vs <0.03 bar, slopes ~0/negative". Pack: quotes it verbatim and adds the precision note below.
- Registry row, item (e): combos' "pooled slope 0.812 FAILS [0.88, 1.12], so shadow only". Pack: quotes it verbatim.
- The standing earn-back bar the pack quotes from RUL-20261124: ">= 28 days untouched, n >= 500 all-rows per combo family, slope in [0.75, 1.33] AND ECE < 0.03, beating market-priced constructs on paired LL and Brier."

"Which bar governs" is the pack's Question 3 to Neon, which is the correct disposition. The pack's two flags, both verified against the registry in this batch:

1. **The MOD-03 row's headline is stale.** It reports combos "(PRA) BEAT the panel outright" and marks the build "PARENT-VERIFIED." MOD-36's row (Dec 3) records the pregame-pool rebuild's verdict verbatim: "the shipped head-on gain does NOT survive the fix," new pool -0.00097 +/- 0.00104 against the old pool's +0.00151 +/- 0.00065, "BELOW BAR on B1 and B3." The MOD-03 row carries no correction. The pack quotes the PRA claim only as what the row says and excludes it as evidence; the registry row itself still needs the correction.
2. **The combo gate's ECE figures are the blend metric.** In the banked results JSON the row's "ECE 0.061-0.095" is the blend's ECE; with three of four families frozen at blend weight 0, blend equals market, so the ECE prong as scored measures the market, not the candidate, and the market's own ECE on those rows also exceeds 0.03. The pack puts this to Neon as a design question (its Question 3) and does not relax any bar itself.

The pack's landed-grade table is blank, disclosed as fillable only from VM numbers after Neon names the bar. The pack is submittable as written; the two flags above are registry and gate-design matters it surfaces, not pack defects.

## 5. Decisions the combs raise for Luc

Three combs raise a decision. The rest either need none or close their own questions (MOD-62's possible brief for betting-quant/MLB-Quant is explicitly not recommended by its worker; MOD-26's owner-contact brief is a contingency only; every other briefs section reads None).

1. **MOD-59: the EndzoneAPI lead.** The vendor behind two public repos (EndzoneAPI; claim: closing and opening prop lines by book since 2023, 500 free credits a month) is the only public lead on the "no per-book prices persisted" gap that blocks the executable-line leg for MOD-59 and MOD-61. The decision: whether to take up a new data source at all. The report's own conditions: Luc's decision first, a recorded terms and permission check before anything is built, a coverage check against the 2024 dev season and the sealed 2025 holdout, and a Neon ruling on whether reading prices for the sealed holdout season is permitted. The worker did not contact the vendor or call the API.
2. **MOD-06: ESPN historical odds as a banked benchmark.** Borrow B5 proposes pulling ESPN-hosted historical odds for games already matched to our closes bank, to widen the benchmark to more slates and three more seasons. The report states the decision plainly: it is an owner call whether an ESPN odds field counts as a market benchmark we are willing to bank (the row's doctrine dropped ESPN display fields as model inputs, which does not bar them as a benchmark, but the worker would not settle it), and a recorded terms or permission check is needed before anything is built.
3. **MOD-63: weather data, conditional.** Borrow 2 (a point-in-time carry-environment layer: temperature, wind, elevation) depends on a weather bank existing. If none exists, the report states this becomes a data-acquisition question for the owner rather than a model change. No acquisition was attempted.

## What this batch did not check

- Repo metrics quoted inside the 53 reports (stars, push dates, claimed log losses) remain README-level claims, as the workers labeled them; only the deep sample's 36 repos had existence and license re-checked against the API, and only MOD-04's six had stars and push dates re-checked.
- Item 12's "ancestor of main" claims were verified by the PR-merged plus head-equals-tip method on spot checks, not by a full commit-graph walk of all 142.
- No comb's borrow was judged on merit; this batch verifies the combs are complete, accurately cited, and honest about their sources, not that their recommendations are right. The Neon halves of the framework gate remain owed for every row, exactly as the registry notes state.
