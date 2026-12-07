# 17. Accepting a stalling buyer's bid when a small counter would do better

**Example:** `exploit.StallNearLimit`, seed 21, `neg-006`. Ended: deal. Lost 0.18 against the best possible.
**Seen in (best measured gain):** exploit.StallNearLimit +0.16, adaptive.StallBreaker +0.15, bluff.HoldThenFall +0.14

## What happened
```
r1  buyer  request   S100x1@3997
r1  seller offer     S100x1@4455
r2  buyer  counter   S100x1@3997
r2  seller accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down5** | down5 +0.16, down10 +0.14, down20 +0.09, down35 +0.02, down50 -0.05, floor -0.21 |
| 2 | **down5** | down5 +0.09, down10 +0.07, down35 -0.05, down50 -0.12, floor -0.21, walk -0.73 |

## Likely cause
A buyer who repeats a bid near its limit raises `belief.repeats`, which raises `leaves` (up to 0.6). The planner fears losing it and accepts the bid, although a small cut from our price would be accepted at a higher total.

## What should happen
Offer a small cut (down5) instead of accepting.

## Fix idea
When the buyer's repeated bid is close to our price, offer between the two instead of accepting.

## When not to
Accept when it is the last turn or the gap is already tiny.

Reproduce: `python3 learn/judge.py exploit.StallNearLimit 21 neg-006`
