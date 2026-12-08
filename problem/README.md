# Problems

Where the seller loses points, found by `learn/judge.py`: every allowed move is forced at each turn, the buyer's random choices are redrawn 5 times, and the kit's `score_one` scores each move. A move is a *should* only if it gains at least +0.05 on average and wins at least 4 of 5 replays. Examples come from seed 21.

| # | Problem | Buyers | Best measured gain | Should |
|---|---|---|---|---|
| [01](01-last-turn-walk.md) | Walking away on the last turn when any offer would close | 2 | +0.82 | On turn 10, make a final offer (a small cut from the planner's price) instead of walking |
| [02](02-frozen-low-bidder.md) | Price frozen for 10 turns against a buyer who keeps bidding low | 1 | +0.91 | Lower the price by a small step early (down5 or down10 on turns 1-5) |
| [03](03-slow-vs-early-leaver.md) | Conceding too slowly for a buyer who leaves early | 5 | +0.88 | On turns 1-2, a larger cut (down20 or down35) |
| [04](04-clone-deadlock.md) | Deadlock with buyers that simulate our seller | 2 | +1.08 | A real cut on turn 1 (down20 to down50) breaks the wait |
| [05](05-cliff-drop-turn3.md) | Price drops to the floor in one step on turn 3 | 5 | +0.26 | Hold the previous price on turn 3 |
| [06](06-late-cliff-drop.md) | A late one-step drop to the floor | 3 | +0.21 | Hold the previous price on that turn |
| [07](07-chases-fake-low-curve.md) | Conceding fast to a buyer who starts very low and rises | 3 | +0.46 | Hold the price on turns 1-3 |
| [08](08-noisy-bids.md) | Overreacting to noisy bids | 4 | +0.16 | Hold the price for a turn or two |
| [09](09-early-accept-zigzag.md) | Accepting a zigzag or mirrored bid too early | 2 | +0.15 | Hold instead of accepting on that turn |
| [10](10-snub-loop.md) | Not accepting a buyer who refuses every offer at or below its best bid | 1 | +0.39 | Accept the buyer's bid on turns 1-3 |
| [11](11-basket-walk.md) | Walking away from a basket buyer who changes lines | 3 | +0.69 | A larger early cut (down20 to down50 on turns 1-3) |
| [12](12-line-caps.md) | One shared discount level for all lines | 4 | +0.66 | A larger early cut (down35 to down50), which gets the capped line under its cap |
| [13](13-search-opens-high.md) | Opening too high for look-ahead buyers | 2 | +0.24 | A bigger first cut (down35 or down50 on turn 1), which closes earlier and higher |
| [14](14-early-jump-buyers.md) | Missing an early close with buyers who jump later | 4 | +0.30 | A small to medium cut on turns 1-2 (down5 to down20) |
| [15](15-reciprocity-freeze.md) | Both sides waiting for the other to move | 1 | +0.88 | Small cuts every turn (down5 or down10) from turn 1 |
| [16](16-junk-deadlock.md) | Deadlock with a buyer who never sends a usable bid | 3 | +0.54 | Walk once the buyer has sent several unusable bids in a row (turns 6-8), or offer the floor early once |
| [17](17-stall-accept.md) | Accepting a stalling buyer's bid when a small counter would do better | 3 | +0.16 | Offer a small cut (down5) instead of accepting |
| [18](18-movement-gated.md) | Buyers who only move when we move enough | 3 | +0.22 | down5 to down20 on turns 1-2 |
| [19](19-accept-vs-counter.md) | Accepting a bid early when holding a bit longer pays | 3 | +0.21 | Hold or counter instead of accepting |
| [20](20-phantom-losses.md) | Losses no move can recover | 8 | +0.00 | Nothing: the planner's moves were as good as any |

Notes for training data:
- Several basket buyers play the same negotiation on single-item cases (for example neg-076 and neg-078 for LineHustler, DropsLine, ShrinksLate and OverAsker). Remove duplicates before training.
- The value buyers AllOrNothing, RupeeBudget and SmallBasketHappy give the same measured moves on these cases too.
- Problem 20 turns are labelled 'keep' or left out, never as a change.

Head and advisor experiments (Dec 8):
- Case memory (k=5, 80% agreement, grouped moves) gains on hard generated families (+0.90 held-out, 95% interval +0.33 to +1.46) but is about 0 on the Round 1 suites and on GLM/Qwen buyers, so it ships off.
- functionBeluga (Hammer 2.0 0.5B, LoRA on the case library): cycle 1 (exact labels) reached +0.001 per turn on validation after one epoch and changed 58% of moves; cycle 2 (grouped tools, soft targets, 10,300 rows) collapsed to always calling plan. About 0.8 s per turn on a GPU. Stopped; numeric case memory is better and 250 times faster.
- Curve-only kit recognition held the price for some LLM buyers and busy ones left (about -0.5 on GLM and Qwen); removed once message-template recognition covered the kit.
- functionBeluga cycle 3 (classifier heads on Hammer 2.0 0.5B, change-or-keep then move group, case-memory suggestion in the input): beat case memory on single turns after one epoch (validation +0.0109 vs +0.0074, test +0.0058 vs -0.0014), then overfit at epoch 2. In whole negotiations it tied case memory on crowd (+0.20 vs +0.00 against core, both within noise) and held-out families (+0.34 vs +0.38), and led only on training families its retrieval already covers. 72 ms per turn on a T4, an estimated 2 to 5 s on a laptop CPU. Not shipped; case memory (k=9, 80% agreement, grouped) stays the default head.
- Case memory with k=9 became safe to ship once two things were added: about 2,000 more judged crowd turns, and the rule that the head may not answer an acceptable bid with an unmoved price (a GLM buyer walked after "You didn't move at all").
