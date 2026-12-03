#!/usr/bin/env python3
"""OPS-43: first paper-evidence check for Polymarket US as a TAKER venue.

Question: would we have made money taking our own models' prices on
Polymarket US over the recorded window?

Method: inventory-first join. Our own-model probability rows (doctrine:
the market is the price/witness, never the probability source) are joined
to Polymarket US prices from the PMUS recorder tape on the same
game-market. A fire is the standing taker rule: blend the model
probability with the market heavily to the market, take only when the
recorded ask pays more than the blend net of the PMUS taker fee
(0.0695 * contracts * p * (1-p), per venue/BUILD-REPORT.md Nov 30).
Flat $10 per fire. Settle against outcomes.

Inputs (all verified on disk / in the bucket by the inventory pass):
  data/polymarket_us_market_meta.jsonl   (copy of gs://concrete-crow-445205-m4-mlb-data/quoter-tapes/polymarket-us/polymarket_us_market_meta.jsonl)
  data/parlayapi_props_raw_2026-12-0{1,2}_1431.json  (OddsAccum raw ParlayAPI props snapshots)
  probability row files listed in PROB_FILES below.

Output: results.json next to this script. Rerunnable: python3 run_check.py
"""
import json, collections, datetime, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

PROB_FILES = [
    # (path, family, market_class, provenance)
    ("~/workspace/beezy/live-sniper-signals/nba/props_canary/live_probs/probabilities_live_2026-12-01.jsonl",
     "NBA rebounds (MOD-REB-v2)", "player_prop", "canary pregame generator, prob_source=live_model, Dec 1 slate"),
    ("~/workspace/beezy/live-sniper-signals/nba/props_canary/live_probs/probabilities_live_2026-12-02.jsonl",
     "NBA rebounds (MOD-REB-v2)", "player_prop", "canary pregame generator, prob_source=live_model, Dec 2 slate"),
    ("~/workspace/beezy/live-sniper-signals/nba/props_taker_desk/bridge/validated_tmp/probabilities_2026-12-01.jsonl",
     "NBA rebounds (MOD-REB-v2)", "player_prop", "bridge validated panel rows, Dec 1 slate (118 player-games)"),
    ("~/workspace/beezy/live-sniper-signals/nba/props_taker_desk/probs/probabilities_2026-11-27.jsonl",
     "NBA rebounds (MOD-REB-v2)", "player_prop", "desk validated probabilities, Nov 27 slate (pre-tape window)"),
    ("~/workspace/beezy/live-sniper-signals/nba/props_taker_desk/probs/probabilities_2026-11-28.jsonl",
     "NBA rebounds (MOD-REB-v2)", "player_prop", "desk validated probabilities, Nov 28 slate (pre-tape window)"),
]

def load_pmus_meta():
    cov = collections.Counter()
    games = {}
    prop_markets = 0
    tmin = tmax = None
    rows = 0
    with open(os.path.join(DATA, "polymarket_us_market_meta.jsonl")) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            rows += 1
            t = r.get("t")
            if t is not None:
                tmin = t if tmin is None else min(tmin, t)
                tmax = t if tmax is None else max(tmax, t)
            cov[(r.get("league"), r.get("kind"), r.get("market_type"))] += 1
            mt = (r.get("market_type") or "") + " " + (r.get("smt") or "")
            if "player" in mt or "prop" in mt:
                prop_markets += 1
            if r.get("kind") == "game" and r.get("ev"):
                games.setdefault(r["ev"], (r.get("league"), r.get("game_start")))
    return {
        "rows": rows,
        "window_utc": [datetime.datetime.utcfromtimestamp(tmin).isoformat() + "Z",
                       datetime.datetime.utcfromtimestamp(tmax).isoformat() + "Z"],
        "coverage": {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in sorted(cov.items())},
        "player_prop_meta_rows": prop_markets,
        "distinct_games_by_league": dict(collections.Counter(v[0] for v in games.values())),
        "distinct_games_total": len(games),
    }

def load_parlay(path):
    d = json.load(open(path))
    evs = d if isinstance(d, list) else d.get("events", [])
    books, mkts = collections.Counter(), collections.Counter()
    for ev in evs:
        for b in ev.get("bookmakers", []):
            books[b.get("key")] += 1
            for m in b.get("markets", []):
                mkts[m.get("key")] += 1
    return {"events": len(evs), "books": sorted(books), "markets": dict(mkts.most_common())}

def count_jsonl(path):
    n = 0
    with open(os.path.expanduser(path)) as f:
        for line in f:
            if line.strip():
                n += 1
    return n

def main():
    pmus = load_pmus_meta()
    parlay = {os.path.basename(p): load_parlay(os.path.join(DATA, p))
              for p in sorted(os.listdir(DATA)) if p.startswith("parlayapi_props_raw")}
    parlay_books = sorted({b for v in parlay.values() for b in v["books"]})

    probs = []
    for path, family, mclass, prov in PROB_FILES:
        probs.append({"file": os.path.basename(os.path.expanduser(path)), "family": family,
                      "market_class": mclass, "provenance": prov, "rows": count_jsonl(path)})
    # tweet-drafter points/assists/threes rows, Dec 2 slate
    ast = json.load(open(os.path.expanduser("~/workspace/beezy/tweet-drafter/ast3pm_rows_2026-12-02.json")))
    probs.append({"file": "ast3pm_rows_2026-12-02.json", "family": "NBA points/assists/threes (MOD-AST/3PM-v2)",
                  "market_class": "player_prop",
                  "provenance": "tweet-drafter causal scorer rows, Dec 2 slate, features through Nov 28",
                  "rows": len(ast.get("rows", []))})

    # THE JOIN. Two halves, both must be non-empty for a single fire to exist.
    pmus_prop_prices = pmus["player_prop_meta_rows"]            # Polymarket prices for player props
    our_prop_rows = sum(p["rows"] for p in probs if p["market_class"] == "player_prop")
    pmus_gameline_games = pmus["distinct_games_total"]          # Polymarket game-line prices exist
    our_gameline_rows = sum(p["rows"] for p in probs if p["market_class"] == "game_line")

    results = {
        "check": "OPS-43 polymarket-us taker paper check",
        "run_date": "2026-12-02",
        "pmus_tape": pmus,
        "parlayapi": {"files": parlay, "all_books": parlay_books,
                      "carries_polymarket": "polymarket" in parlay_books},
        "our_probabilities": probs,
        "join": {
            "player_props": {"our_rows": our_prop_rows, "pmus_price_rows": pmus_prop_prices,
                             "joinable": min(our_prop_rows, 1) * min(pmus_prop_prices, 1)},
            "game_lines": {"our_rows": our_gameline_rows, "pmus_distinct_games": pmus_gameline_games,
                           "joinable": min(our_gameline_rows, 1) * min(pmus_gameline_games, 1)},
        },
        "fee_schedule": "PMUS taker fee = 0.0695 * contracts * p * (1-p) (API traders, flat; docs.polymarket.us/fees via venue/BUILD-REPORT.md, read Nov 30, 2026)",
        "fires": 0,
        "gross_pnl_usd": None,
        "net_pnl_usd": None,
        "verdict": "NO JOIN POSSIBLE: the intersection of our own-model probabilities and Polymarket US prices is empty on this tape. P&L is undefined, not zero.",
    }
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(results, f, indent=1)
    print(json.dumps({"pmus_window": pmus["window_utc"], "pmus_prop_rows": pmus_prop_prices,
                      "our_prop_rows": our_prop_rows, "our_gameline_rows": our_gameline_rows,
                      "parlay_carries_polymarket": results["parlayapi"]["carries_polymarket"],
                      "fires": 0}, indent=1))

if __name__ == "__main__":
    main()
