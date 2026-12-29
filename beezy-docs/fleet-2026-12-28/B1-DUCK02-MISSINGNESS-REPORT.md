# B1: DUCK-02 / OPS-38 missingness audit (16.8% priced-frame defect)

Branch: beezy-ops/sonnet-fleet-b1-duck02-missingness (based on origin/beezy-ops/reference-docs-2026-12-27, sha 30553be0). Date of work: Dec 28, 2026. Worker: Sonnet 5.5.

## STATUS: PARTIAL / BLOCKED on the direct audit. Read this first.

The audit the MOD-15 ruling asked for (blocks frame 13,105 of 78,110 rungs; steals frame 13,724 of 81,442 rungs) CANNOT be run from this Mac. Those two frames (`nba_prices_blocks.parquet`, `nba_prices_steals.parquet`) live only on the VM/desktop. What I could do: run the same audit, with the same join code, on the one sibling priced frame that IS reachable (the double-double frame, mirrored in GCS). It is labeled PROXY throughout. It is real, counted evidence about the mechanism, but it is NOT a count on the blocks or steals frames, and nothing below should be quoted as a blocks or steals number.

### Premise contradictions and surprises (top of report, per contract)

1. **The two target frames are unreachable here.** Searched: this Mac (`find` for `nba_prices_*`, `player_game_repaired*`, `extract_run*.log` under /Users/lmaynor, ~/Desktop, ~/Downloads, ~/Documents, /private/tmp: none); GCS bucket `concrete-crow-445205-m4-mlb-data` (top-level listing, `BettingPros/`, `NBA/`, `OPS/`, `desktop-mirror/` recursively, globs `bettingpros*`, `*library*`, `refit*`, `backtest*`: nothing for blocks/steals; the bucket-wide `**/nba_prices_blocks*` glob timed out and was stopped, so that one search is INCOMPLETE). Only the double-double frame and its raw inputs are mirrored (`desktop-mirror/mod48-inputs/`, copied Dec 15).
2. **The registry's double-double join rate (91.9%) is a denominator error.** `beezy-ops/backtest-frame/EXTRACTION-REPORT.md` (and the OPS-38 row in `beezy-docs/WORKSTREAMS.md`, which repeats it) say DD joined 43,990 of 47,867 player-games = 91.9%. But in `extract_bp.py` (`run_nba`, lines ~440-475) `joined/ambiguous/unmatched` are counted over every closing-row player-game (43,990 + 1,736 + 7,760 = 53,486), while `player_games_priced` (47,867) counts only player-games that have a paired yes/no consensus. The frame itself has 39,380 joined of 47,867 = 82.3%, i.e. 8,487 missing = 17.7%. On its own denominator the loop gives 43,990 / 53,486 = 82.2%. So double-double has the SAME ~17-18% missingness as blocks (16.8%) and steals (16.9%), not 8.1%. For blocks and steals the two denominators nearly agree (blocks 63,607 + 2,506 + 10,343 = 76,456 vs 76,441; steals 64,272 + 2,533 + 10,429 = 77,234 vs 77,192), so their 83.2% / 83.3% stand. Not corrected anywhere in this item (no registry edit allowed); flagged for the parent.
3. **The ruling's hypothesis list is incomplete.** The MOD-15 ruling Q5(d) asks what share of the dropped rungs are "DNPs vs. unbridged rotation player names vs. missing box scores". On the proxy frame the largest single cause (52% of misses) is none of those: it is a team-tricode mismatch between the BettingPros library and the archive (NOR vs NOP, PHO vs PHX, UTH vs UTA). See section 3.
4. **Wording mismatch in the ruling.** The MOD-15 ruling says blocks rungs miss "duck_person_id or realized outcome"; the steals text says "no duck_person_id and no realized outcome". In code (`extract_bp.py` run_nba) `realized` is set only inside the same branch that sets `duck_person_id`, and both build lanes filter `duck_person_id.notna() & realized.notna()` (`beezy-ops/mod-blk-v1/code/build.py:478`, `mod-stl-v1/code/build.py:438`). So there is ONE missing condition (the join failed); "or" and "and" describe the same rows. Checked in code; the row counts themselves (13,105, 13,724) are UNPROVEN here because the frames are unreachable.
5. **99 possible wrong-player joins in the proxy frame** (0.25% of joined player-games). See section 5. Not part of the ask; surfaced because it contaminates any grade built on the frame.

## 1. Plain-language result

The blocks and steals priced frames drop about one rung in six because the step that attaches each BettingPros price line to a real player-game (the join in `extract_bp.py`) fails for about one player-game in six. I could not count that on the blocks or steals frames. I ran the identical join on the double-double frame, which has the same ~17% failure rate and is built by the same loop. There the failures are NOT random:

- About half (52%) are a bookkeeping mismatch: the library labels three teams NOR, PHO, UTH while the archive labels them NOP, PHX, UTA, so one side's players in every game involving those teams fail the team check.
- About a quarter (27%) are players who were priced but did not play (box score says DNP). These are arguably not a defect (the bet would be void), but they are missing from the frame.
- About 18% are same-surname collisions (two players with the same last name in the same game); the join refuses to guess.
- About 3% are other (name forms the join does not recognise, games with no match).
- Cutting across those: every Play-In and In-Season Tournament player-game is missing (248 of 248), because the archive does not appear to cover those games (these sit inside the categories above; they are not a separate bucket).

It is not random by team, month, or game type, and it is NOT driven by sportsbook. Because the loop is shared, the same causes are the leading hypothesis for blocks and steals, but that is UNPROVEN until the run sheet in section 7 is executed on the VM or desktop.

Decision needed from the parent/Luc: run the section 7 sheet on the desktop (one command per frame), then decide whether the frame gets rebuilt before MOD-50 / promotion work. This report makes no ruling and changes no code.

## 2. What was read and checked (inputs, hashes)

From git (docs branch base 30553be0): `beezy-docs/argon-rulings/2026-12-28-mod15-nba-blocks-NEON-RULING.md` (Q5(d)); `...mod28-nba-steals-v2-NEON-RULING.md` line 89; `...mod29-nba-blocks-v2-NEON-RULING.md` line 113; `beezy-ops/mod-blk-v1/BUILD-REPORT.md` lines 178 and 226; `beezy-ops/mod-stl-v1/BUILD-REPORT.md` lines 168 and 215; `beezy-ops/backtest-frame/EXTRACTION-REPORT.md`, `extract_bp.py`, `extraction_coverage_nba_{blocks,steals,double-double}.json`; `beezy-ops/refit-program/duck02/BUILD-REPORT.md`; registry rows OPS-38, BNK-16, MOD-15 (grep only).

The 16.8% claim's source: `mod-blk-v1/BUILD-REPORT.md` line 226 ("13,105 of 78,110 rungs (16.8%)"), 13,105 / 78,110 = 16.78%; steals `mod-stl-v1/BUILD-REPORT.md` line 215, 13,724 / 81,442 = 16.85%. Both repeat the frame sizes from `extraction_coverage_nba_{blocks,steals}.json` (78,110 and 81,442 rungs; 76,441 and 77,192 player-games). The rung-level missing counts (13,105 / 13,724) appear only in the BUILD-REPORTs (not in the coverage JSONs, which store player-game counts). UNPROVEN until the frames are read.

Proxy inputs, copied read-only from GCS `gs://concrete-crow-445205-m4-mlb-data/` into a scratch dir (not committed; sha256 below):

| File | Bucket path | sha256 |
|---|---|---|
| nba_prices_double_double.parquet | desktop-mirror/mod48-inputs/ | 61d2a292dc7b3f357378c42a325a1262618487517c2499993d9db2fa8509e27b |
| nba_prices_double_double_books.parquet | desktop-mirror/mod48-inputs/ | 8bea60e127c1898c13496e519a0372cd2e30c2d456304f512a705d149538f146 |
| player_game_repaired.parquet (DUCK-02) | desktop-mirror/mod48-inputs/ | 98e4c6ad33c2999a629f707854d9074716764bb0c52047599e1b771b10103918 |
| team_game.parquet | desktop-mirror/mod48-inputs/ | d6d754122b1125d522654e7ffa933e7bc26c4e96574096ef9fee44be14815737 |
| team_map.parquet | desktop-mirror/mod48-inputs/ | 96ac3ed6636c7b5b58243727df081f00b7224e9af32ac2f30c0ce0a1638bf157 |
| person_map.parquet | desktop-mirror/mod48-inputs/ | 7c80ba26a00ba169b001e8f51b6c77d6e9baa0fedbf3e79b04aea2d8379072cf |
| player_boxscores_master.csv (box score master, played flag) | NBA/ | a40e65736ef88b301a6f333cdc058f853af6376670fc8f0dcb4590b6c63b447b |

Frame identity: the mirrored DD frame has 51,555 rungs and 47,867 player-games, exactly the registry/EXTRACTION-REPORT sizes, dates 2022-10-18 to 2026-06-13. DUCK-02 mirror has 119,217 player-games over 5,565 games (the extraction report cites 112,345 over 5,255; a later vintage). Despite the vintage difference, my re-implementation of the extraction join reproduces the frame's join result with ZERO discordant player-games (39,380 joined in both; 1,497 ambiguous + 6,990 unmatched = the 8,487 missing). So the mirror is adequate for this frame.

## 3. Missingness decomposition, double-double PROXY frame (counts, numerator / denominator)

Frame: nba_prices_double_double, 2022-10-18 to 2026-06-13. Missing = `duck_person_id` null. Player-games (pg) 8,487 / 47,867 = 17.73%. Rungs 9,075 / 51,555 = 17.60%.

Method: replicate `run_nba()` join (date + normalized surname, team filter) against DUCK-02 mirror and team_game dates; re-run with the three tricode aliases; classify leftovers against the box score master (played flag), matching the master game by team pair and a +/-1 day window (master date minus ET date observed: +1 for 3,752 events, 0 for 1,225 events; 300 events matched more than one game in the window and were resolved by the modal shift; 573 pg had no master game).

| Cause (mutually exclusive, in this order) | Player-games | Share of 8,487 | Rungs | Share of 9,075 |
|---|---|---|---|---|
| 1. Tricode mismatch (recovered to a unique join when NOR->NOP, PHO->PHX, UTH->UTA is applied) | 4,418 | 52.06% | 4,643 | 51.16% |
| 2. Ambiguous: more than one same-surname candidate even after the alias | 1,505 | 17.73% | 1,601 | 17.64% |
| 3. Unmatched, box score says the player did not play (DNP) | 2,280 | 26.86% | 2,526 | 27.83% |
| 4. Unmatched, other (260 box score says played, 20 no master game, 4 not in master game) | 284 | 3.35% | 305 | 3.36% |
| Total missing | 8,487 | 100% | 9,075 | 100% |

Residual after the alias fix alone: 1,505 + 2,564 = 4,069 / 47,867 = 8.50% (the 2,564 unmatched split as DNP 2,280, played 260, no master game 20, not in master game 4). Of those 2,564, 2,280 (88.9%) are box-score DNPs.

Cause 1 evidence: team_map (DUCK-02's tricodes) uses NOP, PHX, UTA; the library uses NOR, PHO, UTH. The join's team filter checks the library's away/home tricodes against the archive tricode of each candidate, so the affected team's players never match while the opponent's players do. Observed: player-games in games involving NOR, PHO, or UTH miss at 5,088 / 8,921 = 57.03%; all other games 3,399 / 38,946 = 8.73% (chi-square 11,608, 1 dof, p effectively 0). Per-team miss rate (pg in any game involving the team): NOR 1,719/2,985 = 57.6%, PHO 1,931/3,234 = 59.7%, UTH 1,837/3,101 = 59.2%; every other team 7.9% (NYK) to 22.8% (OKC). After the alias, the three teams fall to 8.1%, 7.8%, 9.0%, in line with the rest.

## 4. Pattern by stratum (proxy frame; denominators in every cell)

Counts are player-games missing / player-games.

| Stratum | Cells | Test |
|---|---|---|
| Season (Aug-Jul start) | 2022: 1,666/10,397 (16.0%); 2023: 1,666/9,250 (18.0%); 2024: 2,232/12,039 (18.5%); 2025: 2,923/16,181 (18.1%) | chi-square 27.9, p = 4e-6 (small effect, structured) |
| Calendar month | Oct 441/2,942 (15.0%); Nov 1,421/8,270 (17.2%); Dec 1,243/7,154 (17.4%); Jan 1,512/8,195 (18.5%); Feb 1,148/5,907 (19.4%); Mar 1,529/8,623 (17.7%); Apr 1,077/5,109 (21.1%); May 109/1,446 (7.5%); Jun 7/221 (3.2%) | chi-square 206.6, 8 dof, p = 3e-40 |
| Game type (master season_type) | Regular Season 7,886/44,132 (17.9%); Playoffs 277/2,914 (9.5%); Play-In 225/225 (100%); In-Season Tournament 23/23 (100%); no master game 76/573 (13.3%) | p ~ 0 |
| Game involves NOR/PHO/UTH | 5,088/8,921 (57.0%) vs 3,399/38,946 (8.7%) | p ~ 0 |
| Book (missing pg attached to each independent book's quotes, book-quote rows) | BetMGM 14,046/78,971 (17.8%); DraftKings 6,707/38,802 (17.3%); BetRivers 4,297/25,999 (16.5%); theScore 3,879/21,564 (18.0%); Hard Rock 3,496/19,527 (17.9%); Caesars 1,936/12,241 (15.8%); ProphetX 715/4,725 (15.1%); Sleeper 587/3,672 (16.0%); FanDuel 220/1,358 (16.2%); Betr 84/702 (12.0%); PrizePicks 5/77 (6.5%) | roughly flat across books; not book-driven (no formal test; rows overlap across books) |
| Line rung (double-double: 0.5 or 1.0 artifact) | 0.5: 592/3,695 (16.0%); 1.0: 7,895/44,172 (17.9%) | chi-square 7.9, p = 0.005 (small) |
| Books paired per rung (1 / 2 / 3 / 4) | 3,682/19,925 (18.5%); 2,605/15,165 (17.2%); 2,175/12,551 (17.3%); 25/226 (11.1%) | small |
| K>=3 flag | false 6,287/35,090 (17.9%); true 2,200/12,777 (17.2%) | chi-square 3.1, p = 0.079 (not significant) |

After the tricode alias the residual rate still varies by month (April 704/5,109 = 13.8%; Oct 149/2,942 = 5.1%; chi-square 272.7, p = 3e-54) and by team (OKC 16.1%, ORL 13.3%, MEM 11.8% vs NYK 5.1%), which is the signature of DNP/rest and roster churn, not of a uniform random drop.

Random or structured? STRUCTURED on this frame. Not by book or K>=3; yes by team-tricode label, game type, month, and DNP status. UNPROVEN for blocks and steals (see section 7). Caveat on line band: the ruling asked for line bands; the double-double frame only has rungs 0.5 and 1.0, so the blocks/steals line-band cut (0.5/1.5/2.5...) is a section 7 item.

## 5. Ambiguity and possible wrong-player joins (proxy frame)

- Under the alias, 1,590 pg are ambiguous (the 1,505 above plus 85 that the unaliased join had matched uniquely). 1,011 have two or more same-surname candidates on one team (same-surname teammates); 579 have one per team. A full-first-name comparison using `person_map` full names would pick a unique candidate in 1,571 of 1,590 (98.8%). Evidence only; no fix proposed here.
- The 85 pg that the live frame calls "joined" but that become ambiguous once the alias is applied were unique only because the right player's team was failing the team check. They are possible wrong-person joins (the opponent's same-surname player).
- Separately, among the 39,380 joined pg, 99 (0.25%) have a library full name whose first initial differs from the DUCK-02 person's full name in `person_map` (examples: Giannis Antetokounmpo matched to Thanasis Antetokounmpo; Draymond Green to JaMychal Green; Keldon Johnson to Stanley Johnson; Robert Williams III to Grant Williams); 38 of these 99 are also in the 85-pg set above. DUCK-02's own report (Section 6) says same-surname teammates were merged into one archive person in places, so the cause may be the archive's identity merge rather than the join. Mechanism UNPROVEN; the 99 is a count of name disagreements, not of confirmed wrong joins. `duck02.player_name` is surname-only for 103,240 of 119,217 rows, so a first-name check needs `person_map` (1,394 persons; 59 DUCK-02 persons are not in it).

## 6. Upstream cause (what the evidence supports)

Identifiable on the proxy frame, in code:
- Source of missing rows: the BettingPros-to-DUCK-02 crosswalk in `beezy-ops/backtest-frame/extract_bp.py` `run_nba()` (join on ET date + `surname_norm`, team filter `duck_rec[i]["tri"] in (r.away, r.home)`; lines ~440-455). The comment says it "disambiguates by team-in-event", but both teams in the event pass that filter, so it cannot separate same-surname players across or within teams.
- Two upstream-data facts, not join bugs: DUCK-02 has rows only for players who appear in the event feed (DNPs have no archive row; DUCK-02 BUILD-REPORT Section 6 documents 2,157 played player-games with no distinct archive person), and the DUCK-02 game set excludes Play-In and In-Season Tournament games on the proxy frame (248 / 248 missing).
- Registry cross-link: the OPS-38 row ("EXTRACTION LANE COMPLETE") and BNK-16 row (DUCK-02) own the two sides of this crosswalk.

NOT identifiable here: the cause for blocks and steals specifically, and the per-team tricode source (`games.parquet`'s tricodes in `live-sniper-signals/nba/data/games.parquet`, which is on the VM). The exact replication of the frame (zero discordant rows) using `team_map` tricodes is strong indirect evidence that the extraction used the archive tricodes, but I did not read `games.parquet` itself.

## 7. BLOCKED part: exact spec and run sheet for the desktop/VM

Owner supplies (on the VM/desktop, per the extraction report paths under `/home/hatch/workspace/beezy`): `backtest-frame/nba_prices_blocks.parquet`, `nba_prices_blocks_books.parquet`, `nba_prices_steals.parquet`, `nba_prices_steals_books.parquet`; `refit-program/duck02/player_game_repaired.parquet`. From GCS (read-only): `desktop-mirror/mod48-inputs/{team_game,team_map,person_map}.parquet`, `NBA/player_boxscores_master.csv`.

Steps (owner or a VM worker; nothing is written back to the repo):
1. Make one directory D holding all of those files under their plain names (e.g. `nba_prices_blocks.parquet`, `nba_prices_blocks_books.parquet`, ..., `player_game_repaired.parquet`, `team_game.parquet`, `team_map.parquet`, `person_map.parquet`, and `box_master.csv` = a copy of `player_boxscores_master.csv`).
2. Save the script in the appendix as `b1_dd_audit.py` outside D. Needs pandas, pyarrow, scipy. Run `python -I b1_dd_audit.py D/ nba_prices_blocks > blocks_run.txt` and the same with `nba_prices_steals`, then run each twice and compare hashes of the outputs.
3. Sanity gates before trusting the output: the first lines must show `no duck_person_id` equal to 13,105 (blocks, of 78,110 rungs) and 13,724 (steals, of 81,442 rungs), and the REPLICATION crosstab must show zero discordant cells (frame-missing rows must be 100% ambiguous or unmatched; frame-present rows 100% joined). If either fails, STOP: the frame or duck02 vintage differs, report that instead of the decomposition.
4. Read: the CAUSE decomposition (player-games and rungs), the strata tables (season, month, game type, team, tricode-trap games, n_books, K>=3, line rung; blocks lines 0.5/1.5/2.5 appear in the `linev` table), per-book table, the 99-style wrong-join count, and the alias-flip count.
5. Open question to settle on those frames: do the same three teams (NOR/PHO/UTH) dominate, and is the DNP share similar (the proxy says ~27%)? If cause 1 is again ~50%, then roughly half of the 13,105 / 13,724 missing rungs are recoverable by a crosswalk fix (a code decision, not made here).

Items I could not run: any count on the blocks or steals frames; the per-line-band cut; the `games.parquet` tricode read.

## 8. Verification

- Replication of the frame's own join: 39,380 / 39,380 joined rows reproduced, 8,487 / 8,487 missing rows reproduced (1,497 ambiguous, 6,990 unmatched), zero discordant.
- Second pass: the full audit script was run twice with identical inputs; the output files hash-matched (sha256 of the output text identical on both runs). Final script run `run3.txt` sha256 e09f3c6eeef7b2a5c3276d16cf29e7a72e09e0f7e877d8a71802c2d11e173ffd (differs from the first two runs only by one added header line, checked by diff); script sha256 cf057adc64a00753ea105282e106dd6db2919f88153ed2307bba7286c7a206ce.
- Not verified: anything about blocks/steals counts; the +/-1 day master-game match is a heuristic (300 of 5,277 events had to be resolved by modal shift; 573 pg have no master game), so the DNP/played split carries that uncertainty (about 1% of pg).

## 9. Per-lane verdict (what this audit clears or still blocks)

The MOD-15 ruling made the audit a prerequisite. The audit on the actual frames has NOT been run, so nothing is cleared.

| Lane | Verdict | Why |
|---|---|---|
| MOD-50 | STILL BLOCKED | Prerequisite (audit on the blocks frame) not met; proxy shows the miss is structured and partly recoverable, which is a reason to run it, not a clearance. |
| Live blocks promotion | STILL BLOCKED | Same; also the Dec 15 gate and forward-shadow requirements in the MOD-15/MOD-29 rulings are untouched by this item. |
| Live steals promotion | STILL BLOCKED | MOD-28 ruling line 89: audit required before live steals promotion; not met. |
| MOD-49 deployment | STILL BLOCKED | MOD-28 ruling line 89 ties MOD-49 deployment to the audit; not met. |

Information the parent can use now: (a) the defect is almost certainly structured, not random sampling, so graded blocks/steals frames likely under-represent games involving NOP, PHX, and UTA (UNPROVEN for those frames); (b) about a quarter of misses are legitimate DNPs and should not be "recovered"; (c) the registry DD join rate of 91.9% should be corrected to about 82%.

No code changes, no re-grades, no registry edits, nothing merged or deployed in this item.

## Appendix: audit script (source for the section 7 run; also used for the proxy run)

```python
"""B1 missingness audit (run on blocks/steals by passing FRAME stem as argv[2])
B1 proxy audit: reproduce extract_bp.py run_nba() join on the DOUBLE-DOUBLE frame, decompose misses.
Inputs (all copied read-only from gs://concrete-crow-445205-m4-mlb-data/ into D):
  desktop-mirror/mod48-inputs/{nba_prices_double_double,nba_prices_double_double_books,player_game_repaired,team_game,team_map,person_map}.parquet
  NBA/player_boxscores_master.csv
"""
import pandas as pd, numpy as np, unicodedata, re, collections, sys
from scipy.stats import chi2_contingency
D=sys.argv[1]
FRAME=sys.argv[2] if len(sys.argv)>2 else "nba_prices_double_double"   # e.g. nba_prices_blocks or nba_prices_steals
SUF={"jr","sr","ii","iii","iv","v"}
def surname_norm(name):
    if not isinstance(name,str): return ""
    t=name.strip().split()
    while len(t)>1 and t[-1].lower().strip(".") in SUF: t=t[:-1]
    s=t[-1] if t else ""
    s=unicodedata.normalize("NFKD",s); s="".join(c for c in s if not unicodedata.combining(c))
    return s.lower().strip(".'- ")
def norm_full(name):
    if not isinstance(name,str): return ""
    s=unicodedata.normalize("NFKD",name); s="".join(c for c in s if not unicodedata.combining(c)).lower()
    s=re.sub(r"[.'\-,]"," ",s); t=[x for x in s.split() if x]
    while len(t)>1 and t[-1] in SUF: t=t[:-1]
    return " ".join(t)
P=lambda *a: print(*a,flush=True)
f=pd.read_parquet(D+FRAME+".parquet")
f["miss"]=f.duck_person_id.isna()
P("FRAME",FRAME,"| no duck_person_id:",int(f.duck_person_id.isna().sum()),"| duck id present but realized null:",int((f.duck_person_id.notna()&f.realized.isna()).sum()),"(expected = all rows for double-double: realized is empty by design)")
pg=f.drop_duplicates(["event_id","player_id"]).copy()
P("FRAME rungs",len(f),"rung_miss",int(f.miss.sum()),"| player-games",len(pg),"pg_miss",int(pg.miss.sum()),"dates",f.et_date.min(),f.et_date.max())
duck=pd.read_parquet(D+"player_game_repaired.parquet",columns=["game_id","person_id","player_name","team_id"])
tg=pd.read_parquet(D+"team_game.parquet",columns=["game_id","game_date"]).drop_duplicates("game_id")
tm=pd.read_parquet(D+"team_map.parquet"); tri=dict(zip(tm.team_id,tm.tricode))
duck=duck.merge(tg,on="game_id",how="left"); duck["date"]=pd.to_datetime(duck.game_date).dt.strftime("%Y-%m-%d")
duck["surname"]=duck.player_name.map(surname_norm); duck["tri"]=duck.team_id.map(tri)
P("DUCK02 mirror rows",len(duck),"games",duck.game_id.nunique())
pm=pd.read_parquet(D+"person_map.parquet"); pname=dict(zip(pm.person_id,pm.full_name))
idx={}
for r in duck.itertuples(index=False): idx.setdefault((r.date,r.surname),[]).append(r)
ALIAS={"NOR":"NOP","PHO":"PHX","UTH":"UTA"}
def run(alias):
    out=[]; cand_names=[]
    for r in pg.itertuples():
        a,h=r.away,r.home
        if alias: a,h=ALIAS.get(a,a),ALIAS.get(h,h)
        c=[x for x in idx.get((r.et_date,surname_norm(r.player)),[]) if x.tri in (a,h)]
        out.append("joined" if len(c)==1 else ("ambiguous" if len(c)>1 else "unmatched")); cand_names.append(c)
    return out,cand_names
pg["rep_orig"],_=run(False); pg["rep_alias"],cn=run(True)
P("REPLICATION crosstab (frame miss vs replicated original join):"); P(pd.crosstab(pg.miss,pg.rep_orig).to_string())
P("WITH tricode alias NOR->NOP PHO->PHX UTH->UTA:"); P(pd.crosstab(pg.miss,pg.rep_alias).to_string())
# first-name tiebreak on ambiguous (alias world)
def first_ok(r,c):
    fl=norm_full(r.player).split()[0] if norm_full(r.player) else ""
    return [x for x in c if norm_full(pname.get(x.person_id,"") or "x").split()[0]==fl]
amb_resolved=0; amb_teammates=0; amb_opp=0
for r,c in zip(pg.itertuples(),cn):
    if r.rep_alias=="ambiguous":
        if len(first_ok(r,c))==1: amb_resolved+=1
        ts=collections.Counter(x.tri for x in c)
        if max(ts.values())>1: amb_teammates+=1
        else: amb_opp+=1
P("AMBIGUOUS(alias world) n=",(pg.rep_alias=='ambiguous').sum(),"resolved by exact first-name:",amb_resolved,"| >=2 same-surname on ONE team:",amb_teammates,"| one per team (opposing):",amb_opp)
# mis-join check on frame-joined rows: library name vs duck02 person name
P("duck02 player_name is surname-only for",int((duck.player_name.str.split().str.len()==1).sum()),"of",len(duck),"rows; person_map covers",len(pm),"persons; duck02 distinct persons",duck.person_id.nunique(),"missing from person_map",int((~duck.drop_duplicates("person_id").person_id.isin(pm.person_id)).sum()))
dn=pname
j=pg[~pg.miss].copy()
j["duck_name"]=j.duck_person_id.astype(int).map(lambda x: pname.get(x) or "")
j["has_pm"]=j.duck_name!=""
j["first_match"]=[ (norm_full(a).split()[0]==norm_full(b).split()[0]) if norm_full(a) and norm_full(b) else False for a,b in zip(j.player,j.duck_name)]
j["init_match"]=[ (norm_full(a)[:1]==norm_full(b)[:1]) for a,b in zip(j.player,j.duck_name)]
P("JOINED pg with person_map name:",int(j.has_pm.sum()),"of",len(j))
j=j[j.has_pm]
P("JOINED pg:",len(j),"first-name tokens equal:",int(j.first_match.sum()),"first initial equal:",int(j.init_match.sum()),"first initial DIFFERENT:",int((~j.init_match).sum()))
bad=j[~j.init_match]; P("  first-initial-different examples:",bad[["et_date","player","duck_name"]].head(8).values.tolist())
alias_flip=pg[(pg.rep_orig=="joined")&(pg.rep_alias=="ambiguous")]
bad_ids=set(map(tuple,bad[["event_id","player_id"]].values)); P("  of the first-initial-different joins, also in alias-ambiguous set:",sum((e,p) in bad_ids for e,p in alias_flip[["event_id","player_id"]].values))
P("JOINED-in-frame that become AMBIGUOUS under alias (potential wrong-player joins):",len(alias_flip))
# box master
m=pd.read_csv(D+"box_master.csv",usecols=["game_id","season_type","date","team_abbr","name","played"],low_memory=False)
m["played"]=m.played.astype(str).str.lower().isin(["true","1","1.0"]); m["nf"]=m.name.map(norm_full); m["d"]=pd.to_datetime(m.date)
g=m.groupby("game_id").agg(d=("d","first"),teams=("team_abbr",lambda s:frozenset(s)),stype=("season_type","first")).reset_index()
LIB2M={"GSW":"GS","NOR":"NO","NYK":"NY","SAS":"SA","UTH":"UTA"}
gidx={}
for r in g.itertuples(index=False): gidx.setdefault(r.teams,[]).append((r.d,r.game_id,r.stype))
pl={}
for r in m.itertuples(index=False): pl.setdefault((r.game_id,r.nf),[]).append(r.played)
SH=[]; evg={}
for r in pg.drop_duplicates("event_id").itertuples():
    ts=frozenset([LIB2M.get(r.away,r.away),LIB2M.get(r.home,r.home)]); d0=pd.Timestamp(r.et_date)
    c=[((d-d0).days,gid,st) for (d,gid,st) in gidx.get(ts,[]) if -1<=(d-d0).days<=1]
    if len(c)==1: evg[r.event_id]=c[0]; SH.append(c[0][0])
    else: evg[r.event_id]=("AMB",c) if c else None
MODE=collections.Counter(SH).most_common(1)[0][0]
P("master-game shift (master date minus ET date) among uniquely matched events:",dict(collections.Counter(SH)),"mode",MODE)
st=[];stype=[]
for r in pg.itertuples():
    e=evg[r.event_id]
    if e is not None and e[0]=="AMB":
        pref=[x for x in e[1] if x[0]==MODE]; e=pref[0] if len(pref)==1 else None
    if e is None: st.append("no_master_game"); stype.append("?"); continue
    h=pl.get((e[1],norm_full(r.player))); stype.append(e[2])
    st.append(("played" if any(h) else "dnp") if h else "not_in_master_game")
pg["box_status"]=st; pg["stype"]=stype
P("BOX STATUS x original miss:"); P(pd.crosstab(pg.miss,pg.box_status,margins=True).to_string())
pg["cause"]=np.select([~pg.miss, (pg.miss)&(pg.rep_alias=="joined"), (pg.miss)&(pg.rep_alias=="ambiguous"), (pg.miss)&(pg.rep_alias=="unmatched")&(pg.box_status=="dnp")],
   ["0_joined","1_tricode_alias_recoverable","2_ambiguous_same_surname","3_unmatched_DNP_per_box"],"4_unmatched_other")
P("CAUSE decomposition (pg):"); P(pg.cause.value_counts().sort_index().to_string())
rc=f.merge(pg[["event_id","player_id","cause"]],on=["event_id","player_id"]); P("CAUSE decomposition (rungs):"); P(rc.cause.value_counts().sort_index().to_string())
P("cause 1 x box status:"); P(pd.crosstab(pg.cause,pg.box_status).to_string())
P("cause 4 other detail:"); P(pg[pg.cause=="4_unmatched_other"].box_status.value_counts().to_string())
# strata
dd=pd.to_datetime(pg.et_date); pg["season"]=np.where(dd.dt.month>=8,dd.dt.year,dd.dt.year-1); pg["ym"]=pg.et_date.str[:7]
pg["trapgame"]=pg.away.isin(ALIAS)|pg.home.isin(ALIAS)
def tab(col,label):
    t=pg.groupby(col).miss.agg(["sum","count"]); t["rate"]=(t["sum"]/t["count"]).round(4)
    ct=pd.crosstab(pg[col],pg.miss); chi,p,dof,_=chi2_contingency(ct)
    P(f"STRATUM {label}: chi2={chi:.1f} dof={dof} p={p:.3g}"); P(t.to_string())
tab("season","season (Aug-Jul)")
pg["month"]=pg.et_date.str[5:7]; tab("month","calendar month")
tab("trapgame","game involves NOR/PHO/UTH (library tricodes)")
pg["stype2"]=pg.stype
tab("stype2","master season_type of matched game")
pg["nb"]=pd.cut(pg.n_books,[0,1,2,3,4,5,99],labels=["1","2","3","4","5","6+"]); tab("nb","n_books (paired yes/no books)")
pg["k3b"]=pg.k3; tab("k3b","k3")
pg["linev"]=pg.line; tab("linev","line rung")
# strata of residual (alias world) to test randomness after tricode fix
pg["resid"]=pg.rep_alias!="joined"
def tab2(col,label):
    t=pg.groupby(col).resid.agg(["sum","count"]); t["rate"]=(t["sum"]/t["count"]).round(4)
    ct=pd.crosstab(pg[col],pg.resid); chi,p,dof,_=chi2_contingency(ct)
    P(f"RESIDUAL(after alias) {label}: chi2={chi:.1f} dof={dof} p={p:.3g}"); P(t.to_string())
tab2("season","season"); tab2("month","month"); tab2("stype2","master season_type")
# per-book (books file): share of missing pg quoted by each book vs matched
b=pd.read_parquet(D+FRAME+"_books.parquet")
bk=b.merge(pg[["event_id","player_id","miss","rep_alias"]],on=["event_id","player_id"])
bb=bk[bk.book!="Consensus"].groupby("book_indep").agg(rows=("miss","size"),pg_miss=("miss","sum"))
bb["rate"]=(bb.pg_miss/bb.rows).round(4); P("PER-BOOK (book-quote rows attached to missing player-games):"); P(bb.sort_values("rows",ascending=False).to_string())
# team-level: missing rate by team for original and residual
rows=[]
for t in sorted(set(pg.away)|set(pg.home)):
    s=pg[(pg.away==t)|(pg.home==t)]; rows.append((t,int(s.miss.sum()),len(s),round(s.miss.mean(),3),int(s.resid.sum()),round(s.resid.mean(),3)))
P("TEAM table (pg in any game involving team): team, miss, n, rate, residual_after_alias, residual_rate"); P(pd.DataFrame(rows,columns=["team","miss","n","rate","resid","resid_rate"]).to_string())
# residual DNP-like: month x dnp share
P("residual unmatched DNP share by month:"); r=pg[pg.cause=="3_unmatched_DNP_per_box"].groupby("month").size(); P(r.to_string())
pg.to_pickle(D+"pg_final.pkl")
```
