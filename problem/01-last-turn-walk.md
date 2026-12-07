# 01. Walking away on the last turn when any offer would close

**Example:** `exploit.LastRoundSqueeze`, seed 21, `neg-008`. Ended: seller_walked. Lost 0.98 against the best possible.
**Seen in (best measured gain):** exploit.LastRoundSqueeze +0.82, basket.JunkLiner +0.54

## What happened
```
r1  buyer  request   S053x1@674 S038x1@754
r1  seller offer     S053x1@1637
r2  buyer  counter   S053x1@674
r2  seller offer     S053x1@1627
r3  buyer  counter   S053x1@674
r3  seller offer     S053x1@1627
r4  buyer  counter   S053x1@674
r4  seller offer     S053x1@1627
r5  buyer  counter   S053x1@674
r5  seller offer     S053x1@1593
r6  buyer  counter   S053x1@674
r6  seller offer     S053x1@1593
r7  buyer  counter   S053x1@674
r7  seller offer     S053x1@1593
... 6 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 10 | **down5** | down5 +0.82, down10 +0.81, down20 +0.77, down35 +0.73, down50 +0.68, floor +0.67 |

## Likely cause
On the last turn `plan.quote` sets the future to a deadlock (`rest = -DEADLOCK`, plan.py) and `seller._decide` walks when the expected score is <= 0. The score is <= 0 because the belief has decided the buyer's limit is below our floor (see 02). So we pick a certain 0 over an offer that the buyer would in fact take.

## What should happen
On turn 10, make a final offer (a small cut from the planner's price) instead of walking.

## Fix idea
Last turn: compare walking (0) with a final offer whose deadlock risk is only -0.25; with any real chance of a yes, offer.

## When not to
Do not offer on the last turn when the buyer has never sent a usable bid (see 16).

Reproduce: `python3 learn/judge.py exploit.LastRoundSqueeze 21 neg-008`

## Tested as a rule (Dec 8)
Offering on the last turn whenever the buyer's best bid was at least 80% (or 50%) of our floor: kit 51.42 to 49.97 (49.07), deadlocks 6 to 126 (171) over kit, crowd and forge, 4 seeds each. Most buyers refuse the final offer, so a certain 0 becomes a -0.25 deadlock. A plain rule cannot tell the buyers apart: this is for the head.
