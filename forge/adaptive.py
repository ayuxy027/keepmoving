"""Adaptive buyers: each one reads the seller's own moves and changes its strategy.

MirrorCurve     copies the seller's concession curve: its bid climbs as the seller's offer falls.
WeaknessReader  holds firm while the seller is conceding fast, and only moves when it slows down.
StallBreaker    notices the seller has stopped moving and jumps close to its limit to force a close.
FloorEstimator  fits the seller's concession series, estimates its floor, and bids just above it.
ImpatientTurn   patient for the seller's first three offers, then impatient: takes any offer in its limit.
"""
from .base import Wild


class MirrorCurve(Wild):
    """Copies the seller's concession curve: its own bid climbs by the same fraction of its opening-to-limit
    gap as the seller has dropped of its opening offer, so the two curves stay in step. Walks at round 10."""

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        if ask is None:
            return "counter", self.bids[-1]
        drop = (self.asks[0] - ask) / self.asks[0]
        progress = min(1.0, drop / 0.4)          # seller's usual total drop, assumed, ~40% of its opener
        return "counter", max(self.bids[-1], self.bids[0] + (self.limit - self.bids[0]) * progress)


class WeaknessReader(Wild):
    """A seller that drops fast looks weak: hold the bid and refuse its limit-level offers until it slows."""

    def move(self, ask):
        if ask is not None and ask <= self.limit and (self.turn >= 7 or self.seller_stalled()):
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        cur = self.bids[-1]
        if self.seller_slow():
            return "counter", cur + (self.limit - cur) * 0.35
        return "counter", cur + (self.limit - cur) * 0.08

    def seller_slow(self):
        return len(self.asks) < 2 or self.asks[-2] - self.asks[-1] < 0.03

    def seller_stalled(self):
        """Two offers in a row that barely moved: the seller has run out of room."""
        return len(self.asks) >= 3 and self.asks[-3] - self.asks[-1] < 0.01


class StallBreaker(Wild):
    """Concedes slowly while the seller moves; if the seller's last two offers barely differ, it jumps near its limit."""

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        cur = self.bids[-1]
        stalled = len(self.asks) >= 3 and abs(self.asks[-1] - self.asks[-3]) < 0.01
        if stalled:
            return "counter", cur + (self.limit * 0.97 - cur)
        return "counter", cur + (self.limit - cur) * 0.2


class FloorEstimator(Wild):
    """Fits a geometric series to the seller's last offers to estimate its floor, then bids just above it (within its limit)."""

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        cur = self.bids[-1]
        est = self.floor_estimate()
        if est is None:
            return "counter", cur + (self.limit - cur) * 0.15
        target = min(self.limit, est * (1 + self.rng.uniform(0.0, 0.02)))
        return "counter", max(cur, target)

    def floor_estimate(self):
        if len(self.asks) < 3:
            return None
        d0, d1 = self.asks[-3] - self.asks[-2], self.asks[-2] - self.asks[-1]
        if d0 <= 0 or d1 <= 0:
            return None
        r = min(0.95, d1 / d0)
        return self.asks[-1] - d1 * r / (1 - r)


class ImpatientTurn(Wild):
    """Patient for the seller's first three offers (small moves, accepts only near its bid); after the third
    offer it turns impatient: concedes half the gap each round and takes any offer inside its limit."""

    def move(self, ask):
        cur = self.bids[-1]
        if len(self.asks) < 3:
            if ask is not None and ask <= cur + 0.01:
                return "accept", None
            return "counter", cur + (self.limit - cur) * 0.1
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        return "counter", cur + (self.limit - cur) * 0.5
