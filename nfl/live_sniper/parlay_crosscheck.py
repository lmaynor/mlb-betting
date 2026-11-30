"""ParlayAPI cross-check for the BAL@HOU worked test (MAK-05).

HONEST RESULT, stated up front: the ParlayAPI PBP SSE stream, on the
key's Pro tier, delivered NO per-play update frames during the game --
1,466 frames received over ~6 hours were 1,462 keepalives and 4
connect-time initial_state snapshots (one per supervisor reconnect).
A play-by-play clock arbitration against our ESPN poller was
therefore not achievable tonight, and this module reports only what
the snapshots do establish:

  * at each connect, ParlayAPI's last-event timestamp for BAL@HOU and
    its self-reported event age (~6-17s at receipt on live snapshots),
    the same order of magnitude as our poller's 15s cadence -- a
    somewhat sharper clock, not a different regime;
  * no ParlayAPI snapshot or play text mentions an injury in this
    game, which (with the clustering of ESPN injury_blob_change
    prints around scoring plays) supports reading the tape's BAL@HOU
    injury flags as summary-refresh artifacts, not injury repricings.

ParlayAPI's primary_source is espn_nfl in any case: the event content
was never going to be independent, only the timestamping.
"""
from __future__ import annotations

import json
from datetime import timezone, timedelta

from .gate_a import MEAS_DIR, _load

MATCH_ID = "401873085"  # BAL@HOU
CT = timezone(timedelta(hours=-6))


def _ct(epoch: float) -> str:
    from datetime import datetime
    return datetime.fromtimestamp(epoch, CT).strftime("%H:%M:%S")


def snapshots(meas_dir: str = MEAS_DIR) -> list:
    out = []
    with open(f"{meas_dir}/parlay_pbp.jsonl") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            frame = row.get("frame", "")
            if "initial_state" not in frame or "data:" not in frame:
                continue
            try:
                payload = json.loads(frame.split("data:", 1)[1].strip())
            except Exception:
                continue
            for m in payload.get("matches") or []:
                if str(m.get("match_id")) != MATCH_ID:
                    continue
                st = m.get("state") or {}
                out.append({
                    "received_ct": _ct(row["t"]),
                    "event_ct": _ct(m["last_event_at_ms"] / 1000.0)
                    if m.get("last_event_at_ms") else None,
                    "age_s": m.get("last_event_age_seconds"),
                    "score_baltimore": m.get("score_a"),
                    "score_houston": m.get("score_b"),
                    "last_play": st.get("description"),
                })
    return out


def frame_census(meas_dir: str = MEAS_DIR) -> dict:
    n, keep, init = 0, 0, 0
    with open(f"{meas_dir}/parlay_pbp.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            n += 1
            fr = json.loads(line).get("frame", "")
            if fr.startswith(": keepalive"):
                keep += 1
            elif "initial_state" in fr:
                init += 1
    return {"frames_total": n, "keepalives": keep,
            "initial_state": init, "update_frames": n - keep - init}


def crosscheck(meas_dir: str = MEAS_DIR) -> dict:
    usage = []
    try:
        usage = _load("parlay_usage.jsonl")
    except FileNotFoundError:
        pass
    return {"frame_census": frame_census(meas_dir),
            "balhou_snapshots": snapshots(meas_dir),
            "usage_rows": usage,
            "total_credits_logged": sum(u.get("credits", 0)
                                         for u in usage)}


def render_markdown(x: dict) -> str:
    c = x["frame_census"]
    L = []
    L.append("## ParlayAPI cross-check (BAL@HOU)")
    L.append("")
    L.append(f"The ParlayAPI play-by-play SSE stream delivered no "
             f"per-play update frames on this key's Pro tier: of "
             f"{c['frames_total']} frames received across the slate, "
             f"{c['keepalives']} were keepalives and "
             f"{c['initial_state']} were connect-time initial_state "
             f"snapshots (one per supervisor reconnect after the day's "
             f"VM reboots). A tick-by-tick clock arbitration against "
             f"our ESPN poller was therefore not achievable tonight, "
             f"and no ParlayAPI event clock is substituted into the "
             f"timeline above. ParlayAPI's primary source is ESPN's "
             f"NFL feed in any case, so the play content would not "
             f"have been independent; only the timestamping would.")
    L.append("")
    L.append("What the connect-time snapshots do establish for "
             "BAL@HOU (Baltimore listed first):")
    L.append("")
    L.append("| Snapshot received (CT) | Last event time (CT) | "
             "Event age at receipt | Score BAL-HOU | Last play |")
    L.append("|---|---|---|---|---|")
    for s in x["balhou_snapshots"]:
        L.append(f"| {s['received_ct']} | {s['event_ct']} | "
                 f"{s['age_s']}s | {s['score_baltimore']}-"
                 f"{s['score_houston']} | {s['last_play']} |")
    L.append("")
    L.append("Read: ParlayAPI's event age at receipt on live snapshots "
             "ran about 6-17s, the same order of magnitude as our "
             "poller's 15s observation cadence. No snapshot or play "
             "text mentions an injury in this game. Combined with the "
             "way the ESPN tape's injury_blob_change prints for "
             "BAL@HOU cluster around scoring plays (see the timeline "
             "table), the assessed explanation for the BAL@HOU injury "
             "flags is ESPN summary-refresh timing, not injury "
             "repricing.")
    L.append("")
    L.append(f"ParlayAPI usage for the whole measurement: "
             f"{x['total_credits_logged']} credits logged by the "
             f"capture (4 SSE connects at 5 credits, 4 live/points "
             f"snapshots at 1 credit), plus 1 credit for a manual "
             f"live/points test call and a free /v1/sports list call "
             f"during setup: 25 credits total, all from the testing "
             f"fund authorization.")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    x = crosscheck()
    print(render_markdown(x))
    json.dump(x, open("/home/hatch/workspace/beezy/live-odds-balhou-"
                      "parlay-crosscheck-2026-11-29.json", "w"),
              indent=1, default=str)
