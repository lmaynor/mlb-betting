"""nfl.stage1 -- Stage 1 predict-the-close retest harness (RUL-20261129 follow-up).

Grades fundamental NFL prop engines on the test that was never run: can the engine's
probability, produced as of the open, predict the de-vigged closing probability better
than the opening probability itself predicts it? Two stacks head-to-head (hierarchical
generative engine vs leak-purged XGBoost), identical scorer, Neon's Stage 1 bars.
"""
