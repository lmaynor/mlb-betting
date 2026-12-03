# Tweet Drafter Rebuild — Analysis-First Spec

Owner direction: Luc, Dec 1, 2026 (18:48 CT). This supersedes the Dec 1 verdict that the old drafter is dead. The old drafter died because it formatted picks without carrying any analysis. The rebuild inverts it: **analysis assembly first, formatting last.** If a draft has no measured reason the pick is good, it does not ship.

## The template (owner-supplied exemplars, Dec 1, 2026)

Luc's words on why these work: "very direct, measured analysis… it provided a good reason why it's a good pick… a little bit formulaic, but… the right sprinkle of context and directness that really gave it some weight."

Exemplar 1:
> Buddy Hield OVER 14.5 Points (+110)
>
> The market doesn't appear to have fully adjusted to Hield's expanded role.
>
> With Norman Powell and Caleb Wilson sidelined, Hield's playing time has increased significantly.
>
> • Season average: 19.8 minutes
> • Last 5 games: 29.8 minutes
> • 22.2% usage rate over his last 5 games
> • Over this line in 5 of his last 8 games
>
> His three misses during that stretch came when he played between 19 and 23 minutes.
>
> Our model projects Hield for 17.6 points tonight.
>
> Model Probability: 61%
> Implied Probability: 47.6%
> Edge: +13.4 percentage points

Exemplar 2:
> Joel Embiid UNDER 24.5 Points (-121)
>
> This line appears to be priced more on Embiid's reputation than his actual production this season.
>
> • Averaging just 20.0 PPG through 15 games
> • Under this line in 6 of his last 10 games
> • Under this line in 5 of his last 8 games
>
> Our model projects Embiid for 22.2 points, while FTN projects him even lower at 19.7.
>
> Model Probability: 65%
> Implied Probability: 54.8%
> Edge: +10.2 percentage points

Exemplar 3 (the honesty exemplar — the caveat is part of the format, not an apology):
> Josh Giddey OVER 8.5 Assists (+122)
>
> With Powell and Wilson out, more of the offensive responsibility should fall on Giddey.
>
> Our model projects a considerably higher probability, but a recent 22-assist overtime performance is inflating those numbers.

## Anatomy (every draft, in this order)
1. **Header:** PLAYER OVER/UNDER X.X Stat (price). The price is the best live price at draft time, from our tape/panel, never a stale or cherry-picked one.
2. **Thesis:** one sentence naming why the market is wrong (role change not yet priced, reputation vs production, absence-driven redistribution). No thesis, no tweet.
3. **Context line:** the concrete circumstance (who is out, what changed), when one exists.
4. **Evidence bullets:** 3–5 measured facts, chosen from: season vs recent minutes, usage rate trend, hit rate over/under the line in the last 8–10 games, the conditions on the misses, a second model's agreement. Every number computed from our data (archive game logs, injury archiver, desk outputs). A number we cannot source does not ship.
5. **Projection line:** our model's projection for the stat, and a second source's when one genuinely agrees or disagrees.
6. **The block:** Model Probability / Implied Probability / Edge in percentage points. Implied is computed from the header price. Edge is the subtraction, shown honestly even when it is small.
7. **Caveat, when the data demands one:** outlier-inflated inputs, tiny samples, a price that has already moved. Modeled on exemplar 3. The caveat is written in the same measured voice, never as hype and never as a disclaimer dump.

## Tone rules
- Direct and measured. Plain language. No hype words, no exclamation, no emojis in the analysis body.
- Formulaic structure is a feature: same skeleton every time, so the reader learns where the evidence lives.
- No em dashes (owner's standing rule, above all other style guidance).
- Peer-level and factual; every clause carries information.

## Eligibility and data rules (hard)
- The drafter only drafts picks that carry a **sanctioned probability from our own stack** (the owning lane's number: prop desk, panel, goals model, engine). It never originates a probability and never borrows another model's headline number as ours.
- Families whose model probability is banned or zero-weight in our stack (points until the structural rebuild earns it, assists until the refit) do not get drafts claiming a model probability. The drafter is downstream of the lanes' gates, not a way around them.
- Prices are pulled at draft time from the BestBook tape / panel; if the price has moved more than ~5 points of implied probability since the pick was generated, the draft is regenerated or killed, and the caveat says the price moved.
- Output is a draft for Luc's approval. Nothing posts automatically.

## Build shape
- Home: `~/workspace/beezy/tweet-drafter/` (prototype here; repo landing is a separate PR decision after Luc judges the output).
- Pipeline: pick input (player, market, line, side, our probability, projection, owning lane) → evidence assembly from the archive + tape + injury data → draft in the anatomy above → self-check (every number traced to a source; edge arithmetic verified; no em dashes).
- Demo requirement: produce sample drafts from real recent picks (e.g. the verified Nov 30 rebounds fire) plus one from tonight's slate if a sanctioned candidate exists, saved as `samples.md` for Luc's review.
- Keep compute light: no model fitting; work from banked outputs and tape reads.
