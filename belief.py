import math
from collections import namedtuple

DEADLINES = tuple(range(3, 13))
SHAPES = tuple(0.4 * 1.26 ** k for k in range(11))
NOISE = 0.003
POINTS = 12
LOOSE = 0.25
FIT = 0.35
SPREAD = 0.12
DECAY = 0.5  # how much each repeated bid narrows the room above the best bid
QUITS = 0.01
DRIFTS = 0.12
NO_DEAL = 0.15

Guess = namedtuple("Guess", "weight limit deadline shape")
KIT = ((6, 0.7), (10, 2.5), (10, 2.0))
LOCK_BIDS, LOCK_WIDTH = 4, 0.1


class Belief:
    def __init__(self, floor, rounds):
        self.floor, self.rounds = floor, rounds
        self.bids, self.refused = [], []
        self.snubs = 0

    def hear(self, turn, bid):
        self.bids.append((turn, *bid))

    def refuse(self, turn, share):
        self.refused.append((turn, share))
        self.snubs += share <= self.best

    @property
    def best(self):
        return max((b for _, b, _ in self.bids), default=0.0)

    @property
    def repeats(self):
        n = 0
        for (_, a, e), (_, b, _) in zip(self.bids[-2::-1], self.bids[::-1]):
            if abs(a - b) > e / 5 + 1e-6:
                break
            n += 1
        return n

    def ceiling(self, g, turn):
        if g.deadline is None:
            return g.limit
        start = self.bids[0][1] if self.bids else self.floor
        return start + (g.limit - start) * min(1.0, turn / g.deadline) ** g.shape

    def says_yes(self, g, turn):
        return (0.97 if g.deadline else 0.5 + 0.4 * turn / self.rounds) * 0.5 ** self.snubs

    def leaves(self, g, turn):
        if g.deadline:
            return 0.6 if turn >= g.deadline else QUITS
        return min(0.6, DRIFTS + 0.12 * self.repeats)

    def scripted(self, curves=KIT, need=LOCK_BIDS, width=LOCK_WIDTH, unique=True):
        """Curves (deadline, exponent, lowest limit) that every bid fits within its rounding."""
        if len(self.bids) < need or not self.bids or self.bids[0][0] != 0:
            return []
        _, start, slack = self.bids[0]
        out = []
        for deadline, exponent in curves:
            low, high = start, 1.0
            for turn, share, error in self.bids[1:]:
                x = min(1.0, turn / deadline) ** exponent
                if x <= 0:
                    return []
                room = error + slack * (1 - x)
                low, high = max(low, start + (share - start - room) / x), min(high, start + (share - start + room) / x)
            if low <= high and high - low <= width:
                out.append((deadline, exponent, low))
        return out if len(out) == 1 or not unique else []

    def least_yes(self, fits, turn):
        """The highest share every fitting kit buyer is sure to accept at this turn."""
        _, start, slack = self.bids[0]
        return min(start + (low - start) * x - slack * (1 - x)
                   for deadline, exponent, low in fits for x in [min(1.0, turn / deadline) ** exponent])

    def guesses(self):
        each = (1 - LOOSE) / (len(DEADLINES) * len(SHAPES))
        out = [g for d in DEADLINES for s in SHAPES for g in self._curve(each, d, s)] + self._loose()
        out = [g._replace(weight=g.weight * self._refusals(g)) for g in out]
        total = sum(g.weight for g in out)
        if total <= 0:
            raise ValueError(f"no guess explains these bids: {self.bids}, refusals: {self.refused}")
        out = [g for g in out if g.weight > total * 1e-5]
        total = sum(g.weight for g in out)
        return [g._replace(weight=g.weight / total) for g in out]

    def _prior(self, limit):
        if limit >= self.floor:
            return (1 - NO_DEAL) / max(1e-6, 1 - self.floor)
        return NO_DEAL / (0.2 * self.floor) if limit >= 0.8 * self.floor else 0.0

    def _curve(self, weight, deadline, shape):
        low, high = max(0.8 * self.floor, self.best), 1.0
        if low >= high:
            return [Guess(weight, low, deadline, shape)]
        rows, xx, xy = [], 0.0, 0.0
        for turn, share, error in self.bids[1:]:
            x, y = min(1.0, turn / deadline) ** shape, share - self.bids[0][1]
            noise = NOISE + 0.6 * error
            rows.append((x, y, noise))
            xx, xy = xx + (x / noise) ** 2, xy + x * y / noise ** 2
        if xx > 0:
            centre, width = self.bids[0][1] + xy / xx, 4 / math.sqrt(xx)
            low, high = max(low, centre - width), min(high, centre + width)
            if low >= high:
                low, high = (high - 1e-4, high) if centre > high else (low, low + 1e-4)
        step, out = (high - low) / POINTS, []
        for k in range(POINTS):
            limit = low + (k + 0.5) * step
            gap = limit - self.bids[0][1] if self.bids else 0.0
            fit = math.exp(-0.5 * sum(((y - gap * x) / noise) ** 2 for x, y, noise in rows))
            out.append(Guess(weight * self._prior(limit) * step * fit, limit, deadline, shape))
        return out

    def _loose(self):
        low, spread = max(0.8 * self.floor, self.best), SPREAD * DECAY ** self.repeats
        luck = LOOSE * FIT ** max(0, len(self.bids) - 1)
        if low >= 1:
            return [Guess(luck, low, None, None)]
        step = (1 - low) / 40
        points = [low + (k + 0.5) * step for k in range(40)]
        mass = [(self._prior(x) + 1e-6) * math.exp(-(x - low) / spread) for x in points]
        return [Guess(luck * m / sum(mass), x, None, None) for x, m in zip(points, mass)]

    def _refusals(self, g):
        odds = 1.0
        for turn, share in self.refused:
            if share <= self.ceiling(g, turn):
                odds *= 1 - self.says_yes(g, turn)
        return odds
