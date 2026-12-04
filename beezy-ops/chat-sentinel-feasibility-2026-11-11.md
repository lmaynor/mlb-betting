# Kalshi Chat-Sentinel Prototype: Feasibility Recon

Date: Nov 11, 2026. Evidence only, no build. Sources: Kalshi official docs (docs.kalshi.com, full-text corpus), the lmaynor/mlb-betting repo, Luc's build specs and memory record, the thatdataguy14 Substack post (Nov 7, 2026), and independent Jev write-ups.

## Verdict: PROTOTYPE PATH CLEAR WITH STUBS

The funnel (scoping, prefilter, lexicon, voting, alert log, replay harness) is buildable now from parts already in the repo. Two named stubs:

1. **Classifier = stub until Luc confirms a credential.** No Jev or xAI client code, API key, or working adapter exists anywhere in the repo, this workspace, or this VM. The prototype defines the classifier as a typed adapter interface with a deterministic stub behind it; the real adapter drops in the moment Luc says which credential he holds (TypeSafe API key, xAI key, or neither yet).
2. **Chat ingest = fixture-driven until the endpoint is captured.** Kalshi event chat is NOT part of the official API (proven below). It rides an undocumented frontend endpoint. The Substack author found it via browser inspect-element and ran it at 600-room scale, so capture is a known-solvable recon step (one short live-site network inspection), but it has not been done yet and the exact host/path/protocol is not in any public source found.

One risk flag for Luc's eyes before any production ingest runs: chat is website content, and Kalshi's Data Terms of Use on their face bar automated scraping and text-and-data mining of website content without prior written permission. Flagged in Part A.5, not resolved.

---

## Part A: How Kalshi event chat is accessed

### A.1 Chat is not in the official API

Full-text search of the complete official documentation corpus (docs.kalshi.com `llms-full.txt`, 614 KB, every documented page) returns **zero** occurrences of "chat", "social", or "comment". The complete documented WebSocket channel list is:

- Market data: `orderbook_delta`, `ticker`, `trade`, `market_lifecycle_v2`, `multivariate_market_lifecycle`, `multivariate`
- Benchmarks: CF Benchmarks value feed (two variants), Pyth value feed
- Private: `fill` (user fills), `market_positions`, `user_orders`, `order_group_updates`
- `communications`: RFQ and quote notifications only (requires authentication)

There is no chat channel and no chat REST endpoint in the Trade API. The event-page chat is a website/app product feature served by Kalshi's frontend stack, outside the documented API surface.

### A.2 How the author actually did it

From the Substack post itself:

- Access method: "With a little help from 'inspect element,' I managed to pull the full chat histories" for past events. Chat history is therefore retrievable from whatever internal endpoint the event page uses; he lined messages up against the order book by timestamp and built a replay page, which means messages carry timestamps and stable event/room identity.
- Live scale: "Roughly 350 tennis chat rooms with activity in a single day," "Approximately 120,000 chat messages," and "The ability to monitor **600 rooms on a single WebSocket** before running into API consumption issues."

So the live feed is a WebSocket on the frontend side (not the Trade API WS), room-scoped per event, and one connection carries hundreds of rooms. The article names no host, path, message schema, or auth mechanism, and no other public source found names them either. Capturing them requires inspecting the live event page's network traffic, the same step the author took.

### A.3 Repo reuse inventory (lmaynor/mlb-betting)

Chat code: **none.** A grep for chat/social across `ev/`, `mlb/execution/`, and the RFQ daemon returns nothing.

Reusable adjacent parts (all in the rfqmatch worktree, same code on main):

- `mlb/execution/kalshi/rfq_client.py`, `KalshiRFQStream`: a production-quality authenticated WebSocket consumer. Signed handshake via `ws_headers(key_id, private_key)`, subscribe-command pattern, exponential-backoff reconnect, ping handling, lazy `websockets` import, injectable transport for tests. Currently subscribed to the `communications` channel; the connection/reconnect/tape plumbing is the template a chat client would copy, though the chat protocol itself is different and undocumented.
- `mlb/execution/kalshi/client.py`: signed REST client with demo and production-readonly environments; the readonly client refuses every non-GET before the network.
- `scripts/kalshi_rfq_daemon.py`: record / shadow / live modes. Record mode already tapes a live stream plus would-be decisions to per-day jsonl (`RFQTape` in `mlb/execution/kalshi/rfq_maker.py`), and `scripts/kalshi_rfq_replay.py` replays tapes offline. This record-then-replay pattern is exactly what the sentinel's measurement harness needs.
- The daemon already supports `--hot-games-file`: a JSON list of game keys flagged by an external feed, which trips the pricer's last-look shield for those games. That is the pre-built socket a sentinel alert would eventually plug into (prototype stops at producing alerts; wiring is a separate decision).
- WS hosts in code: `wss://external-api-ws.demo.kalshi.co/trade-api/ws/v2` and `wss://external-api-ws.kalshi.com/trade-api/ws/v2`, matching current docs.

### A.4 Auth requirements

- Trade API WebSocket: authentication is required during the handshake (signed API-key headers) even for channels carrying public market data. Credentials are environment-specific: demo keys only work on demo hosts, production keys only on production hosts.
- Chat: not documented anywhere. The event page serves chat to web users, so a logged-in member web session is the likely requirement. The demo environment has no meaningful chat (no real crowd). Any live sentinel therefore runs against production web infrastructure with Luc's member session, which is also why the terms flag in A.5 attaches to Luc's account, not to an API key.

### A.5 Rate and connection limits

- Official API (documented, for the Trade API only): concurrent WebSocket connections per user: 200 (Basic/Advanced/Expert), 500 (Premier), 750 (Paragon), 1,000 (Prime/Prestige). REST is token-bucket based (default 10 tokens per request, separate Read/Write budgets per tier).
- Chat: no published limits. The only figure on record is the author's empirical one: ~600 rooms per WebSocket before "API consumption issues." Whether the constraint is rooms, messages/sec, or connections is unknown until capture.

### A.6 Terms risk (flagged, not resolved)

Two different term sets govern two different surfaces, and chat falls on the exposed one:

1. **Kalshi Developer Agreement (API)**, Section 3 as reported by Turbine's review and sportsapis.dev's summary: API use is "expressly limited to facilitating a member's own trading on the Exchange; all other usages are disallowed." It also bars caching, aggregating, or storing API data for other uses and redistribution without written authorization. The sentinel's purpose (defensive alerts for our own quoting/pricing) sits inside the named permitted purpose, but the sentinel does not consume API data for chat at all, so this agreement neither clearly covers nor clearly bars it.
2. **Kalshi Data Terms of Use (website)**, primary text at kalshi-public-docs.s3.amazonaws.com: website content is for personal, non-commercial use; the terms expressly prohibit "scripts, software, spiders, robots... or other technology to navigate, access, copy in bulk, retrieve, harvest, index, search or analyze any portion of the Website" and prohibit scraping, systematic retrieval, and text and data mining without prior written permission. Event chat is website content. Automated chat consumption via the frontend endpoint is, on the face of these terms, the prohibited pattern. Mitigating facts (not a clearance): internal use only, alerts tied to own-account risk, no redistribution, no republication of chat content on beezy.fyi, and the data is never sold. The author of the Substack post did it openly and published; that is not a permission.

**Recommendation embedded in the flag:** build and measure the prototype against captured fixtures and replay first (no standing production ingest), and put the terms question to Luc explicitly before any always-on production chat consumption.

---

## Part B: How Jev is invoked in Luc's stack

### B.1 Two layers share the name, and they must not be conflated

**Layer 1: TypeSafe AI's Jev (the real product).** A hosted commercial "System One" decision model, early access since Sep 15, 2026. Independent write-ups (Dopebase explainer, Eden AI, Flurry Lab's deep dive) agree on the contract:

- One decision endpoint: `POST /v1/systemone` (Eden AI also exposes Jev at `POST /v3/alpha/decisions`). API key from console.typesafe.ai, held as `TYPESAFE_API_KEY`.
- Request = a shared `state` (text, JSON, or array) plus named `questions`. Three question types: **Choice** (one of up to 255 declared options, probability per option), **Score** (ordered rubric of 2–10 levels, probability-weighted), **Noul** (yes/no probability). Multiple questions are evaluated in parallel against the same state in one call.
- Response = typed answers with calibrated probabilities and confidence. Jev generates no text; the answer space is enumerated in the request, so there is nothing to parse and no schema-failure mode.
- Pricing: **$0.042 per million input tokens, output unbilled.** TypeSafe's cookbook example: 13 questions over a ~54k-character document cost $0.000497 and took 0.27 s.
- Latency: TypeSafe's workflow benchmarks claim 70–500 ms end-to-end. One independent measurement on record (Hassan El Mghari, Sep 2026): 1,018 papers classified into 24 topics for **$0.08 total, 256 ms median end-to-end per paper**.

**Layer 2: the "Jev" stage in Luc's own build specs.** Luc's two Claude-ready specs (Tax Lien Detector and Liquidation Manifest Detector, Sep 2026, in `~/workspace/your_files/`) implement the classifier stage through an **xAI-compatible adapter**:

- Liquidation spec: "Use the user's Jev/xAI adapter. Keep the model name in configuration as `JEV_MODEL`; do not couple business logic to a specific xAI model. Use temperature `0`, JSON schema enforcement, retries only for transport or schema failures, and batches of up to 20 lines." Assumption register: "Jev is accessible through an xAI-compatible API wrapper and will be used only for classification." Secrets: `XAI_API_KEY` in Google Secret Manager. Cost estimate: "well under $1 per sweep" at xAI short-context rates.
- Tax Lien spec, Section 8: pinned xAI model ID, temperature 0, system + user prompt templates, strict JSON schema output (`jev_tax_text_v1`), roughly 1,500 input / 250 output tokens per item, sha256 cache keyed on `prompt_version + normalized_text + model_id`, one schema-repair retry then quarantine. Role boundary, stated in both specs: the classifier receives text only, never numbers that would let it make the economic decision.
- Luc's standing direction (Sep 21, 2026): **Jev acts purely as a classifier, not as an autonomous decision-maker**; prior Jev performance was poor and token cost bogged the system down. The prefilter-first funnel is his own stated remedy, and it matches this prototype's design.

### B.2 What exists in code today: nothing

- No Jev client, TypeSafe client, or xAI client exists in the mlb-betting repo, the beezy workspace, or anywhere on this VM (grep clean for jev/typesafe/xai client code; the only code-adjacent hits are design docs).
- The repo's Kalshi auto-execution design (`docs/designs/kalshi_auto_execution.md`) explicitly lists the "Jev/Gemini scanner" under **NOT used**, and notes the market-maker repo it references is TypeScript on Luc's laptop (launchd). That repo is not on this VM.
- The weather-bot goal (`~/workspace/goals/kalshi-weather-trading-bot/`) contains only its GOAL.md on this VM; the "fast Jev quoting loop" is a design framing from Sep 17, 2026 (borrowed from the two-loop pattern in @yugshende's reply to the jev-trader announcement), not a built system.
- Neither spec'd project (tax lien, liquidation) was built; their `XAI_API_KEY` Secret Manager entries are spec text, not provisioned secrets. No TypeSafe early-access status, TypeSafe key, or xAI key for Luc is on record anywhere in memory or the workspace.

**Plain statement:** from this VM, stage 3 cannot be wired today. Whether Luc personally holds a TypeSafe key or an xAI key is his fact to confirm. The prototype must therefore treat the classifier as an adapter interface with a stub behind it. This is a stub, not a blocker: stages 0–2 and 4–6 are fully buildable and measurable with the stub, and the adapter contract (below) is identical for the stub, the TypeSafe endpoint, and Luc's xAI-wrapper pattern, so swapping in the real classifier later touches one module.

### B.3 The concrete classification call the sentinel would make

Both layers agree in shape, which is why the adapter works:

- **Input (state):** compact text only. The flagged message plus the ~15 messages immediately preceding it in the same room, plus minimal game context (sport, matchup, score/clock if known). No prices, no positions, no instructions to decide anything economic.
- **Questions in one call:**
  - Choice `report_type`: observing / questioning / other (the author's taxonomy, which his false-positive results validate).
  - Noul per anomaly class: `scratch_or_inactive_reported`, `injury_reported`, `starter_or_goalie_change_reported`, `weather_stoppage_reported`, `scoring_dispute_reported` — each returns a probability.
  - Optional Score `specificity`: 0–1 rubric (named player + concrete event vs vague).
- **Output:** typed probabilities, consumed by the voting layer as weights. No prose, nothing to parse (TypeSafe), or schema-validated JSON with one repair retry (xAI pattern).
- **Cost/latency envelope:** at TypeSafe list prices a ~1,000-token state costs ~$0.00004; a few thousand lexicon survivors per day is pennies per day. Latency 70–500 ms claimed, 256 ms median independently measured — comfortably inside the author's ~1 s Haiku round-trip budget, and the sentinel's alert path is seconds-tolerant (defense, not a latency race).

---

## Scoped prototype definition (what the evidence supports)

Defense-first: the sentinel watches games our prices touch and produces graded alerts; it never trades, never quotes, and (in prototype) never feeds the pricer automatically.

- **Stage 0, room scoping.** Rooms only for events whose markets we price: NBA/NHL/NFL game and prop events present in the fair book / RFQ coverage set. Room list derived from the repo's existing Kalshi event mapping, refreshed off market lifecycle. Deliberately narrow: tens of rooms on a game night, not the author's 600-room tennis firehose.
- **Stage 1, ingest.** Chat WebSocket client patterned on `KalshiRFQStream` (reconnect with backoff, receive timestamps, lazy ws import). **Everything is taped raw to per-day jsonl** in the `RFQTape` pattern. The tape is the asset: it makes the whole funnel replayable and measurable. Until the endpoint capture lands, ingest runs on captured fixtures.
- **Stage 2, prefilter (deterministic, free).** Dedupe and near-duplicate suppression; per-user rate cap; junk/reaction lexicon and length/entropy screens killing the "wtf / no way / let's go" class; **reaction-velocity tally** per room (junk-class message rate vs trailing baseline) kept as a Stage-1.5 trigger that fast-tracks the room's surviving messages. Every stage must cut volume by roughly an order of magnitude before any paid inference runs.
- **Stage 3, keyword lexicon v1 (per sport, versioned).** NBA: late scratch, "ruled out", ankle/knee/hamstring, "limping", "locker room", minutes restriction. NHL: "goalie change", "backup in", "pulled", scratch, injury terms. NFL: inactive, "carted", "locker room", lightning/weather delay, "under review" scoring disputes. Cross-sport: "wrong score", "overturned", "ground rule", delay/suspended/postponed. Lexicon misses are the known failure mode; the lexicon is reviewed against settled anomalies after each grading run.
- **Stage 4, classifier adapter (stub first).** Typed interface per B.3. Stub = lexicon-weighted heuristic returning the same Choice/Noul probability shape, so the voting and grading machinery is exercised end to end. Real adapter (TypeSafe `POST /v1/systemone`, or the xAI-compatible wrapper with `JEV_MODEL`, temperature 0, JSON schema, sha256 cache, one retry then quarantine) drops in when Luc confirms a credential.
- **Stage 5, corroboration voting.** Observing = 1.0 vote, Questioning = 0.5, unique users only, threshold 2.0 votes within 5 minutes per event + anomaly class. A reaction-velocity spike shortens the window but never fires an alert by itself. This is the stage that buys precision (the author's single-observation false-positive rate was ~1 in 6 matches; corroboration is what made his alerts usable).
- **Stage 6, alert log + replay harness.** Every alert logged with its full vote trail, message window, and stage timings. Replay mode runs the entire funnel over taped chat and grades alerts against settled-game ground truth that, unlike the author's tennis problem, **we already have**: official inactives/scratches, confirmed goalie starts, injury reports, weather delays, and scoring corrections from existing feeds. Output: precision/recall per anomaly class and alert latency vs the official feed's timestamp, which is the number that decides whether the sentinel earns its place in front of the last-look shield.
- **Explicitly out of scope for the prototype:** any trading or quoting action, automatic hot-game wiring into the pricer (the `--hot-games-file` socket exists; connecting it is a separate Argon/Luc decision), tennis or any sport we do not price, and republication of chat content anywhere public.

## Open items in order

1. Endpoint capture: one live-site network inspection to name the chat host/path/protocol and its auth (browser task; the author proves it is there).
2. Luc's credential answer for stage 4: TypeSafe key, xAI key, an OpenRouter key (see addendum), or stub-only for now.

---

## Addendum (Nov 11, 2026, from Luc's Sep 2026 feed-research notes in `~/workspace/feed/research/`)

Two facts that refine Part B without changing the verdict:

- At launch (Sep 15–17, 2026) Jev was **waitlisted** at typesafe.ai; Luc's own research note from Sep 17, 2026 concludes "the build should not assume API access yet." This corroborates B.2: there was never a confirmed TypeSafe key in the stack.
- **OpenRouter lists a versioned Jev model, `typesafe/jev-1.13`** (FAQ: released Sep 18, 2026), at the same $0.042 per million input tokens with output free, 32,000-token context, and an **OpenAI-compatible API**: calling Jev is a base-URL swap plus the model slug. Luc's Sep 18, 2026 research note flags this explicitly as "another route to Jev that does not go through TypeSafe's waitlisted console." So stage 4 has three adapter routes behind the same interface (TypeSafe direct, Luc's xAI-compatible wrapper pattern, OpenRouter), and the OpenRouter route is likely the fastest to un-block the stub if Luc holds or takes an OpenRouter key. Still no key of any kind is on record, so the stub stands until Luc answers.
3. Luc's call on the Data Terms flag (A.6) before any standing production ingest.
