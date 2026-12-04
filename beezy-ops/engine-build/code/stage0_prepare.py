"""ENGINE-01 stage 0: derived team-game table + quarantine manifest.

Consumes ONLY the DUCK-02 repaired tables (receipt-verified) plus
games.parquet game_date/home_team_id metadata. Builds:
  tables/team_game.parquet         one row per (game_id, team_id)
  tables/quarantine_manifest.parquet  the 25 uncovered 2025-26 playoff games
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C

C.verify_receipts()
con = C.duck_con()
D2 = C.DUCK02
PG = f"{D2}/player_game_repaired.parquet"
ST = f"{D2}/lineup_stint_repaired.parquet"
RL = f"{D2}/repair_log.parquet"
GM = f"{C.NB}/games.parquet"
os.makedirs(C.TABLES, exist_ok=True)

# ------------------------------------------------------------- quarantine
# Definition (reproduces RUL-20261202 exactly): 2025-26 playoff games with
# possession-weighted lineup resolution < 1.0 in the repaired stint table.
# Slice aggregate under this definition = 0.92878880 (the ruling's 92.88%),
# and the count is exactly 25 (0.48% of 5,255).
con.execute(f"""
CREATE OR REPLACE TEMP TABLE quar AS
SELECT game_id, season, season_type,
       count(*) AS n_stints,
       sum(n_poss) AS n_possessions,
       sum(CASE WHEN lineup_resolved THEN n_poss ELSE 0 END) / sum(n_poss)
           AS poss_res_share
FROM '{ST}'
WHERE season = '2025-26' AND season_type = 'playoffs'
GROUP BY ALL
HAVING poss_res_share < 1.0
ORDER BY game_id
""")
n_quar = con.execute("SELECT count(*) FROM quar").fetchone()[0]
agg = con.execute(f"""
SELECT sum(CASE WHEN lineup_resolved THEN n_poss ELSE 0 END) / sum(n_poss)
FROM '{ST}' WHERE season = '2025-26' AND season_type = 'playoffs'
""").fetchone()[0]
print(f"quarantine games: {n_quar}; slice aggregate resolution: {agg:.8f}")
assert n_quar == 25, f"quarantine count {n_quar} != 25 (RUL-20261202)"
con.execute(f"""
COPY (SELECT *, 'uncovered_2025_26_playoff_lineup_resolution' AS reason,
             CURRENT_TIMESTAMP AS manifested_at FROM quar)
TO '{C.TABLES}/quarantine_manifest.parquet' (FORMAT PARQUET)
""")

# ------------------------------------------------------------- team-game
con.execute(f"""
CREATE OR REPLACE TEMP TABLE team_game AS
WITH pts AS (
    SELECT game_id, team_id, any_value(is_home) AS is_home,
           any_value(season) AS season, any_value(season_type) AS season_type,
           any_value(split) AS split,
           sum(pts) AS pts, count(*) AS n_players
    FROM '{PG}' GROUP BY game_id, team_id
),
poss AS (
    SELECT game_id,
           sum(n_home_poss) AS home_poss, sum(n_away_poss) AS away_poss,
           sum(coalesce(home_pts, 0) * CASE
                 WHEN end_abs <= 2160 THEN 1.0
                 WHEN start_abs >= 2160 THEN 0.0
                 WHEN end_abs > start_abs
                   THEN least(1.0, greatest(0.0,
                     (2160.0 - start_abs) / (end_abs - start_abs)))
                 ELSE 0.0 END) AS q3_home_pts,
           sum(coalesce(away_pts, 0) * CASE
                 WHEN end_abs <= 2160 THEN 1.0
                 WHEN start_abs >= 2160 THEN 0.0
                 WHEN end_abs > start_abs
                   THEN least(1.0, greatest(0.0,
                     (2160.0 - start_abs) / (end_abs - start_abs)))
                 ELSE 0.0 END) AS q3_away_pts,
           sum(CASE WHEN start_abs < 2160 AND end_abs > 2160 THEN 1 ELSE 0 END)
             AS n_stints_straddling_q3
    FROM '{ST}' GROUP BY game_id
),
meta AS (
    SELECT game_id, game_date, home_team_id, away_team_id,
           final_home_score, final_away_score
    FROM '{GM}' WHERE split IN ('train', 'oos')
),
base AS (
    SELECT p.game_id, p.team_id, p.is_home, p.season, p.season_type, p.split,
           p.pts, p.n_players,
           o.pts AS opp_pts,
           CASE WHEN p.is_home THEN po.home_poss ELSE po.away_poss END AS poss,
           CASE WHEN p.is_home THEN po.away_poss ELSE po.home_poss END AS opp_poss,
           CASE WHEN p.is_home THEN po.q3_home_pts ELSE po.q3_away_pts END
             AS q3_pts,
           CASE WHEN p.is_home THEN po.q3_away_pts ELSE po.q3_home_pts END
             AS q3_opp_pts,
           po.n_stints_straddling_q3,
           r.n_periods, r.official_seconds,
           m.game_date, m.home_team_id,
           CASE WHEN p.is_home THEN m.final_home_score
                ELSE m.final_away_score END AS final_check
    FROM pts p
    JOIN pts o ON o.game_id = p.game_id AND o.team_id != p.team_id
    JOIN poss po ON po.game_id = p.game_id
    JOIN '{RL}' r ON r.game_id = p.game_id
    JOIN meta m ON m.game_id = p.game_id
)
SELECT *,
       pts - opp_pts AS margin,
       q3_pts - q3_opp_pts AS q3_margin,
       pts + opp_pts AS game_total,
       poss * 2880.0 / official_seconds AS poss48,
       CASE WHEN game_id IN (SELECT game_id FROM quar) THEN true
            ELSE false END AS in_quarantine
FROM base
""")
n_tg = con.execute("SELECT count(*) FROM team_game").fetchone()[0]
n_games = con.execute("SELECT count(DISTINCT game_id) FROM team_game").fetchone()[0]
mismatch = con.execute(
    "SELECT count(*) FROM team_game WHERE abs(pts - final_check) > 0.01").fetchone()[0]
home_bad = con.execute(
    "SELECT count(*) FROM team_game WHERE is_home != (team_id = home_team_id)").fetchone()[0]
straddle = con.execute(
    "SELECT sum(n_stints_straddling_q3) FROM team_game").fetchone()[0]
print(f"team_game rows: {n_tg} over {n_games} games; finals mismatches: "
      f"{mismatch}; home-flag mismatches: {home_bad}; Q3-straddling stints: {straddle}")
con.execute(f"COPY team_game TO '{C.TABLES}/team_game.parquet' (FORMAT PARQUET)")

C.save_json({
    "team_game_rows": n_tg, "games": n_games,
    "finals_mismatch_team_games": mismatch,
    "home_flag_mismatches": home_bad,
    "q3_straddling_stints": int(straddle),
    "quarantine_games": n_quar,
    "slice_aggregate_resolution": agg,
}, "prepare_metrics.json")
print("stage0 done")
