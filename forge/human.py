from .base import Wild


class _Human:
    """Habits shared by the personas below. Not a Wild subclass, so forge.load() skips it.

    Measured from GLM and Qwen buyer runs: first bid 80-87% of limit, closes 30-38% of the remaining
    gap per reply, accepts an affordable offer 28-34% of the time (else counters), leaves after ~3% of
    refusals, 12-15% when the seller's last move was under 1% of list.
    """
    accept_rate = 0.31
    walk_base, walk_stall, walk_impatient = 0.03, 0.13, 0.30

    def priced(self, items, share):
        out = []
        for i in items:
            unit = max(1, int(self.store[i["sku"]]["price"] * share))
            step = 50 if unit >= 1000 else 10          # round-number bids, always rounded down
            out.append({"sku": i["sku"], "qty": i["qty"], "unit_price": max(step, unit // step * step)})
        return out

    def stall_run(self):
        """How many of the seller's latest moves in a row were under 1% of list."""
        run = 0
        for prev, cur in reversed(list(zip(self.asks, self.asks[1:]))):
            if abs(prev - cur) >= 0.01:
                break
            run += 1
        return run

    def leave(self):
        run = self.stall_run()
        p = self.walk_impatient if run >= 2 else self.walk_stall if run == 1 else self.walk_base
        return self.rng.random() < p

    def accepts(self, ask):
        return ask is not None and ask <= self.limit and self.rng.random() < self.accept_rate

    def out_of_rounds(self):
        return self.turn >= 10


class SplitTheDiff(_Human, Wild):
    """Opens high, closes about a third of the gap, never counters past the midpoint to the seller's ask."""
    feasible, zone, anchor, deadline, exponent, stubborn = 0.85, (0.05, 0.95), None, 10, 1.0, 0.0

    def first(self):
        return self.limit * self.rng.uniform(0.80, 0.87)

    def move(self, ask):
        bid = self.bids[-1]
        if self.accepts(ask):
            return "accept", None
        if self.out_of_rounds() or (ask is not None and ask > self.limit and self.leave()):
            return "walk", None
        if ask is None:
            return "counter", bid
        step = bid + self.rng.uniform(0.30, 0.38) * (self.limit - bid)
        return "counter", max(bid, min(step, (bid + ask) / 2))


class TitForTat(_Human, Wild):
    """Concedes only when the seller does: gives back 80% of each real drop, holds on a stall, one small step after two."""
    feasible, zone, anchor, deadline, exponent, stubborn = 0.8, (0.0, 0.85), None, 10, 1.0, 0.0

    def first(self):
        return self.limit * self.rng.uniform(0.80, 0.86)

    def move(self, ask):
        bid = self.bids[-1]
        if self.accepts(ask):
            return "accept", None
        if self.out_of_rounds() or (ask is not None and ask > self.limit and self.leave()):
            return "walk", None
        if ask is None:
            return "counter", bid
        drop = self.asks[-2] - ask if len(self.asks) > 1 else 0.0
        if drop >= 0.01:
            new = bid + 0.8 * drop
        elif self.stall_run() == 2:
            new = bid + 0.005
        else:
            new = bid
        return "counter", max(bid, min(new, ask, self.limit))


class AnchorFinal(_Human, Wild):
    """Anchors on the seller's opening offer, declares a final offer once stalled, then one more small step and holds."""
    feasible, zone, anchor, deadline, exponent, stubborn = 0.85, (0.05, 0.9), None, 10, 1.0, 0.0

    def setup(self):
        self.opening, self.final, self.stepped = None, False, False

    def first(self):
        return self.limit * self.rng.uniform(0.80, 0.87)

    def move(self, ask):
        bid = self.bids[-1]
        if ask is not None and self.opening is None:
            self.opening = ask
        if self.accepts(ask):
            return "accept", None
        if self.out_of_rounds() or (ask is not None and ask > self.limit and self.leave()):
            return "walk", None
        if ask is None:
            return "counter", bid
        if self.final:
            if self.stepped:
                return "counter", bid
            self.stepped = True
            return "counter", max(bid, min(bid + 0.005, ask, self.limit))
        if self.turn >= 6 and self.stall_run() >= 1:
            self.final = True
            return "counter", bid
        target = min(self.limit, ask, self.opening * 0.93)
        return "counter", max(bid, min(ask, bid + 0.5 * (target - bid)))


class Lowballer(_Human, Wild):
    """Opens far below, concedes a steady quarter of the gap every reply whether or not the seller moved, leaves early."""
    feasible, zone, anchor, deadline, exponent, stubborn = 0.75, (0.0, 0.5), None, 10, 1.0, 0.0
    accept_rate = 0.2
    walk_base, walk_stall, walk_impatient = 0.05, 0.15, 0.45

    def first(self):
        return self.limit * self.rng.uniform(0.62, 0.72)

    def move(self, ask):
        bid = self.bids[-1]
        if self.accepts(ask):
            return "accept", None
        if self.out_of_rounds() or (ask is not None and ask > self.limit and self.leave()):
            return "walk", None
        new = bid + 0.25 * (self.limit - bid)
        if ask is not None:
            new = min(new, ask)
        return "counter", max(bid, min(new, self.limit))
