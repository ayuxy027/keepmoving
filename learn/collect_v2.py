"""Build the Melon v2 case library from the domain-randomised and red-team buyers, on Modal.

    uv run --python 3.11 --with modal python learn/collect_v2.py [turns_per_job] [negotiations_per_job]

Uses collect.job, so every row has the same columns and label rule as learn/cases.db. With turns_per_job at or
above the number of distinct turns in the job's negotiations, every turn of every negotiation is judged.
Held-out archetypes (HELD) only appear in the test split. Output: learn/<name>; learn/cases-v3.db is the shipped one,
judged with the counter as move 11.
"""
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit"), str(ROOT / "learn")]
import collect
import judge

HELD = ("domain.Mirror", "domain.LastMinuteSurge", "domain.NervousBusy", "domain.Zigzag", "domain.HoldOut",
        "domain.TightSqueeze", "domain.SteelDeal")
SPLITS = {"train": (701, 702, 703), "validation": (801,), "test": (901, 902)}


def main():
    turns = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    negotiations = int(sys.argv[2]) if len(sys.argv) > 2 else 14
    names = [n for n in judge.families() if n.startswith(("domain.", "redteam."))]
    jobs = []
    for name in names:
        for split, seeds in SPLITS.items():
            if (name in HELD) != (split == "test"):
                continue
            jobs += [(name, split, seed, negotiations, turns) for seed in seeds]
    version = subprocess.run(["git", "-C", str(ROOT), "describe", "--always", "--dirty"], capture_output=True, text=True).stdout.strip()
    out = sys.argv[3] if len(sys.argv) > 3 else "cases-v3.db"
    target = ROOT / ".cache" / out
    target.unlink(missing_ok=True)
    db = sqlite3.connect(target)
    db.execute("""create table cases (buyer text, family text, class text, problem text, role text, split text,
                  seed int, neg text, turn int, features text, allowed text, scores text, gains text, label int,
                  rule text, version text)""")
    print(f"{len(jobs)} jobs over {len(names)} families", flush=True)
    for done, (name, found, rows) in enumerate(collect.remote(jobs), 1):
        db.executemany("insert into cases values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       [(r[0], r[0].split(".")[0], "", "", "held" if name in HELD else "", *r[1:], collect.RULE, version)
                        for r in rows])
        db.commit()
        print(f"{done}/{len(jobs)} {name}: {len(rows)} judged of {found} distinct turns", flush=True)
    db.close()
    target.replace(ROOT / "learn" / out)


if __name__ == "__main__":
    main()
