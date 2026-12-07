import random
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "kit")]
from buyers import make_scenarios
from harness import load_policy, load_store, run_negotiation
from forge import load
from seller import Seller


def main():
    store, policy, people, bad = load_store(), load_policy(), load(), 0
    only = tuple(f"{a}." for a in sys.argv[1:])
    for name, cls in people.items():
        if only and not name.startswith(only):
            continue
        cases = make_scenarios(store, policy, 60, 7, {name: cls})
        for case in cases:
            buyer = cls(case, store, random.Random(case["seed"]))
            try:
                result = run_negotiation(Seller(store, policy), buyer, store, policy)
            except Exception as e:
                print(f"{name}: crashed: {type(e).__name__}: {e}")
                bad += 1
                break
            for m in result["transcript"]:
                if m["from"] == "buyer" and m.get("items"):
                    wanted = {x["sku"] for x in case["items"]}
                    mine = [i for i in m["items"] if isinstance(i, dict) and i.get("sku") in wanted
                            and type(i.get("qty")) is int and isinstance(i.get("unit_price"), (int, float))]
                    paid = sum(i["qty"] * i["unit_price"] for i in mine)
                    listed = sum(i["qty"] * store[i["sku"]]["price"] for i in mine)
                    if listed and paid > case["reservation"] * listed + len(mine):
                        print(f"{name}: bid over its limit"); bad += 1; break
        print(f"{name}: ok")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
