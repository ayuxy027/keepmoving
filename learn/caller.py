"""Fine-tune a Hammer2.0 tool-calling model (LoRA, Modal GPU) to call the proven seller move, and score it like train.py.

    MODAL_PROFILE=ayush421301 uv run -q --python 3.11 --with modal python learn/caller.py [cycle] [model] [seeds] [epochs]

Cycle 1 calls the 11 moves with exact labels on the 3.8k-row library; cycle 2 calls 8 grouped tools with soft targets.
Cycle 3 generates no text: a classification head on Hammer reads the state, the case-memory suggestion and the two
nearest proven cases, and predicts change vs keep plus the move group; the move inside the group comes from the neighbours' gains.
"""
import json
import sqlite3
import sys
from pathlib import Path

import modal

DB = Path(__file__).resolve().parent / "cases.db"
NAMES = ("plan", "down5", "down10", "down20", "down35", "down50", "match", "accept", "walk", "hold", "floor")
DOCS = ("Keep the planner's move.", "Cut the offer 5 points below the planner's level.",
        "Cut 10 points below the planner's level.", "Cut 20 points below the planner's level.",
        "Cut 35 points below the planner's level.", "Cut 50 points below the planner's level.",
        "Match the buyer's best clean bid.", "Accept the buyer's current bid.", "Walk away.",
        "Hold the lowest level offered so far.", "Offer at the floor price.")
FEATURES = ("turn", "floor_share", "best_bid", "last_bid", "bid_change", "repeats", "refusals", "last_offer",
            "cap", "plan_level", "plan_score", "match_level", "lines", "snubs", "narrowed", "limit_mean",
            "limit_spread", "p_below_floor", "p_leave", "p_yes", "loose_weight", "bid_slope", "bid_accel",
            "offer_minus_best", "usable_per_turn", "reciprocity", "plan_cut", "scripted_fits", "first_bid",
            "bid_minus_floor")
SUMMARY = (0, 2, 3, 9, 10, 18, 19)
TASK = ("You are a tool calling assistant. In order to complete the user's request, you need to select one or more "
        "appropriate tools from the following tools and fill in the correct values for the tool parameters. "
        "Your specific tasks are:\n1. Make one or more function/tool calls to meet the request based on the question.\n"
        "2. If none of the function can be used, point it out and refuse to answer.\n"
        "3. If the given question lacks the parameters required by the function, also point it out.\n")
FORMAT = ("\nThe output MUST strictly adhere to the following JSON format, and NO other text MUST be included.\n"
          "The example format is as follows. Please make sure the parameter type is correct. If no function call is "
          "needed, please directly output an empty list '[]'\n```\n[\n    {\"name\": \"func_name1\", \"arguments\": "
          "{\"argument1\": \"value1\", \"argument2\": \"value2\"}},\n    ... (more tool calls as required)\n]\n```\n")
GROUP = (0, 1, 1, 2, 2, 2, 3, 4, 5, 6, 7)
GROUPED = (("plan", DOCS[0]), ("small_cut", "Cut the offer 5 or 10 points below the planner's level."),
           ("big_cut", "Cut the offer 20, 35 or 50 points below the planner's level."), ("match", DOCS[6]),
           ("accept", DOCS[7]), ("walk", DOCS[8]), ("hold", DOCS[9]), ("floor", DOCS[10]))
CYCLES = {1: dict(group=tuple(range(11)), tools=tuple(zip(NAMES, DOCS)), tol=0.0),
          2: dict(group=GROUP, tools=GROUPED, tol=0.02)}
GPU, PRICE_PER_SECOND = "T4", 0.59 / 3600

app = modal.App("beluga-caller")
volume = modal.Volume.from_name("beluga-caller", create_if_missing=True)
image = modal.Image.debian_slim(python_version="3.11").pip_install("torch", "transformers==4.57.1", "numpy", "accelerate", "peft").add_local_file(
    Path(__file__).resolve().parent / "train.py", "/root/train.py")


def load():
    rows = sqlite3.connect(f"file:{DB}?mode=ro", uri=True).execute(
        "select split, buyer, features, allowed, gains, label from cases").fetchall()
    return [dict(split=s, family=b.split(".")[0], x=json.loads(f), allowed=json.loads(a),
                 gains={int(k): v for k, v in json.loads(g).items()}, label=y) for s, b, f, a, g, y in rows]


def prompts(rows, cycle):
    import numpy as np
    X = np.array([r["x"] for r in rows])
    pool = [i for i, r in enumerate(rows) if r["split"] == "train" and r["label"] >= 0]
    mean, std = X[pool].mean(0), X[pool].std(0) + 1e-9
    Z, families = (X - mean) / std, np.array([r["family"] for r in rows])
    pool = np.array(pool)

    def moves(g):
        return ", ".join(f"{NAMES[m]} {v:+.2f}" for m, v in sorted(g.items()))

    def case(j):
        r = rows[j]
        return ("; ".join(f"{FEATURES[k]} {r['x'][k]:.2f}" for k in SUMMARY)) + " -> " + moves(r["gains"])

    out, nears = [], []
    for i, r in enumerate(rows):
        d = ((Z[pool] - Z[i]) ** 2).sum(1)
        d[families[pool] == r["family"]] = np.inf
        near = pool[np.argsort(d)[:2]]
        shown = sorted({CYCLES[cycle]["group"][m] for m in r["allowed"]})
        tools = [{"name": CYCLES[cycle]["tools"][g][0], "description": CYCLES[cycle]["tools"][g][1], "parameters": {}} for g in shown]
        query = ("Pick the best seller move for this turn.\nState: " +
                 ", ".join(f"{n} {v:.2f}" for n, v in zip(FEATURES, r["x"])) +
                 "\nNearest proven cases (state -> measured gain of each move over the planner):\n" +
                 "\n".join(f"{n + 1}. {case(j)}" for n, j in enumerate(near)))
        out.append(f"[BEGIN OF TASK INSTRUCTION]\n{TASK}\n[END OF TASK INSTRUCTION]\n\n"
                   f"[BEGIN OF AVAILABLE TOOLS]\n{json.dumps(tools)}\n[END OF AVAILABLE TOOLS]\n\n"
                   f"[BEGIN OF FORMAT INSTRUCTION]\n{FORMAT}\n[END OF FORMAT INSTRUCTION]\n\n"
                   f"[BEGIN OF QUERY]\n{query}\n[END OF QUERY]\n\n")
        nears.append([rows[j] for j in near])
    return out, nears


def resolve(g, row, near, cycle):
    group = CYCLES[cycle]["group"]
    members = [m for m in row["allowed"] if group[m] == g]
    if len(members) < 2:
        return members[0] if members else 0
    seen = [(sum(c["gains"][m] for c in cases) / len(cases), -m)
            for m in members if (cases := [c for c in near if m in c["gains"]])]
    return -max(seen)[1] if seen else min(members)


def correct(row, cycle):
    cfg = CYCLES[cycle]
    if row["label"] <= 0:
        return {0}
    best = max(row["gains"].get(m, -9) for m in row["allowed"])
    return {cfg["group"][row["label"]]} | {cfg["group"][m] for m in row["allowed"] if m and row["gains"].get(m, -9) >= best - cfg["tol"]}


def metrics(picks, rows, cycle):
    got = [r["gains"].get(p, 0.0) if p in r["allowed"] else 0.0 for p, r in zip(picks, rows)]
    clear = [(CYCLES[cycle]["group"][p] in correct(r, cycle)) for p, r in zip(picks, rows) if r["label"] >= 0]
    n = len(rows)
    return {"gain": sum(got) / n, "changed": sum(p != 0 for p in picks) / n, "lost": sum(g < -0.01 for g in got) / n,
            "accuracy": sum(clear) / len(clear)}


@app.function(image=image, gpu=GPU, timeout=10800, volumes={"/ckpt": volume})
def run(rows, cycle, model_name, seed, epochs, lr=2e-4, batch=4):
    import math
    import random
    import re
    import time
    from collections import Counter

    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    start = time.time()
    torch.manual_seed(seed)
    tok = AutoTokenizer.from_pretrained(model_name)
    tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=torch.float16).cuda()
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    group, tools = CYCLES[cycle]["group"], [t[0] for t in CYCLES[cycle]["tools"]]
    text, nears = prompts(rows, cycle)
    chat = lambda p: tok.apply_chat_template([{"role": "user", "content": p}], add_generation_prompt=True, tokenize=False)
    by = {s: [i for i, r in enumerate(rows) if r["split"] == s] for s in ("train", "validation", "test")}
    train = [i for i in by["train"] if rows[i]["label"] >= 0]
    keep = sum(rows[i]["label"] == 0 for i in train)
    counts = Counter(group[rows[i]["label"]] for i in train if rows[i]["label"] > 0)
    raw = {c: 1 / math.sqrt(n) for c, n in counts.items()}
    norm = sum(raw[c] * n for c, n in counts.items())
    weight = {i: len(train) * 0.5 * (1 / keep if rows[i]["label"] == 0 else raw[group[rows[i]["label"]]] / norm) for i in train}

    def encode(i):
        p = tok(chat(text[i]), add_special_tokens=False).input_ids
        call = f'[{{"name": "{tools[group[rows[i]["label"]]]}", "arguments": {{}}}}]'
        t = tok(call, add_special_tokens=False).input_ids + [tok.eos_token_id]
        return p + t, len(t)

    pairs = {i: encode(i) for i in train}
    print(f"{len(train)} train rows, {max(len(p) for p, _ in pairs.values())} max tokens", flush=True)

    @torch.no_grad()
    def predict(idx, bs=64):
        model.eval()
        picks = []
        for k in range(0, len(idx), bs):
            enc = tok([chat(text[i]) for i in idx[k:k + bs]], return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
            out = model.generate(**enc, max_new_tokens=24, do_sample=False, eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id)
            for i, s in zip(idx[k:k + bs], tok.batch_decode(out[:, enc.input_ids.shape[1]:], skip_special_tokens=True)):
                m = re.search(r'"name":\s*"(\w+)"', s)
                picks.append(resolve(tools.index(m.group(1)), rows[i], nears[i], cycle) if m and m.group(1) in tools else 0)
        return picks

    @torch.no_grad()
    def latency(idx):
        model.eval()
        times = []
        for i in idx[:30]:
            enc = tok(chat(text[i]), return_tensors="pt", add_special_tokens=False).to("cuda")
            torch.cuda.synchronize()
            t0 = time.time()
            model.generate(**enc, max_new_tokens=24, do_sample=False, eos_token_id=tok.eos_token_id, pad_token_id=tok.pad_token_id)
            torch.cuda.synchronize()
            times.append(time.time() - t0)
        return 1000 * sorted(times)[len(times) // 2]

    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.0)
    total = epochs * (len(train) // batch)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / 20) * max(0.0, 1 - s / total))
    log, best = [], -9
    for epoch in range(epochs):
        model.train()
        order = train[:]
        random.Random(seed * 100 + epoch).shuffle(order)
        order = [i for k in range(0, len(order), batch * 16) for i in sorted(order[k:k + batch * 16], key=lambda i: len(pairs[i][0]))]
        batches = [order[k:k + batch] for k in range(0, len(order) - batch + 1, batch)]
        random.Random(seed * 100 + epoch).shuffle(batches)
        for chunk in batches:
            n = max(len(pairs[i][0]) for i in chunk)
            ids = torch.tensor([[tok.pad_token_id] * (n - len(pairs[i][0])) + pairs[i][0] for i in chunk]).cuda()
            mask = torch.tensor([[0] * (n - len(pairs[i][0])) + [1] * len(pairs[i][0]) for i in chunk]).cuda()
            keep_n = max(pairs[i][1] for i in chunk) + 1
            logits = model(input_ids=ids, attention_mask=mask, position_ids=(mask.cumsum(-1) - 1).clamp(min=0),
                           logits_to_keep=keep_n).logits[:, :-1].float()
            tgt, tmask = ids[:, n - keep_n + 1:], torch.zeros(batch, keep_n - 1).cuda()
            for b, i in enumerate(chunk):
                tmask[b, keep_n - 1 - pairs[i][1]:] = 1
            ce = torch.nn.functional.cross_entropy(logits.transpose(1, 2), tgt, reduction="none")
            per = (ce * tmask).sum(1) / tmask.sum(1)
            loss = (per * torch.tensor([weight[i] for i in chunk]).cuda()).mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step(); sched.step(); opt.zero_grad()
        res = {s: metrics(predict(by[s]), [rows[i] for i in by[s]], cycle) for s in ("validation", "test")}
        res.update(epoch=epoch + 1, seed=seed, latency_ms=latency(by["test"]), loss=loss.item())
        log.append(res)
        print(json.dumps(res), flush=True)
        if res["validation"]["gain"] > best:
            best = res["validation"]["gain"]
            model.save_pretrained(f"/ckpt/functionBeluga/cycle{cycle}-{model_name.split('/')[-1]}-seed{seed}")
    volume.commit()
    return {"log": log, "seconds": time.time() - start}


GROUP_NAMES = ("keep", "small_cut", "big_cut", "match", "accept", "walk", "hold", "floor")


def retrieve(rows):
    """Per row: case-memory pick, its group vote, and the 5 nearest proven cases from other families (train.py's Memory)."""
    import sys
    import numpy as np
    sys.path.insert(0, "/root")
    from train import Memory
    X = np.array([r["x"] for r in rows])
    y = np.array([r["label"] for r in rows])
    pool = np.array([i for i, r in enumerate(rows) if r["split"] == "train" and r["label"] >= 0])

    def fit(idx):
        return Memory(X[idx], y[idx], 5, 0.8, 4.0, [rows[i]["gains"] for i in idx], True)

    full = fit(pool)
    by_family = {f: fit(np.array([i for i in pool if rows[i]["family"] != f])) for f in {rows[i]["family"] for i in pool}}
    return [neighbours(by_family[r["family"]] if r["split"] == "train" else full, X[i], r["allowed"]) for i, r in enumerate(rows)]


def neighbours(mem, x, allowed):
    import numpy as np
    d = np.sqrt((((mem.X - (np.asarray(x) - mem.mean) / mem.std)) ** 2).sum(1))
    near = np.argsort(d)[:5]
    votes = np.bincount([GROUP[m] for m in mem.y[near]], minlength=8)
    return dict(pick=mem.pick(np.asarray(x), allowed), group=int(votes.argmax()), votes=int(votes.max()),
                near=[(float(d[j]), int(mem.y[j]), mem.gains[j]) for j in near])


def describe(r, ret):
    def case(d, label, gains):
        best = sorted(gains.items(), key=lambda kv: -kv[1])[:3]
        return f"d{d:.1f} label {NAMES[label]}: " + ", ".join(f"{NAMES[m]} {v:+.2f}" for m, v in best)

    state = ", ".join(f"{n} {v:.3g}" for n, v in zip(FEATURES, r["x"]))
    memory = f"{NAMES[ret['pick']]}, {GROUP_NAMES[ret['group']]} votes {ret['votes']}/5, nearest distance {ret['near'][0][0]:.1f}"
    return (f"state: {state}\nallowed: {' '.join(NAMES[m] for m in r['allowed'])}\nmemory: {memory}\n"
            + "\n".join(f"case {n + 1}: {case(*c)}" for n, c in enumerate(ret["near"][:2])))


def choose(group_probs, r, ret):
    ok = {GROUP[m] for m in r["allowed"] if m}
    g = max(ok, key=lambda g: group_probs[g - 1]) if ok else 0
    if not g:
        return 0
    members = [m for m in r["allowed"] if m and GROUP[m] == g]
    return max(members, key=lambda m: sum(c[2].get(m, 0.0) for c in ret["near"]))


@app.function(image=image, gpu=GPU, timeout=10800, volumes={"/ckpt": volume})
def run3(rows, model_name, seed, epochs, lr=2e-4, batch=16, keep_per_epoch=3000):
    import random
    import sys
    import time
    from collections import Counter

    import numpy as np
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModel, AutoTokenizer

    sys.path.insert(0, "/root")
    from train import score

    start = time.time()
    torch.manual_seed(seed)
    ret = retrieve(rows)
    base = {s: score([ret[i]["pick"] for i in idx], [set(rows[i]["allowed"]) for i in idx], [rows[i]["gains"] for i in idx])
            for s in ("validation", "test") for idx in [[i for i, r in enumerate(rows) if r["split"] == s]]}
    tok = AutoTokenizer.from_pretrained(model_name)
    tok.padding_side = "left"
    backbone = AutoModel.from_pretrained(model_name, torch_dtype=torch.float16).cuda()
    backbone = get_peft_model(backbone, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05,
                                                   target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
    hidden = backbone.config.hidden_size
    heads = torch.nn.ModuleDict(dict(change=torch.nn.Linear(hidden, 1), group=torch.nn.Linear(hidden, 7))).cuda()
    ids = [tok(describe(r, t), add_special_tokens=False, truncation=True, max_length=448).input_ids for r, t in zip(rows, ret)]
    lengths = [len(x) for x in ids]
    print(f"tokens: mean {np.mean(lengths):.0f}, p95 {np.percentile(lengths, 95):.0f}, max {max(lengths)}", flush=True)
    by = {s: [i for i, r in enumerate(rows) if r["split"] == s] for s in ("train", "validation", "test")}
    train = [i for i in by["train"] if rows[i]["label"] >= 0]
    change = [i for i in train if rows[i]["label"] > 0]
    keep = [i for i in train if rows[i]["label"] == 0]
    counts = Counter(GROUP[rows[i]["label"]] for i in change)
    group_weight = torch.tensor([len(change) / (7 * max(1, counts[g])) for g in range(1, 8)]).cuda()
    print(f"{len(change)} change rows, {len(keep)} keep rows, groups {sorted(counts.items())}", flush=True)

    def forward(chunk):
        n = max(lengths[i] for i in chunk)
        x = torch.tensor([[tok.pad_token_id] * (n - lengths[i]) + ids[i] for i in chunk]).cuda()
        mask = torch.tensor([[0] * (n - lengths[i]) + [1] * lengths[i] for i in chunk]).cuda()
        with torch.autocast("cuda", dtype=torch.float16):
            h = backbone(input_ids=x, attention_mask=mask, position_ids=(mask.cumsum(-1) - 1).clamp(min=0)).last_hidden_state[:, -1]
        h = h.float()
        return heads["change"](h).squeeze(-1), heads["group"](h)

    def batches(idx, shuffle_seed):
        idx = idx[:]
        random.Random(shuffle_seed).shuffle(idx)
        idx = [i for k in range(0, len(idx), batch * 16) for i in sorted(idx[k:k + batch * 16], key=lambda i: lengths[i])]
        out = [idx[k:k + batch] for k in range(0, len(idx), batch)]
        random.Random(shuffle_seed).shuffle(out)
        return out

    @torch.no_grad()
    def predict(idx):
        backbone.eval()
        pc, pg = {}, {}
        for chunk in batches(idx, 0):
            c, g = forward(chunk)
            for i, a, b in zip(chunk, torch.sigmoid(c).tolist(), torch.softmax(g, -1).tolist()):
                pc[i], pg[i] = a, b
        return pc, pg

    def evaluate(idx, pc, pg, thr):
        picks = [choose(pg[i], rows[i], ret[i]) if pc[i] >= thr else 0 for i in idx]
        gain, lost, changed = score(picks, [set(rows[i]["allowed"]) for i in idx], [rows[i]["gains"] for i in idx])
        clear = [(GROUP[p] == GROUP[rows[i]["label"]]) for i, p in zip(idx, picks) if rows[i]["label"] >= 0]
        return dict(gain=gain, lost=lost, changed=changed, accuracy=float(np.mean(clear)))

    params = [p for p in backbone.parameters() if p.requires_grad] + list(heads.parameters())
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.0)
    steps = epochs * ((len(change) + keep_per_epoch) // batch + 1)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / 20) * max(0.0, 1 - s / steps))
    scaler = torch.amp.GradScaler()
    pos_weight = torch.tensor(keep_per_epoch / len(change)).cuda()
    log, best = [], -9
    for epoch in range(epochs):
        backbone.train()
        epoch_rows = change + random.Random(seed * 100 + epoch).sample(keep, min(keep_per_epoch, len(keep)))
        for chunk in batches(epoch_rows, seed * 100 + epoch):
            c, g = forward(chunk)
            is_change = torch.tensor([rows[i]["label"] > 0 for i in chunk]).cuda()
            loss = torch.nn.functional.binary_cross_entropy_with_logits(c, is_change.float(), pos_weight=pos_weight)
            if is_change.any():
                target = torch.tensor([GROUP[rows[i]["label"]] - 1 for i in chunk]).cuda()
                loss = loss + torch.nn.functional.cross_entropy(g[is_change], target[is_change], weight=group_weight)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            scaler.step(opt); scaler.update(); sched.step(); opt.zero_grad()
        va, te = predict(by["validation"]), predict(by["test"])
        thr = max((t / 20 for t in range(1, 20)), key=lambda t: evaluate(by["validation"], *va, t)["gain"])
        res = dict(epoch=epoch + 1, seed=seed, threshold=thr, loss=loss.item(), baseline=base,
                   validation=evaluate(by["validation"], *va, thr), test=evaluate(by["test"], *te, thr))
        log.append(res)
        print(json.dumps(res), flush=True)
        if res["validation"]["gain"] > best:
            best = res["validation"]["gain"]
            if best > base["validation"][0]:
                path = f"/ckpt/functionBeluga/cycle3/seed{seed}"
                backbone.save_pretrained(path)
                torch.save(dict(heads=heads.state_dict(), threshold=thr, epoch=epoch + 1), f"{path}/heads.pt")
        if epoch == 0 and res["validation"]["gain"] <= base["validation"][0]:
            print("kill rule: not ahead of case memory on validation after epoch 1", flush=True)
            break
    backbone.eval()
    times = []
    for i in by["test"][:40]:
        torch.cuda.synchronize()
        t0 = time.time()
        with torch.no_grad():
            forward([i])
        torch.cuda.synchronize()
        times.append(time.time() - t0)
    volume.commit()
    return {"log": log, "seconds": time.time() - start, "latency_ms": 1000 * sorted(times)[len(times) // 2]}


class Caller:
    """Runtime functionBeluga head (same interface as head.Memory): loads the cycle 3 LoRA and heads, retrieves with train.py's Memory."""

    def __init__(self, rows, model_name, path):
        import sys
        import numpy as np
        import torch
        from peft import PeftModel
        from transformers import AutoModel, AutoTokenizer
        sys.path.insert(0, "/root")
        from train import Memory
        pool = [r for r in rows if r["split"] == "train" and r["label"] >= 0]
        self.mem = Memory(np.array([r["x"] for r in pool]), np.array([r["label"] for r in pool]), 5, 0.8, 4.0,
                          [r["gains"] for r in pool], True)
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = PeftModel.from_pretrained(AutoModel.from_pretrained(model_name, torch_dtype=torch.float16).cuda(), path).eval()
        saved = torch.load(f"{path}/heads.pt")
        hidden = self.model.config.hidden_size
        self.heads = torch.nn.ModuleDict(dict(change=torch.nn.Linear(hidden, 1), group=torch.nn.Linear(hidden, 7))).cuda()
        self.heads.load_state_dict(saved["heads"])
        self.threshold, self.torch = saved["threshold"], torch

    def pick(self, state, allowed):
        torch = self.torch
        row, ret = dict(x=state, allowed=sorted(allowed)), neighbours(self.mem, state, allowed)
        ids = self.tok(describe(row, ret), add_special_tokens=False, truncation=True, max_length=448, return_tensors="pt").to("cuda")
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
            h = self.model(**ids).last_hidden_state[:, -1].float()
        change = torch.sigmoid(self.heads["change"](h)).item()
        move = choose(torch.softmax(self.heads["group"](h), -1)[0].tolist(), row, ret) if change >= self.threshold else 0
        return move, f"functionBeluga P(change) {change:.2f}, memory suggested {NAMES[ret['pick']]}"


repo_image = image.add_local_dir(Path(__file__).resolve().parent.parent, "/root/agentx",
                                 ignore=["**/.git", "**/__pycache__", ".env", ".cache", "learn/cases.tmp", "outputs", "docs"])
SUITES3 = {"crowd": (("crowd", 2, 210), ("crowd", 3, 210)), "held-out": (("held-out", 14, 160), ("held-out", 15, 160)),
           "train-forge": (("train-forge", 14, 300),)}
HELD_OUT = ("timing", "chaos", "exploit", "search")


@app.function(image=repo_image, gpu=GPU, timeout=7200, volumes={"/ckpt": volume})
def play_suite(rows, suite, seed, n, model_name, ckpt):
    import os
    import sys
    import time
    os.chdir("/root/agentx")
    sys.path[:0] = ["/root/agentx", "/root/agentx/kit"]
    import buyers
    import crowd
    import evaluate
    import forge
    import head
    import seller
    from harness import load_policy, load_store

    store, policy = load_store(), load_policy()
    if suite == "crowd":
        people = crowd.BUYERS
    else:
        found = forge.load()
        people = {k: v for k, v in found.items() if (k.split(".")[0] in HELD_OUT) == (suite == "held-out")}
    cases = buyers.make_scenarios(store, policy, n, seed, people)
    heads = {"core": None, "memory": head.load("/root/agentx/learn/head-gstrict9.json"),
             "caller": Caller(rows, model_name, ckpt)}
    out = {}
    for name, h in heads.items():
        seller.HEAD = h
        t0 = time.time()
        results, _, times = evaluate.run(seller.Seller, cases, people, store, policy)
        out[name] = dict(scores=[r["score"] for r in results], times=times, seconds=time.time() - t0)
        print(suite, seed, name, f"{100 * sum(out[name]['scores']) / n:.2f}", f"{out[name]['seconds']:.0f}s", flush=True)
    return dict(suite=suite, seed=seed, **out)


def evaluate_game(rows, model_name, ckpt):
    import random
    jobs = [j for js in SUITES3.values() for j in js]
    with modal.enable_output(), app.run():
        runs = list(play_suite.starmap([(rows, s, seed, n, model_name, ckpt) for s, seed, n in jobs]))
    rng, table = random.Random(0), {}
    print("suite        seller  score   diff vs core  95% CI           p50 ms  p95 ms")
    for suite in SUITES3:
        part = [r for r in runs if r["suite"] == suite]
        core = [x for r in part for x in r["core"]["scores"]]
        for name in ("core", "memory", "caller"):
            scores = [x for r in part for x in r[name]["scores"]]
            times = [t for r in part for t in r[name]["times"]]
            diffs = [100 * (a - b) for a, b in zip(scores, core)]
            boot = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(2000))
            print(f"{suite:12} {name:7} {100 * sum(scores) / len(scores):6.2f}  {sum(diffs) / len(diffs):+7.2f}  "
                  f"[{boot[50]:+.2f}, {boot[1949]:+.2f}]  {1000 * sorted(times)[len(times) // 2]:7.1f} "
                  f"{1000 * sorted(times)[int(.95 * len(times))]:7.1f}")
    gpu = sum(r[n]["seconds"] for r in runs for n in ("core", "memory", "caller"))
    print(json.dumps({"container_seconds_sum": gpu, "cost_usd_upper": gpu * PRICE_PER_SECOND}))


if __name__ == "__main__":
    cycle = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    model = sys.argv[2] if len(sys.argv) > 2 else "MadeAgents/Hammer2.0-0.5b"
    if cycle == 4:
        evaluate_game(load(), model, sys.argv[3])
        sys.exit()
    seeds = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    epochs = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    rows = load()
    if cycle == 3:
        with modal.enable_output(), app.run():
            runs = list(run3.map([rows] * seeds, [model] * seeds, range(seeds), [epochs] * seeds))
        log = [e for r in runs for e in r["log"]]
        gpu = sum(r["seconds"] for r in runs)
        print(json.dumps({"baseline": log[0]["baseline"], "best": max(log, key=lambda e: e["validation"]["gain"]),
                          "latency_ms": [r["latency_ms"] for r in runs], "gpu_seconds": gpu,
                          "cost_usd": gpu * PRICE_PER_SECOND}, indent=1))
        sys.exit()
    with modal.enable_output(), app.run():
        runs = list(run.map([rows] * seeds, [cycle] * seeds, [model] * seeds, range(seeds), [epochs] * seeds))
    log = [e for r in runs for e in r["log"]]
    best = max(log, key=lambda e: e["validation"]["gain"])
    gpu = sum(r["seconds"] for r in runs)
    print(json.dumps({"best": best, "gpu_seconds": gpu, "cost_usd": gpu * PRICE_PER_SECOND}, indent=1))
    for s in ("validation", "test"):
        part = [r for r in rows if r["split"] == s]
        print(s, "best possible", metrics([max(r["label"], 0) for r in part], part, cycle)["gain"])
