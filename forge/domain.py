"""Domain-randomised buyers: one behaviour engine, 36 archetypes, settings drawn fresh for every negotiation.

Each archetype is a range for every setting. A negotiation draws its own settings from those ranges (seeded by
the scenario, so the judge replays the same buyer), so one archetype is thousands of distinct buyers.
The ranges are set from the measured habits of the GLM and Qwen buyers (docs/melon-v2/habits.txt):
they open at 74-89% of their limit, close 22-50% of the remaining gap per reply, bid at most 93-97% of their
limit but accept any offer up to it, leave after a stalled reply far more often than after a real cut, and
seldom bid lower than before.

Settings (shares of list price unless said otherwise):
  open      first bid / limit              close   share of the gap to the bid ceiling closed per reply
  accel     how concessions grow (+) or shrink (-) over the rounds
  top       highest bid / limit            take    accepts an offer at or below limit * take
  near      accepts an offer within this of its own last bid, whatever the limit allows
  wait      earliest round it accepts      recip   extra concession per unit of our last cut
  gate      moves only if our last cut was at least this, else repeats its bid
  stall     chance it leaves after a reply where our price moved under 1% of list
  quit      chance it leaves after any refused offer, from round `patience` on
  patience  round from which `quit` applies; it walks at `deadline` if there is no deal
  repeat    chance it repeats its last bid      fall, drop   chance and size of a fake lower bid
  noise     spread of its bids             surge   round of a late jump to its ceiling (0: none)
  shed      chance it drops a line from a basket per round   junk   chance it adds a one-rupee junk line
"""
import random

from .base import Wild

BASE = dict(open=(0.74, 0.9), close=(0.2, 0.5), accel=(0.0, 0.0), top=(0.93, 0.98), take=(1.0, 1.0), near=(0.0, 0.0),
            wait=(1, 1), recip=(0.0, 0.3), gate=(0.0, 0.0), stall=(0.0, 0.15), quit=(0.0, 0.0), patience=(11, 11),
            deadline=(11, 11), repeat=(0.0, 0.15), fall=(0.0, 0.03), drop=(0.02, 0.05), noise=(0.0, 0.008),
            surge=(0, 0), shed=(0.0, 0.0), junk=(0.0, 0.0))
WORDS = {"counter": ("How about {t}?", "I can do {t}.", "Best I can do is {t}.", "Let's say {t}."),
         "final": ("{t} is my final offer.", "That's my limit: {t}.", "I can't go above {t}, final."),
         "accept": ("Deal.", "Okay, that works.", "Fine, I'll take it."), "walk": ("No thanks.", "I'll pass.")}


class Domain(Wild):
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.5, 0.8)
    SPEC = {}

    def setup(self):
        draw = random.Random(f"{type(self).__name__}/{self.s['seed']}")
        spec = dict(BASE, **self.SPEC)
        self.p = {k: (draw.randint(*v) if isinstance(v[0], int) and isinstance(v[1], int) else draw.uniform(*v))
                  for k, v in spec.items()}
        self.p["wait"] = min(self.p["wait"], self.p["deadline"] - 1)  # always sellable before it walks
        self.said = "counter"

    def first(self):
        return self.limit * self.p["open"] + self.rng.gauss(0, self.p["noise"])

    def words(self):
        t = f"₹{self.total(self.priced(self.basket, self.bids[-1])):,}" if self.bids else ""
        return self.rng.choice(WORDS[self.said]).format(t=t)

    def extra(self):
        if self.p["junk"] and self.rng.random() < self.p["junk"]:
            sku = self.rng.choice(sorted(self.store))
            return [{"sku": sku, "qty": 1, "unit_price": 1}]
        return []

    def move(self, ask):
        p, t, last = self.p, self.turn, self.bids[-1]
        cut = self.asks[-2] - self.asks[-1] if len(self.asks) > 1 else (1.0 - self.asks[-1] if self.asks else 0.0)
        if ask is not None and t >= p["wait"] and (ask <= self.limit * min(1.0, p["take"]) or ask - last <= p["near"]):
            self.said = "accept"
            return "accept", None
        stalled = len(self.asks) > 1 and cut < 0.01
        if t >= p["deadline"] or (stalled and self.rng.random() < p["stall"]) or \
                (t >= p["patience"] and ask is not None and self.rng.random() < p["quit"]):
            self.said = "walk"
            return "walk", None
        if p["shed"] and len(self.basket) > 1 and self.rng.random() < p["shed"]:
            self.basket = self.basket[:-1]
        ceiling = self.limit * p["top"]
        self.said = "counter"
        if p["surge"] and t >= p["surge"]:
            return "counter", ceiling
        if self.rng.random() < p["fall"]:
            return "counter", last - p["drop"]
        if (p["gate"] and cut < p["gate"]) or self.rng.random() < p["repeat"]:
            self.said = "final" if self.rng.random() < 0.5 else "counter"
            return "counter", last
        step = (ceiling - last) * min(1.0, max(0.0, p["close"] * (1 + p["accel"] * (t - 5) / 5)))
        bid = last + max(0.0, step) + p["recip"] * max(0.0, cut) + self.rng.gauss(0, p["noise"])
        return "counter", min(ceiling, max(bid, last - 0.01))


def archetype(name, doc, **spec):
    return type(name, (Domain,), {"SPEC": spec, "__doc__": doc, "__module__": __name__})


# Close to the measured LLM styles
LlmFriendly = archetype("LlmFriendly", "GLM/Qwen friendly: opens high, closes half the gap, rarely leaves.",
                        open=(0.79, 0.96), close=(0.35, 0.55), stall=(0.0, 0.2))
LlmTough = archetype("LlmTough", "GLM/Qwen tough: opens low, closes a quarter to a third of the gap.",
                     open=(0.6, 0.88), close=(0.2, 0.35), top=(0.9, 0.97))
LlmLiar = archetype("LlmLiar", "GLM/Qwen liar: slow concessions, says final and repeats, sometimes bids lower.",
                    open=(0.6, 0.9), close=(0.12, 0.3), repeat=(0.1, 0.3), fall=(0.03, 0.08), top=(0.88, 0.97))
LlmBusy = archetype("LlmBusy", "GLM/Qwen busy: few moves, leaves when the price stalls.",
                    open=(0.75, 0.92), close=(0.35, 0.6), stall=(0.35, 0.8), deadline=(3, 6))
# Openers
HighOpener = archetype("HighOpener", "Opens almost at its limit and barely moves.", open=(0.93, 0.99), close=(0.05, 0.2))
DeepLowballer = archetype("DeepLowballer", "Opens at half its limit or less, then climbs fast.",
                          open=(0.35, 0.55), close=(0.35, 0.6))
LowballCreeper = archetype("LowballCreeper", "Opens very low and creeps.", open=(0.35, 0.6), close=(0.08, 0.18))
# Concession shapes
LateConceder = archetype("LateConceder", "Small steps early, big steps late.", close=(0.15, 0.3), accel=(0.8, 1.6))
EarlyConceder = archetype("EarlyConceder", "Big steps early, then almost nothing.", close=(0.4, 0.7), accel=(-1.0, -0.6))
LastMinuteSurge = archetype("LastMinuteSurge", "Holds low, then jumps to its ceiling late.",
                            open=(0.6, 0.8), close=(0.02, 0.1), surge=(6, 9))
Steady = archetype("Steady", "Even steps every round.", close=(0.25, 0.4))
Plateau = archetype("Plateau", "Repeats its bid often, rises between plateaus.", repeat=(0.35, 0.6), close=(0.3, 0.5))
# Reactive
Reciprocator = archetype("Reciprocator", "Concedes about as much as we cut.", close=(0.0, 0.1), recip=(0.7, 1.3))
Mirror = archetype("Mirror", "Pure tit-for-tat: moves only by our cut, never on its own.", close=(0.0, 0.0), recip=(0.9, 1.1))
MovementGated = archetype("MovementGated", "Moves only after a real cut from us.", gate=(0.01, 0.03), close=(0.3, 0.5))
StallLeaver = archetype("StallLeaver", "Leaves if we stall even once.", stall=(0.7, 1.0))
# Patience and exits
Hurried = archetype("Hurried", "Walks by round 3 to 5 without a deal.", deadline=(3, 5), close=(0.35, 0.6))
Impatient = archetype("Impatient", "Leaves at random after round 3.", patience=(3, 5), quit=(0.15, 0.35))
Patient = archetype("Patient", "Never leaves, concedes slowly: deadlock risk.", close=(0.1, 0.2), stall=(0.0, 0.0))
LateWalker = archetype("LateWalker", "Walks at round 7 to 9.", deadline=(7, 9), close=(0.15, 0.3))
# Accepting
EagerCloser = archetype("EagerCloser", "Accepts any offer within a few points of its bid.", near=(0.02, 0.06))
HoldOut = archetype("HoldOut", "Will not accept before round 5 to 8, whatever we offer.", wait=(5, 8))
Underpayer = archetype("Underpayer", "Accepts only below its limit.", take=(0.9, 0.97), top=(0.85, 0.93))
TopBidder = archetype("TopBidder", "Bids right up to its limit.", top=(0.99, 1.0), close=(0.3, 0.5))
# Bluff and noise
FakeFloor = archetype("FakeFloor", "Claims a final price early and repeats it, then gives in.",
                      repeat=(0.5, 0.8), close=(0.3, 0.5), top=(0.9, 0.97))
Zigzag = archetype("Zigzag", "Bids rise and fall.", fall=(0.2, 0.35), drop=(0.02, 0.06), close=(0.3, 0.5))
Noisy = archetype("Noisy", "Large random noise on every bid.", noise=(0.02, 0.05))
FallingBluffer = archetype("FallingBluffer", "Lowers its bid often to look poor.", fall=(0.25, 0.4), drop=(0.03, 0.08))
# Baskets and junk
Shedder = archetype("Shedder", "Drops lines from a basket mid-way.", shed=(0.15, 0.35))
JunkSender = archetype("JunkSender", "Adds one-rupee junk lines to bids.", junk=(0.3, 0.7))
# Mixed adversaries
TightSqueeze = archetype("TightSqueeze", "Low opener, slow, accepts only below its limit, leaves late.",
                         open=(0.5, 0.7), close=(0.1, 0.2), take=(0.93, 0.98), deadline=(8, 10))
SteelDeal = archetype("SteelDeal", "Limit far above its bids: opens high and accepts at once.",
                      open=(0.85, 0.95), close=(0.4, 0.6), take=(1.0, 1.0), near=(0.03, 0.08))
NervousBusy = archetype("NervousBusy", "Busy and noisy: leaves on stalls, jitters.",
                        stall=(0.5, 0.9), noise=(0.01, 0.03), deadline=(4, 7))
GatedLiar = archetype("GatedLiar", "Movement-gated and bluffing low.", gate=(0.01, 0.025), fall=(0.05, 0.15), repeat=(0.1, 0.3))
SlowSurgeLeaver = archetype("SlowSurgeLeaver", "Creeps, surges at round 6 to 8, leaves at 8 to 10.",
                            close=(0.05, 0.12), surge=(6, 8), deadline=(8, 10))
RandomEverything = archetype("RandomEverything", "Every setting drawn from a wide range.",
                             open=(0.4, 0.99), close=(0.0, 0.7), accel=(-1.0, 1.5), top=(0.85, 1.0), near=(0.0, 0.05),
                             wait=(1, 6), recip=(0.0, 1.2), gate=(0.0, 0.03), stall=(0.0, 0.9), quit=(0.0, 0.3),
                             patience=(3, 11), deadline=(3, 11), repeat=(0.0, 0.5), fall=(0.0, 0.3), noise=(0.0, 0.03),
                             surge=(0, 9), shed=(0.0, 0.2), junk=(0.0, 0.3))
del archetype
