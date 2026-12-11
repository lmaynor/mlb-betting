#!/usr/bin/env python3
"""Bank the six official NST test queries (the key's current entitlement).

Finding (Dec 2, 2026): the keyed API answers HTTP 200 only for the exact
official test parameter sets. Any single-parameter deviation returns
HTTP 401 (probed: season, situation, rate, toi filter, home/away split,
on both playerteams and teamtable). This script banks those six pages
verbatim, saving every table on each page plus the raw HTML (asserted
key-free), and runs one extra probe: the rate=r variant of the
playerteams test page, the relative table where QoC/QoT would live if
the keyed API exposes it on player tables.

Key handling matches pull_nst.py: Secret Manager, memory only.
Probe spend before this script: 13 ad-hoc pages (130 tokens) used for
the entitlement diagnosis; recorded in the manifest as a note row.
"""

import io
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pull_nst import get_key, load_state, save_state, append_manifest, \
    BASE, UA, PAGE_COST

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "testset")
RAW = os.path.join(OUT, "raw")
os.makedirs(RAW, exist_ok=True)

state = load_state()
# Record the ad-hoc entitlement probes in the ledger (13 pages, 130 tok).
if not state.get("probes_recorded"):
    state["ledger"]["pages"] += 13
    state["ledger"]["tokens"] += 13 * PAGE_COST
    state["probes_recorded"] = True
    append_manifest({
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "page_key": "NOTE/ad-hoc-entitlement-probes",
        "endpoint": "-", "rows": 13, "cols": 0,
        "tokens_total": state["ledger"]["tokens"],
        "status": "13 probe pages (130 tokens): auth variants + "
                  "single-parameter deviation tests, all logged in "
                  "NST-REPORT.md"})
    save_state(state)

key = get_key()


def fetch(endpoint, params):
    wait = 20.0 - (time.time() - state.get("last_request_ts", 0.0))
    if wait > 0:
        time.sleep(wait)
    state["last_request_ts"] = time.time()
    resp = requests.get(BASE + "/" + endpoint, params=dict(params, key=key),
                        headers={"User-Agent": UA}, timeout=120)
    state["ledger"]["pages"] += 1
    state["ledger"]["tokens"] += PAGE_COST
    save_state(state)
    return resp


def bank_page(name, endpoint, params):
    resp = fetch(endpoint, params)
    print("%-42s HTTP %d, %d bytes" % (name, resp.status_code, len(resp.text)))
    if resp.status_code != 200:
        append_manifest({
            "ts_utc": datetime.now(timezone.utc).isoformat(),
            "page_key": "testset/" + name, "endpoint": endpoint,
            "rows": 0, "cols": 0, "tokens_total": state["ledger"]["tokens"],
            "status": "HTTP %d" % resp.status_code})
        return None
    assert key not in resp.text, "key leaked into page body"
    with open(os.path.join(RAW, name + ".html"), "w") as f:
        f.write(resp.text)
    tables = pd.read_html(io.StringIO(resp.text), header=0, na_values=["-"])
    inv = []
    for i, t in enumerate(tables):
        fn = "%s_t%d.csv" % (name, i) if len(tables) > 1 else name + ".csv"
        t.to_csv(os.path.join(OUT, fn), index=False)
        inv.append({"file": fn, "rows": int(len(t)),
                    "cols": [str(c) for c in t.columns]})
    append_manifest({
        "ts_utc": datetime.now(timezone.utc).isoformat(),
        "page_key": "testset/" + name, "endpoint": endpoint,
        "rows": sum(x["rows"] for x in inv), "cols": len(inv),
        "tokens_total": state["ledger"]["tokens"],
        "status": "ok, %d tables" % len(inv)})
    state["done"]["testset/" + name] = {
        "tables": inv, "ts": datetime.now(timezone.utc).isoformat()}
    save_state(state)
    print("  tables:", [(x["file"], x["rows"], len(x["cols"])) for x in inv])
    print("  QoC in html:", "QoC" in resp.text, "| QoT in html:",
          "QoT" in resp.text)
    return inv


# Extra probe: rate=r variant of the exact playerteams test page.
probe_params = {
    "fromseason": 20082009, "thruseason": 20082009, "stype": 2,
    "sit": "3v3", "score": "all", "stdoi": "oi", "rate": "r",
    "team": "ALL", "pos": "S", "loc": "B", "toi": 0, "gpfilt": "none",
    "fd": "", "td": "", "tgp": 410, "lines": "single", "draftteam": "ALL"}
resp = fetch("playerteams.php", probe_params)
print("rate=r probe on test params -> HTTP", resp.status_code)
append_manifest({
    "ts_utc": datetime.now(timezone.utc).isoformat(),
    "page_key": "probe/playerteams_oi_3v3_r_20082009",
    "endpoint": "playerteams.php", "rows": 0, "cols": 0,
    "tokens_total": state["ledger"]["tokens"],
    "status": "HTTP %d" % resp.status_code})
if resp.status_code == 200:
    assert key not in resp.text
    with open(os.path.join(RAW, "playerteams_oi_3v3_r_20082009.html"),
              "w") as f:
        f.write(resp.text)
    t = pd.read_html(io.StringIO(resp.text), header=0, na_values=["-"])[0]
    t.to_csv(os.path.join(OUT, "playerteams_oi_3v3_r_20082009.csv"),
             index=False)
    print("  rate=r banked:", t.shape)

PAGES = [
    ("playerteams_oi_3v3_y_20082009", "playerteams.php", {
        "fromseason": 20082009, "thruseason": 20082009, "stype": 2,
        "sit": "3v3", "score": "all", "stdoi": "oi", "rate": "y",
        "team": "ALL", "pos": "S", "loc": "B", "toi": 0,
        "gpfilt": "none", "fd": "", "td": "", "tgp": 410,
        "lines": "single", "draftteam": "ALL"}),
    ("teamtable_5v4_n_20122013", "teamtable.php", {
        "fromseason": 20122013, "thruseason": 20122013, "stype": 2,
        "sit": "5v4", "score": "all", "rate": "n", "team": "all",
        "loc": "B", "gpf": 410, "fd": "", "td": ""}),
    ("playerreport_8460492_4v5_oi_vp", "playerreport.php", {
        "fromseason": 20102011, "thruseason": 20102011, "stype": 2,
        "sit": "4v5", "stdoi": "oi", "rate": "n", "v": "p",
        "playerid": 8460492}),
    ("playerreport_8466339_ev_oi_vt", "playerreport.php", {
        "fromseason": 20112012, "thruseason": 20112012, "stype": 2,
        "sit": "ev", "stdoi": "oi", "rate": "n", "v": "t",
        "playerid": 8466339}),
    ("games_20122013_po_tor", "games.php", {
        "fromseason": 20122013, "thruseason": 20122013, "stype": 3,
        "sit": "5v5", "loc": "B", "team": "TOR", "team2": "All",
        "rate": "n"}),
    ("game_20172018_21138", "game.php", {
        "season": 20172018, "game": 21138}),
]

for name, endpoint, params in PAGES:
    bank_page(name, endpoint, params)

print("ledger:", state["ledger"])
