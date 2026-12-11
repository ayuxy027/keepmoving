"""Red team: search buyer settings that make our seller lose the most, and save the worst as new archetypes.

    python3 learn/redteam.py [configs] [negotiations] [keep] [--head none|path]

Draws `configs` buyers from the widest ranges (domain.RandomEverything), plays each on the same `negotiations`
scenarios, and ranks them by points lost per negotiation against the best possible score. Only buyers that can
still be sold to are kept (they accept any offer up to their limit), so a loss is ours, not unreachable.
The worst `keep` are written to forge/redteam.json; forge/redteam.py turns each into an archetype whose settings
vary by 15% around the found ones, so they are judged as families, not single fixed buyers.
"""
import json
import random
import sys
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit"), str(ROOT / "learn")]
SEED = 611


def config(k):
    from forge.domain import BASE, RandomEverything
    spec, draw = dict(BASE, **RandomEverything.SPEC), random.Random(f"red/{k}")
    out = {key: (draw.randint(*v) if isinstance(v[0], int) and isinstance(v[1], int) else round(draw.uniform(*v), 4))
           for key, v in spec.items()}
    out["wait"] = min(out["wait"], out["deadline"] - 1)  # sellable before it walks
    out["take"] = 1.0  # sellable up to its limit, so every lost point was reachable
    return out


def run(args):
    k, n, head_path = args
    import head
    import seller
    from bench import ceiling
    from buyers import make_scenarios
    from evaluate import score_one
    from forge.domain import Domain
    from harness import load_policy, load_store, run_negotiation
    seller.HEAD = None if head_path == "none" else head.load(head_path)
    store, policy = load_store(), load_policy()
    cfg = config(k)

    class Fixed(Domain):
        def setup(self):
            self.p, self.said = dict(cfg), "counter"

    lost = 0.0
    for case in make_scenarios(store, policy, n, SEED, {"red": Fixed}):
        result = run_negotiation(seller.Seller(store, policy), Fixed(case, store, random.Random(case["seed"])), store, policy)
        lost += ceiling(case, store, policy) - score_one(result, case, store, policy)["score"]
    return k, 100 * lost / n, cfg


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    head_path = sys.argv[sys.argv.index("--head") + 1] if "--head" in sys.argv else "none"
    args = [a for a in args if a != head_path]
    configs, n, keep = (int(a) for a in (args + ["400", "8", "24"][len(args):]))
    with get_context("spawn").Pool(4) as pool:
        found = sorted(pool.map(run, [(k, n, head_path) for k in range(configs)]), key=lambda r: -r[1])
    lost = [r[1] for r in found]
    print(f"{configs} buyers x {n} negotiations: points lost mean {sum(lost) / len(lost):.2f}, "
          f"median {lost[len(lost) // 2]:.2f}, worst {lost[0]:.2f}")
    worst = found[:keep]
    for k, loss, cfg in worst:
        print(f"  red{k:04d} lost {loss:6.2f}  " + " ".join(f"{a}={b}" for a, b in cfg.items()))
    (ROOT / "forge" / "redteam.json").write_text(json.dumps([{"name": f"Red{k:04d}", "lost": round(loss, 2), "config": cfg}
                                                             for k, loss, cfg in worst], indent=1))


if __name__ == "__main__":
    main()
