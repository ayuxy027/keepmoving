import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "kit"))
from buyers import Buyer


class Irregular(Buyer):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.5, 0.8)
    patience = (6, 12)

    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        self.limit, self.now = self.s["reservation"], self.s["anchor"]
        self.leave, self.asked = rng.randint(*self.patience), None

    def priced(self, items, ratio):
        return [{"sku": i["sku"], "qty": i["qty"], "unit_price": max(1, int(self.store[i["sku"]]["price"] * ratio))}
                for i in items]

    def respond(self, msg):
        offered = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        ask = self.total(offered) / self.listed(offered) if offered else None
        if offered:
            self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in offered]
            if ask <= self.limit and self.takes(ask, msg["round"]):
                return {"type": "accept", "text": "Deal."}
        if msg["round"] >= self.leave:
            return {"type": "walk_away", "text": "No deal, thanks."}
        self.now = min(self.limit, max(self.now, self.move(ask, msg["round"])))
        self.asked = ask if ask is not None else self.asked
        bid = self.priced(self.basket, self.now)
        return {"type": "counter", "items": bid, "text": f"I can do ₹{self.total(bid):,}."}

    def takes(self, ask, turn):
        return ask <= self.now * 1.02 or self.rng.random() < 0.3 + 0.06 * turn


class Mirror(Irregular):
    def move(self, ask, turn):
        return self.now + (max(0.0, self.asked - ask) if ask and self.asked else 0.01)


class Halfway(Irregular):
    def move(self, ask, turn):
        return self.now + (ask - self.now) * self.rng.uniform(0.15, 0.4) if ask else self.now


class Firm(Irregular):
    patience = (4, 7)

    def move(self, ask, turn):
        return self.now + (self.limit * 0.98 - self.now) * (0.6 if turn == 1 else 1.0) if turn <= 2 else self.now


class Jumpy(Irregular):
    def move(self, ask, turn):
        return self.now + (self.limit - self.now) * self.rng.uniform(0.3, 0.8) if self.rng.random() < 0.4 else self.now


class Hurried(Irregular):
    patience = (2, 5)

    def move(self, ask, turn):
        return self.now + (self.limit - self.now) * 0.5


class Wobbly(Irregular):
    def move(self, ask, turn):
        target = self.s["anchor"] + (self.limit - self.s["anchor"]) * min(1, turn / self.leave) ** 1.5
        return target + self.rng.uniform(-0.02, 0.02)


BUYERS = {c.__name__.lower(): c for c in (Mirror, Halfway, Firm, Jumpy, Hurried, Wobbly)}
