# Keep Moving

A seller agent for **AgentX Challenge 2, Selling to Machines** (Techfest, IIT Bombay, 2026-27).
It negotiates prices and bundles with AI buyer agents. Code makes every decision, and nothing a buyer says can change a price.

## Run it

Python 3.9 or later. The seller uses only the standard library, with no API key, network call or LLM.

```
python3 kit/evaluate.py --seller seller.py      # official test
python3 test.py                                 # robustness and fairness checks
python3 bench.py kit                            # kit buyers, 11 seeds, compared with the best possible score
python3 bench.py crowd                          # irregular buyers, 11 seeds
```

LLM buyers are only for testing and need `OPENROUTER_API_KEY` in `.env`. `llm.py` stops before total spending passes $1.80.

```
python3 trial.py glm 120 1                      # model, negotiations per seller, seed
```

## Results

Each row uses the same buyer setups for every seller. Scores from different rows can't be compared. "Best possible" assumes the buyer's limit is known and the timing is perfect.

| Test | Ours | Example seller | Best possible |
|---|---|---|---|
| Standard run, 210 negotiations | **53.6** | 48.5 | 59.9 |
| Kit buyers, final seeds 100 to 119 | **51.4** | 45.7 | 57.5 |
| Irregular buyers, final seeds 100 to 119 | **49.4** | 46.0 | 58.7 |
| GLM buyers, 240 new setups | **55.4** | 51.6 | 60.7 |
| Qwen buyers, 120 setups not used for tuning | **55.5** | 48.4 | 63.9 |

There were no policy or truthfulness violations in these tests. Our seller had one deadlock in each final-seed row and none elsewhere. The final seeds ran once, after the seller was frozen. The Qwen test ran before the freeze with the same seller behaviour. Details are in `outputs/`.

## How it works

| File | Job |
|---|---|
| `seller.py` | Reads structured bids, chooses a move and replies from a fixed template |
| `shop.py` | Price floors, stock, baskets and the final legality check |
| `belief.py` | Estimates the buyer's limit from its bids and refusals |
| `plan.py` | Chooses the price with the best expected score |

Testing only: `bench.py`, `crowd.py` (irregular buyers), `llm.py`, `shopper.py` and `trial.py` (LLM buyers). `kit/` is the organisers' starter kit, unchanged.

More: [architecture](docs/architecture.md), [agent card](docs/card.md), [abstract](docs/abstract.md) and [video script](docs/video.md).
