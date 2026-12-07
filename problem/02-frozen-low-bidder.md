# 02. Price frozen for 10 turns against a buyer who keeps bidding low

**Example:** `exploit.FlatLowPin`, seed 21, `neg-072`. Ended: seller_walked. Lost 0.92 against the best possible.
**Seen in (best measured gain):** exploit.FlatLowPin +0.91

## What happened
```
r1  buyer  request   S064x1@540
r1  seller offer     S064x1@1086
r2  buyer  counter   S064x1@540
r2  seller offer     S064x1@1086
r3  buyer  counter   S064x1@540
r3  seller offer     S064x1@1086
r4  buyer  counter   S064x1@540
r4  seller offer     S064x1@1086
r5  buyer  counter   S064x1@540
r5  seller offer     S064x1@1086
r6  buyer  counter   S064x1@540
r6  seller offer     S064x1@1086
r7  buyer  counter   S064x1@540
r7  seller offer     S064x1@1086
... 6 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **down5** | down5 +0.91, down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 2 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 3 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 4 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 5 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 6 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 7 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 8 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 9 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53 |
| 10 | **down10** | down10 +0.90, down20 +0.85, down35 +0.78, down50 +0.71, floor +0.53, down5 -0.25 |

## Likely cause
`belief._curve` fits the limit from the bids, so a buyer who repeats a bid far below its real limit looks like a buyer whose limit is that bid. All guesses then say no deal is possible, the planner gains nothing from moving and holds the same price every turn, then walks (01).

## What should happen
Lower the price by a small step early (down5 or down10 on turns 1-5).

## Fix idea
When every guess says no deal but the buyer keeps bidding, treat moving as free: concede in small steps instead of freezing.

## When not to
Do not keep conceding against a buyer whose bid is below 80% of the floor and never moves (16).

Reproduce: `python3 learn/judge.py exploit.FlatLowPin 21 neg-072`

## Tested as a rule (Dec 8)
Conceding 0.1 per turn when the planner's expected score is at most 0.01 or 0.05 and the price is at its cap changed nothing (kit 51.42, forge 45.79 to 45.78): the rule almost never fired. The price is not frozen because the planner sees no deal; it holds because it expects waiting to pay more. The likely cause above is therefore only partly right, and needs a closer trace.
