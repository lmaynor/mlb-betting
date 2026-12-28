# Sonnet Comb Landing (2026-12-27)

## What happened, in plain words

All 54 verified wave 2 comb inventories (the 53 owed MOD rows plus MOD-58) are now landed in both places they need to live: on the docs branch in git, and on this machine's disk where the framework checker reads them. The registry is merged: one file that carries the Dec 27 refresh (new front matter and rollup), all 54 comb-done notes, and every later step note, with no row's substance rewritten by the merge. Luc authorized this landing on Dec 27, 2026 (23:36 CT): "Land them for me once batch 3 passes: combs and notes onto the docs branch and the local registry." Batch 3 passed 53 of 53.

The framework checker now reads **36 active MOD rows owed, every one of them Neon-only**. Before the landing it read 55 owed (19 comb-only, 34 comb-and-Neon, 2 Neon-only). Every comb obligation is discharged, including MOD-58 and the two skip-note rows (MOD-01, MOD-05). The 36 still owed are the 34 former comb-and-Neon rows plus MOD-03 and MOD-68; their Neon rulings remain outstanding, exactly as the comb notes in the registry state.

The registry checker reports the same single violation it reported before the landing (the OPS-231 row's NOTES.md citation, now at line 365 instead of 360 because the refresh front matter added five lines). The landing introduced no new violation. That violation is the visible symptom of the one merge conflict, held out below for a decision rather than resolved silently.

## Files landed

- **108 comb files**: 54 directories x REPORT.md + INVENTORY.md (53 at `research_notes/mod<id>-comb/`, MOD-58 at `research_notes/mod58-live-nba-winprob-comb/`).
  - Git: docs branch `beezy-ops/reference-docs-2026-12-27`, commit **8d5c2d985a5915ecafeabb26a5cb946f935ae0d2** (parent 81b1bfa4), paths under `beezy-docs/research_notes/`. The tree reuses the comb branches' own blob SHAs, so the landed content is byte-identical to the verified worker output by construction, and every file was read back and hash-checked after the push (see Verification).
  - Disk: `~/workspace/research_notes/<dir>/`, the same root as the pre-existing comb inventories (bayesratings-comb and the rest). Every local file's git blob hash was checked against its source branch blob before writing.
- **The merged registry**: `~/workspace/beezy/WORKSTREAMS.md` on disk and `beezy-docs/WORKSTREAMS.md` on the docs branch in the same commit; the two are the identical file (blob 6f6bb746be28f9c17a419c40c834c5d737078637, 1,838,632 bytes, 500 definition rows).

## How the registry was merged (provenance)

Line-level merge only; no file was overwritten wholesale. Three sources: the local registry (byte-identical to the docs branch's registry at merge time, verified), the registry-refresh branch (60c00dce), and the comb-notes branch stacked on it (513fcb3a). All three carry the same 500 row IDs. Per class:

- **Scaffolding (front matter and the epics rollup): the refresh version wins.** The refresh rewrote the front matter and rollup on Dec 27; the notes branch's scaffolding is identical to the refresh's, and the local file's is the older Nov 13 text. The merged file takes the refresh scaffolding, including its refreshed rollup heading and table.
- **54 rows (the 53 owed MOD rows + MOD-58): the comb-notes version wins.** In each, the notes branch's line is its refresh line with the dated GITHUB COMB DONE note and comb citation appended (verified: every one is a prefix extension of the refresh line). The local and refresh lines for these rows were identical, so nothing local was displaced.
- **4 rows (OPS-37, OPS-223, OPS-231, OPS-232): the local version wins.** These rows carry step notes that postdate the notes stack (the OPS-223 Jan 17 stop amendment among them). OPS-37 and OPS-232 are strict appends over the stack text; OPS-223 appends its step note at the end of the artifacts cell.
- **442 rows: identical in all three sources**, carried through unchanged.
- No row exists in only one source; no ID was added, dropped, or duplicated.

## The one conflict held out: OPS-231

OPS-231 is the exception inside the local-wins class, and it is a genuine two-sided divergence in the same cell, not a step-note append. The two versions differ only in the artifacts cell's file list:

- **Local (kept)**: the tape-readback-rs file list includes `NOTES.md`; the cell does not cite RUST-TAPE-READBACK-LIVE-SWAP-2026-12-26.md.
- **Refresh (not taken)**: the file list omits `NOTES.md`; the cell adds the citation RUST-TAPE-READBACK-LIVE-SWAP-2026-12-26.md.

Disk facts: `~/workspace/beezy/tape-readback-rs/NOTES.md` exists, and both readback reports exist in `~/workspace/beezy/`. Neither version cites a file that does not exist. Per the merge rule, the local text was kept and the refresh's edit was not applied. The visible consequence: the registry checker flags the local version's bare `NOTES.md` token as unresolvable (its basename index prunes the tape-readback-rs directory, so the file is invisible to it), which is the same single violation the checker reported against the pre-landing registry. Adopting the refresh's cell text would clear that violation and add the LIVE-SWAP citation; keeping the local text keeps the directory-accurate file list. That is a one-line decision for Luc or the parent; this landing did not make it.

## Verification

- Comb content: all 108 files fetched from their branches; each file's content hash equals its branch blob SHA; the docs-branch tree references those same blob SHAs.
- Read-back after the push: all 108 comb files re-read from the docs branch match their source blob SHAs (108 ok, 0 bad); the branch's WORKSTREAMS.md blob matches the merged file's blob (6f6bb746be28f9c17a419c40c834c5d737078637); the branch ref sits at the landing commit 8d5c2d985a5915ecafeabb26a5cb946f935ae0d2.
- Registry merge: script-verified that every row in the merged file equals its designated source line, and that the merged scaffolding equals the notes stack's scaffolding.
- Checkers run against the landed state (full outputs in the appendix):
  - `check_registry.py`: 500 definition rows, 1,704 cited .md paths, 15 template tokens skipped, **1 violation**, the pre-existing OPS-231 NOTES.md citation at line 365 (verbatim: "cited path does not exist on disk: NOTES.md"). Before the landing: the same 1 violation at line 360, over 1,542 cited paths.
  - `check_framework.py`: 70 MOD rows (57 active, 13 closed); **36 active rows owed, all OWED-NEON** (MOD-01, 03, 05, 06, 11, 12, 13, 14, 15, 16, 17, 23, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 39, 41, 45a, 45b, 49, 50, 51, 52, 53, 59, 60, 68). Before the landing: 55 active rows owed (19 OWED-COMB, 34 OWED-BOTH, 2 OWED-NEON, 2 OK). No comb row is flagged after the landing; no checker output was edited around and no row was hand-adjusted to pass.

## What this landing did not do

No branch was merged on GitHub (the worker branches are untouched; this was file placement through the Git Data API, as authorized). No repo owner was contacted. The Neon halves of the framework gate remain owed for the 36 rows listed above; the comb notes in the registry say so on each row. The MOD-03 row's stale headline (flagged in batch 3) is unchanged; the landing carried rows, it did not correct them.

## Appendix: checker outputs (verbatim, landed state)

### check_registry.py

```
500 definition rows, 1704 cited .md paths, 15 template token(s) skipped
[FAIL] registry: 1 violation(s), 0 warning(s), 1 file(s) scanned
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:365: cited path does not exist on disk: NOTES.md
```

### check_framework.py

```
ID         scope    status
--------------------------------
MOD-01     ACTIVE   OWED-NEON
MOD-02     CLOSED   OWED-BOTH
MOD-03     ACTIVE   OWED-NEON
MOD-04     ACTIVE   OK
MOD-05     ACTIVE   OWED-NEON
MOD-06     ACTIVE   OWED-NEON
MOD-07     CLOSED   OWED-BOTH
MOD-08     CLOSED   OWED-BOTH
MOD-09     CLOSED   OWED-BOTH
MOD-10     CLOSED   OWED-BOTH
MOD-11     ACTIVE   OWED-NEON
MOD-12     ACTIVE   OWED-NEON
MOD-13     ACTIVE   OWED-NEON
MOD-14     ACTIVE   OWED-NEON
MOD-15     ACTIVE   OWED-NEON
MOD-16     ACTIVE   OWED-NEON
MOD-17     ACTIVE   OWED-NEON
MOD-18     CLOSED   OWED-BOTH
MOD-19     CLOSED   OWED-BOTH
MOD-20     CLOSED   OWED-BOTH
MOD-21     CLOSED   OWED-BOTH
MOD-22     CLOSED   OWED-BOTH
MOD-23     ACTIVE   OWED-NEON
MOD-24     ACTIVE   OK
MOD-25     ACTIVE   OWED-NEON
MOD-26     ACTIVE   OWED-NEON
MOD-27     ACTIVE   OWED-NEON
MOD-28     ACTIVE   OWED-NEON
MOD-29     ACTIVE   OWED-NEON
MOD-30     ACTIVE   OWED-NEON
MOD-31     ACTIVE   OWED-NEON
MOD-32     ACTIVE   OWED-NEON
MOD-33     ACTIVE   OWED-NEON
MOD-34     ACTIVE   OWED-NEON
MOD-35     ACTIVE   OWED-NEON
MOD-36     ACTIVE   OWED-NEON
MOD-37     CLOSED   OWED-BOTH
MOD-38     CLOSED   OWED-BOTH
MOD-39     ACTIVE   OWED-NEON
MOD-40     CLOSED   OWED-BOTH
MOD-41     ACTIVE   OWED-NEON
MOD-42     ACTIVE   OK
MOD-43     ACTIVE   OK
MOD-44     ACTIVE   OK
MOD-45     ACTIVE   OK
MOD-45a    ACTIVE   OWED-NEON
MOD-46     ACTIVE   OK
MOD-47     ACTIVE   OK
MOD-48     ACTIVE   OK
MOD-49     ACTIVE   OWED-NEON
MOD-50     ACTIVE   OWED-NEON
MOD-51     ACTIVE   OWED-NEON
MOD-52     ACTIVE   OWED-NEON
MOD-53     ACTIVE   OWED-NEON
MOD-54     ACTIVE   OK
MOD-55     ACTIVE   OK
MOD-56     ACTIVE   OK
MOD-57     ACTIVE   OK
MOD-58     ACTIVE   OK
MOD-59     ACTIVE   OWED-NEON
MOD-60     ACTIVE   OWED-NEON
MOD-61     ACTIVE   OK
MOD-62     ACTIVE   OK
MOD-63     ACTIVE   OK
MOD-64     ACTIVE   OK
MOD-65     ACTIVE   OK
MOD-66     ACTIVE   OK
MOD-67     ACTIVE   OK
MOD-45b    ACTIVE   OWED-NEON
MOD-68     ACTIVE   OWED-NEON
70 MOD rows (57 active, 13 closed); 36 active row(s) owed
[FAIL] framework: 36 violation(s), 0 warning(s), 70 file(s) scanned
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:543: MOD-01 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:545: MOD-03 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:548: MOD-05 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:549: MOD-06 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:555: MOD-11 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:556: MOD-12 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:557: MOD-13 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:558: MOD-14 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:559: MOD-15 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:560: MOD-16 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:561: MOD-17 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:567: MOD-23 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:569: MOD-25 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:570: MOD-26 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:571: MOD-27 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:572: MOD-28 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:573: MOD-29 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:574: MOD-30 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:575: MOD-31 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:576: MOD-32 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:577: MOD-33 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:578: MOD-34 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:579: MOD-35 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:581: MOD-36 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:584: MOD-39 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:586: MOD-41 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:591: MOD-45a framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:595: MOD-49 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:596: MOD-50 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:597: MOD-51 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:598: MOD-52 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:599: MOD-53 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:605: MOD-59 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:606: MOD-60 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:614: MOD-45b framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
  VIOLATION /home/hatch/workspace/beezy/WORKSTREAMS.md:615: MOD-68 framework artifacts OWED-NEON: comb and Neon ruling must both be on disk before the lane is reported complete
```

## Addendum (Dec 28, 2026): the OPS-231 conflict is resolved

Luc decided on Dec 28, 2026 (00:23 CT) to adopt the refresh text for the OPS-231 row, clearing the one conflict this landing held out. The row's artifacts cell now omits `NOTES.md` from the tape-readback-rs file list and cites RUST-TAPE-READBACK-LIVE-SWAP-2026-12-26.md. Nothing else in the row changed: the edited line is byte-identical to the refresh line, the rest of the file is untouched, and all 500 row IDs are preserved. `NOTES.md` itself still exists on disk; only the registry's citation of it changed.

Checkers re-run against the updated registry:

- `check_registry.py`: 500 definition rows, 1,704 cited .md paths, 15 template tokens skipped; **[PASS] 0 violations, 0 warnings**. The pre-existing OPS-231 violation is cleared.
- `check_framework.py`: unchanged. 36 active rows owed, all OWED-NEON, the same set listed in this report; no comb obligations, nothing else moved.

The updated WORKSTREAMS.md and this addendum were pushed to the docs branch (`beezy-ops/reference-docs-2026-12-27`) on top of the landing report commit 9283f4b2, read-back verified by blob hash.
