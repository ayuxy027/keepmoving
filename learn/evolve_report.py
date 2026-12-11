"""Summarise the evolutionary red team: what the attacks that beat us look like, and whether an LLM buyer would do that.

    uv run --python 3.11 --with modal modal volume get --force beluga-evolve / .cache/evolve
    python3 learn/evolve_report.py

"Plausible" means inside the ranges measured on the GLM and Qwen buyers (docs/melon-v2/habits.txt), with margin:
opens at 55-98% of its limit, rarely bids lower or repeats, little noise, accepts early enough, not movement-gated.
"""
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
import sys
DIR = ROOT / ".cache" / "evolve" / (sys.argv[1] if len(sys.argv) > 1 else "")


def plausible(c):
    return (0.55 <= c["open"] <= 0.98 and c["fall"] <= 0.1 and c["repeat"] <= 0.35 and c["noise"] <= 0.02
            and c["gate"] <= 0.015 and c["wait"] <= 4 and c["shed"] <= 0.1 and c["junk"] <= 0.1)


def describe(rows, label):
    if not rows:
        print(f"{label}: none")
        return
    keys = rows[0]["config"].keys()
    print(f"{label}: n {len(rows)}")
    print("   " + "  ".join(f"{k} {st.median(r['config'][k] for r in rows):.2f}" for k in keys))


def main():
    gens = sorted(DIR.glob("gen*.json"), key=lambda p: int(p.stem[3:]))
    pool = [r for p in gens for r in json.loads(p.read_text())]
    print(f"{len(pool)} buyers over {len(gens)} generations")
    for p in gens:
        rows = json.loads(p.read_text())
        print(f"  {p.stem}: candidate lost mean {st.mean(r['lost'] for r in rows):6.2f}  core lost mean {st.mean(r['core'] for r in rows):6.2f}"
              f"  candidate worse than core in {sum(r['lost'] > r['core'] + 0.5 for r in rows) / len(rows):.1%}")
    conf = json.loads((DIR / "confirmed.json").read_text())
    seen, uniq = set(), []
    for r in conf:
        key = json.dumps(r["config"], sort_keys=True)
        if key not in seen:
            seen.add(key)
            uniq.append(r)
    for r in uniq:
        r["reg"] = r["fresh_lost"] - r["fresh_core"]
    print(f"\nconfirmed on 30 fresh scenarios: {len(uniq)} distinct attacks")
    for name, rows in (("all", uniq), ("LLM-plausible", [r for r in uniq if plausible(r["config"])])):
        if not rows:
            continue
        print(f"  {name:14} n {len(rows):4}  candidate lost {st.mean(r['fresh_lost'] for r in rows):6.2f}  core lost "
              f"{st.mean(r['fresh_core'] for r in rows):6.2f}  candidate minus core {st.mean(r['reg'] for r in rows):+.2f}  "
              f"worse in {sum(r['reg'] > 0.5 for r in rows) / len(rows):.0%}, better in {sum(r['reg'] < -0.5 for r in rows) / len(rows):.0%}")
    hard = sorted(uniq, key=lambda r: -r["fresh_lost"])[:100]
    worse = sorted(uniq, key=lambda r: -r["reg"])[:100]
    print()
    describe(pool, "median settings, every buyer searched")
    describe(hard, "median settings, 100 confirmed hardest for the candidate")
    describe(worse, "median settings, 100 confirmed where the candidate is most worse than core")
    print("\nworst 8 confirmed (candidate lost, core lost):")
    for r in hard[:8]:
        print(f"  {r['fresh_lost']:6.2f} {r['fresh_core']:6.2f} plausible={plausible(r['config'])} " +
              " ".join(f"{k}={v}" for k, v in r["config"].items()))
    print("\nworst 8 where the candidate is worse than core:")
    for r in worse[:8]:
        print(f"  {r['reg']:+6.2f} plausible={plausible(r['config'])} " + " ".join(f"{k}={v}" for k, v in r["config"].items()))


if __name__ == "__main__":
    main()
