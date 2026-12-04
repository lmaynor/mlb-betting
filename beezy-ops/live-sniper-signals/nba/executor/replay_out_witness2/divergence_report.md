# Replay divergence report — Nov 29, 2026 NBA tapes

Desk reference: 8 closed trades (nba_paper_trades.jsonl). Executor parity pass: 6 trades, counters: signals=42 taken=6 fills=6 no_fill_converged=0 net_pnl=$-2.12

BestBook witness: views=32 changed=0 vetoes=0 promotes=0 (witness bank starts ~03:40Z tonight; most desk signals predate it)

## Matched trade-for-trade: 4
- DENTOR home play 401910057603: 20x @50.0c -> TIME_STOP @83.0c pnl $6.05
- LACGS away play 401910059417: 15x @64.0c -> TIME_STOP @61.0c pnl $-0.95
- LACGS away play 401910059442: 18x @55.0c -> TIME_STOP @61.0c pnl $0.46
- LACGS home play 401910059556: 16x @60.0c -> TIME_STOP @42.0c pnl $-3.43

## Diverged: 0

## Desk trades the executor missed: 4
- DENTOR home play 401910057532: 21x @47.0c
- NOPOR away play 401910058577: 14x @67.0c
- DENTOR home play 401910057563: 18x @55.0c
- NOPOR away play 401910058683: 13x @74.0c

## Executor trades the desk did not take: 2
- NOPOR home play 401910058663: 22x @44.0c -> TIME_STOP @26.0c
- DENTOR home play 401910057619: 12x @83.0c -> TIME_STOP @88.0c
