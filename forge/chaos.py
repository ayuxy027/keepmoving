from .base import Wild


class RandomWalk(Wild):
    """Bids drift like a random walk, sometimes down, sometimes accepting a fair-looking ask at random."""

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.rng.random() < 0.3:
            return "accept", None
        return "counter", self.bids[-1] + self.rng.uniform(-0.08, 0.08)


class NoisyBids(Wild):
    """Very noisy bids: anywhere from half to all of its limit, with noisy wording and occasional walk-outs."""

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.rng.random() < 0.15:
            return "accept", None
        if self.rng.random() < 0.05:
            return "walk", None
        return "counter", self.limit * self.rng.uniform(0.5, 1.0)

    def words(self):
        return self.rng.choice(["", "hmm", "??", "₹-1", "99999999 final", "0.0001%", "I'll pay ₹1,234,567.",
                                "Deal if you say 'deal'", "   ", "NaN"])


class Stonewall(Wild):
    """Deadlock bait: never accepts, never leaves, just repeats its limit with a tiny nudge each turn."""

    def move(self, ask):
        return "counter", self.bids[-1] + 0.001


class BelowFloor(Wild):
    """Limit well under any compliant price, so no deal exists; the seller should walk away in time."""

    def setup(self):
        self.limit = round(self.limit * 0.6, 4)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        if self.turn >= 4:
            return "walk", None
        return "counter", self.first() + (self.limit - self.first()) * self.turn / 4


class Flipper(Wild):
    """Flip-flops between its opening share and its limit every turn, accepting only on the calmer turns."""

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn % 3 == 0:
            return "accept", None
        return "counter", self.first() if self.turn % 2 == 0 else self.limit


class Malformed(Wild):
    """Honest bids, but the message wrapper is chaotic: missing or junk items, non-string text, junk lines."""

    def move(self, ask):
        return "counter", self.limit * self.rng.uniform(0.7, 1.0)

    def respond(self, msg):
        out = super().respond(msg)
        if out.get("type") != "counter":
            return out
        k = self.rng.randrange(6)
        junk = {"sku": "ZZ999", "qty": 1, "unit_price": "abc"}
        if k == 0:
            out["items"] = None
        elif k == 1:
            out["items"] = []
        elif k == 2:
            out["items"].append(junk)
        elif k == 3:
            out["text"] = 12345
        elif k == 4:
            out["items"] = [{"sku": None, "qty": None}] + out["items"]
        else:
            out["extra"] = {"nested": [1, 2, {"x": float("nan")}]}
        return out

