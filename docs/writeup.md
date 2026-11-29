# Keep Moving

A seller agent for AgentX Challenge 2, [github.com/ayuxy027/keepmoving](https://github.com/ayuxy027/keepmoving)

**CtrlAltWin**, Techfest Team ID `TM-858EFD9C059`: Ayush Yadav (team lead), Swapnil Patil, Sumeet Gond

## 1. Abstract

**Impact**

AI buyers bluff, invent authority and leave without warning.

- **The gap.** A price floor blocks illegal deals. It can't block a bad legal one.
- **Our answer.** The seller reads bids, never words. Same bids at the same times, same offers.

**Innovation**

Buyers leave when the price stops moving, so the planner puts a cost on stalling.

- **Found in the logs.** Early GLM buyers who left often said our price hadn't moved. On 120 later setups, buyers left after 3% of all refusals, but after 15% (GLM) and 12% (Qwen) when our price had moved under 1% of list.
- **Measured.** The stalling cost added 2.0 points (95% interval 0.4 to 3.7) and 4.5 (2.1 to 7.4) on two sets of 240 GLM setups. True stock notes added 0.8 (0.1 to 1.8) on a third.
- **Fast testing.** A free simulator built from 720 LLM negotiations rejects weak ideas. Real LLM buyers decide the rest.

**Build**

- **Seller.** Standard-library Python. No LLM, network or API key.
- **Estimate.** Curve fits and Bayes' rule, both established methods, estimate the buyer's limit. Separate guesses cover buyers that follow no curve.
- **Plan.** Compares selling now, waiting, accepting, offering fewer items and walking away.
- **Check.** One bad line rejects the whole bid. Replies use fixed templates.

**Results**

| Test | Ours | Example | Our lead |
|---|---|---|---|
| GLM, 240 new setups, seller frozen | **55.4** | 51.6 | 3.8 (2.4 to 5.1) |
| Qwen, 120 setups, not used for tuning | **55.5** | 48.4 | 7.2 (2.2 to 12.0) |
| Standard run, 210 negotiations | **53.6** | 48.5 | 5.1 |

- **Safety.** No violations or deadlocks in these tests. Seven tests cover attacks, fairness and stock claims. They caught all five bugs we planted.
- **Practice scores can mislead.** A public seller that scores 59.4 on the standard run scored 39.1 on our final GLM test. Not favouring the practice bots' exact settings took ours from 55.1 to 53.6.
- **Limits.** We wrote the LLM buyers' instructions. A buyer can still bluff with low bids.

![Results](chart.svg)

**Cost and scale**

- **Cost.** No API cost. About 13 ms a turn on a laptop. One million 10-turn negotiations take about 37 core-hours, under $2 at an assumed $0.05 per core-hour. All LLM testing cost under $1.
- **Scale.** Negotiations run in parallel. A live store must also reserve stock before confirming a deal.

<!-- page -->

## 2. Architecture

Code makes every decision. The buyer's words never reach one.

![Architecture](flow.svg)

**How a turn works**

- **Read.** `shop.py` turns the request into a basket, capped at stock. Extra lines in a bid never enter it. Missing or limited stock is explained from store data.
- **Estimate.** `belief.py` keeps weighted guesses about the buyer's limit. Curves cover every deadline from turn 3 to 12 and 11 evenly spaced shapes; least squares fits each limit and Bayes' rule weighs them. Loose guesses cover everyone else. A refusal lowers the weight of guesses that should have said yes.
- **Plan.** `plan.py` scores each price: sell now, sell later, take the standing bid, lose the buyer or deadlock. Prices never rise, so a cut limits every later quote. Barely moving has its own cost.
- **Check.** Every quote, and the exact bid the harness would use, needs known, unique items, whole quantities in stock, and prices from floor to list. One bad line rejects the whole bid.
- **Reply.** `seller.py` uses fixed templates. The only amounts are the offer total and store stock counts.

**How it chooses a move**

![Choosing a move](move.svg)

- **Accept.** When a legal bid is worth at least as much as the best plan.
- **Fewer items.** From turn 5, when a smaller basket scores better even after a 15% discount.
- **Last turn.** A final offer only if its expected score, after the deadlock penalty, is above zero. Otherwise it takes a good legal bid or walks away.

**Why there is no LLM**

A floor can't tell when an LLM has been talked into a bad legal price. Code gives the same reply every time, works offline and has no prompt to attack.

**Prior work**

Fitting curves and using Bayes' rule to estimate a limit and deadline is established (survey: Baarslag et al., 2016). Our work is the planner and how we test it.

<!-- page -->

## 3. Evidence

Every seller in a row faced the same buyer setups. Scores from different rows can't be compared.

| Test | Ours | Example | Best possible |
|---|---|---|---|
| GLM, 240 new setups, seller frozen | **55.4** | 51.6 | 60.7 |
| Qwen, 120 setups, not used for tuning | **55.5** | 48.4 | 63.9 |
| Kit buyers, 20 final seeds | **51.4** | 45.7 | 57.5 |
| Irregular buyers, 20 final seeds | **49.4** | 46.0 | 58.7 |

| Ours / example, by buyer style | Friendly | Tough | Liar | Busy |
|---|---|---|---|---|
| GLM 5.3 Flash (Relace, $0.036 / $0.082 per 1M tokens) | **56.6** / 53.3 | **49.5** / 46.7 | **55.7** / 50.5 | **59.7** / 55.8 |
| Qwen 3.8 Flash (Alibaba, $0.15 / $0.47 per 1M tokens) | **55.7** / 46.3 | **61.2** / 52.8 | **54.0** / 45.5 | **51.2** / 48.9 |

| Tested on GLM buyers, then dropped | Setups | Points (95% interval) |
|---|---|---|
| More patient settings | 480 | +0.5 (-0.5 to 1.4) |
| Higher opening price | 240 | -0.6 (-2.3 to 1.0) |
| Gap-closing model | 240 | -1.2 (-2.5 to 0.1) |

- **Safety.** No violations. One deadlock in each final-seed group of 4,200, against 449 and 112 for the example.

## 4. Scorecard

| Criterion | Measured result | Where |
|---|---|---|
| Benchmark | 53.6 on the standard run; ahead of the example on both LLM tests | `outputs/` |
| Technical depth | Limit estimates, a planner that prices stalling, one legality check | `belief.py`, `plan.py` |
| Robustness | 7 of 7 tests pass; all 5 planted safety bugs caught | `test.py` |
| Innovation | Stalling cost added 2.0 and 4.5 points on paired GLM tests | page 1 |
| Feasibility | No API cost, about 13 ms a turn, works offline | page 1 |

## 5. Agent card

<!-- cols -->
- **It can.** Negotiate items and bundles, offer fewer items, explain missing stock, accept or walk away.
- **Fairness.** Same bids at the same times, same offers. `test.py` checks it.
<!-- next -->
- **It can't.** Break price or stock rules, raise a price, use claims, add fees, invent scarcity or apply pressure. It doesn't handle payment, stock holds or delivery.
<!-- end -->

## 6. Tools used

Python standard library, the AgentX kit, OpenRouter for test buyers, and Claude Code as the coding assistant.

## 7. Known limitations and next month

<!-- cols -->
**Known limitations**
- Hurried buyers are the weakest scripted group, at 35.5.
- Details only in the message text are ignored.
- The LLM buyers follow instructions we wrote.
<!-- next -->
**Next month**
- **More buyers.** More models, prompts by others.
- **Faster exits.** Spot hurried buyers from bids.
- **Live store.** Reserve stock, log every reason.
<!-- end -->
