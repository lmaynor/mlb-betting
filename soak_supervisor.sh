#!/usr/bin/env bash
# OPS-232 live-shadow soak supervisor.
#
# Owns the soak trio (Python reference follower + Rust follower +
# differ) launched by run_live_shadow.sh. The 2026-12-27T07:35:45Z
# soak ran as bare nohup processes and died with its VM instance at
# ~07:43:49Z with nobody to restart it. This supervisor is the fix:
# it runs under the ops-232-soak systemd unit (Restart=always) and a
# 5-minute guard cron restores the unit itself after a VM
# replacement wipes /etc.
#
# Behavior:
#   * Launch a fresh shadow run (new shadow/live-<stamp>/ dir) via
#     run_live_shadow.sh and record it in soak/current_dir.txt.
#   * Every 30 s, check the three member pids are alive and that
#     diff_status.json is fresh (< 180 s old).
#   * If a member died or the differ went stale: stop the run's
#     leftovers, log the event, and relaunch a fresh run.
#   * If diff_status.json reports diverged=true: DO NOT restart.
#     A divergence is evidence; log it loudly and keep monitoring
#     so the run stays inspectable.
# Events are appended to soak/supervisor.log with UTC timestamps.
set -uo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOAK="$PROJ/soak"
mkdir -p "$SOAK"
LOG="$SOAK/supervisor.log"
CURRENT="$SOAK/current_dir.txt"

log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" >> "$LOG"; }

launch() {
    local out dir
    out="$("$PROJ/run_live_shadow.sh" 2>&1)"
    dir="$(printf '%s\n' "$out" | sed -n 's/^shadow dir: //p' | head -1)"
    if [[ -z "$dir" || ! -d "$dir" ]]; then
        log "LAUNCH_FAILED output: $out"
        return 1
    fi
    echo "$dir" > "$CURRENT"
    log "START dir=$dir $(printf '%s\n' "$out" | grep '^launched:' || true)"
    return 0
}

stop_run() {
    local dir="$1"
    [[ -d "$dir" ]] || return 0
    "$PROJ/run_live_shadow.sh" stop "$dir" >> "$LOG" 2>&1 || true
}

member_state() {
    # echoes: ok | dead:<name> | stale | diverged
    local dir="$1" f pid status_ts now age
    for name in py rs diff; do
        f="$dir/$name.pid"
        [[ -f "$f" ]] || { echo "dead:$name-nopid"; return; }
        pid="$(cat "$f")"
        kill -0 "$pid" 2>/dev/null || { echo "dead:$name"; return; }
    done
    [[ -f "$dir/diff_status.json" ]] || { echo "stale:nodiffstatus"; return; }
    if grep -q '"diverged": true' "$dir/diff_status.json"; then
        echo "diverged"; return
    fi
    now="$(date +%s)"
    age=$(( now - $(stat -c %Y "$dir/diff_status.json") ))
    if (( age > 180 )); then echo "stale:${age}s"; return; fi
    echo "ok"
}

log "SUPERVISOR_START pid=$$"
DIVERGED_LOGGED=""
while true; do
    if ! launch; then
        sleep 60
        continue
    fi
    DIR="$(cat "$CURRENT")"
    while true; do
        sleep 30
        STATE="$(member_state "$DIR")"
        case "$STATE" in
            ok)
                ;;
            diverged)
                if [[ "$DIVERGED_LOGGED" != "$DIR" ]]; then
                    log "DIVERGED dir=$DIR -- not restarting; run left in place for inspection"
                    DIVERGED_LOGGED="$DIR"
                fi
                ;;
            dead:*|stale:*)
                log "RUN_DOWN state=$STATE dir=$DIR -- stopping leftovers and relaunching"
                stop_run "$DIR"
                break
                ;;
        esac
    done
done
