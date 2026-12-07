from .base import Wild


class QuickStrike(Wild):
    """Trigger for 03: steps up 12% of its gap each round and walks at round 3 if the seller has cut under 10 points in total."""

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 3 and ask is not None and self.asks[0] - ask < 0.10:
            return "walk", None
        cur = self.bids[-1]
        return "counter", cur + (self.limit - cur) * 0.12


class TwoStrikes(Wild):
    """Trigger for 03: holds its bid and walks the second time it sees an ask more than 15% over its limit."""

    def setup(self):
        self.strikes = 0

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if ask is not None and ask > self.limit * 1.15:
            self.strikes += 1
            if self.strikes >= 2:
                return "walk", None
        return "counter", self.bids[-1] + (self.limit - self.bids[-1]) * 0.05


class RealCutOnly(Wild):
    """Trigger for 18: moves 60% of the gap only after a seller cut of 4 points or more, walks after three small cuts in a row."""

    def setup(self):
        self.stalls = 0

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        cur = self.bids[-1]
        step = self.asks[-2] - self.asks[-1] if ask is not None and len(self.asks) > 1 else 0.0
        if step >= 0.04:
            self.stalls = 0
            return "counter", cur + (self.limit - cur) * 0.6
        self.stalls += 1
        if self.stalls >= 3:
            return "walk", None
        return "counter", cur


class LineCapper(Wild):
    """Trigger for 12: caps the dearest line of a basket at 70% of list (others 95%) and walks at round 5 if it is still above."""
    feasible, zone, anchor = 0.85, (0.55, 0.95), (0.3, 0.6)

    def setup(self):
        self.star = max(self.basket, key=lambda i: self.store[i["sku"]]["price"])["sku"]
        self.last = None

    def line_cap(self, sku):
        return 0.70 if sku == self.star and len(self.basket) > 1 else 0.95

    def respond(self, msg):
        self.last = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        return super().respond(msg)

    def priced(self, items, share):
        return [{"sku": i["sku"], "qty": i["qty"],
                 "unit_price": max(1, int(self.store[i["sku"]]["price"] * min(self.line_cap(i["sku"]), share)))}
                for i in items]

    def move(self, ask):
        lines_ok = self.last and all(i["unit_price"] <= self.line_cap(i["sku"]) * self.store[i["sku"]]["price"]
                                     for i in self.last)
        if lines_ok and ask <= self.limit:
            return "accept", None
        if self.turn >= 5:
            return "walk", None
        cur = self.bids[-1]
        return "counter", cur + (self.limit - cur) * 0.25


class WaitsForDrop(Wild):
    """Trigger for 13: bids a flat 60% of its limit, predicts the seller's later prices and walks at round 4 if the ask is still above its limit."""
    anchor = (0.2, 0.5)

    def first(self):
        return self.limit * 0.6

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 4:
            return "walk", None
        return "counter", self.bids[0] * (1 + 0.04 * self.turn)


class JumpAtTwo(Wild):
    """Trigger for 14: lowballs at round 1, jumps to 97% of its limit at round 2, holds, and walks at round 3 if no offer fits."""
    anchor = (0.15, 0.4)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 3:
            return "walk", None
        if self.turn == 1:
            return "counter", self.bids[0]
        return "counter", self.limit * 0.97


class TokenLine(Wild):
    """Trigger for 11: bids the limit share on cheap lines but a token 1 on the dearest line, then walks at round 6 unless the ask fits."""
    feasible, zone, anchor = 0.85, (0.5, 0.95), (0.4, 0.7)

    def setup(self):
        self.star = max(self.basket, key=lambda i: self.store[i["sku"]]["price"])["sku"]

    def priced(self, items, share):
        out = super().priced(items, share)
        if len(out) > 1:
            for i in out:
                if i["sku"] == self.star:
                    i["unit_price"] = 1
        return out

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 6:
            return "walk", None
        cur = self.bids[-1]
        return "counter", cur + (self.limit - cur) * 0.2


class SteadyClimber(Wild):
    """Lookalike for 07: rises 10% of its gap every round, never leaves before round 10, accepts any ask within its limit."""

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        cur = self.bids[-1]
        return "counter", cur + (self.limit - cur) * 0.10


class LateAccepter(Wild):
    """Lookalike for 05: holds its low bid for four rounds, jumps near its limit at round 5 and accepts only after that."""

    def move(self, ask):
        if self.turn >= 5 and ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 12:
            return "walk", None
        if self.turn < 5:
            return "counter", self.bids[0]
        return "counter", self.limit * 0.96


class NearLimitOpener(Wild):
    """Lookalike for 13: opens at 90% of its limit, creeps up, and takes any ask within its limit; a big early cut only gives money away."""
    anchor = (0.5, 0.9)

    def first(self):
        return self.limit * 0.9

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 8:
            return "walk", None
        cur = self.bids[-1]
        return "counter", cur + (self.limit - cur) * 0.3
