# 09. Accepting a zigzag or mirrored bid too early

**Example:** `bluff.MirrorZigzag`, seed 21, `neg-001`. Ended: deal. Lost 0.17 against the best possible.
**Seen in (best measured gain):** bluff.MirrorZigzag +0.15, adaptive.WeaknessReader +0.14

## What happened
```
r1  buyer  request   S089x1@446
r1  seller offer     S089x1@868
r2  buyer  counter   S089x1@824
r2  seller accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **hold** | hold +0.10, down5 -0.02, down10 -0.04, down20 -0.08, down50 -0.12, down35 -0.13 |
| 2 | **hold** | hold +0.15, down5 +0.04, down10 +0.03, down35 -0.07, down50 -0.13, floor -0.14 |

## Likely cause
`seller._decide` accepts as soon as the bid's profit share beats the planner's expected score. A buyer who zigzags or mirrors makes the expected score dip on one turn, and the bid clears it, though it would have gone higher.

## What should happen
Hold instead of accepting on that turn.

## Fix idea
Require the bid to beat the expected score by a margin while the buyer is still moving.

## When not to
Accept anyway near the end, or when the buyer is about to leave.

Reproduce: `python3 learn/judge.py bluff.MirrorZigzag 21 neg-001`
