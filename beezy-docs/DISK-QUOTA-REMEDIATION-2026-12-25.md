# Disk quota remediation, Dec 25, 2026

## Plain language first

**What filled the quota:** not one runaway file, but a full disk quota on this user account that months of banked data finally reached. The last straw was the OPS-223 experiment itself: its shadow funnel grew to 15.1 GB in its first 29 hours (about 0.53 GB per hour whenever the runner is up), and its debug logs added another 2.9 GB, on top of a workspace that already held about 318 GB. The filesystem itself still shows 46 GB free; the limit that failed is a per-user quota on /home/hatch (a btrfs qgroup; the exact limit number cannot be read from inside this VM, no quota tooling is installed).

**What it broke:** from early Dec 25 the wind capture, the rebounds shadow, and the ESPN probe all failed appends with "Disk quota exceeded." The same wall killed the OPS-223 runner at 08:46 UTC and blocked its health guard: the guard's last six runs failed on SQLite disk I/O errors, so when the VM rebooted at 12:00 UTC and wiped the systemd unit, nothing restored it. The runner was down, not just unwritable.

**What I freed:** about 21.4 GB of clearly disposable material (dead runner debug logs, package-manager caches, a temp pip directory, derived parquets, one derived dedup cache). Nothing banked was touched. Filesystem free space rose from 38 GB to 46 GB, and a write probe of incompressible data now passes 8 GB without hitting the quota (before the frees it failed on the third gigabyte).

**The RFQ runner is safe for today's windows.** I triggered the runner's own guard once manually; it restored the systemd unit and the runner restarted at 13:37 UTC, armed, resumed from its journal at 29,142 decisions, and its journal and funnel are writing with zero quota errors. First eligible windows open at 16:00 UTC. Today's slate needs roughly 3 to 5 GB of funnel growth in the worst case; headroom is at least 8 GB. Safe for today, with room to spare.

**The one remaining problem, stated plainly:** the funnel keeps growing about 0.53 GB per hour for as long as the runner is up. Between now and the Jan 17 quote stop that is roughly 290 GB of logical growth. No amount of safe deletion funds that. One of two things has to happen, and both are decisions above this lane: the funnel gets a retention or pruning rule (a design change to the experiment's shadow record), or the user quota gets raised (infrastructure). Today's fix buys days of headroom, not the whole campaign. Flagging it now, on the experiment's first real day, is the point of this report.

## Diagnosis detail

- Failures: `OSError [Errno 122] Disk quota exceeded` on appends under /home/hatch while `df` showed ~38 GB free: a per-user quota (btrfs qgroup on the /home/hatch subvolume), not a full filesystem.
- Verification method for headroom: writes of incompressible data (`dd if=/dev/urandom`, fsync) in 1 GB files. Zero-filled probes are meaningless on this compressed filesystem (24 GB of zeros wrote "successfully" while real headroom was ~2.5 GB).
- Headroom timeline: ~2 to 3 GB before frees; ~5 to 6 GB after the first frees; at least 8 GB after all frees (probe hit its own 8-file cap, not the quota).

## Inventory: largest consumers (logical sizes, Dec 25)

| Consumer | Size | Class |
|---|---|---|
| ~/workspace total | 318 GB | |
| beezy/live-odds-measurement (BestBook tape bank: 2,178 gzipped segments + live file + 9 uncompressed rotations) | 75 GB | Banked tape, never touched |
| beezy/live-sniper-signals (MAK-05 work area, Dec 4) | 41 GB | Work area, left in place |
| beezy/bestbook-eval (witness stream segments, live) | 27 GB | Live witness, never touched |
| beezy/live-nba-model (work area; panel_raw.jsonl 20.9 GB derived panel) | 23 GB | Derived, left in place (lever if needed) |
| beezy/rfq-exp-a-retro (Dec 4 retro extraction) | 15 GB | Work area, left in place |
| beezy/mak02-participation | 18.5 GB before frees | funnel.sqlite3 15.1 GB (protected), journal 34.6 MB, debug logs 3.3 GB (freed) |
| beezy/ops128-work | 9.4 GB | Derived parquets freed (4.0 GB) |
| beezy/tracking-archive (NBA tracking zip) | 5.3 GB | Cold archive, left in place |
| ~/.npm cache | 7.1 GB | Freed |
| ~/.cache/pip | 2.2 GB | Freed |
| ~/tmp-pip | 2.4 GB | Freed |

Recent growth: the funnel went from 0 (created Dec 24 ~04:05 UTC) to 15.1 GB by Dec 25 08:46 UTC. The runner debug logs wrote ~334 MB in 11 minutes on Dec 23 before throttling, and the pair still reached 1.45 GB each by Dec 25.

**Near-miss worth recording:** the nine uncompressed tape rotations in live-odds-measurement look like duplicates of their .gz twins. They are not. At least one twin (the Dec 24 01:51 UTC rotation) is a truncated gzip, cut off by that reboot, so the uncompressed file is the only complete copy of that segment. Nothing in the tape bank was deleted or compressed.

## Deletion and free log

| Item | Size freed (logical) | Why safe |
|---|---|---|
| mak02-participation/runner.log + runner-stdout.log (dead process's debug logs) | 2.90 GB | Debug-level skip noise from a dead process; the journal and funnel hold the record. Compression was attempted first and itself hit the quota, so they were deleted. |
| mak02-participation four archived log pairs (.pre-reboot, .pre-astra) | 0.41 GB | Superseded rotations of the same debug logs |
| ~/.cache/pip | 2.2 GB | Package cache, regenerates on demand |
| ~/.npm/_cacache | 7.1 GB | Package cache, regenerates on demand |
| ~/tmp-pip | 2.4 GB | Temp download directory |
| ops128-work/derived/*.parquet (combos, legs, rfq_index) | 4.0 GB | Derived extracts; build scripts and summaries retained in place |
| live-nba-model/data/panel_full_dedup_cache.jsonl | 2.4 GB | A cache by name and construction; panel_raw.jsonl retained |
| **Total** | **~21.4 GB** | df free space 38 GB → 46 GB |

Never touched, per the brief: the OPS-223 journal, funnel, and state files; all banked tapes, shadow banks, settlement banks, and capture ledgers; memory files; registry and report files.

## Verification evidence

- Test writes: 1 GB write succeeded after the first frees; final incompressible probe wrote the full 8 GB cap and was removed.
- Wind capture (RES-40): ran `capture_forward.py` once at 13:36 UTC; exit 0; `forward_forecast_snapshots.jsonl` grew from 1,878 to 1,887 rows (9 snapshots appended).
- OPS-223 runner: systemd unit restored by its own guard (manual `cron.run` of ops-223-runner-health-check after its six quota-caused failures); service active since 13:37 UTC, PID 15179, mode armed, kill switch untouched; runner_status fresh (pid matches, rfqs_seen climbing past 29,310, queue draining); funnel.sqlite3 grew 15.13 → 15.20 GB in the first three minutes back; journal WAL updating; `runner_error.log` contains zero quota / Errno 122 entries (only the known ESPN poll noise).
- Headroom vs today: at least 8 GB available against a worst-case ~3 to 5 GB of funnel growth across today's slate (16:00 UTC windows through the late games).

## Remaining blocker

The funnel's ~0.53 GB/hour logical growth across the remaining campaign (to Jan 17, 2027) totals roughly 290 GB, which no safe deletion can fund. Resolution requires one of: a funnel retention/pruning change (a design decision on the experiment, Luc's call, ideally ruled before the headroom runs out in days) or a quota raise (infrastructure, outside this VM). Everything else the quota broke is verified working again.
