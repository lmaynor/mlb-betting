"""Evidence assembly for the analysis-first tweet drafter.

Every number the drafter prints comes out of this module, computed from
banked data on disk. Nothing here fits a model and nothing reaches the
network. Sources:

- Player game logs: modeling-build1-cache/NBA/player_boxscores_master.csv
  (full box scores; minutes stored as "M:SS"; season_year is the year the
  season starts, so the 2026-27 season is season_year 2026). Coverage on
  disk ends 2026-11-28; callers state that when it matters.
- Prices: the BestBook normalized tape (bestbook_books.jsonl), streamed
  so memory stays flat. Rows carry per-book American odds per side.
- Injuries (Dec 2 upgrade): the desk's own official-report bank, the
  freshest injury source we operate. The desk syncs NBA official injury
  reports (the same RS.sync_day_official_injuries the desk and the
  rebounds shadow call) into
  live-sniper-signals/nba/props_taker_desk/cache/injuries/:
  NBA/injuries/official/<game_date>/report_<pub_date>_HHMM.csv holds
  every report covering that game date, and _raw/<game_date>/ holds the
  same-day publications. A status counts only when the newest banked
  report covering the game date lists the player Out. The historical
  parquet (coverage ends 2026-11-25) remains as the fallback for older
  game dates.
- Usage rate: the standard box-score formula, computed exactly from the
  same box-score master (player and team FGA / FTA / turnovers and team
  minutes per game): USG = 100 * ((FGA + 0.44*FTA + TOV) * (TmMP/5))
  / (MP * (TmFGA + 0.44*TmFTA + TmTOV)), aggregated minutes-weighted.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date as _date, timedelta
from pathlib import Path

import pandas as pd

BOX_CSV = Path(
    "/home/hatch/workspace/beezy/modeling-build1-cache/NBA/player_boxscores_master.csv"
)
TAPE = Path(
    "/home/hatch/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl"
)
INJURIES = Path(
    "/home/hatch/workspace/beezy/modeling-build1-cache/nba_official_injuries_all.parquet"
)
DESK_INJURY_OFFICIAL = Path(
    "/home/hatch/workspace/beezy/live-sniper-signals/nba/props_taker_desk"
    "/cache/injuries/NBA/injuries/official"
)
DESK_INJURY_RAW = Path(
    "/home/hatch/workspace/beezy/live-sniper-signals/nba/props_taker_desk"
    "/cache/injuries/_raw"
)

STAT_COLUMNS = {
    "points": "points",
    "rebounds": "rebounds",
    "assists": "assists",
    "threes": "three_points_made",
    "steals": "steals",
    "blocks": "blocks",
}


def _minutes_float(s) -> float:
    try:
        a, b = str(s).split(":")
        return int(a) + int(b) / 60.0
    except Exception:
        return 0.0


def _season_year_for(before_date: str) -> int:
    y, m, _ = (int(x) for x in before_date.split("-"))
    return y if m >= 7 else y - 1


@dataclass
class GameLog:
    """One player's regular-season game log before a cutoff date.

    games carries tm_fga / tm_fta / tm_tov / tm_mp team totals when the
    log was loaded with load_game_log_full. watch_played maps a watched
    teammate's name to {game_id: played_bool} for the player's games.
    """

    player: str
    games: pd.DataFrame  # columns: date, minutes_f, plus raw stat columns
    watch_played: dict = field(default_factory=dict)

    @property
    def n_games(self) -> int:
        return len(self.games)


_PLAYER_COLS = [
    "game_id", "date", "season_year", "season_type", "team_abbr", "name",
    "played", "points", "minutes", "rebounds", "assists",
    "three_points_made", "steals", "blocks",
    "field_goals_attempted", "free_throws_attempted", "turnovers",
]


def _player_rows(player: str, season_year: int) -> pd.DataFrame:
    frames = []
    for chunk in pd.read_csv(BOX_CSV, usecols=_PLAYER_COLS, chunksize=250_000,
                             low_memory=False):
        mask = (
            (chunk["name"] == player)
            & (chunk["season_year"] == season_year)
            & (chunk["season_type"] == "Regular Season")
        )
        if mask.any():
            frames.append(chunk[mask])
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames).drop_duplicates(subset=["game_id", "name"])
    df = df[df["played"] == True]  # noqa: E712
    df = df.sort_values("date").reset_index(drop=True)
    df["minutes_f"] = df["minutes"].apply(_minutes_float)
    return df


def load_game_log(player: str, before_date: str) -> GameLog:
    """One player's played regular-season games strictly before a date."""
    df = _player_rows(player, _season_year_for(before_date))
    if len(df):
        df = df[df["date"] < before_date].reset_index(drop=True)
    return GameLog(player, df)


def load_game_log_full(player: str, before_date: str,
                       watch: tuple[str, ...] = ()) -> GameLog:
    """Game log enriched with team totals and watched teammates' played
    flags, from a second streaming pass over the same box-score master.

    Team totals are summed over the player's own team's rows in each of
    his games (that is what the usage formula consumes). A watched
    teammate counts as played in a game when his row for that game has
    played == True.
    """
    df = _player_rows(player, _season_year_for(before_date))
    if len(df):
        df = df[df["date"] < before_date].reset_index(drop=True)
    if not len(df):
        return GameLog(player, df)
    season_year = _season_year_for(before_date)
    team_by_game = dict(zip(df["game_id"], df["team_abbr"]))
    game_ids = set(team_by_game)
    totals: dict[int, dict[str, float]] = {
        g: {"tm_fga": 0.0, "tm_fta": 0.0, "tm_tov": 0.0, "tm_mp": 0.0}
        for g in game_ids
    }
    watch_played: dict[str, dict[int, bool]] = {w: {} for w in watch}
    cols = [
        "game_id", "season_year", "season_type", "team_abbr", "name",
        "played", "minutes", "field_goals_attempted",
        "free_throws_attempted", "turnovers",
    ]
    for chunk in pd.read_csv(BOX_CSV, usecols=cols, chunksize=250_000,
                             low_memory=False):
        sub = chunk[
            (chunk["season_year"] == season_year)
            & (chunk["season_type"] == "Regular Season")
            & (chunk["game_id"].isin(game_ids))
        ]
        if not len(sub):
            continue
        for row in sub.itertuples(index=False):
            g = row.game_id
            if row.team_abbr == team_by_game.get(g):
                t = totals[g]
                t["tm_fga"] += float(row.field_goals_attempted or 0)
                t["tm_fta"] += float(row.free_throws_attempted or 0)
                t["tm_tov"] += float(row.turnovers or 0)
                t["tm_mp"] += _minutes_float(row.minutes)
                if row.name in watch_played:
                    watch_played[row.name][g] = bool(row.played)
    for g in game_ids:
        for w in watch:
            watch_played[w].setdefault(g, False)
    for k in ("tm_fga", "tm_fta", "tm_tov", "tm_mp"):
        df[k] = [totals[g][k] for g in df["game_id"]]
    return GameLog(player, df, watch_played=watch_played)


@dataclass
class Evidence:
    """Measured facts about a pick, each one traceable to a source."""

    n_games: int = 0
    season_min: float | None = None
    last5_min: float | None = None
    season_stat: float | None = None
    last5_stat: float | None = None
    per36_season: float | None = None
    per36_last5: float | None = None
    usage_season: float | None = None   # box-score usage rate, %
    usage_last5: float | None = None
    hit_last8: tuple[int, int] | None = None   # (hits, games) at the pick side
    hit_last10: tuple[int, int] | None = None
    miss_minutes: list[float] = field(default_factory=list)  # last-10 misses
    max_stat_last10: float | None = None
    median_stat_last10: float | None = None
    mean_stat_last10_exmax: float | None = None  # last-10 mean, biggest game removed
    last_game_minutes: float | None = None
    absence: dict = field(default_factory=dict)  # absentee -> split dict
    sources: dict = field(default_factory=dict)


def _usage_series(g: pd.DataFrame) -> pd.Series | None:
    """Per-game box-score usage rate (%), or None without team totals."""
    if "tm_fga" not in g.columns:
        return None
    poss_used = (
        g["field_goals_attempted"].astype(float)
        + 0.44 * g["free_throws_attempted"].astype(float)
        + g["turnovers"].astype(float)
    )
    tm_poss = (
        g["tm_fga"].astype(float)
        + 0.44 * g["tm_fta"].astype(float)
        + g["tm_tov"].astype(float)
    )
    mp = g["minutes_f"].astype(float)
    usg = 100.0 * (poss_used * (g["tm_mp"].astype(float) / 5.0)) / (mp * tm_poss)
    return usg.where((mp > 0) & (tm_poss > 0))


def _mw_mean(vals: pd.Series, weights: pd.Series) -> float | None:
    ok = vals.notna() & (weights > 0)
    if ok.sum() == 0:
        return None
    return float((vals[ok] * weights[ok]).sum() / weights[ok].sum())


def absence_split(log: GameLog, absentee: str, market: str) -> dict | None:
    """The player's minutes and stat in games the absentee did vs did
    not play this season (same team, from the box-score master)."""
    flags = log.watch_played.get(absentee)
    if not flags or not len(log.games):
        return None
    stat = STAT_COLUMNS[market]
    g = log.games
    played_flag = g["game_id"].map(flags)
    out_games = g[played_flag == False]  # noqa: E712
    in_games = g[played_flag == True]  # noqa: E712
    if not len(out_games):
        return None

    def agg(d: pd.DataFrame) -> dict:
        mins = d["minutes_f"].astype(float)
        vals = d[stat].astype(float)
        return {
            "n": int(len(d)),
            "min": float(mins.mean()) if len(d) else None,
            "stat": float(vals.mean()) if len(d) else None,
            "per36": (
                float(vals.sum() / mins.sum() * 36.0) if mins.sum() else None
            ),
        }

    return {"with": agg(in_games), "without": agg(out_games)}


def assemble_evidence(log: GameLog, market: str, line: float, side: str,
                      absentees: tuple[str, ...] = ()) -> Evidence:
    """Compute the candidate evidence facts for one pick from a game log."""
    ev = Evidence()
    g = log.games
    ev.n_games = len(g)
    ev.sources["game_log"] = (
        f"player_boxscores_master.csv: {log.player}, {len(g)} regular-season "
        f"games before cutoff"
    )
    if len(g) == 0:
        return ev
    stat = STAT_COLUMNS[market]
    vals = g[stat].astype(float)
    mins = g["minutes_f"].astype(float)
    ev.season_min = float(mins.mean())
    ev.season_stat = float(vals.mean())
    ev.per36_season = float(vals.sum() / mins.sum() * 36.0) if mins.sum() else None
    l5 = g.tail(5)
    if len(l5) >= 3:
        ev.last5_min = float(l5["minutes_f"].mean())
        ev.last5_stat = float(l5[stat].astype(float).mean())
        m5 = l5["minutes_f"].astype(float).sum()
        ev.per36_last5 = (
            float(l5[stat].astype(float).sum() / m5 * 36.0) if m5 else None
        )
    ev.last_game_minutes = float(mins.iloc[-1])

    usg = _usage_series(g)
    if usg is not None:
        ev.usage_season = _mw_mean(usg, mins)
        if len(g) >= 3:
            ev.usage_last5 = _mw_mean(usg.tail(5), mins.tail(5))
        ev.sources["usage"] = (
            "box-score usage rate, standard formula (FGA + 0.44*FTA + TOV "
            "against team totals), player_boxscores_master.csv"
        )

    def hits(window: int):
        w = g.tail(window)
        if len(w) < window:
            return None
        v = w[stat].astype(float)
        k = int((v > line).sum()) if side == "over" else int((v < line).sum())
        return (k, window)

    ev.hit_last8 = hits(8)
    ev.hit_last10 = hits(10)
    w10 = g.tail(10)
    if len(w10) == 10:
        v10 = w10[stat].astype(float)
        if side == "over":
            miss_mask = v10 <= line
        else:
            miss_mask = v10 >= line
        ev.miss_minutes = [float(x) for x in w10["minutes_f"][miss_mask]]
        ev.max_stat_last10 = float(v10.max())
        ev.median_stat_last10 = float(v10.median())
        ev.mean_stat_last10_exmax = float(v10.drop(index=v10.idxmax()).mean())
    for a in absentees:
        split = absence_split(log, a, market)
        if split is not None:
            ev.absence[a] = split
    return ev


@dataclass
class PriceQuote:
    american: int
    implied: float  # 0..1
    book: str
    ts: str
    raw_price: float | None = None  # contract price when the source is one


def american_to_implied(american: int) -> float:
    if american > 0:
        return 100.0 / (american + 100.0)
    return (-american) / float(-american + 100.0)


def contract_to_american(p: float) -> int:
    """Exact American equivalent of a 0..1 contract price."""
    if p >= 0.5:
        return -round(100.0 * p / (1.0 - p))
    return round(100.0 * (1.0 - p) / p)


def best_tape_price(player: str, market: str, line: float, side: str) -> PriceQuote | None:
    """Best live price for a pick from the BestBook tape.

    Streams the tape once, keeps only the newest timestamp batch for the
    exact player, market, and line, then takes the best American price
    for the pick's side across books in that batch.
    """
    tape_market = "player_" + market
    tape_side = "yes" if side == "over" else "no"
    player_l = player.lower()
    best_t = -1.0
    best: PriceQuote | None = None
    with open(TAPE) as f:
        for raw in f:
            if player_l not in raw or tape_market not in raw:
                continue
            try:
                row = json.loads(raw)
            except Exception:
                continue
            if (
                row.get("player") != player_l
                or row.get("market") != tape_market
                or float(row.get("line", -1)) != float(line)
                or row.get("side") != tape_side
                or row.get("american") is None
            ):
                continue
            t = float(row.get("t", 0))
            if t < best_t:
                continue
            q = PriceQuote(
                american=int(row["american"]),
                implied=american_to_implied(int(row["american"])),
                book=str(row.get("book")),
                ts=str(row.get("ts")),
            )
            if t > best_t or best is None or q.american > best.american:
                best_t, best = t, q
    return best


@dataclass
class TapeSnapshot:
    """The newest tape batch for one player, market, and line."""

    best: PriceQuote                    # best price for the pick's side
    batch_ts: str                       # timestamp of the batch (snapshot time)
    panel_prob: float | None            # median devigged prob for the side
    panel_books: int                    # books quoting both sides at the line
    second_best_implied: float | None   # next-best book's implied, pick side
    n_books_line: int                   # books quoting the line at all


def _devig_prob(imp_yes: float, imp_no: float, side: str) -> float:
    tot = imp_yes + imp_no
    if tot <= 0:
        return 0.0
    return (imp_yes if side == "over" else imp_no) / tot


def tape_snapshot(player: str, market: str, line: float, side: str) -> TapeSnapshot | None:
    """Newest-batch tape picture for a pick: best price, cross-book
    panel (simple normalization devig, median across books quoting both
    sides at the line), and the second-best book, for the soft-book and
    price-lag thesis checks. The snapshot time is the batch timestamp.
    """
    tape_market = "player_" + market
    player_l = player.lower()
    rows: list[dict] = []
    best_t = -1.0
    with open(TAPE) as f:
        for raw in f:
            if player_l not in raw or tape_market not in raw:
                continue
            try:
                row = json.loads(raw)
            except Exception:
                continue
            if (
                row.get("player") != player_l
                or row.get("market") != tape_market
                or float(row.get("line", -1)) != float(line)
                or row.get("american") is None
                or row.get("removed")
            ):
                continue
            t = float(row.get("t", 0))
            if t > best_t:
                best_t, rows = t, [row]
            elif t == best_t:
                rows.append(row)
    if not rows:
        return None
    tape_side = "yes" if side == "over" else "no"
    by_book: dict[str, dict[str, dict]] = {}
    for r in rows:
        by_book.setdefault(str(r.get("book")), {})[str(r.get("side"))] = r
    side_rows = [b[tape_side] for b in by_book.values() if tape_side in b]
    if not side_rows:
        return None
    side_rows.sort(key=lambda r: int(r["american"]), reverse=True)
    top = side_rows[0]
    best = PriceQuote(
        american=int(top["american"]),
        implied=american_to_implied(int(top["american"])),
        book=str(top.get("book")),
        ts=str(top.get("ts")),
    )
    second = (
        american_to_implied(int(side_rows[1]["american"]))
        if len(side_rows) > 1 else None
    )
    probs = []
    for sides in by_book.values():
        if "yes" in sides and "no" in sides:
            probs.append(_devig_prob(
                american_to_implied(int(sides["yes"]["american"])),
                american_to_implied(int(sides["no"]["american"])),
                side,
            ))
    panel = None
    if probs:
        probs.sort()
        n = len(probs)
        panel = probs[n // 2] if n % 2 else 0.5 * (probs[n // 2 - 1] + probs[n // 2])
    return TapeSnapshot(
        best=best,
        batch_ts=str(rows[0].get("ts")),
        panel_prob=panel,
        panel_books=len(probs),
        second_best_implied=second,
        n_books_line=len(by_book),
    )


@dataclass
class InjuryContext:
    teammates_out: list[str]          # verified Out on the newest banked report
    coverage_note: str
    covered: bool = False             # a banked report covers this game date
    report_ts: str | None = None      # newest report timestamp used (ET)
    banked_at: str | None = None      # when that report was banked (UTC)
    source: str = ""                  # which store served the context
    new_out: list[str] = field(default_factory=list)  # Out now, not Out on the prior report day


def _read_report_csv(path: Path) -> pd.DataFrame | None:
    try:
        df = pd.read_csv(path)
    except Exception:
        return None
    if df.empty or "report_ts_et" not in df.columns:
        return None
    return df


def _newest_report_in(day_dir: Path) -> tuple[pd.DataFrame, str] | None:
    """The report file in a day directory with the latest report_ts_et."""
    best: tuple[pd.DataFrame, str] | None = None
    for p in sorted(day_dir.glob("report_*.csv")):
        df = _read_report_csv(p)
        if df is None:
            continue
        ts = str(df["report_ts_et"].max())
        if best is None or ts > best[1]:
            best = (df, ts)
    return best


def _outs_from_report(df: pd.DataFrame, team_abbr: str, player: str,
                      game_date: str) -> list[str]:
    rows = df[
        (df["game_date"] == game_date)
        & (df["team_code"] == team_abbr)
        & (df["status"] == "Out")
        & (df["player"] != player)
    ]
    return sorted(set(rows["player"]))


def injury_context(team_abbr: str, player: str, game_date: str) -> InjuryContext:
    """Verified teammate absences for a game date from the freshest
    injury source we operate: the desk's banked NBA official reports.

    Only status == Out on the newest banked report covering the game
    date counts as a verified absence; Questionable / Doubtful /
    Probable never do. new_out names teammates Out on that report who
    were not Out on the newest report covering the previous day, which
    is what the stale-price thesis means by a fresh lineup change.
    Falls back to the historical parquet for dates the desk bank does
    not cover, and says so.
    """
    for store, base in (("desk official report bank", DESK_INJURY_OFFICIAL),
                        ("desk raw report bank", DESK_INJURY_RAW)):
        day_dir = base / game_date
        if day_dir.is_dir():
            got = _newest_report_in(day_dir)
            if got is not None:
                df, ts = got
                outs = _outs_from_report(df, team_abbr, player, game_date)
                banked = (
                    str(df["banked_at_utc"].max()) if "banked_at_utc" in df else None
                )
                new_out: list[str] = []
                prev = (  # previous calendar day's newest report, same store
                    base / str(_date.fromisoformat(game_date) - timedelta(days=1))
                )
                if prev.is_dir():
                    got_prev = _newest_report_in(prev)
                    if got_prev is not None:
                        prev_outs = set(_outs_from_report(
                            got_prev[0], team_abbr, player,
                            str(_date.fromisoformat(game_date) - timedelta(days=1)),
                        ))
                        new_out = [n for n in outs if n not in prev_outs]
                return InjuryContext(
                    teammates_out=outs,
                    coverage_note=(
                        f"NBA official injury report {ts} ET ({store}), "
                        f"banked {banked}"
                    ),
                    covered=True,
                    report_ts=ts,
                    banked_at=banked,
                    source=store,
                    new_out=new_out,
                )
    # Historical fallback: the banked parquet of official reports.
    df = pd.read_parquet(INJURIES, columns=["game_date", "team_code", "player", "status"])
    max_cov = str(df["game_date"].max()) if not df.empty else "none"
    if not df.empty and game_date <= max_cov:
        rows = df[
            (df["game_date"] == game_date)
            & (df["team_code"] == team_abbr)
            & (df["status"] == "Out")
            & (df["player"] != player)
        ]
        return InjuryContext(
            teammates_out=sorted(set(rows["player"])),
            coverage_note=f"NBA official injury reports (banked parquet) for {game_date}",
            covered=True,
            source="banked parquet of official reports",
        )
    return InjuryContext(
        teammates_out=[],
        coverage_note=(
            f"no banked injury report covers {game_date}; freshest banked "
            f"coverage ends {max_cov}"
        ),
        covered=False,
        source="none",
    )
