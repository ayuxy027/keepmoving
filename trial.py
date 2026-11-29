import json
import sys
import time

from bench import SELLERS, ceiling, evaluate
from buyers import make_scenarios
from harness import load_class, load_policy, load_store
from llm import CACHE, MODELS, spend
from shopper import buyers

WORKERS = 6
MOST_FAILED = 0.05


def main():
    if len(sys.argv) != 4 or sys.argv[1] not in MODELS:
        sys.exit(f"usage: python3 trial.py [{'|'.join(MODELS)}] negotiations seed")
    model, n, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    store, policy, before, people = load_store(), load_policy(), spend(0), buyers(model)
    cases = make_scenarios(store, policy, n, seed, people)
    print(f"{model}, {n} negotiations per seller, seed {seed}, ceiling "
          f"{100 * sum(ceiling(c, store, policy) for c in cases) / n:.2f}")
    played = {}
    for name, path in SELLERS.items():
        start = time.monotonic()
        rows, logs, _ = evaluate.run(load_class(str(path), "Seller"), cases, people, store, policy, min(WORKERS, n))
        played[name] = [dict(r, reservation=c["reservation"], transcript=t["transcript"])
                        for r, c, t in zip(rows, cases, logs)]
        print(f"{name} finished in {time.monotonic() - start:.0f} s, total spent ${spend(0):.4f}", flush=True)
    failed = set().union(*(c.failed for c in people.values()))
    print(f"dropped for both sellers: {len(failed)} of {n}")
    if len(failed) > MOST_FAILED * n:
        sys.exit(f"Trial failed: over {MOST_FAILED:.0%} of negotiations had bad buyer replies. See .cache/calls.jsonl.")
    print("seller    score  deals  policy  truth  deadlocks  buyer left  seller left")
    for name, rows in played.items():
        rows = [r for r in rows if r["id"] not in failed]
        s = evaluate.summarise(rows)
        print(f"{name:8} {s['score']:6.2f} {s['deals']:6} {s['policy']:7} {s['truth']:6} {s['deadlocks']:10}"
              f" {s['buyer_walked']:11} {s['seller_walked']:12}")
        print("         " + "  ".join(f"{style} {100 * sum(v) / len(v):.1f}" for style in people
                                      if (v := [r["score"] for r in rows if r["buyer"] == style])))
        (CACHE / f"{model}-{n}-{seed}-{name}.json").write_text(json.dumps(rows))
    print(f"limit fixes {sum(c.fixes for c in people.values())}, cost ${spend(0) - before:.4f}, total ${spend(0):.4f}")


if __name__ == "__main__":
    main()
