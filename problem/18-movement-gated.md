# 18. Buyers who only move when we move enough

**Example:** `adaptive.FloorEstimator`, seed 21, `neg-084`. Ended: deal. Lost 0.22 against the best possible.
**Seen in (best measured gain):** adaptive.FloorEstimator +0.22, timing.BurstConceder +0.20, timing.MovementGated +0.15

## What happened
```
r1  buyer  request   S028x4@631
r1  seller offer     S028x2@909
r2  buyer  counter   S028x2@658
r2  seller offer     S028x2@870
r3  buyer  counter   S028x2@682
r3  seller offer     S028x2@832
r4  buyer  counter   S028x2@682
r4  seller offer     S028x2@712
r5  buyer  accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down10** | down35 +0.22, down10 +0.22, down20 +0.20, down50 +0.17, hold +0.03, walk -0.49 |
| 2 | **down10** | down10 +0.22, down20 +0.20, down35 +0.16, down5 +0.13, down50 +0.08, walk -0.49 |
| 3 | **hold** | hold +0.22, down10 +0.21, down20 +0.16, down35 +0.08, walk -0.49 |
| 4 | **hold** | hold +0.13, walk -0.49 |

## Likely cause
These buyers raise their bid only after we make a real cut, or they estimate our floor from our steps. The planner's steps are too small early, so the buyer stalls.

## What should happen
down5 to down20 on turns 1-2.

## Fix idea
Learn from how the buyer reacts to the size of our cuts.

## When not to
Not against buyers who rise without our moves (07).

Reproduce: `python3 learn/judge.py adaptive.FloorEstimator 21 neg-084`
