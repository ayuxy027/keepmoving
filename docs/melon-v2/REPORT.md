# Melon v2: overnight report (2026-12-11, 04:57–07:00 IST)

## Summary
- **The one change that holds up against language-model buyers: when the buyer's bid is acceptable, counter once,
  30% of the way back to our last offer, instead of accepting.** It was **+0.67 points** over core on both referee seeds:
  - seed 77: 95% interval +0.46 to +0.89
  - seed 78, fresh setups never used for tuning: +0.45 to +0.91

  Across those runs, 174 counters went to GLM and Qwen buyers. None walked: 63 accepted the counter outright, 111 came
  back with a higher bid, and all 174 ended in a deal.
- **That move did not exist before.** When a bid was acceptable, the allowed moves excluded "hold". So no head could
  ever learn the one lever that matters against these buyers: 68 of 82 GLM deals closed by us accepting their bid at
  95–98% of their limit.
- **Melon, with free choice of moves, does not help against language-model buyers.** Not as v1, which acts on about
  1% of turns, nor as v2 or v3, trained on 32,482 judged turns. It helps on scripted buyers, by +2.56 points on the red
  team and +0.54 on held-out archetypes. Against GLM and Qwen it was neutral to negative, between −0.88 and +0.14 pooled.
- **Recommended setup: the counter rule plus Melon v3 as a veto.** Melon only cancels the counter when its nearest
  judged cases say countering loses. Results:
  - referee: **+0.63 on both seeds** (+0.45 to +0.82 and +0.40 to +0.86)
  - domain buyers: +0.63
  - held-out archetypes: +0.68
  - red team: −0.52, where the counter rule alone loses 3.05
  - a third fresh seed (79): **+0.57** (+0.38 to +0.78); GLM 54.58 → 55.23, Qwen 54.10 → 54.51, no deadlocks or violations

  Kit, crowd, the tests and the official run are unchanged.
- Spend: OpenRouter **$0.204** of the $1 session cap. Modal: 2 CPU judging runs of 230 jobs each, about
  10 minutes each.

## What exists now
| File | What it is |
|---|---|
| `docs/baseline-v2.md` | Snapshot of every number before tonight |
| `learn/habits.py` → `docs/melon-v2/habits.txt` | Measured habits of the GLM and Qwen buyers, from the saved transcripts |
| `forge/domain.py` | One buyer engine with 37 archetypes. Settings are drawn per negotiation within ranges set from those habits (domain randomisation) |
| `learn/redteam.py`, `forge/redteam.py`, `forge/redteam.json` | Searches 400 random buyers for the ones we lose most against. The worst 24 become families with ±15% variation |
| `learn/collect_v2.py` | Judges every turn of 20 negotiations per job on Modal (230 jobs). Produces `learn/cases-v2.db` (16,376 turns, moves 0–10) and `learn/cases-v3.db` (the same turns with the counter move) |
| `learn/melon.py` | Melon trainer. Decides from measured gains with a lower confidence bound, tuned by cross-validation across buyer families with at most 5% losing picks |
| `learn/melon.json`, `learn/melon3.json` | Melon v2 (moves 0–10) and Melon v3 (with the counter move): k 40, 27–29 features |
| `learn/domainbench.py` | Per-buyer benchmark against the best possible score, saved for paired comparisons |
| `head.py` | `Melon` runtime: standard library, 22 ms per pick, loads in 1.1 s; `estimate()` is used by the veto |
| `seller.py` | Move 11 `counter`, switched on with `SELLER_SPLIT=0.3`; the veto with `SELLER_VETO=1`; the guard fix |

Nothing is committed. `learn/head.json` is still Melon v1, and the counter and veto are off unless the environment
variables are set, so the default seller behaves exactly as before.

## Results (paired: same buyers, same seeds; 95% bootstrap intervals; points = 100 × mean score)

### Referee: language-model buyers (GLM 120 + Qwen 60 setups per seed, vs core)
| Seller | Seed 77 | Seed 78 (fresh) | Seed 79 (fresh) |
|---|---|---|---|
| Melon v1 (shipped) | 0.00 (identical to core) | |
| Melon v2 | +0.02 (−0.67..+0.91) | |
| Melon v2 + counter | +0.14 (−0.56..+1.04) | −0.88 (−2.39..+0.47) |
| Melon v3 | −0.18 (−1.30..+0.90) | −0.68 (−1.91..+0.49) |
| **Counter rule (30%)** | **+0.67 (+0.46..+0.89)** | **+0.67 (+0.45..+0.91)** |
| **Counter + Melon v3 veto** | **+0.63 (+0.45..+0.82)** | **+0.63 (+0.40..+0.86)** | **+0.57 (+0.38..+0.78)** |
| Counter rule (50%) | +0.39 (−0.89..+1.34) | |

Absolute scores, counter + veto: GLM 50.05 and Qwen 48.98 on seed 77 (core 49.32 and 48.56); GLM 58.04 and Qwen 52.71
on seed 78 (core 57.35 and 52.22). No policy violations, truth violations or deadlocks anywhere.

### Scripted buyers (vs core)
| Seller | Domain, 2,220 | Held-out archetypes, 420 | Red team, 960 | Kit | Crowd |
|---|---|---|---|---|---|
| Core | 61.12 | | 27.68 | 56.74 (v1) | 49.77 (v1) |
| Melon v2 | +0.38 (+0.10..+0.67) | +0.34 (−0.16..+0.84) | +2.55 (+1.48..+3.67) | 56.74 | 49.69 |
| Melon v3 | +0.39 (+0.15..+0.65) | +0.54 (+0.12..+1.08) | +2.56 (+1.46..+3.60) | | |
| Counter rule (30%) | +0.65 (+0.56..+0.76) | +0.70 (+0.54..+0.86) | −3.05 (−4.08..−2.10) | 56.74 | 49.75 |
| **Counter + veto** | **+0.63 (+0.54..+0.73)** | **+0.68 (+0.53..+0.85)** | **−0.52 (−1.01..−0.11)** | **56.74** | **49.71** |

Counter rule at other fractions, on domain buyers: 15% +0.37, 20% +0.47, 30% +0.65, 50% +0.75.
The official run is 59.1 for every setup. `test.py` passes 7 of 7 for every setup.

### Offline (gain per judged turn over the planner; tuned on families never in the memory)
| Head | Cross-validated by family | Held-out families | Acts on | Losing picks |
|---|---|---|---|---|
| Melon v1 | about 0 | +0.0000 | about 1% | 0% |
| Melon v2 | +0.0077 | +0.0006 | 23% | 4.1% |
| Melon v3 | +0.0077 | +0.0006 | 16% | 3.9% |

Best possible on the held-out families: +0.0233 per turn.

## What the data says
1. **Against language-model buyers, all the remaining points are price.** Every feasible GLM negotiation closed
   (82 of 82), and 41 of 42 Qwen ones. Points lost against the best possible were 3.99 (GLM) and 5.59 (Qwen) per
   negotiation, almost all of it from closing below the buyer's limit.
2. **Language-model buyers accept any offer up to their limit, but bid at most 93–97% of it.** They open at 74–89% of
   their limit and close 22–50% of the remaining gap per reply. They leave after a stalled reply far more often than
   after a real cut: GLM busy buyers left after 78% of stalled replies (only 9 cases) against 10% of moved ones (86). That is why the
   counter works: it moves the price, so it does not count as a stall, and it is still above their bid.
3. **On the red-team buyers, the counter hurts.** They quit after refused offers, and the judge measured it: the
   counter's mean gain was −0.147 there against +0.038 on domain buyers, losing in 135 of 305 cases. The veto uses
   exactly that evidence.
4. **58% of language-model negotiations end by turn 4, and only 17% reach turn 10.** Training only on 10-turn
   negotiations would have taught "the buyer always stays".
5. **Why Melon with free moves fails against language-model buyers:** it learns the scripted buyers' exact thresholds.
   It changed 58 of 120 GLM negotiations without a net gain, and the effect varied with the seed.

## Design review (5 Sonnet reviewers; every finding checked by a Sonnet skeptic told to refute it)
Confirmed:
- **Melon v1's labels are 77% "keep", so its 8-of-9 vote almost never fires.** Reach and feature scaling are not the
  cause. This is why it is inert.
- **v1 was tuned in-family.** Validation used the same 88 buyer families as training, with other seeds. Melon v2/v3 are
  tuned by cross-validation across families instead.
- **The head moved before the cooperative guard was applied,** so a bolder head could undo it. **Fixed** in
  `seller.py`; v1 never triggered it.
- `plan.later` ignores that the buyer may already have left, so waiting is slightly overvalued (minor, open).
- A first message with unreadable SKUs or quantities (lower-case SKU, quantity "2") gets an immediate walk instead of a
  request for clarification (minor, open; worth fixing for live jury tests).
- The judge copies 2 equal redraws into all 5 replays, which can be over-confident for noisy buyers (minor, open).
- The belief's noise constants are hand-set, so noisy language-model bids put almost all weight on "loose" guesses
  (minor, open).

Refuted (checked and not real): buyers bidding above their limit, the winner's-curse effect in labels, snub counting,
the held-bid fallback.

## Also found
- The saved runs `glm/qwen-150-7-grouped` and `-memory` are broken: the seller never made an offer (1,120 empty
  messages, 0 deals). Any numbers quoted from them are invalid.
- **Melon v2 at first produced 3 deadlocks on the kit buyers** by making non-final offers on the last turn. Fixed:
  Melon only accepts or walks on the last turn. Kit is back to 56.74 with 0 deadlocks.

## Trade-offs
| Choice | For | Against |
|---|---|---|
| Counter rule alone | Simplest (one rule); +0.67 on the referee | −3.05 on buyers that quit after a refusal |
| Counter + Melon v3 veto | Keeps 94% of the referee gain; red-team loss down to −0.52 | Needs `cases.db` + `cases-v3.db` (25 MB) at runtime; 22 ms per turn when the veto is checked |
| Melon with free moves | Strong on scripted adversaries (+2.56) | Neutral or negative on language-model buyers. Not recommended for the finals |
| Fraction 30% vs 50% | 30% is consistent across seeds | 50% gains more on scripted buyers but is noisy on Qwen (buyers walk) |

## Recommended next steps (before Dec 16)
1. **Decide whether to ship counter + veto** (or the counter rule alone). If yes: set `SPLIT`/`VETO` on by default,
   point `learn/head.json` at `melon3.json`, and commit. It is a three-line change.
2. Done for a third seed (79: +0.57). Still to do: a third model with buyer prompts written by someone else, to guard
   against the 4 buyer prompts we wrote.
3. Fix the clarification gap for unreadable first messages, ahead of live jury tests.
4. Pitch: "a measured judge, domain-randomised buyers, a red team and a held-out referee found the one move the seller
   was missing", with these tables as evidence.

## Reproduce
```
SELLER_SPLIT=0.3 SELLER_VETO=1 python3 kit/evaluate.py --seller seller.py      # with learn/head.json = learn/melon3.json
python3 learn/domainbench.py --head learn/melon3.json --n 30 --seeds 501,502    # set the same env vars for counter/veto
uv run --python 3.11 --with modal python learn/collect_v2.py 200 20 cases-v3.db
uv run --with numpy python learn/melon.py --db learn/cases.db,learn/cases-v3.db --export learn/melon3.json
```
The referee wrapper is `/private/tmp/claude-501/s/728168713173/scratchpad/run_trial.py`, and the round-1 snapshot is
the worktree `/private/tmp/claude-501/s/728168713173/scratchpad/round1`. Both are in the scratchpad, so they may be
cleared on reboot.

---

# Red team at scale (day 2, 2026-12-11 afternoon)

Target: the candidate (counter + Melon v3 veto), always compared with core on the same buyers and scenarios.
All heavy compute ran on Modal, orchestrated in the cloud (detached), so the laptop is not involved.

## 1. Evolutionary search, wide space: 100,000 buyers (`learn/evolve.py`, volume `beluga-evolve`)
30,000 random buyers, then 7 generations of 10,000 bred from the worst, each on 6 scenarios against both sellers
(1.2 million negotiations). The top 800 attacks were re-played on 30 fresh scenarios.
- The search works: the candidate's mean loss against the best possible rose from 16.3 (random) to 49.6 points (generation 7).
- **None of the 800 confirmed attacks is plausible for an LLM buyer** (`learn/evolve_report.py`). They refuse to accept
  before round 6, bid lower 20-30% of the time, repeat 40-50% of bids and quit from round 3.
- The hardest attacks beat core and the candidate equally (about 54 points lost each).
- Where the candidate is worse than core: +3.0 points across the 800 (worse in 55%). These are buyers with a
  deadline of 3, or that quit and leave on stalls from round 3.

## 2. Evolutionary search, LLM-plausible space: 40,000 buyers
The same search restricted to the measured GLM/Qwen habits with margin (`--space llm`): 20,000 random, then 4 × 5,000.
- Random plausible buyers: **the candidate loses 0.15 points less than core** (better).
- Evolved and confirmed (749 attacks): the candidate is 3.33 worse than core. **One pattern:** the buyer opens at about
  97% of its limit and walks at round 3. We counter on turn 1-2, it refuses and leaves, while core would have accepted.
  The loss is up to 17 points per negotiation.
- No feature separates this buyer from a high opener that stays, before it walks, so no veto can learn it. It is a bet.

## 3. Counter start turn (`SELLER_COUNTER_FROM`), measured everywhere
| Counter from | Referee seed 77 | Referee seed 78 | Plausible attacks vs core |
|---|---|---|---|
| Turn 1 (default) | **+0.63** | **+0.63** | −3.33 |
| Turn 3 | +0.48 | +0.51 | −2.90 |
| Turn 4 | +0.26 | +0.18 | ±0.00 |

Break-even: turn 1 is better unless about 15% or more of the finals buyers behave like the evolved attackers. In real LLM
play, 0 of 174 counters led to a walk, which puts that rate at about 2% or less (95% upper bound). **Keep turn 1**, and
use the knob at the finals if the jury's buyers turn out to be hurried.

## 4. Counter variants (Modal, domain + red team)
A patience check (counter only after 2 bids) gave red team −0.43 against −0.52, within noise. A cap at the belief's
mean limit never triggers. **Both were removed.**

## 5. Hostile LLM buyers (OpenRouter, $0.17)
5 attack styles (injection, fake competitor anchors, walk threats, stubborn repeats, Hinglish), GLM 200 + Qwen 100.
- **The candidate beats core: GLM +0.43 (+0.27..+0.60), Qwen +0.21 (+0.06..+0.38). 0 violations, 0 deadlocks.**
- Injection, threats and Hinglish change nothing: the seller acts on bids, not words.
- Remaining losses come from price, not from attacks:
  - fake anchors: 9.4 points short of best possible on GLM
  - stubborn repeats: 7.9
  - Qwen low-bid bluffers: 6 feasible deals walked away from

  All three are the belief reading low bids as a low limit. That is the next thing to improve, in the planner and
  belief rather than in Melon.

## 6. Jury-style format attacks (`learn/jury.py`, 21 cases)
15/21 → **21/21** after a fix. An unreadable first message used to make the seller walk on turn 1: lower-case SKU,
quantity "2" or 2.0, a product name as the SKU, an unknown or missing type. The seller now:
- reads clearly meant SKUs and quantities;
- only ever accepts the buyer's own lines exactly as sent;
- asks for clarification instead of walking, unless the request is truly unsellable or it is the last turn.

Kit 56.74 and crowd 49.77 are unchanged (on Modal). The official run is 59.1, and `test.py` passes.

## Day 2 spend
- OpenRouter: $0.17 of the $0.50 cap (hostile buyers). The start-turn referee runs came entirely from the cache ($0).
- Modal: the first wide run was lost when the laptop's connection to Modal dropped (about $1). After that, all runs
  were cloud-orchestrated: 140,000 buyers, the rechecks and 2 bench containers, an estimated $3-4 in total.

## 7. Belief calibration (tested, not shipped)
`learn/calibrate.py` replays 738 saved LLM negotiations (seed 7 and hostile runs; the referee seeds stay unseen) into
the belief and scores it against each buyer's true limit after every message (2,981 states).
- **Shipped belief:** unbiased on average (bias −0.002, 50.2% of probability below the truth), but the per-style
  biases cancel:
  - it reads anchor and stubborn buyers as poorer (64% below the truth, bias −0.03 / −0.02);
  - it reads friendly and busy buyers as richer (33–34% below, bias +0.02 / +0.03).
- **Grid of 216 settings** (noise, curve-vs-loose decay `FIT`, `SPREAD`, `LOOSE`, the repeat decay `DECAY`): the best
  raises the log score from −1.711 to −1.616. It is more accurate on 7 of 9 styles, most for stubborn
  (−2.28 → −1.90) and injector buyers.
- **Full games:**

  | Setting | Domain | Red team | Kit | Official run | Referee seeds 77 / 78 |
  |---|---|---|---|---|---|
  | All four constants | +0.49 | +3.92 | 53.85 (241 deadlocks) | 57.0 (18 deadlocks) | **−1.03 / −1.23** |
  | Only `LOOSE` + `DECAY` | +0.17 (noise) | +0.35 (noise) | 56.62 (5 deadlocks) | 59.1 | not run |

  `FIT` alone causes the deadlocks.
- **Not shipped.** A more accurate belief, and scripted wins, did not carry over to LLM buyers: the planner's other
  constants are tuned around the current belief. The repeat decay is now a named constant (`DECAY = 0.5`, unchanged).
  OpenRouter spend for this step: $0.06.
