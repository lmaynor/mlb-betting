"""classify.py: Decisions API classification harness for RES-13 availability calls.

Supports:
- Default mode: classifies primary frame items -> answers.jsonl
- Phase 2 mode (--phase2): classifies all items in [g-2, g-1] for true positives -> answers_items.jsonl
- Resumable cache keyed by sha256(input_text)
- Stub client injection for offline testing
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Optional

import pandas as pd

# Allow importing from ~/workspace/mlb-betting-fixes if present
REPO_PATH = os.path.expanduser("~/workspace/mlb-betting-fixes")
if os.path.exists(REPO_PATH) and REPO_PATH not in sys.path:
    sys.path.insert(0, REPO_PATH)

try:
    from ev.decisions_availability import build_status_input, build_status_questions
    from ev.decisions_client import DecisionsClient
except ImportError:
    # Minimal fallback in case repo is not available
    def build_status_input(item: dict[str, Any]) -> str:
        lines = [
            f"Player: {item.get('player', '')}",
            f"Team: {item.get('team', '')}",
            f"Matchup: {item.get('matchup', '')}",
            f"Date: {item.get('game_date') or item.get('date', '')}",
            f"Official designation at decision time: {item.get('designation_at_decision', '')}",
        ]
        if item.get("reason"):
            lines.append(f"Reason: {item['reason']}")
        if item.get("blurb_text"):
            lines.append(f"Report: {item['blurb_text']}")
        return "\n".join(lines)

    def build_status_questions(item: dict[str, Any]) -> dict[str, dict[str, Any]]:
        player = item.get("player") or "the player"
        return {
            "availability_status": {
                "type": "choice",
                "instructions": (
                    f"Classify the player's ({player}) availability for the game described in the "
                    "input block into exactly one option."
                ),
                "criteria": {
                    "confirmed": "the text confirms the player will play (upgraded to available, will play, will suit up)",
                    "questionable": "the text leaves the player a game-time decision with no resolution",
                    "scratched_out": "the text rules the player out, scratched, downgraded to out, or otherwise not playing",
                    "no_change": "the text reports no availability change from the player's normal status",
                },
            }
        }

    class DecisionsClient:  # type: ignore
        def call(self, input_text: str, questions: dict[str, Any]) -> Any:
            raise NotImplementedError("Live DecisionsClient not available.")

        @staticmethod
        def probabilities(answer: Any) -> Optional[dict[str, float]]:
            if isinstance(answer, dict):
                dist = answer.get("probabilities") or answer.get("distribution")
                if isinstance(dist, dict):
                    return {str(k): float(v) for k, v in dist.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
            return None


def compute_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class StubDecisionsClient:
    """Offline stub client for unit tests and local dry-runs."""

    def __init__(self, default_p_sit: float = 0.50):
        self.default_p_sit = default_p_sit

    def call(self, input_text: str, questions: dict[str, Any]) -> Any:
        class FakeResult:
            def __init__(self, p_sit: float):
                self.abstained = False
                self.abstention_reason = None
                p_rem = (1.0 - p_sit) / 3.0
                self.answers = {
                    "availability_status": {
                        "probabilities": {
                            "scratched_out": p_sit,
                            "questionable": p_rem,
                            "confirmed": p_rem,
                            "no_change": p_rem,
                        }
                    }
                }

        # Deterministic p_sit from hash if default_p_sit is not overridden
        val = int(compute_sha256(input_text)[:8], 16) / 0xFFFFFFFF
        return FakeResult(val)

    @staticmethod
    def probabilities(answer: Any) -> Optional[dict[str, float]]:
        return DecisionsClient.probabilities(answer)


def load_cache(cache_path: str) -> dict[str, dict[str, Any]]:
    """Load cached answers keyed by input_hash (or frame_key)."""
    cache: dict[str, dict[str, Any]] = {}
    if not os.path.exists(cache_path):
        return cache

    with open(cache_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                key = rec.get("input_hash")
                if key:
                    cache[key] = rec
                # also index by frame_key if present
                f_key = rec.get("frame_key")
                if f_key:
                    cache[f"frame:{f_key}"] = rec
            except Exception:
                continue
    return cache


def classify_single_item(
    item_payload: dict[str, Any],
    client: Any,
    max_retries: int = 1,
    retry_delay_s: float = 5.0,
) -> dict[str, Any]:
    """Classify a single item input with retry discipline."""
    input_text = item_payload["input_text"]
    questions = item_payload["questions"]
    frame_key = item_payload.get("frame_key", "")
    item_date = item_payload.get("item_date", "")
    input_hash = compute_sha256(input_text)

    last_error: Optional[Exception] = None
    res = None

    for attempt in range(max_retries + 1):
        try:
            res = client.call(input_text, questions)
            break
        except Exception as exc:
            last_error = exc
            if attempt < max_retries:
                time.sleep(retry_delay_s)

    if res is None:
        return {
            "frame_key": frame_key,
            "input_hash": input_hash,
            "item_date": item_date,
            "p_sit": None,
            "probs": None,
            "abstained": True,
            "raw_status": "error",
            "abstention_reason": f"exception: {type(last_error).__name__}: {last_error}",
        }

    if getattr(res, "abstained", False):
        return {
            "frame_key": frame_key,
            "input_hash": input_hash,
            "item_date": item_date,
            "p_sit": None,
            "probs": None,
            "abstained": True,
            "raw_status": "abstain",
            "abstention_reason": getattr(res, "abstention_reason", "abstained"),
        }

    raw_answers = getattr(res, "answers", {})
    status_ans = raw_answers.get("availability_status")
    probs = DecisionsClient.probabilities(status_ans)

    if not probs:
        return {
            "frame_key": frame_key,
            "input_hash": input_hash,
            "item_date": item_date,
            "p_sit": None,
            "probs": None,
            "abstained": True,
            "raw_status": "abstain",
            "abstention_reason": "malformed_distribution",
        }

    p_sit = probs.get("scratched_out", 0.0)
    return {
        "frame_key": frame_key,
        "input_hash": input_hash,
        "item_date": item_date,
        "p_sit": p_sit,
        "probs": probs,
        "abstained": False,
        "raw_status": "ok",
        "abstention_reason": None,
    }


def run_classify_primary(
    frame_csv: str = "frame_primary.csv",
    cache_path: str = "answers.jsonl",
    client: Optional[Any] = None,
    workers: int = 12,
) -> int:
    """Classify all rows in primary frame, writing to answers.jsonl."""
    if client is None:
        client = DecisionsClient()

    if not os.path.exists(frame_csv):
        raise FileNotFoundError(f"Primary frame not found: {frame_csv}")

    df_frame = pd.read_csv(frame_csv)
    cache = load_cache(cache_path)
    print(f"Loaded {len(cache)} cached entries from {cache_path}")

    items_to_run: list[dict[str, Any]] = []
    for row in df_frame.itertuples():
        player = str(row.player)
        gid = str(row.game_id)
        f_key = f"{player}|{gid}"

        blurb = f"{row.item_headline or ''} {row.item_body or ''}".strip()
        item_ctx = {
            "player": player,
            "team": str(row.team_abbr),
            "matchup": str(row.matchup),
            "game_date": str(row.game_date),
            "designation_at_decision": "",
            "blurb_text": blurb,
        }
        input_text = build_status_input(item_ctx)
        inp_hash = compute_sha256(input_text)

        if inp_hash in cache or f"frame:{f_key}" in cache:
            continue

        questions = build_status_questions(item_ctx)
        items_to_run.append(
            {
                "input_text": input_text,
                "questions": questions,
                "frame_key": f_key,
                "item_date": str(row.item_date),
            }
        )

    print(f"Items to classify: {len(items_to_run)} (Total primary: {len(df_frame)})")
    if not items_to_run:
        return 0

    completed = 0
    with open(cache_path, "a", encoding="utf-8") as out_f:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(classify_single_item, item, client)
                for item in items_to_run
            ]
            for fut in as_completed(futures):
                record = fut.result()
                out_f.write(json.dumps(record) + "\n")
                out_f.flush()
                completed += 1
                if completed % 200 == 0 or completed == len(items_to_run):
                    print(f"Classified {completed}/{len(items_to_run)} items...")

    return completed


def run_classify_phase2(
    true_positives_path: str = "true_positives.json",
    data_dir: str = "data",
    cache_path: str = "answers_items.jsonl",
    client: Optional[Any] = None,
    workers: int = 12,
) -> int:
    """Classify all availability-relevant items in [g-2, g-1] for true-positive player-games."""
    if client is None:
        client = DecisionsClient()

    if not os.path.exists(true_positives_path):
        print(f"True positives file not found: {true_positives_path}")
        return 0

    with open(true_positives_path, "r", encoding="utf-8") as f:
        tp_data = json.load(f)

    # tp_data can be list of dicts with player, game_id, rotowire_id, game_date, team_abbr, matchup
    # Load cache
    cache = load_cache(cache_path)
    print(f"Loaded {len(cache)} cached items from {cache_path}")

    from common import is_availability_relevant, norm_name
    import datetime

    # Preload rotowire items for needed players
    items_to_run: list[dict[str, Any]] = []

    for entry in tp_data:
        rw_id = entry.get("rotowire_id")
        player = entry.get("player")
        gid = entry.get("game_id")
        team = entry.get("team_abbr", "")
        matchup = entry.get("matchup", "")
        g_date_str = entry.get("game_date")
        f_key = f"{player}|{gid}"

        rw_path = os.path.join(data_dir, "rotowire_parsed", f"{rw_id}.jsonl")
        if not os.path.exists(rw_path):
            continue

        g_date = datetime.date.fromisoformat(g_date_str)
        g_minus_1 = (g_date - datetime.timedelta(days=1)).isoformat()
        g_minus_2 = (g_date - datetime.timedelta(days=2)).isoformat()

        with open(rw_path, "r", encoding="utf-8") as rf:
            for idx, line in enumerate(rf):
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                pub_date = rec.get("published_date", "")
                if g_minus_2 <= pub_date <= g_minus_1:
                    headline = rec.get("headline", "")
                    body = rec.get("body", "")
                    if is_availability_relevant(headline, body):
                        blurb = f"{headline} {body}".strip()
                        item_ctx = {
                            "player": player,
                            "team": team,
                            "matchup": matchup,
                            "game_date": g_date_str,
                            "designation_at_decision": "",
                            "blurb_text": blurb,
                        }
                        inp_text = build_status_input(item_ctx)
                        inp_hash = compute_sha256(inp_text)
                        if inp_hash in cache:
                            continue

                        questions = build_status_questions(item_ctx)
                        items_to_run.append(
                            {
                                "input_text": inp_text,
                                "questions": questions,
                                "frame_key": f_key,
                                "item_date": pub_date,
                            }
                        )

    print(f"Phase 2 items to classify: {len(items_to_run)}")
    if not items_to_run:
        return 0

    completed = 0
    with open(cache_path, "a", encoding="utf-8") as out_f:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [
                executor.submit(classify_single_item, item, client)
                for item in items_to_run
            ]
            for fut in as_completed(futures):
                record = fut.result()
                out_f.write(json.dumps(record) + "\n")
                out_f.flush()
                completed += 1
                if completed % 200 == 0 or completed == len(items_to_run):
                    print(f"Classified {completed}/{len(items_to_run)} phase 2 items...")

    return completed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RES-13 classification runner")
    parser.add_argument("--phase2", action="store_true", help="Run phase 2 (all items for true positives)")
    parser.add_argument("--frame-csv", default="frame_primary.csv", help="Primary frame CSV")
    parser.add_argument("--true-positives", default="true_positives.json", help="True positives JSON")
    parser.add_argument("--cache", default=None, help="Output JSONL cache path")
    parser.add_argument("--workers", type=int, default=12, help="Worker threads")
    parser.add_argument("--stub", action="store_true", help="Use offline stub client")
    args = parser.parse_args()

    client = StubDecisionsClient() if args.stub else None

    if args.phase2:
        c_path = args.cache or "answers_items.jsonl"
        run_classify_phase2(
            true_positives_path=args.true_positives,
            cache_path=c_path,
            client=client,
            workers=args.workers,
        )
    else:
        c_path = args.cache or "answers.jsonl"
        run_classify_primary(
            frame_csv=args.frame_csv,
            cache_path=c_path,
            client=client,
            workers=args.workers,
        )
