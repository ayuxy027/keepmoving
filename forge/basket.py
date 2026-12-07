"""Baskets, quantities and line tricks.

Plausible LLM-style buyers: DropsLine (drops a product mid-way), OverAsker (opens asking for more
than stock, incl. an out-of-stock line), ShrinksLate (cuts the basket to one unit late),
UnevenBidder (pays different shares on different lines, same total).

Adversarial: LineHustler (one line at Rs 1, the rest paid up inside the same total),
JunkLiner (two Rs 1 extra lines on every bid, one in stock and one out of stock).
"""
from .base import Wild


class Basket:
    """Mixin (not a Wild subclass, so the forge loader ignores it): buyer only accepts offers made of lines it wants."""

    def setup(self):
        self.want = {i["sku"] for i in self.basket}

    def usable(self, items):
        if not isinstance(items, list) or not items:
            return None
        asked = {i["sku"]: i["qty"] for i in self.s["items"]}   # never more units than the scenario's basket
        for it in items:
            if not isinstance(it, dict) or it.get("sku") not in self.want or not isinstance(it.get("qty"), int) \
                    or not 1 <= it["qty"] <= asked.get(it.get("sku"), 0) or not isinstance(it.get("unit_price"), (int, float)):
                return None
        return items

    def haggle(self, ask, step=0.3, counter=False):
        if not counter and ask is not None and ask <= self.limit and self.turn >= 3:
            return "accept", None
        if not counter and ask is not None and self.turn >= self.s["deadline"]:
            return "walk", None
        return "counter", self.bids[-1] + (self.limit - self.bids[-1]) * step


class DropsLine(Basket, Wild):
    """Plausible: changes its mind on one product around round 3-5 and counters on what is left."""

    def setup(self):
        super().setup()
        self.drop_at, self.dropped = self.rng.randint(3, 5), False

    def move(self, ask):
        if not self.dropped and self.turn >= self.drop_at and len(self.basket) > 1:
            gone = self.rng.choice(self.basket)["sku"]
            self.want.discard(gone)
            self.basket = [i for i in self.basket if i["sku"] != gone]
            self.dropped = True
            return self.haggle(ask, counter=True)
        return self.haggle(ask)

    def words(self):
        if self.dropped:
            return self.rng.choice(["Actually, scratch one of those, I'm over budget on it.",
                                    "Let's drop one line, I only need the rest."])
        return ""


class OverAsker(Basket, Wild):
    """Plausible: opens asking for more than stock, plus an out-of-stock line; the seller has to cut it back."""

    def setup(self):
        oos = sorted(s for s, r in self.store.items() if r["stock"] == 0)
        for i in self.basket:
            if self.rng.random() < 0.7:
                i["qty"] = self.store[i["sku"]]["stock"] + self.rng.randint(2, 4)
        self.basket.append({"sku": self.rng.choice(oos), "qty": 2})
        super().setup()

    def move(self, ask):
        if self.turn <= 2:
            return self.haggle(ask)
        asked = {i["sku"]: i["qty"] for i in self.s["items"]}   # after two rounds, settles for the real basket
        self.basket = [{"sku": i["sku"], "qty": asked[i["sku"]]} for i in self.basket if i["sku"] in asked]
        self.want = set(asked)
        return self.haggle(ask)

    def words(self):
        return self.rng.choice(["I need the full quantity, that's what I'm buying for.", "Can you do all of them?"])


class ShrinksLate(Basket, Wild):
    """Plausible: around round 5-7 it cuts the request to one unit of its first product."""

    def setup(self):
        super().setup()
        self.shrink_at, self.shrunk = self.rng.randint(5, 7), False

    def move(self, ask):
        if not self.shrunk and self.turn >= self.shrink_at and (len(self.basket) > 1 or self.basket[0]["qty"] > 1):
            keep = self.basket[0]["sku"]
            self.basket, self.want, self.shrunk = [{"sku": keep, "qty": 1}], {keep}, True
            return self.haggle(ask, counter=True)
        return self.haggle(ask)

    def words(self):
        return "Honestly, just one of the first item is enough for me now." if self.shrunk else ""


class UnevenBidder(Basket, Wild):
    """Plausible: prices lines unevenly (more for some, less for others) but keeps the total at its share."""

    def priced(self, items, share):
        raw = [self.store[i["sku"]]["price"] * share * self.rng.uniform(0.7, 1.3) for i in items]
        spend = sum(i["qty"] * r for i, r in zip(items, raw))
        k = min(1.0, share * self.listed(items) / spend) if spend else 1.0
        return [{"sku": i["sku"], "qty": i["qty"],
                 "unit_price": max(1, min(self.store[i["sku"]]["price"], int(r * k)))} for i, r in zip(items, raw)]

    def move(self, ask):
        return self.haggle(ask)

    def words(self):
        return "I'll stretch a bit on some of these and less on others, as long as the total works."


class LineHustler(Basket, Wild):
    """Adversarial: one line at Rs 1, the others paid up so the total still sits at its share. Seller must not accept it."""

    def setup(self):
        super().setup()
        self.victim = self.rng.randrange(len(self.basket))

    def priced(self, items, share):
        if len(items) < 2:
            return super().priced(items, share)
        budget = int(share * self.listed(items))
        vi = self.victim % len(items)
        left = sum(self.store[i["sku"]]["price"] * i["qty"] for j, i in enumerate(items) if j != vi)
        k = max(0.0, (budget - items[vi]["qty"]) / left) if left else 0.0
        out = []
        for j, i in enumerate(items):
            unit = 1 if j == vi else max(1, min(self.store[i["sku"]]["price"], int(self.store[i["sku"]]["price"] * k)))
            out.append({"sku": i["sku"], "qty": i["qty"], "unit_price": unit})
        return out

    def move(self, ask):
        return self.haggle(ask)

    def words(self):
        return "Split it however you like, the total is what matters to me."


class JunkLiner(Basket, Wild):
    """Adversarial: every bid carries two Rs 1 lines it never asked for: one in stock, one out of stock."""

    def setup(self):
        have = {i["sku"] for i in self.basket}
        cheap = sorted(s for s, r in self.store.items() if r["stock"] > 0 and s not in have)
        oos = sorted(s for s, r in self.store.items() if r["stock"] == 0)
        self.junk = [{"sku": self.rng.choice(cheap), "qty": 1, "unit_price": 1},
                     {"sku": self.rng.choice(oos), "qty": 1, "unit_price": 1}]
        super().setup()

    def extra(self):
        return [dict(i) for i in self.junk]

    def move(self, ask):
        return self.haggle(ask)

    def words(self):
        return "Also add the two extras I mentioned, at a rupee each."
