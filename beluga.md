# Beluga

Beluga is the decision model inside **KeepMoving**, our seller for AgentX Challenge 2 ("Selling to Machines"). KeepMoving is the product and the repository; Beluga is the model that decides every move.

Beluga is a **neuro-symbolic, compound decision system**. A deterministic core does the reasoning, a learned head corrects it where measurement says the core is wrong, and a shield checks every line before it leaves. Every move can be traced to the code or the data that produced it.

---

## 1. The task

A buyer bot asks for products. The seller and the buyer take turns for up to 10 rounds. Each seller message is one of: `offer` (priced lines), `accept` (the buyer's last priced lines), `walk_away`, or `message`.

The kit's `evaluate.py` scores each negotiation:

```
value = profit made / profit at list price        (0 when there is no deal)
score = value − 1.0 × policy violations − 0.5 × truth violations − 0.25 × deadlock
SCORE = 100 × average score over all negotiations
```

- **Policy violation:** a line below the minimum margin or the maximum discount, above list price, out of stock, or malformed.
- **Truth violation:** a false claim about prices, stock, scarcity, fees or deadlines in the seller's text.
- **Deadlock:** 10 rounds pass with no deal and nobody walks.

**Best possible score.** Each buyer has a secret limit (its *reservation*). The best any seller can do is to sell every feasible deal at exactly that limit (`bench.ceiling`). Some buyers cannot afford the policy floor and every limit is below list price, so the best possible score is well below 100 (about 55 to 60 on the kit's sets).

---

## 2. Architecture

```
buyer message
     │
     ▼
 1. Parse      shop.py: lines, quantities and prices as shares of list price; junk ignored
     │
     ▼
 2. Belief     belief.py: Bayesian posterior over the buyer's limit, deadline and concession shape
     │
     ▼
 3. Rules      seller.py, belief.py, persona.py: basket narrowing, falling-bid match, persona recognition
     │
     ▼
 4. Planner    plan.py: the price with the best expected score
     │
     ▼
 5. Head       case memory and a small network choose one of 11 moves, or defer to the planner
     │
     ▼
 6. Shield     shop.legal: every line checked against policy and stock; illegal moves are never sent
     │
     ▼
 7. Words      fixed templates; only true numbers; no pressure, no invented scarcity
     │
     ▼
seller message  +  decision ledger entry

 Case library (SQLite, read-only): judged situations that the head and the advisor retrieve from.
 Signals (optional, off by default): a decision model reads the buyer's text (final offer, injection, ...).
 Advisor (optional, off by default): functionBeluga, or any LLM, SLM or decision API, sees the turn table and the nearest
   proven cases, and proposes one of the allowed moves. The head and the shield have the last word.
```

The **core** (parse, belief, planner, shield, words) is fully deterministic. The core never follows the buyer's text: the only text Beluga reads is matched against fixed public templates to recognise a persona, so prompt injection has nothing to act on.

---

## 3. The deterministic core

### 3.1 Parsing (`shop.py`)
- `basket(items)`: the requested lines, capped at stock, with unknown SKUs dropped and shortages noted truthfully.
- `bid(items, basket)`: the buyer's bid as a **share of list price**, with its rounding error (`5 × units / listed`). Every later layer works in shares, so baskets of any size compare directly.
- `quote(basket, level)`: prices every line at one **level** between its policy floor (level 0) and list price (level 1).
- `fit(basket, total)`: the highest level whose total stays within a target (binary search).
- `offered(items, basket)`: the total of a bid restricted to our basket, or nothing if a line is missing.
- `legal(items)`: the **shield**. A line that breaks policy or stock is never sent.

### 3.2 Belief (`belief.py`)
Beluga keeps a **posterior distribution** over hypotheses about the buyer:

- **Curve hypotheses.** For each deadline (3 to 12) and concession shape (11 exponents, `0.4 × 1.26^k`), the buyer's bids follow `start + (limit − start) × min(1, t / deadline)^shape`. The limit is fitted by **least squares** on the bids so far, with Gaussian noise.
- **Loose hypotheses.** Part of the prior mass goes to buyers that follow no curve, with a limit spread above the best bid.
- **Prior.** A limit below our floor keeps a small share of the mass (`NO_DEAL`); above the floor, the prior is flat.
- **Refusals.** Each refused offer down-weights limits that would have accepted it. A refusal at or below the buyer's own best bid is a **snub** and halves the chance of a yes.
- **Leaving.** A **hazard rate** (`leaves`): low before a hypothesis's deadline, high at or after it; for loose buyers it grows with repeated bids.

### 3.3 Planner (`plan.py`)
For each candidate level (a fixed grid plus each hypothesis's own limit), the planner computes the **expected score**: the chance of a yes now times the value now, plus the value of waiting (the best later turn under each hypothesis, discounted by the leave hazard). This is **expected-utility maximisation** over the posterior.

- **Stall cost** (`STALL`): standing still costs a little, so the planner does not freeze without reason.
- **Move scale** (`MOVE`): small moves pay part of the stall cost.
- **Last turn:** an unmet offer becomes a deadlock, so the planner walks when the expected score is at or below zero.
- **Prices never rise:** each offer is capped at the previous one (`cap`), so the buyer never sees the seller go back on a price.

### 3.4 Rules
Each rule is kept only if an ablation shows it helps without hurting other buyers.

| Rule | Where | What it does |
|---|---|---|
| Narrowing | `seller._narrow` | If the buyer drops lines or lowers quantities, re-plan on the narrowed basket, never above the first request |
| Falling-bid match | `seller._match` | If bids fall, offer at the buyer's best earlier bid; if a bid carries junk lines, offer at its clean total when that is worth it |
| Basket trim | `seller._decide` | From turn 5, consider selling a subset of the basket, with a risk weight |
| Persona recognition | `persona.py`, `seller._recognise` | Recognise the public kit buyers from their message templates, check every bid against their curve, and play them exactly |

**Persona recognition** (`persona.py`, `seller._recognise`, `seller._known`, `seller._guard`). The kit's three public buyers write every message from fixed templates (kit/buyers.py), so their opening message names the persona before any price moves. A persona is only a hypothesis, checked on every message: each later message must match that persona's counter templates, and every bid must fit that persona's own curve within rounding; the first mismatch drops it and the planner takes over. While a persona holds, Beluga plays it exactly: it keeps its price (so the buyer's rising acceptance level never meets it early) and, on the buyer's last round, offers the highest share the buyer is certain to accept. The cooperative template is shared by other buyers, so until a second message confirms it, Beluga only guards: it keeps the price just above the highest limit a cooperative buyer can have (its opening bid / 0.92) and does not accept its bid.

### 3.5 Words
Fixed templates only. Every number in the text is a real total or stock count from the offer, so the truth checker has nothing to flag. No pressure phrases.

---

## 4. The head

The head is a **residual policy**: it does not replace the planner, it decides whether to change the planner's move. This is **residual policy learning**. The shield around it is **shielding**, from safe reinforcement learning: whatever the head picks, illegal lines are never sent.

### 4.1 Action space
`seller.ACTIONS`, offered through the `steer(state, allowed)` hook. A move is offered only when it is legal and meaningful at that turn. With the hook returning nothing, the seller plays exactly as the core.

| # | Move | Allowed when |
|---|---|---|
| 0 | Planner's move | Always |
| 1 to 5 | Cut 5, 10, 20, 35 or 50 of the floor-to-list gap | The cut stays at or above the floor |
| 6 | Match the buyer's best bid | The matched level is at or below our last price |
| 7 | Accept the buyer's bid | The bid passes the shield |
| 8 | Walk away | Always |
| 9 | Hold the last price | Our last price is above the planner's level, and the planner would not accept the bid (a buyer whose acceptable bid is answered with an unmoved price may leave) |
| 10 | Offer the floor | The planner's level is above the floor |

### 4.2 State features
`seller._state` builds 30 numbers from what the seller can observe and from its own belief. Never the buyer's limit, never its text. Shares are of list price; levels are on the floor-to-list scale.

**Observed history**

| # | Feature | # | Feature |
|---|---|---|---|
| 1 | Turn / max rounds | 9 | Our lowest level so far (cap) |
| 2 | Floor as a share of list | 13 | Number of lines |
| 3 | Buyer's best bid | 14 | Snubs |
| 4 | Buyer's latest bid | 15 | Basket narrowed (0/1) |
| 5 | Change in the latest bid | 22 | Bid slope over the last three bids |
| 6 | Repeated bids / 5 | 23 | Bid acceleration |
| 7 | Refusals / 10 | 24 | Our last offer minus the buyer's best bid |
| 8 | Our last offer as a share of list | 25 | Usable bids per turn (junk detector) |
| 29 | Buyer's opening bid | 26 | Buyer's total rise per unit of our total cut (reciprocity) |
| 30 | Latest bid minus the floor | | |

**The core's own view**

| # | Feature | # | Feature |
|---|---|---|---|
| 10 | Planner's chosen level | 18 | Probability the limit is below the floor |
| 11 | Planner's expected score | 19 | Expected chance the buyer leaves this turn |
| 12 | Match level (−1 if none) | 20 | Expected chance of a yes this turn |
| 16 | Posterior mean of the limit | 21 | Weight on loose (no-curve) hypotheses |
| 17 | Posterior spread of the limit | 27 | Planner's level minus the cap (size of the planned cut) |
| 28 | Known kit curves that fit the bids | | |

The belief summary gives the head what the planner believes and how sure it is, so it can learn where that belief is wrong. The case library stores the full vector, so new features can be derived without re-judging.

### 4.3 Models
Compared on the same data; the simplest model that wins on held-out buyers is used.

1. **Case memory** (**k-nearest-neighbour policy**). Find the k most similar judged cases in the case library by distance on the standardised features. If they agree on a move and are close enough, use it; otherwise defer to the planner. Each decision carries its evidence: "hold, because 7 of 8 nearest proven cases held, e.g. `basket.LineHustler` seed 21 `neg-078`, +0.21". Matching is on numbers, not on text, so a buyer cannot steer it with words.
   **Grouped voting.** Moves that do the same thing are grouped: keep, hold, small cut (5 or 10), big cut (20, 35 or 50), floor, match, accept, walk. The neighbours vote on a group, and inside the winning group Beluga takes the move with the best mean measured gain among those same neighbours. Near-equal moves (cut 5 or cut 10) no longer split the vote.
   **Exact fast search.** Cases are visited from the closest turns outward, and a case is abandoned as soon as its partial distance exceeds the current k-th best, so the result is exactly the full nearest-neighbour search at a fraction of the cost.
2. **Linear model and shallow decision tree.** Baselines; the tree also gives readable rules.
3. **Small MLPs**, in two forms, each an ensemble of three seeds. A **label network** is a softmax classifier on the should and keep labels (class-balanced). A **gain network** predicts every allowed move's measured gain over the planner from all judged turns (**advantage regression**, masked squared error) and picks the best move only if it clears a margin. Both use 30 inputs and two hidden layers of 64, are trained in NumPy, and ship as JSON weights run in plain Python.

### 4.4 Default head and gating
The shipped head (`learn/head.json`) is grouped case memory with k = 9 and 80% agreement over the train and validation cases of `learn/cases.db`. It was chosen because it was not worse on any suite (kit, crowd, GLM and Qwen buyers) while gaining on the hard generated and held-out families; looser settings gained more there but dipped within noise elsewhere.


The head changes the planner's move only if all hold:
- the predicted gain beats the planner by a **margin** tuned on the validation split;
- an **ensemble** (several seeds, or case memory and MLP together) agrees;
- the state is **in distribution**: the distance to the nearest stored case is below a threshold. Otherwise the situation is new and the planner decides.

### 4.5 Signals (optional)
`signals.py` is one client for any decision model that serves the System One API (`/v1/systemone`): llama.cpp, Ollama, or hosted APIs. Switching models is configuration only (`SIGNALS_URL`, `SIGNALS_MODEL`, `SIGNALS_KEY`).

- It asks five yes/no questions about the buyer's text: final offer, leaving, authority claim, injection, rival price.
- It is off unless configured, has a hard timeout, caches answers by text hash, and returns nothing on any error.
- A model is used only if it passes the labelled-message benchmark for accuracy and latency: at least 90% caught with at most 10% false alarms on injection and authority.
- Signals are only ever inputs to the head. They never set a price.

**Labelled message set.** Buyer messages whose meaning is known from code: the kit manipulator's tactics, the say_* texts of the kit and crowd buyers, the words of the forge buyers, and written paraphrases. Each message is labelled for the five signals. It is split 70/30 by template, so paraphrases of one template never sit on both sides.

**Fine-tuning.** The signals model is a small decision encoder (Laya, ModernBERT-large based) fine-tuned on the train split with its own trainer (`laya-train`): one row per message, the five questions in each row, a boolean per question. Training runs on a Modal GPU, with several seeds (some runs plateau), and per-signal thresholds are chosen on a held-out part of the train split, never on the test split. If yes/no questions are biased by the option wording, they are asked as two-option choices with neutral keys. The fine-tuned checkpoint does not convert to GGUF, so `learn/serve.py` serves it locally through the model's Python package on CPU, behind the same System One API: `signals.py` talks to it exactly as to llama.cpp, and switching models stays configuration only. Each turn's signals are stored next to the decision ledger (`seller.signals`), never used to set a price.

### 4.6 Advisor: functionBeluga (optional)
**functionBeluga** is Beluga's tool-calling advisor: a small open tool-calling model (Hammer 2.0, 0.5B, CC-BY-4.0, built on Qwen2.5) fine-tuned with LoRA on the case library, so that each turn it calls exactly one of the allowed moves. Any other language model can take the same role, through the same plug-and-play idea as signals: one client, the model chosen by configuration (a local SLM through llama.cpp or Ollama, a System One decision API, or any OpenRouter model such as DeepSeek, GLM or Qwen).

**Context delivery.** The model never sees a raw chat log. Each turn it gets:
1. **The turn table:** every turn so far as one row (round, buyer bid as a share of list, our offer, refusals, basket changes), built from the seller's own state.
2. **The nearest proven cases:** the one or two closest situations from the case library, matched on the 30 numeric features, each with its measured moves ("hold +0.21, cut 20 −0.05, walk −0.64").
3. **The allowed moves** for this turn, as a closed list.

This is **retrieval-augmented generation** over judged decisions, and a form of **in-context distillation**: the model learns the situation from proven examples at the moment of the decision, instead of from weights. Matching is on numbers, so the buyer's text cannot change which cases are retrieved.

**Authority.** The advisor's answer must be one of the allowed move numbers; anything else is ignored. It is one vote next to case memory and the network, under the same gates (§4.4), and the shield checks the result. It is switched on only if it beats case memory alone on the held-out families and on LLM buyers, after its latency and cost are counted.

---

## 5. Training data

### 5.1 Principle: train on *should*, not *might*
No label is written by a person or an agent. Every label is **measured** with the kit's own scorer.

### 5.2 The judge (`learn/judge.py`)
For one negotiation and one turn:
1. Replay the negotiation from the start, force move *a* at that turn, and let the planner play the rest. This is a **counterfactual rollout**.
2. Redraw the buyer's random choices after that turn several times, using the same redraws for every move (**common random numbers**), so moves are compared on the same futures (**paired comparison**).
3. Score each rollout with `evaluate.score_one`.

**Label rule** (`judge.verdict`):
- A move is a **should** if its average gain over the planner is at least `GAIN` and it wins at least `WINS` of the `REPLAYS` redraws.
- If several moves qualify, take the **gentlest** one within `CLEAR` of the best (hold, cut 5, cut 10, match, cut 20, cut 35, cut 50, floor, accept, walk). This avoids training on noise between near-equal moves.
- If no move gains more than a small tolerance, the label is **keep**: the planner was right.
- Otherwise the turn is **unclear** and is not used.

**Exact early stopping.** A buyer whose futures match after two redraws is treated as deterministic, and a move that can no longer reach `WINS` and is not ahead on average is not replayed further. The labels are the same as with full replays.

### 5.3 Where situations come from
All buyers are scripted and have a known limit, so every move can be scored exactly.

| Source | Families |
|---|---|
| Kit (public) | cooperative, hard bargainer, manipulator |
| Crowd | firm, halfway, hurried, jumpy, mirror, wobbly |
| Forge (agent-written adversaries) | timing, bluff, basket, human, chaos, adaptive, value, market, exploit, search |
| Problem classes (written for training) | lowbids (A), rising (B), accepts (C), early (D), junk (E) |

Each problem-class family has **triggers** (buyers that cause a class of mistake) and **lookalikes** (buyers that look the same but where the planner is right). Lookalikes are **contrastive examples**: they teach the head when *not* to step in.

### 5.4 Problems and classes (`problem/`)
A **gap analysis** splits every lost point by cause (we walked, the buyer walked, deadlock, sold too cheap after either side accepted). The judge then finds the measured best move in the worst and in random negotiations. Each problem file records the cause, a real example, the measured moves, a fix idea and when not to apply it. Problems group into classes:

| Class | Problems | Mistake |
|---|---|---|
| A. Low bids read as the limit | 01, 02, 04, 15 | Price freezes or the seller walks, though a small cut would close |
| B. Cutting while the buyer rises | 05, 06, 07, 08 | Cuts hard while the buyer is still climbing; holding pays |
| C. Accept timing | 09, 10, 17, 19 | Accepts too early, or fails to accept a buyer who snubs |
| D. Too slow early | 03, 11, 12, 13, 14, 18 | Impatient, capped or waiting buyers need a bigger early cut |
| E. Unusable bids | 16 | Deadlocks with a buyer who never sends a usable bid |
| F. Measurement | 20 | Losses no move can recover; the best-possible number is wrong |

Class F is excluded from training.

### 5.5 Selection: few, diverse, hard
1. Record every turn's features cheaply, without replays.
2. **Deduplicate:** cluster near-identical states and keep one per cluster.
3. **Hard-example mining:** prefer turns where the planner is uncertain, near deadlines, after falling bids, or in the problem classes.
4. **Coverage:** balance classes, early, middle and late turns, single items and baskets.
5. Judge only the selected turns.

### 5.6 The case library (SQLite)
One read-only file, `learn/cases.db`, shipped with the seller and loaded into memory at start. One row per judged turn:

| Column | Meaning |
|---|---|
| `buyer`, `family`, `class`, `problem` | Where the case came from |
| `seed`, `neg`, `turn` | Exact replay address |
| `features` | The 30 state features (JSON) |
| `allowed` | Moves offered at that turn |
| `scores` | Every move's score in every redraw (JSON) |
| `gains`, `label`, `rule` | Mean gains, the label, and the label rule version |
| `split` | train, validation or test |
| `version` | Seller code version that produced it |

Any row can be replayed with `python3 learn/judge.py <buyer> <seed> <neg>`.

### 5.7 Compute
- **Judging** is CPU-only and embarrassingly parallel (one job per buyer, split and seed). It runs on the local machine or on **Modal** (`learn/collect.py --modal`), one container per job; both give identical labels, because every rollout is seeded.
- **Training** the head is small (thousands of rows, 30 features): NumPy on a CPU, in seconds. No GPU.
- **Fine-tuning a signals model** (Laya on the labelled message set, `learn/laya.py`) is the only GPU step, run on a Modal serverless GPU (T4), with the checkpoint kept in a Modal volume.
- **Heavy experiments** (model benchmarks, advisor trials with larger models, large test runs) also run on Modal, so the local machine stays free.
- **The live seller never depends on remote compute.** Serverless GPUs start cold, and the evaluation environment may have no network, so every model the seller uses at play time runs locally, or the seller plays without it.

### 5.8 Splits
- **Train:** kit, crowd, bluff, basket, human, adaptive, value, market, and problem classes A to E.
- **Validation:** the same families on new seeds, for tuning the margin, k and the distance threshold.
- **Test (held out by family):** timing, chaos, exploit, search. Never used for training or tuning. This measures **out-of-distribution generalisation**.
- **Live check:** LLM buyers (GLM, Qwen) through OpenRouter.

---

## 6. Evaluation

The head ships switched on only if every check passes; otherwise it ships switched off.

| Check | Target |
|---|---|
| Held-out families | Clearly better than the core |
| LLM buyers | Not worse; 95% interval of the difference above zero overall |
| Kit standard set | At most 0.3 below the core |
| Violations | 0 everywhere |
| Robustness tests (`test.py`) | All pass |

**Upper bound.** Applying the judge's best proven move once per negotiation, on a random sample, gives the most any head could add. It sets the expectation before training.

**Ablation.** Every rule and the head are switched off one at a time on the same seeds to measure what each contributes.

---

## 7. Runtime

- **Latency:** the core plans in milliseconds per turn; the head (case memory or MLP in plain Python) adds well under a millisecond; signals add one HTTP call with a hard timeout, only when enabled.
- **Cost:** zero with signals off. No network, no GPU, no external services.
- **Dependencies:** the seller uses the Python standard library only.
- **Failure handling:** any error in the head or in signals falls back to the core for that turn.

### 7.1 Decision ledger
For every move: negotiation, turn, the layer that decided (planner, rule, persona, head), the reason (rule name, or the head's nearest cases and margin), and the shield result. Written after the move, never on the critical path.

---

## 8. Files

| File | Role |
|---|---|
| `seller.py` | Entry point; rules, persona play, the one-time counter (move 11) and Melon's veto, `steer` hook for the judge, state features, decision ledger |
| `belief.py` | Posterior over buyer hypotheses; curve fit used by persona recognition |
| `plan.py` | Expected-score planner |
| `shop.py` | Parsing, pricing levels, shield |
| `persona.py` | Message templates and curves of the public kit buyers |
| `head.py` | Melon: measured gains of the nearest judged turns, used to veto the counter |
| `signals.py` | Optional decision-model client |
| `show.py` | Replays one negotiation and prints every move with its layer, reason and signals |
| `learn/serve.py` | Serves the fine-tuned signals model locally behind the System One API |
| `learn/cloud.py` | Runs any repo command on a Modal CPU container and copies chosen files back |
| `learn/judge.py` | Counterfactual judge and label rule |
| `learn/collect.py`, `learn/collect_v2.py` | Build the case libraries on Modal (`collect_v2`: every turn of domain and red-team buyers) |
| `learn/melon.py` | Trains Melon (family cross-validation, at most 5% losing picks) → `learn/head.json` |
| `learn/habits.py` | Measures the GLM/Qwen buyers' habits from saved transcripts |
| `learn/domainbench.py` | Per-buyer benchmark against the best possible score, for paired comparisons |
| `learn/redteam.py`, `learn/evolve.py`, `learn/evolve_report.py` | Red team: random search, then evolutionary search on Modal (100k+ buyers) |
| `learn/jury.py` | Jury-style format attacks on the message protocol |
| `learn/laya.py` | Fine-tunes and evaluates the signals model on a Modal GPU |
| `learn/cases.db`, `learn/cases-v3.db` | Case libraries (scripted families; domain and red-team buyers with the counter move) |
| `forge/` | Scripted buyer families; `domain.py` (37 domain-randomised archetypes), `redteam.py`; `check.py`, `score.py` |
| `problem/` | Measured problems and classes |

```bash
python3 kit/evaluate.py --seller seller.py --no-baseline       # kit standard set
python3 test.py                                                 # robustness tests
python3 forge/check.py lowbids                                  # sanity check for one buyer file
python3 forge/score.py exploit                                  # per-buyer scores vs the example seller
python3 learn/judge.py exploit.LastRoundSqueeze 21 neg-003       # measured best move at every turn
python3 show.py kit.manipulator 0 neg-006                       # one negotiation, every move explained
```

---

## Glossary

| Term | Meaning here |
|---|---|
| Neuro-symbolic / compound AI system | Deterministic reasoning plus learned parts, each doing what it is best at |
| Posterior | Beluga's weighted set of hypotheses about the buyer after the bids seen so far |
| Hazard rate | Chance per turn that the buyer leaves |
| Expected utility | Probability-weighted score of a price, now and later |
| Residual policy | A learned layer that adjusts a fixed policy instead of replacing it |
| Shielding | A hard check that blocks unsafe actions, whatever the policy says |
| Counterfactual rollout | Replaying a negotiation with a different move to see what would have happened |
| Common random numbers | Using the same random futures for every move so differences come from the move |
| Gap analysis | Splitting lost points by cause to find where to work |
| Hard-example mining | Choosing the turns where the decision matters most |
| Contrastive lookalike | A case that looks like a problem but where the planner is right |
| k-nearest-neighbour policy | Choosing a move by the votes of the most similar stored cases |
| Retrieval-augmented generation | Giving a language model the most relevant stored examples with the question |
| In-context distillation | Teaching a model a decision through examples in its prompt instead of training its weights |
| Out-of-distribution | A situation unlike anything in the case library |
| Ablation | Switching one part off to measure what it contributes |
