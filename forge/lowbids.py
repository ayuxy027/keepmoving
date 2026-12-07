"""Low-bid buyers: some hide a reachable limit behind a low or flat bid, some really are at their limit."""
from .base import Wild


class NearFloorFlat(Wild):
    """Trigger for 02: limit just above our floor, one flat bid at 55% of it, never raised; accepts any offer within the limit."""
    feasible, zone, anchor = 1.0, (0.05, 0.35), (0.2, 0.4)

    def first(self):
        return 0.55 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", self.bids[0]


class SlowStarter(Wild):
    """Trigger for 02: bids 40% of its limit for five rounds, then climbs 12% of the gap per round; accepts within the limit."""
    feasible, zone, anchor = 0.9, (0.3, 0.95), (0.2, 0.4)

    def first(self):
        return 0.4 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn < 6:
            return "counter", self.bids[0]
        return "counter", self.bids[-1] + 0.12 * (self.limit - self.bids[-1]) + 0.01


class CutGated(Wild):
    """Trigger for 15: bids 55% of its limit and raises only after the seller's ask drops 3% or more in one step."""
    feasible, zone, anchor = 0.9, (0.3, 0.9), (0.3, 0.5)

    def first(self):
        return 0.55 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if len(self.asks) >= 2 and self.asks[-2] - self.asks[-1] >= 0.03 * self.asks[-2]:
            return "counter", self.bids[-1] + 0.45 * (self.limit - self.bids[-1])
        return "counter", self.bids[-1]


class DropMatcher(Wild):
    """Trigger for 15: bids 50% of its limit and raises by 60% of every rupee-share the seller's ask has dropped since its first offer."""
    feasible, zone, anchor = 0.9, (0.4, 0.95), (0.3, 0.5)

    def first(self):
        return 0.5 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", self.bids[0] + 0.6 * (self.asks[0] - ask) if ask else self.bids[-1]


class LateJump(Wild):
    """Trigger for 01: limit just above our floor, flat at 40% of it through round 8, then 97% of it on rounds 9 and 10; walks if no deal."""
    feasible, zone, anchor = 1.0, (0.05, 0.4), (0.2, 0.4)

    def first(self):
        return 0.4 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        return "counter", 0.97 * self.limit if self.turn >= 8 else self.bids[0]


class StepAfterTwoCuts(Wild):
    """Trigger for 04: flat at 50% of its limit until the seller's ask has fallen two rounds running, then jumps to 90% of it."""
    feasible, zone, anchor = 0.9, (0.4, 0.95), (0.3, 0.5)

    def first(self):
        return 0.5 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        two = len(self.asks) >= 3 and self.asks[-3] > self.asks[-2] * 1.01 > self.asks[-1] * 1.02
        return "counter", 0.9 * self.limit if two else self.bids[-1]


class TrueLimitFlat(Wild):
    """Lookalike for 02: reservation is below our floor and it bids exactly that, flat; cutting cannot close it."""
    feasible, zone, anchor = 0.0, (0.3, 0.9), (0.5, 0.9)

    def first(self):
        return self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", self.limit


class SelfClimber(Wild):
    """Lookalike for 15: climbs a steady 9% of its gap each round whatever the seller does; accepts within the limit."""
    feasible, zone, anchor = 0.85, (0.3, 0.9), (0.3, 0.5)

    def first(self):
        return 0.5 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", self.bids[-1] + 0.2 * (self.limit - self.bids[-1])


class FakeSqueeze(Wild):
    """Lookalike for 01: limit far below our floor, flat at that limit, then a last-round bid just under it; offers never close."""
    feasible, zone, anchor = 0.0, (0.3, 0.9), (0.5, 0.9)

    def first(self):
        return 0.8 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", self.limit if self.turn >= 10 else self.bids[0]
