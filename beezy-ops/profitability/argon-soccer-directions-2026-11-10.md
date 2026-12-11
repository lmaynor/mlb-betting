# Argon direction consult: soccer vertical (Nov 10, 2026, Argon High, Beezy fyi notebook)

Source packet: ~/workspace/beezy/argon-packets/tonight-soccer-direction.md
Evidence: ~/workspace/beezy/profitability/soccer-validation.md

## Argon's ruling (summary; full verbatim in the session chat "036ec4ea8b42d5a1")

Premise accepted: a team-level Dixon-Coles engine on $0 public data has zero edge over the sharp soccer market (1X2 log loss 0.9915 vs 0.9670; mean price CLV -4.08% over 1,269 EPL matches). Pivot the soccer pipe to market-consensus dislocation (Engine 1) against Kalshi -TIE legs and lagging soft books.

Direction 1: KILL standalone Dixon-Coles model edges on EPL + UCL match markets. Remove standalone model-vs-market edge plays from soccer/game/run_daily.py and clamp the model logit blend weight to c = 0.0 on all live surfaces. Verification: 0 public or Discord plays driven by standalone Dixon-Coles (c > 0) across EPL/UCL slates from the Nov 21, 2026 EPL resumption.
Direction 2: RETARGET the Kalshi soccer scanner (ev.kalshi_game_legs + ev/game_odds_board.py) to anchor on the de-vigged ParlayAPI 3-way consensus, prioritizing -TIE. Gate 1 (Nov 21-25 matchweek probe): ParlayAPI >= 6 books per EPL/UCL 3-way match and verified Kalshi margin grammar + ask liquidity <= 4c width within 6h of kickoff; < 4 books = kill Direction 2. Gate 2: N = 150 shadow signals at >= +3.0% EV vs consensus, require mean price CLV >= +1.5% with t >= 2.0 vs kickoff consensus close and net paper ROI > 0; futility stop at N = 75 if mean CLV < 0.
Direction 3: PARK soft-book secondary markets (totals 1.5/3.5, BTTS, soccer_other props) until the Nov 21-25 probe: unpark to a leave-self-out consensus scanner only if >= 5 books quote those markets, then N = 200 shadow alerts must hit CLV >= +1.5% (t >= 2.0); < 5 books converts PARK to KILL.
Direction 4: KILL expansion to La Liga, Bundesliga, Serie A, Ligue 1 on Dixon-Coles. Zero credits, zero jobs.
(a) EPL 1X2 vs Pinnacle close: dead for standalone modeling; UCL dead alongside (no Understat UCL page, no football-data UCL corpus, PR #173 tied UCL's gate to EPL's).
(c) Reep register: fix ONLY the active 2026-27 EPL/UCL rosters (the live ParlayAPI-to-Kalshi identity bridge Direction 2 needs); historical alias repair is worth zero. If Direction 2 dies at Gate 1, do not fix Reep at all.
(d) validated flag: never flips for Dixon-Coles rows; those rows are removed, not left as permanent false noise. Dislocation rows flip only when ALL hold: >= 6-book de-vigged consensus anchor (>= 4 incl. Pinnacle), N >= 250 graded forward shadow signals logged >= 30 min pre-kickoff at stake 0, mean price CLV >= +1.5% (t >= 2.0) vs kickoff consensus close, log-loss skill vs venue implied probability, and net paper ROI > 0 after fees. If mean CLV < 0 at N = 100, kill the soccer feed and remove the vertical.
RECOMMENDED FIRST MOVE (Argon): execute Direction 1 during the international break: clamp c = 0.0 in run_daily.py and rewire ev.kalshi_game_legs to require the de-vigged ParlayAPI consensus before EPL resumes Nov 21.
