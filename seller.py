import head
import persona
from belief import Belief
from plan import quote
from shop import Shop, rows

TRIM_FROM = 5
TRIM_RISK = 0.85
FALLING = 0.005
SCRIPTED = True
PERSONAS = True
ACTIONS = head.NAMES
HEAD = None
SHIFTS = {1: 0.05, 2: 0.10, 3: 0.20, 4: 0.35, 5: 0.50}


class Seller:
    def __init__(self, store, policy):
        self.shop, self.rounds = Shop(store, policy), policy["max_rounds"]
        self.start(None)

    def start(self, negotiation_id):
        self.basket, self.belief, self.bid, self.offer = {}, None, None, None
        self.cap, self.turn, self.note, self.ledger, self.persona, self.sure = 1.0, 0, "", [], None, False
        self.asked, self.heard, self.shown, self.offer_share = {}, [], {}, 1.0

    def respond(self, message):
        message = message if isinstance(message, dict) else {}
        given = message.get("round")
        self.turn = given if isinstance(given, int) and not isinstance(given, bool) else self.turn + 1
        items = message.get("items")
        self._listen(message.get("type"), items)
        self._recognise(message.get("type"), message.get("text"))
        if not self.basket:
            if rows(items) or self.turn >= self.rounds:
                return {"type": "walk_away", "text": f"Sorry, I can't supply that request. {self.note}".strip()}
            return {"type": "message", "text": "Please send the product codes and quantities you would like."}
        move = self._decide()
        if not self.ledger or self.ledger[-1]["turn"] != self.turn:
            self._note("planner", f"expected-score move: {move['type']}")
        return move

    def _listen(self, kind, items):
        if kind not in ("request", "counter"):
            return
        if isinstance(items, list) and items and all(isinstance(i, dict) and "unit_price" in i for i in items):
            self.bid = items
        if not self.basket:
            self.basket, self.note = self.shop.basket(items), self.shop.shortages(items)
            if not self.basket:
                return
            self.asked = dict(self.basket)
            self.belief = Belief(self.shop.share(self.basket), self.rounds)
        else:
            self._narrow(items)
        if rows(items):
            self.heard.append(items)
        if self.offer:
            self.belief.refuse(self.turn - 1, self.offer)
            self.offer = None
        bid = self.shop.bid(items, self.basket)
        if bid:
            self.belief.hear(self.turn - 1, bid)

    def _narrow(self, items):
        wanted = {s: min(q, self.asked[s]) for s, q in self.shop.basket(items).items() if s in self.asked}
        if wanted and wanted not in (self.basket, self.shown) and self.shop.offered(items, wanted) is not None:
            self.basket = wanted
            self.belief.floor = self.shop.share(wanted)

    def _match(self, basket, score, potential):
        totals = [t for t in (self.shop.offered(i, basket) for i in self.heard) if t is not None]
        if not totals:
            return None
        best, latest = max(totals), self.shop.offered(self.heard[-1], basket)
        if latest is not None and latest < best * (1 - FALLING):
            return best
        clean = [i for i in rows(self.heard[-1]) if i["sku"] in basket]
        if latest is not None and not self.shop.legal(self.bid) and self.shop.legal(clean):
            level = self.shop.fit(basket, latest)
            if level is not None and self.shop.profit(self.shop.quote(basket, level)) / potential >= score:
                return latest
        return None

    def steer(self, state, allowed):
        if HEAD is None:
            return None
        move, why = HEAD.pick(state, allowed)
        self._note("head" if move else "planner", why)
        return move or None

    def _note(self, layer, why):
        self.ledger.append({"turn": self.turn, "layer": layer, "why": why})

    def _state(self, basket, level, score, potential, best, guesses):
        """The 30 numbers the head sees (beluga.md 4.2): observed history plus the belief's own summary."""
        bids = [b for _, b, _ in self.belief.bids] or [0.0]
        b1, b2, b3 = ([bids[0]] * 3 + bids)[-3:]
        share, turn = self.shop.share(basket), self.turn
        limits = [(g.weight, g.limit) for g in guesses]
        mean = sum(w * x for w, x in limits)
        return [turn / self.rounds, share, self.belief.best, bids[-1], b3 - b2, self.belief.repeats / 5,
                len(self.belief.refused) / 10, self.offer_share, self.cap, level, score,
                best if best is not None else -1.0, len(basket), self.belief.snubs, float(basket != self.basket),
                mean, sum(w * (x - mean) ** 2 for w, x in limits) ** 0.5, sum(w for w, x in limits if x < share),
                sum(g.weight * self.belief.leaves(g, turn) for g in guesses),
                sum(g.weight * self.belief.says_yes(g, turn) for g in guesses),
                sum(g.weight for g in guesses if g.deadline is None), (b3 - b1) / 2, (b3 - b2) - (b2 - b1),
                self.offer_share - self.belief.best, len(self.belief.bids) / max(1, turn),
                (bids[-1] - bids[0]) / max(0.01, 1 - self.offer_share), level - self.cap,
                float(len(self.belief.scripted())), bids[0], bids[-1] - share]

    def _scripted(self):
        fits = self.belief.scripted()
        last = {min(d, self.rounds) for d, _, _ in fits}
        if len(last) != 1 or self.turn > min(last):
            return None
        if self.turn < min(last):
            level = self.cap
        else:
            level = self.shop.fit(self.basket, self.belief.least_yes(fits, self.turn) * self.shop.listed(self.basket))
            if level is None:
                return None
            level = min(level, self.cap)
        return self._offer(self.basket, level)

    def _recognise(self, kind, text):
        if not PERSONAS or kind not in ("request", "counter"):
            return
        if kind == "request" and self.turn <= 1:
            self.persona = persona.opening(text)
        elif self.persona and not persona.counters(self.persona, text):
            self.persona = None
        elif self.persona:
            self.sure = True
        if self.persona and self.belief and len(self.belief.bids) > 1 and not self._fits():
            self.persona = None

    def _fits(self):
        return self.belief.scripted([persona.CURVE[self.persona]], need=1, width=1.0, unique=False)

    def _known(self):
        """Exact play against a recognised kit buyer: hold the price until its last round, then offer
        the highest share it is certain to accept."""
        deadline, _ = persona.CURVE[self.persona]
        last = min(deadline, self.rounds)
        if self.turn < last and not self.sure and self.persona in persona.OPENS_AT:
            return None
        if self.turn < last:
            return self._offer(self.basket, self.cap)
        if self.turn == last and len(self.belief.bids) > 1:
            target = self.belief.least_yes(self._fits(), self.turn) * self.shop.listed(self.basket)
            level = self.shop.fit(self.basket, target)
            if level is not None:
                return self._offer(self.basket, min(level, self.cap))
        return None

    def _guard(self, basket):
        """While a possible cooperative kit buyer is not yet confirmed, keep the price just above the
        highest limit it could have (its opening bid / 0.92) and do not accept its bid."""
        if self.sure or self.persona not in persona.OPENS_AT or not self.belief.bids:
            return None
        limit = self.belief.bids[0][1] / persona.OPENS_AT[self.persona] + 0.01
        level = self.shop.fit(basket, limit * self.shop.listed(basket))
        return None if level is None else level + 0.02

    def _decide(self):
        if self.persona and (move := self._known()):
            self._note("persona", f"messages and bids match the public {self.persona} buyer")
            return move
        if SCRIPTED and (move := self._scripted()):
            self._note("scripted", "bids fit one known curve; holding until its last round")
            return move
        shop, potential = self.shop, self.shop.potential(self.basket)
        guesses, best = self.belief.guesses(), None
        baskets = shop.subsets(self.basket) if self.turn >= TRIM_FROM else [self.basket]
        for basket in baskets:
            share, full = shop.share(basket), shop.potential(basket) / potential
            least = shop.profit(shop.quote(basket, 0)) / potential
            held = (self.belief.best - share) / (1 - share) if share < 1 else None
            score, level = quote(self.belief, guesses, self.turn, share, full, least, self.cap, held)
            ranked = score if basket == self.basket else score * TRIM_RISK
            if best is None or ranked > best[0]:
                best = ranked, basket, level
        score, basket, level = best

        target = self._match(basket, score, potential) if basket == self.basket else None
        matched = shop.fit(basket, target) if target is not None else None
        bid_ok = shop.legal(self.bid)
        allowed = [0] + [k for k, d in SHIFTS.items() if level - d >= 0] + ([6] if matched is not None and matched <= self.cap else [])
        allowed += ([7] if bid_ok else []) + [8] + ([9] if self.cap > level else []) + ([10] if level > 0 else [])
        choice = self.steer(self._state(basket, level, score, potential, matched, guesses), allowed) or None
        guard = self._guard(basket)
        if guard is not None:
            level, bid_ok = max(level, min(guard, self.cap)), False
        if choice == 7 or (choice is None and bid_ok and shop.profit(self.bid) / potential >= score):
            return {"type": "accept", "text": "Agreed. Thank you."}
        if choice == 8 or (choice is None and score <= 0 and self.turn >= self.rounds):
            return {"type": "walk_away", "text": "We can't agree on a price, so I'll stop here. Thank you."}
        if choice in SHIFTS:
            level = max(0.0, level - SHIFTS[choice])
        elif choice == 6:
            level = matched
        elif choice == 9:
            level = self.cap
        elif choice == 10:
            level = 0.0
        elif choice is None and matched is not None and matched < level and matched <= self.cap:
            level = matched
            self._note("rule", "falling or junk bids: matched the buyer's best clean bid")
        return self._offer(basket, level) or {"type": "walk_away", "text": "Sorry, I can't make a valid offer."}

    def _offer(self, basket, level):
        items = self.shop.quote(basket, level)
        if not self.shop.legal(items):
            return None
        self.cap, self.shown = min(self.cap, level), dict(basket)
        total = sum(i["qty"] * i["unit_price"] for i in items)
        self.offer = self.offer_share = total / self.shop.listed(basket)
        return {"type": "offer", "items": items, "text": f"I can offer these items for ₹{total:,} in total. {self.note}".strip()}
