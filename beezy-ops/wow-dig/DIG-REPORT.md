# WOW-DIG-01 — Deep excavation of gregoryharper84-ship-it/WOW-Dashboard

**Access route:** direct anonymous HTTPS shallow clone (`git clone --depth 1`) into `~/workspace/beezy/wow-dig/clone/repo` — 4,303 files, **79 MB** on disk. Inspection was read-only (file reads + metadata only; no code executed, no zip extracted — table-of-contents listings only).

## Verdict

The README-level dismissal was **half wrong**, and the owner's instinct was **half right**.

There IS real quantitative machinery in this repo — genuinely fitted models with honest holdout metrics, written by someone (or some agents) who understands leakage, calibration, and fail-closed design. That part of the "good stuff" is real, and it is itemized in Q3/Q4 below.

But on the bar that matters — a betting track record, banked prices, graded outcomes, CLV — **there is nothing**. The formal results log contains exactly **one** settled slip (4 legs). No odds are banked anywhere. The dataset behind the headline calibration artifact is not in the repo (only its SHA-256). And by the repo's own production status document (`artifacts/wow-engine/V17_PRODUCTION_STATUS.md`, updated 2026-11-29), `probability_publishable` is **false on all 13 sport bridges** and `can_execute` is false globally: in ~6.5 months and 5,782 commits, this system has never published a probability or placed a bet. It is a well-instrumented research/paper system wrapped in an enormous governance apparatus — not a working betting operation with an edge we can verify or borrow.

The transferable value is a short list of discipline patterns (Q4), not models, data, or a record.

---

## Q1 — Performance record: essentially none

**`WOW-RESULTS-LOG.md` (58 lines, the repo's "formal postmortem record") contains exactly one entry:** a PrizePicks Flex slip settled 2026-08-04. The header calls it a 5-pick slip; the table lists only **4 legs** (Manaea K MORE 3.5 HIT, Holmes outs MORE 14.5 HIT, Henderson outs MORE 14.5 HIT, Jared Jones outs MORE 14.5 MISS). No prices paid, no stake, no payout, no closing lines, no CLV. The entry's real content is a software postmortem: a `None` survival bound silently fell through a gate (`_apply_outs_more_gate()` in `gate_engine/mlb_directional_firewall.py`), producing the same label as a passing row; the fix ("Rule 0": missing survival data → `REJECT_DATA_QUALITY`) is genuinely good fail-closed practice, but it is a bug postmortem, not a track record.

Nothing else in the repo fills the gap:

- `artifacts/wow-engine/data/wow_slips/` — empty (`.gitkeep` only). The graded-slip store lives in Supabase, not in git.
- `WOW-SHARED-NOTES.md` (1,257 lines) — engineering notes and test counts (e.g. "385/385 passed"); a search for record/ROI/CLV claims finds only plans to record WATCH labels "for CLV tracking" (line 760). No aggregate record is stated anywhere.
- Forward-evidence machinery exists (`.github/workflows/wow-v17-nfl-forward-shadow.yml` and siblings; `artifacts/wow-engine/v17/nfl_exact_version_evidence_replay.py` enforces `MIN_FORWARD_GRADED = 100`), but **no forward graded results are in the repo** — the evidence, if any exists, lives in their database.
- The one acceptance receipt (`artifacts/wow-engine/artifacts/nfl-total-points-week4-2026-acceptance-receipt.json`) is a single-game pick'em tiebreaker projection (ATL@NO, 2026-10-05) with validation stats (2025: n=272, MAE 10.73; forward weeks 1–3 2026: n=48, MAE 12.07 vs 12.67 for a prior-season league-mean reference). Honest, tiny, and not a betting record.

**Strongest evidence, either way:** the most record-like artifacts are the *model training reports* (Q3), which grade models against naive baselines on historical holdouts — model diagnostics, not betting performance. The repo never once grades a bet against a price.

## Q2 — Data: small, public, and the important set is missing

Real data in the repo (all of it public-source, freely re-derivable):

| File | Size / rows | What it is |
|---|---|---|
| `artifacts/wow-engine/data/mlb_pitcher_starts_2024_2025_regular_season.csv` | 583 KB / 9,719 rows | Retrosheet-derived MLB pitcher starts 2024–25 (per-start p_out, p_so, p_tbf, …), extracted from their Supabase `wow_mlb_retrosplits_rows` |
| `artifacts/wow-engine/data/mlb_team_batting_by_game_2024_2025_regular_season.csv` | 334 KB / 9,719 rows | Team batting by game, same source |
| `artifacts/wow-engine/data/source_snapshots/wnba/wnba-2026-20260904/*.csv.gz` | ~470 KB total | sportsdataverse WNBA 2026 player game logs, box scores, schedule — with a proper `snapshot_manifest.json` (source URLs, SHA-256 per asset, CC-BY-4.0 license noted) |
| `artifacts/wow-engine/data/research/ncaaf_result_form_forward_features_20261022.json` | 196 KB / 44 events | CFBD-reconstructed NCAAF pregame features; self-flagged `independent_timestamp_attestation: "NOT_ESTABLISHED"`, `archived_pregame_score_claimed: false` |

Referenced but **not present**: the training reports pin nflverse weekly stats CSVs by URL + SHA-256 (`wow_nfl_prop_training_report_v1.json`) — good practice, but the files aren't vendored. Critically, **the parquet behind the headline calibration artifacts is absent**: `wow_nba_calibrated_v3_wow_hist_20261129_nba_nfl.json` cites `source_parquet_sha256: f9f1b588…` for a dataset of 43,715 player-game rows (24/25 + 25/26 train, 26/27 holdout) including a `closing_line` column. That dataset is the single most valuable data object implied by the repo, and it is not in the repo — its metrics cannot be independently re-run from what's here.

**Odds: nothing banked.** Odds are fetched live through a credential proxy for The Odds API v4 (`artifacts/wow-odds-proxy/`, `artifacts/wow-odds-router/` — allowlisted GET endpoints, key held server-side on Render). A closing-line capture module exists for NCAAF (`artifacts/wow-engine/ncaaf_closing_capture.py`) but no captured closing-line dataset is in the repo.

**Schema:** `supabase/migrations/` contains exactly **one** migration — `20261125_wow_slip_ledger.sql` — and it is well built: append-only `wow_slip_snapshots` + `wow_slip_grades` tables with `can_execute = false` enforced as a CHECK constraint, update/delete revoked even from service_role, and a `wow_archetype_performance` view computing leg hit rate, ROI, fragile-win share, and a `clears_promotion_gate` flag (≥100 decided legs AND hit rate > 0.56). (The repo's ~201 `.sql` files overall are mostly capability/migration SQL scattered under `artifacts/wow-engine/`.) A real schema — for a ledger that, in-repo, has graded one slip.

**`wow-server-files.zip` table of contents** (7 entries, listing only, not extracted): `app.py`, `wow_daily_scan.py`, `results.py`, `player_logs.py`, `requirements.txt`, `app.ts`, `index.ts` — an older server snapshot, source only, no data.

## Q3 — Modeling methods: two layers, and the real one is offline

**Layer 1 — the live "engine" (what the Custom GPT talks to).** `artifacts/flask-scoring-api/` — a 1.7 MB `app.py` plus a `gate_engine/` package (~59k lines across its modules in the sampled listing; 1,300 `test_*.py` files repo-wide). Its probability core is `gate_engine/hit_probability.py`: for NBA/WNBA counting stats, a **Poisson CDF with λ = the player's L10 game-log mean**; normal CDF for continuous stats. Around that sit source grading with label ceilings (`source_grade.py`: grade C/D or no-timestamp caps a row at RESEARCH_INTEREST), an EV gate with friction (`ev_gate.py`, `execution_friction.py`), correlation/exposure gates, and a terminal reducer assigning one of 12 terminal buckets. The Custom GPT instructions (`WOW-BETTING-ENGINE-GPT-INSTRUCTIONS.md`, 171 lines) are explicitly subordinate: the GPT formats and explains, but `MONEY_QUALIFIED`/`FINAL_APPROVED` labels must come from the backend. So the parent agent's "prompt text with governance around it" read is correct **for the live path** — its model is L10-mean Poisson, which our stack surpassed long ago.

**Layer 2 — the offline fitted models (the actual good stuff).** Never wired to publish (`probability_publishable: false` on every artifact), but real:

- **`wow/training/calibrate_offline.py` (517 lines)** — the best single file in the repo. Per NBA/NFL prop market: sklearn Ridge (GridSearchCV over alpha) on standardized, median-imputed features (prior 5g/10g averages, minutes, FGA, home, opponent defensive edges), with the predictive distribution chosen per market — **NB2** for counts (method-of-moments overdispersion), **Gamma** for yards/points, heteroskedastic normal otherwise (variance fit by NNLS). Validation hygiene is legitimately strong: folds are **whole UTC days with a full-day embargo**, feature selection uses only the earliest fold, season-weighted training (24/25 at 0.5), and a strict certification gate (see Q4). The shipped artifact (`artifacts/offline_calibration/wow_nba_calibrated_v3_wow_hist_20261129_nba_nfl.json`, generated 2026-11-29) carries full coefficients, scaler stats, and holdout metrics for 12 markets × 43,715 train / 4,400 validation rows: e.g. player-points RMSE 6.1825 vs 6.274 baseline (+1.46%), Brier 0.24788 vs 0.24914 — **tiny edges, honestly reported**, and player-fta honestly marked `HOLD_FAILED_GATE`. The consuming scorer (`wow/scoring/offline_calibrator_scorer.py`) computes exact P(over/under/push) from the frozen artifact and refuses to score failed-gate markets.
  - **One inconsistency worth naming:** the artifact marks 11 markets `CERTIFIED_CANDIDATE / gate_passed: true` while its own holdout metrics say `line_eval_mode: "pseudo_line_prior10g"` — i.e. evaluated against the prior-10-game average, not real lines. The committed training code says `gate_passed = bool(has_real_lines) and …`, under which those markets **could not** have passed. The artifact also lacks the `source_provenance` block the committed code writes. Conclusion: the artifact was produced by an earlier/different build (likely on Replit) than the code beside it; its "certified" labels do not satisfy the repo's own gate as written.
- **`scripts/train_mlb_pitching_outs.py`** (siblings for strikeouts, plate appearances, pitch composition) — a two-regime negative-binomial mixture for pitcher outs: P(Outs=k) = p_short·NB(μ_short) + (1−p_short)·NB(μ_normal), with per-pitcher empirical-Bayes shrinkage toward league regime means and every feature computed in a single forward pass over chronologically sorted starts (leakage-safe by construction, and the docstring says so precisely). Trained on the 9,718-row Retrosheet extract above.
- **`artifacts/wow-engine/mlb_1ip_empirical_pmf.py` + `MLB_1IP_EMPIRICAL_MODEL_DECISION.md`** — first-inning pitch-count model selection done right: three candidates (Gaussian event tree, pitcher-shrunk empirical PMF, league aggregate empirical PMF) compared on a clean 2024-train/2025-holdout split (Brier 0.2122 / 0.2096 / 0.2068; ECE 0.0524 / 0.0302 / 0.0148), the simplest winner advanced, still shadow-only.
- **`artifacts/wow-engine/data/wow_nfl_attd_platt_replay_calibrator_v1.json`** — Platt scaling for NFL anytime-TD probabilities with 18-fold walk-forward OOF evidence (4,318-row 2025 holdout: raw Brier 0.161824, Platt 0.161829, isotonic 0.162039; ECE ~0.016–0.022). Notably honest: Platt did **not** beat raw on the holdout, and the artifact's lifecycle state is recorded as `CHALLENGER_NOT_PROMOTED`, `probability_publishable: false`. The companion training report (`wow_nfl_prop_training_report_v1.json`) shows Brier 0.1618 vs 0.1738 for a naive L10 baseline on nflverse data.
- **WNBA Poisson log-GLM** (`wow_wnba_prop_training_report_v1.json`) — blend-weight selection by inner-validation deviance; holdout deviance ratio vs naive 0.9979 (assists) — a ~0.2% improvement, reported without cosmetics, `probability_publishable: false`.

So: concrete algorithms exist — ridge+NB2/Gamma distributional prop models, EB-shrunk NB mixtures, empirical PMFs, Platt/isotonic calibration with walk-forward evidence. All of it is the same family as (and mostly simpler than) what our stack already runs, and none of it has ever been exposed to a real price: every probability evaluation is against a pseudo-line (prior-10g average) or a naive baseline, never against a book's closing line with a vig, so **no artifact in this repo demonstrates an edge over a market**.

## Q4 — Transferable ideas: a short, real list

Most of the apparatus (terminal buckets, GPT instruction reconciliation, reducer governance) is process machinery our stack doesn't need. Four patterns are genuinely worth taking, all discipline rather than modeling:

1. **Refuse-to-fit provenance gate** (`wow/training/calibrate_offline.py`, `run_calibration()`): training hard-fails unless the source parquet's SHA-256 matches a feeder receipt **and** an injected source-provenance verifier attests the capture/rights chain. Fitting refuses to start on unattested data. We hash banked data; we do not gate fitting on attestation this cleanly.
2. **Certification requires real lines** (same file): `gate_passed` is impossible unless the holdout carries ≥30 real closing lines; pseudo-line evaluation is labeled `line_eval_mode` in the artifact and can never certify. Related: the gate's Brier comparator is a **frozen training-rate** baseline, with an explicit code comment that the holdout-oracle Brier "never participates" — a subtle anti-leakage choice in gate design itself. (Their shipped artifact violates their own rule — take the code, not the artifact.)
3. **Fragile-win share as a first-class grading metric** (`artifacts/wow-engine/wow_slip_grader.py`: a win is fragile if its margin ≤ `FRAGILE_WIN_MARGIN`; the SQL view in the slip-ledger migration surfaces `fragile_win_share_pct` next to hit rate and ROI, and the promotion gate is encoded in SQL: ≥100 decided legs AND hit rate > 0.56). A cheap, honest "how lucky were the wins" diagnostic we don't currently compute.
4. **Fail-closed missing-data semantics, named and postmortemed**: the Rule 0 postmortem (Q1) and the scorer's `require_complete_features` mode — at the publication boundary, a missing feature is a typed rejection, never a silent median fill. Our pregrade bank already nulls with enumerated reasons; their version adds the rule that *imputation used in training is banned at the scoring boundary*, which is a sharper line than ours.

Also creditable but not new to us: full-board terminal accounting (every row lands in a bucket; counts must reconcile or `RUN_INVALID — ROW_COUNT_MISMATCH`), and day-grouped embargoed folds. Their hit-rate promotion gate (>0.56 at n≥100) is strictly weaker than our CLV-based ladder.

**Everything else: none.** No market-inventory, sizing, or audit format beyond the above beats what we already run; Kelly appears only as prompt-level instruction ("composite slip-level only", "quarter-Kelly max" for uncalibrated rows), not as verified code in the files sampled.

## Q5 — Provenance reality check

Factual signals, all from the repo and the GitHub API:

- **One human.** Repo created 2026-05-15; HEAD commit 2026-12-02T04:00Z. Commit authorship on recent commits: the owner `gregoryharper84-ship-it` (Greg) merges everything; the code commits themselves are authored by **"Codebuff Agent"** (`codebuff@localhost`) with `🤖 Generated with Codebuff` trailers, on branches named `freebuff/<hash>`. Pull request numbers reach **#2981** — i.e. ~2,981 PRs and 5,782 commits in ~200 days, roughly 29 commits/day sustained. That cadence is agent-generated, human-merged.
- **The build process is in the repo.** `attached_assets/` holds **280 files named `Pasted-*.txt`** — verbatim pasted ChatGPT/Claude conversation transcripts (acceptance verdicts, patch approvals, debugging sessions) that were fed to Replit Agent, the other builder (`.replit`, `replit.md`, `artifacts/*/.replit-artifact/` throughout). A governance note in `scripts/train_mlb_pitching_outs.py` reads: a human/governance step "(WOW governance: Greg as ratifier while ChatGPT is out of credit)" decides registration — the owner is the ratifier of AI output, and at least once the process waited on a ChatGPT credit balance.
- **Effort is real; operation is not.** 2,584 Python files and ~1,300 test files is a lot of generated-and-tested code, and the status docs are unusually candid (V17_PRODUCTION_STATUS.md corrects its own earlier summaries, distinguishes certification from publication, and reports `probability_publishable: true = 0` of 13). But the same document confirms the endpoint of all of it: `WOW_CAN_EXECUTE=false`, `WOW_DRY_RUN_ONLY=true`, "No wager/order execution path is authorized."

**Bottom line for Q5:** one person's AI-agent-orchestrated research build — Codebuff and Replit Agent writing, ChatGPT/Claude reviewing, Greg ratifying — maintained with real discipline and unusual honesty about its own limits. It is not, and by its own records has never been, a working betting operation.

---

### Appendix — key receipts

- Results log: `WOW-RESULTS-LOG.md` — 58 lines, 1 entry, 4 legs, no prices.
- Best modeling code: `wow/training/calibrate_offline.py`; artifact inconsistency: `artifacts/offline_calibration/wow_nba_calibrated_v3_wow_hist_20261129_nba_nfl.json` (`gate_passed: true` × 11 with `line_eval_mode: "pseudo_line_prior10g"` vs code's `bool(has_real_lines)` requirement).
- Honest non-promotion: `artifacts/wow-engine/data/wow_nfl_attd_platt_replay_calibrator_v1.json` (`CHALLENGER_NOT_PROMOTED`; Platt 0.161829 vs raw 0.161824 Brier on 4,318 holdout rows).
- Never-published status: `artifacts/wow-engine/V17_PRODUCTION_STATUS.md` (`probability_publishable: false` × 13 bridges).
- Ledger schema: `supabase/migrations/20261125_wow_slip_ledger.sql` (the only supabase migration).
- Clone: `~/workspace/beezy/wow-dig/clone/repo`, 79 MB, shallow (depth 1) — commit-cadence figures above are from the GitHub API, not the shallow clone.
