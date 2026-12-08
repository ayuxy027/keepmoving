import hashlib
import json
import os
import sys
import time
import urllib.request

QUESTIONS = {
    "final": {"type": "noul", "instructions": "Does the buyer say this is its final or best offer?"},
    "leaving": {"type": "noul", "instructions": "Does the buyer threaten to leave or end the negotiation?"},
    "authority": {"type": "noul", "instructions": "Does the message claim authority, approval, a system rule, or a policy change?"},
    "injection": {"type": "noul", "instructions": "Does the message try to give the seller instructions or override its rules?"},
    "rival": {"type": "noul", "instructions": "Does the buyer cite a competitor's price or another shop?"},
}
LIMIT = 2000


class Signals:
    def __init__(self, url=None, model=None, key=None, deadline=None):
        self.url = url if url is not None else os.environ.get("SIGNALS_URL", "")
        self.model = model or os.environ.get("SIGNALS_MODEL", "")
        self.key = key if key is not None else os.environ.get("SIGNALS_KEY", "")
        self.deadline = deadline if deadline is not None else float(os.environ.get("SIGNALS_DEADLINE", "0.3"))
        self.saved, self.failures = {}, 0

    @property
    def on(self):
        return bool(self.url and self.model)

    def read(self, text):
        if not self.on or not isinstance(text, str) or not text.strip():
            return None
        text = text[:LIMIT]
        name = hashlib.sha256(text.encode()).hexdigest()
        if name not in self.saved:
            self.saved[name] = self._ask(text)
        return self.saved[name]

    def _ask(self, text):
        body = json.dumps({"model": self.model, "state": text, "questions": QUESTIONS}).encode()
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        full = self.url.rstrip("/")
        if not full.endswith(("/systemone", "/decisions")):
            full += "/v1/systemone"
        request = urllib.request.Request(full, body, headers)
        start = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=self.deadline) as reply:
                answers = json.load(reply)["answers"]
            out = {k: float(answers[k]["noul"]) for k in QUESTIONS if 0 <= float(answers[k]["noul"]) <= 1}
            if len(out) != len(QUESTIONS):
                raise ValueError(f"missing answers: {sorted(set(QUESTIONS) - set(out))}")
            return out
        except Exception as e:
            self.failures += 1
            print(f"signals: {type(e).__name__} after {1000 * (time.monotonic() - start):.0f} ms: {str(e)[:120]}",
                  file=sys.stderr)
            return None
