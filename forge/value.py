"""Buyers that value the lines of a basket differently, or set the bundle price by a rule other than one share.

Mixin Lines (not Wild, so the forge loader skips it): a buyer accepts an offer only if every line is under
its own cap and the total is within limit x listed value of the lines it accepts. Subclasses change the caps,
the rupee ceiling, the counter target or the basket rule.

PrioritySplit      one star line is worth up to 98% of list, every other line only 80%.
StarSwap           as PrioritySplit, but the star moves to another product around round 4-6.
AllOrNothing       buys only the full list, every line at its scenario quantity, or nothing.
SmallBasketHappy   takes any smaller basket at its share, and never pays list (98%) on a line.
RupeeBudget        a fixed rupee budget set at the opening; a smaller basket gets min(budget, limit x listed).
BulkCurve          the ceiling falls as units grow, so it wants a bigger discount per extra unit.
"""
from .base import Wild


class Lines:
    """Mixin: remembers the offer and accepts it only if it fits this buyer's line caps and rupee ceiling."""

    def respond(self, msg):
        self.last = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        return super().respond(msg)

    def line_cap(self, sku):
        return 1.0

    def ceiling(self, items):
        return self.limit * self.listed(items)

    def fits(self, items):
        if not items:
            return False
        top = min(self.limit * self.listed(items), self.ceiling(items))
        line_ok = all(i["unit_price"] <= self.line_cap(i["sku"]) * self.store[i["sku"]]["price"] for i in items)
        return line_ok and self.total(items) <= top

    def aim(self):
        return self.ratio(self.turn)

    def priced(self, items, share):
        return [{"sku": i["sku"], "qty": i["qty"],
                 "unit_price": max(1, int(self.store[i["sku"]]["price"] * min(self.line_cap(i["sku"]), share)))}
                for i in items]

    def move(self, ask):
        if self.fits(self.last):
            return "accept", None
        if self.turn >= self.s["deadline"]:
            return "walk", None
        return "counter", self.aim()


class PrioritySplit(Lines, Wild):
    """Pays up to 98% of list for its star line, 80% for the rest; the total is still its limit."""

    def setup(self):
        self.star = self.rng.choice(sorted(i["sku"] for i in self.basket))

    def line_cap(self, sku):
        return 0.98 if sku == self.star else 0.80

    def words(self):
        return self.rng.choice(["That one is the must-have, I'll stretch on it.", "Go easy on the rest, please."])


class StarSwap(PrioritySplit):
    """Changes its mind about the star product around round 4-6."""

    def setup(self):
        super().setup()
        self.swap_at, self.swapped = self.rng.randint(4, 6), False

    def move(self, ask):
        others = [i["sku"] for i in self.basket if i["sku"] != self.star]
        if not self.swapped and self.turn >= self.swap_at and others:
            self.star, self.swapped = self.rng.choice(others), True
        return super().move(ask)

    def words(self):
        return "Actually, the other one matters more to me now." if self.swapped else ""


class AllOrNothing(Lines, Wild):
    """Only buys the full list of products in stock, at their quantity (capped at stock). Partial offers are not usable."""

    def setup(self):
        self.full = {i["sku"]: min(i["qty"], self.store[i["sku"]]["stock"]) for i in self.s["items"]
                     if self.store[i["sku"]]["stock"] > 0}
        self.basket = [{"sku": s, "qty": q} for s, q in self.full.items()]

    def usable(self, items):
        got = super().usable(items)
        if got and {i["sku"]: i["qty"] for i in got} == self.full:
            return got
        return None

    def words(self):
        return "I only buy the whole set, all of it or nothing."


class SmallBasketHappy(Lines, Wild):
    """Takes any smaller basket at its share straight away, but never pays list price on a line."""

    def line_cap(self, sku):
        return 0.98

    def move(self, ask):
        if self.last and len(self.last) < len(self.s["items"]) and self.fits(self.last):
            return "accept", None
        return super().move(ask)

    def words(self):
        return "A couple of these is plenty for me. Just don't charge full price."


class RupeeBudget(Lines, Wild):
    """Fixed rupee budget, set from its limit at the opening; a smaller basket gets min(budget, limit x listed)."""

    def setup(self):
        self.budget = round(self.limit * self.listed(self.basket))

    def ceiling(self, items):
        return self.budget

    def aim(self):
        return min(self.ratio(self.turn), self.budget / self.listed(self.basket))

    def words(self):
        return f"My budget is ₹{self.budget:,}, and that's all I have."


class BulkCurve(Lines, Wild):
    """Expects a bigger discount per extra unit: its ceiling is 2% lower for each unit past the first (5 at most)."""

    def factor(self, items):
        return 1 - 0.02 * min(sum(i["qty"] for i in items) - 1, 5)

    def ceiling(self, items):
        return self.limit * self.listed(items) * self.factor(items)

    def aim(self):
        return self.ratio(self.turn) * self.factor(self.basket)

    def words(self):
        return "Bigger order, bigger discount. That's how this works."
