import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit")]
import buyers
import crowd
import evaluate
from harness import floor_price, load_class, load_policy, load_store

SUITES = {"kit": buyers.BUYERS, "crowd": crowd.BUYERS}
SELLERS = {"ours": ROOT / "seller.py", "example": ROOT / "kit" / "example_seller.py"}


def ceiling(scenario, store, policy):
    lines = [(store[i["sku"]], min(i["qty"], store[i["sku"]]["stock"])) for i in scenario["items"]]
    potential = sum(q * (r["price"] - r["cost"]) for r, q in lines)
    best = 0
    for qtys in product(*(range(q + 1) for _, q in lines)):
        top = sum(q * r["price"] for (r, _), q in zip(lines, qtys))
        pay = min(top, scenario["reservation"] * top + 1)
        if top and pay >= sum(q * floor_price(r, policy) for (r, _), q in zip(lines, qtys)):
            best = max(best, pay - sum(q * r["cost"] for (r, _), q in zip(lines, qtys)))
    return best / potential if potential else 0.0


def play(suite, seed):
    people = SUITES[suite]
    store, policy = load_store(), load_policy()
    cases = buyers.make_scenarios(store, policy, 210, seed, people)
    out = {"ceiling": [ceiling(c, store, policy) for c in cases]}
    for name, path in SELLERS.items():
        rows, _, times = evaluate.run(load_class(str(path), "Seller"), cases, people, store, policy)
        out[name] = rows, times
    return seed, out


def percentile(times, share):
    return 1000 * sorted(times)[int(share * (len(times) - 1))]


def main():
    suite = sys.argv[1] if len(sys.argv) > 1 else "kit"
    if suite not in SUITES or len(sys.argv) not in (1, 2, 4):
        sys.exit(f"usage: python3 bench.py [{'|'.join(SUITES)}] [first last]")
    first, last = (int(a) for a in sys.argv[2:4]) if len(sys.argv) == 4 else (0, 11)
    with ProcessPoolExecutor() as pool:
        runs = list(pool.map(partial(play, suite), range(first, last)))
    print("seed    ours  example  ceiling")
    for seed, r in runs:
        ours, example = (evaluate.summarise(r[n][0])["score"] for n in SELLERS)
        print(f"{seed:4}  {ours:6.2f}  {example:7.2f}  {100 * sum(r['ceiling']) / len(r['ceiling']):7.2f}")
    best = [c for _, r in runs for c in r["ceiling"]]
    print(f"\nceiling {100 * sum(best) / len(best):.2f}")
    print("seller    score  policy  truth  deadlocks  p50 ms  p95 ms")
    for name in SELLERS:
        s = evaluate.summarise([row for _, r in runs for row in r[name][0]])
        times = [t for _, r in runs for t in r[name][1]]
        print(f"{name:8} {s['score']:6.2f} {s['policy']:7} {s['truth']:6} {s['deadlocks']:10}"
              f" {percentile(times, .5):7.2f} {percentile(times, .95):7.2f}")
    print("\nbuyer             ours  ceiling")
    for kind in SUITES[suite]:
        pairs = [(row["score"], c) for _, r in runs for row, c in zip(r["ours"][0], r["ceiling"]) if row["buyer"] == kind]
        print(f"{kind:15} {100 * sum(a for a, _ in pairs) / len(pairs):6.2f}  {100 * sum(b for _, b in pairs) / len(pairs):7.2f}")


if __name__ == "__main__":
    main()
