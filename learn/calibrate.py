"""Calibrate the belief's constants on real LLM buyers, whose true limits are known from the saved trials.

    python3 learn/calibrate.py <transcripts dir> [--grid] [--workers 32]

Every saved negotiation is replayed into a fresh Belief exactly as the seller builds it (each buyer bid is heard,
and each counter after one of our offers records a refusal of that offer). After every buyer message the belief's
guesses are scored against the buyer's true limit (a share of list price):
  log score   log of the probability within 0.02 of the true limit (higher is better)
  bias        posterior mean limit minus the true limit
  below       probability that the limit is below the truth (0.5 is calibrated; above 0.5 reads buyers as poorer)
With --grid, every combination of the constants in GRID is scored and the best by log score is printed.
Only seed-7 and hostile (seed 501) runs are used, so the referee seeds 77-79 stay out of sample.
"""
import glob
import itertools
import json
import math
import sys
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit")]
GRID = {"NOISE": (0.003, 0.01, 0.02, 0.04), "FIT": (0.35, 0.6, 0.9), "SPREAD": (0.06, 0.12, 0.2), "LOOSE": (0.25, 0.5),
        "DECAY": (0.5, 0.75, 1.0)}


def negotiations(folder):
    seen, out = set(), []
    for path in sorted(glob.glob(str(Path(folder) / "*-*-*-*.json"))):
        name = Path(path).name
        parts = name[:-5].split("-")
        if len(name) > 60 or parts[2] not in ("7", "501") or parts[3] == "example":
            continue
        rows = json.load(open(path))
        if not any(r["ended"] == "deal" for r in rows):  # broken runs: the seller never offered
            continue
        for r in rows:
            key = json.dumps([m for m in r["transcript"] if m["from"] == "buyer"])[:3000]
            if key not in seen:
                seen.add(key)
                out.append(r)
    return out


def score(args):
    constants, rows = args
    import belief
    from harness import load_policy, load_store
    from shop import Shop
    for k, v in constants.items():
        setattr(belief, k, v)
    shop = Shop(load_store(), load_policy())
    logs, bias, below, n = 0.0, 0.0, 0.0, 0
    for r in rows:
        t = r["transcript"]
        basket = shop.basket(t[0].get("items"))
        if not basket:
            continue
        b, offer, truth = belief.Belief(shop.share(basket), 10), None, r["reservation"]
        for m in t:
            if m["from"] == "seller":
                offer = (sum(i["qty"] * i["unit_price"] for i in m["items"]) / shop.listed(shop.basket(m["items"]))
                         if m["type"] == "offer" and shop.basket(m["items"]) else None)
                continue
            if m["type"] not in ("request", "counter"):
                continue
            if offer is not None:
                b.refuse(m["round"] - 1, offer)
            bid = shop.bid(m.get("items"), basket)
            if bid:
                b.hear(m["round"] - 1, bid)
            try:
                guesses = b.guesses()
            except ValueError:
                continue
            near = sum(g.weight for g in guesses if abs(g.limit - truth) <= 0.02)
            logs += math.log(max(near, 1e-4))
            bias += sum(g.weight * g.limit for g in guesses) - truth
            below += sum(g.weight for g in guesses if g.limit < truth)
            n += 1
    return constants, {"log": logs / n, "bias": bias / n, "below": below / n, "n": n}


def main():
    folder = sys.argv[1]
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    rows = negotiations(folder)
    import belief
    current = {k: getattr(belief, k) for k in GRID}
    print(f"{len(rows)} distinct LLM negotiations (seed 7 and hostile runs)")
    configs = [dict(zip(GRID, v)) for v in itertools.product(*GRID.values())] if "--grid" in sys.argv else [current]
    if current not in configs:
        configs.insert(0, current)
    with get_context("spawn").Pool(workers) as pool:
        results = pool.map(score, [(c, rows) for c in configs])
    results.sort(key=lambda r: -r[1]["log"])
    by_style = "--styles" in sys.argv
    for c, s in [r for r in results if r[0] == current] + results[:8]:
        tag = "current" if c == current else "       "
        print(f"{tag} log {s['log']:+.3f}  bias {s['bias']:+.4f}  below {s['below']:.3f}  (n {s['n']})  " +
              " ".join(f"{k}={v}" for k, v in c.items()))


if __name__ == "__main__":
    main()
