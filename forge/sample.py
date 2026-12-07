from .base import Wild


class Stubborn(Wild):
    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 8:
            return "accept", None
        return "counter", self.bids[-1] + 0.01
