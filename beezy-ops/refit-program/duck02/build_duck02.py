#!/usr/bin/env python
"""DUCK-02: repair the exposure defects DUCK-01 found in the NBA training archive.

Repairs (originals untouched; all outputs are NEW files in duck02/):
  1. Possession durations: the source possessions table's start/end/duration
     fields were computed by a stitcher that walked the source files' row
     order (event_seq). For ~428 games that order is block-scrambled, so
     durations are garbage (worst game: 8,222s stored vs 2,880s official).
     The events' own period+clock values are sound and every possession's
     event set is coherent, so durations are RECOMPUTED from the events:
       - clean each possession's event set (drop stray events separated
         from the main cluster by a >45s clock gap: an open possession
         had swallowed a distant event at a seam),
       - order possessions by their first event's absolute clock,
       - chain durations within a period (start := previous possession's
         last event clock, the stitcher's own convention; validated to
         reproduce stored durations on clean games),
       - rescale each game proportionally so its total equals the
         official length (2,880s + 300s per OT period from n_periods).
  2. Minutes: the same recompute+rescale produces corrected exposure in
     player_game_repaired / lineup_stint_repaired.
  3. Assists: DUCK-01 dropped 12,993 of 274,538 description credits.
     Diagnosis: only 1 was a shared-last-name ambiguity; 12,992 matched
     NO roster player because the feed prints disambiguated or variant
     name forms ("G. Antetokounmpo", "Jal. Williams", "Dëmin" credited
     as "Demin", "Martin Jr." vs roster "Martin"). Recovery ladder on
     the dropped credits only (DUCK-01's 261,545 exact resolutions are
     kept untouched):
       a. unique normalized-base match (unaccent + suffix strip),
       b. feed disambiguator matched against first names from
          player_impact_priors (deterministic, not a guess),
       c. exactly one candidate on the floor for that possession,
       d. exactly one candidate who played in the game.
     Anything still ambiguous stays dropped.

DuckDB out-of-core, memory_limit 1.2GB, threads 2. No pandas.
"""
import duckdb, os, time

NB = '/home/hatch/workspace/beezy/live-sniper-signals/nba/data'
D1 = '/home/hatch/workspace/beezy/refit-program/duck01'
OUT = '/home/hatch/workspace/beezy/refit-program/duck02'
os.makedirs(OUT, exist_ok=True)

con = duckdb.connect()
con.execute("SET memory_limit='1.2GB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='/home/hatch/workspace/tmp-duck02'")
con.execute("SET preserve_insertion_order=false")

EV = f"read_parquet('{NB}/events/*/*/data.parquet', hive_partitioning=true, union_by_name=true)"
PO = f"read_parquet('{NB}/possessions/*/*/data.parquet', hive_partitioning=true, union_by_name=true)"
GM = f"read_parquet('{NB}/games.parquet')"
PG1 = f"read_parquet('{D1}/player_game.parquet')"
BX = f"read_csv_auto('/home/hatch/workspace/beezy/nba05-work/player_boxscores_master.csv')"
PRI = f"read_parquet('{NB}/player_impact_priors.parquet')"

# absolute clock: seconds from tip for (period, clock_seconds-remaining)
ABS = lambda p, c: (f"(CASE WHEN {p}<=4 THEN ({p}-1)*720.0 ELSE 2880.0+({p}-5)*300.0 END"
                    f" + (CASE WHEN {p}<=4 THEN 720.0 ELSE 300.0 END - {c}))")

def run(label, sql):
    t = time.time()
    con.execute(sql)
    print(f"{label}: done in {time.time()-t:.1f}s", flush=True)

# ---------------------------------------------------------------- games (core only)
run("games", f"""
CREATE OR REPLACE TEMP TABLE games AS
SELECT * FROM {GM} WHERE split IN ('train','oos')
""")

# ================================================================ PART 1: durations
# ---- 1a. clean possession event sets: split at >45s abs-clock gaps,
#         keep the largest cluster (tie: cluster holding the earliest file row).
run("event clusters", f"""
CREATE OR REPLACE TEMP TABLE ev_cl AS
WITH e AS (
  SELECT possession_id, game_id, event_seq, action_number, period,
         {ABS('period','clock_seconds')} AS a
  FROM {EV} WHERE possession_id IS NOT NULL
),
flagged AS (
  SELECT *, CASE WHEN a - lag(a) OVER (PARTITION BY possession_id ORDER BY a, event_seq) > 45
                 THEN 1 ELSE 0 END AS new_cl
  FROM e
),
cl AS (
  SELECT *, sum(new_cl) OVER (PARTITION BY possession_id ORDER BY a, event_seq) AS cl_id
  FROM flagged
),
agg AS (
  SELECT possession_id, cl_id, count(*) AS n_ev, min(a) AS first_abs, max(a) AS last_abs,
         min(event_seq) AS min_seq, min(action_number) AS first_action,
         arg_min(period, a) AS first_period
  FROM cl GROUP BY ALL
),
ranked AS (
  SELECT *, row_number() OVER (PARTITION BY possession_id
                               ORDER BY n_ev DESC, min_seq ASC) AS rk
  FROM agg
)
SELECT possession_id, first_abs, last_abs, first_action, first_period, n_ev AS n_ev_kept
FROM ranked WHERE rk = 1
""")

run("event counts", f"""
CREATE OR REPLACE TEMP TABLE ev_cnt AS
SELECT possession_id, count(*) AS n_ev_all FROM {EV}
WHERE possession_id IS NOT NULL GROUP BY ALL
""")

run("possession spans", """
CREATE OR REPLACE TEMP TABLE pspan AS
SELECT p.possession_id, p.game_id, p.poss_seq, p.duration_seconds AS stored_dur,
       c.first_abs, c.last_abs, c.first_action, c.first_period, c.n_ev_kept,
       ec.n_ev_all
FROM {PO} p
JOIN ev_cl c ON c.possession_id = p.possession_id
JOIN ev_cnt ec ON ec.possession_id = p.possession_id
""".replace("{PO}", PO))

# ---- 1b. chained durations within period, true order by first event clock
run("chained durations", """
CREATE OR REPLACE TEMP TABLE chained AS
WITH o AS (
  SELECT *, lag(last_abs) OVER w AS prev_last_abs,
            lag(first_period) OVER w AS prev_first_period
  FROM pspan
  WINDOW w AS (PARTITION BY game_id ORDER BY first_abs, first_action, possession_id)
)
SELECT possession_id, game_id, poss_seq, stored_dur, first_abs, last_abs,
       CASE WHEN prev_last_abs IS NOT NULL AND prev_first_period = first_period
            THEN prev_last_abs ELSE first_abs END AS start_chained,
       greatest(last_abs - (CASE WHEN prev_last_abs IS NOT NULL AND prev_first_period = first_period
                                  THEN prev_last_abs ELSE first_abs END), 0.0) AS dur_raw,
       (n_ev_all - n_ev_kept) AS n_stray
FROM o
""")

# ---- 1c. per-game route + rescale to official length
run("game repair", """
CREATE OR REPLACE TEMP TABLE game_repair AS
WITH gt AS (
  SELECT c.game_id, g.n_periods,
         2880.0 + 300.0 * greatest(g.n_periods - 4, 0) AS official_s,
         sum(c.stored_dur) AS stored_total,
         sum(c.dur_raw) AS recomp_total,
         sum(c.n_stray) AS n_stray,
         count(*) AS n_poss,
         count(*) FILTER (WHERE c.n_stray > 0) AS n_poss_cleaned
  FROM chained c JOIN games g ON g.game_id = c.game_id
  GROUP BY ALL
)
SELECT *,
  CASE WHEN recomp_total >= 0.5 * official_s AND recomp_total <= 1.5 * official_s
            THEN 'A_recompute_rescale'
       WHEN stored_total > 0 THEN 'B_rescale_only'
       ELSE 'quarantine' END AS route,
  CASE WHEN recomp_total >= 0.5 * official_s AND recomp_total <= 1.5 * official_s
            THEN official_s / recomp_total
       WHEN stored_total > 0 THEN official_s / stored_total
       ELSE NULL END AS scale_factor
FROM gt
""")
for r in con.execute("SELECT route, count(*) FROM game_repair GROUP BY ALL").fetchall():
    print("route:", r, flush=True)

run("corrected possessions", f"""
CREATE OR REPLACE TEMP TABLE poss_corr AS
SELECT p.possession_id, p.game_id, p.poss_seq, p.offense_team_id, p.poss_points_exact,
       p.home_on_court, p.away_on_court,
       c.start_chained, c.dur_raw,
       (CASE WHEN gr.route = 'A_recompute_rescale' THEN c.dur_raw * gr.scale_factor
             WHEN gr.route = 'B_rescale_only' THEN c.stored_dur * gr.scale_factor
             ELSE c.dur_raw END)::FLOAT AS duration_seconds
FROM {PO} p
JOIN chained c ON c.possession_id = p.possession_id
JOIN game_repair gr ON gr.game_id = p.game_id
""")

# ================================================================ PART 2: assists
run("roster", f"""
CREATE OR REPLACE TEMP TABLE roster AS
SELECT game_id, person_id,
       arg_max(player_name, cnt) AS player_name,
       arg_max(team_id, cnt) AS team_id
FROM (SELECT game_id, person_id, player_name, team_id, count(*) AS cnt
      FROM {EV}
      WHERE person_id > 0 AND player_name IS NOT NULL AND team_id > 0
      GROUP BY ALL)
GROUP BY game_id, person_id
""")

# normalized base name: unaccent, lowercase, strip trailing suffix tokens (twice)
NORM = lambda col: (f"trim(regexp_replace(regexp_replace("
                    f"lower(strip_accents({col})),"
                    f" ' (jr|sr|ii|iii|iv|v)\\.?$', ''),"
                    f" ' (jr|sr|ii|iii|iv|v)\\.?$', ''))")

run("credits", f"""
CREATE OR REPLACE TEMP TABLE credits AS
SELECT e.game_id, e.event_seq, e.team_id, e.possession_id,
       regexp_extract(e.description, '\\(([^()]+?) [0-9]+ AST\\)', 1) AS ast_name
FROM {EV} e
WHERE e.event_type IN ('FG_MAKE_2PT','FG_MAKE_3PT')
  AND e.description LIKE '% AST)%'
""")

# DUCK-01 resolutions, reproduced exactly (exact-name unique roster match)
run("ast duck01", """
CREATE OR REPLACE TEMP TABLE ast_duck01 AS
SELECT game_id, assister_id, sum(n_makes) AS ast
FROM (
  SELECT e.game_id,
         (SELECT person_id FROM roster r
           WHERE r.game_id = e.game_id AND r.team_id = e.team_id
             AND r.player_name = e.ast_name LIMIT 1) AS assister_id,
         count(*) AS n_makes,
         count(DISTINCT r2.person_id) AS n_matches
  FROM credits e
  LEFT JOIN roster r2
    ON r2.game_id = e.game_id AND r2.team_id = e.team_id
   AND r2.player_name = e.ast_name
  GROUP BY e.game_id, e.ast_name, e.team_id
) WHERE n_matches = 1 AND assister_id IS NOT NULL
GROUP BY game_id, assister_id
""")
print("duck01-resolved assists:", con.execute("SELECT coalesce(sum(ast),0) FROM ast_duck01").fetchone()[0], flush=True)

# dropped credits: exact match count != 1
run("dropped credits", """
CREATE OR REPLACE TEMP TABLE dropped AS
SELECT e.* FROM credits e
WHERE (SELECT count(DISTINCT r.person_id) FROM roster r
        WHERE r.game_id = e.game_id AND r.team_id = e.team_id
          AND r.player_name = e.ast_name) <> 1
""")
print("dropped credits:", con.execute("SELECT count(*) FROM dropped").fetchone()[0], flush=True)

# candidate pool for dropped credits by normalized base name.
# credit name parse: a leading token like "G." / "Jal." is the feed's disambiguator.
run("candidates", f"""
CREATE OR REPLACE TEMP TABLE cand AS
WITH d AS (
  SELECT *,
    CASE WHEN regexp_matches(ast_name, '^[A-Za-z]{{1,4}}\\. ')
         THEN regexp_extract(ast_name, '^([A-Za-z]{{1,4}})\\. ', 1) END AS disamb,
    CASE WHEN regexp_matches(ast_name, '^[A-Za-z]{{1,4}}\\. ')
         THEN regexp_replace(ast_name, '^[A-Za-z]{{1,4}}\\. ', '') ELSE ast_name END AS base_raw
  FROM dropped
)
SELECT d.game_id, d.event_seq, d.team_id, d.possession_id, d.ast_name, d.disamb,
       r.person_id AS cand_id
FROM d
LEFT JOIN roster r
  ON r.game_id = d.game_id AND r.team_id = d.team_id
 AND {NORM('r.player_name')} = {NORM('d.base_raw')}
""")

# first names from impact priors (person_id -> first name), for disambiguator matching
run("first names", f"""
CREATE OR REPLACE TEMP TABLE first_names AS
SELECT player_id AS person_id,
       lower(split_part(any_value(player_name), ' ', 1)) AS first_name
FROM {PRI} GROUP BY player_id
""")

# who played in each game (appears in any lineup), and per-possession lineups
run("played", f"""
CREATE OR REPLACE TEMP TABLE played AS
SELECT DISTINCT game_id, pid AS person_id FROM (
  SELECT game_id, unnest(home_on_court) AS pid FROM {PO}
  UNION ALL SELECT game_id, unnest(away_on_court) AS pid FROM {PO})
""")

run("assist recovery ladder", f"""
CREATE OR REPLACE TEMP TABLE rec_stage AS
WITH onfloor AS (
  SELECT c.game_id, c.event_seq, c.cand_id
  FROM cand c
  JOIN {PO} p ON p.possession_id = c.possession_id
  JOIN games g ON g.game_id = p.game_id
  WHERE c.cand_id IS NOT NULL
    AND list_contains(CASE WHEN c.team_id = g.home_team_id THEN p.home_on_court
                           ELSE p.away_on_court END, c.cand_id)
),
flags AS (
  SELECT c.game_id, c.event_seq, c.cand_id,
         (c.disamb IS NOT NULL AND fn.first_name LIKE lower(c.disamb) || '%') AS is_disamb,
         (of.cand_id IS NOT NULL) AS is_onfloor,
         (pl.person_id IS NOT NULL) AS is_played
  FROM cand c
  LEFT JOIN first_names fn ON fn.person_id = c.cand_id
  LEFT JOIN onfloor of ON of.game_id = c.game_id AND of.event_seq = c.event_seq
                      AND of.cand_id = c.cand_id
  LEFT JOIN played pl ON pl.game_id = c.game_id AND pl.person_id = c.cand_id
  WHERE c.cand_id IS NOT NULL
),
agg AS (
  SELECT game_id, event_seq,
         count(*) AS n_cand,
         count(*) FILTER (WHERE is_disamb) AS n_disamb,
         count(*) FILTER (WHERE is_onfloor) AS n_onfloor,
         count(*) FILTER (WHERE is_played) AS n_played,
         max(cand_id) AS the_cand,
         max(cand_id) FILTER (WHERE is_disamb) AS disamb_cand,
         max(cand_id) FILTER (WHERE is_onfloor) AS onfloor_cand,
         max(cand_id) FILTER (WHERE is_played) AS played_cand
  FROM flags GROUP BY ALL
)
SELECT d.game_id, d.event_seq,
  CASE WHEN a.n_cand = 1 THEN a.the_cand
       WHEN a.n_disamb = 1 THEN a.disamb_cand
       WHEN a.n_onfloor = 1 THEN a.onfloor_cand
       WHEN a.n_played = 1 THEN a.played_cand END AS assister_id,
  CASE WHEN a.n_cand = 1 THEN 'a_unique_base'
       WHEN a.n_disamb = 1 THEN 'b_disambiguator'
       WHEN a.n_onfloor = 1 THEN 'c_on_floor'
       WHEN a.n_played = 1 THEN 'd_only_played' END AS rule
FROM dropped d
LEFT JOIN agg a ON a.game_id = d.game_id AND a.event_seq = d.event_seq
""")
for r in con.execute("SELECT rule, count(*) FROM rec_stage GROUP BY ALL ORDER BY rule").fetchall():
    print("recovered by rule:", r, flush=True)
print("still dropped:", con.execute("SELECT count(*) FROM rec_stage WHERE assister_id IS NULL").fetchone()[0], flush=True)

run("ast repaired", """
CREATE OR REPLACE TEMP TABLE ast_repaired AS
SELECT game_id, assister_id, sum(ast) AS ast FROM (
  SELECT game_id, assister_id, ast FROM ast_duck01
  UNION ALL
  SELECT game_id, assister_id, count(*)::DOUBLE AS ast FROM rec_stage
  WHERE assister_id IS NOT NULL GROUP BY game_id, assister_id
) GROUP BY game_id, assister_id
""")
print("total assists repaired:", con.execute("SELECT sum(ast) FROM ast_repaired").fetchone()[0], flush=True)

# per-game assist log
run("ast game log", """
CREATE OR REPLACE TEMP TABLE ast_game_log AS
SELECT g.game_id,
       (SELECT count(*) FROM credits cr WHERE cr.game_id = g.game_id) AS ast_credits_total,
       (SELECT coalesce(sum(ast),0) FROM ast_duck01 a WHERE a.game_id = g.game_id) AS ast_resolved_duck01,
       (SELECT count(*) FROM rec_stage s WHERE s.game_id = g.game_id AND s.rule = 'a_unique_base') AS rec_a,
       (SELECT count(*) FROM rec_stage s WHERE s.game_id = g.game_id AND s.rule = 'b_disambiguator') AS rec_b,
       (SELECT count(*) FROM rec_stage s WHERE s.game_id = g.game_id AND s.rule = 'c_on_floor') AS rec_c,
       (SELECT count(*) FROM rec_stage s WHERE s.game_id = g.game_id AND s.rule = 'd_only_played') AS rec_d,
       (SELECT count(*) FROM rec_stage s WHERE s.game_id = g.game_id AND s.assister_id IS NULL) AS ast_still_dropped
FROM games g
""")

# ================================================================ PART 4: box scores
# Official minutes + assists from nba05-work/player_boxscores_master.csv.
# The master uses UUID game/player ids from another system: games are bridged
# by (home abbr, away abbr, date within 1 day) and VALIDATED on final scores
# (master player points sums == games.parquet finals) -- 5,255/5,255 unique.
# Players are bridged by name within (game, team); impact-priors full names
# break last-name ties and name the lineup-only players the roster lacks.
ABBR = """CASE team_abbr WHEN 'SA' THEN 'SAS' WHEN 'NO' THEN 'NOP' WHEN 'GS' THEN 'GSW'
          WHEN 'NY' THEN 'NYK' WHEN 'PHO' THEN 'PHX' ELSE team_abbr END"""
run("box game bridge", f"""
CREATE OR REPLACE TEMP TABLE bxg AS
WITH s AS (
  SELECT game_id AS bx_game, any_value(date) AS bx_date,
         max(CASE WHEN is_home THEN {ABBR} END) AS home_abbr,
         max(CASE WHEN NOT is_home THEN {ABBR} END) AS away_abbr,
         sum(points) FILTER (WHERE is_home) AS home_pts,
         sum(points) FILTER (WHERE NOT is_home) AS away_pts,
         any_value(season_type) AS season_type
  FROM {BX} GROUP BY game_id
),
cand AS (
  SELECT s.bx_game, g.game_id AS our_game_id,
         abs(CAST(g.game_date AS DATE) - s.bx_date) AS date_diff
  FROM s JOIN games g
    ON g.home_tricode = s.home_abbr AND g.away_tricode = s.away_abbr
   AND abs(CAST(g.game_date AS DATE) - s.bx_date) <= 1
  WHERE s.season_type IN ('Regular Season','Playoffs')
    AND s.home_pts = g.final_home_score AND s.away_pts = g.final_away_score
)
SELECT bx_game, our_game_id FROM (
  SELECT *, row_number() OVER (PARTITION BY bx_game ORDER BY date_diff) AS rn_bx,
            row_number() OVER (PARTITION BY our_game_id ORDER BY date_diff) AS rn_our
  FROM cand) WHERE rn_bx = 1 AND rn_our = 1
""")
print("box games bridged:", con.execute("SELECT count(*) FROM bxg").fetchone()[0], flush=True)

run("box player bridge", f"""
CREATE OR REPLACE TEMP TABLE box_pg AS
WITH bxr AS (  -- master rows for bridged games, keyed to our game/team
  SELECT bxg.our_game_id AS game_id,
         CASE WHEN b.is_home THEN g.home_team_id ELSE g.away_team_id END AS team_id,
         trim(b.name) AS full_name,
         {NORM('trim(b.name)')} AS full_norm,
         strip_accents(split_part(lower(trim(b.name)), ' ', 1)) AS first_tok,
         (split_part(b.minutes,':',1)::DOUBLE * 60 + split_part(b.minutes,':',2)::DOUBLE) / 60.0 AS minutes_official,
         b.assists::FLOAT AS ast_official,
         b.points::FLOAT AS pts_official_bridge,
         b.played AS played_official
  FROM {BX} b
  JOIN bxg ON bxg.bx_game = b.game_id
  JOIN games g ON g.game_id = bxg.our_game_id
),
ours AS (  -- our player-games with a name: roster last name, else priors full name
  SELECT r.game_id, r.person_id, r.team_id, {NORM('r.player_name')} AS our_norm,
         NULL AS full_norm
  FROM roster r
  UNION ALL
  SELECT u.game_id, u.person_id,
         CASE WHEN u.is_home_side THEN g.home_team_id ELSE g.away_team_id END AS team_id,
         NULL AS our_norm, {NORM('fn.full_name')} AS full_norm
  FROM (SELECT game_id, person_id, any_value(is_home_side) AS is_home_side FROM (
          SELECT game_id, unnest(home_on_court) AS person_id, true AS is_home_side FROM poss_corr
          UNION ALL SELECT game_id, unnest(away_on_court) AS person_id, false FROM poss_corr) GROUP BY ALL) u
  JOIN (SELECT person_id, any_value(player_name) AS full_name FROM {PRI} GROUP BY person_id) fn
    ON fn.person_id = u.person_id
  JOIN games g ON g.game_id = u.game_id
  WHERE NOT EXISTS (SELECT 1 FROM roster r2 WHERE r2.game_id = u.game_id AND r2.person_id = u.person_id)
),
cand AS (
  SELECT b.game_id, b.team_id, b.full_name, b.minutes_official, b.ast_official, b.played_official,
         b.pts_official_bridge,
         o.person_id,
         (fn.first_name = b.first_tok) AS is_fn_match
  FROM bxr b
  LEFT JOIN ours o ON o.game_id = b.game_id AND o.team_id = b.team_id
    AND ((o.full_norm IS NOT NULL AND b.full_norm = o.full_norm)
         OR (o.our_norm IS NOT NULL AND (b.full_norm = o.our_norm
              OR b.full_norm LIKE '% ' || o.our_norm)))
  LEFT JOIN first_names fn ON fn.person_id = o.person_id
),
agg AS (
  SELECT *, count(person_id) OVER (PARTITION BY game_id, team_id, full_name) AS n_cand,
            count(person_id) FILTER (WHERE is_fn_match)
              OVER (PARTITION BY game_id, team_id, full_name) AS n_fn
  FROM cand
)
SELECT game_id, person_id, minutes_official, ast_official, pts_official_bridge, played_official,
       CASE WHEN n_cand = 1 THEN 'name_unique' ELSE 'name_firstname_tiebreak' END AS box_match_rule
FROM agg
WHERE person_id IS NOT NULL AND (n_cand = 1 OR (n_fn = 1 AND is_fn_match))
""")
print("box player-games bridged:", con.execute("SELECT count(*) FROM box_pg").fetchone()[0], flush=True)
run("box_pg dedupe", f"""
CREATE OR REPLACE TEMP TABLE box_pg_d AS
SELECT game_id, person_id, minutes_official, ast_official, played_official, box_match_rule FROM (
  SELECT b.*,
         row_number() OVER (PARTITION BY b.game_id, b.person_id
                            ORDER BY (b.pts_official_bridge = coalesce(p.pts, -1)) DESC,
                                     b.played_official DESC, b.minutes_official DESC) AS rn
  FROM box_pg b
  LEFT JOIN {PG1} p ON p.game_id = b.game_id AND p.person_id = b.person_id) WHERE rn = 1
""")
con.execute("DROP TABLE box_pg")
con.execute("ALTER TABLE box_pg_d RENAME TO box_pg")
print("box player-games after dedupe:", con.execute("SELECT count(*) FROM box_pg").fetchone()[0], flush=True)

# per-game box divergence: official team minutes vs DUCK-01 possession-clock
# team minutes (and vs the repaired possession-clock minutes).
run("box divergence", f"""
CREATE OR REPLACE TEMP TABLE box_div AS
WITH off AS (
  SELECT b.game_id,
         sum(b.minutes_official) FILTER (WHERE g.home_team_id = b.team_id) AS off_min_home,
         sum(b.minutes_official) FILTER (WHERE g.away_team_id = b.team_id) AS off_min_away
  FROM (SELECT bxg.our_game_id AS game_id,
               CASE WHEN b.is_home THEN g.home_team_id ELSE g.away_team_id END AS team_id,
               (split_part(b.minutes,':',1)::DOUBLE * 60 + split_part(b.minutes,':',2)::DOUBLE) / 60.0 AS minutes_official
        FROM {BX} b JOIN bxg ON bxg.bx_game = b.game_id
        JOIN games g ON g.game_id = bxg.our_game_id) b
  JOIN games g ON g.game_id = b.game_id
  GROUP BY ALL
),
orig AS (
  SELECT game_id,
         sum(seconds_on_floor) FILTER (WHERE is_home) / 60.0 AS orig_min_home,
         sum(seconds_on_floor) FILTER (WHERE NOT is_home) / 60.0 AS orig_min_away
  FROM {PG1} GROUP BY ALL
)
SELECT o.game_id, o.off_min_home, o.off_min_away, r.orig_min_home, r.orig_min_away,
       greatest(abs(r.orig_min_home - o.off_min_home) / nullif(o.off_min_home, 0),
                abs(r.orig_min_away - o.off_min_away) / nullif(o.off_min_away, 0)) AS div_orig_max,
       (greatest(abs(r.orig_min_home - o.off_min_home) / nullif(o.off_min_home, 0),
                 abs(r.orig_min_away - o.off_min_away) / nullif(o.off_min_away, 0)) > 0.03) AS div_flag
FROM off o LEFT JOIN orig r ON r.game_id = o.game_id
""")
print("box-divergence flagged games (>3%):",
      con.execute("SELECT count(*) FROM box_div WHERE div_flag").fetchone()[0], flush=True)

# ================================================================ PART 3: outputs
# ---- player_game_repaired: DUCK-01's player_game query with expo durations and
#      assists swapped for the repaired versions; orig seconds carried for audit.
run("player_game_repaired", f"""
COPY (
WITH ev AS (
  SELECT game_id, person_id,
    sum(points_scored)::FLOAT AS pts,
    count(*) FILTER (WHERE event_type='FG_MAKE_2PT')::FLOAT AS fgm2,
    count(*) FILTER (WHERE event_type IN ('FG_MAKE_2PT','FG_MISS_2PT'))::FLOAT AS fga2,
    count(*) FILTER (WHERE event_type='FG_MAKE_3PT')::FLOAT AS fgm3,
    count(*) FILTER (WHERE event_type IN ('FG_MAKE_3PT','FG_MISS_3PT'))::FLOAT AS fga3,
    count(*) FILTER (WHERE event_type='FREE_THROW' AND ft_made)::FLOAT AS ftm,
    count(*) FILTER (WHERE event_type='FREE_THROW')::FLOAT AS fta,
    count(*) FILTER (WHERE event_type='FREE_THROW' AND coalesce(ft_kind,'') <> 'technical')::FLOAT AS fta_nontech,
    count(*) FILTER (WHERE event_type='REBOUND' AND reb_offensive AND NOT reb_is_team)::FLOAT AS oreb,
    count(*) FILTER (WHERE event_type='REBOUND' AND NOT reb_offensive AND NOT reb_is_team)::FLOAT AS dreb,
    count(*) FILTER (WHERE event_type='STEAL')::FLOAT AS stl,
    count(*) FILTER (WHERE event_type='BLOCK')::FLOAT AS blk,
    count(*) FILTER (WHERE event_type='TURNOVER')::FLOAT AS tov,
    count(*) FILTER (WHERE event_type='FOUL')::FLOAT AS pf
  FROM {EV} WHERE person_id > 0 GROUP BY game_id, person_id
),
expo_raw AS (
  SELECT game_id, pid AS person_id, is_home_side,
         duration_seconds, offense_team_id, poss_points_exact
  FROM (SELECT *, unnest(home_on_court) AS pid, true AS is_home_side FROM poss_corr
        UNION ALL
        SELECT *, unnest(away_on_court) AS pid, false AS is_home_side FROM poss_corr)
),
expo AS (
  SELECT p.game_id, p.person_id,
    any_value(p.is_home_side) AS is_home_side,
    sum(p.duration_seconds)::FLOAT AS seconds_on_floor,
    count(*)::FLOAT AS poss_on_floor,
    count(*) FILTER (WHERE (p.offense_team_id = g.home_team_id) = p.is_home_side)::FLOAT AS team_poss_on_floor,
    count(*) FILTER (WHERE (p.offense_team_id = g.home_team_id) <> p.is_home_side)::FLOAT AS opp_poss_on_floor,
    sum(p.poss_points_exact) FILTER (WHERE (p.offense_team_id = g.home_team_id) = p.is_home_side)::FLOAT AS team_pts_on_floor,
    sum(p.poss_points_exact) FILTER (WHERE (p.offense_team_id = g.home_team_id) <> p.is_home_side)::FLOAT AS opp_pts_on_floor
  FROM expo_raw p JOIN {GM} g ON g.game_id = p.game_id
  GROUP BY p.game_id, p.person_id
),
universe AS (
  SELECT game_id, person_id FROM roster
  UNION
  SELECT game_id, person_id FROM expo
),
starters AS (
  SELECT game_id, pid FROM (
    SELECT game_id, unnest(home_on_court) AS pid FROM {PO} WHERE poss_seq = 1
    UNION ALL
    SELECT game_id, unnest(away_on_court) AS pid FROM {PO} WHERE poss_seq = 1)
)
SELECT g.game_id, g.season, g.season_type, g.split,
       u.person_id, r.player_name,
       coalesce(r.team_id, CASE WHEN x.is_home_side THEN g.home_team_id ELSE g.away_team_id END) AS team_id,
       CASE WHEN coalesce(r.team_id, CASE WHEN x.is_home_side THEN g.home_team_id ELSE g.away_team_id END) = g.home_team_id
            THEN g.away_team_id ELSE g.home_team_id END AS opp_team_id,
       (coalesce(r.team_id, CASE WHEN x.is_home_side THEN g.home_team_id ELSE g.away_team_id END) = g.home_team_id) AS is_home,
       (s.pid IS NOT NULL) AS started,
       coalesce(ev.pts,0) AS pts, coalesce(ev.fgm2,0) AS fgm2, coalesce(ev.fga2,0) AS fga2,
       coalesce(ev.fgm3,0) AS fgm3, coalesce(ev.fga3,0) AS fga3,
       (coalesce(ev.fgm2,0) + coalesce(ev.fgm3,0)) AS fgm, (coalesce(ev.fga2,0) + coalesce(ev.fga3,0)) AS fga,
       coalesce(ev.ftm,0) AS ftm, coalesce(ev.fta,0) AS fta, coalesce(ev.fta_nontech,0) AS fta_nontech,
       coalesce(ev.oreb,0) AS oreb, coalesce(ev.dreb,0) AS dreb, (coalesce(ev.oreb,0) + coalesce(ev.dreb,0)) AS reb,
       coalesce(a.ast, 0)::FLOAT AS ast,
       coalesce(ev.stl,0) AS stl, coalesce(ev.blk,0) AS blk, coalesce(ev.tov,0) AS tov, coalesce(ev.pf,0) AS pf,
       x.seconds_on_floor, (x.seconds_on_floor / 60.0)::FLOAT AS minutes,
       x.poss_on_floor, x.team_poss_on_floor, x.opp_poss_on_floor,
       x.team_pts_on_floor, x.opp_pts_on_floor,
       o.seconds_on_floor AS seconds_on_floor_orig,
       gr.scale_factor AS game_scale_factor, gr.route AS repair_route,
       bx.minutes_official, bx.ast_official, bx.played_official, bx.box_match_rule,
       CASE WHEN bx.minutes_official IS NOT NULL THEN 'official_box'
            WHEN x.seconds_on_floor IS NOT NULL THEN 'possession_clock_corrected'
            ELSE 'none' END AS exposure_source
FROM universe u
JOIN {GM} g ON g.game_id = u.game_id AND g.split IN ('train','oos')
LEFT JOIN ev ON ev.game_id = u.game_id AND ev.person_id = u.person_id
LEFT JOIN roster r ON r.game_id = u.game_id AND r.person_id = u.person_id
LEFT JOIN ast_repaired a ON a.game_id = u.game_id AND a.assister_id = u.person_id
LEFT JOIN expo x ON x.game_id = u.game_id AND x.person_id = u.person_id
LEFT JOIN starters s ON s.game_id = u.game_id AND s.pid = u.person_id
LEFT JOIN {PG1} o ON o.game_id = u.game_id AND o.person_id = u.person_id
LEFT JOIN game_repair gr ON gr.game_id = u.game_id
LEFT JOIN box_pg bx ON bx.game_id = u.game_id AND bx.person_id = u.person_id
) TO '{OUT}/player_game_repaired.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

# ---- lineup_stint_repaired: DUCK-01 grouping (poss_seq runs), corrected durations.
run("lineup_stint_repaired", f"""
COPY (
WITH seq AS (
  SELECT p.*,
    array_to_string(list_sort(home_on_court), '-') AS home_key,
    array_to_string(list_sort(away_on_court), '-') AS away_key
  FROM poss_corr p
),
marked AS (
  SELECT *,
    CASE WHEN home_key IS DISTINCT FROM lag(home_key) OVER w
           OR away_key IS DISTINCT FROM lag(away_key) OVER w
         THEN 1 ELSE 0 END AS is_new
  FROM seq WINDOW w AS (PARTITION BY game_id ORDER BY poss_seq)
),
grp AS (
  SELECT *, sum(is_new) OVER (PARTITION BY game_id ORDER BY poss_seq) AS stint_seq
  FROM marked
)
SELECT g.game_id, g.season, g.season_type, g.split,
       grp.stint_seq,
       any_value(grp.home_key) AS home_lineup,
       any_value(grp.away_key) AS away_lineup,
       bool_and(len(grp.home_on_court) = 5 AND len(grp.away_on_court) = 5) AS lineup_resolved,
       count(*)::FLOAT AS n_poss,
       count(*) FILTER (WHERE grp.offense_team_id = g.home_team_id)::FLOAT AS n_home_poss,
       count(*) FILTER (WHERE grp.offense_team_id = g.away_team_id)::FLOAT AS n_away_poss,
       sum(grp.duration_seconds)::FLOAT AS duration_seconds,
       min(grp.start_chained)::FLOAT AS start_abs,
       max(grp.start_chained + grp.dur_raw)::FLOAT AS end_abs,
       sum(grp.poss_points_exact) FILTER (WHERE grp.offense_team_id = g.home_team_id)::FLOAT AS home_pts,
       sum(grp.poss_points_exact) FILTER (WHERE grp.offense_team_id = g.away_team_id)::FLOAT AS away_pts
FROM grp JOIN {GM} g ON g.game_id = grp.game_id AND g.split IN ('train','oos')
GROUP BY g.game_id, g.season, g.season_type, g.split, grp.stint_seq
) TO '{OUT}/lineup_stint_repaired.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")

# ---- repair log (per game) + quarantine list
run("repair_log", f"""
COPY (
SELECT gr.game_id, g.season, g.season_type, g.split, gr.n_periods,
       gr.official_s AS official_seconds,
       gr.stored_total AS stored_total_before,
       gr.recomp_total AS recomputed_total,
       gr.route, gr.scale_factor,
       gr.n_poss AS n_possessions,
       gr.n_stray AS n_stray_events_dropped,
       gr.n_poss_cleaned AS n_possessions_cleaned,
       al.ast_credits_total, al.ast_resolved_duck01,
       al.rec_a AS ast_recovered_unique_base,
       al.rec_b AS ast_recovered_disambiguator,
       al.rec_c AS ast_recovered_on_floor,
       al.rec_d AS ast_recovered_only_played,
       al.ast_still_dropped,
       bd.off_min_home AS box_official_minutes_home,
       bd.off_min_away AS box_official_minutes_away,
       bd.div_orig_max AS box_divergence_orig_max_pct,
       bd.div_flag AS box_divergence_flag
FROM game_repair gr
JOIN games g ON g.game_id = gr.game_id
LEFT JOIN ast_game_log al ON al.game_id = gr.game_id
LEFT JOIN box_div bd ON bd.game_id = gr.game_id
) TO '{OUT}/repair_log.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
run("quarantine", f"""
COPY (
SELECT gr.game_id, g.season, g.season_type,
       'route B fallback also unusable: stored and recomputed totals both invalid' AS reason,
       gr.stored_total, gr.recomp_total
FROM game_repair gr JOIN games g ON g.game_id = gr.game_id
WHERE gr.route = 'quarantine'
) TO '{OUT}/quarantine.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)
""")
print("ALL DUCK-02 BUILDS DONE", flush=True)
