"""Measure how the language-model buyers behave, from the saved trial transcripts in .cache/.

    python3 learn/habits.py

Every number is per buyer style and model, from the buyer's side: its bids as a share of list price,
relative to its secret limit. These set the parameter ranges of the domain buyers in forge/domain.py.
"""
import glob
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "kit"))
from harness import load_store

STORE = load_store()


def share(items):
    rows = [i for i in items or [] if isinstance(i, dict) and i.get("sku") in STORE and isinstance(i.get("unit_price"), (int, float))
            and isinstance(i.get("qty"), int) and i["qty"] > 0]
    listed = sum(STORE[i["sku"]]["price"] * i["qty"] for i in rows)
    return sum(i["unit_price"] * i["qty"] for i in rows) / listed if listed else None


def q(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, int(p * len(values)))] if values else float("nan")


def main():
    seen, stats = set(), defaultdict(lambda: defaultdict(list))
    for path in sorted(glob.glob(str(ROOT / ".cache" / "*-*-*-*.json"))):
        name = Path(path).name
        if len(name) > 60 or name.split("-")[-1] == "example.json":
            continue
        model, rows = name.split("-")[0], json.load(open(path))
        if not any(r["ended"] == "deal" for r in rows):  # broken runs (seller never offered), e.g. glm-150-7-grouped
            continue
        for r in rows:
            t = r["transcript"]
            key = (model, json.dumps([m for m in t if m["from"] == "buyer"])[:2000])
            if key in seen:  # identical buyer side in several seller variants: count once
                continue
            seen.add(key)
            s, lim = stats[(model, r["buyer"])], r["reservation"]
            bids = [(m["round"], share(m.get("items"))) for m in t if m["from"] == "buyer" and m["type"] in ("request", "counter")]
            asks = [(m["round"], share(m.get("items"))) for m in t if m["from"] == "seller" and m["type"] == "offer"]
            bids = [(k, b) for k, b in bids if b]
            s["n"].append(1)
            s["rounds"].append(r["rounds"])
            s["ended_" + r["ended"]].append(1)
            if bids:
                s["open/limit"].append(bids[0][1] / lim)
                s["max bid/limit"].append(max(b for _, b in bids) / lim)
                s["bids per round"].append(len(bids) / max(1, r["rounds"]))
                steps = [b2 - b1 for (_, b1), (_, b2) in zip(bids, bids[1:])]
                if steps:
                    s["share of falling bids"].append(sum(x < -0.002 for x in steps) / len(steps))
                    s["share of repeated bids"].append(sum(abs(x) <= 0.002 for x in steps) / len(steps))
                    gap = [(b2 - b1) / max(1e-6, lim - b1) for (_, b1), (_, b2) in zip(bids, bids[1:]) if lim - b1 > 0.01]
                    s["gap closed per reply"] += gap
            if r["ended"] == "deal" and r.get("deal"):
                s["deal share/limit"].append(share(r["deal"]) / lim)
            textonly = [m for m in t if m["from"] == "buyer" and m["type"] == "counter" and not share(m.get("items"))]
            s["text-only counters per negotiation"].append(len(textonly))
            for (k1, a1), (k2, a2) in zip(asks, asks[1:]):
                reply = next((m for m in t if m["from"] == "buyer" and m.get("round") == k2 + 1), None)
                if reply:
                    moved = (a1 - a2) >= 0.01
                    s[f"leaves after a refusal ({'moved' if moved else 'stalled'})"].append(reply["type"] == "walk_away")
    out = []
    for (model, style), s in sorted(stats.items()):
        out.append(f"\n== {model} {style}: {len(s['n'])} distinct negotiations")
        n = len(s["n"])
        out.append("  ended: " + ", ".join(f"{k[6:]} {len(v) / n:.0%}" for k, v in sorted(s.items()) if k.startswith("ended_")))
        for k, v in sorted(s.items()):
            if k == "n" or k.startswith("ended_") or not v:
                continue
            v = [float(x) for x in v]
            out.append(f"  {k:38} mean {st.mean(v):.3f}  p10 {q(v, .1):.3f}  p50 {q(v, .5):.3f}  p90 {q(v, .9):.3f}  (n {len(v)})")
    print("\n".join(out))


if __name__ == "__main__":
    main()
