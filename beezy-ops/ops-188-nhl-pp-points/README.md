# OPS-188 — NHL Power-Play Points thick model (queue slot #6)

Status: BUILT, NOT FINAL — awaiting Neon review; grade NOT RUN
(owner-deferred, Dec 10, 2026: build now, grade later).

Bottom-up PPP model: direct Negative Binomial count fit with a
multiplicative PP-opportunity exposure leg, causal EWM features (PPP
rates, share of team PP goals, shots-file PP shot share, team PP
environment, opponent penalty-taking/PK), tier-modeled dispersion.
Market odds are the grading witness only, never an input. Coordinates
with OPS-186 (NHL Points): shared masters, shared causal script
conventions, preregistered coherence diagnostic instead of deriving PPP
from the points distribution.

Grading is FORWARD-ONLY: no historical PPP price panel exists
(BettingPros carries no PPP series). The panel is built from the
BestBook tape (from 2026-11-30) with every shard column stored
(PREREG shard plan). The grade is gated on accrual (Gate 1: 150 settled
lined player-games; Gate 2: 500) and on memory (>= 1.5 GB available).

Locked grade command (from this directory):

    ~/workspace/.minutes-venv/bin/python run_grade.py

Preregistration: ~/workspace/beezy/ops-188-nhl-pp-points/PREREG.md
Agy ruling: ~/workspace/beezy/argon-rulings/RUL-20261210-OPS-188-nhl-pp-points-agy.md
Consult pack: ~/workspace/beezy/consult-packs/OPS-188-consult-pack.md
Build report: ~/workspace/beezy/OPS-188-NHL-POWER-PLAY-POINTS-2026-12-10.md
