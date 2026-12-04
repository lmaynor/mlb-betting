# OSS profile review — github.com/davidsasser (Nov 11, 2026)

Luc's question: "This guy seems good. Any of his repos help us?"

**Overall verdict: No. Nothing on this profile clears beezy's bar or plugs into a named gap. Two repos earn READ ONLY as honest, current sports-analytics work with one small negative-result filing between them; the other 30 are SKIP. There is also a hard constraint: not one of his repos carries a license (the single MIT repo is a fork of someone else's event repo), so no code reuse would be permitted even if something had fit.**

Method: full profile + repo inventory via the GitHub API; READMEs, file trees, scraper targets, and the Big Data Bowl notebook's cells and stored outputs read directly. Read only; nothing executed, nothing copied.

## 1. Who he appears to be (inference from public material only)

David Sasser. GitHub account since February 2019, 32 public repos, 19 followers, no bio/company/location published. The repo trail reads as: coursework and tutorial projects in 2019–2020 (Kaggle Titanic, Google Landmark Recognition, urban sound classification, a chess AI, class projects), then small web apps and freelance-style site work in 2021–2023 (workout trackers, a wrestling production company's site, a student registry), then a return to sports analytics as the serious thread: an NFL totals attempt in 2020, baseball apps in 2022, a baseball computer-vision project (pitch-vision) as his most substantial recent build, and an NFL Big Data Bowl 2026 analytics entry in December 2025. His NFLTotalModel README says he got hired a week into that 2020 project, consistent with a working software/data practitioner who does sports analytics as a committed side practice.

Craft assessment: Luc's eye is not wrong. The work is tidy, the READMEs are clear, and he grades himself honestly twice in public: NFLTotalModel's README admits the project was never finished, and the Big Data Bowl notebook publishes its own null result (below). What the profile does not contain, anywhere, is market-relative measurement. No repo compares a prediction to a price, a closing line, a consensus, or a book. By beezy's screening bar, that is the whole ballgame, and none of his work plays it.

## 2. Complete repo inventory

All 32 repos. License is "None" (no LICENSE file) for every repo except the one fork noted. Stars as shown by the API.

| Repo | What it is | Lang | Last push | Stars | License |
|---|---|---|---|---|---|
| NFL-BIG-DATA-BOWL-2026 | Kaggle Big Data Bowl 2026 analytics notebook (receiver separation from player-tracking data) + the full committed competition dataset (~900 MB of 2023 weekly tracking CSVs) | Jupyter | Dec 2025 | 2 | None |
| pitch-vision | Baseball ball detection + trajectory tracking from broadcast video: fine-tuned YOLO + Kalman filter, clips from Baseball Savant | Python | Sep 2026 | 4 | None |
| pomodoro-app | Pomodoro timer app | JS | Feb 2026 | 1 | None |
| spring-boot-react-student-registry | Tutorial-style student registry app | JS | Jan 2023 | 0 | None |
| mern-workout-tracker | MERN workout tracker | JS | Feb 2023 | 0 | None |
| socket-io-project | Socket.io demo | JS | Jan 2023 | 0 | None |
| TechEventsAPI | REST API tutorial | TS | Jan 2023 | 0 | None |
| PowerbombProductions | Node/Express website for a wrestling production company (Dockerfile, Heroku Procfile) | JS | Dec 2022 | 0 | None |
| SasserBot | Small JS bot (index.js + env template) | JS | Dec 2022 | 0 | None |
| weather-app | Weather app | JS | Dec 2022 | 0 | None |
| MLBApp | Flask app displaying static Ohtani batting/pitching + Savant CSVs | HTML | Apr 2022 | 0 | None |
| CollegeBaseballApp | College baseball web app (data + site app) | Python | Jan 2022 | 1 | None |
| Herbarium | Kaggle Herbarium plant-classification notebook | Jupyter | May 2021 | 0 | None |
| MosaicGenerator | Photo mosaic generator | Python | May 2021 | 0 | None |
| NFLTotalModel | NFL game-total prediction attempt: scrapers + data cleaning only, no finished model (README says so) | Python | Oct 2020 | 0 | None |
| sasser-portfolio | Portfolio site | Handlebars | Sep 2020 | 0 | None |
| urban-sound-classification | Kaggle urban sound classification | Jupyter | Sep 2020 | 0 | None |
| chess-ai | Chess AI exercise | JS | Sep 2020 | 0 | None |
| GoogleLandmarkRecognition2020 | Kaggle landmark recognition | Python | Sep 2020 | 0 | None |
| study-site | Study site project | Python | Aug 2020 | 0 | None |
| KaggleTitanicChallenge | Titanic tutorial | Python | Aug 2020 | 0 | None |
| node-express-postgres-boilerplate | Boilerplate | JS | Aug 2020 | 0 | None |
| GoogleLandmarkRetrieval2020 | Kaggle landmark retrieval | Python | Jul 2020 | 0 | None |
| ml-demo | ML demo | Python | Jul 2020 | 0 | None |
| CodeWithFriends-Spring2020 | FORK of a community event repo, not his project | JS | May 2020 | 0 | MIT (upstream) |
| weight_tracker_app | Weight tracker page | HTML | Apr 2020 | 0 | None |
| MachineLearningStockMarket | Single-file stock ML exercise | Python | Dec 2019 | 0 | None |
| davidsasser.github.io | GitHub Pages site | HTML | Dec 2019 | 0 | None |
| BettingModel | 2019 scrapers only: NFL/NBA lines from classic.sportsbookreview.com odds pages, stats from basketball-reference and pro-football-reference; no model, no output dataset | Python | Dec 2019 | 0 | None |
| DjangoTutorial | Tutorial | Python | Sep 2019 | 0 | None |
| CS4402Project | Class database project | SQLPL | Apr 2019 | 2 | None |
| SoftwareEngineeringProject | Class project | JS | Apr 2019 | 0 | None |

## 3. Per-repo verdicts (sports/data-relevant repos individually; the rest grouped)

- **NFL-BIG-DATA-BOWL-2026 — READ ONLY.** A single exploratory notebook over the Kaggle Big Data Bowl 2026 tracking data (2023 season). It builds a receiver separation-change metric (nearest-defender and average separation at ball release vs at catch, per play, n = 12,966 pass plays), summarizes it by pass result, and ranks QBs on it. It is honest work: his own t-test shows the metric does not separate completions from incompletions (complete mean −0.80 vs incomplete −0.85; t = 1.18, p = 0.24). No predictive model, no held-out scoring, no market comparison of any kind. The ~900 MB of committed CSVs are Kaggle's competition files, not his data product; anyone can pull the same set from the competition directly.
- **pitch-vision — READ ONLY.** The best-engineered repo on the profile: stratified frame sampling from Baseball Savant broadcast clips, Roboflow labeling, a fine-tuned YOLO ball detector (reported mAP50 0.94, mAP50-95 0.66), and Kalman-filter trajectory linking with speed/arc overlay. Real computer-vision craft aimed at a genuinely hard target (small, fast, motion-blurred). Zero betting content: no prices, no outcomes graded, no comparison to Statcast.
- **BettingModel — SKIP.** Three 2019 beginner scrapers: NFL/NBA lines from classic.sportsbookreview.com odds pages, stats from basketball-reference and pro-football-reference. The SBR classic odds format is long retired, the reference-stat sites are covered through better channels (nflverse for PFR-derived data), historical lines are already banked from stronger sources (BettingPros partitions, Kaggle closing-odds archives), and the scrapers bank no dataset and feed no model.
- **NFLTotalModel — SKIP.** By its own README, unfinished: scraping and cleaning scripts for an NFL totals model that was never built. No predictions, no line comparison, nothing to grade.
- **MLBApp — SKIP.** A 2022 Flask display app over three static CSVs (Ohtani batting/pitching, Savant data). No modeling.
- **CollegeBaseballApp — SKIP.** A 2022 college baseball display app. No modeling or market content evidenced.
- **MachineLearningStockMarket — SKIP.** A single-file 2019 stock-prediction exercise; not sports, no results vs any benchmark.
- **SasserBot, PowerbombProductions — SKIP.** A small personal bot and a client website. Not data work.
- **The remaining 22 repos — SKIP.** Coursework, tutorials, boilerplates, and small CRUD/timer/weather apps from 2019–2023, plus his portfolio and Pages site. None touches sports data, odds, or modeling beyond tutorial level.

## 4. What rises above SKIP, and its evidence grade

Two READ ONLY items, one filing total:

1. **A measured negative on tracking-derived separation features (from NFL-BIG-DATA-BOWL-2026).** Filing: receiver separation *change* between release and catch, as he computes it, carries no signal about completion (p = 0.24 on ~13k plays, his own test). If beezy's NFL rebuild ever evaluates Big Data Bowl tracking features for prop modeling, this specific feature family starts with a documented null against it, and effort belongs on separation *at release* or route/context features instead. Evidence grade: descriptive with an honest inferential test, large n, no market benchmark, so it grades as a feature-screening note only, not an edge claim in either direction about prices. Where it plugs in: the NFL props rebuild measurement backlog, which is itself in a holdout posture, so this is a note for a dormant file, not an action.
2. **pitch-vision as a technique reference (no adoption).** Stratified frame sampling for labeling a small fast object, plus Kalman linking of per-frame detections, is a clean pattern for extracting ball trajectory from broadcast video. Its only conceivable beezy use is a market we do not operate: deriving pitch location/trajectory where Statcast does not exist (college, minors). Our MLB pipeline consumes Statcast directly, the first-pitch outcomes work from Nov 11 already derives pitch-1 result and velocity from Statcast, and no named gap asks for video-derived data. Evidence grade: engineering quality only (self-reported detection metrics, no external validation). Nothing to do with it today.

Named-gap check, explicitly: ESPN NHL fetcher (nothing NHL anywhere on the profile); timestamped UFC odds banking (no UFC, no odds banking of any kind); NCAAB line sources (no basketball lines; the one basketball repo scrapes basketball-reference stats); first-basket/first-TD price banking (no novelty-market or book-price code anywhere). Zero for four.

## 5. Answer to Luc's question

He is a capable, honest hobbyist-grade sports analytics practitioner, and the two current projects (Big Data Bowl notebook, pitch-vision) are legitimately well made. But nothing here helps us. There is no odds data we lack, no measured result that survives the bar (no repo on the profile ever compares anything to a market), no estimator we need, and no infrastructure that maps to a live gap. The single portable item is a negative: his own test showing release-to-catch separation change does not predict completions, filed to the NFL measurement backlog. And because none of his repos carries a license, even a useful snippet would have been ideas-only. Recommendation: no follow-up, no watch on the profile; if his Big Data Bowl work later publishes a scored model or a tracking-feature result with held-out numbers, it would merit a fresh look on that evidence alone.
