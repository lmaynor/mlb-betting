#!/usr/bin/env bash
# OPS-232 LIVE Rust BestBook witness supervisor.
#
# Owns the production Rust witness follower (bestbook-witness-rs
# follow) that writes the production BestBook tapes as of the
# 2026-12-27 cutover (Luc's decision, 13:58 CT). Runs under the
# ops-232-witness systemd unit (Restart=always); the
# ops-232-witness-guard cron runs live_service_guard.py --ensure
# every 5 minutes to restore the unit itself after a VM replacement
# wipes /etc. Pattern mirrors soak_supervisor.sh / the RFQ runners.
#
# The follower's --shadow-dir is $PROJ/live; its two tape files there
# are symlinks to the production tape paths, so consumers read the
# Rust follower's output at the usual locations:
#   live/bestbook_books.jsonl     -> live-odds-measurement/bestbook_books.jsonl
#   live/bestbook_books_nba.jsonl -> live-sniper-signals/nba/bestbook_books.jsonl
#
# Duties beyond keeping the follower alive (all inherited from the
# Python witness process this replaces):
#   * State shim: every loop, translate the follower's state.json
#     into the Python-format bestbook_witness_state.json the desk
#     and the OPS-62 witness coverage guard read (live/write_state_shim.py).
#   * Board-cache mirror: when the follower saves a fresh board
#     cache in live/, mirror it over bestbook-eval's cache (atomic
#     tmp + rename) so the Python fallback and bbq readers always
#     have a fresh, byte-compatible cache to load.
#   * Tape rolling: the Rust follower never rolls its outputs; the
#     Python witness rolled each tape at 512 MB in-process. Here a
#     roll is a follower restart: stop the follower, rename the
#     oversized tape to <path>.<UTC stamp>.jsonl, relaunch. The
#     follower resumes from its board cache pair (board + cache
#     pos), exactly like a Python witness restart, so a roll
#     re-emits at most the cache window (<=900 s) of already-emitted
#     lines; consumers fold the tape by line id and the window is
#     a duplicate, not a gap. Below the hard ceiling, rolls wait
#     for a fresh cache (<=300 s old) to keep that window small,
#     and are suppressed while the follower is catching up.
#   * Compression (changed 2026-12-27, Luc-adopted fix for the
#     roll-compression failure): compression no longer happens as
#     a `nohup gzip &` child of this unit (KillMode=control-group
#     killed it on every unit restart, its failures were silent,
#     and rotated files piled up uncompressed to tens of GB).
#     Instead, tape_compress_sweep.py does all compression: it is
#     launched per-roll and periodically (~5 min) via systemd-run
#     transient units OUTSIDE this unit's control group, compresses
#     each rotated .jsonl, verifies the copy byte-for-byte
#     (sha256), and only then deletes the .jsonl. Results land in
#     this log as SWEEP_OK / GZIP_FAIL / SWEEP_FAIL lines.
#   * Hard roll ceiling (adopted 2026-12-27): at 2 GiB a tape
#     rolls on size alone, regardless of cache freshness or
#     catch-up state. The old gates had no working ceiling: the
#     live tape reached 10 GB under repeated ROLL_DEFERRED
#     (cache_age ~2,500 s) and 66 GB before that.
#   * Caught-up signal (adopted 2026-12-27): catch-up is computed
#     from pos.json as the segment distance live_seg minus the
#     position key's segment. The follower's state.json key reads
#     "LIVE" immediately after every restart (write_state runs
#     before the first poll folds anything), so the old grep on
#     that string treated a far-behind follower as caught up and
#     livelocked it at the 180 s stale limit. state.json's key is
#     no longer used for either the roll gate or the stale limit.
#   * Mapping builds: the Python witness rebuilt
#     bestbook_mapping.json when it aged past 3 h (hourly check,
#     background thread). Here: if the mapping is older than 3 h
#     and no build is running, launch `bbq build-mapping` in the
#     background (it pulls the API key from Secret Manager itself).
#     The follower reloads the mapping file hourly on its own.
#
# Events are appended to live/supervisor.log with UTC timestamps.
set -uo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVAL="$HOME/workspace/beezy/bestbook-eval"
LIVE="$PROJ/live"
BIN="$PROJ/target/release/bestbook-witness-rs"
OUT_ALL="$HOME/workspace/beezy/live-odds-measurement/bestbook_books.jsonl"
OUT_NBA="$HOME/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl"
ROLL_BYTES=536870912          # 512 MiB, the Python witness's ROLL_BYTES
HARD_ROLL_BYTES=2147483648    # 2 GiB hard ceiling (adopted 2026-12-27): roll on size alone
MAP_MAX_AGE_S=10800           # 3 h, the Python witness's MAPPING_MAX_AGE_S
CACHE_FRESH_S=300             # roll only when the cache is this fresh
LOG="$LIVE/supervisor.log"
PIDF="$LIVE/follower.pid"
mkdir -p "$LIVE"

# The mapping build's bbq wrapper fetches the API key with gcloud,
# which must go through the VM egress proxy. systemd starts this
# supervisor with a minimal environment, so default the proxy vars
# (host only, no credentials; verified working 2026-12-27) whenever
# they are unset. When the supervisor is started from a shell that
# already carries them, they pass through untouched.
export http_proxy="${http_proxy:-http://hatch-egress-proxy:3128}"
export https_proxy="${https_proxy:-http://hatch-egress-proxy:3128}"
export HTTP_PROXY="${HTTP_PROXY:-http://hatch-egress-proxy:3128}"
export HTTPS_PROXY="${HTTPS_PROXY:-http://hatch-egress-proxy:3128}"

log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" >> "$LOG"; }

seg_lag() {
    # The follower's segment lag, computed from its persisted
    # position (live/pos.json): live_seg number minus the position
    # key's segment number. 0 = on the live segment. -1 = unknown
    # (unreadable/unparseable), treated as NOT caught up everywhere.
    # Replaces the old grep for '"key": "LIVE"' in state.json,
    # which reads LIVE from the moment of a restart (diagnosis
    # 2026-12-27, addendum 1).
    python3 - "$LIVE/pos.json" 2>/dev/null <<'PYEOF'
import json, re, sys
try:
    with open(sys.argv[1]) as fh:
        pos = json.load(fh)
    def seg(v):
        m = re.search(r"seg(\d+)", str(v))
        return int(m.group(1)) if m else None
    key = pos.get("key")
    if key in ("LIVE", "LIVE2"):
        print(0)
    else:
        k, l = seg(key), seg(pos.get("live_seg"))
        print(max(0, l - k) if (k is not None and l is not None) else -1)
except Exception:
    print(-1)
PYEOF
}

follower_alive() {
    local pid
    [[ -f "$PIDF" ]] || return 1
    pid="$(cat "$PIDF")"
    [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null
}

stop_follower() {
    local pid i
    [[ -f "$PIDF" ]] || return 0
    pid="$(cat "$PIDF")"
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
        kill "$pid" 2>/dev/null || true
        for i in $(seq 1 30); do
            kill -0 "$pid" 2>/dev/null || break
            sleep 1
        done
        kill -9 "$pid" 2>/dev/null || true
    fi
    rm -f "$PIDF"
}

launch() {
    # Adoption: if the pid in the pidfile is alive and really is
    # the LIVE follower (checked via its /proc cmdline, never a
    # pkill pattern, which can match unrelated processes whose
    # command lines merely mention the pattern), keep it instead
    # of launching a second writer on the production tapes. This
    # covers a supervisor restart under systemd, whose cgroup
    # cleanup normally kills the follower anyway.
    if follower_alive; then
        local pid cmd
        pid="$(cat "$PIDF")"
        cmd="$(tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null || true)"
        case "$cmd" in
            *bestbook-witness-rs*"--shadow-dir $LIVE"*)
                log "ADOPT follower pid=$pid (already running)"
                return 0
                ;;
        esac
    fi
    date -u +%Y-%m-%dT%H:%M:%S+00:00 > "$LIVE/started_utc.txt"
    nohup "$BIN" follow \
        --stream-dir "$EVAL" \
        --shadow-dir "$LIVE" \
        --mapping "$EVAL/bestbook_mapping.json" \
        >> "$LIVE/follower.log" 2>&1 &
    echo $! > "$PIDF"
    log "START follower pid=$!"
}

roll_one() {
    # $1 = production tape path. Caller has already stopped the
    # follower. Mirrors the Python witness's maybe_roll naming.
    # Compression is handed to the sweep as a systemd-run transient
    # unit so it survives this unit's restarts (the old nohup gzip
    # child did not) and reports its result to supervisor.log.
    local path="$1" stamp rolled unit
    stamp="$(date -u +%Y%m%dT%H%M%SZ)"
    rolled="${path}.${stamp}.jsonl"
    mv "$path" "$rolled"
    : > "$path"
    chmod 660 "$path" 2>/dev/null || true
    unit="ops232-gzip-${stamp}"
    if systemd-run --collect --unit="$unit" \
            /usr/bin/python3 "$PROJ/tape_compress_sweep.py" --one "$rolled" \
            >> "$LIVE/roll.log" 2>&1; then
        log "ROLL $path -> $rolled (compression unit $unit)"
    else
        log "GZIP_ALERT systemd-run launch failed for $rolled -- the periodic sweep will retry it"
        log "ROLL $path -> $rolled (compression deferred to sweep)"
    fi
}

maybe_roll() {
    local path size cache_age now lag
    now="$(date +%s)"
    cache_age=999999
    if [[ -f "$LIVE/bestbook_state_cache.json" ]]; then
        cache_age=$(( now - $(stat -c %Y "$LIVE/bestbook_state_cache.json") ))
    fi
    # Catch-up is the segment distance from pos.json (see seg_lag).
    # lag -1 (unknown) counts as not caught up.
    lag="$(seg_lag)"
    for path in "$OUT_ALL" "$OUT_NBA"; do
        [[ -f "$path" ]] || continue
        size="$(stat -c %s "$path")"
        (( size >= ROLL_BYTES )) || continue
        # Hard ceiling first: at 2 GiB the tape rolls on size
        # alone. Neither the catch-up state nor the cache age may
        # defer it (adopted 2026-12-27; the deferred roll is how
        # the live tape reached 10 GB and, earlier, 66 GB).
        if (( size >= HARD_ROLL_BYTES )); then
            log "ROLL_DUE_HARDCEILING $path size=$size seg_lag=$lag cache_age=${cache_age}s -- restarting follower to roll"
            stop_follower
            roll_one "$path"
            launch
            return
        fi
        # Below the ceiling, a roll restarts the follower, and the
        # follower persists its position only when a poll completes
        # and via the board cache. While it is still catching up a
        # restart would throw away the in-flight poll's fold and
        # re-emit from the cache pos, so rolls are suppressed until
        # it is caught up.
        if (( lag != 0 )); then
            log "ROLL_SUPPRESSED_CATCHUP $path size=$size seg_lag=$lag (follower not yet on the LIVE segment)"
            continue
        fi
        if (( cache_age > CACHE_FRESH_S )); then
            log "ROLL_DEFERRED $path size=$size cache_age=${cache_age}s (waiting for a fresh cache)"
            continue
        fi
        log "ROLL_DUE $path size=$size cache_age=${cache_age}s -- restarting follower to roll"
        stop_follower
        roll_one "$path"
        launch
        return
    done
}

mirror_cache() {
    local src="$LIVE/bestbook_state_cache.json"
    local dst="$EVAL/bestbook_state_cache.json"
    [[ -f "$src" ]] || return 0
    if [[ ! -f "$dst" ]] || [[ "$src" -nt "$dst" ]]; then
        cp "$src" "$EVAL/.bestbook_state_cache.json.tmp.$$" 2>/dev/null \
            && mv "$EVAL/.bestbook_state_cache.json.tmp.$$" "$dst" \
            && log "CACHE_MIRRORED bytes=$(stat -c %s "$dst")"
    fi
}

LAST_MAP_ATTEMPT=0
maybe_mapping_build() {
    local now age
    now="$(date +%s)"
    [[ -f "$EVAL/bestbook_mapping.json" ]] || return 0
    age=$(( now - $(stat -c %Y "$EVAL/bestbook_mapping.json") ))
    (( age > MAP_MAX_AGE_S )) || return 0
    (( now - LAST_MAP_ATTEMPT >= 3600 )) || return 0
    if pgrep -f '[b]estbook_query.py build-mapping' >/dev/null 2>&1; then
        return 0
    fi
    LAST_MAP_ATTEMPT=$now
    log "MAPPING_BUILD mapping_age=${age}s -- launching bbq build-mapping in background"
    nohup "$EVAL/bbq" build-mapping >> "$LIVE/mapping_build.log" 2>&1 &
}

maybe_sweep() {
    # Periodic compression sweep (adopted 2026-12-27), independent
    # of the roll: catches any rotated .jsonl the per-roll launch
    # missed. Runs as a systemd-run transient unit outside this
    # unit's control group; the sweep itself flock-serializes, so
    # an overlap is a logged no-op.
    if systemctl is-active --quiet ops232-tape-sweep.service 2>/dev/null; then
        return 0
    fi
    systemd-run --collect --unit=ops232-tape-sweep \
        /usr/bin/python3 "$PROJ/tape_compress_sweep.py" \
        >> "$LIVE/roll.log" 2>&1 \
        || log "SWEEP_ALERT periodic sweep launch failed"
}

tape_status() {
    local now cache_age
    now="$(date +%s)"
    cache_age=999999
    if [[ -f "$LIVE/bestbook_state_cache.json" ]]; then
        cache_age=$(( now - $(stat -c %Y "$LIVE/bestbook_state_cache.json") ))
    fi
    log "TAPE_STATUS odds_bytes=$(stat -c %s "$OUT_ALL" 2>/dev/null || echo -1) nba_bytes=$(stat -c %s "$OUT_NBA" 2>/dev/null || echo -1) seg_lag=$(seg_lag) cache_age=${cache_age}s"
}

log "SUPERVISOR_START pid=$$"
launch
LOOP_N=0
while true; do
    sleep 15
    LOOP_N=$(( LOOP_N + 1 ))
    if ! follower_alive; then
        log "FOLLOWER_DOWN -- relaunching"
        launch
        continue
    fi
    # Stale-output check: state.json is rewritten every poll
    # (~2 s), so once the follower is caught up (segment lag 0 in
    # pos.json), 180 s of silence means it is wedged, not slow.
    # During catch-up a single poll folds the whole backlog and
    # state.json is not rewritten until it completes, so the
    # threshold is 7200 s there; restarting a busy catch-up poll
    # would discard its fold and it would never finish. The
    # caught-up test is the pos.json segment distance, NOT the
    # state.json key: that key reads "LIVE" from the moment of a
    # restart, which livelocked the first cutover night (the
    # 180 s limit killed the follower every ~180 s while it was
    # ~190 segments behind).
    if [[ -f "$LIVE/state.json" ]]; then
        age=$(( $(date +%s) - $(stat -c %Y "$LIVE/state.json") ))
        stale_limit=7200
        if (( $(seg_lag) == 0 )); then
            stale_limit=180
        fi
        if (( age > stale_limit )); then
            log "FOLLOWER_STALE state_age=${age}s limit=${stale_limit}s -- restarting follower"
            stop_follower
            launch
            continue
        fi
    fi
    python3 "$LIVE/write_state_shim.py" >> "$LIVE/shim.log" 2>&1 || true
    mirror_cache
    maybe_roll
    maybe_mapping_build
    if (( LOOP_N % 20 == 0 )); then
        maybe_sweep
    fi
    if (( LOOP_N % 40 == 0 )); then
        tape_status
    fi
done
