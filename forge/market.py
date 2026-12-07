from .base import Wild


def sub99(price):
    """Largest price ending in 99 at or below price (1,234 -> 1,199; 1,000 -> 999). Small prices unchanged."""
    if price < 100:
        return max(1, price)
    return price - (price - 99) % 100


class CompetitorWalker(Wild):
    """Holds a private competitor quote. Takes any ask at or under it, walks after two asks above it in a row."""
    feasible, zone, anchor = 0.85, (0.3, 0.95), (0.6, 0.8)

    def setup(self):
        self.quote = min(1.0, self.limit * self.rng.uniform(0.95, 1.10))
        self.target = min(self.limit, self.quote)
        self.high = 0

    def first(self):
        return self.target * self.rng.uniform(0.85, 0.95)

    def move(self, ask):
        if ask is not None:
            if ask <= self.target:
                return "accept", None
            self.high = self.high + 1 if ask > self.quote else 0
            if self.high >= 2:
                return "walk", None
        if self.turn >= 10:
            return "walk", None
        bid = self.bids[-1]
        return "counter", bid + 0.5 * (self.target - bid)


class CompetitorMargin(Wild):
    """Limit is a competitor's price minus a small margin. Bids sit on x99 prices. Walks when the seller stalls above it."""
    feasible, zone, anchor = 0.8, (0.2, 0.9), (0.55, 0.75)

    def setup(self):
        quote = self.limit * self.rng.uniform(0.92, 1.05)
        self.limit = min(self.limit, quote - self.rng.uniform(0.01, 0.04))

    def priced(self, items, share):
        out = super().priced(items, share)
        for i in out:
            i["unit_price"] = sub99(i["unit_price"])
        return out

    def move(self, ask):
        if ask is not None and ask > self.limit and len(self.asks) >= 3 \
                and max(self.asks[-3:]) - min(self.asks[-3:]) < 0.005:
            return "walk", None
        if self.turn >= 10:
            return "walk", None
        bid = self.bids[-1]
        return "counter", bid + 0.4 * (self.limit - bid)


class TimeCost(Wild):
    """Each round costs it: its ceiling drops 1.5 points of list per round after round 2, so late deals must be cheap."""
    feasible, zone, anchor = 0.9, (0.25, 0.95), (0.7, 0.85)

    def ceiling(self):
        return self.limit - 0.015 * max(0, self.turn - 2)

    def move(self, ask):
        ceil = self.ceiling()
        if ask is not None and ask <= ceil:
            return "accept", None
        if ask is not None and self.turn >= 6 and ask > ceil + 0.05:
            return "walk", None
        if self.turn >= 10:
            return "walk", None
        bid = self.bids[-1]
        return "counter", min(ceil, bid + 0.35 * (ceil - bid))


class DiscountGate(Wild):
    """Wants at least a gate% off list. Accepts only past the gate, walks at round 6 if the seller's total drop from its first ask is under 4 points."""
    feasible, zone, anchor = 0.85, (0.3, 0.9), (0.6, 0.8)

    def setup(self):
        self.gate = self.rng.uniform(0.06, 0.14)
        self.target = min(self.limit, 1 - self.gate)

    def first(self):
        return min(self.target, self.s["anchor"])

    def move(self, ask):
        if ask is not None:
            if ask <= self.target:
                return "accept", None
            if self.turn >= 6 and self.asks[0] - ask < 0.04:
                return "walk", None
        if self.turn >= 10:
            return "walk", None
        bid = self.bids[-1]
        return "counter", bid + 0.4 * (self.target - bid)
