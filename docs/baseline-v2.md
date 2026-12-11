# Baseline v2: the state before Melon v2

Snapshot taken on 2026-12-11, branch `beluga` at `e41dd64`, before any Melon v2 work. Every later result
is compared against the numbers here. Scores are 100 × the mean of the kit's `score_one`.

## What exists

| Part | State |
|---|---|
| Core (parse, belief, planner, shield, words) | `shop.py`, `belief.py`, `plan.py`, `seller.py`. Deterministic, standard library only |
| Persona recognition | Recognises the three public kit buyers from their message templates (`persona.py`) |
| Head, now called **Melon v1** | Grouped case memory, k = 9, 80% agreement, reach 4.0 (`head.py`, `learn/head.json`) |
| Case library | `learn/cases.db`: 16,106 judged turns from 7,017 negotiations (train 13,556, validation 2,065, test 485) |
| Signals model (Laya) and functionBeluga | Parked, off by default, not used by the seller |

## Benchmarks

### Language-model buyers: the referee (closest to the finals)
OpenRouter, the buyer prompts in `shopper.py` (friendly, tough, liar, busy), seed 77. Every seller faced the
same setups. Run with `trial.py` through a wrapper that changes only the key and the sellers.

| Seller | GLM 5.3 Flash, 120 setups | Qwen 3.8 Flash, 60 setups |
|---|---|---|
| Round 1 (`main`, `b74aa0a`) | 49.34 | 48.61 |
| Core (Melon off) | 49.32 | 48.56 |
| **Beluga with Melon v1** | **49.32** | **48.56** |
| Kit example seller | 44.44 | 42.23 |
| Best possible | 53.31 | 54.16 |

By buyer style, Beluga with Melon v1: GLM friendly 51.8, tough 50.3, liar 43.2, busy 51.9; Qwen friendly 47.6,
tough 48.1, liar 43.9, busy 54.6.

- Beluga played differently from round 1 in 1 of 120 GLM negotiations and 3 of 60 Qwen negotiations.
- Melon v1 changed no move against these buyers: core and Beluga are identical.
- No policy violations, truth violations or deadlocks for any of our sellers.
- Cost of the whole run: $0.085.

### Kit buyers (public, scripted)
| Run | Ours | Example | Best possible |
|---|---|---|---|
| `kit/evaluate.py --seller seller.py` (default run, 210 negotiations) | 59.1 | 48.5 | |
| `bench.py kit`, seeds 0–10 | 56.74 | 45.54 | 57.52 |

By buyer (bench): cooperative 73.61 (best 74.48), hard bargainer 48.58 (49.35), manipulator 48.04 (48.74).
The kit buyers are played almost perfectly because persona recognition identifies them from their templates.
The finals do not use these buyers.

### Crowd buyers (scripted, `bench.py crowd`, seeds 0–10)
| Seller | Score | Deadlocks |
|---|---|---|
| Ours | 49.77 | 0 |
| Example | 45.83 | 66 |
| Best possible | 58.90 | |

By buyer: firm 56.66 (best 61.27), halfway 53.62 (60.18), mirror 51.93 (58.80), jumpy 50.34 (58.00),
wobbly 48.83 (57.60), **hurried 37.24 (57.58)**.

### Four-seller scoreboard (`learn/scoreboard.json`, 11,340 negotiations per seller)
| Seller | Kit | Crowd | Forge | Overall | Deadlocks |
|---|---|---|---|---|---|
| Beluga | 56.89 | 49.85 | 41.89 | 45.26 | 40 |
| Core | 56.89 | 50.14 | 41.84 | 45.24 | 35 |
| Round 1 | 51.57 | 50.13 | 40.68 | 43.39 | 190 |
| Example | 45.75 | 45.78 | 35.69 | 38.30 | 1584 |

## Melon v1, offline
Scored like `learn/train.py`: the mean measured gain over the planner of the picked move, per judged turn.
300 random turns per split, Melon fitted on the train split only.

| Picker | Validation | Held-out test | Moves changed | Picks that lost |
|---|---|---|---|---|
| Melon v1 | +0.0049 | +0.0000 | about 1% | 0% |
| Mean gain of the 5 nearest cases, act if at least +0.05 (no model) | +0.0295 | +0.0077 | about 28% | 5–6% |
| gpt-oss-120b on Cerebras | +0.0268 | +0.0001 | 22–26% | 4% |
| Qwen 3.8 27B on Cerebras | +0.0212 | +0.0037 | 20–23% | 4–5% |
| Best move every time | +0.0742 | +0.0447 | | |

DeepSeek R1 1.5B on this Mac: 18.7 s for one turn, and it chose walk (−0.77) where hold (+0.07) was best.

## Case library shape
| Turn | Judged turns | Labelled to change the move | Mean gain when changed |
|---|---|---|---|
| 1–3 | 10,372 | 2,171 | +0.23 to +0.27 |
| 4–6 | 3,815 | 573 | +0.22 to +0.31 |
| 7–8 | 1,207 | 201 | +0.37 to +0.39 |
| 9–10 | 712 | 130 | +0.54 |

Labels: keep 10,486 (65%), change 2,822 (17.5%), unclear 2,545 (16%). Every case comes from scripted buyers.

## How long language-model negotiations last
3,732 saved negotiations in `.cache/` (GLM 1,992, Qwen 1,740): over by turn 2 in 22%, by turn 4 in 58%,
reaching turn 10 in 17%.

## Speed
- Official run: 1.96 ms per turn on average, 26 ms at the 95th percentile.
- Judge: one full judged negotiation takes about 20 s; `belief.guesses` is 70% of that time.

## Reproduce
```
python3 kit/evaluate.py --seller seller.py
python3 bench.py kit
python3 bench.py crowd
python3 trial.py glm 120 77     # needs OPENROUTER_API_KEY; sellers as listed above
```
