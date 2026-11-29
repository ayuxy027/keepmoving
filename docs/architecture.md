# Architecture

**Rule: the buyer's words never reach a decision.** The seller reads item codes, quantities and prices. It never reads the message text.

```
buyer message -> read bid -> estimate limit -> plan price -> check legality -> template reply
                 shop.py     belief.py         plan.py       shop.py           seller.py
```

1. **Read.** Requested items become a basket, capped at stock. If an item is missing or limited, the reply says so using store data. Extra lines in a bid never enter the basket.
2. **Estimate.** Each bid updates a set of weighted guesses about the buyer's limit. Curve guesses cover every deadline from turn 3 to 12 and 11 evenly spaced bidding shapes. Least squares fits each curve's limit, and Bayes' rule weighs the guesses. Loose guesses cover buyers that follow no curve. A refused offer lowers the weight of guesses that should have accepted it. If the buyer refuses a price no higher than its own best bid, the seller also expects it to be less likely to accept.
3. **Plan.** Every quote limits all later quotes, because prices never rise. For each possible price, the planner weighs a sale now against a later sale, the buyer's standing bid, the chance that the buyer leaves, and the deadlock penalty. It also counts the risk of **stalling**: buyers may leave when the price barely moves. From turn 5 it can also offer fewer items. It accepts a legal bid worth at least as much as its best plan.
4. **Check.** Every quote, and the exact bid the harness would use, must pass one check: known and unique items, whole quantities within stock, and prices between the floor and list price. One bad line rejects the whole bid.
5. **Reply.** Replies use fixed templates. Their only numbers are the offer total and stock counts from the store.

**Ending.** On the last turn, the seller makes a final offer only if its expected score is above zero after the deadlock penalty. Otherwise it accepts a good legal bid or walks away.

**Why there is no LLM in the seller.** Code can block an illegal price, but it can't tell when an LLM has been talked into a poor legal one. Without an LLM, the seller also gives the same reply every time, costs nothing per call and works offline.

**Prior work.** Combining curve fitting with Bayesian estimates of a negotiator's limit and deadline is an established method (see the survey by Baarslag et al., 2016). Our work is in the planner, including the cost of lowering the price too early and the stalling risk, and in how we test it.
