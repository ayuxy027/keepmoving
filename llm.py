import fcntl
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"
BUDGET = 1.80
DEADLINE = 60
REPLY = 2000
RETRY = (408, 429, 500, 502, 503, 504)
MODELS = {"glm": ("z-ai/glm-5.3-flash", "relace/fp4", 0.04, 0.09, {"effort": "low"}),
          "qwen": ("qwen/qwen3.8-flash", "alibaba", 0.16, 0.50, {"enabled": False})}


class BadReply(Exception):
    pass


class NoReply(BadReply):
    pass


def spend(amount):
    CACHE.mkdir(exist_ok=True)
    with open(CACHE / "spent", "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        fh.seek(0)
        total = float(fh.read() or 0) + amount
        if amount > 0 and total > BUDGET:
            raise RuntimeError(f"Budget stop: this call could bring spending to ${total:.4f}, over ${BUDGET:.2f}.")
        fh.seek(0)
        fh.truncate()
        fh.write(repr(total))
        return total


def key():
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("OPENROUTER_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("OPENROUTER_API_KEY is missing from .env")


def send(body):
    request = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", json.dumps(body).encode(),
                                     {"Authorization": "Bearer " + key(), "Content-Type": "application/json"})
    end, data = time.monotonic() + DEADLINE, b""
    with urllib.request.urlopen(request, timeout=DEADLINE) as reply:
        while chunk := reply.read1(65536):
            data += chunk
            if time.monotonic() > end:
                raise TimeoutError(f"no full reply within {DEADLINE} s")
    return json.loads(data)


def ask(name, messages, check, schema, seed=0):
    model, provider, price_in, price_out, reasoning = MODELS[name]
    body = {"model": model, "messages": messages, "temperature": 0.7, "seed": seed, "max_tokens": REPLY,
            "reasoning": reasoning,
            "response_format": {"type": "json_schema", "json_schema": {"name": "move", "strict": True, "schema": schema}},
            "provider": {"only": [provider], "allow_fallbacks": False, "require_parameters": True,
                         "max_price": {"prompt": price_in, "completion": price_out}}}
    saved = CACHE / (hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() + ".json")
    if saved.exists():
        return check(json.loads(saved.read_text()))
    worst = ((len(json.dumps([messages, schema]).encode()) + 500) * price_in + REPLY * price_out) / 1e6
    spend(worst)
    start = time.monotonic()
    try:
        reply = send(body)
    except urllib.error.HTTPError as e:
        spend(-worst)
        problem = f"{model} returned HTTP {e.code}: {e.read().decode(errors='replace')[:300]}"
        if e.code not in RETRY and "Duplicate request ID" not in problem:
            raise RuntimeError(problem) from None
        print(f"call failed: {problem[:160]}", file=sys.stderr)
        time.sleep(5)
        raise NoReply(problem) from None
    except (OSError, ValueError) as e:
        print(f"call failed: {type(e).__name__}: {e}", file=sys.stderr)
        raise NoReply(f"{model} call failed: {type(e).__name__}: {e}") from None
    usage = reply.get("usage") or {}
    if "cost" not in usage or not reply.get("choices"):
        raise NoReply(f"{model} sent no reply or no cost: {str(reply)[:300]}")
    spend(usage["cost"] - worst)
    choice, problem = reply["choices"][0], None
    text = choice["message"].get("content")
    try:
        if choice.get("finish_reason") == "length":
            raise BadReply(f"the reply was cut off at {REPLY} tokens")
        result = check(text)
    except BadReply as e:
        problem = str(e)
        raise
    finally:
        with open(CACHE / "calls.jsonl", "a") as log:
            log.write(json.dumps({"model": model, "provider": reply.get("provider"), "problem": problem,
                                  "ms": round(1000 * (time.monotonic() - start)), "cost": usage["cost"],
                                  "in": usage.get("prompt_tokens"), "out": usage.get("completion_tokens")}) + "\n")
    saved.write_text(json.dumps(text))
    return result
