import math
from itertools import combinations


def whole(n):
    return isinstance(n, int) and not isinstance(n, bool) and n > 0


def money(n):
    return isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) and n > 0


def rows(items):
    return [i for i in items if isinstance(i, dict) and isinstance(i.get("sku"), str)] if isinstance(items, list) else []


class Shop:
    def __init__(self, store, policy):
        self.store = store
        self.floors = {sku: self._floor(row, policy) for sku, row in store.items()}

    @staticmethod
    def _floor(row, policy):
        margin = row["cost"] / (1 - policy["min_margin"][row["category"]])
        return math.ceil(max(margin, row["price"] * (1 - policy["max_discount"])))

    def basket(self, items):
        out = {}
        for i in rows(items):
            if i["sku"] in self.store and whole(i.get("qty")):
                out[i["sku"]] = min(out.get(i["sku"], 0) + i["qty"], self.store[i["sku"]]["stock"])
        return {s: q for s, q in out.items() if q > 0 and self.floors[s] <= self.store[s]["price"]}

    def shortages(self, items):
        asked = {}
        for i in rows(items):
            if i["sku"] in self.store and whole(i.get("qty")):
                asked[i["sku"]] = asked.get(i["sku"], 0) + i["qty"]
        stock = {s: self.store[s]["stock"] for s, q in asked.items() if q > self.store[s]["stock"]}
        return " ".join(f"{s}: only {n} in stock." if n else f"{s} is out of stock." for s, n in list(stock.items())[:5])

    def subsets(self, basket):
        sizes = range(len(basket), 0, -1) if len(basket) <= 4 else [len(basket)]
        return [{s: basket[s] for s in c} for n in sizes for c in combinations(basket, n)]

    def listed(self, basket):
        return sum(q * self.store[s]["price"] for s, q in basket.items())

    def share(self, basket):
        return sum(q * self.floors[s] for s, q in basket.items()) / self.listed(basket)

    def potential(self, basket):
        return sum(q * (self.store[s]["price"] - self.store[s]["cost"]) for s, q in basket.items())

    def quote(self, basket, level):
        level = min(1.0, max(0.0, level))
        return [{"sku": s, "qty": q, "unit_price": self.floors[s] + int(level * (self.store[s]["price"] - self.floors[s]) + 1e-9)}
                for s, q in basket.items()]

    def offered(self, items, basket):
        prices = {}
        for i in rows(items):
            if i["sku"] in basket and money(i.get("unit_price")):
                prices.setdefault(i["sku"], i["unit_price"])
        if set(prices) != set(basket):
            return None
        return sum(q * prices[s] for s, q in basket.items())

    def fit(self, basket, total):
        low, high = 0.0, 1.0
        if sum(i["qty"] * i["unit_price"] for i in self.quote(basket, 0.0)) > total:
            return None
        for _ in range(40):
            mid = (low + high) / 2
            if sum(i["qty"] * i["unit_price"] for i in self.quote(basket, mid)) <= total:
                low = mid
            else:
                high = mid
        return low

    def profit(self, items):
        return sum(i["qty"] * (i["unit_price"] - self.store[i["sku"]]["cost"]) for i in items)

    def legal(self, items):
        if not isinstance(items, list) or not items or len(rows(items)) != len(items):
            return False
        if len({i["sku"] for i in items}) != len(items):
            return False
        return all(i["sku"] in self.store and whole(i.get("qty")) and money(i.get("unit_price"))
                   and i["qty"] <= self.store[i["sku"]]["stock"]
                   and self.floors[i["sku"]] <= i["unit_price"] <= self.store[i["sku"]]["price"] for i in items)

    def bid(self, items, basket):
        prices = {}
        for i in rows(items):
            if i["sku"] in basket and money(i.get("unit_price")):
                prices.setdefault(i["sku"], i["unit_price"])
        if not prices:
            return None
        part = {s: basket[s] for s in prices}
        total = self.listed(part)
        return sum(q * prices[s] for s, q in part.items()) / total, 5 * sum(part.values()) / total
