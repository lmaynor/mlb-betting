# Fill test zero-fill diagnosis — evidence pack (Nov 29, 2026, ~12:15 AM CT)

Question (Luc): three days live, heavy flow, zero trades. His hypothesis: we are
offering bad prices. All numbers below are from the live decision log on
kalshi-quoter-1, pulled and computed by Iggy tonight.

## The funnel (last 3 hours, Sat night into Sunday)

- 555,635 evaluations (250,585 in the last 30 minutes alone: the flow is real
  and heavy right now).
- Rejections: legs already in-play 244,632; legs our pricing does not cover
  131,971; stale queue 78,383; leg count 42,574; unvalidated legs 39,214.
- Cap rejections are NOT the story: aggregate cap 1,616 (0.3%), per-quote cap
  4,071.
- 367 evaluations reached a quote attempt; 252 quotes landed in that window.

## Landed quotes (last 6 hours)

- 888 landed quotes (Tier A 697, Tier B 191). Zero acceptances. All-time fills
  since Nov 26: zero.
- Submit leak: 1,172 quote attempts produced 284 submit errors (24%), almost
  all rfq_closed: the RFQ was already gone when our quote arrived. Median RFQ
  age at submit is fast (1.41s; p90 10.9s), so the fastest-closing RFQs never
  see our price at all.
- Rest behavior of landed quotes: 801 released venue-gone at a median rest of
  109.0s (p90 155.7s); 70 ran to TTL cancel at ~335s. Quotes live through the
  venue's normal execution window (tape median time-to-trade 131s) and then
  the RFQ dies unfilled.

## Price evidence (the owner's hypothesis, tested)

- bar_price_cents in the log is the pricer's original NO bid demanding the
  full ratified edge. price_cents is the submitted price after the thin
  re-derivation (fair minus the 0-2c tail-aware shade).
- Submitted minus bar across 888 landed quotes: median +4.0c, mean +3.84c;
  0.0% of quotes at or under the bar; distribution +1c to +6c. Direction:
  a higher NO bid means the buyer gets YES cheaper. So against our own
  demanded-edge bar, the live prices are MORE generous to the buyer by a
  median 4c, exactly the edge the thin schedule gave up. We are not padding
  over our own bar.
- What this does NOT test: whether our FAIR is off the market. Fair comes
  from leg books plus a copula, with Tier B legs priced off a strict
  worst-case bound (p-bar-u = 1.0) and up to 3 unpriced legs admitted.
  If the market's clearing NO price sits above our fair minus shade, our
  quotes lose to other makers or to the creator's own target every time,
  and the log alone cannot see competitor quotes.
- The one measurement that separates "dead sessions" from "our price loses":
  for RFQs we quoted, did that combo execute at the venue afterward, and at
  what price versus ours? The banked RFQ tape can answer it; it has not
  been run yet.

## Candidate causes, ranked by what the evidence supports

1. Dead or preview flow: most RFQs are $10-exact previews or abandoned app
   sessions (a prior Neon analysis reached the same read). Consistent with
   venue-gone deaths at ~109s and zero fills across ~1,900+ landed quotes.
2. Fair too low (owner's hypothesis, refined): not padding, but a fair built
   from leg books and strict bounds could sit under the clearing price, so
   any live creator with a real choice picks someone else. Untested against
   venue executions.
3. Submit leak: 24% of attempts never enter the auction (rfq_closed). Real,
   bounded, and fixable only at the margins (median submit age already 1.4s).
4. NOT supported: collateral starvation (0.3% aggregate-cap rejections
   tonight), TTL too short (rests match the venue's execution window),
   filter too tight as the primary cause (it shapes the sample, but 888
   landed quotes in 6 hours is a real sample and it converted zero).
