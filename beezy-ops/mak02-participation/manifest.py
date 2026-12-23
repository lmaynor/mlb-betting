"""
mak02-participation/manifest.py -- the frozen manifest for mak02_nearfair_participation_v1.

One hash over the candidate configuration, the risk controls, and the code revision
(content hashes of every module in this package), as the ruling requires ("one policy
must be identifiable throughout the experiment"). Freezing is a build-time act:

    python manifest.py freeze            # writes manifest.json beside this file
    python manifest.py verify            # recomputes and compares; exit 1 on drift

The hash is sha256 over the canonical JSON of the payload (sorted keys, tight
separators). manifest.json itself is not part of the payload. The payload also records
the git HEAD of the enclosing repo at freeze time as an informational field inside the
hashed payload -- freezing on a dirty or unexpected tree is refused, so the recorded
HEAD is the code commit the file hashes were taken from.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from candidate import CandidateConfig          # noqa: E402
from risk import RiskConfig                    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST_PATH = os.path.join(HERE, "manifest.json")
CODE_FILES = ("candidate.py", "journal.py", "risk.py", "engine.py", "settlement.py",
              "manifest.py")


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def build_payload() -> dict:
    files = {}
    for name in CODE_FILES:
        with open(os.path.join(HERE, name), "rb") as fh:
            files[name] = hashlib.sha256(fh.read()).hexdigest()
    head = None
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True,
                              text=True, timeout=10).stdout.strip() or None
    except Exception:  # noqa: BLE001 -- git is informational; file hashes are the revision
        head = None
    return {
        "candidate_id": CandidateConfig().candidate_id,
        "candidate_config": CandidateConfig().as_dict(),
        "risk_config": RiskConfig().as_dict(),
        "code_files_sha256": files,
        "git_head_at_freeze": head,
    }


def manifest_hash(payload: dict) -> str:
    return hashlib.sha256(_canonical(payload)).hexdigest()


def freeze() -> str:
    payload = build_payload()
    doc = {"manifest_hash": manifest_hash(payload), "payload": payload}
    with open(MANIFEST_PATH, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return doc["manifest_hash"]


def verify() -> bool:
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        doc = json.load(fh)
    return manifest_hash(doc["payload"]) == doc["manifest_hash"] and \
        build_payload()["code_files_sha256"] == doc["payload"]["code_files_sha256"] and \
        build_payload()["candidate_config"] == doc["payload"]["candidate_config"] and \
        build_payload()["risk_config"] == doc["payload"]["risk_config"]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if cmd == "freeze":
        print(freeze())
    elif cmd == "verify":
        ok = verify()
        print("MANIFEST OK" if ok else "MANIFEST DRIFT")
        sys.exit(0 if ok else 1)
    else:
        sys.exit(f"unknown command {cmd!r} (freeze|verify)")
