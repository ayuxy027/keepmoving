"""Melon, Beluga's head: decisions from the measured gains of the nearest judged turns (learn/melon.py trains it).

For each allowed move, Melon takes the mean measured gain over the planner among the k nearest judged turns where
that move was allowed, and its standard error. The seller uses Melon in one place by default: it vetoes the
one-time counter (move 11) when the nearest cases say countering loses (seller.VETO). learn/head.json holds the
settings; the cases come from the SQLite libraries it names. Pure standard library: no NumPy at runtime.
"""
import heapq
import json
import math
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("plan", "down5", "down10", "down20", "down35", "down50", "match", "accept", "walk", "hold", "floor", "counter")


class Melon:
    def __init__(self, dbs, k, z, margin, weights, splits=("train", "validation")):
        rows = []
        for db in dbs:
            rows += sqlite3.connect(f"file:{HERE / db}?mode=ro", uri=True).execute(
                f"select features, allowed, gains, buyer, seed, neg, turn from cases where split in "
                f"({','.join('?' * len(splits))})", splits).fetchall()
        X = [json.loads(r[0]) for r in rows]
        n = len(X)
        self.mean = [sum(c) / n for c in zip(*X)]
        self.std = [math.sqrt(sum((v - m) ** 2 for v in c) / n) + 1e-9 for c, m in zip(zip(*X), self.mean)]
        self.keep = [j for j, w in enumerate(weights) if w > 0]
        self.root = [math.sqrt(weights[j]) for j in self.keep]
        self.X = [self._scale(x) for x in X]
        self.gains = [{int(a): json.loads(r[2]).get(str(a), 0.0) for a in json.loads(r[1]) if a} for r in rows]
        self.where = [f"{r[3]} seed {r[4]} {r[5]} turn {r[6]}" for r in rows]
        self.rounds = {}
        for i, x in enumerate(X):
            self.rounds.setdefault(round(x[0] * 10), []).append(i)
        self.k, self.z, self.margin = k, z, margin

    def _scale(self, x):
        return [max(-5.0, min(5.0, (x[j] - self.mean[j]) / self.std[j])) * r for j, r in zip(self.keep, self.root)]

    def _nearest(self, state):
        """Exact k nearest cases. Cases from the closest turns are visited first, so the k-th best distance shrinks
        early and most other cases are abandoned after a few features."""
        x, turn, best = self._scale(state), round(state[0] * 10), []
        for r in sorted(self.rounds, key=lambda r: abs(r - turn)):
            for i in self.rounds[r]:
                bound = -best[0][0] if len(best) == self.k else math.inf
                total = 0.0
                for a, b in zip(x, self.X[i]):
                    total += (a - b) ** 2
                    if total >= bound:
                        break
                else:
                    if len(best) < self.k:
                        heapq.heappush(best, (-total, -i))
                    else:
                        heapq.heapreplace(best, (-total, -i))
        return sorted((-d, -i) for d, i in best)

    @staticmethod
    def _stats(g):
        mean = sum(g) / len(g)
        return mean, math.sqrt(sum((x - mean) ** 2 for x in g) / (len(g) - 1) / len(g))

    def estimate(self, state, move):
        """(mean gain, standard error, count) of `move` among the k nearest judged turns where it was allowed."""
        g = [self.gains[i][move] for _, i in self._nearest(state) if move in self.gains[i]]
        return (*self._stats(g), len(g)) if len(g) >= 3 else None


def load(settings=HERE / "learn" / "head.json"):
    """Melon from its settings file, or None when the file is missing."""
    settings = Path(settings)
    if not settings.exists():
        return None
    s = json.loads(settings.read_text())
    return Melon(s["dbs"], s["k"], s["z"], s["margin"], s["weights"])
