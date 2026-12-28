# Comb report - MOD-05 (NFL injury archiver, data foundations)

Combed 2026-12-27 by a Sonnet worker under the wave-2 comb brief. Read-only public inspection through the shared throttled GitHub helper (README, metadata, file trees, two named result/manifest files). No clone, no code read, nothing run, no repo owner contacted. The query record and every repo seen are in `INVENTORY.md` next to this report.

Registry note: the MOD-05 row's registry note for this comb is OWED. I did not edit `beezy-docs/WORKSTREAMS.md` (many workers share it); the parent should add the citation to `beezy-docs/research_notes/mod05-comb/REPORT.md` and flag the row's comb as done.

Contradictions with the row or cited reports: none. The public field's own caveats corroborate the row's premise (see section 2).

## Headline verdict

**SKIP NOTE for model borrowing. Two small process borrows and one downstream-model pointer. Nothing public replaces or beats what the row built.**

MOD-05 is not a model family. It is a data foundation: a timestamped archiver that banks raw ESPN injury and game-day roster payloads with an immutable `captured_at_utc` to `NFL/injuries_forward/<utc-date>/`, so that downstream NFL work can obey the as-of rule (a row is usable at prediction time T only if captured_at_utc <= T). There is no probability output, so Brier, log loss, calibration and CLV do not apply to the row itself, and a model comb has nothing to grade it against. I still ran the search surface (9 repo queries (3 empty), 2 code queries run (1 returned noise, 1 failed with a 503), 2 more blocked by the GitHub rate limit) to support the skip and to check whether anyone publishes a forward, timestamped NFL injury archive we could use or learn from. Nobody visible does.

## 1. What the row is (from the registry, not re-verified)

Per the row text: archiver at `~/workspace/beezy/nfl-injury-archiver/` (capture.py + parse.py) banking raw ESPN payloads plus JSON sidecars; kinds league / gameday / roster / all; Week 12 seed banked Nov 29 (48 raw + 48 sidecars, 2,967 parsed rows). The inactives source was settled by test: the ESPN core-API game-day roster `didNotPlay` flags at T-85m reproduce the official inactive list; ESPN game-summary injury sections and the league report do not change at T-90; Sleeper and nfl.com were tested and rejected. The recurring cron was not yet created at the row's date (cron-ready lines were left in the note for the parent). I did not read the archiver note (`nfl-injury-archiver-note-2026-11-29.md`) or the Neon ruling (RUL-20261129-nfl-fundamental-engine-review); they are not on this branch.

## 2. What the public field looks like

Three tiers appeared across the searches:

1. **Scrapers and bots that overwrite or post, not archive.** Examples: `ohri/nfl-injuries` (scrape of the league site into SQL update statements, no README), `JaseZiv/NFL-Injuries` (nightly incremental scrape of prosportstransactions.com appended to a JSON, no license), `nflverse/nflverse-injurybot` (posts reports to Bluesky). None stores raw payloads with capture times for later point-in-time use. The prosportstransactions source is a transaction log (IL moves), not the game-week designation report, so it is a different object.
2. **Historical analysis built on the nflverse injury file.** `BenediktusFirstian/nfl-questionable` and `ryanosborne142980-cpu/nfl-injury-analyzer` both consume nflverse weekly injury reports. Both state, in their own words, the limitation the archiver exists to fix.
3. **Fantasy and prediction apps that read live ESPN injury status** (many small repos, listed in the inventory). Live-read only; no history kept.

The key public-field fact, claims taken from the repos' own READMEs and not verified by me: the nflverse injury table is a **final per-week report** (nfl-questionable: "The data has the final report only"; practice progression Wednesday to Friday is missing) and **the 2025 file carries no time stamps** (so post-kickoff edits could only be filtered for earlier seasons, 5 listings). ryanosborne's analyzer states that nflverse gives "weekly status and body part, with no field for where or when the injury happened" and infers onset, labelling the inference. Together: no public source we found offers point-in-time injury or inactive snapshots. That is the gap MOD-05 fills, and nothing found competes with it.

## 3. Per-repo grades (inspected in depth)

Grades are for fit to MOD-05 and for evaluation honesty where the repo reports metrics. All stats and metrics are README claims unless stated.

### BenediktusFirstian/nfl-questionable - the only repo worth a real read

MIT, created and last pushed 2026-12-23 (days old), 0 stars, 225 KB, ~25 files, tests present. Question: how often do Questionable players play, and can public information available at report time beat the "look at practice status" rule? Data: 14,866 Questionable listings, 2016-2025, from nflverse; label = on the field for at least one snap.

- **Evaluation discipline (README claims, strong for its size):** season-split walk-forward (each season predicted by a model trained on earlier seasons), tuning on 2020-2023 validation, test 2024-2025 (2,794 listings), bootstrap by whole weeks (listings within a week are correlated), baselines include base rate and a practice-status table, ablation by feature group, calibration plot, and a unit test that perturbs data from week k onward and checks features before week k do not change. Features are "strictly earlier weeks"; this week's roster file is excluded because it reveals who was inactive; betting lines are excluded on purpose ("they may already include the injury news"). That is doctrine-aligned: the market is not an input.
- **Metrics honest:** log loss and Brier with intervals, AUC, plus accuracy as a secondary line. Claimed: base rate log loss 0.6452, practice table 0.6539, logistic regression 0.5742, gradient boosting 0.5702; Brier 0.2264 / 0.2295 / 0.1949 / 0.1934. The author reports that the boosting-vs-logistic difference includes zero and picks the readable model.
- **Self-reported limitations (credit):** the test seasons were not fully unseen (the reserve-list feature came from exploring all seasons); final report only; 2025 has no time stamps; drift in how practice status relates to playing is descriptive, not causal.
- **Contamination I can see from the README/tree:** the reserve-list feature was discovered looking at test seasons (self-disclosed, mild). The label "played at least one snap" is not the same as "was active on the inactives list" (a healthy active player who never enters a game would count as not playing), and the "final report" is not the Friday report as of a decision time T. Both are label and as-of mismatches against our needs, not errors in the repo.
- **Activity:** brand new, single day of commits as far as the metadata shows; one-author project; no evidence yet of maintenance.
- **Doctrine:** compatible as a model. No market inputs.
- **Grade: B+ as a template for an availability model; not a MOD-05 competitor.** It is a downstream consumer of exactly the table MOD-05 starts building forward.

### ryanosborne142980-cpu/nfl-injury-analyzer

MIT, created 2026-11-12, last push 2026-11-30, 0 stars, 93 KB. A SQL Server and T-SQL dimensional warehouse over nflverse injuries, weekly rosters, players and games, 2010 to present. The README states the raw load has not been run against a live SQL Server and staging, dimensions and facts are not built yet. No model, no metrics, no evaluation. Design points worth noting (claims): raw files retained per load date and season with a manifest (url, sha256, row count); an `inference_method` column so a guess is never mistaken for a fact; every load logged with row-count reconciliation. Its own data-profile doc (not read in full) notes duplicate keys in 2010-2015 weekly rosters. Grade: **process reference only (C+ for fit, B for hygiene ideas)**; it is a plan with a raw layer, not an evidence source.

### comanjoh/kickoff-board

No license, created and pushed 2026-08-26, 0 stars. README is two lines ("NFL week-1 inactives and official news mapped to Kalshi/Polymarket contracts. Public build"); the tree is one file. Nothing to read. It maps inactives to prediction-market contracts, which is a product use, not an archive. Reject: no content, no license.

### nflverse/nflverse-injurybot

License field NOASSERTION, last push 2026-11-28, 1 star, R package with `auto/update_injuries.R`. Posts injury reports to Bluesky. It is a publisher of the current report; no raw archive in the tree. Reject for MOD-05. Its relevance is that nflverse injury files are produced from a regularly run R job, which is consistent with the final-report-overwrite behaviour the other repos describe (inference, not read).

### ohri/nfl-injuries

MIT, pushed 2025-12-20, 0 stars, 12 KB, no README (404). Scrapes the league site and cross-matches to nflverse player IDs to generate SQL updates for a site database. Inspect scripts present. Updates in place; no capture history. Reject.

### JaseZiv/NFL-Injuries

No license, last push 2025-05-05, 1 star, 22 MB (data committed). Nightly 07:15 UTC GitHub Action scrapes prosportstransactions.com incrementally into `data/nfl_injuries.json`. Different object (transactions), no designation reports, no license. Reject; ideas only. (If transactions ever matter, we would need our own ToS check before any scrape; this comb does not recommend one.)

### stevopotpie/gridline

No license, pushed 2026-12-28 (listed because it came up on "nflverse injuries"; it is a spread/total/props model, not an archive). 1.5 MB. README claims: walk-forward by season 2018-2025, 349-288 on spread picks where the model differs from Vegas by 3+ points. Doctrine flags: **the headline models are "Vegas line plus adjustments" and the betting results are graded in ATS records**, i.e. it blends with the market and reports record rather than log loss or CLV. The author also says the final factors were chosen on the same seasons, so "the records above are a best case." Injuries enter as a "regular starter ruled Out or Doubtful" indicator from the same nflverse weekly file. Grade: **incompatible as a model under our doctrine; no process borrow beyond the candid caveat.**

## 4. Borrow list (each a reimplementation; none needs permission)

1. **Availability model for Questionable-tagged players, built on our forward archive. Maps to the MOD-05 downstream consumers (NFL props availability work), not to MOD-05 itself.** Reimplement the idea (season-split walk-forward, week-clustered bootstrap, baselines of base rate and a practice-status table, feature-group ablation, strictly-earlier-weeks features) from our own banked data. The repo is MIT so adaptation would be licence-permitted, but the specification should still be written fresh because the label and the as-of time differ (below). Settling test on our banks: first reproduce the claimed ordering (logistic beats base rate and practice table on log loss with a week-clustered interval excluding zero) on nflverse 2016-2025 as a sanity check that our reimplementation agrees; then score the same model on our forward-archive weeks (Week 12 onward, 2026) with captured_at_utc <= T features and the inactives list from the game-day roster as the label. A claim of improvement over the base rate stands only if the interval excludes zero; with a partial season of forward data it will likely be too thin, and the result should be labelled UNVALIDATED with the stated sample size.
2. **Label hygiene: inactive list, not snap count.** nfl-questionable defines "played" as at least one snap. Our archiver gets did-not-dress from the game-day roster at T-85m. Where the two disagree (healthy scratch vs DNP-coach decision vs active-but-unused) the label choice changes the base rate; the settling test is a one-time cross-tab of roster `didNotPlay` against snap counts for the weeks both exist.
3. **Manifest hygiene.** From the analyzer and the nfl-questionable `data_manifest.json`: a per-file sha256 and row count beside each banked raw file, and a recorded `inference_method` for any derived field. Our sidecars already carry an immutable captured_at_utc; I could not see whether they also carry a content hash, because the archiver is not on this branch. Settling check: confirm the sidecar schema; if no hash is present, add one at the next code touch. Low cost, no model consequence.
4. **Use nflverse injuries only as an explicitly non-point-in-time backfill.** Both repos say it is the final report (and the nfl-questionable author warns nflverse sometimes corrects old seasons, hence the manifest hashes). Any model trained on it must flag the feature as final-report; the as-of rule for rows from our own archiver remains the standard. This is a labelling rule, not code.

## 5. Verdict on the rest

Nothing found publishes a forward, timestamped archive of NFL injury reports or inactive lists, and nothing replaces what MOD-05 built. The best public work sits downstream (availability estimation from the final report) and is useful as a method template, not as data. The row is correctly scoped as infrastructure; this is a skip note for the comb, with the borrows above as optional follow-ups for the availability consumers of the archive.

## 6. Briefs for owner contact

None. No borrow needs permission. (The one unlicensed repo, JaseZiv/NFL-Injuries, was rejected; nothing from it enters the stack.)

## 7. What I did not check

- No repo code was read, and nothing was run. All metrics above are README claims; none was reproduced.
- I did not read the archiver note, the Neon ruling, or any of the archiver's code or sidecars (not on this branch), so the manifest/hash comparison in borrow 3 is unresolved.
- Search depth: 9 repo queries ran (6 with results, 3 empty); 2 code queries ran (1 returned noise, 1 got a 503) and 2 further code queries were blocked by the GitHub rate limit (HTTP 429) with the shared account saturated by other workers, so the code-search surface is thin (the one result set was noise). The 10-repo in-depth cap was not reached: 7 repos were inspected in depth, and two more (Dilligaf78/nfl_teamsite_injury_reports, sypher-eng/linefield) were seen in results but not opened because the inspection step was cut short; their grades rest on one-line descriptions only.
- I did not search for non-English or non-GitHub sources, for commercial injury-history vendors, or for ToS terms of any league or team site; no scrape is recommended here.
- Stars, dates and licences are the API values at the time of the read; the repos near the top of the field are days old and may change.
