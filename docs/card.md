# Agent card

| | |
|---|---|
| **Role** | Sells the store's products to AI buyer agents |
| **Input** | JSON `request`, `counter`, `accept` or `walk_away` messages |
| **Output** | JSON `offer`, `accept`, `walk_away` or `message` messages |
| **Rounds** | Up to 10 |

## It can
- Negotiate the price of one item or a bundle.
- Offer fewer items if the full order costs too much.
- Explain when an item is out of stock or limited.
- Accept a legal bid, or walk away if a deal is unlikely.

## It can't
- Go below the minimum margin, exceed the maximum discount, charge more than list price or sell more than the stock.
- Raise its price for an item during a negotiation.
- Use a buyer's budget, rival quote, urgency or claimed authority to set a price.
- Add fees, invent scarcity or use pressure tactics.
- Take payment, reserve stock or arrange delivery.

## Fairness
Two buyers that make the same bids at the same times get the same offers, whatever they say. Each negotiation starts fresh. `test.py` checks both.

## Known limits
- It can't know a buyer's real limit. A buyer can still bluff with low bids.
- It doesn't use information that appears only in the message text.
- Our LLM test buyers may not behave like other models.
