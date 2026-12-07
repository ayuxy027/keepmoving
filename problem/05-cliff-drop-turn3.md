# 05. Price drops to the floor in one step on turn 3

**Example:** `basket.UnevenBidder`, seed 21, `neg-024`. Ended: deal. Lost 0.39 against the best possible.
**Seen in (best measured gain):** basket.LineHustler +0.69, basket.ShrinksLate +0.32, basket.DropsLine +0.28, basket.UnevenBidder +0.26, basket.OverAsker +0.21

## What happened
```
r1  buyer  request   S050x1@5247
r1  seller offer     S050x1@6707
r2  buyer  counter   S050x1@5431
r2  seller offer     S050x1@6430
r3  buyer  counter   S050x1@5158
r3  seller offer     S050x1@5431
r4  buyer  accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | keep | down35 -0.05, down50 -0.05, floor -0.05, walk -0.73 |
| 2 | keep | floor -0.03, accept -0.07, walk -0.66 |
| 3 | **hold** | hold +0.26, down5 +0.16, down10 +0.13, down20 +0.09, floor -0.05, walk -0.59 |

## Likely cause
In almost every case the buyer's bids were still rising when we cut. `belief.DEADLINES` starts at 3 and `belief.leaves` jumps to 0.6 once a guess's deadline is reached, so on turn 3 the deadline-3 guesses say the buyer is at its limit and about to leave, and `plan.quote` sells near the buyer's current level. A second trigger, in this example: one dip in the bid (5431 to 5158) fires `seller._match` (`FALLING`), which offers the buyer's earlier best bid at once. That rule came from the Dec 7 fixes, so it needs a guard too.

## What should happen
Hold the previous price on turn 3.

## Fix idea
Cap the drop per turn early on, weaken the deadline-3 guesses until the buyer has shown a slowdown, and require two falling bids before `_match` fires.

## When not to
Do not hold when the buyer has stopped rising (that is when the cut is right).

Reproduce: `python3 learn/judge.py basket.UnevenBidder 21 neg-024`
