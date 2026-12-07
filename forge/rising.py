from .base import Wild


class LinearClimber(Wild):
    """Trigger for 05: opens mid-way and adds the same step every round up to its limit at round 10, accepting once the ask is in reach."""
    feasible, zone, anchor = 0.95, (0.6, 0.95), (0.45, 0.6)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 8:
            return "accept", None
        start = self.bids[0]
        return "counter", start + (self.limit - start) * min(1.0, self.turn / 10)


class DipThenClimb(Wild):
    """Trigger for 05: rises for two rounds, dips once on round 3 (fires the falling-bid match rule), then climbs on towards its limit."""
    feasible, zone, anchor = 0.9, (0.3, 0.95), (0.4, 0.55)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 6:
            return "accept", None
        if self.turn == 3:
            return "counter", self.bids[-1] - 0.05
        return "counter", self.bids[-1] + (self.limit - self.bids[-1]) * 0.3


class DeepLowballClimb(Wild):
    """Trigger for 07: opens at a fifth of its limit, then closes the gap with accelerating bids, so early bids look like a low limit."""
    feasible, zone, anchor = 0.95, (0.6, 0.95), (0.15, 0.3)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 8:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        start = self.bids[0]
        return "counter", start + (self.limit - start) * (self.turn / 9) ** 2


class NoisyRiser(Wild):
    """Trigger for 08: a slow upward trend hidden under large random swings in both directions, accepts once the ask is within its limit."""
    feasible, zone, anchor = 0.9, (0.3, 0.9), (0.4, 0.6)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 5:
            return "accept", None
        trend = self.bids[0] + (self.limit * 0.9 - self.bids[0]) * min(1.0, self.turn / 9)
        return "counter", trend + self.rng.uniform(-0.07, 0.07)


class StallThenSurge(Wild):
    """Trigger for 06: creeps up by a hair for five rounds so it looks stuck, then surges towards its limit; accepts late."""
    feasible, zone, anchor = 0.85, (0.3, 0.95), (0.45, 0.65)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 7:
            return "accept", None
        if self.turn <= 5:
            return "counter", self.bids[-1] + 0.005
        return "counter", self.bids[-1] + (self.limit - self.bids[-1]) * 0.5


class SellerShadow(Wild):
    """Trigger for 05: bids a fixed share of the gap between its last bid and the seller's ask, so every seller cut pulls its bids up less than it should."""
    feasible, zone, anchor = 0.9, (0.4, 0.95), (0.3, 0.5)

    def move(self, ask):
        if ask is None:
            return "counter", self.bids[-1] + 0.02
        if ask <= self.limit and self.turn >= 4:
            return "accept", None
        return "counter", self.bids[-1] + 0.35 * (min(ask, self.limit) - self.bids[-1])


class FastThenCapped(Wild):
    """Lookalike for 05: climbs fast for three rounds, then stops at 85% of its limit; takes only an ask at that cap and walks on round 7."""
    feasible, zone, anchor = 0.85, (0.3, 0.9), (0.4, 0.55)

    def setup(self):
        self.cap_at = 0.85 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.cap_at:
            return "accept", None
        if self.turn >= 7:
            return "walk", None
        start = self.bids[0]
        return "counter", start + (self.cap_at - start) * min(1.0, self.turn / 3)


class LeavesAtLimit(Wild):
    """Lookalike for 07: jumps to its exact limit by round 2 and, if the ask is still above it, walks on round 4; a fast cut is needed."""
    feasible, zone, anchor = 0.8, (0.1, 0.6), (0.5, 0.7)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 4:
            return "walk", None
        return "counter", self.limit if self.turn >= 2 else (self.bids[0] + self.limit) / 2


class NoisyFlat(Wild):
    """Lookalike for 08: bids jitter around a flat level just under its limit with no trend, so cutting to that level is right."""
    feasible, zone, anchor = 0.9, (0.3, 0.8), (0.5, 0.7)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 8:
            return "walk", None
        return "counter", 0.95 * self.limit + self.rng.uniform(-0.04, 0.04)
