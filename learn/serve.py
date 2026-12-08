"""Serve the fine-tuned Laya signals model locally behind the System One API that signals.py speaks.

    uv run --python 3.11 --with laya --with torch python learn/serve.py ~/.cache/beluga/laya-signals 8095
    SIGNALS_URL=http://127.0.0.1:8095 SIGNALS_MODEL=laya-beluga python3 show.py ...

The checkpoint comes from learn/laya.py (Modal volume beluga-laya). Runs on CPU; nothing leaves the machine.
"""
import importlib
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
laya = importlib.import_module("laya")
AGENT = laya.load(str(Path(sys.argv[1]).expanduser()), device="cpu", vegaml=False)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path.rstrip("/") != "/v1/systemone":
            self.send_error(404)
            return
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            answers = AGENT.predict(str(body["state"]), body["questions"])["answers"]
            out = {"model": body.get("model", "laya-beluga"),
                   "answers": {k: {"type": "noul", "noul": float(a["noul"])} for k, a in answers.items()}}
            data, code = json.dumps(out).encode(), 200
        except Exception as e:
            data, code = json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(), 400
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8095
    print(f"laya signals on http://127.0.0.1:{port}/v1/systemone", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
