# Keep Moving

A seller agent for AgentX Challenge 2, Techfest IIT Bombay 2026-27. It negotiates with AI buyers using their bids, never their words.

Python 3.9+, standard library only. No LLM, network or API key.

## Run

```
python3 kit/evaluate.py --seller seller.py   # official run
python3 test.py                              # safety and fairness tests
python3 bench.py kit                         # also: bench.py crowd
```

## Results

| Test | Ours | Example |
|---|---|---|
| Standard run, 210 negotiations | **53.6** | 48.5 |
| GLM buyers, 240 new setups | **55.4** | 51.6 |
| Qwen buyers, 120 setups not used for tuning | **55.5** | 48.4 |

No policy or truth violations, and no deadlocks for our seller, in these tests. Logs and full results are in [`outputs/`](outputs).

## Files

| Path | What it is |
|---|---|
| `seller.py`, `shop.py`, `belief.py`, `plan.py` | The seller |
| `test.py`, `bench.py`, `crowd.py` | Tests and scripted buyers |
| `llm.py`, `shopper.py`, `trial.py` | LLM test buyers, which need `OPENROUTER_API_KEY` in `.env` |
| `kit/` | The official kit, unchanged |

[Write-up](docs/writeup.md): abstract, architecture, evidence and agent card.
