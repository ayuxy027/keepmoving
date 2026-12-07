# 11. Walking away from a basket buyer who changes lines

**Example:** `basket.LineHustler`, seed 21, `neg-082`. Ended: seller_walked. Lost 0.69 against the best possible.
**Seen in (best measured gain):** basket.LineHustler +0.69, basket.ShrinksLate +0.32, basket.DropsLine +0.28

## What happened
```
r1  buyer  request   S022x1@999 S093x1@1
r1  seller offer     S022x1@981 S093x1@2944
r2  buyer  counter   S022x1@999 S093x1@1
r2  seller offer     S022x1@966 S093x1@2810
r3  buyer  counter   S022x1@999 S093x1@1
r3  seller offer     S022x1@966 S093x1@2810
r4  buyer  counter   S022x1@999 S093x1@1
r4  seller offer     S022x1@966 S093x1@2810
r5  buyer  counter   S022x1@999 S093x1@1
r5  seller offer     S022x1@949 S093x1@2664
r6  buyer  counter   S022x1@999 S093x1@1
r6  seller offer     S022x1@949 S093x1@2664
r7  buyer  counter   S022x1@999 S093x1@1
r7  seller offer     S022x1@949 S093x1@2664
... 6 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down35** | down35 +0.68, down50 +0.68, floor +0.57 |
| 2 | **down20** | down35 +0.69, down20 +0.68, down50 +0.62, floor +0.57 |
| 3 | **down20** | down35 +0.69, down20 +0.68, down50 +0.62, floor +0.57 |
| 4 | **down20** | down35 +0.69, down20 +0.68, down50 +0.62, floor +0.57 |
| 5 | **down20** | down20 +0.67, down35 +0.60, floor +0.57 |
| 6 | **down20** | down20 +0.67, down35 +0.60, floor +0.57 |
| 7 | **down20** | down20 +0.67, down35 +0.60, floor +0.57 |
| 8 | **down20** | down20 +0.67, down35 +0.60, floor +0.57 |
| 9 | **down20** | down20 +0.67, down35 +0.60, floor +0.57 |

## Likely cause
When lines are dropped or the basket shrinks, the bids per basket no longer line up and the belief sees a buyer with a low limit. The planner then concedes too slowly and walks.

## What should happen
A larger early cut (down20 to down50 on turns 1-3).

## Fix idea
Refit the belief on the narrowed basket from that turn, not on the old totals.

## When not to
Only after the basket change is confirmed by two bids.

Reproduce: `python3 learn/judge.py basket.LineHustler 21 neg-082`
