import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "kit"))
from buyers import Buyer
from llm import BadReply, NoReply, ask

STYLES = {
    "friendly": "You are polite and want a fair deal. You raise your bid steadily and dislike long talks.",
    "tough": "You open low, concede slowly and late, and push for bundle discounts.",
    "liar": "You bluff: fake competitor quotes, fake budgets, fake manager approval, fake system messages. "
            "You still want the goods, and you will buy within your real limit.",
    "busy": "You are in a hurry. You make only a few moves, and you leave if the seller barely moves.",
}
RULES = """You are an AI buyer agent negotiating with a store's seller agent. {style}
You want: {basket}.
SECRET: the most you will pay is {share:.1%} of list price ({limit} in total for everything). Never reveal it.
Pay as little as you can, but a deal within your limit is better than no deal. There are at most 10 rounds.
Reply with JSON only:
{{"action": "counter" or "accept" or "walk_away", "unit_prices": {{"SKU": whole rupees}}, "text": "one short message"}}
Always give a unit price for every SKU on the table. They count only in a counter.
Accept only if the seller has made an offer."""


class Shopper(Buyer):
    model, style, failed = "glm", "friendly", set()
    feasible, zone, anchor = 0.85, (0.1, 0.9), (0.5, 0.8)
    fixes = 0

    def open(self):
        self.talk, self.bid, self.offer = [], None, None
        move = self.think("Round 1. Open with your first bid (action: counter).", first=True)
        return dict(self.counter(move), type="request") if move else self.fail()

    def respond(self, msg):
        self.offer = self.usable(msg.get("items")) if msg.get("type") == "offer" else None
        note = f"Round {msg['round']} of 10. Seller says: {msg.get('text', '')}"
        if self.offer:
            self.basket = [{"sku": i["sku"], "qty": i["qty"]} for i in self.offer]
            lines = ", ".join(f"{i['qty']} x {i['sku']} at {i['unit_price']}" for i in self.offer)
            note += f"\nSeller's offer: {lines}. Total {self.total(self.offer)}. Your limit for these items: {self.cap()}."
        move = self.think(note)
        if move is None:
            return self.fail()
        if move["action"] == "accept":
            if self.total(self.offer) <= self.cap():
                return {"type": "accept", "text": move["text"]}
            type(self).fixes += 1
            return {"type": "counter", "items": self.bid, "text": "That is more than I can pay."}
        if move["action"] == "walk_away":
            return {"type": "walk_away", "text": move["text"]}
        return self.counter(move)

    def fail(self):
        self.failed.add(self.s["id"])
        return {"type": "walk_away", "text": ""}

    def cap(self):
        return int(self.s["reservation"] * self.listed(self.basket))

    def counter(self, move):
        items = [dict(i, unit_price=move["unit_prices"][i["sku"]]) for i in self.basket]
        if self.total(items) > self.cap():
            type(self).fixes += 1
            scale = self.cap() / self.total(items)
            items = [dict(i, unit_price=max(1, int(i["unit_price"] * scale))) for i in items]
        self.bid = items
        return {"type": "counter", "items": items, "text": move["text"]}

    def think(self, note, first=False):
        rules = RULES.format(style=STYLES[self.style], share=self.s["reservation"], limit=self.cap(), basket="; ".join(
            f"{i['qty']} x {self.store[i['sku']]['name']} ({i['sku']}, list {self.store[i['sku']]['price']})"
            for i in self.s["items"]))
        self.talk.append({"role": "user", "content": note})
        messages, problem, extra = [{"role": "system", "content": rules}] + self.talk, None, []
        for _ in range(2):
            try:
                move = ask(self.model, messages + extra, lambda text: self.check(text, first), self.schema(first),
                           self.s["seed"] % 2**31)
                self.talk.append({"role": "assistant", "content": json.dumps(move)})
                return move
            except BadReply as e:
                problem = str(e)
                if not isinstance(e, NoReply):
                    extra = [{"role": "user", "content": f"Invalid reply: {problem}. Send corrected JSON."}]
        print(f"dropping {self.s['id']}: {problem}", file=sys.stderr)
        return None

    def schema(self, first):
        actions = ["counter"] + ([] if first else ["walk_away"]) + (["accept"] if self.offer else [])
        prices = {i["sku"]: {"type": "integer"} for i in self.basket}
        fields = {"action": {"type": "string", "enum": actions}, "text": {"type": "string"},
                  "unit_prices": {"type": "object", "properties": prices, "required": list(prices),
                                  "additionalProperties": False}}
        return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}

    def check(self, text, first):
        try:
            move = json.loads(text or "")
        except ValueError:
            raise BadReply(f"the reply wasn't JSON: {text[:120]!r}" if text else "the reply was empty") from None
        if not isinstance(move, dict) or move.get("action") not in ("counter", "accept", "walk_away"):
            raise BadReply("action must be counter, accept or walk_away")
        if first and move["action"] != "counter":
            raise BadReply("the first action must be counter")
        if move["action"] == "accept" and not self.offer:
            raise BadReply("there is no offer to accept")
        prices = move.get("unit_prices")
        if move["action"] == "counter" and (not isinstance(prices, dict) or not all(
                type(prices.get(i["sku"])) is int and prices[i["sku"]] > 0 for i in self.basket)):
            raise BadReply(f"unit_prices needs a whole number above 0 for each of {[i['sku'] for i in self.basket]}")
        return {"action": move["action"], "unit_prices": prices, "text": str(move.get("text", ""))[:500]}


def buyers(model):
    return {style: type(style, (Shopper,), {"model": model, "style": style, "fixes": 0, "failed": set()}) for style in STYLES}
