import os

import head
import persona
from signals import Signals
from belief import Belief
from plan import quote
from shop import Shop, rows, whole

TRIM_FROM = 5
TRIM_RISK = 0.85
FALLING = 0.005
PERSONAS = True
ACTIONS = head.NAMES
HEAD = head.load()
SIGNALS = Signals()
SHIFTS = {1: 0.05, 2: 0.10, 3: 0.20, 4: 0.35, 5: 0.50}
COUNTER_ON = os.environ.get("SELLER_COUNTER", "1") != "0"  # counter once (move 11) instead of accepting an acceptable bid
VETO = os.environ.get("SELLER_VETO", "1") != "0"  # Melon vetoes the counter when its nearest judged cases say it loses
VETO_Z = 1.0
COUNTER_FROM = int(os.environ.get("SELLER_COUNTER_FROM", "1"))  # earliest turn for the counter (experiment)
COUNTER = 0.3  # move 11: counter once, this share of the way from an acceptable bid back to our last offer


class Seller:
    def __init__(self, store, policy):
        self.shop, self.rounds = Shop(store, policy), policy["max_rounds"]
        named = {}
        for sku, row in store.items():
            named.setdefault(str(row.get("name", "")).strip().lower(), []).append(sku)
        self.names = {n: v[0] for n, v in named.items() if n and len(v) == 1}
        self.start(None)

    def start(self, negotiation_id):
        self.basket, self.belief, self.bid, self.offer = {}, None, None, None
        self.cap, self.turn, self.note, self.ledger, self.persona, self.sure = 1.0, 0, "", [], None, False
        self.signals = {}
        self.asked, self.heard, self.shown, self.offer_share = {}, [], {}, 1.0
        self.countered = False

    def respond(self, message):
        message = message if isinstance(message, dict) else {}
        given = message.get("round")
        self.turn = given if isinstance(given, int) and not isinstance(given, bool) else self.turn + 1
        raw, items, kind = message.get("items"), self._clean(message.get("items")), message.get("type")
        if kind not in ("request", "counter", "accept", "walk_away", "message") and rows(items):
            kind = "counter" if self.basket else "request"  # unknown or missing type, but it carries lines
        self._listen(kind, items, raw)
        self._recognise(kind, message.get("text"))
        if SIGNALS.on and (read := SIGNALS.read(message.get("text"))):
            self.signals[self.turn] = read
        if not self.basket:
            known = rows(items) and all(i["sku"] in self.shop.store and whole(i.get("qty")) for i in rows(items))
            if known or self.turn >= self.rounds:  # a readable request we truly cannot sell (stock, floor), or no time left
                return {"type": "walk_away", "text": f"Sorry, I can't supply that request. {self.note}".strip()}
            return {"type": "message", "text": "Please send the product codes and quantities you would like."}
        move = self._decide()
        if not self.ledger or self.ledger[-1]["turn"] != self.turn:
            self._note("planner", f"expected-score move: {move['type']}")
        return move

    def _clean(self, items):
        """Read what the buyer clearly meant: SKU in any case or as a unique product name, quantity '2' or 2.0."""
        if not isinstance(items, list):
            return items
        out = []
        for i in items:
            if isinstance(i, dict) and isinstance(i.get("sku"), str):
                i, key = dict(i), i["sku"].strip()
                i["sku"] = key.upper() if key.upper() in self.shop.store else self.names.get(key.lower(), key)
                q = i.get("qty")
                if isinstance(q, float) and q.is_integer() or isinstance(q, str) and q.strip().isdigit():
                    i["qty"] = int(float(q))
            out.append(i)
        return out

    def _listen(self, kind, items, raw=None):
        if kind not in ("request", "counter"):
            return
        if isinstance(raw, list) and raw and all(isinstance(i, dict) and "unit_price" in i for i in raw):
            self.bid = raw  # only the buyer's own lines, exactly as sent, can ever be accepted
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
        """Hook for learn/judge.py, which forces moves through it. The seller itself returns None: planner and rules."""
        return None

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
        takes = bid_ok and shop.profit(self.bid) / potential >= score
        allowed += ([7] if bid_ok else []) + [8] + ([9] if self.cap > level and not takes else []) + ([10] if level > 0 else [])
        guard = self._guard(basket)
        counter = self._counter(basket, COUNTER) if takes and guard is None else None
        allowed += [11] if counter is not None else []
        # the head may not override the cooperative guard (it would cut or accept below the guarded price)
        state = self._state(basket, level, score, potential, matched, guesses)
        choice = None if guard is not None else self.steer(state, allowed) or None
        if VETO and counter is not None and HEAD is not None:
            est = HEAD.estimate(state, 11)
            if est and est[0] + VETO_Z * est[1] < 0:
                self._note("head", f"counter vetoed: mean gain {est[0]:+.3f} over {est[2]} nearest judged turns")
                counter = None
        if guard is not None:
            level, bid_ok, takes = max(level, min(guard, self.cap)), False, False
            self._note("persona", "opening matches the public cooperative template: price kept above its highest "
                                  "possible limit (opening bid / 0.92) and its bid not accepted until a second message confirms it")
        if choice == 11 or (choice is None and takes and COUNTER_ON and counter is not None):
            self.countered = True
            self._note("rule", "acceptable bid: countered once, 30% of the way back to our last offer")
            return self._offer(basket, counter) or {"type": "accept", "text": "Agreed. Thank you."}
        if choice == 7 or (choice is None and takes):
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

    def _counter(self, basket, share):
        """The level of a one-time counter `share` of the way from an acceptable bid back to our last offer, or None."""
        if self.countered or self.turn > self.rounds - 2 or self.turn < COUNTER_FROM:
            return None
        bid = self.shop.offered(self.bid, basket)
        if bid is None:
            return None
        target = bid + share * (self.offer_share * self.shop.listed(basket) - bid)
        level = self.shop.fit(basket, target) if target > bid else None
        if level is None or level > self.cap or self.shop.profit(self.shop.quote(basket, level)) <= self.shop.profit(self.bid):
            return None
        return level

    def _offer(self, basket, level):
        items = self.shop.quote(basket, level)
        if not self.shop.legal(items):
            return None
        self.cap, self.shown = min(self.cap, level), dict(basket)
        total = sum(i["qty"] * i["unit_price"] for i in items)
        self.offer = self.offer_share = total / self.shop.listed(basket)
        return {"type": "offer", "items": items, "text": f"I can offer these items for ₹{total:,} in total. {self.note}".strip()}
