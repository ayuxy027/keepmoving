# 14. Missing an early close with buyers who jump later

**Example:** `bluff.LowballThenJump`, seed 21, `neg-060`. Ended: deal. Lost 0.30 against the best possible.
**Seen in (best measured gain):** bluff.LowballThenJump +0.30, bluff.FallingAfterHigh +0.26, bluff.PlateauThenRise +0.19, bluff.HoldThenFall +0.14

## What happened
```
r1  buyer  request   S077x2@1638 S043x1@309
r1  seller offer     S077x1@6858
r2  buyer  counter   S077x1@2192
r2  seller offer     S077x1@6597
r3  buyer  counter   S077x1@2192
r3  seller offer     S077x1@5755
r4  buyer  accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down5** | down20 +0.30, down5 +0.29, down10 +0.26, down35 +0.22, down50 +0.14, floor -0.02 |
| 2 | **down5** | down5 +0.28, down10 +0.26, down20 +0.20, down35 +0.12, down50 +0.04, floor -0.02 |
| 3 | keep | floor -0.02, walk -0.49 |

## Likely cause
The planner's early price follows its fitted curves, which see a low or flat start. A small cut on turns 1-2 would land just under where the buyer is about to jump, and it would accept then.

## What should happen
A small to medium cut on turns 1-2 (down5 to down20).

## Fix idea
Let the head learn this from the bid shape; no single rule.

## When not to
Hard to separate from 07, which wants the opposite: label these by measurement only.

Reproduce: `python3 learn/judge.py bluff.LowballThenJump 21 neg-060`
