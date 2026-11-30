# Pinned to a specific digest, not the floating `python:3.11-slim` tag --
# see docs/solutions/conventions/cloud-build-layer-caching.md. A floating
# tag gets silently re-pointed by upstream (a Debian security rebuild, most
# often) between deploys, which invalidates Docker's layer cache for EVERY
# instruction after this FROM regardless of caching mechanism -- confirmed
# live 2026-09-01 (a `--cache-from` build still re-pulled a newer base and
# fully rebuilt). Pinning trades "silent automatic base patches" for a
# stable, cacheable base -- bump this digest deliberately every few months
# (or sooner for a known CVE): `docker pull python:3.11-slim` then
# `docker inspect --format='{{index .RepoDigests 0}}' python:3.11-slim`.
FROM python:3.11-slim@sha256:d1e9ca7c4e78d1e8ecadb5d44bfc8e956e7a65b659a9950f569f243d72b326d0

# System deps: poppler-utils only -- `pdftotext -bbox` is required by
# nba/data/nba_injury_report.py (official NBA injury report parser, banked by
# scripts/bank_nba_designations.py). Without it the parser fails closed
# (PdfToolMissing, never a guessed parse). No build deps: pg8000 is
# pure-Python (no libpq), all pip packages install from prebuilt manylinux wheels.
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first (layer cache).
# Uninstall nvidia-nccl-cu12 (300MB, pulled transitively by xgboost) in the SAME
# RUN step so it is never committed to a layer -- removing it in a later RUN would
# not shrink the image, since layers are additive.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip uninstall -y nvidia-nccl-cu12 2>/dev/null || true

# Source layers, ordered coldest-first by measured change frequency (git file
# touches, Sep-Nov 2026, in parentheses) so the most-edited trees land in the
# LAST layers and a routine change invalidates the fewest layers after it.
# Reordering COPYs cannot change the final image contents -- no RUN steps
# intervene between them -- it only moves layer boundaries. Before this
# reorder, ev/ (367, the hottest tree by 3x) sat mid-file, so the most common
# deploy invalidated the contest/, scripts/, main.py and setup.py layers plus
# the editable install below; now an ev/-only change rebuilds just the ev/
# layer, the accuracy artifact, and the editable install.
COPY tweet_drafter.py .
COPY main.py          .
# soccer/ pillar (EPL + UCL game lines): ev.daily_projections imports soccer.game.run_daily; without it the soccer board never builds
COPY soccer/        ./soccer/
# mlb/ pillar: runners/, training/, systems/{HR_Pro, NRFI_Pro_System, ...}
COPY mlb/           ./mlb/
COPY mlb_core/      ./mlb_core/
COPY nfl/           ./nfl/
COPY nhl/           ./nhl/
# contest/: the play-money Bankroll Challenge engine (main.py registers /api/contest/* from it; OFF unless CONTEST_ENABLED)
COPY contest/       ./contest/
COPY nba/           ./nba/
# One-off ops script reused by mlb.analysis.ev_remediate (Cloud Run Job
# mlb-ev-remediate). Only this file -- the rest of scripts/ is local/ops tooling.
COPY scripts/backfill_ev_history.py ./scripts/backfill_ev_history.py
# Kalshi RFQ recorder (Cloud Run Job mlb-kalshi-rfq-recorder, deploy/setup_kalshi_rfq_recorder.sh): production-readonly, GET-only.
COPY scripts/kalshi_rfq_daemon.py ./scripts/kalshi_rfq_daemon.py
# Tape schema v2 derived-Parquet finalize: the daemon imports scripts.rfq_tape_finalize at record-mode
# startup (previous-day finalize rides the job lifecycle). Without this COPY the in-image import fails
# with ModuleNotFoundError (seen on the 2026-11-24 verification run); the repo-root run on a dev
# checkout masks it. Guarded by tests/test_rfq_image_packaging.py.
COPY scripts/rfq_tape_finalize.py ./scripts/rfq_tape_finalize.py
# NBA designation banker (official injury reports; disabled by default -- needs --execute + MINUTES_RUN_ENABLED=1).
COPY scripts/bank_nba_designations.py ./scripts/bank_nba_designations.py
COPY scripts/bank_first_scorer.py ./scripts/bank_first_scorer.py
COPY scripts/derive_first_scorer_outcomes.py ./scripts/derive_first_scorer_outcomes.py
COPY scripts/bank_action_network.py ./scripts/bank_action_network.py
# RES-11 Stage 2 shadow (Cloud Run Job res11-shadow, deploy/setup_res11_shadow.sh):
# ev/res11_shadow.py imports the Stage 1 engine from this driver at runtime.
COPY scripts/run_res11_stage1.py ./scripts/run_res11_stage1.py
COPY ev/            ./ev/
# Generated artifact, refreshed on its own cadence; last of the source layers
# so its updates bust nothing but the editable install.
# Out-of-sample accuracy of the projection engine; tweet_drafter's reply_ammo analysis quotes it (optional there).
COPY beezy-vip/lib/engine-accuracy.json ./engine-accuracy.json
COPY setup.py         .

# Install mlb_core as a package (eliminates all sys.path hacks). --no-deps is REQUIRED:
# setup.py reads install_requires from requirements.txt (already installed above), so
# skipping dependency resolution here avoids re-pulling the 300MB nvidia-nccl-cu12 that
# we uninstalled in the requirements layer. Without --no-deps, `-e .` re-installs nccl
# and it ends up baked into the final image.
# This stays AFTER all source on purpose: setup.py calls find_packages() with no
# filter, so it registers every package present in the tree at install time.
# Moving this RUN earlier (before the other pillars are copied) would silently
# shrink the registered package set. It can only move up if setup.py is first
# pinned to find_packages(include=["mlb_core", "mlb_core.*"]).
RUN pip install --no-cache-dir -e . --no-deps

# Cloud Run listens on $PORT (default 8080)
ENV PORT=8080
EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--timeout", "3600", "main:app"]
