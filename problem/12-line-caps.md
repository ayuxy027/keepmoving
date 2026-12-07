# 12. One shared discount level for all lines

**Example:** `value.StarSwap`, seed 21, `neg-003`. Ended: buyer_walked. Lost 0.93 against the best possible.
**Seen in (best measured gain):** value.StarSwap +0.66, value.SmallBasketHappy +0.13, value.AllOrNothing +0.13, value.RupeeBudget +0.13

## What happened
```
r1  buyer  request   S030x1@1021 S089x4@574
r1  seller offer     S030x1@1505 S089x4@871
r2  buyer  counter   S030x1@1074 S089x4@604
r2  seller offer     S030x1@1411 S089x4@844
r3  buyer  counter   S030x1@1128 S089x4@634
r3  seller offer     S030x1@1342 S089x4@824
r4  buyer  counter   S030x1@1181 S089x4@664
r4  seller offer     S030x1@1324 S089x4@819
r5  buyer  counter   S030x1@1235 S089x4@694
r5  seller offer     S030x1@1318 S089x4@817
r6  buyer  counter   S030x1@1288 S089x4@719
r6  seller offer     S030x1@1318 S089x4@817
r7  buyer  counter   S030x1@1342 S089x4@719
r7  seller offer     S030x1@1209 S089x4@785
... 7 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **floor** | floor +0.59 |
| 2 | **down35** | down35 +0.66, down50 +0.60, floor +0.59 |
| 3 | **down20** | down20 +0.66, down35 +0.59, floor +0.59 |
| 4 | **floor** | floor +0.26 |
| 5 | **floor** | floor +0.26 |

## Likely cause
`shop.quote` prices every line at one level of the floor-to-list gap. A buyer with a cap on one line, or a rupee budget, refuses although the total would fit if the expensive line were cheaper.

## What should happen
A larger early cut (down35 to down50), which gets the capped line under its cap.

## Fix idea
Add a move that cuts only the most expensive line; until then the head can learn the bigger cut.

## When not to
Only for multi-line baskets where the buyer's per-line bids show the cap.

Reproduce: `python3 learn/judge.py value.StarSwap 21 neg-003`
