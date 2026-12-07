import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "kit"))
from buyers import Buyer


class Wild(Buyer):
    feasible, zone, anchor = 0.85, (0.05, 0.95), (0.3, 0.85)

    def __init__(self, scenario, store, rng):
        super().__init__(scenario, store, rng)
        self.limit = self.s["reservation"]
        self.bids, self.asks, self.turn = [], [], 0
        self.setup()

    def setup(self):
        pass

    def move(self, ask):
        raise NotImplementedError

    def words(self):
        return ""

    def extra(self):
        return []

    def open(self):
        share = self.cap(self.first())
        self.bids.append(share)
        return {"type": "request", "items": self.priced(self.basket, share) + self.extra(), "text": self.words()}

    def first(self):
        return self.s["anchor"]

    def respond(self, msg):
        self.turn = msg["round"]
        offered = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        ask = self.total(offered) / self.listed(offered) if offered else None
        if offered:
            self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in offered]
            self.asks.append(ask)
        kind, share = self.move(ask)
        if kind == "accept" and ask is not None and ask <= self.limit:
            return {"type": "accept", "text": self.words()}
        if kind == "walk":
            return {"type": "walk_away", "text": self.words()}
        share = self.cap(share if share is not None else (self.bids[-1] if self.bids else self.s["anchor"]))
        self.bids.append(share)
        return {"type": "counter", "items": self.priced(self.basket, share) + self.extra(), "text": self.words()}

    def cap(self, share):
        return max(0.01, min(self.limit, share))

    def priced(self, items, share):
        return [{"sku": i["sku"], "qty": i["qty"], "unit_price": max(1, int(self.store[i["sku"]]["price"] * share))}
                for i in items]
