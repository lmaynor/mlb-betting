# Module 6 Gap Audit — RES-12b (Batch 2)

Source spec: `~/workspace/beezy/argon-rulings/RUL-20261117-profitable-market-spec-verbatim.md` (Module 6)  
Coordinator packet: `~/workspace/beezy/res12-batch2-packet.md`  
Date: 2026-11-18

---

## Audit Summary Table

| Requirement | Spec Item | Status | Location / Details | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Copula Pricing** | §6.1 `copula_joint_prob` | **EXISTS** | `ev/sgp_book_pricer.py` (`copula_joint`, L75-146) | Uses `scipy.stats.multivariate_normal.cdf` & `norm.ppf`. Mathematically identical to Gauss-Hermite quadrature. |
| **Predict Book SGP Odds** | §6.1 `predict_book_sgp_odds` | **EXISTS** | `ev/sgp_book_pricer.py` (`predict_book_sgp_odds`, L306-385) | Parameterized $(1 + h_{\text{book}}) \cdot P_{\text{copula}}$ calculation. |
| **Fit Book SGP Params + Persistence** | §6.1 `fit_book_sgp_params` | **EXISTS** | `ev/sgp_book_pricer.py` (`fit_book_sgp_params`, L485-610; `load_book_sgp_params`, L274; `save_book_sgp_params`, L288) | Fits $(\rho, h)$ using `scipy.optimize.curve_fit` and persists to `data/sgp_book_params.json`. |
| **Archetype: `nba_reb_ast_10_10`** | §6.1 Archetypes | **EXISTS** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nba_reb_ast_10_10"]`) | NBA 10+ Reb + 10+ Ast vs Triple-Double ($\rho_{\text{true}} = 0.22$). |
| **Archetype: `nba_dd_proxy`** | §6.1 Archetypes | **ADDED** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nba_dd_proxy"]`) | NBA 10+ Pts + 10+ Reb/Ast vs Double-Double ($\rho_{\text{true}} = 0.18$). |
| **Archetype: `nba_pts_reb_vs_pr`** | §6.1 Archetypes | **EXISTS** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nba_pts_reb_vs_pr"]`) | NBA Over Pts + Over Reb vs PR combo market ($\rho_{\text{true}} = 0.15$). |
| **Archetype: `nba_pts_ast_vs_pa`** | §6.1 Archetypes | **EXISTS** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nba_pts_ast_vs_pa"]`) | NBA Over Pts + Over Ast vs PA combo market ($\rho_{\text{true}} = 0.18$). |
| **Archetype: `nba_reb_ast_vs_ra`** | §6.1 Archetypes | **EXISTS** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nba_reb_ast_vs_ra"]`) | NBA Over Reb + Over Ast vs RA combo market ($\rho_{\text{true}} = 0.22$). |
| **Archetype: `nhl_goal_ast_vs_pts`** | §6.1 Archetypes | **EXISTS** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nhl_goal_ast_vs_pts"]`) | NHL 1+ Goal + 1+ Assist vs 2+ Points ($\rho_{\text{true}} = 0.25$). |
| **Archetype: `nhl_pp1_linemate_stack`** | §6.1 Archetypes | **EXISTS** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nhl_linemate_pts_stack"]`) | Existing canonical name `nhl_linemate_pts_stack` preserved to avoid duplication per coordinator packet §29. |
| **Archetype: `nfl_qb_wr_stack`** | §6.1 Archetypes | **EXISTS** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nfl_qb_wr_stack"]`) | NFL QB Pass Yds + WR Rec Yds stack ($\rho_{\text{true}} = 0.35$). |
| **Archetype: `nfl_td_yds_stack`** | §6.1 Archetypes | **ADDED** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["nfl_td_yds_stack"]`) | NFL Anytime TD + Rush/Rec Yds stack ($\rho_{\text{true}} = 0.32$). |
| **Archetype: `mlb_qs_proxy`** | §6.1 Archetypes | **ADDED** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["mlb_qs_proxy"]`) | MLB Quality Start / Pitcher 6+ Ks + 18+ Outs ($\rho_{\text{true}} = 0.48$). |
| **Archetype: `mlb_hit_tb_proxy`** | §6.1 Archetypes | **ADDED** | `ev/sgp_book_pricer.py` (`SGP_ARCHETYPES["mlb_hit_tb_proxy"]`) | MLB Batter 1+ Hit + Over 1.5 Total Bases ($\rho_{\text{true}} = 0.72$). |
| **Synthetic SGP Proxies Builder** | §6.2 Function 1 | **EXISTS** | `ev/sgp_proxy_builder.py` (`build_sgp_proxy_candidates`, L754-970) | Candidate dataclass is `SgpCandidate`. |
| **Cross-Game Parlay Amplifiers** | §6.2 Function 2 | **ADDED** | `ev/sgp_proxy_builder.py` (`build_cross_game_parlay_amplifiers`, `CrossGameParlayAmplifier`) | Selects top single-leg EV $\ge 4\%$ plays across games at same book, computes multiplicative parlay EV and Quarter-Kelly fraction. |
| **SGP Betslip Deep Link Generator** | §6.2 Function 3 | **EXISTS** | `ev/sgp_book_pricer.py` (`build_sgp_deeplink`, L704-786) | Generates deep links for DraftKings, FanDuel, and major sportsbooks. |
| **UI Placement** | §6.2 UI Placement | **NOT DONE** | Frontend / Next.js routes (`/edge`, `/ev/games`) | Site wiring is fenced off in Batch 2 (SIGNAL-ONLY backend, no site wiring, no deployment). Recorded as Batch 3 / IA item per packet §75. |

---

## Detailed Notes

1. **Gaussian Copula Integration:**
   `ev/sgp_book_pricer.py` implements `copula_joint(probs, rho_or_corr)` which evaluates joint probabilities under Gaussian copula using `multivariate_normal.cdf` and unit diagonal normalization. This fulfills all requirements of §6.1.

2. **Archetype Registry Expansion:**
   Four missing archetypes (`nba_dd_proxy`, `nfl_td_yds_stack`, `mlb_qs_proxy`, `mlb_hit_tb_proxy`) have been added to `SGP_ARCHETYPES` with empirical $\rho_{\text{true}}$ values matching the spec:
   - `nba_dd_proxy`: $\rho_{\text{true}} = 0.18$, `direct_market="double_double"`
   - `nfl_td_yds_stack`: $\rho_{\text{true}} = 0.32$
   - `mlb_qs_proxy`: $\rho_{\text{true}} = 0.48$
   - `mlb_hit_tb_proxy`: $\rho_{\text{true}} = 0.72$

3. **Cross-Game Parlay Amplifier Added:**
   `build_cross_game_parlay_amplifiers` and `CrossGameParlayAmplifier` have been additively introduced in `ev/sgp_proxy_builder.py`. They enforce:
   - Single-leg $+EV \ge 4.0\%$ (`ev >= 0.04`)
   - Independent cross-game legs from the same sportsbook or exchange
   - Multiplicative EV compounding: $\text{EV}_{\text{parlay}} = \prod (P_{\lambda,i} \cdot d_i) - 1.0$
   - Fractional Quarter-Kelly sizing: $f = 0.25 \cdot \text{EV}_{\text{parlay}} / (\prod d_i - 1.0)$ for $\prod d_i > 1$

4. **UI Placement Fencing:**
   UI placement (attaching `sgpProxies` callout cards to Player Inspector and Game Deep-Dive Drawer) is explicitly deferred to Batch 3 / IA workstream to preserve the SIGNAL-ONLY and no-deployment boundary.
