"""Full historic NBC Sports prose pull driver (Luc-authorized 2026-11-11 redirect).
v2 (2026-11-12): resolution generalized after the first run exposed NBC's two
player-id forms and per-query search gaps.

Phase 1a: search resolution via the module resolver, checkpointed to
nbc_resolution.jsonl (only non-null resolutions count as done; nulls retry).
Phase 1b: sitemap harvest for the still-unresolved: walk the site's published
sitemap index newest-first, extract player links (both id forms), checkpointed
to nbc_sitemap_harvest.json after every file; stops when every pending name has
a candidate or files run out. Multi-id candidates are disambiguated by probing
each candidate's /news page 1 (the live feed wins). A final search retry sweeps
any remainder. Any exception in phase 1 aborts before archive requests.
Phase 2: per player, fetch + bank through the module with the SHARED corpus
ledger (streaming three-level dedupe), delay 2.6s + jitter 0.5, banking to
NBA/news/nbcsports_archive/. Ledger checkpointed after every player; progress
to nbc_pull_progress.jsonl. Failure policy: HTTP 403/429 aborts IMMEDIATELY;
5 consecutive player failures abort as systematic; other failures recorded.
"""
import csv
import json
import os
import re
import sys
import time
import traceback
from datetime import date, timedelta

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-nbc")

import requests

from nba.data import nbcsports_archive as nb

EV = "/home/hatch/workspace/beezy/nbcsports-evidence"
RW_EV = "/home/hatch/workspace/beezy/rotowire-fix-evidence"
PACE_S = 2.6

assert os.environ.get("NBCSPORTS_PULL_ENABLED") == "1", "env gate not set"
assert os.environ.get("GCS_BUCKET") == "concrete-crow-445205-m4-mlb-data", "bucket env wrong"

cases = json.load(open(f"{RW_EV}/cases_gap.json"))
for c in cases:
    c["window_start"] = (date.fromisoformat(c["return_date"]) - timedelta(days=10)).isoformat()
players_sorted = sorted({c["player"] for c in cases})
print(f"cases={len(cases)} players={len(players_sorted)}", flush=True)

res_path = f"{EV}/nbc_resolution.jsonl"
resolved_map = {}
if os.path.exists(res_path):
    for line in open(res_path):
        rec = json.loads(line)
        if rec.get("resolved"):
            resolved_map[rec["player"]] = rec["resolved"]
print(f"phase 1: {len(resolved_map)} already resolved from checkpoint", flush=True)

session = requests.Session()


def abort_phase1(name, via):
    with open(f"{EV}/nbc_resolution_abort.json", "w") as fh:
        json.dump({"player": name, "via": via, "traceback": traceback.format_exc()}, fh, indent=1)
    print(f"RESOLUTION ABORT at {name} via {via}", flush=True)
    sys.exit(3)


def record_resolution(name, ref, via, extra=None):
    rec = {"player": name,
           "resolved": None if ref is None else {"nbc_id": ref.nbc_id, "slug": ref.slug},
           "via": via}
    if extra:
        rec.update(extra)
    with open(res_path, "a") as fh:
        fh.write(json.dumps(rec) + "\n")
    if ref is not None:
        resolved_map[name] = rec["resolved"]


# ---------------- phase 1a: search for names with no resolution yet ----------------
pending = [n for n in players_sorted if n not in resolved_map]
print(f"phase 1a: search pass over {len(pending)} pending names", flush=True)
for i, name in enumerate(pending):
    if i:
        time.sleep(PACE_S)
    try:
        ref = nb.resolve_player(session, name)
    except Exception:
        abort_phase1(name, "search")
    record_resolution(name, ref, "search")
    if (i + 1) % 50 == 0:
        print(f"search pass {i + 1}/{len(pending)}", flush=True)
pending = [n for n in players_sorted if n not in resolved_map]
print(f"phase 1a done: pending={len(pending)}", flush=True)

# ---------------- phase 1b: sitemap harvest ----------------
if pending:
    harv_path = f"{EV}/nbc_sitemap_harvest.json"
    harvest = {"files_done": [], "candidates": {}}
    if os.path.exists(harv_path):
        harvest = json.load(open(harv_path))
    want_keys = {n: nb._slug_match_key(nb.slugify(n)) for n in pending}
    try:
        idx = session.get("https://www.nbcsports.com/sitemap.xml", headers=nb.HEADERS, timeout=30)
        if idx.status_code != 200:
            raise RuntimeError(f"sitemap index HTTP {idx.status_code}")
        locs = re.findall(r"<loc>(https://www\.nbcsports\.com/sitemap-[^<]+)</loc>", idx.text)
    except Exception:
        abort_phase1("<sitemap-index>", "sitemap")
    ordered = sorted(locs, reverse=True)  # sitemap-latest first, then YYYYMM desc
    print(f"phase 1b: {len(ordered)} sitemap files, {len(harvest['files_done'])} already harvested",
          flush=True)
    for fi, url in enumerate(ordered):
        missing = [n for n in pending if want_keys[n] not in harvest["candidates"]]
        if not missing:
            break
        if url in harvest["files_done"]:
            continue
        time.sleep(PACE_S)
        try:
            r = session.get(url, headers=nb.HEADERS, timeout=60)
            if r.status_code != 200:
                raise RuntimeError(f"sitemap file HTTP {r.status_code}: {url}")
        except Exception:
            abort_phase1(url, "sitemap")
        for slug, seg in nb.extract_player_links(r.text):
            key = nb._slug_match_key(slug)
            if key in set(want_keys.values()):
                harvest["candidates"].setdefault(key, [])
                pair = [slug, seg]
                if pair not in harvest["candidates"][key]:
                    harvest["candidates"][key].append(pair)
        harvest["files_done"].append(url)
        with open(harv_path, "w") as fh:
            json.dump(harvest, fh)
        if (fi + 1) % 20 == 0:
            found = sum(1 for n in pending if want_keys[n] in harvest["candidates"])
            print(f"harvest: {len(harvest['files_done'])} files, candidates for {found}/{len(pending)}",
                  flush=True)
    # resolve from candidates; probe when a name maps to multiple distinct ids
    for name in list(pending):
        cands = harvest["candidates"].get(want_keys[name], [])
        ids = sorted({seg for _, seg in cands})
        if len(ids) == 1:
            slug = next(s for s, seg in cands if seg == ids[0])
            record_resolution(name, nb.PlayerRef(name, ids[0], slug), "sitemap")
        elif len(ids) > 1:
            best = None
            for seg in ids:
                slug = next(s for s, sg in cands if sg == seg)
                ref = nb.PlayerRef(name, seg, slug)
                time.sleep(PACE_S)
                try:
                    resp = session.get(ref.page_url, headers=nb.HEADERS, timeout=30)
                    if resp.status_code != 200:
                        raise RuntimeError(f"probe HTTP {resp.status_code}")
                    items = nb.parse_items_html(resp.text, ref, "2026-11-12T00:00:00+00:00")
                    newest = max((r.published_ts for r in items), default=0)
                    subj = sum(1 for r in items if r.is_subject)
                except Exception:
                    newest, subj = 0, -1
                score = (subj >= 0, newest, subj)
                if best is None or score > best[0]:
                    best = (score, ref)
            if best is not None and best[0][0]:
                record_resolution(name, best[1], "sitemap-probe",
                                  {"candidates": ids})
            else:
                record_resolution(name, None, "sitemap-ambiguous",
                                  {"candidates": ids})
    pending = [n for n in players_sorted if n not in resolved_map]
    print(f"phase 1b done: pending={len(pending)}", flush=True)

# ---------------- phase 1c: final search retry ----------------
for i, name in enumerate(list(pending)):
    if i:
        time.sleep(PACE_S)
    try:
        ref = nb.resolve_player(session, name)
    except Exception:
        abort_phase1(name, "search-retry")
    record_resolution(name, ref, "search-retry")
pending = [n for n in players_sorted if n not in resolved_map]
print(f"phase 1 done: resolved={len(resolved_map)} unresolved={len(pending)}", flush=True)
print("unresolved:", pending, flush=True)

refs = {name: nb.PlayerRef(player=name, nbc_id=v["nbc_id"], slug=v["slug"])
        for name, v in resolved_map.items()}
with open(f"{EV}/nbc_player_map.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["player", "nbc_id", "slug"])
    for name in sorted(refs):
        w.writerow([name, refs[name].nbc_id, refs[name].slug])

# ---------------- phase 2: pull ----------------
by_player = {}
for c in cases:
    by_player.setdefault(c["player"], []).append(c)
cutoffs = nb.oldest_cutoff_by_player(cases)

ledger_path = f"{EV}/ledger_checkpoint.json"
ledger = nb.CorpusLedger()
if os.path.exists(ledger_path):
    ledger = nb.CorpusLedger.from_jsonable(json.load(open(ledger_path)))
    print(f"ledger loaded: {len(ledger.seen)} corpus items, "
          f"L1={ledger.level1_stops} L2={ledger.level2_dupes} L3={ledger.level3_mentions}",
          flush=True)

prog_path = f"{EV}/nbc_pull_progress.jsonl"
banked_done = set()
if os.path.exists(prog_path):
    for line in open(prog_path):
        rec = json.loads(line)
        if rec.get("status") == "banked":
            banked_done.add(rec["player"])
print(f"phase 2: {len(banked_done)} already banked", flush=True)

session = requests.Session()
total_requests = 0
consecutive_failures = 0
for i, name in enumerate(sorted(refs)):
    if name in banked_done:
        continue
    ref = refs[name]
    try:
        for attempt in (1, 2):
            try:
                pull = nb.fetch_player_archive(session, ref, oldest_date=cutoffs[name],
                                               delay=PACE_S, jitter=0.5, ledger=ledger,
                                               timeout=60.0)
                banked = nb.bank_player_pull(ref, pull, store=nb.storage)
                break
            except Exception as exc2:
                transient = ("Timeout" in type(exc2).__name__
                             or "ConnectionError" in type(exc2).__name__)
                if attempt == 1 and transient:
                    print(f"RETRY {name}: {type(exc2).__name__} (transient)", flush=True)
                    time.sleep(15)
                    continue
                raise
        rec = {"player": name, "status": "banked", **banked}
        consecutive_failures = 0
    except Exception as exc:
        err = f"{type(exc).__name__}: {exc}"
        with open(prog_path, "a") as fh:
            fh.write(json.dumps({"player": name, "status": "failed", "error": err}) + "\n")
        print(f"FAILED {name}: {err}", flush=True)
        if "HTTP 403" in err or "HTTP 429" in err:
            print("ABORT: block signal (403/429) -- posture rule", flush=True)
            sys.exit(6)
        consecutive_failures += 1
        if consecutive_failures >= 5:
            print("ABORT: 5 consecutive player failures -- systematic", flush=True)
            sys.exit(7)
        continue
    with open(prog_path, "a") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")
    with open(ledger_path, "w") as fh:
        json.dump(ledger.to_jsonable(), fh)
    total_requests += rec.get("requests", 0)
    if (i + 1) % 25 == 0:
        print(f"pulled {i + 1}/{len(refs)} requests_so_far={total_requests} "
              f"corpus={len(ledger.seen)}", flush=True)

print(f"PULL COMPLETE players={len(refs)} requests_this_process={total_requests} "
      f"corpus_items={len(ledger.seen)} L1={ledger.level1_stops} "
      f"L2={ledger.level2_dupes} L3={ledger.level3_mentions}", flush=True)
