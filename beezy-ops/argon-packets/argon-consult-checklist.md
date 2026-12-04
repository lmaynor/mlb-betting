# Argon consult checklist — standing disciplines

Built Nov 18, 2026 from the all-conversations flaws audit and Argon's answers to it (RUL-20261118-argon-audit-answers-verbatim.md). Argon adopted items 1–4 on the record; items 5–7 are our side of the same discipline. Every future Argon packet and ruling gets checked against this list before anything is built from it.

Reviewer lane (Luc, Nov 19, 2026): Neon in the web browser is interchangeable with Argon for consults. The same disciplines apply to Neon rulings — labeling, revision marking, verbatim-first saving, verify-before-building. This is the web UI route only; the AI Studio API lane stays closed.

## What Argon committed to (hold him to it)

1. **Labeling discipline (Q1).** Every number in a ruling is one of: traced to the packet or repo by name, labeled "[Argon estimate — basis: ...]", or flagged "[Unverified — not in packet]". An unlabeled number is treated as unverified until checked.
2. **Revision marking (Q13).** Any change to a prior ruling's value, threshold, or default carries an inline [REVISION OF ...] tag with old value, new value, and basis, plus a Supersedes/Revisions block at the top of the ruling. An unflagged discrepancy is presumptively his clerical drift; the prior ruled value stays authoritative until Luc confirms.
3. **Fit-set invariance (Q5).** Before declaring a diff audit "sufficient" for a fitted model: fit-set identity (counts and values), coefficient identity, prediction identity computed (never inferred from cohort identity), metrics recomputed on the canonical frame. Gates encode verified facts and fail open with a diagnostic; they never assert a reproduction.
4. **Crawler taxonomy (Q12).** Policy packets carry a 4-column agent capability matrix (mechanism; controls_training; controls_grounding_or_search; decoupled_sibling_token). Three classes: pure training/bulk (block), pure search/user fetchers (allow canonical), bundled dual-role tokens (allow canonical). A token with grounding control and no decoupled sibling is Class 3, never Class 1.

## Our side

5. **Verify before building.** No Argon stack reference (file path, function, payload field, endpoint) gets built from without a repo check. No Argon market fact (spread, count, venue share) enters a packet as established without a source in our data.
6. **Verbatim first.** Argon responses are saved verbatim before any summary; summaries second. Long packets go in as sequential chunks with a hold-until-complete instruction, and delivery counts only when the chat is verified present in the notebook's Past chats list afterward.
7. **Corrections rerun, not defended.** When Luc corrects a premise, rebuild from the corrected premise and show the rerun. When Argon corrects himself (the Q4.2 amendment is the standard), record the amendment as canonical alongside the original.

## Reviewer routing (Luc, Nov 19, 2026)

Neon (web browser) is apparently a really strong model for high-level reasoning. Give Neon the really complex problems first and prioritize those; Argon remains interchangeable for the rest. Same packet discipline, verbatim-first saving, and labeling rules apply to both.
