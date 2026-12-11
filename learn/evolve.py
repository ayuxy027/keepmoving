"""Evolutionary red team on Modal: breed buyers that beat the candidate seller (counter + Melon v3 veto).

    uv run --python 3.11 --with modal modal run --detach learn/evolve.py [--first 30000 --per-gen 10000 --gens 7 --n 6]
    uv run --python 3.11 --with modal modal volume get beluga-evolve / .cache/evolve     # results, any time later

Generation 0 draws `first` random buyers from the widest domain ranges; each later generation breeds `per_gen`
children (mutation + crossover) from the buyers that cost the candidate the most points, and from those where the
candidate does worse than core. Every buyer plays the same `negotiations` scenarios against both sellers.
Every buyer must stay sellable: it accepts any offer up to its limit and accepts before its own deadline.
The top attacks are then re-played on 30 fresh scenarios to confirm. Everything runs in Modal (detached);
results go to the Modal volume beluga-evolve.
"""
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path("/root/agentx") if Path("/root/agentx/seller.py").exists() else Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit"), str(ROOT / "learn")]
OUT = ROOT / ".cache" / "evolve"
CHUNK = 100


LLM = dict(open=(0.55, 0.98), close=(0.05, 0.6), accel=(-1.0, 1.5), top=(0.88, 1.0), take=(1.0, 1.0), near=(0.0, 0.05),
           wait=(1, 4), recip=(0.0, 1.0), gate=(0.0, 0.015), stall=(0.0, 0.9), quit=(0.0, 0.3), patience=(2, 11),
           deadline=(3, 11), repeat=(0.0, 0.35), fall=(0.0, 0.1), drop=(0.01, 0.05), noise=(0.0, 0.02), surge=(0, 9),
           shed=(0.0, 0.1), junk=(0.0, 0.1))  # inside what GLM/Qwen buyers were measured to do, with margin


def ranges(space="wide"):
    from forge.domain import BASE, RandomEverything
    return dict(LLM) if space == "llm" else dict(BASE, **RandomEverything.SPEC)


def fix(cfg):
    cfg["take"] = 1.0
    cfg["wait"] = max(1, min(cfg["wait"], cfg["deadline"] - 1))
    return cfg


def draw(rng, spec):
    return fix({k: (rng.randint(*v) if isinstance(v[0], int) and isinstance(v[1], int) else round(rng.uniform(*v), 4))
                for k, v in spec.items()})


def child(rng, spec, a, b):
    out = {}
    for k, (lo, hi) in spec.items():
        v = (b if rng.random() < 0.3 else a)[k]
        if rng.random() < 0.3 and hi > lo:
            if isinstance(lo, int) and isinstance(hi, int):
                v = min(hi, max(lo, v + rng.choice((-2, -1, 1, 2))))
            else:
                v = round(min(hi, max(lo, v + rng.gauss(0, 0.1 * (hi - lo)))), 4)
        out[k] = v
    return fix(out)


def evaluate(batch):
    """batch: (configs, scenario seed, negotiations) -> [(points lost by candidate, by core) per config]."""
    configs, seed, n = batch[:3]
    attrs = batch[3] if len(batch) > 3 else {}
    import head
    import seller
    from bench import ceiling
    from buyers import make_scenarios
    from evaluate import score_one
    from forge.domain import Domain
    from harness import load_policy, load_store, run_negotiation
    store, policy = load_store(), load_policy()
    melon = head.load()
    out = []
    for cfg in configs:
        class Fixed(Domain):
            def setup(self):
                self.p, self.said = dict(cfg), "counter"
        lost = [0.0, 0.0]
        for case in make_scenarios(store, policy, n, seed, {"red": Fixed}):
            best = ceiling(case, store, policy)
            for j, (h, split, veto) in enumerate(((melon, 1.0, True), (None, 0.0, False))):
                seller.HEAD, seller.COUNTER_ON, seller.VETO = h, bool(split), veto
                for key, value in (attrs if j == 0 else {}).items():
                    setattr(seller, key, value)
                result = run_negotiation(seller.Seller(store, policy), Fixed(case, store, random.Random(case["seed"])), store, policy)
                lost[j] += best - score_one(result, case, store, policy)["score"]
        out.append((100 * lost[0] / n, 100 * lost[1] / n))
    return out


import modal

app = modal.App("beluga-evolve")
image = modal.Image.debian_slim(python_version="3.11").add_local_dir(
    ROOT, "/root/agentx", ignore=["**/.git", "**/__pycache__", ".env", ".cache", "learn/functionBeluga", "learn/cases.tmp"])
volume = modal.Volume.from_name("beluga-evolve", create_if_missing=True)


@app.function(image=image, cpu=1.0, memory=1536, timeout=3600, retries=1)
def score(batch):
    import sys
    sys.path[:0] = ["/root/agentx", "/root/agentx/kit", "/root/agentx/learn"]
    import evolve
    return evolve.evaluate(batch)


@app.function(image=image, cpu=1.0, memory=2048, timeout=8 * 3600, volumes={"/out": volume})
def orchestrate(first, per_gen, gens, n, space="wide"):
    """Runs the whole search in the cloud, so the laptop can disconnect. Saves every generation to the volume."""
    import sys
    sys.path[:0] = ["/root/agentx", "/root/agentx/kit", "/root/agentx/learn"]
    out = Path("/out") / space if space != "wide" else Path("/out")
    out.mkdir(parents=True, exist_ok=True)
    spec, rng, pool = ranges(space), random.Random(1234), []
    for g in range(gens + 1):
        start = time.monotonic()
        if g == 0:
            configs = [draw(rng, spec) for _ in range(first)]
        else:
            worst = sorted(pool, key=lambda r: -r["lost"])[:300]
            worse = sorted(pool, key=lambda r: -(r["lost"] - r["core"]))[:200]
            parents = [r["config"] for r in worst + worse]
            configs = [child(rng, spec, rng.choice(parents), rng.choice(parents)) for _ in range(per_gen)]
        seed = 7000 + g
        batches = [(configs[i:i + CHUNK], seed, n) for i in range(0, len(configs), CHUNK)]
        scores = [s for part in score.map(batches) for s in part]
        rows = [{"gen": g, "seed": seed, "config": c, "lost": round(a, 3), "core": round(b, 3)} for c, (a, b) in zip(configs, scores)]
        (out / f"gen{g}.json").write_text(json.dumps(rows))
        pool += rows
        lost = sorted(r["lost"] for r in rows)
        reg = sorted(r["lost"] - r["core"] for r in rows)
        line = (f"gen {g}: {len(rows)} buyers in {time.monotonic() - start:.0f} s | candidate lost mean {sum(lost) / len(lost):.2f} "
                f"p90 {lost[int(.9 * len(lost))]:.2f} max {lost[-1]:.2f} | candidate minus core mean {sum(reg) / len(reg):+.2f} max {reg[-1]:+.2f}")
        print(line, flush=True)
        with open(out / "log.txt", "a") as fh:
            fh.write(line + "\n")
        volume.commit()
    top = sorted(pool, key=lambda r: -r["lost"])[:400] + sorted(pool, key=lambda r: -(r["lost"] - r["core"]))[:400]
    batches = [([r["config"] for r in top[i:i + 20]], 9999, 30) for i in range(0, len(top), 20)]
    scores = [s for part in score.map(batches) for s in part]
    (out / "confirmed.json").write_text(json.dumps([dict(r, fresh_lost=round(a, 3), fresh_core=round(b, 3))
                                                    for r, (a, b) in zip(top, scores)]))
    with open(out / "log.txt", "a") as fh:
        fh.write(f"confirmed {len(top)} top attacks on 30 fresh scenarios\n")
    volume.commit()


@app.function(image=image, cpu=1.0, memory=2048, timeout=3600, volumes={"/out": volume})
def recheck(space, label, attrs):
    """Re-score the confirmed attacks of `space` with candidate settings `attrs` (e.g. {"COUNTER_FROM": 3})."""
    import sys
    sys.path[:0] = ["/root/agentx", "/root/agentx/kit", "/root/agentx/learn"]
    base = Path("/out") / space if space != "wide" else Path("/out")
    conf = json.loads((base / "confirmed.json").read_text())
    seen, rows = set(), []
    for r in conf:
        key = json.dumps(r["config"], sort_keys=True)
        if key not in seen:
            seen.add(key)
            rows.append(r)
    batches = [([r["config"] for r in rows[i:i + 20]], 9999, 30, attrs) for i in range(0, len(rows), 20)]
    scores = [s for part in score.map(batches) for s in part]
    out = [dict(r, fresh_lost=round(a, 3), fresh_core=round(b, 3)) for r, (a, b) in zip(rows, scores)]
    (base / f"recheck-{label}.json").write_text(json.dumps(out))
    volume.commit()
    reg = [r["fresh_lost"] - r["fresh_core"] for r in out]
    return f"{space} {label}: {len(out)} attacks, candidate lost {sum(r['fresh_lost'] for r in out) / len(out):.2f}, core lost " \
           f"{sum(r['fresh_core'] for r in out) / len(out):.2f}, candidate minus core {sum(reg) / len(reg):+.2f}, worse in {sum(x > .5 for x in reg) / len(reg):.0%}"


@app.local_entrypoint()
def rechecks(space: str = "llm"):
    calls = [recheck.spawn(space, f"from{t}", {"COUNTER_FROM": t}) for t in (1, 2, 3, 4)]
    for c in calls:
        print(c.get())


@app.local_entrypoint()
def main(first: int = 30000, per_gen: int = 10000, gens: int = 7, n: int = 6, space: str = "wide"):
    call = orchestrate.spawn(first, per_gen, gens, n, space)
    print(f"spawned {call.object_id}; fetch with: modal volume get beluga-evolve / .cache/evolve")


