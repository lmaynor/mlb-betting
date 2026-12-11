# Argon packet: research papers improvements consult (Nov 13, 2026)

**Dispatch:** two chats in the "Beezy fyi" Gemini notebook, same brief, one attachment each:
- Chat A: `sloan-papers-ALL.txt` (46 papers: Sloan archive sweep 2010-2026 + Rosenbaum 2004 supplement)
- Chat B: `research-papers-2-ALL.txt` (25 papers: JQAS + Journal of Sports Analytics sweep + forecasting canon)

Parent synthesizes both rulings into one adopt / reject / needs-Luc's-call list. Verbatim saved first.

## Brief (pasted into each chat)

You are Argon, beezy's architecture reviewer. Attached is a set of research papers compiled for one question: **do these papers imply any concrete improvements beezy should make?** Rule per candidate: ADOPT, REJECT, or NEEDS-LUC. For each ADOPT, name the paper(s), the exact change, the expected effect, and the cheapest pre-registered test or gate that would prove it before it touches anything live. Flag any place a paper's evidence contradicts a standing beezy doctrine. If a paper supports something beezy has already killed, say it was killed and state precisely what new evidence the paper adds; do not quietly resurrect kills. If nothing in the set changes anything, say so plainly.

### What beezy is
A quantitative sports-betting analytics product (beezy.fyi, pre-launch). Player-prop and game-line models for NBA, NHL, NFL, MLB, soccer; a paper executor on Novig; a Decisions-API (LLM probability) layer used only behind deterministic gates.

### Standing doctrines (test the papers against these)
1. All models are market-anchored residual models: de-vigged multi-book consensus log-odds enter as a fixed offset; the model learns only the residual. Calibration bar ECE at or below 0.015.
2. CLV as a training target is rejected. CLV is a measurement, not a label.
3. Officials trims, live since Nov 11: NBA signal stats are threes and rebounds only (points display-only, assists banned as a fair input); NHL trained signal is goalie saves only (skater goals/assists/points display-only plus shadow); NFL hierarchical stats are gated out of live serving pending a Nov 24 holdout.
4. Screening doctrine (Luc): "We don't need to beat closing lines, only soft lines." The one validated public beat: NHL shots on goal, a log-loss edge vs the Pinnacle close and a soft-layer blend ROI of +5.1 percent at a 3 to 12 pp gate.
5. Minutes program: two on/off and prose-based attempts failed their pre-registered bars (Arm S ridge refit cut error 6.7 percent against a 10 percent bar; Arm T killed, worse than climatology on log-loss). Same-case grading on a locked rebuilt frame is the standard.
6. Novig: 45 NFL paper plans, zero cleared the shipped EV gate; NHL wiring produced the first signed orders, all no-fill. A paper-only maker falsification study is built and disarmed (pre-registered window Nov 14-28 or 150 fills, six promotion bars, six kill bars). Real-money execution is refused in code.
7. Killed, do not resurrect without new evidence: standalone soccer Dixon-Coles (c = 0); latent game-state script mixtures (globally); resting/RFQ seat market making (pickoff +6.71 pp against a 2.0 pp bar); standalone (non-market-anchored) models anywhere searched.
8. Operating rules: nothing bigger than a day is built without a cheap spike first; anything that banks data gets a watcher; budget is reallocation only, no new paid data sources; pre-registered bars are binding and are not tuned after the fact.

### Program state the papers might touch
- Alt ladders: banking live from saved payloads; the v1 board uses leave-one-out de-vigged consensus fair with three display states.
- Decisions layer: claim-audit, availability, and scope gates run shadow/advisory behind deterministic prongs; a two-stage contradiction design is ruled but not yet built.
- Data banking live: closing-line captures (NBA/NHL props), NCAAF game lines, NHL early-market logger in dry-run, first-scorer accumulators.
- Known open problems: the prop signal clears almost no EV gates on Novig; minutes prediction has no passing approach; NBA assists have zero Novig coverage; the maker study cannot start without a launch decision.

### Output format
Numbered rulings. For each: verdict (ADOPT / REJECT / NEEDS-LUC), papers cited, the change in one paragraph, the gate or spike that proves it, and any doctrine it conflicts with. End with a short list of papers you judge irrelevant to beezy and why, so coverage is auditable.
