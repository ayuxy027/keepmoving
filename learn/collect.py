"""Build the case library: play, deduplicate, sample, judge, store.

    python3 learn/collect.py            # full build into learn/cases.db
    python3 learn/collect.py 2 lowbids  # quick build: 2 turns per job, only buyers starting with lowbids
    uv run --python 3.11 --with modal python learn/collect.py --modal    # same build, jobs run in parallel on Modal (MODAL_PROFILE picks the account)
    ... collect.py 30 rising,accepts --modal --seeds 104,105,106 --add   # more train turns, added to learn/cases.db

Every row is one judged turn with its replay address, features, every move's scores and the label.
"""
import json
import random
import sqlite3
import subprocess
import sys
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit"), str(ROOT / "learn")]
import judge
from harness import load_policy, load_store

DB = ROOT / "learn" / "cases.db"
RULE = f"gain{judge.GAIN} wins{judge.WINS}/{judge.REPLAYS} clear{judge.CLEAR}"
CLASSES = {"lowbids": "A", "rising": "B", "accepts": "C", "early": "D", "junk": "E"}
TEST = ("timing", "chaos", "exploit", "search")
SPLITS = {"train": (101, 102, 103), "validation": (201,), "test": (301,)}
TURNS = {"train": 60, "validation": 15, "test": 25}
NEGOTIATIONS = 12
GRID = 0.02


def origin(name):
    """(class, problem, role) from a problem-class buyer's docstring, e.g. 'Trigger for 05: ...'."""
    family = name.split(".")[0]
    doc = (judge.find(name).__doc__ or "").strip().lower()
    role, _, rest = doc.partition(" for ")
    problem = rest[:2] if rest[:2].isdigit() else ""
    return CLASSES.get(family, ""), problem, role if role in ("trigger", "lookalike") else ""


def job(args):
    import seller
    seller.COUNTER_ON = seller.VETO = False  # labels are measured against the planner alone, as in cases.db and cases-v3.db
    name, split, seed, n, budget = args
    store, policy = load_store(), load_policy()
    cls, cases = judge.cases(name, seed, n)
    pool, seen = [], set()
    for case in cases:
        _, states, _ = judge.play(case, cls, store, policy)
        for turn, state, allowed in states:
            key = tuple(round(x / GRID) for x in state)
            if key not in seen:
                seen.add(key)
                pool.append((case, turn, state, allowed))
    rows = []
    for case, turn, state, allowed in random.Random(f"{name}{seed}").sample(pool, min(budget, len(pool))):
        _, judged = judge.judge(case, cls, store, policy, {turn})
        for t, state, allowed, label, gains, scores in judged:
            rows.append((name, split, seed, case["id"], t, json.dumps([round(x, 6) for x in state]), json.dumps(allowed),
                         json.dumps({a: [round(x, 6) for x in v] for a, v in scores.items()}),
                         json.dumps({a: round(g, 6) for a, g in gains.items()}), -1 if label is None else label))
    return name, len(pool), rows


def remote(jobs):
    import modal
    app = modal.App("beluga-collect")
    image = modal.Image.debian_slim(python_version="3.11").add_local_dir(
        ROOT, "/root/agentx", ignore=["**/.git", "**/__pycache__", "learn/cases.*", "learn/cases-v*.db", ".env", ".cache",
                                      "learn/functionBeluga", "learn/head*.json"])  # no head: rollouts are planner-only

    @app.function(image=image, cpu=1.0, memory=1024, timeout=3600, serialized=True)
    def run(args):
        import sys
        sys.path[:0] = ["/root/agentx", "/root/agentx/kit", "/root/agentx/learn"]
        import collect
        return collect.job(args)

    with modal.enable_output(), app.run():
        yield from run.map(jobs, order_outputs=False)


def main():
    use_modal, add = "--modal" in sys.argv, "--add" in sys.argv
    if "--seeds" in sys.argv:
        at = sys.argv.index("--seeds")
        SPLITS["train"] = tuple(int(x) for x in sys.argv[at + 1].split(","))
        del sys.argv[at:at + 2]
    sys.argv = [a for a in sys.argv if a not in ("--modal", "--add")]
    quick = int(sys.argv[1]) if len(sys.argv) > 1 else None
    version = subprocess.run(["git", "-C", str(ROOT), "describe", "--always", "--dirty"], capture_output=True, text=True).stdout.strip()
    only = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ("",)
    names = [n for n in judge.families() if n != "chaos.BelowFloor" and n.startswith(only)]
    jobs = []
    for name in names:
        held = name.startswith(TEST)
        for split, seeds in SPLITS.items():
            if held != (split == "test"):
                continue
            per = quick or max(1, round(TURNS[split] / len(seeds)))
            jobs += [(name, split, seed, NEGOTIATIONS, per) for seed in seeds]
    jobs.sort(key=lambda j: j[0].startswith("search"), reverse=True)
    target = DB.with_suffix(".tmp")
    target.unlink(missing_ok=True)
    db = sqlite3.connect(target)
    db.execute("""create table cases (buyer text, family text, class text, problem text, role text, split text,
                  seed int, neg text, turn int, features text, allowed text, scores text, gains text, label int,
                  rule text, version text)""")
    meta = {n: origin(n) for n in names}
    done = 0
    pool = None if use_modal else get_context("spawn").Pool(8, maxtasksperchild=4)
    with pool or open(__file__):
        for name, found, rows in (remote(jobs) if use_modal else pool.imap_unordered(job, jobs)):
            klass, problem, role = meta[name]
            db.executemany("insert into cases values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           [(r[0], r[0].split(".")[0], klass, problem, role, *r[1:], RULE, version) for r in rows])
            db.commit()
            done += 1
            print(f"{done}/{len(jobs)} {name}: {len(rows)} judged of {found} distinct turns", flush=True)
    db.close()
    if add and DB.exists():
        db = sqlite3.connect(DB)
        db.execute("attach ? as extra", (str(target),))
        db.execute("insert into cases select * from extra.cases")
        db.commit()
        db.close()
        target.unlink()
    else:
        target.replace(DB)


if __name__ == "__main__":
    main()
