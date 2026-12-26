"""
OPS-225 S1 risk gate (`S1RiskGate`).

Extends frozen `risk.RiskGate` with:
  * Conservative open-position fee accounting (retains max(reserved_fee, fee_actual)
    until reconciliation; never releases reserved fee when fee_actual is None or lower).
  * Separate $5.00 per-game CONCURRENT cap (`REJ_GAME_CONCURRENT_CAP`).
  * Separate $5.00 per-game CUMULATIVE COMMITTED ledger (`REJ_GAME_CUMULATIVE_CAP`):
    sums `reserved_exposure` across every persisted quote not in `Q_UNSENT`, so wins,
    losses, cancels, and expiries stay counted.
  * Active-slate enforcement (`REJ_SLATE_ACTIVE`): rejects a new slate while any quote
    in `QUOTE_RESERVED_STATES` or open position belongs to a different `event_date`.
"""

from __future__ import annotations

from typing import Callable

import risk
from journal import Journal, QUOTE_RESERVED_STATES, Q_UNSENT
from risk import EPS, RiskConfig

S1_GAME_CAP = 5.00


class S1RiskGate(risk.RiskGate):
    """S1-layer RiskGate enforcing conservative fees, $5 game caps, and one active slate."""

    def __init__(
        self,
        journal: Journal,
        cfg: RiskConfig,
        slate_provider: Callable[[], str | None] | None = None,
    ):
        super().__init__(journal, cfg)
        self._slate_provider = slate_provider

    def _position_exposure(self, position: dict) -> float:
        q = self.journal.get_quote(position["quote_id"])
        reserved_fee = float(q["reserved_fee"]) if q is not None else 0.0
        fee_actual = position["fee_actual"]
        eff_fee = reserved_fee if fee_actual is None else max(reserved_fee, float(fee_actual))
        return float(position["price"]) * float(position["quantity"]) + eff_fee

    def exposure(self) -> float:
        """E: maximum loss across every reserved quote and every open position (conservative fee)."""
        total = 0.0
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            total += q["reserved_exposure"]
        for p in self.journal.positions(state="open"):
            total += self._position_exposure(p)
        return round(total, 4)

    def exposure_by(self) -> tuple[dict, dict, dict]:
        """(per-game, per-player, per-component) exposure with conservative open-position fees."""
        games: dict = {}
        players: dict = {}
        comps: dict = {}

        def charge(ref_games, ref_players, comp, amount):
            for g in ref_games:
                games[g] = games.get(g, 0.0) + amount
            for pl in ref_players:
                players[pl] = players.get(pl, 0.0) + amount
            if comp:
                comps[comp] = comps.get(comp, 0.0) + amount

        decisions: dict = {}
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            d = decisions.get(q["decision_id"])
            if d is None:
                d = self.journal.decision_by_id(q["decision_id"]) or {}
                decisions[q["decision_id"]] = d
            charge(
                d.get("games") or [],
                d.get("players") or [],
                q["component_id"],
                q["reserved_exposure"],
            )
        for p in self.journal.positions(state="open"):
            q = self.journal.get_quote(p["quote_id"]) or {}
            d = decisions.get(q.get("decision_id"))
            if d is None and q.get("decision_id"):
                d = self.journal.decision_by_id(q["decision_id"]) or {}
                decisions[q["decision_id"]] = d
            amt = self._position_exposure(p)
            charge(
                (d or {}).get("games") or [],
                (d or {}).get("players") or [],
                q.get("component_id"),
                amt,
            )
        return games, players, comps

    def secondary_exposure(self) -> float:
        total = 0.0
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            if q["band"] == "secondary":
                total += q["reserved_exposure"]
        for p in self.journal.positions(state="open"):
            q = self.journal.get_quote(p["quote_id"]) or {}
            if q.get("band") == "secondary":
                total += self._position_exposure(p)
        return round(total, 4)

    def cumulative_committed_by_game(self) -> dict[str, float]:
        """Sum `reserved_exposure` over every persisted quote not in `Q_UNSENT`, per game."""
        with self.journal._lock:
            rows = self.journal._c.execute(
                "SELECT decision_id, reserved_exposure FROM quotes WHERE state != ?",
                (Q_UNSENT,),
            ).fetchall()
        decisions: dict[str, dict] = {}
        totals: dict[str, float] = {}
        for row in rows:
            dec_id = row["decision_id"]
            d = decisions.get(dec_id)
            if d is None:
                d = self.journal.decision_by_id(dec_id) or {}
                decisions[dec_id] = d
            amt = float(row["reserved_exposure"])
            for g in d.get("games") or []:
                totals[g] = totals.get(g, 0.0) + amt
        return {g: round(v, 4) for g, v in totals.items()}

    def active_slate_dates(self) -> set[str]:
        """Collect `event_date`s of all quotes in `QUOTE_RESERVED_STATES` and open positions' quotes."""
        dates: set[str] = set()
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            ed = q.get("event_date")
            if ed:
                dates.add(str(ed))
        for p in self.journal.positions(state="open"):
            q = self.journal.get_quote(p["quote_id"])
            if q is not None and q.get("event_date"):
                dates.add(str(q["event_date"]))
        return dates

    def check(
        self,
        *,
        price: float,
        quantity: float,
        reserved_fee: float,
        band: str,
        games,
        players,
        component_id: str | None,
    ) -> tuple[bool, str, float]:
        """Check base risk caps plus S1 per-game concurrent/cumulative caps and active slate.

        `check()` runs under the engine's `_decision_lock` and `persist_intent` commits inside
        the same lock, so recomputing from the journal is atomic within the process.
        """
        allowed, why, max_loss = super().check(
            price=price,
            quantity=quantity,
            reserved_fee=reserved_fee,
            band=band,
            games=games,
            players=players,
            component_id=component_id,
        )
        if not allowed:
            return False, why, max_loss

        gmap, _, _ = self.exposure_by()
        for g in games:
            if gmap.get(g, 0.0) + max_loss > S1_GAME_CAP + EPS:
                return False, "REJ_GAME_CONCURRENT_CAP", max_loss

        cum_games = self.cumulative_committed_by_game()
        for g in games:
            if cum_games.get(g, 0.0) + max_loss > S1_GAME_CAP + EPS:
                return False, "REJ_GAME_CUMULATIVE_CAP", max_loss

        candidate_slate = self._slate_provider() if self._slate_provider is not None else None
        if candidate_slate:
            for active_date in self.active_slate_dates():
                if active_date != candidate_slate:
                    return False, "REJ_SLATE_ACTIVE", max_loss

        return True, "", max_loss

    def audit_caps(self) -> list[str]:
        """Run base cap audit (with S1 conservative fee accounting) plus S1 game/position checks."""
        out = super().audit_caps()
        gmap, _, _ = self.exposure_by()
        for g, v in gmap.items():
            if v > S1_GAME_CAP + EPS:
                out.append(f"game {g} concurrent exposure {v:.2f} > {S1_GAME_CAP:.2f}")
        for g, v in self.cumulative_committed_by_game().items():
            if v > S1_GAME_CAP + EPS:
                out.append(f"game {g} cumulative committed {v:.2f} > {S1_GAME_CAP:.2f}")
        for p in self.journal.positions(state="open"):
            amt = self._position_exposure(p)
            if amt > self.cfg.max_loss_per_quote + EPS:
                out.append(
                    f"position {p['position_id']} (quote {p['quote_id']}) "
                    f"exposure {amt:.4f} > per-quote cap {self.cfg.max_loss_per_quote:.2f}"
                )
        return out
