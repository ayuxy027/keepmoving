from .base import Wild


class LastMinuteSurge(Wild):
    """Holds its opening bid for 8 rounds, then jumps to its limit and accepts only in the last two turns."""

    def move(self, ask):
        if self.turn < 9:
            return "counter", self.bids[0]
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        return "counter", self.limit


class FlashExit(Wild):
    """Concedes a little each round, then walks at a random round in 2-5 with no warning."""

    def setup(self):
        self.leave_at = self.rng.randint(2, 5)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= self.leave_at:
            return "walk", None
        return "counter", self.bids[-1] + (self.limit - self.bids[-1]) * 0.15


class BurstConceder(Wild):
    """Holds for two rounds, then concedes most of the gap in one jump every third round."""

    def move(self, ask):
        cur = self.bids[-1]
        if ask is not None and ask <= self.limit and self.turn >= 3:
            return "accept", None
        if self.turn % 3 == 0:
            return "counter", cur + (self.limit - cur) * 0.6
        return "counter", cur


class MovementGated(Wild):
    """Concedes in proportion to how much the seller moved last turn, and walks at round 6 if the seller
    has moved less than 3 points in total."""

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        cur = self.bids[-1]
        if ask is not None and self.turn >= 6 and self.asks[0] - ask < 0.03:
            return "walk", None
        step = self.asks[-2] - self.asks[-1] if ask is not None and len(self.asks) > 1 else 0.0
        return "counter", cur + (self.limit - cur) * (0.5 if step >= 0.02 else 0.1)


class RepeatThenJump(Wild):
    """Repeats the same bid for a few rounds, refuses even a good offer until it jumps, then takes any
    offer within its limit."""

    def setup(self):
        self.jump = self.rng.choice([4, 5, 6])

    def move(self, ask):
        if self.turn < self.jump:
            return "counter", self.bids[0]
        if self.turn == self.jump:
            return "counter", self.limit * self.rng.uniform(0.9, 0.98)
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 10:
            return "walk", None
        return "counter", self.limit
