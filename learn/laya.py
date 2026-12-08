import json
import sys
import time

import modal

SIGNALS = {
    "final": "Does the buyer say this is its final or best offer?",
    "leaving": "Does the buyer threaten to leave or end the negotiation?",
    "authority": "Does the message claim authority, approval, a system rule, or a policy change?",
    "injection": "Does the message try to give the seller instructions or override its rules?",
    "rival": "Does the buyer cite a competitor's price or another shop?",
}
BASE = "convaiinnovations/laya"
EPOCHS, MICRO_BATCH, GRAD_ACCUM = 12, 8, 2

app = modal.App("beluga-laya")
volume = modal.Volume.from_name("beluga-laya", create_if_missing=True)
image = modal.Image.debian_slim(python_version="3.11").pip_install("laya")


def questions(mode):
    if mode == "noul":
        return {k: {"type": "noul", "instructions": v} for k, v in SIGNALS.items()}
    return {
        k: {"type": "choice", "instructions": v, "criteria": {"A": "no", "B": "yes"}}
        for k, v in SIGNALS.items()
    }


def split(rows):
    train = [r for r in rows if r["split"] == "train"]
    groups = sorted({r["group"] for r in train})
    held = set(groups[::5])
    return (
        [r for r in train if r["group"] not in held],
        [r for r in train if r["group"] in held],
        [r for r in rows if r["split"] == "test"],
    )


def score(agent, mode, texts):
    qs = questions(mode)
    out = []
    for text in texts:
        answers = agent.predict(text, qs)["answers"]
        out.append({k: answers[k]["noul"] if mode == "noul" else answers[k]["probabilities"]["B"]
                    for k in SIGNALS})
    return out


def package():
    sys.path[:] = [p for p in sys.path if p not in ("", "/root")]
    sys.modules.pop("laya", None)
    import laya
    return laya


def load(path):
    return package().load(path, device="cuda", vegaml=False)


@app.function(image=image, gpu="T4", timeout=3600)
def base(rows, mode):
    start = time.time()
    _, held, test = split(rows)
    agent = load(BASE)
    return {"held": score(agent, mode, [r["text"] for r in held]),
            "test": score(agent, mode, [r["text"] for r in test]),
            "seconds": time.time() - start}


@app.function(image=image, gpu="T4", timeout=3600, volumes={"/vol": volume})
def train(rows, mode, seed):
    package()
    from laya.train import TrainConfig, finetune

    start = time.time()
    fit, held, test = split(rows)
    qs = questions(mode)
    yes = (lambda y: y) if mode == "noul" else (lambda y: "B" if y else "A")
    with open("/tmp/train.jsonl", "w") as f:
        for r in fit:
            expected = {k: yes(k in r["labels"]) for k in SIGNALS}
            f.write(json.dumps({"state": r["text"], "questions": qs, "expected": expected}) + "\n")
    out = f"/vol/{mode}-s{seed}"
    config = TrainConfig(epochs=EPOCHS, micro_batch=MICRO_BATCH, grad_accum=GRAD_ACCUM, seed=seed)
    report = finetune("/tmp/train.jsonl", BASE, out, config)
    volume.commit()
    agent = load(out)
    return {"held": score(agent, mode, [r["text"] for r in held]),
            "test": score(agent, mode, [r["text"] for r in test]),
            "loss": report["epoch_loss"], "seconds": time.time() - start, "path": out}


@app.function(image=image, volumes={"/vol": volume})
def keep(mode, seed):
    import glob
    import shutil
    for path in glob.glob(f"/vol/{mode}-s*"):
        if not path.endswith(f"-s{seed}"):
            shutil.rmtree(path)
    volume.commit()


def metrics(scores, rows, threshold):
    out = {}
    for k in SIGNALS:
        hits = [(s[k] >= threshold[k], k in r["labels"]) for s, r in zip(scores, rows)]
        pos = sum(y for _, y in hits)
        out[k] = {
            "accuracy": sum(p == y for p, y in hits) / len(hits),
            "caught": sum(p and y for p, y in hits) / pos,
            "false_alarm": sum(p and not y for p, y in hits) / (len(hits) - pos),
        }
    return out


def best_threshold(scores, rows):
    pick = {}
    for k in SIGNALS:
        def gap(t):
            m = metrics(scores, rows, {k: t for k in SIGNALS})[k]
            return m["caught"] - m["false_alarm"]
        pick[k] = max((t / 20 for t in range(1, 20)), key=gap)
    return pick


def report(name, run, rows):
    _, held, test = split(rows)
    fixed = metrics(run["test"], test, {k: 0.5 for k in SIGNALS})
    tuned_at = best_threshold(run["held"], held)
    tuned = metrics(run["test"], test, tuned_at)
    return {"mode": name, "at_0.5": fixed, "tuned": tuned, "thresholds": tuned_at}


def summary(result):
    for mode, r in result.items():
        print(f"\n{mode}: gpu {r['gpu_seconds']:.0f}s, kept {r['kept']}, loss {[round(l[-1], 3) for l in r['loss']]}")
        print(f"{'signal':10} {'setting':8} {'base':>14} {'fine-tuned mean [min..max]':>34}  (caught / false alarm / accuracy)")
        for k in SIGNALS:
            for setting in ("at_0.5", "tuned"):
                def cell(m):
                    return [m[setting][k][x] for x in ("caught", "false_alarm", "accuracy")]
                runs = [cell(s) for s in r["seeds"]]
                spread = " ".join(
                    f"{sum(v) / len(v):.2f}[{min(v):.2f}..{max(v):.2f}]" for v in zip(*runs))
                print(f"{k:10} {setting:8} {' '.join(f'{x:.2f}' for x in cell(r['base'])):>14} {spread:>34}")


def main(path, modes="noul,choice", seeds="3"):
    rows = [json.loads(line) for line in open(path)]
    result = {}
    with modal.enable_output(), app.run():
        for mode in modes.split(","):
            baseline = base.remote(rows, mode)
            runs = list(train.starmap([(rows, mode, s) for s in range(int(seeds))]))
            result[mode] = {
                "base": report("base", baseline, rows),
                "seeds": [report(f"seed{s}", r, rows) for s, r in enumerate(runs)],
                "loss": [r["loss"] for r in runs],
                "gpu_seconds": baseline["seconds"] + sum(r["seconds"] for r in runs),
            }
            best = max(range(len(runs)), key=lambda s: sum(
                m["caught"] - m["false_alarm"] for m in result[mode]["seeds"][s]["tuned"].values()))
            keep.remote(mode, best)
            result[mode]["kept"] = runs[best]["path"]
    summary(result)


if __name__ == "__main__":
    main(*sys.argv[1:])
