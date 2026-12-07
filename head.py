"""Case memory: the head that picks a move from the nearest proven cases in learn/cases.db.

Off unless learn/head.json exists (written by learn/train.py with the chosen settings). Pure standard
library: the seller needs no NumPy at runtime.
"""
import json
import math
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("plan", "down5", "down10", "down20", "down35", "down50", "match", "accept", "walk", "hold", "floor")


class Memory:
    def __init__(self, db, k, agree, reach, splits=("train", "validation")):
        rows = sqlite3.connect(f"file:{db}?mode=ro", uri=True).execute(
            f"select features, label, buyer, seed, neg, turn, gains from cases where label >= 0 and split in "
            f"({','.join('?' * len(splits))})", splits).fetchall()
        X = [json.loads(r[0]) for r in rows]
        n = len(X)
        self.mean = [sum(c) / n for c in zip(*X)]
        self.std = [math.sqrt(sum((v - m) ** 2 for v in c) / n) + 1e-9 for c, m in zip(zip(*X), self.mean)]
        self.X = [self._scale(x) for x in X]
        self.cases = [(r[1], f"{r[2]} seed {r[3]} {r[4]} turn {r[5]}", json.loads(r[6])) for r in rows]
        self.k, self.agree, self.reach = k, agree, reach

    def _scale(self, x):
        return [(v - m) / s for v, m, s in zip(x, self.mean, self.std)]

    def pick(self, state, allowed):
        """(move, reason): the nearest cases' majority move, or 0 when they are too far or disagree."""
        x = self._scale(state)
        near = sorted((sum((a - b) ** 2 for a, b in zip(x, c)), i) for i, c in enumerate(self.X))[:self.k]
        if math.sqrt(near[0][0]) > self.reach:
            return 0, f"new situation: nearest case at distance {math.sqrt(near[0][0]):.2f}"
        votes = {}
        for _, i in near:
            votes[self.cases[i][0]] = votes.get(self.cases[i][0], 0) + 1
        move = max(votes, key=votes.get)
        label, where, gains = self.cases[next(i for _, i in near if self.cases[i][0] == move)]
        why = f"{votes[move]} of {self.k} nearest cases say {NAMES[move]}, e.g. {where} ({gains.get(str(move), 0.0):+.2f})"
        if move not in allowed or votes[move] < self.agree * self.k:
            return 0, "no clear vote: " + why
        return move, why


def load():
    settings = HERE / "learn" / "head.json"
    if not settings.exists():
        return None
    s = json.loads(settings.read_text())
    return Memory(HERE / "learn" / "cases.db", s["k"], s["agree"], s["reach"])
