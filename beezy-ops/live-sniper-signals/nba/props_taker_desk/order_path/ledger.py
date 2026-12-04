"""Slate ledger + canary cap enforcement.

The ledger is the order path's own record of what IT has submitted
(per slate date: entries, stake, client_order_ids, tickers, realized
day P&L). It serves two duties:

  1. CAPS: every candidate order is checked before submission; a
     breach REFUSES with a named reason — sizes are never trimmed,
     because sizing belongs to the desk and re-deriving it here
     would silently change the desk's decisions.
  2. RECONCILIATION: the venue's KXNBAREB positions and resting
     orders are explained by this ledger's coids/tickers; anything
     unexplained halts entries (see prop_venue.reconcile).

Refusal reasons (stable strings, asserted by the tests):
  KILL_SWITCH, CAP_PER_MARKET_USD, CAP_ENTRIES_PER_SLATE,
  CAP_SLATE_STAKE_USD, HALT_DAILY_LOSS.
"""
import json
import os

KILL_SWITCH = "KILL_SWITCH"
CAP_PER_MARKET_USD = "CAP_PER_MARKET_USD"
CAP_ENTRIES_PER_SLATE = "CAP_ENTRIES_PER_SLATE"
CAP_SLATE_STAKE_USD = "CAP_SLATE_STAKE_USD"
HALT_DAILY_LOSS = "HALT_DAILY_LOSS"


class SlateLedger:
    def __init__(self, state=None):
        self.state = state or {}   # {date: {entries, stake_usd,
        #                            coids, tickers, day_pnl_usd}}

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
    def day(self, date):
        return self.state.setdefault(
            date, {"entries": 0, "stake_usd": 0.0, "coids": [],
                   "tickers": [], "day_pnl_usd": 0.0})

    def known_coids(self):
        out = set()
        for d in self.state.values():
            out.update(d.get("coids", []))
        return out

    def known_tickers(self):
        out = set()
        for d in self.state.values():
            out.update(d.get("tickers", []))
        return out

    # ---------- mutation (only after a venue-acknowledged submit) --
    def record_submission(self, intent):
        d = self.day(intent.date)
        d["entries"] += 1
        d["stake_usd"] = round(d["stake_usd"] + intent.stake_usd, 4)
        d["coids"].append(intent.client_order_id)
        if intent.ticker not in d["tickers"]:
            d["tickers"].append(intent.ticker)

    def set_day_pnl(self, date, pnl_usd):
        self.day(date)["day_pnl_usd"] = round(float(pnl_usd), 4)


def check_caps(intent, ledger, cfg, kill_active):
    """Return None if the order may proceed, else the named refusal
    reason. Pure function of (intent, ledger, config, kill flag) —
    the cap truth table is unit-tested."""
    if kill_active:
        return KILL_SWITCH
    if intent.stake_usd > cfg.max_usd_per_market:
        return CAP_PER_MARKET_USD
    d = ledger.day(intent.date)
    if d["entries"] >= cfg.max_entries_per_slate:
        return CAP_ENTRIES_PER_SLATE
    if d["stake_usd"] + intent.stake_usd > cfg.max_stake_per_slate_usd:
        return CAP_SLATE_STAKE_USD
    if d["day_pnl_usd"] <= -abs(cfg.daily_loss_halt_usd):
        return HALT_DAILY_LOSS
    return None
