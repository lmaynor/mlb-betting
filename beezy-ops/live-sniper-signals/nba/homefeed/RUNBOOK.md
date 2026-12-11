# Home Feed Runbook — Game Night Setup (Dec 1)

**What this is, in plain terms.** The NBA's own live play-by-play feed
refuses to talk to our cloud servers (it blocks datacenter addresses),
but it answers normal home connections fine. So your PC becomes a
read-only sensor: during games it watches the league feed and forwards
each new play to our system the instant it appears. That cuts our view
of a play from ~40 seconds late (ESPN) to a few seconds. Your PC never
holds any account password or trading key. The one key it does hold
can only send play-by-play rows — nothing else.

**Iggy will give you two things on Dec 1:** this `pc` folder, and a
64-character ingest key (sent separately, never in the same message as
the folder).

## Your steps, once, before the first game

1. **Install Python** from python.org (the standard Windows installer).
   On the first install screen, tick **"Add python.exe to PATH"**.
2. Put the `pc` folder somewhere simple, like your Desktop.
3. Open the folder, click in the address bar, type `powershell`, press
   Enter. In the window that opens, run:
   `pip install -r requirements.txt`
   (One time only. It fetches two small libraries.)
4. Open `ingest_secret.txt` in the folder, delete everything in it,
   and paste in just the key Iggy gave you. Save.
5. **Ethernet if you can.** A wired connection is steadier than Wi-Fi
   for this. If the PC is already wired, do nothing.
6. **Keep Windows from restarting mid-game:** Settings → Windows
   Update → Advanced → Active hours → set 5:00 PM to 1:00 AM.
7. Optional but helpful: Iggy may ask you to install the free
   **Meinberg NTP** tool. It keeps your PC clock accurate to a few
   milliseconds, which makes our speed measurements trustworthy.
   Iggy will walk you through it live; skip it if time is short.

## Step 1 — the endurance test (first night only, ~30 minutes)

Do this while any NBA game is live, ideally before the slate you care
about:

1. Double-click **START_ENDURANCE.bat**. A black window opens and
   starts counting requests. Leave it open for the full 30 minutes.
2. At the end it prints a **VERDICT** line: PASS, FAIL, or
   INCONCLUSIVE.
3. Tell Iggy the verdict word. That is the whole job.
   - INCONCLUSIVE just means no game was live while it ran — run it
     again during a game.
   - FAIL means the league feed is also refusing your home connection.
     Do not keep retrying it; Iggy will take it from there.

## Step 2 — the poller (every game night)

1. Iggy confirms the system is ready on his side and gives you the
   go-ahead (one setting may need a quick paste — he will tell you
   exactly what, if anything).
2. Double-click **START_POLLER.bat** about 10 minutes before the
   first tip-off. Leave the window open while games are on. The
   poller keeps the PC awake by itself while games are live, and
   lets it sleep normally afterward.
3. After the last game ends, press **Ctrl+C** in the window to stop
   it. (Closing the window works too; nothing breaks.)

## If something looks wrong

- **"ingest_secret.txt still holds the placeholder"** — the key from
  step 4 was not saved, or the note text is still in the file. The
  file must contain only the key, one line.
- **A line saying "BAN LOCK"** — the league feed pushed back. Stop;
  do not restart it over and over. Tell Iggy.
- **The window got closed by accident** — just start it again with
  START_POLLER.bat. It picks up where the game is, no harm done.
- **Your internet blips** — the poller reconnects on its own and
  back-fills nothing it missed (by design: stale plays are worse
  than missing ones). Iggy's side notices within ~15 seconds.

## What Iggy is doing at the same time

- Watching the cloud ingest: it should flip to **HEALTHY** within
  seconds of your first heartbeat and stay there while games run.
- Checking that plays are landing in the audit tape with your home
  timestamps attached, and grading both feeds (yours vs ESPN)
  against the same Kalshi book tape for the Gate 0 verdict.
- Handling the network path between your PC and the ingest
  (address/Tailscale setup) — if anything about reaching the server
  needs to change, he will hand you the exact line to paste.
