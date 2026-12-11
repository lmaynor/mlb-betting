"""ESPN NBA play-by-play capture for the 2026-27 season (BNK-25).

Banks raw ESPN summary JSON per game under raw/<YYYYMMDD>/<event_id>.json and
builds a normalized plays table (plays.jsonl) plus a games table (games.jsonl)
from the raw bank. Raw is banked first and never modified after banking; the
normalized tables are always rebuilt from raw, so they are disposable views.

Storage backends (PBP_STORE env var):
  local (default)  the folder on disk, exactly as the original VM bank ran.
                   Used for backfills and local verification.
  gcs              a GCS prefix, for the Cloud Run Job (OPS-41). Bucket comes
                   from PBP_GCS_BUCKET, falling back to MLB_GCS_BUCKET (the
                   Cloud Run jobs inject that from the mlb-gcs-bucket secret).
                   Prefix from PBP_GCS_PREFIX, default NBA/pbp/espn/2026-27,
                   matching the bucket layout of the other banks (NBA/
                   injuries/espn, NBA/raw, NBA/shots sit beside it).

Idempotency is keyed on the raw object itself in both backends: a game counts
as banked only when its raw payload exists in the store, parses, and carries a
plays list. Re-running a date therefore skips banked games in either store.

Source: ESPN public site API (scoreboard + summary endpoints).
User-Agent note: ESPN returns 403 for any UA containing an email address or
"@", so we send the plain declared UA below.
"""

import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE, "raw")
UA = "bayesratings-models/0.1 Beezy Research"
SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date}"
SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={event_id}"
SLEEP_S = 0.4

STORE = os.environ.get("PBP_STORE", "local").strip().lower()
GCS_BUCKET = (
    os.environ.get("PBP_GCS_BUCKET") or os.environ.get("MLB_GCS_BUCKET") or ""
).strip()
GCS_PREFIX = os.environ.get("PBP_GCS_PREFIX", "NBA/pbp/espn/2026-27").strip("/")


# --------------------------------------------------------------------------
# Store layer. Keys are bank-relative: "raw/<YYYYMMDD>/<event_id>.json",
# "games.jsonl", "plays.jsonl", "capture_log.jsonl", "coverage.json".
# Local mode maps a key to BASE/<key>; GCS mode to <GCS_PREFIX>/<key> in
# GCS_BUCKET.
# --------------------------------------------------------------------------

_gcs_bucket_obj = None


def _gcs_bucket():
    global _gcs_bucket_obj
    if _gcs_bucket_obj is None:
        from google.cloud import storage  # lazy: local mode needs no deps

        if not GCS_BUCKET:
            raise RuntimeError(
                "PBP_STORE=gcs but no bucket set (PBP_GCS_BUCKET / MLB_GCS_BUCKET)"
            )
        project = (
            os.environ.get("GCP_PROJECT")
            or os.environ.get("GOOGLE_CLOUD_PROJECT")
            or None
        )
        _gcs_bucket_obj = storage.Client(project=project).bucket(GCS_BUCKET)
    return _gcs_bucket_obj


def _gcs_key(key):
    return f"{GCS_PREFIX}/{key}" if GCS_PREFIX else key


def store_exists(key):
    if STORE == "gcs":
        return _gcs_bucket().blob(_gcs_key(key)).exists()
    return os.path.exists(os.path.join(BASE, key))


def store_read_bytes(key):
    if STORE == "gcs":
        return _gcs_bucket().blob(_gcs_key(key)).download_as_bytes()
    with open(os.path.join(BASE, key), "rb") as f:
        return f.read()


def store_write_bytes(key, data):
    if STORE == "gcs":
        _gcs_bucket().blob(_gcs_key(key)).upload_from_string(data)
        return
    path = os.path.join(BASE, key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def store_list_raw_keys():
    """All raw game keys in the store, sorted: raw/<YYYYMMDD>/<event_id>.json"""
    if STORE == "gcs":
        prefix = _gcs_key("raw") + "/"
        keys = []
        for blob in _gcs_bucket().list_blobs(prefix=prefix):
            rel = blob.name[len(_gcs_key("")):] if GCS_PREFIX else blob.name
            if rel.endswith(".json"):
                keys.append(rel)
        return sorted(keys)
    keys = []
    if os.path.isdir(RAW_DIR):
        for date_str in sorted(os.listdir(RAW_DIR)):
            dpath = os.path.join(RAW_DIR, date_str)
            if not os.path.isdir(dpath):
                continue
            for fname in sorted(os.listdir(dpath)):
                if fname.endswith(".json"):
                    keys.append(f"raw/{date_str}/{fname}")
    return sorted(keys)


def raw_key(date_str, event_id):
    return f"raw/{date_str}/{event_id}.json"


def load_raw(key):
    """Parsed raw payload for a store key, or None if absent/unparseable."""
    try:
        return json.loads(store_read_bytes(key).decode("utf-8"))
    except Exception:
        return None


def valid_raw(key):
    """A raw payload counts as banked only if it exists, parses, and has plays."""
    if not store_exists(key):
        return False
    data = load_raw(key)
    return isinstance((data or {}).get("plays"), list)


# --------------------------------------------------------------------------
# ESPN fetch + banking
# --------------------------------------------------------------------------


def fetch_json(url, retries=1):
    """GET JSON with the declared UA. Retries transient failures `retries` times."""
    last_err = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:  # HTTP errors, timeouts, bad JSON
            last_err = e
            if attempt < retries:
                time.sleep(2.0)
    raise last_err


def list_expected_games(date_str):
    """Completed regular-season games on a scoreboard date (YYYYMMDD).

    Returns (expected, not_final) where expected is a list of event dicts for
    STATUS_FINAL regular-season (season type 2) games, and not_final lists
    regular-season events that exist but are not final yet.
    """
    sb = fetch_json(SCOREBOARD_URL.format(date=date_str))
    expected, not_final = [], []
    for e in sb.get("events", []):
        if e.get("season", {}).get("type") != 2:
            continue
        st = e.get("status", {}).get("type", {})
        if st.get("completed"):
            expected.append({"event_id": e["id"], "name": e.get("name", "")})
        else:
            not_final.append(
                {"event_id": e["id"], "name": e.get("name", ""), "state": st.get("name", "")}
            )
    return expected, not_final


def bank_game(date_str, event_id):
    """Download one game's summary into the raw bank. Idempotent.

    Returns a result dict with status: banked / already_banked / failed.
    """
    key = raw_key(date_str, event_id)
    if valid_raw(key):
        n = len(load_raw(key)["plays"])
        return {"event_id": event_id, "status": "already_banked", "plays": n}
    try:
        data = fetch_json(SUMMARY_URL.format(event_id=event_id), retries=1)
    except Exception as e:
        return {"event_id": event_id, "status": "failed", "error": f"fetch: {e}"}
    if not isinstance(data.get("plays"), list):
        return {"event_id": event_id, "status": "failed", "error": "summary has no plays list"}
    store_write_bytes(key, json.dumps(data).encode("utf-8"))
    # Verify from the store before counting it as banked.
    if not valid_raw(key):
        return {"event_id": event_id, "status": "failed", "error": "written payload failed validation"}
    return {"event_id": event_id, "status": "banked", "plays": len(data["plays"])}


def bank_date(date_str, sleep_s=SLEEP_S):
    """Bank every completed regular-season game for one date.

    Returns a per-date coverage dict.
    """
    expected, not_final = list_expected_games(date_str)
    results = []
    for g in expected:
        r = bank_game(date_str, g["event_id"])
        r["name"] = g["name"]
        results.append(r)
        if r["status"] == "banked":
            time.sleep(sleep_s)
    banked = [r for r in results if r["status"] in ("banked", "already_banked")]
    return {
        "date": date_str,
        "expected": len(expected),
        "banked": len(banked),
        "newly_banked": sum(1 for r in results if r["status"] == "banked"),
        "plays": sum(r.get("plays", 0) for r in banked),
        "failures": [r for r in results if r["status"] == "failed"],
        "not_final": not_final,
    }


# --------------------------------------------------------------------------
# Normalization: raw bank -> games.jsonl + plays.jsonl (disposable views)
# --------------------------------------------------------------------------


def _clock_seconds(display):
    """'11:24' -> 684 seconds remaining in the period. None if unparseable."""
    try:
        parts = display.split(":")
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        if len(parts) == 1:
            return int(float(parts[0]))
    except Exception:
        return None
    return None


def _game_rows(date_str, event_id, data):
    """(game_row, [play_row, ...]) for one raw payload. Pure extraction."""
    header = data.get("header", {})
    comps = header.get("competitions", [{}])
    comp = comps[0] if comps else {}
    home = away = None
    for c in comp.get("competitors", []):
        team = c.get("team", {})
        row = {
            "team_id": team.get("id"),
            "abbr": team.get("abbreviation"),
            "score": c.get("score"),
        }
        if c.get("homeAway") == "home":
            home = row
        elif c.get("homeAway") == "away":
            away = row
    game_row = {
        "game_id": event_id,
        "date": date_str,
        "start_utc": comp.get("date"),
        "home_team_id": home["team_id"] if home else None,
        "home_abbr": home["abbr"] if home else None,
        "home_score": int(home["score"]) if home and home["score"] is not None else None,
        "away_team_id": away["team_id"] if away else None,
        "away_abbr": away["abbr"] if away else None,
        "away_score": int(away["score"]) if away and away["score"] is not None else None,
    }
    home_id = home["team_id"] if home else None
    away_id = away["team_id"] if away else None
    play_rows = []
    for p in data.get("plays", []):
        team_id = (p.get("team") or {}).get("id")
        side = None
        if team_id is not None and home_id is not None:
            if str(team_id) == str(home_id):
                side = "home"
            elif str(team_id) == str(away_id):
                side = "away"
        coord = p.get("coordinate") or {}
        shot_x, shot_y = coord.get("x"), coord.get("y")
        # ESPN uses a large negative sentinel for "no coordinate".
        if shot_x is not None and abs(shot_x) > 100:
            shot_x = None
        if shot_y is not None and abs(shot_y) > 100:
            shot_y = None
        clock = (p.get("clock") or {}).get("displayValue")
        play_rows.append(
            {
                "game_id": event_id,
                "date": date_str,
                "sequence": int(p["sequenceNumber"]) if p.get("sequenceNumber") else None,
                "play_id": p.get("id"),
                "period": (p.get("period") or {}).get("number"),
                "clock": clock,
                "clock_seconds_remaining": _clock_seconds(clock) if clock else None,
                "team_id": team_id,
                "team_side": side,
                "athlete_ids": [
                    (part.get("athlete") or {}).get("id")
                    for part in p.get("participants", [])
                ],
                "play_type_id": (p.get("type") or {}).get("id"),
                "play_type": (p.get("type") or {}).get("text"),
                "text": p.get("text"),
                "short_description": p.get("shortDescription"),
                "shot_x": shot_x,
                "shot_y": shot_y,
                "scoring_play": p.get("scoringPlay"),
                "shooting_play": p.get("shootingPlay"),
                "score_value": p.get("scoreValue"),
                "points_attempted": p.get("pointsAttempted"),
                "home_score": p.get("homeScore"),
                "away_score": p.get("awayScore"),
                "wallclock": p.get("wallclock"),
            }
        )
    return game_row, play_rows


def normalize():
    """Rebuild games.jsonl and plays.jsonl from every raw payload in the store.

    Returns (n_games, n_plays).
    """
    games_out = []
    plays_out = []
    for key in store_list_raw_keys():
        parts = key.split("/")  # raw/<YYYYMMDD>/<event_id>.json
        date_str, event_id = parts[1], parts[2][:-5]
        data = load_raw(key)
        if data is None:
            continue
        game_row, play_rows = _game_rows(date_str, event_id, data)
        games_out.append(game_row)
        plays_out.extend(play_rows)
    games_out.sort(key=lambda g: (g["date"], g["game_id"]))
    plays_out.sort(key=lambda r: (r["date"], r["game_id"], r["sequence"] or 0))
    store_write_bytes(
        "games.jsonl",
        "".join(json.dumps(g) + "\n" for g in games_out).encode("utf-8"),
    )
    store_write_bytes(
        "plays.jsonl",
        "".join(json.dumps(r) + "\n" for r in plays_out).encode("utf-8"),
    )
    return len(games_out), len(plays_out)


if __name__ == "__main__":
    n_games, n_plays = normalize()
    print(f"normalized: {n_games} games, {n_plays} plays")
