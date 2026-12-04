#!/usr/bin/env python3
"""NFL timestamped injury archiver -- parse step.

Turns raw captures in mirror/NFL/injuries_forward/<date>/ into structured
rows: player, team, status, designation, captured_at_utc (+ provenance:
kind, event_id, source injury date, position, injury type).

Reads each raw capture's .meta.json sidecar for the immutable capture stamp;
never trusts the payload's own clock for captured_at_utc.

Usage:
  python parse.py [--date 2026-11-29] [--capture <filename substring>]
Writes parsed/<date>/rows_<capture-stem>.csv + .jsonl per capture and
prints row counts per capture.
"""
import argparse, csv, glob, json, os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
MIRROR = os.path.join(ROOT, "mirror", "NFL", "injuries_forward")

FIELDS = ["player", "player_id", "team", "team_abbr", "status", "designation",
          "position", "injury_type", "source_date", "captured_at_utc",
          "kind", "week", "slate", "event_id"]


def rows_from_league(payload, meta):
    out = []
    for t in payload.get("injuries", []):
        team = t.get("displayName", "")
        abbr = t.get("abbreviation", "")
        for inj in t.get("injuries", []):
            out.append(row(inj, team, abbr, meta))
    return out


def rows_from_summary(payload, meta):
    out = []
    for t in payload.get("injuries", []):
        team_obj = t.get("team", {})
        team = team_obj.get("displayName", "")
        abbr = team_obj.get("abbreviation", "")
        for inj in t.get("injuries", []):
            out.append(row(inj, team, abbr, meta))
    return out


def athlete_id(ath):
    if ath.get("id"):
        return str(ath["id"])
    for link in ath.get("links", []) or []:
        href = link.get("href", "")
        if "/player/_/id/" in href:
            return href.split("/player/_/id/")[1].split("/")[0]
    return ""


def row(inj, team, abbr, meta):
    ath = inj.get("athlete", {}) or {}
    det = inj.get("details", {}) or {}
    fs = det.get("fantasyStatus", {}) or {}
    status = inj.get("status", "")
    designation = fs.get("description") or fs.get("abbreviation") or status
    pos = ath.get("position", {}) or {}
    return {
        "player": ath.get("displayName", ""),
        "player_id": athlete_id(ath),
        "team": team,
        "team_abbr": abbr,
        "status": status,
        "designation": designation,
        "position": pos.get("abbreviation", "") if isinstance(pos, dict) else "",
        "injury_type": det.get("type", ""),
        "source_date": inj.get("date", ""),
        "captured_at_utc": meta.get("captured_at_utc", ""),
        "kind": meta.get("kind", ""),
        "week": meta.get("week", ""),
        "slate": meta.get("slate", ""),
        "event_id": meta.get("event_id", "") or "",
    }


def rows_from_roster(payload, meta):
    out = []
    for e in payload.get("entries", []):
        if e.get("didNotPlay"):
            status = "Inactive (didNotPlay)"
        elif e.get("active"):
            status = "Active (dressed)"
        else:
            status = "Rostered (flag unset)"
        out.append({
            "player": e.get("displayName", ""),
            "player_id": str(e.get("playerId", "")),
            "team": meta.get("team_abbr", ""),
            "team_abbr": meta.get("team_abbr", ""),
            "status": status,
            "designation": "starter" if e.get("starter") else "",
            "position": "",
            "injury_type": "",
            "source_date": "",
            "captured_at_utc": meta.get("captured_at_utc", ""),
            "kind": meta.get("kind", ""),
            "week": meta.get("week", ""),
            "slate": meta.get("slate", ""),
            "event_id": meta.get("event_id", "") or "",
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="", help="capture date dir (default: latest)")
    ap.add_argument("--capture", default="", help="filename substring filter")
    args = ap.parse_args()

    dates = sorted(glob.glob(os.path.join(MIRROR, "20*")))
    if not dates:
        print("no captures found", file=sys.stderr)
        return 2
    date_dir = os.path.join(MIRROR, args.date) if args.date else dates[-1]
    date_name = os.path.basename(date_dir)
    out_dir = os.path.join(ROOT, "parsed", date_name)
    os.makedirs(out_dir, exist_ok=True)

    total = 0
    for raw in sorted(glob.glob(os.path.join(date_dir, "*.json"))):
        if raw.endswith(".meta.json"):
            continue
        if args.capture and args.capture not in os.path.basename(raw):
            continue
        meta_path = raw + ".meta.json"
        if not os.path.exists(meta_path):
            print(f"SKIP {os.path.basename(raw)}: no sidecar")
            continue
        meta = json.load(open(meta_path))
        payload = json.load(open(raw))
        kind = meta.get("kind", "")
        if kind == "league_injuries":
            rows = rows_from_league(payload, meta)
        elif kind == "game_summary":
            rows = rows_from_summary(payload, meta)
        elif kind == "core_roster":
            rows = rows_from_roster(payload, meta)
        else:
            continue  # scoreboard etc. are evidence, not injury rows
        stem = os.path.splitext(os.path.basename(raw))[0]
        with open(os.path.join(out_dir, f"rows_{stem}.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(rows)
        with open(os.path.join(out_dir, f"rows_{stem}.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        from collections import Counter
        by_status = Counter(r["status"] for r in rows)
        print(f"{os.path.basename(raw)}: {len(rows)} rows  statuses={dict(by_status)}")
        total += len(rows)
    print(f"TOTAL structured rows: {total} (date {date_name})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
