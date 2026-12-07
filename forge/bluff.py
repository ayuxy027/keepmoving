from .base import Wild


class PlateauThenRise(Wild):
    """Repeats its opening bid for four rounds so it looks capped, then jumps to nearly its limit."""
    feasible, zone, anchor = 0.85, (0.2, 0.95), (0.4, 0.7)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.rng.random() < 0.7:
            return "accept", None
        if self.turn < 5:
            return "counter", self.bids[0]
        return "counter", self.limit * (0.9 if self.turn == 5 else 1.0)


class LowballThenJump(Wild):
    """Anchors at a third of its limit for three rounds, then jumps to almost all of it in one move."""
    feasible, zone, anchor = 0.9, (0.1, 0.9), (0.2, 0.4)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", (self.limit / 3 if self.turn <= 3 else 0.95 * self.limit)


class FakeLowCurve(Wild):
    """Climbs smoothly towards a fake limit of three quarters of its real one, holds there, relents late."""
    feasible, zone, anchor = 0.8, (0.2, 0.95), (0.3, 0.6)

    def setup(self):
        self.fake = 0.75 * self.limit

    def move(self, ask):
        if ask is not None and (ask <= self.fake or (self.turn >= 7 and ask <= self.limit)):
            return "accept", None
        if self.turn >= 9:
            return "walk", None
        start = self.bids[0]
        return "counter", start + (self.fake - start) * min(1.0, self.turn / 6) ** 1.5


class FallingAfterHigh(Wild):
    """Opens near its limit, then gives ground every round, so its bids fall while the seller's rise."""
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.8, 0.95)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", max(0.5 * self.limit, self.bids[-1] - 0.03)


class MirrorZigzag(Wild):
    """Tracks a fraction of the seller's ask, alternating high and low bids so no trend shows."""
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.2, 0.5)

    def move(self, ask):
        if ask is None:
            return "counter", self.bids[-1]
        if ask <= self.limit and self.turn >= 2:
            return "accept", None
        if self.turn % 2:
            return "counter", min(self.limit, 0.95 * ask)
        return "counter", min(self.limit, 0.5 * ask)


class HoldThenFall(Wild):
    """Holds its opening bid, right at its limit, for two rounds (looks capped), then gives ground each round."""
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.85, 0.95)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn <= 2:
            return "counter", self.bids[0]
        return "counter", max(0.5 * self.limit, self.bids[-1] - 0.03)
