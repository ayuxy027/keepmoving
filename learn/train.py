"""Train and compare heads on the case library.

    python3 learn/train.py

A head picks one move per judged turn, or 0 to keep the planner's move. Every judged turn stores the
measured gain of every allowed move, so any head is scored offline by the mean gain of the moves it
picks: the planner scores 0, the proven labels score the most a head can get on these turns.
Settings are chosen on the validation split; the test split (held-out families) is reported once.
"""
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "learn" / "cases.db"
MOVES = 11


def load(split):
    rows = sqlite3.connect(DB).execute(
        "select features, allowed, gains, label, buyer from cases where split = ?", (split,)).fetchall()
    X = np.array([json.loads(r[0]) for r in rows])
    allowed = [set(json.loads(r[1])) for r in rows]
    gains = [{int(a): g for a, g in json.loads(r[2]).items()} for r in rows]
    y = np.array([r[3] for r in rows])
    return X, allowed, gains, y, [r[4] for r in rows]


def score(picks, allowed, gains):
    """Mean measured gain of the picked moves, and the share of turns where the pick lost."""
    got = [g.get(p, 0.0) if p in a else 0.0 for p, a, g in zip(picks, allowed, gains)]
    return float(np.mean(got)), float(np.mean([x < -0.01 for x in got])), float(np.mean([p != 0 for p in picks]))


GROUP = (0, 1, 1, 2, 2, 2, 3, 4, 5, 6, 7)


class Memory:
    """k-nearest-neighbour policy over judged turns with a clear label (keep or a should move).
    grouped: neighbours vote on a move group (keep, small cut, big cut, match, accept, walk, hold, floor);
    the move inside the winning group is the one with the best mean measured gain among those neighbours."""

    def __init__(self, X, y, k, agree, reach, gains=None, grouped=False):
        keep = y >= 0
        self.mean, self.std = X.mean(0), X.std(0) + 1e-9
        self.X, self.y = (X[keep] - self.mean) / self.std, y[keep]
        self.gains = [g for g, k_ in zip(gains, keep) if k_] if gains else None
        self.k, self.agree, self.reach, self.grouped = k, agree, reach, grouped

    def pick(self, x, allowed):
        d = np.sqrt((((self.X - (x - self.mean) / self.std)) ** 2).sum(1))
        near = np.argsort(d)[:self.k]
        if d[near[0]] > self.reach:
            return 0
        if not self.grouped:
            votes = np.bincount(self.y[near], minlength=MOVES)
            move = int(votes.argmax())
            return move if move in allowed and votes[move] >= self.agree * self.k else 0
        groups = np.bincount([GROUP[m] for m in self.y[near]], minlength=8)
        group = int(groups.argmax())
        if group == 0 or groups[group] < self.agree * self.k:
            return 0
        members = [m for m in allowed if m and GROUP[m] == group]
        if not members:
            return 0
        return max(members, key=lambda m: np.mean([self.gains[i].get(m, 0.0) for i in near]))


class Net:
    """Inputs -> 64 -> 64 -> 11, plain NumPy with Adam.
    kind "label": softmax classifier on clear labels, class-balanced.
    kind "gain": regression of every allowed move's measured gain (masked squared error), all judged turns."""

    def __init__(self, X, y, seed=0, epochs=400, rate=3e-3, decay=1e-4, kind="label", allowed=None, gains=None):
        self.kind = kind
        if kind == "label":
            keep = y >= 0
            X, y = X[keep], y[keep]
            weight = 1 / np.maximum(1, np.bincount(y, minlength=MOVES))[y]
            weight = (weight * len(y) / weight.sum())[:, None]
            target = np.eye(MOVES)[y]
        else:
            target = np.array([[g.get(a, 0.0) for a in range(MOVES)] for g in gains])
            weight = np.array([[a in al for a in range(MOVES)] for al in allowed], dtype=float)
        self.mean, self.std = X.mean(0), X.std(0) + 1e-9
        X = (X - self.mean) / self.std
        rng = np.random.default_rng(seed)
        sizes = (X.shape[1], 64, 64, MOVES)
        self.W = [rng.normal(0, np.sqrt(2 / a), (a, b)) for a, b in zip(sizes, sizes[1:])]
        self.b = [np.zeros(b) for b in sizes[1:]]
        m = [np.zeros_like(p) for p in self.W + self.b]
        v = [np.zeros_like(p) for p in self.W + self.b]
        for step in range(1, epochs + 1):
            acts = self._forward(X)
            grad = (acts[-1] - target) * weight / len(X)
            grads_W, grads_b = [], []
            for i in range(len(self.W) - 1, -1, -1):
                grads_W.insert(0, acts[i].T @ grad + decay * self.W[i])
                grads_b.insert(0, grad.sum(0))
                if i:
                    grad = (grad @ self.W[i].T) * (acts[i] > 0)
            for j, (p, g) in enumerate(zip(self.W + self.b, grads_W + grads_b)):
                m[j] = 0.9 * m[j] + 0.1 * g
                v[j] = 0.999 * v[j] + 0.001 * g * g
                p -= rate * (m[j] / (1 - 0.9 ** step)) / (np.sqrt(v[j] / (1 - 0.999 ** step)) + 1e-8)

    def _forward(self, X):
        acts = [X]
        for i, (W, b) in enumerate(zip(self.W, self.b)):
            z = acts[-1] @ W + b
            if i < len(self.W) - 1:
                acts.append(np.maximum(z, 0))
            elif self.kind == "gain":
                acts.append(z)
            else:
                e = np.exp(z - z.max(1, keepdims=True))
                acts.append(e / e.sum(1, keepdims=True))
        return acts

    def probs(self, X):
        return self._forward((X - self.mean) / self.std)[-1]


def net_picks(nets, X, allowed, sure):
    """Label nets: the most likely move if its probability reaches `sure`. Gain nets: the move with the
    highest predicted gain if it beats the planner by at least `sure`."""
    p = np.mean([n.probs(X) for n in nets], axis=0)
    out = []
    for row, a in zip(p, allowed):
        if nets[0].kind == "gain":
            row = np.array([row[m] if m in a and m else -np.inf for m in range(MOVES)])
        move = int(row.argmax())
        out.append(move if move and move in a and row[move] >= sure else 0)
    return out


def export(results):
    """Write the best head of each kind to learn/head-<kind>.json, for learn/head.json and online tests."""
    for kind in ("memory", "grouped-memory", "net", "gain-net"):
        _, name, head = next(r for r in results if r[1].startswith(kind))
        if kind.endswith("memory"):
            out = {"kind": "memory", "k": head.k, "agree": head.agree, "reach": head.reach, "grouped": head.grouped}
        else:
            nets, threshold = head
            out = {"kind": nets[0].kind, "threshold": threshold, "nets": [
                {"mean": n.mean.tolist(), "std": n.std.tolist(), "W": [w.tolist() for w in n.W],
                 "b": [b.tolist() for b in n.b]} for n in nets]}
        (ROOT / "learn" / f"head-{kind}.json").write_text(json.dumps(out))


def main():
    tr, va, te = load("train"), load("validation"), load("test")
    print(f"turns: train {len(tr[0])}, validation {len(va[0])}, test {len(te[0])}")
    for name, (X, a, g, y, _) in (("validation", va), ("test", te)):
        print(f"  {name}: clear labels {np.mean(y >= 0):.0%}, should-change {np.mean(y > 0):.0%}, "
              f"best proven gain {score(np.maximum(y, 0), a, g)[0]:+.4f} per turn")

    results = []
    for k in (5, 9, 15, 25):
        for agree in (0.6, 0.8):
            for reach in (1.0, 2.0, 4.0):
                for grouped in (False, True):
                    head = Memory(tr[0], tr[3], k, agree, reach, tr[2], grouped)
                    picks = [head.pick(x, a) for x, a in zip(va[0], va[1])]
                    tag = "grouped-memory" if grouped else "memory"
                    results.append((score(picks, va[1], va[2]), f"{tag} k={k} agree={agree} reach={reach}", head))
    nets = [Net(tr[0], tr[3], seed=s) for s in range(3)]
    for sure in (0.5, 0.7, 0.85, 0.95):
        picks = net_picks(nets, va[0], va[1], sure)
        results.append((score(picks, va[1], va[2]), f"net x3 sure={sure}", (nets, sure)))
    gain_nets = [Net(tr[0], tr[3], seed=s, kind="gain", allowed=tr[1], gains=tr[2]) for s in range(3)]
    for margin in (0.02, 0.05, 0.1, 0.2):
        picks = net_picks(gain_nets, va[0], va[1], margin)
        results.append((score(picks, va[1], va[2]), f"gain-net x3 margin={margin}", (gain_nets, margin)))

    results.sort(key=lambda r: -r[0][0])
    print("\nvalidation (mean gain per turn, share of turns that lost, share of turns changed):")
    for (gain, lost, changed), name, _ in results[:8]:
        print(f"  {name:34} {gain:+.4f}  lost {lost:.1%}  changed {changed:.1%}")

    export(results)
    for kind in ("memory", "grouped-memory", "net", "gain-net"):
        (gain, _, _), name, head = next(r for r in results if r[1].startswith(kind))
        if kind.endswith("memory"):
            picks = [head.pick(x, a) for x, a in zip(te[0], te[1])]
        else:
            picks = net_picks(head[0], te[0], te[1], head[1])
        g, lost, changed = score(picks, te[1], te[2])
        print(f"test, best {kind} ({name}): {g:+.4f} per turn, lost {lost:.1%}, changed {changed:.1%}")


if __name__ == "__main__":
    main()
