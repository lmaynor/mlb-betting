# SGPLab Free-Surface Sweep — Inventory (Dec 29, 2026)

Every page below was fetched and read on Dec 29, 2026, at an ordinary research pace. Nothing was rate-limited or blocked. No account was created, nothing was paid, and SGPLab was not contacted. Full findings: REPORT.md in this folder.

## Research articles (1 found on the whole site)

| Page | URL | What it is |
|---|---|---|
| How Weather Impacts NFL Betting | https://sgplab.com/research/how-weather-impacts-nfl-betting | The site's only long-form study (published Dec 4, 2026). Open-Meteo archive matched to 5,500+ outdoor NFL games 1999-2025 and 4,300+ CFB 2023-25; alt unders 4.5-7.5 below the total returned +24% over 301 rain-at-kickoff games; books shift the total ~0.7 pts for rain and do not reshape the ladder. Read in full. |

A research newsletter exists (Kit/ConvertKit). Sign-up was barred by Luc's order; contents unexamined, unadopted.

## Free web tools (no sign-in)

| Tool | What it computes | Data basis as printed on the page |
|---|---|---|
| Hit Rates | Per-player over/under hit rates with flat-1u record, units, ROI | Selectable book (default DraftKings); graded at each game's closing line and price |
| Combo Hit Rates | Joint hit rate for any leg set (player stats mixable with spread, moneyline, game/team totals), per-leg direction, league average, player count, % of games graded, estimated "vs prices" and fair price | Consensus closing lines, player's last 50 games; vig on yes-only legs is estimated because no "No" price exists (stated on the page) |
| Prop Lab | Pooled prop results filtered by player, opponent, spread, total, home/away, weather, season, book, line, price | The book's real closing line, pushes excluded; multiplicity warning printed on the page |
| Ladder | Main line plus every alt rung above, graded rung by rung | Selected book's closing prices; stake schedule 0.5/0.25/0.2/0.15/0.05 units by distance (1.15u per ladder) |
| Volatility | Per-player residual swing vs that game's line, own lean removed, benchmarked vs similar-line players; VOL 1.0 = typical | Posted-line games only, lines from 2023, under-15-snap games excluded; page prints its own persistence verdict per stat |
| Snap Counts | Offensive snap, target, and carry shares | Pro Football Reference snaps; play-by-play targets/carries; shares are totals over the window, not averages of weekly percentages |
| Red Zone | Target/carry shares inside the 20/10/5 | Games the player actually played; red-zone snap counts not published in-season (stated, not estimated) |
| Game-Day Weather | Per-game forecast: rain (game window and 2h pre-kickoff separately), wind avg/gust, temperature, game total, study-keyed flags; live NWS airport reading inside 3h of kickoff | Open-Meteo forecast, refreshed hourly, up to 16 days out; NFL and CFB |
| Team Volatility | Share of a team's games decided by T+ against the close, split big covers/big misses; index 100 = typical | Consensus closing total; persistence checked 2024-26 on the page (near zero everywhere except NBA totals big-over share ~+0.4) |
| Uncertainty Index (team-pred) | Market Miss (prop results vs closing line, 100 = typical, ± = noise) and Market Shift (tonight's lines vs recent base rates) | Per league; this season's NFL Market Miss leader at fetch: Tampa Bay 111 ± 8.9 |
| SGP Calculator | Real Novig SGP price (FanDuel/bet365/BetMGM/Caesars with Pro) next to SGPLab's fair price | https://sgplab.com/sgp-calculator; partly account-gated; inventoried, not adopted as an input |
| Per-game pages | Per-game tool views for upcoming slates | Site navigation |

Sports covered: NFL, NBA, NHL, MLB, WNBA, CFB.

## Combo boards sampled (leads only; full numbers in REPORT.md)

NBA, last 50, main lines: PTS+REB overs; REB+AST overs; 3PM+PRA overs; AST under + team covers spread; R+A over + game total over.
NFL, last 50, main lines: pass attempts + completions overs; pass yards + attempts overs; pass yards + completions overs (https://sgplab.com/combo-hit-rates/nfl?legs=pass_yds:over,pass_cmp:over and siblings).

## Connect page: the MCP catalog (27 tools; not adopted, paid)

slate, projections, lines, hit_rates, combo_hit_rates, player_card, player_correlation, team_correlation, league_correlations (realized phi of common SGP combos league-wide), prop_splits, ladder, volatility (residual swing after removing volume-expected swings), team_duos, key_numbers, alt_lines, hold (average vig by book and market from closing two-way prices), game_flow (rotation effects from play-by-play), team_predictability, minutes_overlap (teammate floor-sharing vs a minutes-alone prediction; 1.0 = independent), prop_backtest, describe_data, query_data (read-only DuckDB SQL; Pro only), role_changes, rotations, play_style, team_volatility, onoff_tonight.

Catalog facts as printed: covers NFL/NBA/NHL/MLB/WNBA/CFB; graded against real closing lines; upcoming lines are consensus (median across books, pick'em sites excluded, at least 2 books); no per-book current prices; rate limit 120 calls per 10 minutes. Third-party directory listings said 22 tools; the page itself lists 27 and is authoritative.

## Pricing, sign-in, about, terms

| Page | Facts taken |
|---|---|
| Pricing | Pro $300/yr ($29.99/mo shown on the sign-in page). Every research tool free on the web with no account. |
| Sign-in / free account | Free account adds: today's top 2 SGP Builds, SGP Calculator, 3 slip remixes/day, 1 parlay build/day, 1 deep research question/day in Claude or ChatGPT (one question = one burst of tool calls); allowances reset midnight ET. No account was created; none of this is adopted. |
| About | RWP Partners LLC (New Jersey), independent; sells no picks, takes no wagers. Standards: sample size travels with the number; results indistinguishable from chance reported as such; negative checks on their own ideas published. |
| Disclaimer / Terms (Nov 25, 2026) | Every number describes the past; nothing is a pick or a prediction; data collected from third parties automatically, no accuracy warranty. |
