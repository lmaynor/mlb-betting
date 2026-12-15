# OPS-187 — NBA Threes thick rebuild

Two-stream threes model (3PA volume NB x three-level shrunk make-rate,
Binomial thinning) over an OPS-184-style minutes distribution (DNP mass +
7-node grid), single dev-fit log-rate shift frozen, all rungs priced.
Paired grade vs a [reconstructed incumbent] (no banked incumbent threes
predictions exist) and two naive baselines. Market odds are a grading
witness only, never an input.

Locked grade command (owner-deferred; see PREREG.md):

    python run.py --stage grade

Refuses to run below 1.5 GB MemAvailable. Data/panels live in outputs/
and the beezy workspace, never in git.
