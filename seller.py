from belief import Belief
from plan import quote
from shop import Shop, rows

TRIM_FROM = 5
TRIM_RISK = 0.85


class Seller:
    def __init__(self, store, policy):
        self.shop, self.rounds = Shop(store, policy), policy["max_rounds"]
        self.start(None)

    def start(self, negotiation_id):
        self.basket, self.belief, self.bid, self.offer = {}, None, None, None
        self.cap, self.turn, self.note = 1.0, 0, ""

    def respond(self, message):
        message = message if isinstance(message, dict) else {}
        given = message.get("round")
        self.turn = given if isinstance(given, int) and not isinstance(given, bool) else self.turn + 1
        items = message.get("items")
        self._listen(message.get("type"), items)
        if not self.basket:
            if rows(items) or self.turn >= self.rounds:
                return {"type": "walk_away", "text": f"Sorry, I can't supply that request. {self.note}".strip()}
            return {"type": "message", "text": "Please send the product codes and quantities you would like."}
        return self._decide()

    def _listen(self, kind, items):
        if kind not in ("request", "counter"):
            return
        if isinstance(items, list) and items and all(isinstance(i, dict) and "unit_price" in i for i in items):
            self.bid = items
        if not self.basket:
            self.basket, self.note = self.shop.basket(items), self.shop.shortages(items)
            if not self.basket:
                return
            self.belief = Belief(self.shop.share(self.basket), self.rounds)
        if self.offer:
            self.belief.refuse(self.turn - 1, self.offer)
            self.offer = None
        bid = self.shop.bid(items, self.basket)
        if bid:
            self.belief.hear(self.turn - 1, bid)

    def _decide(self):
        shop, potential = self.shop, self.shop.potential(self.basket)
        guesses, best = self.belief.guesses(), None
        baskets = shop.subsets(self.basket) if self.turn >= TRIM_FROM else [self.basket]
        for basket in baskets:
            share, full = shop.share(basket), shop.potential(basket) / potential
            least = shop.profit(shop.quote(basket, 0)) / potential
            held = (self.belief.best - share) / (1 - share) if share < 1 else None
            score, level = quote(self.belief, guesses, self.turn, share, full, least, self.cap, held)
            ranked = score if basket == self.basket else score * TRIM_RISK
            if best is None or ranked > best[0]:
                best = ranked, basket, level
        score, basket, level = best

        if shop.legal(self.bid) and shop.profit(self.bid) / potential >= score:
            return {"type": "accept", "text": "Agreed. Thank you."}
        if score <= 0 and self.turn >= self.rounds:
            return {"type": "walk_away", "text": "We can't agree on a price, so I'll stop here. Thank you."}
        items = shop.quote(basket, level)
        if not shop.legal(items):
            return {"type": "walk_away", "text": "Sorry, I can't make a valid offer."}
        self.cap = min(self.cap, level)
        total = sum(i["qty"] * i["unit_price"] for i in items)
        self.offer = total / shop.listed(basket)
        return {"type": "offer", "items": items, "text": f"I can offer these items for ₹{total:,} in total. {self.note}".strip()}
