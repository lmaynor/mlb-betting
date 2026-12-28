# OPS-186 — NHL Points thick model

Dedicated bottom-up model for NHL player Points (goals + assists) props:
a direct Negative Binomial count distribution fit on causal fundamentals
(EWM ice time and per-60 rates, PP-share proxy, a fundamentals-only
game-script vector, opponent concession). Market odds are a grading
witness only, never an input. All rungs priced off the PMF.

Preregistration: `~/workspace/beezy/ops-186-nhl-points/PREREG.md`
(frozen Dec 10, 2026). Spec ruling:
`~/workspace/beezy/argon-rulings/RUL-20261210-OPS-186-nhl-points-agy.md`.

Status Dec 10, 2026: BUILT, NOT FINAL — awaiting Neon review; the holdout
fit/grade is owner-deferred and has NOT run.

## The locked grade command

Run from this directory, when MemAvailable >= 1.5 GB:

```
~/workspace/.minutes-venv/bin/python run_grade.py
```

It builds the dev+holdout panel (or reuses `outputs/`), fits on the frozen
fit window, and grades the frozen holdout (2026-02-01 to 2026-04-15) once
against the preregistered bars, writing `outputs/grade.json`.

Files: `config.py` (frozen windows/bars), `features.py` (causal features +
team script), `model.py` (NB fit/predict + naive and MOD-38 paired arms),
`panel.py` (real-book grading panel), `grade.py` (paired log-loss, ECE,
slope, w*), `run_grade.py` (one-command pipeline, memory-gated),
`test_ops186.py` (synthetic smoke tests incl. a causality test).
Data and panels never enter git.
