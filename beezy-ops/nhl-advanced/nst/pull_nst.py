#!/usr/bin/env python3
"""Natural Stat Trick keyed-API puller (BNK-19).

Fetches NST tables from data.naturalstattrick.com using the keyed API.
The API key is read from Secret Manager (project concrete-crow-445205-m4,
secret nst-api-key) into memory only. It is never written to disk, a log,
or a report. Request URLs are built in memory; anything logged has the
key redacted.

Token budget (owner-supplied): 1,800 standard + 800 burst tokens; each
page request costs 10 tokens; standard refills +150 per 5 minutes and
burst refills completely every 5 minutes. Sustained pace is about
3 pages/minute, so requests are paced at a 20 second minimum interval.
A token ledger (counts only) is kept in pull_state.json. Every banked
page is checkpointed, so a stop or reboot resumes cleanly. On the first
API error the run stops and reports rather than burning budget on
retries.

Usage:
    python3 pull_nst.py discover   # 2 pages: column discovery, 2024-25 5v5 oi
    python3 pull_nst.py run        # bulk matrix, priority order, resumable
    python3 pull_nst.py status     # print ledger + checkpoint summary
"""

import io
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests

BASE = "https://data.naturalstattrick.com"
GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
PROJECT = "concrete-crow-445205-m4"
SECRET = "nst-api-key"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, "pull_state.json")
MANIFEST_PATH = os.path.join(HERE, "manifest.csv")
PAGE_COST = 10
MIN_INTERVAL_S = 20.0
UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"

SEASONS = ["20232024", "20242025", "20252026"]
SITS = ["5v5", "ev", "pp", "pk", "all"]


def get_key():
    out = subprocess.run(
        [GCLOUD, "secrets", "versions", "access", "latest",
         "--secret=" + SECRET, "--project=" + PROJECT],
        capture_output=True, text=True, check=True)
    return out.stdout.strip()


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            return json.load(f)
    return {"done": {}, "ledger": {"pages": 0, "tokens": 0},
            "errors": [], "last_request_ts": 0.0}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_PATH)


def append_manifest(row):
    cols = ["ts_utc", "page_key", "endpoint", "rows", "cols",
            "tokens_total", "status"]
    exists = os.path.exists(MANIFEST_PATH)
    with open(MANIFEST_PATH, "a") as f:
        if not exists:
            f.write(",".join(cols) + "\n")
        f.write(",".join(str(row.get(c, "")) for c in cols) + "\n")


def redact(url, key):
    return url.replace(key, "REDACTED")


def fetch_page(state, key, endpoint, params, page_key):
    """Fetch one page, pace, parse, checkpoint. Returns (df, ids)."""
    wait = MIN_INTERVAL_S - (time.time() - state.get("last_request_ts", 0.0))
    if wait > 0:
        time.sleep(wait)
    url = BASE + "/" + endpoint
    full = dict(params)
    full["key"] = key
    state["last_request_ts"] = time.time()
    resp = requests.get(url, params=full, headers={"User-Agent": UA},
                        timeout=120)
    state["ledger"]["pages"] += 1
    state["ledger"]["tokens"] += PAGE_COST
    if resp.status_code != 200:
        msg = "HTTP %d for %s" % (resp.status_code, page_key)
        state["errors"].append({"ts": datetime.now(timezone.utc).isoformat(),
                                "page_key": page_key, "error": msg})
        save_state(state)
        raise RuntimeError(msg)
    tables = pd.read_html(io.StringIO(resp.text), header=0,
                          na_values=["-"])
    if not tables:
        msg = "no tables parsed for %s" % page_key
        state["errors"].append({"ts": datetime.now(timezone.utc).isoformat(),
                                "page_key": page_key, "error": msg})
        save_state(state)
        raise RuntimeError(msg)
    df = tables[0]
    ids = re.findall(r"playerid=(\d+)", resp.text)
    return df, ids, resp.text


def clean_df(df, ids):
    """Attach player ids if the href count aligns with the row count."""
    df = df.copy()
    # NST tables repeat a 'Player' style first column; drop fully unnamed
    # leading index artifacts but keep all real columns.
    if len(ids) == len(df):
        df.insert(0, "nst_player_id", [int(x) for x in ids])
    return df


def bank(state, key, endpoint, params, page_key, fname):
    if page_key in state["done"]:
        print("skip (done):", page_key)
        return None
    df, ids, _html = fetch_page(state, key, endpoint, params, page_key)
    df = clean_df(df, ids)
    if len(df) == 0:
        msg = "zero rows for %s" % page_key
        state["errors"].append({"ts": datetime.now(timezone.utc).isoformat(),
                                "page_key": page_key, "error": msg})
        save_state(state)
        raise RuntimeError(msg)
    path = os.path.join(HERE, fname)
    df.to_csv(path, index=False)
    state["done"][page_key] = {
        "file": fname, "rows": int(len(df)), "cols": int(len(df.columns)),
        "ts": datetime.now(timezone.utc).isoformat()}
    save_state(state)
    append_manifest({
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "page_key": page_key, "endpoint": endpoint,
        "rows": len(df), "cols": len(df.columns),
        "tokens_total": state["ledger"]["tokens"], "status": "ok"})
    print("banked %-58s rows=%-6d tokens=%d" %
          (page_key, len(df), state["ledger"]["tokens"]))
    return df


def playerteams_params(season, sit, stdoi, rate, pos="S", lines="single"):
    return {
        "fromseason": season, "thruseason": season, "stype": 2,
        "sit": sit, "score": "all", "stdoi": stdoi, "rate": rate,
        "team": "ALL", "pos": pos, "loc": "B", "toi": 0,
        "gpfilt": "none", "fd": "", "td": "", "tgp": 410,
        "lines": lines, "draftteam": "ALL"}


def teamtable_params(season, sit, rate):
    return {
        "fromseason": season, "thruseason": season, "stype": 2,
        "sit": sit, "score": "all", "rate": rate,
        "team": "all", "loc": "B", "gpf": 410, "fd": "", "td": ""}


def discover():
    key = get_key()
    state = load_state()
    for rate in ["n", "r"]:
        pk = "discover/playerteams/oi/5v5/%s/20242025" % rate
        df, ids, html = fetch_page(
            state, key, "playerteams.php",
            playerteams_params("20242025", "5v5", "oi", rate), pk)
        print("=" * 70)
        print("rate=%s shape=%s playerid_hrefs=%d" %
              (rate, df.shape, len(ids)))
        print("columns:")
        for c in df.columns:
            print("  -", repr(c))
        hits = [c for c in df.columns
                if re.search(r"qoc|qot|opp|teammat|rel\b", str(c), re.I)]
        print("QoC/QoT-ish columns:", hits)
        print("raw html mentions QoC:", "QoC" in html,
              "| QoT:", "QoT" in html)
        print(df.head(2).to_string())
        save_state(state)


def run():
    key = get_key()
    state = load_state()
    jobs = []
    # Priority 2: on-ice skaters, counts + rates + relative
    for season in SEASONS:
        for sit in SITS:
            for rate in ["n", "y", "r"]:
                jobs.append(("playerteams.php",
                             playerteams_params(season, sit, "oi", rate),
                             "playerteams/oi/%s/%s/%s" % (sit, rate, season),
                             "playerteams_oi_%s_%s_%s.csv" % (sit, rate, season)))
    # Priority 2b: on-ice goalies
    for season in SEASONS:
        for sit in SITS:
            for rate in ["n", "y"]:
                jobs.append(("playerteams.php",
                             playerteams_params(season, sit, "g", rate,
                                                pos="G"),
                             "playerteams/g/%s/%s/%s" % (sit, rate, season),
                             "playerteams_g_%s_%s_%s.csv" % (sit, rate, season)))
    # Priority 3: individual skaters, counts + rates
    for season in SEASONS:
        for sit in SITS:
            for rate in ["n", "y"]:
                jobs.append(("playerteams.php",
                             playerteams_params(season, sit, "std", rate),
                             "playerteams/std/%s/%s/%s" % (sit, rate, season),
                             "playerteams_std_%s_%s_%s.csv" % (sit, rate, season)))
    # Bios (identity join support), one per season
    for season in SEASONS:
        jobs.append(("playerteams.php",
                     playerteams_params(season, "all", "bio", "n"),
                     "playerteams/bio/all/n/%s" % season,
                     "playerteams_bio_%s.csv" % season))
    # Priority 4: team tables
    for season in SEASONS:
        for sit in SITS:
            for rate in ["n", "y"]:
                jobs.append(("teamtable.php",
                             teamtable_params(season, sit, rate),
                             "teamtable/%s/%s/%s" % (sit, rate, season),
                             "teamtable_%s_%s_%s.csv" % (sit, rate, season)))
    print("planned pages this run: %d (already done: %d)" %
          (len(jobs), len(state["done"])))
    for endpoint, params, pk, fname in jobs:
        bank(state, key, endpoint, params, pk, fname)
    print("run complete. ledger:", state["ledger"])


def status():
    state = load_state()
    print("pages fetched:", state["ledger"]["pages"],
          "| tokens:", state["ledger"]["tokens"],
          "| banked:", len(state["done"]),
          "| errors:", len(state["errors"]))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "discover":
        discover()
    elif cmd == "run":
        run()
    else:
        status()
