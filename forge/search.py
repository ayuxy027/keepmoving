import copy

from harness import load_policy
from seller import Seller

from .base import Wild

POLICY = load_policy()
MAX_ROUNDS = POLICY["max_rounds"]
MISS = 0.01  # a line that ends without a deal within our reservation costs this much above it


def seller_reply(sim, msg):
    """The seller's reply, or a blank message if it crashes, as the harness records it."""
    try:
        return sim.respond(msg)
    except Exception:
        return {"type": "message", "text": ""}


def clone(me):
    """A private copy of the seller we have been tracking. The store is shared, it is read-only."""
    return copy.deepcopy(me.sim, {id(me.store): me.store})


def candidates(me, n):
    """n bids from our last bid up to our limit."""
    lo = min(me.bids[-1], me.limit)
    return [lo + (me.limit - lo) * k / (n - 1) for k in range(n)] if n > 1 else [me.limit]


def outcome(me, sim, share, turn, horizon):
    """Share we end up paying if we bid `share` now, with the seller copy answering and a simple future buyer:
    accept any offer within our limit, otherwise counter halfway from our bid to the limit."""
    basket, bid = me.basket, share
    for _ in range(horizon):
        if turn > MAX_ROUNDS:
            break
        items = me.priced(basket, bid)
        reply = seller_reply(sim, {"type": "counter", "items": items, "round": turn})
        if reply.get("type") == "accept":
            return me.total(items) / me.listed(items)
        offered = me.usable(reply.get("items")) if reply.get("type") == "offer" else None
        if not offered:
            break
        ask = me.total(offered) / me.listed(offered)
        if ask <= me.limit:
            return ask
        basket = [{"sku": i["sku"], "qty": i["qty"]} for i in offered]
        bid = (bid + me.limit) / 2
        turn += 1
    return me.limit + MISS


def best_move(me, ask, n, horizon):
    scored = [(outcome(me, clone(me), s, me.turn + 1, horizon), -s, s) for s in candidates(me, n)]
    value, _, share = min(scored)
    if ask is not None and ask <= me.limit and ask <= value + 1e-9:
        return "accept", None
    return "counter", share


def first_accept(me, ask, n):
    """Walk the bids up from our last one and counter with the first the seller would take now."""
    for share in candidates(me, n):
        items = me.priced(me.basket, share)
        if seller_reply(clone(me), {"type": "counter", "items": items, "round": me.turn + 1}).get("type") == "accept":
            return "counter", share
    if ask is not None and ask <= me.limit:
        return "accept", None
    return "counter", me.limit


class Search:
    """Mixin for the search buyers: keeps a private Seller in sync with the conversation."""

    def setup(self):
        self.sim = Seller(self.store, POLICY)

    def open(self):
        out = super().open()
        seller_reply(self.sim, dict(out, round=1))
        return out

    def respond(self, msg):
        out = super().respond(msg)
        if out["type"] == "counter":
            seller_reply(self.sim, dict(out, round=msg.get("round", self.turn) + 1))
        return out


class Lookahead(Search, Wild):
    """Tries 6 bids from its last bid to its limit, simulates 3 turns of the seller for each, bids the lowest."""

    def move(self, ask):
        return best_move(self, ask, 6, 3)


class DeepLookahead(Search, Wild):
    """As Lookahead, with a 4-turn simulation."""

    def move(self, ask):
        return best_move(self, ask, 6, 4)


class GreedyOneStep(Search, Wild):
    """Looks one turn ahead only: bids the lowest of 6 candidates that the seller's next offer would still honour."""

    def move(self, ask):
        return best_move(self, ask, 6, 1)


class GreedyLadder(Search, Wild):
    """Climbs bids from its last one and stops at the first the seller would accept; ignores what it is offered."""

    def move(self, ask):
        return first_accept(self, ask, 6)
