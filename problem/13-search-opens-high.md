# 13. Opening too high for look-ahead buyers

**Example:** `search.DeepLookahead`, seed 21, `neg-052`. Ended: deal. Lost 0.42 against the best possible.
**Seen in (best measured gain):** search.DeepLookahead +0.24, search.Lookahead +0.24

## What happened
```
r1  buyer  request   S077x1@3568
r1  seller offer     S077x1@6858
r2  buyer  counter   S077x1@5528
r2  seller offer     S077x1@6480
r3  buyer  counter   S077x1@5528
r3  seller offer     S077x1@5710
r4  buyer  accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down35** | down35 +0.24, down50 +0.16, walk -0.47 |
| 2 | keep | walk -0.47 |
| 3 | keep | walk -0.47 |

## Likely cause
These buyers predict our later prices and wait for them. A slow descent lets them wait for our turn-3 drop (05), so the deal lands near the floor.

## What should happen
A bigger first cut (down35 or down50 on turn 1), which closes earlier and higher.

## Fix idea
Move earlier and stop the late cliff drop (05) so waiting does not pay.

## When not to
Not for buyers whose first bids are close to their limit.

Reproduce: `python3 learn/judge.py search.DeepLookahead 21 neg-052`
