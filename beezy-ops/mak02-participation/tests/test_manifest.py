"""The frozen manifest: one hash over config + risk controls + code revision."""
import hashlib
import json

import manifest


def test_payload_is_deterministic_and_complete():
    p1, p2 = manifest.build_payload(), manifest.build_payload()
    assert p1 == p2
    assert p1["candidate_id"] == "mak02_nearfair_participation_v1"
    assert set(p1["code_files_sha256"]) == set(manifest.CODE_FILES)
    assert p1["candidate_config"]["primary_band"] == [0.603, 0.90]
    assert p1["risk_config"]["campaign_envelope"] == 60.00
    h = manifest.manifest_hash(p1)
    assert h == hashlib.sha256(
        json.dumps(p1, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_hash_moves_when_config_moves():
    p = manifest.build_payload()
    p2 = json.loads(json.dumps(p))
    p2["candidate_config"]["cancel_fair_fall"] = 0.006
    assert manifest.manifest_hash(p2) != manifest.manifest_hash(p)
