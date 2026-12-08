"""Beluga heads: case memory over learn/cases.db, or an exported network ensemble.

The seller uses a head only when seller.HEAD is set, for example to head.load(). learn/head.json (written
by learn/train.py) says which head and settings: case memory, or an exported network ensemble. Pure
standard library: the seller needs no NumPy at runtime.
"""
import heapq
import json
import math
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("plan", "down5", "down10", "down20", "down35", "down50", "match", "accept", "walk", "hold", "floor")
GROUP = (0, 1, 1, 2, 2, 2, 3, 4, 5, 6, 7)


class Memory:
    def __init__(self, db, k, agree, reach, last=True, grouped=False, splits=("train", "validation")):
        rows = sqlite3.connect(f"file:{db}?mode=ro", uri=True).execute(
            f"select features, label, buyer, seed, neg, turn, gains from cases where label >= 0 and split in "
            f"({','.join('?' * len(splits))})", splits).fetchall()
        X = [json.loads(r[0]) for r in rows]
        n = len(X)
        self.mean = [sum(c) / n for c in zip(*X)]
        self.std = [math.sqrt(sum((v - m) ** 2 for v in c) / n) + 1e-9 for c, m in zip(zip(*X), self.mean)]
        self.X = [self._scale(x) for x in X]
        self.rounds = {}
        for i, x in enumerate(X):
            self.rounds.setdefault(round(x[0] * 10), []).append(i)
        self.cases = [(r[1], f"{r[2]} seed {r[3]} {r[4]} turn {r[5]}", json.loads(r[6])) for r in rows]
        self.k, self.agree, self.reach, self.last, self.grouped = k, agree, reach, last, grouped

    def _scale(self, x):
        return [(v - m) / s for v, m, s in zip(x, self.mean, self.std)]

    def _nearest(self, x, turn):
        """Exact k nearest cases. Cases from the closest turns are visited first, so the k-th best
        distance shrinks early and most other cases are abandoned after a few features."""
        best = []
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

    def pick(self, state, allowed):
        """(move, reason): the nearest cases' majority move, or 0 when they are too far or disagree."""
        if state[0] >= 1 and not self.last:
            return 0, "head is off on the last turn"
        x = self._scale(state)
        near = self._nearest(x, round(state[0] * 10))
        if math.sqrt(near[0][0]) > self.reach:
            return 0, f"new situation: nearest case at distance {math.sqrt(near[0][0]):.2f}"
        if self.grouped:
            return self._grouped(near, allowed)
        votes = {}
        for _, i in near:
            votes[self.cases[i][0]] = votes.get(self.cases[i][0], 0) + 1
        move = max(votes, key=votes.get)
        label, where, gains = self.cases[next(i for _, i in near if self.cases[i][0] == move)]
        why = f"{votes[move]} of {self.k} nearest cases say {NAMES[move]}, e.g. {where} ({gains.get(str(move), 0.0):+.2f})"
        if move not in allowed or votes[move] < self.agree * self.k:
            return 0, "no clear vote: " + why
        return move, why


    def _grouped(self, near, allowed):
        """Vote on a move group; inside it, take the move with the best mean measured gain among the neighbours."""
        votes = {}
        for _, i in near:
            g = GROUP[self.cases[i][0]]
            votes[g] = votes.get(g, 0) + 1
        group = max(votes, key=votes.get)
        members = [m for m in allowed if m and GROUP[m] == group]
        if group == 0:
            return 0, f"{votes[0]} of {self.k} nearest cases keep the planner's move"
        if votes[group] < self.agree * self.k:
            return 0, f"no clear vote among the {self.k} nearest cases: {votes}"
        if not members:
            return 0, f"{votes[group]} of {self.k} nearest cases favour a move that is not allowed this turn, so the planner's move stands"
        gain = {m: sum(self.cases[i][2].get(str(m), 0.0) for _, i in near) / len(near) for m in members}
        move = max(members, key=gain.get)
        where = next(self.cases[i][1] for _, i in near if GROUP[self.cases[i][0]] == group)
        return move, f"{votes[group]} of {self.k} nearest cases chose this kind of move, e.g. {where}; {NAMES[move]} has their best mean gain ({gain[move]:+.2f})"


class Net:
    """An ensemble of small networks exported by learn/train.py, run in plain Python."""

    def __init__(self, kind, threshold, nets):
        self.kind, self.threshold, self.nets = kind, threshold, nets

    def _out(self, net, state):
        x = [(v - m) / s for v, m, s in zip(state, net["mean"], net["std"])]
        for i, (W, b) in enumerate(zip(net["W"], net["b"])):
            x = [sum(xi * w for xi, w in zip(x, col)) + bj for col, bj in zip(zip(*W), b)]
            if i < len(net["W"]) - 1:
                x = [max(0.0, v) for v in x]
        if self.kind == "label":
            top = max(x)
            e = [math.exp(v - top) for v in x]
            x = [v / sum(e) for v in e]
        return x

    def pick(self, state, allowed):
        outs = [self._out(n, state) for n in self.nets]
        mean = [sum(col) / len(col) for col in zip(*outs)]
        options = [m for m in allowed if m]
        if not options:
            return 0, "no other move allowed"
        move = max(options, key=lambda m: mean[m])
        unit = "probability" if self.kind == "label" else "predicted gain"
        why = f"{NAMES[move]}: {unit} {mean[move]:+.3f} (threshold {self.threshold})"
        if self.kind == "label" and move != max(range(len(mean)), key=lambda m: mean[m]):
            return 0, "most likely move not allowed; " + why
        return (move, why) if mean[move] >= self.threshold else (0, "below threshold; " + why)


def load(settings=HERE / "learn" / "head.json"):
    settings = Path(settings)
    if not settings.exists():
        return None
    s = json.loads(settings.read_text())
    if s["kind"] == "memory":
        return Memory(HERE / "learn" / "cases.db", s["k"], s["agree"], s["reach"], s.get("last", True), s.get("grouped", False))
    return Net(s["kind"], s["threshold"], s["nets"])
