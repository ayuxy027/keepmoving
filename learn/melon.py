"""Train and test Melon v2: act on the measured gains of the nearest judged turns, only when the evidence is strong.

    uv run --with numpy python learn/melon.py [--db learn/cases.db,learn/cases-v3.db] [--export learn/head.json]

For each allowed move, Melon v2 takes the mean measured gain over the planner among the k nearest judged turns
where that move was allowed, and its standard error. It plays the move with the best lower bound
(mean - z * standard error) if that bound clears `margin`; otherwise the planner's move stands. Every judged turn
counts, including those with no clear label, because their gains are still measured.

Tuning is by buyer family: families are split into folds, and each fold is scored with only the other folds as
memory, so a setting is chosen for families it has never seen (Melon v1 was tuned on the same families it was
trained on). Feature weights are chosen by greedy backward elimination on the same objective. The test splits
(held-out families) are scored once, at the end.
"""
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
MOVES = 12
FOLDS = 3
KS, ZS, MARGINS = (10, 20, 40), (0.0, 0.5, 1.0, 1.5, 2.0, 3.0), (0.0, 0.02, 0.05)
CLIP = 5.0


def load(dbs):
    rows = []
    for db in dbs:
        rows += sqlite3.connect(db).execute("select buyer, split, features, allowed, gains, turn from cases").fetchall()
    X = np.array([json.loads(r[2]) for r in rows], dtype=np.float64)
    G = np.full((len(rows), MOVES), np.nan)
    for i, r in enumerate(rows):
        for a in json.loads(r[3]):
            G[i, a] = json.loads(r[4]).get(str(a), 0.0)
    G[:, 0] = 0.0
    return X, G, np.array([r[0] for r in rows]), np.array([r[1] for r in rows]), np.array([r[5] for r in rows])


class Scaler:
    def __init__(self, X):
        self.mean, self.std = X.mean(0), X.std(0) + 1e-9

    def __call__(self, X, w):
        return np.clip((X - self.mean) / self.std, -CLIP, CLIP) * np.sqrt(w)


def neighbours(Zm, Zq, k):
    """Indices and distances of the k nearest memory rows for every query row (chunked, exact)."""
    idx = np.empty((len(Zq), k), dtype=np.int64)
    dist = np.empty((len(Zq), k))
    mm = (Zm ** 2).sum(1)
    for s in range(0, len(Zq), 2000):
        q = Zq[s:s + 2000]
        d2 = np.maximum(0.0, (q ** 2).sum(1)[:, None] + mm[None, :] - 2 * q @ Zm.T)
        part = np.argpartition(d2, k - 1, axis=1)[:, :k]
        order = np.take_along_axis(d2, part, 1).argsort(1)
        idx[s:s + 2000] = np.take_along_axis(part, order, 1)
        dist[s:s + 2000] = np.sqrt(np.take_along_axis(d2, idx[s:s + 2000], 1))
    return idx, dist


def picks(nb, Gm, allowed_q, k, z, margin):
    """Melon v2's move for every query, from its k nearest memory rows."""
    g = Gm[nb[:, :k]]                               # queries x k x moves (nan where not allowed)
    n = np.sum(~np.isnan(g), 1)
    mean = np.nansum(g, 1) / np.maximum(n, 1)
    var = np.nansum((g - mean[:, None, :]) ** 2, 1) / np.maximum(n - 1, 1)
    lower = mean - z * np.sqrt(var / np.maximum(n, 1))
    lower[:, 0] = -np.inf
    lower[(n < 3) | ~allowed_q] = -np.inf
    best = lower.argmax(1)
    return np.where(lower[np.arange(len(best)), best] >= margin, best, 0)


def score(p, Gq):
    got = np.where(p > 0, Gq[np.arange(len(p)), p], 0.0)
    acted = p > 0
    return {"gain": float(got.mean()), "acts": float(acted.mean()),
            "precision": float((got[acted] > 0.01).mean()) if acted.any() else 0.0,
            "lost": float((got < -0.01).mean()),
            "recall": float(((got > 0.01) & (np.nanmax(Gq, 1) >= 0.05)).sum() / max(1, (np.nanmax(Gq, 1) >= 0.05).sum()))}


def folds(buyers):
    names = sorted(set(buyers))
    fold = {b: i % FOLDS for i, b in enumerate(sorted(names, key=lambda b: hash(b) % 9973))}
    return np.array([fold[b] for b in buyers])


def cv(X, G, allowed, fold, w):
    """Neighbour lists of every row from the other folds only, for the largest k."""
    out = {}
    for f in range(FOLDS):
        mem, qry = np.where(fold != f)[0], np.where(fold == f)[0]
        sc = Scaler(X[mem])
        nb, dist = neighbours(sc(X[mem], w), sc(X[qry], w), max(KS))
        out[f] = (mem, qry, nb, dist)
    return out


def evaluate(X, G, allowed, lists, k, z, margin):
    p = np.zeros(len(X), dtype=np.int64)
    for f, (mem, qry, nb, _) in lists.items():
        p[qry] = picks(mem[nb], G, allowed[qry], k, z, margin)
    return score(p, G)


MAXLOST, ROUNDS = 0.05, 3


def best_setting(X, G, allowed, lists):
    """Highest gain among settings whose share of losing picks stays at or under MAXLOST."""
    found = []
    for k in KS:
        for z in ZS:
            for m in MARGINS:
                found.append((evaluate(X, G, allowed, lists, k, z, m), k, z, m))
    safe = [r for r in found if r[0]["lost"] <= MAXLOST] or [min(found, key=lambda r: r[0]["lost"])]
    return max(safe, key=lambda r: r[0]["gain"])


def main():
    args = sys.argv[1:]
    dbs = (args[args.index("--db") + 1] if "--db" in args else "learn/cases.db,learn/cases-v3.db").split(",")
    export = args[args.index("--export") + 1] if "--export" in args else None
    global MAXLOST
    MAXLOST = float(args[args.index("--maxlost") + 1]) if "--maxlost" in args else MAXLOST
    X, G, buyer, split, turn = load([ROOT / d for d in dbs])
    allowed = ~np.isnan(G)
    train = split != "test"
    print(f"{len(X)} judged turns: train+validation {train.sum()} from {len(set(buyer[train]))} families, "
          f"test {(~train).sum()} from {len(set(buyer[~train]))} held-out families")
    Xt, Gt, At, fold = X[train], G[train], allowed[train], folds(buyer[train])
    w = np.ones(X.shape[1])
    lists = cv(Xt, Gt, At, fold, w)
    best = best_setting(Xt, Gt, At, lists)
    print(f"all features: gain {best[0]['gain']:+.4f} acts {best[0]['acts']:.3f} precision {best[0]['precision']:.3f}"
          f" lost {best[0]['lost']:.3f} recall {best[0]['recall']:.3f}  k {best[1]} z {best[2]} margin {best[3]}")
    improved, rounds = True, 0
    while improved and rounds < ROUNDS:
        rounds += 1
        improved = False
        trial = []
        for j in np.where(w > 0)[0]:
            w2 = w.copy()
            w2[j] = 0.0
            trial.append((best_setting(Xt, Gt, At, cv(Xt, Gt, At, fold, w2)), j, w2))
        top = max(trial, key=lambda r: r[0][0]["gain"])
        if top[0][0]["gain"] > best[0]["gain"] + 1e-4:
            best, w, improved = top[0], top[2], True
            print(f"drop feature {top[1]:2}: gain {best[0]['gain']:+.4f} acts {best[0]['acts']:.3f} precision "
                  f"{best[0]['precision']:.3f} lost {best[0]['lost']:.3f} recall {best[0]['recall']:.3f}"
                  f"  k {best[1]} z {best[2]} margin {best[3]}", flush=True)
    _, k, z, margin = best
    print(f"\nchosen: k {k}, z {z}, margin {margin}, features kept {int((w > 0).sum())}: {np.where(w > 0)[0].tolist()}")
    # held-out families, scored once: memory = every train and validation row
    sc = Scaler(Xt)
    test = np.where(~train)[0]
    nb, dist = neighbours(sc(Xt, w), sc(X[test], w), k)
    p = picks(nb, Gt, allowed[test], k, z, margin)
    for name, mask in (("all held-out", np.ones(len(test), bool)),
                       ("held-out domain archetypes", np.char.startswith(buyer[test].astype(str), "domain.")),
                       ("old held-out families", ~np.char.startswith(buyer[test].astype(str), "domain."))):
        if mask.any():
            s = score(p[mask], G[test][mask])
            o = np.nanmax(np.where(allowed[test][mask], G[test][mask], np.nan), 1)
            print(f"test, {name:26} n {mask.sum():5}  gain {s['gain']:+.4f}  acts {s['acts']:.3f}  precision {s['precision']:.3f}"
                  f"  lost {s['lost']:.3f}  recall {s['recall']:.3f}  (best possible {np.mean(np.maximum(o, 0)):+.4f})")
    if export:
        Path(ROOT / export).write_text(json.dumps({"kind": "melon", "dbs": dbs, "k": int(k), "z": float(z), "margin": float(margin),
                                                   "weights": [float(x) for x in w]}))
        print(f"wrote {export}")


if __name__ == "__main__":
    main()
