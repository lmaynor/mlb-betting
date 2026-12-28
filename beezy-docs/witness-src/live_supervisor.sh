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
#     oversized tape to <path>.<UTC stamp>.jsonl, gzip it in the
#     background, relaunch. The follower resumes from its board
#     cache pair (board + cache pos), exactly like a Python witness
#     restart, so a roll re-emits at most the cache window (<=900 s)
#     of already-emitted lines; consumers fold the tape by line id
#     and the window is a duplicate, not a gap. Rolls wait for a
#     fresh cache (<=300 s old) to keep that window small.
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
HARD_ROLL_BYTES=4294967296    # 4 GiB disk-protection ceiling during catch-up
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
    local path="$1" stamp rolled
    stamp="$(date -u +%Y%m%dT%H%M%SZ)"
    rolled="${path}.${stamp}.jsonl"
    mv "$path" "$rolled"
    : > "$path"
    chmod 660 "$path" 2>/dev/null || true
    nohup gzip "$rolled" >> "$LIVE/roll.log" 2>&1 &
    log "ROLL $path -> $rolled (gzip in background)"
}

maybe_roll() {
    local path size cache_age now
    now="$(date +%s)"
    cache_age=999999
    if [[ -f "$LIVE/bestbook_state_cache.json" ]]; then
        cache_age=$(( now - $(stat -c %Y "$LIVE/bestbook_state_cache.json") ))
    fi
    # A roll restarts the follower, and the follower persists its
    # position only when a poll completes and via the board cache.
    # While it is still catching up (pos not yet on the LIVE
    # segment) a restart would throw away the in-flight poll's
    # fold and re-emit from the cache pos, so rolls are suppressed
    # until it is caught up, except past a hard disk ceiling.
    local caught_up=0
    if [[ -f "$LIVE/state.json" ]] && grep -q '"key": "LIVE"' "$LIVE/state.json"; then
        caught_up=1
    fi
    for path in "$OUT_ALL" "$OUT_NBA"; do
        [[ -f "$path" ]] || continue
        size="$(stat -c %s "$path")"
        if (( size >= ROLL_BYTES )); then
            if (( caught_up == 0 && size < HARD_ROLL_BYTES )); then
                log "ROLL_SUPPRESSED_CATCHUP $path size=$size (follower not yet on the LIVE segment)"
                return
            fi
            if (( cache_age > CACHE_FRESH_S )); then
                log "ROLL_DEFERRED $path size=$size cache_age=${cache_age}s (waiting for a fresh cache)"
                return
            fi
            log "ROLL_DUE $path size=$size cache_age=${cache_age}s -- restarting follower to roll"
            stop_follower
            roll_one "$path"
            launch
            return
        fi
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

log "SUPERVISOR_START pid=$$"
launch
while true; do
    sleep 15
    if ! follower_alive; then
        log "FOLLOWER_DOWN -- relaunching"
        launch
        continue
    fi
    # Stale-output check: state.json is rewritten every poll
    # (~2 s), so once the follower is caught up (pos on the LIVE
    # segment), 180 s of silence means it is wedged, not slow.
    # During catch-up a single poll folds the whole backlog and
    # state.json is not rewritten until it completes, so the
    # threshold is 7200 s there; restarting a busy catch-up poll
    # would discard its fold and it would never finish. (First
    # cutover lesson, 2026-12-27: a 1800 s limit killed the first
    # poll at 1801 s, about 92% through the backlog fold.)
    if [[ -f "$LIVE/state.json" ]]; then
        age=$(( $(date +%s) - $(stat -c %Y "$LIVE/state.json") ))
        stale_limit=7200
        if grep -q '"key": "LIVE"' "$LIVE/state.json"; then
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
done
