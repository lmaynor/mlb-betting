#!/usr/bin/env python3
"""Probe whether the NST key's full approval has landed.

Demo scope (as of Dec 2, 2026): the key answers ONLY the six official test
queries verbatim; any parameter change returns HTTP 401. This probe requests
the official playerteams test query with exactly one change, rate=r (the
relative table, whose columns are also the last unverified surface for the
QoC/QoT hunt). HTTP 200 means full approval is live.

Prints exactly one line: ACTIVATED or PENDING (with the HTTP status).
Costs one page request (10 tokens) per run. The key is read from Secret
Manager into memory only and never printed or written anywhere.
"""
import subprocess
import sys

import requests

GCLOUD = "/home/hatch/google-cloud-sdk/bin/gcloud"
PROJECT = "concrete-crow-445205-m4"


def get_key() -> str:
    out = subprocess.run(
        [GCLOUD, "secrets", "versions", "access", "latest",
         "--secret=nst-api-key", f"--project={PROJECT}"],
        capture_output=True, text=True, timeout=120,
    )
    if out.returncode != 0:
        print("PENDING (secret read failed)")
        sys.exit(0)
    return out.stdout.strip()


def main() -> None:
    key = get_key()
    params = dict(
        fromseason=20082009, thruseason=20082009, stype=2, sit="3v3",
        score="all", stdoi="oi", rate="r", team="ALL", pos="S", loc="B",
        toi=0, gpfilt="none", fd="", td="", tgp=410, lines="single",
        draftteam="ALL", key=key,
    )
    try:
        r = requests.get(
            "https://data.naturalstattrick.com/playerteams.php",
            params=params, timeout=60,
            headers={"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"},
        )
    except Exception as e:  # network trouble is not activation news
        print(f"PENDING (request error: {type(e).__name__})")
        return
    if r.status_code == 200 and "<table" in r.text:
        print("ACTIVATED")
    else:
        print(f"PENDING (HTTP {r.status_code})")


if __name__ == "__main__":
    main()
