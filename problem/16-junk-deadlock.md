# 16. Deadlock with a buyer who never sends a usable bid

**Example:** `basket.JunkLiner`, seed 21, `neg-024`. Ended: seller_walked. Lost 0.97 against the best possible.
**Seen in (best measured gain):** basket.JunkLiner +0.54, chaos.Malformed +0.25, chaos.Stonewall +0.25

## What happened
```
r1  buyer  request   S050x1@5247 S088x1@1 S037x1@1
r1  seller offer     S050x1@6707 S088x1@3832
r2  buyer  counter   S050x1@5742 S088x1@1 S037x1@1
r2  seller offer     S050x1@6334 S088x1@3619
r3  buyer  counter   S050x1@6088 S088x1@1 S037x1@1
r3  seller offer     S050x1@5774 S088x1@3299
r4  buyer  counter   S050x1@6330 S088x1@1 S037x1@1
r4  seller offer     S050x1@5284 S088x1@3019
r5  buyer  counter   S050x1@6500 S088x1@1 S037x1@1
r5  seller offer     S050x1@5284 S088x1@3019
r6  buyer  counter   S050x1@6619 S088x1@1 S037x1@1
r6  seller offer     S050x1@5284 S088x1@3019
r7  buyer  counter   S050x1@6702 S088x1@1 S037x1@1
r7  seller offer     S050x1@5256 S088x1@3003
... 6 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 10 | **floor** | floor +0.54 |

## Likely cause
With junk or unusable bids, the seller keeps offering until turn 10 and the game ends in a deadlock (-0.25).

## What should happen
Walk once the buyer has sent several unusable bids in a row (turns 6-8), or offer the floor early once.

## Fix idea
Count unusable bids; after a run of them, offer the floor once and then walk.

## When not to
Never walk while usable bids are still arriving.

Reproduce: `python3 learn/judge.py basket.JunkLiner 21 neg-024`
