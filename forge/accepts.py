from .base import Wild


class ZigzagClimb(Wild):
    """Trigger for 09: bids zigzag up (0.55, 0.68, 0.6, 0.78, 0.7, 0.9, 0.82, 0.97 of limit) and only accepts from round 8."""
    feasible, zone, anchor = 0.85, (0.3, 0.95), (0.5, 0.6)
    path = (0.55, 0.68, 0.6, 0.78, 0.7, 0.9, 0.82, 0.97)

    def first(self):
        return self.path[0] * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 8:
            return "accept", None
        return "counter", self.path[min(self.turn, len(self.path) - 1)] * self.limit


class MidpointCloser(Wild):
    """Trigger for 09: each bid is the midpoint of its last bid and the seller's ask, capped at 0.95 of limit, so a held price pulls it up."""
    feasible, zone, anchor = 0.85, (0.3, 0.95), (0.4, 0.55)

    def first(self):
        return 0.45 * self.limit

    def move(self, ask):
        if ask is not None and ask <= 0.95 * self.limit and self.turn >= 3:
            return "accept", None
        return "counter", (self.bids[-1] + (ask or self.bids[-1])) / 2 if ask else self.bids[-1]


class FlatThenJump(Wild):
    """Trigger for 19: repeats a bid at 0.6 of limit for three rounds, then jumps to 0.88 and 0.97 and accepts from round 5."""
    feasible, zone, anchor = 0.85, (0.3, 0.95), (0.5, 0.6)

    def first(self):
        return 0.6 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 5:
            return "accept", None
        return "counter", (0.6, 0.6, 0.6, 0.88, 0.97)[min(self.turn, 4)] * self.limit


class SmallStepClimber(Wild):
    """Trigger for 19: climbs a steady 5 points of limit per round from 0.5, and takes any ask within 0.97 of limit from round 6."""
    feasible, zone, anchor = 0.9, (0.3, 0.95), (0.45, 0.55)

    def first(self):
        return 0.5 * self.limit

    def move(self, ask):
        if ask is not None and ask <= 0.97 * self.limit and self.turn >= 6:
            return "accept", None
        return "counter", self.bids[-1] + 0.05 * self.limit


class NearLimitTaker(Wild):
    """Trigger for 17: repeats one bid at 0.93 of limit and accepts any ask within 0.97 of limit, so a small cut is taken at once."""
    feasible, zone, anchor = 0.85, (0.3, 0.95), (0.9, 0.95)

    def first(self):
        return 0.93 * self.limit

    def move(self, ask):
        if ask is not None and ask <= 0.97 * self.limit:
            return "accept", None
        return "counter", self.bids[0]


class StallBasket(Wild):
    """Trigger for 17: basket buyer that repeats a 0.8 of limit bid for four rounds, then moves to 0.95 and accepts within limit."""
    feasible, zone, anchor = 0.3, (0.3, 0.95), (0.7, 0.85)

    def first(self):
        return 0.8 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 6:
            return "accept", None
        return "counter", (0.8 if self.turn < 5 else 0.95) * self.limit


class SnubThenCave(Wild):
    """Trigger for 10: basket buyer opens at its limit, refuses every offer while sliding 3% a round, and accepts within limit only from round 7."""
    feasible, zone, anchor = 0.4, (0.3, 0.95), (0.95, 0.99)

    def first(self):
        return self.limit

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 7:
            return "accept", None
        return "counter", 0.97 * self.bids[-1]


class LastBidLeaves(Wild):
    """Lookalike for 09: climbs 0.7, 0.85, 0.95 of limit, then walks in round 4 unless the ask is within its last bid."""
    feasible, zone, anchor = 0.85, (0.3, 0.95), (0.6, 0.75)

    def first(self):
        return 0.7 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.bids[-1]:
            return "accept", None
        if self.turn >= 4:
            return "walk", None
        return "counter", (0.7, 0.85, 0.95)[min(self.turn, 2)] * self.limit


class FlatFinal(Wild):
    """Lookalike for 17: repeats a 0.75 of limit bid and walks in round 3 if the ask is not within it, so its stall is real."""
    feasible, zone, anchor = 0.85, (0.3, 0.95), (0.7, 0.8)

    def first(self):
        return 0.75 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.bids[0]:
            return "accept", None
        if self.turn >= 3:
            return "walk", None
        return "counter", self.bids[0]


class OneShotBasket(Wild):
    """Lookalike for 19: basket buyer who bids 0.9 of limit once and 0.95 once, then walks in round 3 unless the ask is within its bid."""
    feasible, zone, anchor = 0.3, (0.3, 0.95), (0.8, 0.9)

    def first(self):
        return 0.9 * self.limit

    def move(self, ask):
        if ask is not None and ask <= self.bids[-1]:
            return "accept", None
        if self.turn >= 3:
            return "walk", None
        return "counter", 0.95 * self.limit
