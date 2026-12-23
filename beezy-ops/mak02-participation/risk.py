"""
mak02-participation/risk.py -- atomic exposure accounting and the campaign caps.

Astra ruling section 2, implemented literally:

    max loss per quote (incl. reserved fees)      $1
    aggregate concurrent exposure E               $20   (start lock: $2 until the first
                                                         executed order settles AND
                                                         reconciles; then $20 unlocks)
    exposure sharing any game / player /          $10
    selected game component
    secondary-band L + E sub-envelope             $10   (inside the $60; secondary
                                                         concurrent exposure also <= $4
                                                         and <= 20% of delivered responses)
    campaign gross-loss envelope                  L + E <= $60

    L = sum over settled executions of max(0, -actual fee-net cashflow); wins never
        replenish L.
    E = maximum loss on every outstanding quote (resting, uncertain, cancel-pending),
        and every accepted-unsettled position. For a one-contract NO at price q with
        reserved fee F, that maximum loss is q + F, before and after the fill.

Enforcement is atomic at the engine's serialization point: the engine holds its
decision lock across check() + the journal's persist-intent commit, and check()
recomputes L and E from the journal (the source of truth) on every call, so two
decisions cannot both pass against the same headroom. Release of a
reservation is evidence-gated: a quote's exposure leaves E only on a venue-evidenced
terminal transition (acknowledged cancel, evidenced expiry, execution -> position, or a
declined confirm). Releasing earlier raises PrematureReleaseError and trips the kill
switch -- that is the premature-release detector the fixtures exercise.

audit_caps() recomputes every cap from the journal from scratch; the engine runs it
after every execution and settlement, and any violation trips the kill switch (the
cap-breach detector).
"""

from __future__ import annotations

from dataclasses import dataclass

from journal import (
    Journal, QUOTE_RESERVED_STATES, Q_CANCELLED, Q_CANCEL_PENDING, Q_DECLINED,
    Q_EXECUTED, Q_EXPIRED, Q_UNSENT,
)

EPS = 1e-9


@dataclass(frozen=True)
class RiskConfig:
    max_loss_per_quote: float = 1.00
    max_concurrent_exposure: float = 20.00
    start_lock_concurrent: float = 2.00        # until first settled + reconciled execution
    shared_component_cap: float = 10.00        # per game, per player, per selected component
    campaign_envelope: float = 60.00           # L + E <= 60
    secondary_sub_envelope: float = 10.00      # secondary L + E <= 10, inside the 60
    secondary_max_concurrent: float = 4.00

    def as_dict(self) -> dict:
        return dict(self.__dict__)


class PrematureReleaseError(RuntimeError):
    """A reservation release was attempted without venue-evidenced terminal state."""


class RiskGate:
    def __init__(self, journal: Journal, cfg: RiskConfig):
        self.journal, self.cfg = journal, cfg

    # ---- L and E, recomputed from the journal (the source of truth) -------------------
    def settled_losses(self) -> float:
        """L: settled gross losses. Wins do not replenish."""
        total = 0.0
        for p in self.journal.positions(state="settled"):
            cf = p["cashflow"]
            if cf is not None and cf < 0:
                total += -cf
        return round(total, 4)

    def exposure(self) -> float:
        """E: maximum loss across every reserved quote and every open position."""
        total = 0.0
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            total += q["reserved_exposure"]
        for p in self.journal.positions(state="open"):
            total += p["price"] * p["quantity"] + (p["fee_actual"] or 0.0)
        return round(total, 4)

    def exposure_by(self) -> tuple[dict, dict, dict]:
        """(per-game, per-player, per-component) exposure over reserved quotes + open
        positions. A basket's whole exposure is charged to EACH of its games, players
        and its component (the conservative convention from the existing RFQ gate)."""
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

        decisions = {}
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            d = decisions.get(q["decision_id"])
            if d is None:
                d = self.journal.decision_by_id(q["decision_id"]) or {}
                decisions[q["decision_id"]] = d
            charge(d.get("games") or [], d.get("players") or [], q["component_id"],
                   q["reserved_exposure"])
        for p in self.journal.positions(state="open"):
            q = self.journal.get_quote(p["quote_id"]) or {}
            d = decisions.get(q.get("decision_id"))
            if d is None and q.get("decision_id"):
                d = self.journal.decision_by_id(q["decision_id"]) or {}
                decisions[q["decision_id"]] = d
            amt = p["price"] * p["quantity"] + (p["fee_actual"] or 0.0)
            charge((d or {}).get("games") or [], (d or {}).get("players") or [],
                   q.get("component_id"), amt)
        return games, players, comps

    def secondary_exposure(self) -> float:
        total = 0.0
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            if q["band"] == "secondary":
                total += q["reserved_exposure"]
        for p in self.journal.positions(state="open"):
            q = self.journal.get_quote(p["quote_id"]) or {}
            if q.get("band") == "secondary":
                total += p["price"] * p["quantity"] + (p["fee_actual"] or 0.0)
        return round(total, 4)

    def secondary_losses(self) -> float:
        total = 0.0
        for p in self.journal.positions(state="settled"):
            q = self.journal.get_quote(p["quote_id"]) or {}
            if q.get("band") == "secondary" and p["cashflow"] is not None and p["cashflow"] < 0:
                total += -p["cashflow"]
        return round(total, 4)

    def concurrent_cap(self) -> float:
        """$2 until the first executed order has settled AND reconciled; then $20."""
        for p in self.journal.positions(state="settled"):
            if p["reconciled"]:
                return self.cfg.max_concurrent_exposure
        return self.cfg.start_lock_concurrent

    # ---- the atomic gate ----------------------------------------------------------------
    def check(self, *, price: float, quantity: float, reserved_fee: float, band: str,
              games, players, component_id: str | None) -> tuple[bool, str, float]:
        """-> (allowed, reason, max_loss). Pure read; reserve() re-runs it inside the
        write transaction."""
        cfg = self.cfg
        max_loss = round(price * quantity + reserved_fee, 4)
        if self.journal.killed:
            return False, "REJ_KILLED", max_loss
        if max_loss > cfg.max_loss_per_quote + EPS:
            return False, "REJ_PER_QUOTE_LOSS", max_loss
        e_now = self.exposure()
        if e_now + max_loss > self.concurrent_cap() + EPS:
            return False, "REJ_CONCURRENT_CAP", max_loss
        if self.settled_losses() + e_now + max_loss > cfg.campaign_envelope + EPS:
            return False, "REJ_CAMPAIGN_ENVELOPE", max_loss
        if band == "secondary":
            if self.secondary_exposure() + max_loss > cfg.secondary_max_concurrent + EPS:
                return False, "REJ_SECONDARY_CONCURRENT", max_loss
            if (self.secondary_losses() + self.secondary_exposure() + max_loss
                    > cfg.secondary_sub_envelope + EPS):
                return False, "REJ_SECONDARY_ENVELOPE", max_loss
        gmap, pmap, cmap = self.exposure_by()
        for g in games:
            if gmap.get(g, 0.0) + max_loss > cfg.shared_component_cap + EPS:
                return False, "REJ_SHARED_GAME_CAP", max_loss
        for pl in players:
            if pmap.get(pl, 0.0) + max_loss > cfg.shared_component_cap + EPS:
                return False, "REJ_SHARED_PLAYER_CAP", max_loss
        if component_id and cmap.get(component_id, 0.0) + max_loss > cfg.shared_component_cap + EPS:
            return False, "REJ_SHARED_COMPONENT_CAP", max_loss
        return True, "", max_loss

    # ---- evidence-gated release -----------------------------------------------------------
    # A reservation may leave E only through one of these evidenced transitions. The
    # engine drives them; calling release() in any other state is the premature-release
    # defect and trips the kill switch.
    _RELEASE_EVIDENCE = {
        Q_CANCELLED: "cancel_acknowledged",
        Q_EXPIRED: "expiry_evidenced",
        Q_EXECUTED: "execution_joined",
        Q_DECLINED: "confirm_declined",
        Q_UNSENT: "never_sent_local_abort",
    }

    def assert_release_allowed(self, quote: dict) -> str:
        state = quote["state"]
        if state in self._RELEASE_EVIDENCE:
            return self._RELEASE_EVIDENCE[state]
        if state == Q_CANCEL_PENDING:
            raise PrematureReleaseError(
                f"quote {quote['quote_id']}: cancellation sent but not acknowledged; "
                "an unacknowledged cancellation remains fully reserved exposure")
        raise PrematureReleaseError(
            f"quote {quote['quote_id']}: state {state!r} has no terminal evidence; "
            "reservation cannot be released")

    # ---- cap audit (the breach detector) ---------------------------------------------------
    def audit_caps(self) -> list[str]:
        """Recompute every cap from the journal; return the list of violations (empty
        when clean). Any non-empty result is a cap breach and must trip the kill switch."""
        cfg = self.cfg
        out = []
        e = self.exposure()
        losses = self.settled_losses()
        if e > self.concurrent_cap() + EPS:
            out.append(f"E {e:.2f} > concurrent cap {self.concurrent_cap():.2f}")
        if losses + e > cfg.campaign_envelope + EPS:
            out.append(f"L+E {losses + e:.2f} > campaign envelope {cfg.campaign_envelope:.2f}")
        se = self.secondary_exposure()
        if se > cfg.secondary_max_concurrent + EPS:
            out.append(f"secondary E {se:.2f} > {cfg.secondary_max_concurrent:.2f}")
        if self.secondary_losses() + se > cfg.secondary_sub_envelope + EPS:
            out.append("secondary L+E exceeds sub-envelope")
        gmap, pmap, cmap = self.exposure_by()
        for label, m in (("game", gmap), ("player", pmap), ("component", cmap)):
            for k, v in m.items():
                if v > cfg.shared_component_cap + EPS:
                    out.append(f"{label} {k} exposure {v:.2f} > {cfg.shared_component_cap:.2f}")
        for q in self.journal.quotes_in(QUOTE_RESERVED_STATES):
            if q["reserved_exposure"] > cfg.max_loss_per_quote + EPS:
                out.append(f"quote {q['quote_id']} reserved {q['reserved_exposure']:.2f} > per-quote cap")
        return out
