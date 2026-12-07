# 15. Both sides waiting for the other to move

**Example:** `adaptive.MirrorCurve`, seed 21, `neg-058`. Ended: seller_walked. Lost 0.89 against the best possible.
**Seen in (best measured gain):** adaptive.MirrorCurve +0.88

## What happened
```
r1  buyer  request   S017x1@1419
r1  seller offer     S017x1@2136
r2  buyer  counter   S017x1@1419
r2  seller offer     S017x1@2122
r3  buyer  counter   S017x1@1431
r3  seller offer     S017x1@2122
r4  buyer  counter   S017x1@1431
r4  seller offer     S017x1@2122
r5  buyer  counter   S017x1@1431
r5  seller offer     S017x1@2122
r6  buyer  counter   S017x1@1431
r6  seller offer     S017x1@2122
r7  buyer  counter   S017x1@1431
r7  seller offer     S017x1@2122
... 6 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down5** | down20 +0.88, down5 +0.88, down35 +0.85, hold +0.84, down50 +0.82, floor +0.82 |
| 2 | **down5** | down5 +0.88, down10 +0.88, down20 +0.86, down35 +0.83, floor +0.82 |
| 3 | **down5** | down5 +0.88, down10 +0.88, down20 +0.86, down35 +0.83, floor +0.82 |
| 4 | **down10** | down10 +0.88, down20 +0.86, down5 +0.84, down35 +0.83, floor +0.82 |
| 5 | **down10** | down10 +0.88, down20 +0.86, down35 +0.83, down5 +0.83, floor +0.82 |
| 6 | **down10** | down10 +0.88, down20 +0.86, down35 +0.83, down5 +0.83, floor +0.82 |
| 7 | **down10** | down10 +0.88, down20 +0.86, down35 +0.83, down5 +0.83, floor +0.82 |
| 8 | **down10** | down10 +0.88, down20 +0.86, down35 +0.83, down5 +0.83, floor +0.82 |
| 9 | **down10** | down10 +0.88, down20 +0.86, down35 +0.83, down5 +0.83, floor +0.82 |
| 10 | **down10** | down10 +0.88, down20 +0.86, down35 +0.83, floor +0.82 |

## Likely cause
This buyer climbs by the same fraction as we drop. When the planner holds, the buyer holds too, so the belief sees a flat buyer (02) and we walk.

## What should happen
Small cuts every turn (down5 or down10) from turn 1.

## Fix idea
When the buyer only moved after our moves, keep moving in small steps.

## When not to
Not against buyers who rise on their own.

Reproduce: `python3 learn/judge.py adaptive.MirrorCurve 21 neg-058`
