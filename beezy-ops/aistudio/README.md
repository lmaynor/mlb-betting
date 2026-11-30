# AI Studio consult lane — how it works

Google AI Studio (browser, Luc's Google AI Pro subscription) is a standing
reviewer/coding lane for beezy, adopted by Luc Nov 19, 2026 after a clean
smoke consult (record: ~/workspace/beezy/aistudio-smoke-response-2026-11-19.md).
AI Studio has no notebook, so context travels with each consult as an
attached pack. This folder is the kit: master prompt, pack builder, packs.

## Which lane for which work

| Lane | Use it for |
|---|---|
| **AI Studio — Neon** (gemini-4-neon) | Hardest reasoning first: architecture, gate direction, close calls, anything where the notebook has been wrong before. |
| **AI Studio — Hydrogen** | Specs and review throughput: drafting specs, conformity reviews, second opinions at volume. |
| **AI Studio — Argon** | The notebook-comparable reviewer, when a ruling should be comparable to the Argon record. |
| **AI Studio — Flash-class** | Mechanical work only: extraction, reformatting, check questions. Never rulings. |
| **Gemini web notebook ("Beezy fyi")** | Consults that need the notebook's accumulated sources rather than a fresh pack. |
| **agy (Antigravity CLI)** | The code hand: builds in a worktree/branch. AI Studio answers never touch the repo; Iggy lands and verifies them. |

Carbon is Paid-tier and off-limits without Luc's explicit go-ahead. Pick the
model appropriate to the work, and verify the model selected is the one that
actually answered (check the model name on the response, not just the picker).

## Per-consult checklist

1. Build today's pack: `python3 ~/workspace/beezy/aistudio/build-context-pack.py`
   (or reuse today's existing pack in `packs/`). Fill in its TASK section
   with the question and the evidence.
2. Open AI Studio, start a new chat, select the model (see table above).
3. Paste `MASTER-PROMPT.md` into the system instructions field, unedited.
4. Attach the pack AND `~/workspace/beezy/MISSION.md` (the pack embeds the
   mission too; attaching the original keeps the governing doc unambiguous).
5. Turn OFF web grounding / Google Search. Packet consults answer from the
   packet only; anything missing comes back "not in pack", never invented.
6. Send once. Do not steer mid-answer.
7. Verify the answering model matches the selection before trusting the text.
8. Save the response VERBATIM first to
   `~/workspace/beezy/argon-rulings/RUL-YYYYMMDD-<slug>-verbatim.md` with a
   short header (date, lane + model, question). Summary second, in the
   report to Luc. Never report a number the verbatim file does not carry.

## Cost note

AI Studio chat runs on Luc's Google AI Pro subscription, not API spend. The
AI Studio API key lane stays CLOSED (the free key hangs on generation calls;
no paid API use without Luc's explicit go-ahead). This lane spends
subscription quota, so keep packs slim: the builder caps a pack at roughly
15KB by extracting only registry lines with a dated gate in the next 30 days
instead of attaching the full 223KB registry.
