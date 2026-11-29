# Keep Moving: a seller that words can't fool

**Impact.** AI buyers will bluff, invent authority and leave without warning. A price floor stops illegal deals, but it can't stop poor legal ones. Our seller protects profit in both cases. It never reads the buyer's words, so buyers that make the same bids at the same times get the same offers.

**Innovation.** A public seller that scores 59.4 in practice scored 39.1 on our final GLM test, below the example's 51.6. Early GLM buyers who left often complained that our price hadn't moved, so our planner counts the **risk of stalling** as well as the cost of lowering a price too early. Later tests on 120 shared setups fit this: buyers left after 3% of all refusals, but after 15% (GLM) and 12% (Qwen) when our price had moved under 1% of list. In two paired tests of 240 GLM setups each, the stalling cost added 2.0 points (95% interval 0.4 to 3.7) and 4.5 points (2.1 to 7.4). A short, truthful stock note added another 0.8 points (0.1 to 1.8) on a third set.

To test ideas quickly, we built a free simulator from 720 recorded LLM negotiations. It rejects weak ideas; real LLM tests decide. We dropped ideas without evidence, including higher opening prices.

**Build.** The seller is standard-library Python. It fits bidding curves to estimate the buyer's limit, building on published Bayesian negotiation methods. It also keeps separate guesses for buyers that follow no curve. The planner compares selling now, waiting, accepting the current bid, offering fewer items and walking away. A final check covers every line of a deal, and replies use fixed templates.

**Results.** We froze the seller, then tested it on 240 new GLM setups. It scored **55.4** and the example 51.6, a lead of 3.8 points (2.4 to 5.1). On 120 untuned Qwen setups, it scored **55.5** and the example 48.4, a lead of 7.2 (2.2 to 12.0). It beat the example with every buyer style, with no violations or deadlocks. On 20 unseen practice seeds, it beat the example every time. The standard run scores **53.6**, and the example scores 48.5. Not favouring the practice bots' exact settings lowered ours from 55.1. Seven tests cover injection, slipped items, broken messages, fairness and stock claims. They caught all five safety bugs we added on purpose.

**Limits.** We wrote the LLM buyers' instructions, so the final buyers may behave differently. A buyer can still bluff with low bids.

**Cost and scale.** With no model or network calls, there is no API cost. On a laptop, each turn averages about 13 ms. At 10 turns each, one million negotiations would take about 37 CPU core-hours, or under $2 at an assumed $0.05 per core-hour. Negotiations can run in parallel. A live store would also need to reserve stock before confirming a deal. All LLM testing so far has cost under $1.
