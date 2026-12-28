# Decision card: reference/feature-recipes

Dec 27, 2026. Read-only audit. Nothing was deleted, tagged, moved or pushed to this branch. Context: beezy-docs/GITHUB-BRANCH-DECISION-CARDS-PREMISE-CHECK-2026-12-27.md and the audit row in beezy-docs/GITHUB-BRANCH-AUDIT-REST-2026-12-26.md (section DECISION).

## Contradiction with the audit, top line

The audit says "Archive the tip as a tag, then delete... reference material mined from an external project; the tag preserves it at no branch cost." **That is not safe as written.** The largest file on this branch (52 KB, 1,257 lines) is a copy of someone else's code with no license, and our repository is PUBLIC (verified with `gh repo view lmaynor/mlb-betting`). A tag would keep that copy in our public repo indefinitely. The audit did not mention provenance or license at all.

## Plain language

This branch is a small library of feature-engineering ideas for baseball models, copied or rewritten from two outside hobby projects, kept "for whenever model work resumes". It is not wired into anything and cannot run as is. The decision is whether to preserve it as a permanent tag. My answer: no for the big file, because we do not have the right to redistribute it. The ideas worth keeping are already listed in plain words in the branch's README, so nothing of value is lost by dropping the code.

My recommendation: **abandon (delete the branch, no tag).** If Luc wants the ideas on file, a short docs note listing them (umpire run tendency, Pythagorean win% gap, scoring consistency, steal success rate, platoon advantage, SP-vs-opponent history, wind/dome encodings) carries all the value with none of the copied code.

## Facts

- Tip: c27afff80082653af8feecf84f2a7e691be0b801, 2026-07-01 02:02 -05:00. Message: "reference: add Log5/odds-ratio matchup primitive from MLBDailyProjections".
- Commits ahead of origin/main: 2 (fc5a1c69 and c27afff8). Merge-base: abf5a6c19d0a, 2026-06-30 20:46 -05:00 (about 6 months behind main).
- PR: none (premise-check doc).
- Diff (git diff abf5a6c origin/reference/feature-recipes): 3 files, +1379, all new, all under mlb/analysis/reference/.

## What it holds, read from the diff

| File | What it is | Provenance |
|---|---|---|
| mlb/analysis/reference/feature_recipes_retrosheet.py (1257 lines, 52,398 bytes) | Lookahead-safe feature functions (SP-vs-opponent, day/night, rest days, fielding, K/BB rates, LOB, weather and wind, umpire tendencies, Pythagorean differential, base-running, bullpen fatigue, platoon). Depends on the source project's Retrosheet parquet schema and modules that are not in our repo, so it cannot import here. | Header says "extracted verbatim ... from the external hobby project baseball-predictions (Betting Cleanup, gmalbert/baseball-predictions), src/models/extra_features.py". |
| mlb/analysis/reference/log5_matchup_projection.py (91) | The Log5 / odds-ratio matchup-rate formula (batter rate, pitcher rate, league rate) with caveats. Self-contained and runnable. | Says "extracted (and rewritten from Python 2.7)" from MLBDailyProjections (projections.py); the rest of that project was discarded. |
| mlb/analysis/reference/README.md (31) | Status "reference only", why not integrated (the CLV verdict), and a shortlist of recipes worth mining. | Our own text. |

## Provenance and license, checked

- **gmalbert/baseball-predictions:** public GitHub repo, still active (last push Dec 27, 2026). GitHub's license endpoint returns 404 and the repo metadata shows `license: null`, and its README has no license or permission text. With no license, the default is all rights reserved: others may view it but not copy or redistribute it. This is a GitHub-API check, not legal advice.
- **How verbatim is our copy?** I fetched the upstream src/models/extra_features.py (1,380 lines today) and compared it line by line with our file after removing our 38-line header: 990 of our 1,219 lines are identical to today's upstream (sequence ratio 0.76; upstream has changed since July, so the original match was likely higher). So the file is substantially a copy of unlicensed third-party code, as its own header says.
- **MLBDailyProjections:** GitHub shows a public repo brendanahart/MLBDailyProjections (last push Oct 2020, no license) and a second repo cbwinslow/mlbdailyprojections. Which one the author meant is unproven. Our file is a rewrite of a 2017 Python 2.7 original; the Log5 formula itself (Bill James, Tom Tango) is a published method and not protectable, and the docstring prose is ours. Low risk, but the rewrite's closeness to the original code was not compared.
- Retrosheet: the file contains no Retrosheet data, only code that reads Retrosheet-schema files. Retrosheet's own notice requirement attaches to its data, not this code. Not an issue here.
- Neither project's name is credited anywhere other than inside these files; nothing in main's repo references gmalbert or the MLBDailyProjections project outside the argon/sweep notes about other gmalbert repos.

## Already on main?

- **No.** All 3 files are absent on main (blob comparison by path; no mlb/analysis/reference/ directory on main).
- Same functionality elsewhere on main: partly. mlb_core/data/umpires.py exists and build_f5_features.py joins umpire columns (ump_ features), so umpire assignment data is ingested. The branch's own README says "we ingest umpire assignments but build no tendency feature"; I did not verify that claim against main's feature builders. Log5 for matchup rates: no (main uses odds-ratio only for de-vig, mlb_core/odds/utils.py line 102). That matches the commit message.

## Registry link

- beezy-docs/WORKSTREAMS.md line 37 (MLB parked to February); MLB-01, MLB-02, MLB-03. None names this branch or feature recipes. No ID invented. The branch's README says its own rationale: "held per the CLV verdict", i.e. not blocking anything.

## Money-adjacent?

No. Verified by reading the README and the Log5 file in full and the retrosheet file's header and imports: reference-only, nothing imports it, no execution, odds or order code, no secrets (regex scan of added lines: zero hits).

## Risk of archiving as a tag

- Size: 4 blobs, 60,583 bytes. Trivial.
- Secrets: none found (regex scan only).
- **External code and license: the real risk.** Tagging preserves 52 KB of unlicensed third-party code in a public repository permanently, and a tag is a deliberate, named act of keeping it. The branch is already on the public remote today, so the exposure exists now; deleting the branch ends the named reference, though GitHub may serve unreachable commits by SHA for a time (unproven, GitHub's behavior).
- If Luc wants a tag anyway, the defensible version is a clean squashed commit containing only README.md and log5_matchup_projection.py (our own text and a rewrite of a public formula), with the retrosheet file left out. That is a judgment call for Luc.

## Audit recommendation vs evidence

Audit: archive as tag, then delete. The evidence does not support the tag for the whole branch because of the license problem the audit missed. It does support deleting: the file is unwired, cannot run in our repo, and its useful content is summarized in the README.

## My recommendation

**Abandon (delete the branch, no tag).** Reasoning: the only thing the tag would preserve that is not otherwise recoverable is another person's unlicensed code; the ideas are listed in plain words and the upstream project is public if we ever want to read it again. Optional: if Luc wants the shortlist kept, add it to docs as a note in a separate docs PR (not done here). If he prefers to keep something, keep the Log5 primitive only via the narrow squashed tag above.

## The one-line action Luc would tap

"Approve: delete origin/reference/feature-recipes with no tag (c27afff); do not archive the Retrosheet recipes file."

## Not checked

- A line-by-line comparison of log5_matchup_projection.py with the original MLBDailyProjections code (which repo is the source is unproven).
- The license status of the source repos beyond GitHub's API (no look at their git history for an earlier license file, or any email or terms outside the repo).
- Whether the commit-time upstream (July 2026) matched our copy more closely than today's version does.
- Whether main's feature builders already compute umpire run-tendency features (the README says no; not verified).
- Whether a local branch of the same name has unpushed commits.
- Legal advice: none given; this is a fact check only.
