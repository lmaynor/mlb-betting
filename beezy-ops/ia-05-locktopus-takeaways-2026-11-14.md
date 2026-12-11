# IA-05 backlog note: Locktopus UI takeaways (Luc, Nov 14, 2026)

Source: Luc's screenshots of the Locktopus outlier feed (Nov 14, 2026), a scroll of Devon Dampier rush-yards ladder rungs vs DraftKings. Luc: "I like this UI from Locktopus. Any takeaways for us here?" then "Sure add it to the backlog."

## Copy
- Card grammar: one card per bet; matchup + start time header, player + line big, price biggest, book + Bet button at the bottom. Nothing competes with the decision.
- Edge badge + sized stake: EV% badge top-right, recommended stake under the price (Kelly-sized). We compute Net EV% (LAD-02) but show no suggested stake anywhere; a stake from a bankroll setting is the missing third number.
- Flatten ladder rungs into the candidates feed (each rung its own card, sorted by edge desc); keep the grouped-by-player view for the ladders explorer.
- Compare expander on every card: cross-book prices one tap away; default surface stays simple, evidence behind the tap.
- Search-first with sticky filter chips (live / sport / book count / odds range, active-filter badge). Our boards are browse-by-game; player search + chips matches how users hunt props.

## Adapt
- Nav naming: their feed is called "Outliers", which tells a stranger what it is faster than "EV Candidates". Worth a naming pass under the stranger test when the candidates surface is next touched.
- The Bet deeplink is the card's reason to exist (same mechanic the Gambly free tier gates on: public deeplinks surfaced).

## Do not copy
- Raw EV% as the headline on longshot alt rungs (+41% on a +495): the phantom longshot EV failure mode RES-06 guards against. Our version of this card carries the verification state (LAD-02 three-state label) next to the EV badge; that is the differentiator.
- No dedup: six cards for one player crowd the feed. Default best-rung-per-player, rest under an expander.

Status: backlog. No build authorized; fold into the next candidates-surface touch.
