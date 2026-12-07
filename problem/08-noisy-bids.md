# 08. Overreacting to noisy bids

**Example:** `crowd.wobbly`, seed 21, `neg-076`. Ended: deal. Lost 0.41 against the best possible.
**Seen in (best measured gain):** crowd.wobbly +0.60, chaos.RandomWalk +0.23, crowd.halfway +0.12, crowd.mirror +0.07

## What happened
```
r1  buyer  request   S055x1@1017
r1  seller offer     S055x1@1724
r2  buyer  counter   S055x1@1017
r2  seller offer     S055x1@1655
r3  buyer  counter   S055x1@1107
r3  seller offer     S055x1@1461
r4  buyer  counter   S055x1@1108
r4  seller offer     S055x1@1358
r5  buyer  accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | keep | down10 -0.04, hold -0.07, down20 -0.07, down35 -0.13, down50 -0.18, floor -0.30 |
| 2 | **hold** | hold +0.06, down10 -0.04, down20 -0.08, down35 -0.15, down50 -0.20, floor -0.26 |
| 3 | **hold** | hold +0.16, down5 -0.02, down10 -0.04, down20 -0.06, floor -0.08, walk -0.60 |
| 4 | **hold** | hold +0.07, walk -0.53 |

## Likely cause
Each bid is fitted as if it lies on a smooth curve. A random dip or spike moves the fit and the planner moves its price with it.

## What should happen
Hold the price for a turn or two.

## Fix idea
Smooth the bids before fitting, or treat a jump in both directions as noise.

## When not to
Do not hold when the noise is around a level close to our price (then a match closes).

Reproduce: `python3 learn/judge.py crowd.wobbly 21 neg-076`
