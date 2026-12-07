import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit")]
import evaluate
from bench import ceiling
from buyers import make_scenarios
from harness import load_class, load_policy, load_store
from forge import load

SELLERS = {"ours": ROOT / "seller.py", "example": ROOT / "kit" / "example_seller.py"}


def play(job):
    name, seed, n = job
    store, policy, cls = load_store(), load_policy(), load()[name]
    cases = make_scenarios(store, policy, n, seed, {name: cls})
    out = {"ceiling": sum(ceiling(c, store, policy) for c in cases) / n}
    for label, path in SELLERS.items():
        rows = evaluate.run(load_class(str(path), "Seller"), cases, {name: cls}, store, policy)[0]
        s = evaluate.summarise(rows)
        out[label] = (s["score"], s["policy"] + s["truth"], s["deadlocks"])
    return name, out


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    names = [n for n in load() if n.startswith(only)]
    with ProcessPoolExecutor() as pool:
        results = list(pool.map(play, [(n, 11, 150) for n in names]))
    print(f"{'buyer':34} {'ours':>6} {'example':>8} {'gap':>6} {'best':>6}  violations  deadlocks")
    for name, r in sorted(results, key=lambda x: x[1]["ours"][0] - x[1]["example"][0]):
        o, e = r["ours"], r["example"]
        print(f"{name:34} {o[0]:6.1f} {e[0]:8.1f} {o[0] - e[0]:+6.1f} {100 * r['ceiling']:6.1f}  {o[1]:10} {o[2]:10}")


if __name__ == "__main__":
    main()
