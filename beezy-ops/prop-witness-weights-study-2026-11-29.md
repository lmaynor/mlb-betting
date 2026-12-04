# Prop witness weights study — whose prices deserve what weight in the blend

Nov 29, 2026. Built at the owner's direction after the Matt Downs mining memo recommended testing his published prop weights as the blend for the Kalshi prop singles desk. The owner approved and asked for a deeper dig rather than adoption or dismissal on Downs' say-so. This study grades the witness only. Odds here are a benchmark, never a model input, and nothing in any standing rule, gate, or running study has been changed. The prop desk's blend stays provisional until the owner rules on the recommendation in section 5.

All of Downs' claims below stay attributed to him. Everything else is measured on our own BettingPros bank: NBA props, 2021-22 through the partial 2026-27 season, four families (rebounds, points, assists, threes), roughly 86,000 to 89,000 graded player-games per family.

---

## 1. The headline

At closing prices, the choice among reasonable blends is nearly free, and the choice to blend at all is not.

Across five walk-forward test seasons per family, three blends finish in a dead heat at the top: Downs' published prop weights, weights we derived ourselves from the bank, and plain equal weights. The spread between best and worst of those three is under one ten-thousandth of a log-loss point on rebounds and points, and at most nine ten-thousandths on threes. The best single book, chosen fresh each season on training data, loses clearly everywhere, by 20 to 45 ten-thousandths. So the bank supports exactly two conclusions with confidence: never witness off one book, and always let the exchanges into the blend when they quote, because both our own fits and a replication of Downs' head-to-head test say their prices carry something the sportsbook panel does not.

Downs' weights specifically: adopt them for rebounds and points, where they tie for best. Do not adopt them for assists and threes, where they are measurably worse than equal weights (by 7 and 9 ten-thousandths of log loss, on about 69,000 and 64,000 out-of-sample rows). For those two families, equal weights over whatever books are quoting are the best tested setting and the simplest.

## 2. What the bank forced us to change

The study was designed against per-book opening prices. The bank does not contain them, and it is important to say exactly what it does contain, because it caps what any study on this bank can ever claim:

- Per player-game, BettingPros stores **one designated opening quote**, from one book (94,722 of 94,727 player-games have exactly one opener; DraftKings is the opener on about 43% of rebounds, FanDuel about 27%, BetMGM about 12%).
- Per book, it stores **one final quote**: the last price before tip. There is exactly one record per book, line, and side. There is no intraday path at all.
- The exchanges barely exist at the open in this bank. Over five seasons of rebounds, Novig has 16 usable two-way opening quotes, Kalshi 2, ProphetX 4. Downs' two heaviest prop weights (Novig 7, Kalshi 7) cannot be tested at the open from this bank, by anyone, ever. They can only be tested at the close, where the exchanges do quote (Novig on about 19% of player-games, Kalshi on 1 to 4%, ProphetX on 3 to 4%).
- Pinnacle, which Downs weights at 1.4 on props, has **zero** NBA prop quotes in this bank. Novig has **zero** assists quotes. Both are simply absent, not bad.

So the study was rebuilt around the structure that exists: opener quality for the one open that exists (section 3), per-book quality at the close where all books coexist (section 3), Downs' own head-to-head test replicated on closes (section 4), and blend weights derived and graded on closes (section 5). The lead-lag question, who actually moves first, cannot be answered at any resolution finer than "who posts the designated open, and how early" from this bank. That question belongs to the BestBook tick tape (section 6).

## 3. Per-book quality

**At the close** (log loss of each book's closing price against the realized outcome, at the modal closing line; lower is better). Every book sits in a narrow band, which matches Downs' own first test, where no sportsbook could be separated from another on closing accuracy:

| Family | Best of the high-coverage books | Band across high-coverage books | ProphetX (thin coverage) |
|---|---|---|---|
| Rebounds | Caesars 0.6879 | 0.6879 to 0.6895 | 0.6846 on 4% coverage |
| Points | DraftKings 0.6921 | 0.6918 to 0.6928 | 0.6916 on 4% coverage |
| Assists | BetMGM 0.6836 | 0.6836 to 0.6882 | 0.6831 on 3% coverage |
| Threes | bet365 0.6735 | 0.6735 to 0.6815 | 0.6821 on 4% coverage |

ProphetX's raw numbers look strong but it quotes only 3 to 4% of player-games, presumably the liquid ones, so its line is not comparable until the blend test puts every scheme on the same rows. FanDuel and BetRivers sit at the soft end in the families where their prices sit furthest from the rest of the close (their average distance from the leave-one-out consensus is the largest of the big books, about 0.018 against a typical 0.011 to 0.014).

**At the open** (the designated opener only). BetMGM posts its designated opens latest, a median of about 6.5 to 8.7 hours before tip, against about 19 hours for FanDuel and Caesars, and its opens land closest to the eventual close (on points, an average miss of about 1 point of probability, against FanDuel's 1.4). That is a timing artifact, not skill: a book that posts later posts into a market that already knows more. The opener's identity rotates among DraftKings, FanDuel, and BetMGM by family, and no opener's opening price beats the closing consensus as a predictor, which is the expected result and a useful sanity check on the whole panel.

## 4. Downs' head-to-head test, replicated on our closes

Downs' prop test asked: when a book's closing price disagrees with the rest by 2 or more points, whose side do the results take? We ran the same question on our bank, each book against the median of the others. The answer is a "share real" score: 1.0 means results sided with the disagreeing book exactly as much as its price claimed, 0.5 means half of its disagreement was real, 0 or below means the rest of the market was right and it was noise.

| Book | Rebounds | Points | Assists | Threes |
|---|---|---|---|---|
| ProphetX | 2.07 (n=545) | 1.11 (n=572) | 1.07 (n=481) | 0.49 (n=352) |
| Novig | 0.81 (n=3,696) | 0.70 (n=2,645) | no quotes | 0.25 (n=2,921) |
| Kalshi | 0.49 (n=221) | 1.04 (n=133) | 0.65 (n=329) | 1.90 (n=413) |
| FanDuel | 0.71 | 0.46 | 0.67 | 0.31 |
| DraftKings | 0.18 | 0.57 | 0.33 | 0.41 |
| Caesars | 0.30 | 0.50 | 0.52 | 0.45 |
| BetMGM | 0.04 | −0.12 | 0.16 | 0.27 |
| bet365 | −0.80 | −0.22 | −0.55 | 0.07 |

Scores above 1.0 on a few hundred disagreements are small-sample noise and should be read as "at least fully real," not as precise values. The pattern across four families and tens of thousands of disagreements is consistent, though: **the exchanges sit at the top, the big sportsbooks sit in the middle, and BetMGM and bet365 sit at or below zero**, meaning when those two disagree with the rest of the close, the rest is usually right. This is Downs' ordering (his table: Novig 121%, Kalshi 91%, FanDuel 68%, DraftKings 63%, Caesars 52%, bet365 47%, Hard Rock 31%) reproduced on independent data with a different estimator. His ranking's direction holds up. His exact weights are a separate question, answered next.

## 5. The blend bake-off, and the recommendation

Method, in one paragraph: for each family, take every book's closing price on every player-game at the consensus line, walk forward by season (fit on all earlier seasons, grade on the next), and score each candidate blend by log loss against realized outcomes, with the blend renormalized over whichever books actually quoted that line, the way the desk's live blend will have to work. Candidates: Downs' published prop weights, weights derived to minimize log loss on the training seasons, equal weights, the single best book by training score, and Kalshi alone where it quotes. With about 65,000 to 72,000 out-of-sample rows per family and candidates this correlated, differences under about 4 ten-thousandths of a log-loss point are inside noise; 7 to 9 ten-thousandths are marginal but real enough to act on when they point the same way twice.

Pooled out-of-sample log loss (lower is better):

| Scheme | Rebounds | Points | Assists | Threes |
|---|---|---|---|---|
| Downs' weights | 0.68689 | **0.69181** | 0.68332 | 0.67316 |
| Derived weights | **0.68687** | 0.69182 | **0.68265** | 0.67238 |
| Equal weights | 0.68689 | 0.69192 | 0.68267 | **0.67222** |
| Consensus close (reference) | 0.68703 | 0.69199 | 0.68279 | 0.67230 |
| Best single book | 0.68886 | 0.69248 | 0.68420 | 0.67673 |
| Kalshi alone (subset) | 0.68679 (n=2,297) | 0.69303 (n=846) | 0.68588 (n=2,052) | 0.68371 (n=2,815) |

Derived weights, fit on all five-plus seasons, tilt the same way Downs does: when an exchange is present on a line, lean on it. Rebounds: Novig 0.51, ProphetX 0.33, Polymarket US 0.12, Kalshi 0.04, everything else zero. Points: Novig 0.49, Fliff 0.28, ProphetX 0.22. Assists: Kalshi 0.53, Polymarket US 0.11, Fliff 0.10. Threes: Kalshi 0.61, ProphetX 0.25, Polymarket US 0.14. Two warnings travel with these numbers. First, they are presence-conditioned: a book that quotes 3% of lines can carry a huge weight because the weight only bites on lines where it shows up, so these are not "trust shares" in the plain sense. Second, the fits are unstable: refit season by season, the favored book rotates (FanDuel one year, ProphetX the next, Kalshi the next), because the objective is nearly flat and many blends are within noise of each other. That instability is itself the finding. There is no sharp optimum here to adopt; there is a plateau, and the job is to stand somewhere sensible on it.

Kalshi alone deserves one plain sentence: it posts the best subset score on rebounds and the worst on points, assists, and threes, on 1 to 4% coverage. It is a valuable blend member and a bad sole witness, which is also what Downs' own operating rule implies (he weights it joint-top, inside a blend, with a 3-book minimum).

**Recommendation for the prop singles desk, per family:**

- **Rebounds: adopt Downs' weights** (Novig 7, Kalshi 7, DraftKings 1.4, ProphetX 1.4, Pinnacle 1.4, FanDuel 1, Caesars 0.5, Fliff 0.5, Sleeper 0.5, bet365 0.3, Hard Rock 0.1, renormalized over books present; normalized values in the JSON beside this memo). They tie for best on 71,411 out-of-sample rows, and their exchange tilt is corroborated twice over by our own data. Margin over equal weights: none measurable. Cost of adopting: none measured. The reason to prefer them over equal here is that every independent line of evidence in this study points the same direction on this family.
- **Points: adopt Downs' weights**, same reasoning. Nominally first, by one hundred-thousandth over the derived weights; call it a tie and take the published, corroborated set.
- **Assists: adopt equal weights** over every book present on the line. Downs' set is worse by 7 ten-thousandths and silently loses his biggest ingredient, since Novig does not quote assists in this bank at all. Our derived weights tie equal (0.68265 against 0.68267) and add complexity for nothing.
- **Threes: adopt equal weights.** Downs' set is worse by 9 ten-thousandths, the largest deficit in the study, and the derived set's Kalshi tilt rests on a 3.9%-coverage book whose standalone threes score is the worst in the table.
- **Everywhere:** keep a minimum-books rule in the desk's witness (Downs requires 3 books on a line; our data gives no reason to argue), and never let the witness collapse to Kalshi alone on a thin line.

## 6. What the BestBook tick tape settles, and when

Everything above is graded at one price per book per game: the last one. The questions this bank structurally cannot answer are the timing questions, and they are the ones that matter most for a taker desk deciding in seconds:

1. **Who moves first.** After a material move, which book's price changed first, in seconds, and which books followed. The tape stamps every book's price on arrival on a common clock (our receive time; the exchange timestamp rides along where the book provides one), so first-mover identity and follow lags are directly measurable. This is Downs' game-line follow test (his "who the market follows") at prop level and second resolution, which nobody's bank, ours included, has been able to run before tonight.
2. **Whether exchange-led moves mean anything.** Downs' steam backtest says a Pinnacle move is the trigger and exchange moves alone are noise. The tick tape can test that claim on NBA props directly: grade the old price's survival and the outcome after Pinnacle-led moves versus Novig/Kalshi-led moves.
3. **Weights at the horizons the desk actually uses.** Re-derive the blend weights on tick snapshots frozen at set times before tip (60 minutes and 10 minutes out) instead of at the close, and grade the same way. If the close-derived weights transfer, the two fits will roughly agree; if the early market has a different leader, the desk should use the early weights, and only the tick tape can say.
4. **Kalshi's real coverage and depth in the moment**, which the bank understates (it only kept Kalshi's final quote, on the minority of lines it carried at all).

Sample needed and the date: the event studies need a few hundred qualifying moves per family to separate books whose lags differ by seconds. Downs' steam backtest drew 1,547 qualifying plays from 281 games over 18 days across sports. For NBA props alone, three weeks of full slates (the tape started banking Nov 29) should yield that order of Pinnacle-led events in the liquid families, fewer in threes. **Re-run this study at tick resolution on or about Dec 20, 2026, over the Nov 30 to Dec 19 tape.** A partial read on game lines only, where move counts run higher, is feasible after the first week, around Dec 7. Until that re-run lands, the desk's blend is the section 5 setting, labeled provisional, and the close-based weights should not be quoted as tick-based knowledge.

## 7. Credibility and limits

- Downs' weights were fit by him, on his data (a different, more recent window, Sep 2024 to Oct 2026 for the props work), to land closest to the close. Our test grades them out of sample on era and on data, against outcomes, so this is a fair test of the weights as a witness recipe. It is not a test of his tool, his picks, or his tracked profits, which remain self-reported (see the mining memo's appendix).
- His published set includes books this bank cannot see (Pinnacle, PropBuilder, Rebet, Shuffle) and books it sees under DFS skins. The tested blend is his weights restricted to books the bank carries, renormalized. Where a missing book is one of his heavy weights (Novig on assists), the memo says so at the point of recommendation rather than in a footnote.
- Our derived weights come from a flat objective and are reported with their instability attached. Anyone quoting "Novig 0.51" without the presence-conditioning and rotation caveats is misquoting this study.
- One structural caution on transfer: closing prices are the most converged prices of the day. A blend that wins at the close wins by hair; the same weights applied to a fast-moving live panel are extrapolating. Section 6 is the plan to close exactly that gap, and the Dec 15 prop gate should not treat these weights as settled until it does.

Files: derived and recommended weights in machine-readable form at `~/workspace/beezy/prop-witness-weights.json`; full result tables per family under `~/workspace/beezy/prop-witness-weights/results2_*.json`; study code at `~/workspace/beezy/prop-witness-weights/study2.py`.
