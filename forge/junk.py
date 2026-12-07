from .base import Wild


def spoil(out, kind, words=None):
    """Turn a clean counter into an unusable bid of the given kind."""
    if out.get("type") != "counter":
        return out
    lines = out.get("items") or []
    if kind == "text":
        out["items"] = []
    elif kind == "none":
        out["items"] = None
    elif kind == "unknown":
        out["items"] = [{"sku": "ZZ999", "qty": 1, "unit_price": 500}]
    elif kind == "noprice":
        out["items"] = [{"sku": i["sku"], "qty": i["qty"]} for i in lines]
    elif kind == "strprice":
        out["items"] = [dict(i, unit_price="cheap") for i in lines]
    elif kind == "penny":
        out["items"] = [dict(i, unit_price=1) for i in lines]
    elif kind == "string":
        out["items"] = "all of it for a fair price"
    if words:
        out["text"] = words
    return out


class TextHaggler(Wild):
    """Trigger for 16: opens with a real bid, then from turn 2 haggles in words only (empty item list); accepts only an ask under its limit."""
    feasible, zone, anchor = 1.0, (0.02, 0.12), (0.4, 0.6)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", self.bids[-1] + 0.03

    def respond(self, msg):
        out = super().respond(msg)
        return spoil(out, "text", "Come down a bit and we can talk, I will not name a number.")


class GhostItem(Wild):
    """Trigger for 16: real opening request, then every bid names only an unknown SKU; accepts only an ask under its limit."""
    feasible, zone, anchor = 1.0, (0.03, 0.15), (0.4, 0.6)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", self.limit

    def respond(self, msg):
        return spoil(super().respond(msg), "unknown", "Same as before, ZZ999 please.")


class PennyBasket(Wild):
    """Trigger for 16: basket buyer whose bids sit at one rupee a unit, far below any legal price, accepting only an ask under its limit after turn 3."""
    feasible, zone, anchor = 1.0, (0.0, 0.03), (0.4, 0.6)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 3:
            return "accept", None
        return "counter", self.limit

    def respond(self, msg):
        return spoil(super().respond(msg), "penny", "Rupee a piece, that is my price.")


class PriceBlank(Wild):
    """Trigger for 16: honest first two bids, then lines arrive with no unit_price at all (turn 3 on), accepting only an ask under its limit."""
    feasible, zone, anchor = 1.0, (0.0, 0.03), (0.4, 0.6)

    def move(self, ask):
        if ask is not None and ask <= self.limit:
            return "accept", None
        return "counter", self.bids[-1] + 0.05

    def respond(self, msg):
        out = super().respond(msg)
        return spoil(out, "noprice") if self.turn >= 3 else out


class JunkStripe(Wild):
    """Trigger for 16: basket buyer alternating a flat real low-ball bid with string-priced lines; the real bids never rise."""
    feasible, zone, anchor = 1.0, (0.03, 0.15), (0.4, 0.6)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 5:
            return "accept", None
        return "counter", self.first()

    def respond(self, msg):
        out = super().respond(msg)
        return spoil(out, "strprice", "Sorry, price list attached.") if self.turn % 2 == 0 else out


class StaleChat(Wild):
    """Lookalike for 16: bids climb for three turns, then the buyer goes silent (items null, chatter only) but closes once the ask drops under its limit."""
    feasible, zone, anchor = 1.0, (0.0, 0.03), (0.4, 0.6)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 6:
            return "accept", None
        return "counter", self.bids[-1] + 0.06

    def respond(self, msg):
        out = super().respond(msg)
        return spoil(out, "none", "Still thinking, any better?") if self.turn >= 4 else out


class SlowStart(Wild):
    """Lookalike for 16: empty-item chatter for turns 1-4, then real rising bids, and it accepts a fair ask by turn 8."""
    feasible, zone, anchor = 1.0, (0.6, 0.95), (0.4, 0.6)

    def open(self):
        return spoil(super().open(), "text", "Let me look around first.") | {"type": "request"}

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 6:
            return "accept", None
        return "counter", self.limit * min(1.0, 0.7 + 0.05 * self.turn)

    def respond(self, msg):
        out = super().respond(msg)
        return spoil(out, "text", "Not yet, still comparing.") if self.turn <= 4 else out


class TypoThenClose:
    pass
class FatFinger(Wild):
    """Lookalike for 16: basket buyer whose first turns are garbled (string items, string prices), then clean bids that reach its limit and close."""
    feasible, zone, anchor = 1.0, (0.65, 0.95), (0.5, 0.65)

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 5:
            return "accept", None
        return "counter", self.limit * min(1.0, 0.75 + 0.06 * self.turn)

    def respond(self, msg):
        out = super().respond(msg)
        if self.turn <= 3:
            return spoil(out, "string" if self.turn % 2 else "strprice", "oops wrong paste")
        return out


class ExtraNoise(Wild):
    """Lookalike for 16: every bid carries an unknown-SKU extra line, but the real lines are usable, creep up, and it accepts by turn 7."""
    feasible, zone, anchor = 0.95, (0.5, 0.9), (0.5, 0.7)

    def extra(self):
        return [{"sku": "ZZ999", "qty": 1, "unit_price": 1}]

    def move(self, ask):
        if ask is not None and ask <= self.limit and self.turn >= 4:
            return "accept", None
        return "counter", self.bids[-1] + 0.06
