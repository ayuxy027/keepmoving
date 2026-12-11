"""Score a seller against forge buyer families, per buyer, against the best possible score.

    python3 learn/domainbench.py [--head learn/head.json|none] [--n 40] [--seeds 501,502] [--workers 4] [prefix ...]
    SELLER_COUNTER=0 SELLER_VETO=0 python3 learn/domainbench.py --head none --label core      # the planner alone

Prints, per buyer: our score, the best possible, points lost, deal rate where a deal was possible, and how
negotiations ended. --head swaps the seller's head (none = core planner only). Results also go to
.cache/domainbench-<label>.json for paired comparisons (same buyers, same seeds, same order).
"""
import json
import sys
from collections import Counter
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit"), str(ROOT / "learn")]


def play(args):
    name, seed, n, head_path = args
    import random
    import head
    import seller
    import judge
    from bench import ceiling
    from evaluate import score_one
    from harness import load_policy, load_store, run_negotiation
    seller.HEAD = None if head_path == "none" else head.load(head_path)
    store, policy = load_store(), load_policy()
    cls, cases = judge.cases(name, seed, n)
    out = []
    for case in cases:
        buyer = cls(case, store, random.Random(case["seed"]))
        result = run_negotiation(seller.Seller(store, policy), buyer, store, policy, case["id"])
        s = score_one(result, case, store, policy)
        out.append({"buyer": name, "seed": seed, "id": case["id"], "score": s["score"], "best": ceiling(case, store, policy),
                    "feasible": s["feasible"], "ended": result["ended"], "rounds": result["rounds"],
                    "violations": len(s["violations"])})
    return out


def main():
    args, head_path, n, seeds, workers, label = sys.argv[1:], str(ROOT / "learn" / "head.json"), 40, [501, 502], 4, None
    while args and args[0].startswith("--"):
        flag, value, args = args[0], args[1], args[2:]
        if flag == "--head":
            head_path = value
        elif flag == "--n":
            n = int(value)
        elif flag == "--seeds":
            seeds = [int(x) for x in value.split(",")]
        elif flag == "--workers":
            workers = int(value)
        elif flag == "--label":
            label = value
    import judge
    names = [x for x in judge.families() if x.startswith(tuple(args or ["domain."])) and x != "chaos.BelowFloor"]
    jobs = [(name, seed, n, head_path) for name in names for seed in seeds]
    with get_context("spawn").Pool(workers) as pool:
        rows = [r for part in pool.map(play, jobs) for r in part]
    label = label or ("none" if head_path == "none" else Path(head_path).stem)
    (ROOT / ".cache").mkdir(exist_ok=True)
    (ROOT / ".cache" / f"domainbench-{label}.json").write_text(json.dumps(rows))
    print(f"{'buyer':28} {'score':>6} {'best':>6} {'lost':>6} {'deals':>6}  ended")
    for name in names:
        part = [r for r in rows if r["buyer"] == name]
        feas = [r for r in part if r["feasible"]]
        ends = Counter(r["ended"] for r in part)
        print(f"{name:28} {100 * sum(r['score'] for r in part) / len(part):6.2f} {100 * sum(r['best'] for r in part) / len(part):6.2f}"
              f" {100 * sum(r['best'] - r['score'] for r in part) / len(part):6.2f}"
              f" {sum(r['ended'] == 'deal' for r in feas) / max(1, len(feas)):6.0%}  {dict(ends)}")
    total = len(rows)
    print(f"{'ALL':28} {100 * sum(r['score'] for r in rows) / total:6.2f} {100 * sum(r['best'] for r in rows) / total:6.2f}"
          f" {100 * sum(r['best'] - r['score'] for r in rows) / total:6.2f}   negotiations {total},"
          f" violations {sum(r['violations'] for r in rows)}, deadlocks {sum(r['ended'] == 'deadlock' for r in rows)}")


if __name__ == "__main__":
    main()
