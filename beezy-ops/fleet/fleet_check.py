#!/usr/bin/env python3
"""Beezy fleet watchdog check.

Reads fleet/registry.json. For each process not past its hard stop:
  DOWN  = no matching process in /proc
  STALE = process alive but proof (file mtime / TCP connect) older than threshold
          (a live-but-deaf process counts as down)
  OK    = alive and proof fresh
On DOWN/STALE it restarts via the entry's own flock supervisor launch command
and verifies within verify_window_s that the process is alive AND its proof
file advanced (mtime >= restart time) or its TCP proof answers.

Outputs one summary line per process plus ALERT lines. An ALERT is emitted
when a restart verification fails, or a process reaches 2 consecutive failed
checks (then re-alerts every 12th consecutive failure to bound spam).

Every run appends a JSON record to fleet/fleet_log.jsonl, tracks VM boots in
fleet/boots.jsonl (btime from /proc/stat), keeps per-process failure counts in
fleet/fleet_state.json, and, if any restart happened, appends ONE aggregate
line to ~/memory/<date>.md.

Usage: fleet_check.py [--dry-run] [--verify-window N]
"""
import json, os, socket, subprocess, sys, time
from datetime import datetime, timezone

FLEET = os.path.dirname(os.path.abspath(__file__))
REGISTRY = os.path.join(FLEET, "registry.json")
STATE = os.path.join(FLEET, "fleet_state.json")
LOG = os.path.join(FLEET, "fleet_log.jsonl")
BOOTS = os.path.join(FLEET, "boots.jsonl")
VERIFY_WINDOW_S = 120


def now():
    return time.time()


def iso(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def headroom():
    """VM headroom snapshot: load averages and memory/swap from /proc.

    Added Nov 29 (uptime/efficiency lane): every fleet report now carries
    headroom so overload is visible in the log before it kills something.
    """
    h = {}
    try:
        with open("/proc/loadavg") as f:
            parts = f.read().split()
            h["load1"], h["load5"], h["load15"] = (float(parts[0]), float(parts[1]),
                                                   float(parts[2]))
    except Exception:
        pass
    try:
        mem = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, _, rest = line.partition(":")
                if k in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
                    mem[k] = int(rest.split()[0]) // 1024  # kB -> MB
        h["mem_total_mb"] = mem.get("MemTotal")
        h["mem_available_mb"] = mem.get("MemAvailable")
        if mem.get("SwapTotal") is not None and mem.get("SwapFree") is not None:
            h["swap_used_mb"] = mem["SwapTotal"] - mem["SwapFree"]
    except Exception:
        pass
    h["cpu_count"] = os.cpu_count()
    return h


def boot_time():
    with open("/proc/stat") as f:
        for line in f:
            if line.startswith("btime"):
                return int(line.split()[1])
    return None


def track_boot():
    bt = boot_time()
    seen = []
    if os.path.exists(BOOTS):
        with open(BOOTS) as f:
            seen = [json.loads(l)["btime"] for l in f if l.strip()]
    if bt and bt not in seen:
        with open(BOOTS, "a") as f:
            f.write(json.dumps({"btime": bt, "boot_utc": iso(bt),
                                "first_seen_utc": iso(now())}) + "\n")
        seen.append(bt)
    return bt, len(seen)


def procs():
    out = []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode(errors="ignore").strip()
            cwd = os.readlink(f"/proc/{pid}/cwd")
        except Exception:
            continue
        if cmd:
            out.append((cmd, cwd))
    return out


def alive(entry, plist):
    m = entry["match"]
    pat = m["pattern"]
    for cmd, cwd in plist:
        if pat not in cmd:
            continue
        # never match this checker's own command line
        if "fleet_check" in cmd:
            continue
        if m["type"] == "cwd_contains" and cwd != m["cwd"]:
            continue
        return True
    return False


def proof_age(entry):
    """Seconds since proof last advanced, or None if proof is a live TCP answer."""
    p = entry["proof"]
    if p["type"] == "tcp":
        try:
            with socket.create_connection(("127.0.0.1", p["port"]), timeout=3):
                return 0.0
        except Exception:
            return float("inf")
    try:
        return now() - os.path.getmtime(p["path"])
    except OSError:
        return float("inf")


def proof_fresh(entry):
    p = entry["proof"]
    if p["type"] == "tcp":
        return proof_age(entry) == 0.0
    return proof_age(entry) <= p["threshold_s"]


def proof_mtime(entry):
    p = entry["proof"]
    if p["type"] != "file":
        return None
    try:
        return os.path.getmtime(p["path"])
    except OSError:
        return 0


# --- OPS-140: deep proof for the witness ---------------------------------
# The Dec 8, 2026 stall proved state-file freshness is not a health
# proof: the witness was alive, its state file updated every ~10s, and
# this check said OK for ~3.5h while the board held 12,143 of 72,363
# lines and whole markets froze. Two legs, both cheap enough for a
# 5-minute cycle:
#   (1) lines_in_state floor — the board must hold a plausible number
#       of lines once the process has had its grace period to rebuild.
#       Calibrated Dec 8: broken 12,143; healthy 64,085-74,032.
#   (2) tape freshness vs stream flow — if the raw stream carried
#       price updates in the last minute but the normalized tape's
#       newest row is older than the stale threshold, the witness is
#       dropping prices. The upstream-flow gate matters: overnight,
#       with no games anywhere, the tape legitimately stalls while the
#       recorder stays fresh on heartbeats, so the leg is skipped when
#       the stream is quiet. Applied only to bestbook-witness, by name.
WITNESS_LINES_FLOOR = 20000
WITNESS_GRACE_S = 1800
WITNESS_TAPE_STALE_S = 900
WITNESS_TAIL_BYTES = 2 * 1024 * 1024
WITNESS_TAPE_PATH = ("/home/hatch/workspace/beezy/live-odds-measurement/"
                     "bestbook_books.jsonl")
WITNESS_HEALTH_PATH = ("/home/hatch/workspace/beezy/bestbook-eval/"
                       "bestbook_feed_health.log")
DEEP_PROOF_NAMES = {"bestbook-witness"}


def _tail_newest_ts(path, tail_bytes):
    """Newest row timestamp (epoch `t`) in the last tail_bytes of a
    JSONL tape, or None when the tail holds no parseable rows."""
    try:
        size = os.path.getsize(path)
    except OSError:
        return None
    newest = None
    try:
        with open(path, "rb") as f:
            f.seek(max(0, size - tail_bytes))
            f.readline()  # drop a possibly partial first line
            for raw in f:
                try:
                    row = json.loads(raw)
                except Exception:
                    continue
                t = row.get("t")
                if isinstance(t, (int, float)) \
                        and (newest is None or t > newest):
                    newest = t
    except OSError:
        return None
    return newest


def _stream_update_delta(health_path):
    """Price-update records the recorder banked between its last two
    60s stats lines, or None when fewer than two stats lines are in
    the tail (not enough evidence to judge flow)."""
    try:
        with open(health_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 8192))
            tail = f.read().decode(errors="ignore")
    except OSError:
        return None
    stats = []
    for line in tail.splitlines():
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if rec.get("kind") == "stats":
            stats.append(rec)
    if len(stats) < 2:
        return None

    def updates(rec):
        return (rec.get("by_type") or {}).get("update", 0)

    return updates(stats[-1]) - updates(stats[-2])


def deep_proof_ok(entry):
    """(ok, reason) for a deep-proof entry. Only bestbook-witness
    carries one today. Fail-open on missing or old-format evidence;
    fail-closed on positive evidence of a frozen board."""
    state_path = entry["proof"]["path"]
    try:
        with open(state_path) as f:
            s = json.load(f)
    except Exception:
        return False, "witness state file unreadable"
    lines = s.get("lines_in_state")
    started = s.get("started_utc")
    if isinstance(lines, int) and started:
        try:
            age = now() - datetime.fromisoformat(started).timestamp()
        except Exception:
            age = None
        if age is not None and age > WITNESS_GRACE_S \
                and lines < WITNESS_LINES_FLOOR:
            return False, (f"lines_in_state {lines} < floor "
                           f"{WITNESS_LINES_FLOOR} {age / 60:.0f} min "
                           f"after start (thin board: prices for "
                           f"unheld lines drop)")
    delta = _stream_update_delta(WITNESS_HEALTH_PATH)
    if delta is None or delta <= 0:
        return True, "upstream quiet, freshness leg skipped"
    newest = _tail_newest_ts(WITNESS_TAPE_PATH, WITNESS_TAIL_BYTES)
    if newest is None:
        return False, ("tape tail holds no rows while the stream "
                       "carries updates")
    stale = now() - newest
    if stale > WITNESS_TAPE_STALE_S:
        return False, (f"tape newest row {stale:.0f}s old while the "
                       f"stream carried {delta} updates in the last "
                       f"minute")
    return True, ""


def parse_stop(s):
    if not s:
        return None
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=timezone.utc).timestamp()


def main():
    dry = "--dry-run" in sys.argv
    vw = VERIFY_WINDOW_S
    if "--verify-window" in sys.argv:
        vw = int(sys.argv[sys.argv.index("--verify-window") + 1])

    with open(REGISTRY) as f:
        reg = json.load(f)
    state = {}
    if os.path.exists(STATE):
        with open(STATE) as f:
            state = json.load(f)
    bt, boot_count = (None, 0) if dry else track_boot()
    if dry:
        bt = boot_time()
        boot_count = 0
        if os.path.exists(BOOTS):
            with open(BOOTS) as f:
                boot_count = sum(1 for l in f if l.strip())

    plist = procs()
    results, alerts, restarts = [], [], []

    for entry in reg["processes"]:
        name = entry["name"]
        st = state.setdefault(name, {"consecutive_failures": 0})
        stop = parse_stop(entry.get("hard_stop"))
        if stop and now() > stop:
            st["consecutive_failures"] = 0
            results.append({"name": name, "status": "EXPIRED"})
            continue

        is_alive = alive(entry, plist)
        fresh = proof_fresh(entry) if is_alive else False
        deep_reason = None
        if is_alive and fresh and name in DEEP_PROOF_NAMES:
            # OPS-140: a fresh state file is not proof the witness is
            # working (Dec 8 stall). A failed deep proof counts the
            # process as stale, so the existing restart + verify +
            # alert machinery applies unchanged.
            ok, deep_reason = deep_proof_ok(entry)
            if not ok:
                fresh = False
        if is_alive and fresh:
            st["consecutive_failures"] = 0
            results.append({"name": name, "status": "OK",
                            "proof_age_s": round(proof_age(entry), 1)})
            continue

        status = "STALE" if is_alive else "DOWN"
        rec = {"name": name, "status": status,
               "proof_age_s": None if not is_alive else round(proof_age(entry), 1)}
        if deep_reason:
            rec["deep_fail"] = deep_reason
        if dry:
            rec["action"] = "would_restart"
            results.append(rec)
            continue

        # restart via the entry's own flock supervisor
        before = proof_mtime(entry)
        t0 = now()
        subprocess.Popen(entry["launch"], shell=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        restarts.append(name)
        verified = False
        deadline = t0 + vw
        while now() < deadline:
            time.sleep(10)
            plist = procs()
            if not alive(entry, plist):
                continue
            p = entry["proof"]
            if p["type"] == "tcp":
                if proof_fresh(entry):
                    verified = True
                    break
            else:
                mt = proof_mtime(entry)
                if mt and mt >= t0 - 2 and proof_fresh(entry):
                    verified = True
                    break
        rec["restarted"] = True
        rec["verified"] = verified
        if verified:
            st["consecutive_failures"] = 0
        else:
            st["consecutive_failures"] = st.get("consecutive_failures", 0) + 1
            cf = st["consecutive_failures"]
            if cf == 1 or cf == 2 or cf % 12 == 0:
                # cf==1 here means this run's restart verification failed
                alerts.append(name)
        results.append(rec)

    hr = headroom()
    if not dry:
        with open(STATE, "w") as f:
            json.dump(state, f, indent=1)
        with open(LOG, "a") as f:
            f.write(json.dumps({"ts_utc": iso(now()), "boot_utc": iso(bt) if bt else None,
                                "boots_recorded": boot_count,
                                "headroom": hr,
                                "results": results}) + "\n")
        if restarts:
            day = datetime.now().strftime("%Y-%m-%d")
            mem = os.path.expanduser(f"~/memory/{day}.md")
            line = (f"- Fleet watchdog {iso(now())}: restarted "
                    f"{len(restarts)} process(es): {', '.join(restarts)} "
                    f"(verified: {', '.join(r['name'] for r in results if r.get('verified')) or 'none'}).\n")
            with open(mem, "a") as f:
                f.write(line)

    ok = sum(1 for r in results if r["status"] == "OK")
    exp = sum(1 for r in results if r["status"] == "EXPIRED")
    hr_s = ""
    if hr.get("load1") is not None:
        hr_s = (f"; headroom: load1 {hr['load1']:.2f} on {hr.get('cpu_count')} cpu, "
                f"mem avail {hr.get('mem_available_mb')} MB"
                f"{', swap used ' + str(hr.get('swap_used_mb')) + ' MB' if hr.get('swap_used_mb') is not None else ''}")
    print(f"fleet check {iso(now())}: {ok} OK, {exp} expired, "
          f"{len(results) - ok - exp} problem(s); boot {iso(bt) if bt else '?'} "
          f"(boots recorded: {boot_count}){hr_s}")
    for r in results:
        if r["status"] not in ("OK", "EXPIRED"):
            print(f"  {r['name']}: {r['status']}"
                  f"{' restarted, verified=' + str(r['verified']) if r.get('restarted') else ''}"
                  f"{' (dry run)' if r.get('action') else ''}"
                  f"{' deep_fail=' + r['deep_fail'] if r.get('deep_fail') else ''}")
    for name in alerts:
        print(f"ALERT: {name} failed to recover (restart verification failed or repeated failed checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
