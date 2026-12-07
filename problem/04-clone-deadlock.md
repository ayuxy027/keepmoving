# 04. Deadlock with buyers that simulate our seller

**Example:** `search.GreedyLadder`, seed 21, `neg-093`. Ended: deadlock. Lost 1.09 against the best possible.
**Seen in (best measured gain):** search.GreedyLadder +1.08, search.GreedyOneStep +0.97

## What happened
```
r1  buyer  request   S011x1@587 S080x2@2098 S060x2@1133
r1  seller offer     S011x1@664 S080x2@2374 S060x2@1331
r2  buyer  counter   S011x1@646 S080x2@2310 S060x2@1247
r2  seller offer     S011x1@632 S080x2@2260 S060x2@1315
r3  buyer  counter   S011x1@646 S080x2@2310 S060x2@1247
r3  seller offer     S011x1@630 S080x2@2254 S060x2@1314
r4  buyer  counter   S011x1@646 S080x2@2310 S060x2@1247
r4  seller offer     S011x1@630 S080x2@2254 S060x2@1314
r5  buyer  counter   S011x1@646 S080x2@2310 S060x2@1247
r5  seller offer     S011x1@630 S080x2@2254 S060x2@1314
r6  buyer  counter   S011x1@646 S080x2@2310 S060x2@1247
r6  seller offer     S011x1@630 S080x2@2254 S060x2@1314
r7  buyer  counter   S011x1@646 S080x2@2310 S060x2@1247
r7  seller offer     S011x1@630 S080x2@2254 S060x2@1314
... 7 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down20** | down20 +1.08, down35 +1.02, down50 +0.96, floor +0.83, walk +0.25 |
| 2 | **down5** | down5 +1.07, down10 +1.05, down20 +1.01, down35 +0.94, down50 +0.88, floor +0.83 |
| 3 | **down5** | down5 +1.07, down10 +1.04, down20 +1.00, down35 +0.94, down50 +0.88, floor +0.83 |
| 4 | **down5** | down5 +1.07, down10 +1.04, down20 +1.00, down35 +0.94, down50 +0.88, floor +0.83 |
| 5 | **down5** | down5 +1.07, down10 +1.04, down20 +1.00, down35 +0.94, down50 +0.88, floor +0.83 |
| 6 | **down5** | down5 +1.07, down10 +1.04, down20 +1.00, down35 +0.94, down50 +0.88, floor +0.83 |
| 7 | **down5** | down5 +1.07, down10 +1.04, down20 +1.00, down35 +0.94, down50 +0.88, floor +0.83 |
| 8 | **down5** | down5 +1.07, down10 +1.04, down20 +1.00, down35 +0.94, down50 +0.88, floor +0.83 |
| 9 | **down5** | down5 +1.07, down10 +1.04, down20 +1.00, down35 +0.94, down50 +0.88, floor +0.83 |
| 10 | **down5** | down5 +1.07, down10 +1.04, down20 +1.00, down35 +0.94, down50 +0.88, floor +0.83 |

## Likely cause
These buyers copy our seller and bid what they predict we will accept later. Our seller waits for them to come up, they wait for us to come down, and the game runs out of turns.

## What should happen
A real cut on turn 1 (down20 to down50) breaks the wait.

## Fix idea
Detect a buyer that keeps its bid exactly where our next price will land, and move first.

## When not to
Only when the buyer's bid is steady and close to our predicted next price.

Reproduce: `python3 learn/judge.py search.GreedyLadder 21 neg-093`
