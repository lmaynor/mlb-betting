# Comb report: MOD-15 (mod-blk-v1, NBA player blocks), public GitHub field

Combed 2026-12-27 by a Sonnet worker, read-only, through the shared throttled GitHub helper (search, repo metadata, README and tree reads, three short doc reads). No clone, no code read, nothing run, no repo owner contacted. Query record and every repo seen are in `INVENTORY.md` next to this report.

Registry note owed: `beezy-docs/WORKSTREAMS.md` was NOT edited (many parallel workers; edits would conflict). MOD-15 still needs its comb note added by the owner of the registry.

## Contradictions with the row or cited reports

None found. The public field says nothing that contradicts MOD-15's numbers. Two process notes: (a) I exceeded the repo-search budget (18 distinct repo searches against the 14 allowed; a first query loop was launched and then re-covered by a second one, so several queries overlap; 9 of the 18 returned nothing). (b) No claim below depends on the overrun; the extra queries produced no new repo that was inspected in depth.

## Plain-language summary

MOD-15 is our NBA player-blocks model: a count distribution for a player's blocks in a game, built from expected minutes and a block rate, graded on a held-out window (>= 2024-10-01, expected minutes >= 20, n = 34,035). Per the registry it passes four of five bars (ECE 0.0025, population slope 0.997, bias -0.04pp, dispersion IQR 0.233 vs a 0.16 floor) and fails the fifth, the blend witness (c* = 0.11 vs a 0.15 floor).

I searched GitHub with the market's own words (blocks, blocked shots, rim protection, block props) crossed with the strength words (brier, log loss, calibration, walk-forward, CLV) and a wider NBA-props sweep, then inspected ten repos in depth.

**Headline verdict: PASS. Nothing public beats or usefully informs what we run on blocks.** Two reasons:

1. **There is no public blocks field.** Searches that name blocks return a handful of student or portfolio repos: one is a single notebook with no README and no license (rj7002/NBABlockProbability), the rest are not blocks models at all (an MVP classifier, a wingspan study, an MCP wrapper whose "7-block" means model components). The serious public NBA-props repos cover points, rebounds, assists and threes. Even the one that captures market data for a model to be graded against lists exactly six Odds API markets, none of them blocks (merrittocratic/nba-props).
2. **The repos that do report calibration work in a weaker form than ours.** Where the distribution is named it is a Gaussian CDF around a mean (omedakbari/nba-edge-model, RonTonPeso/nba_alpha_prop) or quantile ensembles; none grades against the de-vigged market with Brier or log loss in a way I could verify, and none reports a blend witness or a flat-prior kill ledger. Our zero-inflation profile (pi = 0.00) and opponent-context ablation are tests I did not see anywhere in the field.

What survives is a short list of process borrows, none of which is an edge, and none of which is expected to move the failed bar (see section 3).

## 1. Per-repo grades (inspected in depth; 10)

Grades are from README, doc and tree evidence only. Everything a README says is a claim, not a verified result.

| Repo | Covers blocks? | Evaluation discipline | Doctrine | Activity / license | Grade |
|---|---|---|---|---|---|
| RonTonPeso/nba_alpha_prop | No (points, rebounds, assists) | Point-in-time clocks (`event_time < as_of`, `available_at <= as_of`); docs say Brier and calibration reports gate milestones; output is a normal density (mean, std, quantiles). Daily production still runs the baseline version per its own status file. Says "gap, not edge". | Compatible as a model: Kalshi mid is displayed beside the model probability, not a stated model input. | Pushed 2026-11-27, MIT, undergrad portfolio | Honest and careful, but normal-count shape and no blocks. Idea-level only. |
| omedakbari/nba-edge-model | No (PTS, REB, AST, 3PM, PRA, REB+AST) | Train 2019-24, validate 2024-25, test 2025-26. P(over) from a Gaussian CDF with the player's rolling SD. Blend weight with an L10 baseline tuned by pooled Brier grid search; its own text says per-stat optimum ranges 0.15 to 0.65 and the single pooled value is a compromise. Backtest tables lead with hit rate. Its own README says no multi-week market sample exists yet. | No market input in the player pipeline. | Pushed 2026-12-09, no license, 1 star | Mixed. The pooled-versus-per-stat weight audit is a sound habit; hit-rate headline is a flattering metric. Ideas only. |
| johnshun001/nba-props | No (PTS, REB, AST) | Every rolling stat shifted by one game; context joins by backward as-of merge on prediction time; chronological train/val/calib/test; MAE only (7.16 / 2.02 / 2.02); states calibration is NOT fit and no betting metric exists; fail-closed NOT_READY gates. | Compatible; Shin de-vig exists but only on the execution side. | Pushed 2026-09-09, no license | Very honest about its own gaps. Process borrow only; no strength evidence. |
| ron2k1/courtside-showcase | No (points and assists whitelisted) | README claims walk-forward over 91 slates, 33,408 projections, 632 wagers at 75.9% hit rate, +38% ROI. Source is private; thresholds withheld. Wagers come only from the two extreme probability deciles, and the bin policy and edge gate are chosen from historical profit. | Prices de-vigged with Pinnacle as reference, used in the gate (a market-in-the-loop strategy, not a model comparison). | Pushed 2026-10-27, no license, source private | Fail as evidence. Headline is hit rate and ROI, selection of bins on profit is visible in the README, no CLV, no Brier or log loss table. Treat as a claim only. |
| merrittocratic/nba-props | No (six Odds API markets, none blocks) | README read is capture-only (raw snapshots, manifest, credit guard). Repo description claims distributions, calibration checks and a de-vigged-close benchmark; I did not verify that. Active today. | Market is captured for grading, which fits our witness-and-benchmark role. | Pushed 2026-12-27, no license | Useful as proof that blocks lines are thin in the public data supply. No strength evidence read. |
| Soskid107/nba-prop-engine | No (README: strongest on points, assists, rebounds) | Trust-aware calibration, audit-first loop, "Guardian" checks; shipped pickled models; no metric table seen. | Unclear; edge scoring against live props. | Pushed 2026-03-20, MIT | Not enough evidence to grade strength. |
| praveenpuviindran/propedge | Unknown (stat list not readable; no README) | Tree shows Poisson and negative-binomial model files, a calibration module, a backtest module, rolling and opponent-adjusted features. No results visible. | Backtests against sportsbook lines; model inputs unknown. | Pushed 2026-03-16, MIT, 3 KB mirror of a larger tree | Structurally the closest in shape (NegBin plus calibration), but no evidence either way. |
| ghadfield32/context-is-not-information | No (player forecasting, stat unclear) | Paper-style package with a claim ledger and a hash-checked runner; its own README says reproduction is blocked because the original inputs no longer exist. | n/a | Pushed 2026-10-02, no license | Fail as evidence (not reproducible by its author's own account). Worth knowing only as an example of recording input hashes. |
| Khavel/proplab-mcp | No (wrapper for a hosted service; "7-block" means model components) | A client for nbaproplab.com tools (daily board, graded record, backtests via key). Evaluation lives on the hosted site, not in the repo. | n/a | Pushed 2026-12-06, MIT | Reject as a model source. Its public graded-record claim is unverified and outside the repo. |
| rj7002/NBABlockProbability | Yes (blocked-shot probability, shot level) | One notebook, no README, 1.9 MB (outputs embedded); content not readable through the helper. | Unknown | Pushed 2025-10-13, no license | Reject: nothing assessable, and it appears to model a shot being blocked, a different object from a player's block count. |

Metadata-only (not counted in depth): Wynne2/True_Prob_AI surfaced on a code search for `blocks_per_game`; no license, no README read.

## 2. Verdict on the rest of the field

Not inspected beyond search-result descriptions: the NBA player-props repos listed in `INVENTORY.md` (PrizePicks-style predictors, Kalshi bots, dashboards). All of those descriptions advertise points, rebounds, assists or threes, and several lead with win rate or ROI. Nothing on the results page reported a blocks-specific Brier, log loss or CLV, and nothing described a model comparison against a de-vigged blocks line.

Nothing found beats what we run on this market. MOD-15's own evidence (kill-ledger gap of 0.0965 log loss (0.75781 flat prior vs 0.66128 treatment, paired SE 0.00420) over the flat-prior baseline, ECE 0.0025, no era drift) is stronger and better documented than anything public I can see, and the public repos do not offer a blocks benchmark to compare it against.

## 3. Borrow list

None of these is expected to fix the failed bar, and none has been run. All are reimplementations; no code is taken. Each would count as one variant for multiple-testing purposes.

1. **Pooled-versus-per-stat blend weight check (idea from omedakbari/nba-edge-model; no license, ideas only).** Their README shows the pooled-Brier optimum for the model/baseline blend differs by stat (0.15 to 0.65). Mapped to MOD-15: c* = 0.11 is a per-stat number that missed the 0.15 floor. Settling test on our banks: compute c* for the sibling stat rows (steals, rebounds, assists, etc. whichever have a blend witness on the registry) on the same holdout windows and ask whether 0.11 is an outlier within the family or typical of low-count defensive stats. If typical, the 0.15 floor is the question rather than the model. Report the number of c* estimates looked at and any penalty. This is analysis only, not a model change.
2. **Per-stat temperature calibration on the priced subset (idea from the courtside README claim, and the trust-aware calibration language in nba-prop-engine; no license on the first, MIT on the second but unverified).** MOD-15 shows a priced-set slope of 0.748 on K>=3 lines against a population slope of 0.997. Test whether a one-parameter temperature fitted on a dev slice of the priced set (not the holdout) moves the priced slope toward 1 and improves priced-set log loss on the held-out slice, scored once. Caution: the gap may be a sampling-frame effect (the registry notes 16.8% of rungs lack an outcome), in which case no recalibration fixes it and the test is null.
3. **Backward as-of join audit (process, from johnshun001/nba-props).** Confirm that every lineup or injury input to the expected-minutes gate is joined by time to the prediction clock, not by game id. Settling test: replay the holdout with the expected-minutes input frozen at a stated clock time and count rows whose gate decision changes. Low priority; our bank already stamps point-in-time.
4. **Record input hashes with every graded artifact (process, from ghadfield32/context-is-not-information).** Their own reproduction failure is the argument. Mapped to MOD-15: the kill-ledger row names its holdout and counts but I did not see input hashes in the registry text; add them to the build report next time the row is regraded.

## 4. Briefs for owner contact

None. No borrow needs permission, and no repo license is needed for ideas. Nothing was contacted.

## 5. What I did not check

- No code read anywhere. The repo grades rest on READMEs, tree listings and three short doc reads (nba_alpha_prop model card and status).
- Nothing run; no number in the repos was reproduced.
- Search depth: 18 distinct repo searches (over budget, see top) and 2 code searches, each returning at most 20 results, with a many-worker shared rate limit. The code searches returned broad NBA-props hits that I did not follow except to note one repo. Blocks sit under several names (blocked shots, BLK, rim protection, defensive props); I tried the main ones but a blocks model buried in a general props repo would be missed by name search.
- propedge and rj7002 had no readable README; their grades are from file lists only. Wynne2/True_Prob_AI was seen only through one code hit.
- Hosted services (nbaproplab.com and similar) were not examined; their claims live outside GitHub.
- Star counts are all 0 or 1 for everything seen, so popularity gave no signal either way.
