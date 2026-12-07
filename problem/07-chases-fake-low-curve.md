# 07. Conceding fast to a buyer who starts very low and rises

**Example:** `bluff.FakeLowCurve`, seed 21, `neg-056`. Ended: deal. Lost 0.59 against the best possible.
**Seen in (best measured gain):** bluff.FakeLowCurve +0.46, human.Lowballer +0.21, adaptive.ImpatientTurn +0.10

## What happened
```
r1  buyer  request   S095x2@1806 S018x4@210
r1  seller offer     S095x1@5854 S018x4@667
r2  buyer  counter   S095x1@1975 S018x4@230
r2  seller offer     S095x1@5694 S018x4@632
r3  buyer  counter   S095x1@2284 S018x4@266
r3  seller offer     S095x1@5597 S018x4@611
r4  buyer  counter   S095x1@2685 S018x4@312
r4  seller offer     S095x1@5597 S018x4@611
r5  buyer  counter   S095x1@3159 S018x4@368
r5  seller offer     S095x1@5597 S018x4@611
r6  buyer  counter   S095x1@3697 S018x4@430
r6  seller offer     S095x1@5597 S018x4@611
r7  buyer  counter   S095x1@4292 S018x4@500
r7  seller offer     S018x4@606
... 1 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **hold** | hold +0.46, walk -0.26 |
| 2 | **hold** | hold +0.46, walk -0.26 |
| 3 | **hold** | hold +0.46, walk -0.26 |
| 4 | keep | walk -0.26 |
| 5 | keep | walk -0.26 |
| 6 | keep | walk -0.26 |
| 7 | keep | walk -0.26 |

## Likely cause
A very low opening bid pulls the fitted curves down, and early refusals add `snubs`, which halve `says_yes` each time. The planner reads this as a buyer with a low limit and drops fast on turns 1-3, while the buyer's bids are still climbing toward a much higher limit.

## What should happen
Hold the price on turns 1-3.

## Fix idea
Weight the trend of the bids (fast rise) more than the level of the first bid.

## When not to
Do not hold against a buyer whose bids have stopped rising.

Reproduce: `python3 learn/judge.py bluff.FakeLowCurve 21 neg-056`
