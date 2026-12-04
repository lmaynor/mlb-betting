# Baseline — beezy ops stack

Canonical home: **`beezy-ops/` in the `lmaynor/mlb-betting` repository**
(this directory). `~/workspace/beezy` on the dev VM is the deployed working
copy: running processes execute from it, and merged changes are synced into
it (see GIT-WORKFLOW.md).

This tree predates git. It grew as a working directory on the dev VM from
October 2026 onward: the live ops stack (BestBook recorder and witness, prop
taker desk and bridge, Kalshi staleness screener, panel-fair service, NBA
executor, fleet supervisor) plus the studies, memos, consult packets, and
rulings that produced it.

The baseline of **2026-11-30** captures the stack as it stood after the
Nov 29 BestBook cutover (OPS-21) and the Nov 30 morning state. It was first
committed locally as a standalone repo (commit a3eef94), then landed here,
under `beezy-ops/` in the main repo, as the single record — per the owner's
direction that the ops stack belongs in the main repo, not a separate one.
It is a snapshot, not a history: everything before this baseline exists only
in the docs, rulings, and daily memory notes inside and alongside this tree.

From this baseline forward, changes land as branches and pull requests in
`lmaynor/mlb-betting` (see GIT-WORKFLOW.md).

What is deliberately NOT in git (see .gitignore): banked data tapes and bulk
data (~17 GB of the working tree), logs, runtime state, caches, the embedded
third-party clone (sog-work/repo, governed by its own git history), and any
file carrying credential material. The recorder-watchdog was absorbed into
this tree as plain files on 2026-11-30 per the owner's decision; it had been
a standalone repo with no remote and no commits, so nothing of its history
was lost in the absorption (its runtime state.json and __pycache__ stay out,
per the same boundary). One file,
`mlb_schedulers_fresh_2026-11-16.json`, was withheld at baseline because a
scheduler snapshot inside it embeds a literal API-key header value; it stays
on disk in the working copy, untouched, and is named in .gitignore.
