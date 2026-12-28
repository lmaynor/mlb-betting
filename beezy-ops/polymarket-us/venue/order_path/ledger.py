"""Night ledger + canary cap enforcement.

The ledger is the order path's own record of what IT has submitted
(per night: entries, premium by market, total premium, realized
night P&L). It serves two duties, mirroring the Kalshi lanes:

  1. CAPS: every candidate order is checked before submission; a
     breach REFUSES with a named reason — sizes are never trimmed,
     because sizing is the caller's decision and re-deriving it here
     would silently change that decision.
  2. RECONCILIATION: the venue's positions and open orders are
     explained by this ledger's order IDs / slugs; anything
     unexplained halts entries (see venue.py reconcile).

Refusal reasons (stable strings, asserted by the tests):
  NOT_ARMED, KILL_SWITCH, NO_PREVIEW, STALE_PREVIEW,
  CAP_PER_MARKET_PREMIUM, CAP_ENTRIES_PER_NIGHT,
  CAP_NIGHT_PREMIUM_USD, HALT_NIGHT_LOSS.
"""
import json
import os

NOT_ARMED = "NOT_ARMED"
KILL_SWITCH = "KILL_SWITCH"
NO_PREVIEW = "NO_PREVIEW"
STALE_PREVIEW = "STALE_PREVIEW"
CAP_PER_MARKET_PREMIUM = "CAP_PER_MARKET_PREMIUM"
CAP_ENTRIES_PER_NIGHT = "CAP_ENTRIES_PER_NIGHT"
CAP_NIGHT_PREMIUM_USD = "CAP_NIGHT_PREMIUM_USD"
HALT_NIGHT_LOSS = "HALT_NIGHT_LOSS"


class NightLedger:
    def __init__(self, state=None):
        self.state = state or {}   # {night: {entries, premium_usd,
        #   by_market: {slug: premium}, order_ids, slugs, night_pnl_usd}}

    # ---------- persistence (live mode only; dry mode is in-memory)
    @classmethod
    def load(cls, path):
        if os.path.exists(path):
            with open(path) as f:
                return cls(json.load(f))
        return cls()

    def save(self, path):
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.state, f, indent=1)
        os.replace(tmp, path)

    # ---------- views ----------
    def night(self, night):
        return self.state.setdefault(
            night, {"entries": 0, "premium_usd": 0.0, "by_market": {},
                    "order_ids": [], "slugs": [], "night_pnl_usd": 0.0})

    def known_order_ids(self):
        out = set()
        for d in self.state.values():
            out.update(d.get("order_ids", []))
        return out

    def known_slugs(self):
        out = set()
        for d in self.state.values():
            out.update(d.get("slugs", []))
        return out

    # ---------- mutation (only after a venue-acknowledged submit) --
    def record_submission(self, intent, order_id):
        d = self.night(intent.night)
        d["entries"] += 1
        d["premium_usd"] = round(d["premium_usd"] + intent.premium_usd, 4)
        bm = d["by_market"]
        bm[intent.market_slug] = round(
            bm.get(intent.market_slug, 0.0) + intent.premium_usd, 4)
        d["order_ids"].append(order_id)
        if intent.market_slug not in d["slugs"]:
            d["slugs"].append(intent.market_slug)

    def set_night_pnl(self, night, pnl_usd):
        self.night(night)["night_pnl_usd"] = round(float(pnl_usd), 4)


def check_caps(intent, ledger, cfg, kill_active):
    """Return None if the order may proceed to the venue checks, else
    the named refusal reason. Order of checks is deliberate: the kill
    switch outranks every cap; the loss halt outranks new entries."""
    if kill_active:
        return KILL_SWITCH
    d = ledger.night(intent.night)
    if d["night_pnl_usd"] <= -cfg.night_loss_halt_usd:
        return HALT_NIGHT_LOSS
    per_market = d["by_market"].get(intent.market_slug, 0.0)
    if per_market + intent.premium_usd > cfg.max_premium_per_market_usd + 1e-9:
        return CAP_PER_MARKET_PREMIUM
    if d["entries"] + 1 > cfg.max_entries_per_night:
        return CAP_ENTRIES_PER_NIGHT
    if d["premium_usd"] + intent.premium_usd > cfg.max_premium_per_night_usd + 1e-9:
        return CAP_NIGHT_PREMIUM_USD
    return None
