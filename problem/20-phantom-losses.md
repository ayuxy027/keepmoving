# 20. Losses no move can recover

**Example:** `chaos.Stonewall`, seed 21, `neg-008`. Ended: seller_walked. Lost 0.98 against the best possible.
**Seen in (best measured gain):** chaos.Stonewall +0.25, chaos.NoisyBids +0.15, crowd.hurried +0.09, value.PrioritySplit +0.06, human.AnchorFinal +0.05, value.BulkCurve +0.03, market.CompetitorMargin +0.03, market.DiscountGate +0.00

## What happened
```
r1  buyer  request   S053x1@870 S038x1@973
r1  seller offer     S053x1@1633
r2  buyer  counter   S053x1@872
r2  seller offer     S053x1@1589
r3  buyer  counter   S053x1@874
r3  seller offer     S053x1@1589
r4  buyer  counter   S053x1@876
r4  seller offer     S053x1@1589
r5  buyer  counter   S053x1@877
r5  seller offer     S053x1@1550
r6  buyer  counter   S053x1@879
r6  seller offer     S053x1@1487
r7  buyer  counter   S053x1@881
r7  seller offer     S053x1@1487
... 6 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 10 | keep | floor -0.25 |

## Likely cause
`bench.ceiling` only uses the buyer's reservation. It ignores per-line caps, budgets, walk rules and buyers who never accept, so it counts deals that no seller could make. The judge tried every move at every turn and none helped.

## What should happen
Nothing: the planner's moves were as good as any.

## Fix idea
Do not train on these. Fix the 'best possible' number for these buyers so the gap is real.

## When not to
These turns must be labelled 'keep' or left out, never as a move to change.

Reproduce: `python3 learn/judge.py chaos.Stonewall 21 neg-008`
