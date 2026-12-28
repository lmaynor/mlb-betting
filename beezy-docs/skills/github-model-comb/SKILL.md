---
name: github-model-comb
description: Comb GitHub for public model repos that report their own strength (Brier, log loss, calibration, walk-forward results) and grade them as borrow candidates for our model families. Use when a family needs outside construction ideas, a grading harness, or process discipline, or when Luc asks what public models exist for a market. Produces a graded REPORT.md and a full INVENTORY.md; never copies unlicensed code and never contacts a repo owner.
---

# github-model-comb

Serious model authors advertise their scores. This method finds them by crossing a market's own vocabulary with the metric terms those authors report, then grades what surfaces against our doctrine and our bars. The comb's value is construction ideas, grading harnesses, and process discipline. In both proven runs (NHL SOG, Dec 3 2026; NFL + Brier, Dec 3 2026) no public model beat what we run, and the reports said so plainly. Expect that outcome; the borrow list is the deliverable.

## Steps

1. **Build the query cross product.** Domain terms are the market's vocabulary in long and short forms (shots on goal / SOG, anytime touchdown / ATTD, interceptions / INT). Metric terms are the strength-reporting vocabulary: brier, log loss, log-loss, logloss, calibration, ECE, walk-forward, walk forward, CLV, expected calibration. Run the cross product on GitHub repo search AND code/README search; one phrasing misses most of the field. Luc's example set for SOG: "sog brier", "sog log loss", "shots on goal brier". Add the league name as a qualifier variant (nhl sog brier) and a plain domain sweep (nhl shots on goal prediction model) to catch repos that report strength only in their results files.
2. **Inspect through the connector only.** Use the GitHub connector (`search_repositories`, `search_code`, `get_file_contents`) and GitHub API/raw reads. Plain `git clone` hangs indefinitely through this VM's egress proxy; never clone. Timebox each repo: metadata and README first, then the evaluation code and results files; stop when the grade is determined.
3. **Grade on the rubric.**
   - *Evaluation discipline:* walk-forward or in-sample? What does it grade against (baselines, the de-vigged market, nothing)? Does it report Brier / log loss / ECE honestly, with the market comparison included, or only flattering metrics (ROI, hit rate, accuracy)?
   - *Doctrine flags:* a model that trains on or blends with market prices is incompatible as a model under our doctrine (market is witness and benchmark, never an input). It may still be a harness or process borrow; say which.
   - *Contamination check:* look for V2-style walk-forward leakage, feature frames or clusterers fit over the full dataset before splitting, strategy selection on the evaluation set, and headline claims the repo's own diagnostics contradict.
   - *Activity:* last push, commit cadence, whether the author still maintains it.
   - *License:* read the LICENSE file or the API license field. MIT/GPL noted exactly. No license means default copyright: ideas may be reimplemented from our own data, code is never copied.
4. **Write the two outputs** under `~/workspace/research_notes/<topic>-comb/`:
   - `REPORT.md` — per-repo grades for everything inspected in depth, then a borrow list: each item mapped to the family it serves, specified as a reimplementation (unless the license permits adaptation), with the settling test that would prove or kill it on our banks. End with the explicit verdict on the rest, including when the honest verdict is that nothing found beats what we run.
   - `INVENTORY.md` — every repo inspected, rejects included, each with its reason. A future sweep must be able to tell what was already seen.
5. **Bookkeep.** A registry row in `~/workspace/beezy/WORKSTREAMS.md` when the comb is commissioned as a work item, and a one-line entry in the day's `~/memory/YYYY-MM-DD.md`.

## Hard boundaries

- **Never contact a repo owner. Ever.** If leveraging a repo ever needs the owner's approval (a license exception, permission to use unlicensed code, anything), we never contact the repo owner ourselves. The comb's job stops at a prepared brief for Luc: the repo, the owner, what we would ask for, and why it is worth it. Luc contacts the owner himself, by phone. Any find that needs permission gets briefed, not contacted. The brief is a section of the REPORT.md (or its own BRIEF.md beside it) with exactly those four elements: repo, owner, the ask, the case for it.
- **No code from an unlicensed repo enters our stack.** Default copyright applies when no LICENSE exists. Reimplementation from our own banked data only, with the source credited in the research notes.
- **Read-only toward the outside.** The comb reads public repos. It does not star, fork, open issues, or post anything on GitHub on Luc's behalf.

## Standing cautions

- A repo's own tests can refute its headline. The Dec 3 SOG repo's own permutation test returned p = 0.834 against its strategy; read the diagnostics the author published, not just the README claims.
- Walk-forward contamination hides in feature construction (clusterers, scalers, player averages fit pre-split). A test file named for leakage does not prove the fit window was clean; read the frame builder.
- Selection on the evaluation is the common failure: dozens of strategies scored on one walk-forward, top yield reported. Discount any headline that picked its winner on the same data that graded it.
- One season of evidence is one season, however elaborate the apparatus.
- When nothing beats what we run, that is the finding. Report it in one plain paragraph and let the borrow list carry the value.
- Run the full cross product on both surfaces, every time. Field note from the first application (SOG metric-term sweep, Dec 3, 2026): of the two real finds, one surfaced only through a CLV term in its repo description and the other only through code search. Domain-term repo search alone, and metric-term repo search alone, each missed at least one of them. Note also that "SOG" as a bare keyword is owned by soccer shots-on-goal and NBA shot-chart repos; the league qualifier and code search are what separate the NHL field.
