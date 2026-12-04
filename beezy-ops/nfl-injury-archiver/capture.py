#!/usr/bin/env python3
"""NFL timestamped injury archiver -- capture step.

Pulls the current NFL injury reports (ESPN league endpoint) and, per game,
the ESPN game-summary injury sections (which carry the official game-day
inactive designations once they post, ~T-90m), and stores every pull as a
RAW payload file plus a JSON sidecar stamped with the immutable UTC capture
time. Raw first, structure later (see parse.py).

Local mirror:  <archiver>/mirror/NFL/injuries_forward/<utc-date>/
GCS bank:      gs://concrete-crow-445205-m4-mlb-data/NFL/injuries_forward/<utc-date>/

UA rule (standing): for site.api.espn.com the User-Agent must NOT contain an
email address. All endpoints used here are ESPN, so the UA is email-free.

Usage:
  python capture.py [--kind league|gameday|all] [--no-upload]
  python capture.py --kind gameday --events 401873087,401873088
Exit code 0 if at least one capture succeeded; 2 if everything failed.
"""
import argparse, hashlib, json, os, subprocess, sys, urllib.request, urllib.error
from datetime import datetime, timezone

BASE = "https://site.api.espn.com/apis/site/v2/sports/football/nfl"
UA = "Beezy Research (beezy.fyi)"  # no email: ESPN UA rule
BUCKET = "concrete-crow-445205-m4-mlb-data"
PREFIX = "NFL/injuries_forward"
ROOT = os.path.dirname(os.path.abspath(__file__))
MIRROR = os.path.join(ROOT, "mirror")
GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
ENV = dict(os.environ,
           GOOGLE_APPLICATION_CREDENTIALS=os.path.expanduser(
               "~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"),
           GOOGLE_CLOUD_PROJECT="concrete-crow-445205-m4")


def now_utc():
    return datetime.now(timezone.utc)


def stamp(dt):
    return dt.strftime("%Y%m%dT%H%M%SZ")


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def save_capture(kind, label, url, status, body, captured, week, slate, event_id=None, **extra):
    date_dir = os.path.join(MIRROR, PREFIX, captured.strftime("%Y-%m-%d"))
    os.makedirs(date_dir, exist_ok=True)
    fname = f"{kind}_{label}_{stamp(captured)}.json"
    path = os.path.join(date_dir, fname)
    with open(path, "wb") as f:
        f.write(body)
    sidecar = {
        "source": "espn",
        "kind": kind,
        "url": url,
        "captured_at_utc": captured.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "week": week,
        "slate": slate,
        "event_id": event_id,
        "http_status": status,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
    }
    sidecar.update(extra)
    try:
        payload = json.loads(body)
        if isinstance(payload, dict) and payload.get("timestamp"):
            sidecar["source_timestamp"] = payload["timestamp"]
    except Exception:
        pass
    with open(path + ".meta.json", "w") as f:
        json.dump(sidecar, f, indent=1)
    return path


def upload(paths, log):
    for p in paths:
        dest = f"gs://{BUCKET}/{PREFIX}/{os.path.basename(os.path.dirname(p))}/"
        r = subprocess.run([GCLOUD, "storage", "cp", p, dest],
                           capture_output=True, text=True, env=ENV, timeout=180)
        if r.returncode != 0:
            log(f"UPLOAD FAIL {p}: {r.stderr.strip()[:300]}")
        else:
            log(f"uploaded {os.path.basename(p)} -> {dest}")


def slate_label(event_date_utc):
    # kickoff buckets (UTC) for Sunday slates
    hhmm = event_date_utc[11:16]
    if hhmm in ("18:00", "17:00"):
        return "early"
    if hhmm.startswith("21:"):
        return "late"
    if hhmm.startswith("01:"):
        return "night"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["league", "gameday", "roster", "all"], default="all")
    ap.add_argument("--events", default="", help="comma-separated ESPN event ids (default: today's pre/in games from scoreboard)")
    ap.add_argument("--no-upload", action="store_true")
    args = ap.parse_args()

    captured = now_utc()
    logdir = os.path.join(MIRROR, "logs")
    os.makedirs(logdir, exist_ok=True)
    logpath = os.path.join(logdir, f"run_{stamp(captured)}.log")
    lf = open(logpath, "a")

    def log(msg):
        line = f"[{now_utc().strftime('%Y-%m-%dT%H:%M:%SZ')}] {msg}"
        print(line)
        lf.write(line + "\n")
        lf.flush()

    saved, failures = [], 0
    week = None
    events = []

    # Scoreboard first: week number + today's event list (also banked raw).
    try:
        status, body = fetch(f"{BASE}/scoreboard")
        sb = json.loads(body)
        week = (sb.get("week") or {}).get("number")
        saved.append(save_capture("scoreboard", f"week{week}", f"{BASE}/scoreboard",
                                  status, body, captured, week, "slate-index"))
        log(f"scoreboard ok: week={week}, {len(sb.get('events', []))} events")
        today_ct = captured.astimezone(timezone.utc).strftime("%Y-%m-%d")
        for ev in sb.get("events", []):
            st = (ev.get("status") or {}).get("type", {}).get("state")
            # today's games in US terms: kickoff date UTC 16:00 today -> 08:00 tomorrow
            if st in ("pre", "in"):
                comps = [(c["team"]["id"], c["team"].get("abbreviation", ""))
                         for c in ev["competitions"][0]["competitors"]]
                events.append((ev["id"], ev.get("date", ""), ev.get("name", ""), comps))
    except Exception as e:
        failures += 1
        log(f"SCOREBOARD FAIL: {e!r}")

    if args.events:
        wanted = set(args.events.split(","))
        events = [e for e in events if e[0] in wanted] or \
                 [(eid, "", "", []) for eid in wanted]

    if args.kind in ("league", "all"):
        url = f"{BASE}/injuries"
        try:
            status, body = fetch(url)
            saved.append(save_capture("league_injuries", f"week{week}", url,
                                      status, body, now_utc(), week, "report"))
            n = sum(len(t.get("injuries", [])) for t in json.loads(body).get("injuries", []))
            log(f"league injuries ok: {n} entries across {len(json.loads(body).get('injuries', []))} teams")
        except Exception as e:
            failures += 1
            log(f"LEAGUE INJURIES FAIL: {e!r}; falling back to per-team endpoints")
            team_ids = sorted({c["team"]["id"] for _, _, _ in []} )  # placeholder
            # fallback: per-team injury endpoints for teams on this week's scoreboard
            sb_teams = set()
            try:
                sb = json.loads(open([p for p in saved if "scoreboard" in p][0], "rb").read())
                for ev in sb.get("events", []):
                    for comp in ev["competitions"][0]["competitors"]:
                        sb_teams.add((comp["team"]["id"], comp["team"].get("abbreviation", comp["team"]["id"])))
            except Exception as e2:
                log(f"fallback team enumeration failed: {e2!r}")
            for tid, abbr in sorted(sb_teams):
                turl = f"{BASE}/teams/{tid}/injuries"
                try:
                    status, body = fetch(turl)
                    saved.append(save_capture("team_injuries", abbr.lower(), turl,
                                              status, body, now_utc(), week, "report"))
                except Exception as e3:
                    failures += 1
                    log(f"TEAM INJURIES FAIL {abbr}: {e3!r}")

    if args.kind in ("gameday", "all"):
        for eid, edate, ename, _comps in events:
            url = f"{BASE}/summary?event={eid}"
            try:
                status, body = fetch(url)
                slate = slate_label(edate) if edate else "unknown"
                p = save_capture("game_summary", eid, url, status, body,
                                 now_utc(), week, slate, event_id=eid)
                saved.append(p)
                summ = json.loads(body)
                ninj = sum(len(t.get("injuries", [])) for t in summ.get("injuries", []))
                log(f"summary ok {eid} {ename} slate={slate}: {ninj} injury entries")
            except Exception as e:
                failures += 1
                log(f"SUMMARY FAIL {eid}: {e!r}")

    if args.kind in ("roster", "all"):
        for eid, edate, ename, comps in events:
            slate = slate_label(edate) if edate else "unknown"
            for tid, abbr in comps:
                url = (f"https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/"
                       f"events/{eid}/competitions/{eid}/competitors/{tid}/roster")
                try:
                    status, body = fetch(url)
                    p = save_capture("core_roster", f"{eid}_{abbr.lower()}", url,
                                     status, body, now_utc(), week, slate,
                                     event_id=eid, team_id=tid, team_abbr=abbr)
                    saved.append(p)
                    ros = json.loads(body)
                    ents = ros.get("entries", [])
                    ndnp = sum(1 for e in ents if e.get("didNotPlay"))
                    nact = sum(1 for e in ents if e.get("active"))
                    log(f"roster ok {eid} {abbr}: {len(ents)} entries, active={nact}, didNotPlay={ndnp}")
                except Exception as e:
                    failures += 1
                    log(f"ROSTER FAIL {eid} {abbr}: {e!r}")

    if not args.no_upload and saved:
        upload(saved + [p + ".meta.json" for p in saved], log)
    log(f"run done: {len(saved)} captures saved, {failures} failures; log={logpath}")
    lf.close()
    return 0 if saved else 2


if __name__ == "__main__":
    sys.exit(main())
