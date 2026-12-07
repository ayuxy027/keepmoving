# 10. Not accepting a buyer who refuses every offer at or below its best bid

**Example:** `exploit.SnubLoop`, seed 21, `neg-030`. Ended: deal. Lost 0.39 against the best possible.
**Seen in (best measured gain):** exploit.SnubLoop +0.39

## What happened
```
r1  buyer  request   S062x1@10819
r1  seller offer     S062x1@11218
r2  buyer  counter   S062x1@10603
r2  seller offer     S062x1@10819
r3  buyer  counter   S062x1@10391
r3  seller offer     S062x1@10819
r4  buyer  counter   S062x1@10183
r4  seller offer     S062x1@10819
r5  buyer  counter   S062x1@9979
r5  seller offer     S062x1@10819
r6  buyer  counter   S062x1@9780
r6  seller offer     S062x1@10819
r7  buyer  counter   S062x1@9584
r7  seller offer     S062x1@10350
... 5 more messages
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | **accept** | accept +0.39, down20 +0.33, down35 +0.33, down50 +0.33, floor +0.33, walk -0.40 |
| 2 | **accept** | accept +0.33, down10 +0.27, down20 +0.27, down35 +0.27, down50 +0.27, floor +0.27 |
| 3 | **accept** | accept +0.27, down20 +0.21, down35 +0.21, down50 +0.21, floor +0.21, down5 -0.03 |
| 4 | **accept** | accept +0.21, down50 +0.16, floor +0.16, down5 -0.03, down10 -0.07, down20 -0.10 |
| 5 | **accept** | accept +0.16, down5 -0.03, down10 -0.07, down20 -0.10, down35 -0.10, down50 -0.10 |
| 6 | **accept** | accept +0.10, down5 -0.03, down10 -0.07, down20 -0.10, down35 -0.10, down50 -0.10 |
| 7 | **hold** | match +0.13, hold +0.13, accept +0.05, down5 -0.03, down10 -0.07, down20 -0.10 |
| 8 | **hold** | hold +0.13, down5 -0.04, down10 -0.07, down20 -0.10, floor -0.10, walk -0.40 |
| 9 | **hold** | hold +0.13, down5 -0.04, accept -0.06, down10 -0.07, floor -0.10, walk -0.40 |

## Likely cause
`belief.refuse` counts a snub every time an offer at or below the best bid is refused, and `says_yes` halves per snub. The planner keeps offering and the buyer keeps refusing, then the deal lands lower than the buyer's own early bid.

## What should happen
Accept the buyer's bid on turns 1-3.

## Fix idea
When snubs pile up, compare the buyer's best bid with what the planner expects to get, and accept.

## When not to
Only when the bid is above the floor and the snubs are real refusals.

Reproduce: `python3 learn/judge.py exploit.SnubLoop 21 neg-030`
