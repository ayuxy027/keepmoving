# 03. Conceding too slowly for a buyer who leaves early

**Example:** `human.TitForTat`, seed 21, `neg-058`. Ended: buyer_walked. Lost 0.88 against the best possible.
**Seen in (best measured gain):** human.TitForTat +0.88, market.CompetitorWalker +0.79, timing.FlashExit +0.79, market.TimeCost +0.75, crowd.firm +0.58

## What happened
```
r1  buyer  request   S017x1@1700
r1  seller offer     S017x1@2130
r2  buyer  counter   S017x1@1700
r2  seller offer     S017x1@2130
r3  buyer  counter   S017x1@1700
r3  seller offer     S017x1@2130
r4  buyer  walk_away 
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down10** | down10 +0.88, down20 +0.87, down35 +0.84, hold +0.82, down50 +0.82, floor +0.82 |
| 2 | **down20** | down20 +0.85, down35 +0.84, down50 +0.82, floor +0.82 |
| 3 | **down20** | down20 +0.85, down35 +0.84, down50 +0.82, floor +0.82 |

## Likely cause
The planner only fears leaving through `belief.leaves`: 1% a turn before a guessed deadline (`QUITS`) and the deadline guesses start at turn 3. Early on, nothing tells it this buyer may leave after one or two refusals, so it opens high and steps down slowly.

## What should happen
On turns 1-2, a larger cut (down20 or down35).

## Fix idea
Learn the cost of a slow start from early signals (small first bid gap, fast buyer moves) and open the concession earlier.

## When not to
Patient buyers (05, 07) punish an early big cut: only do this when the signals say the buyer will leave.

Reproduce: `python3 learn/judge.py human.TitForTat 21 neg-058`
