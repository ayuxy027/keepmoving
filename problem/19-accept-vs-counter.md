# 19. Accepting a bid early when holding a bit longer pays

**Example:** `basket.OverAsker`, seed 21, `neg-078`. Ended: deal. Lost 0.33 against the best possible.
**Seen in (best measured gain):** basket.OverAsker +0.21, timing.RepeatThenJump +0.21, crowd.halfway +0.12

## What happened
```
r1  buyer  request   S005x1@214 S021x2@276
r1  seller offer     S005x1@670
r2  buyer  counter   S005x1@355
r2  seller offer     S005x1@632
r3  buyer  counter   S005x1@454
r3  seller offer     S005x1@536
r4  buyer  accept    
```

## Measured moves
| turn | measured | moves vs the planner (mean score change) |
|---|---|---|
| 1 | keep | floor -0.02, walk -0.64 |
| 2 | keep | floor -0.02, walk -0.64 |
| 3 | **hold** | hold +0.21, floor -0.02, walk -0.64 |

## Likely cause
Same accept rule as 09: the bid beats the expected score on that turn, but the buyer would have gone higher within a turn or two.

## What should happen
Hold or counter instead of accepting.

## Fix idea
Add a margin to the accept rule early in the game.

## When not to
Not near the end.

Reproduce: `python3 learn/judge.py basket.OverAsker 21 neg-078`
