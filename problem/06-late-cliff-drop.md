# 06. A late one-step drop to the floor

**Example:** `timing.RepeatThenJump`, seed 21, `neg-039`. Ended: deal. Lost 0.30 against the best possible.
**Seen in (best measured gain):** timing.RepeatThenJump +0.21, kit.manipulator +0.14, timing.LastMinuteSurge +0.06

## What happened
```
r1  buyer  request   S001x1@1729
r1  seller offer     S001x1@2203
r2  buyer  counter   S001x1@1729
r2  seller offer     S001x1@2107
r3  buyer  counter   S001x1@1729
r3  seller offer     S001x1@2018
r4  buyer  counter   S001x1@1729
r4  seller offer     S001x1@1930
r5  buyer  counter   S001x1@1729
r5  seller accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | keep | walk -0.61 |
| 2 | keep | walk -0.61 |
| 3 | keep | walk -0.61 |
| 4 | keep | walk -0.61 |
| 5 | **hold** | hold +0.21, floor +0.21, walk -0.61 |

## Likely cause
Same mechanism as 05 at a later turn: as later deadline guesses come due, `belief.leaves` jumps to 0.6 and the planner sells at the buyer's current bid level in one step.

## What should happen
Hold the previous price on that turn.

## Fix idea
Limit the size of a single drop, and let the buyer's still-rising bids argue against a big cut.

## When not to
Not on the last two turns, where the cut can be what closes the deal.

Reproduce: `python3 learn/judge.py timing.RepeatThenJump 21 neg-039`
