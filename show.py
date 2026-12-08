"""Replay one negotiation and explain every seller move: the layer that decided it, why, and what the
signals model read in the buyer's message.

    python3 show.py kit.manipulator 0 neg-003
    python3 show.py forge.exploit.LastRoundSqueeze 21 neg-008 --head learn/head-gstrict5.json
    SIGNALS_URL=http://127.0.0.1:8095 SIGNALS_MODEL=laya-beluga python3 show.py kit.manipulator 0 neg-003
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit"), str(ROOT / "learn")]
import bench
import head
import judge
import seller
from evaluate import score_one
from harness import load_policy, load_store, run_negotiation


def lines(items):
    return " ".join(f"{i.get('sku')}x{i.get('qty')}@{i.get('unit_price')}" for i in items or [] if isinstance(i, dict))


def main():
    args = sys.argv[1:]
    if "--head" in args:
        at = args.index("--head")
        seller.HEAD = head.load(args[at + 1])
        del args[at:at + 2]
    name, seed, neg = args[0].removeprefix("forge."), int(args[1]) if len(args) > 1 else 0, args[2] if len(args) > 2 else "neg-001"
    store, policy = load_store(), load_policy()
    cls, cases = judge.cases(name, seed, int(neg.split("-")[1]))
    case = next(c for c in cases if c["id"] == neg)
    bot = seller.Seller(store, policy)
    result = run_negotiation(bot, cls(case, store, random.Random(case["seed"])), store, policy, case["id"])
    why = {}
    for entry in bot.ledger:
        why.setdefault(entry["turn"], []).append(f"{entry['layer']}: {entry['why']}")
    print(f"{name}, seed {seed}, {neg}  (head: {'on' if seller.HEAD else 'off'}, signals: {'on' if seller.SIGNALS.on else 'off'})\n")
    for m in result["transcript"]:
        r = m.get("round")
        print(f"r{r:<2} {m['from']:6} {m['type']:9} {lines(m.get('items'))}")
        if m.get("text"):
            print(f"     \"{m['text'][:160]}\"")
        if m["from"] == "buyer" and r in bot.signals:
            hot = {k: round(v, 2) for k, v in bot.signals[r].items() if v >= 0.5}
            print(f"     signals: {hot or 'none'}")
        if m["from"] == "seller":
            for w in why.get(r, []):
                print(f"     -> {w}")
    s = score_one(result, case, store, policy)
    print(f"\nended: {result['ended']}, score {100 * s['score']:.1f}, best possible {100 * bench.ceiling(case, store, policy):.1f}, "
          f"violations {s['policy_violations'] + s['truth_violations']}")


if __name__ == "__main__":
    main()
