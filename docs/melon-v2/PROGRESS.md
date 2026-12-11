# Melon v2: overnight progress log

Started 2026-12-11 04:57 IST. Baseline: `docs/baseline-v2.md`. Report for the morning: `docs/melon-v2/REPORT.md`.

## Budget and limits
- OpenRouter: $1.00 for this session. Ledger `.cache/spent` was 0.4187 at the start.
  The referee wrapper is `/private/tmp/claude-501/s/728168713173/scratchpad/run_trial.py` (reads `cap.txt`; reset it to ledger + remaining budget before a run).
- Modal: the active profile. CPU judging only.
- Local: at most 4 worker processes.

## Plan
1. [x] Baseline snapshot: `docs/baseline-v2.md`
2. [x] Design-review workflow (5 Sonnet finders + 14 Sonnet skeptics): result in the task output and the workflow journal
3. [x] Language-model buyer habits: `learn/habits.py` → `docs/melon-v2/habits.txt`
4. [x] `forge/domain.py`: one engine, 36 archetypes + the base (37), settings drawn per negotiation
5. [x] Red team `learn/redteam.py` → `forge/redteam.json` + `forge/redteam.py` (24 families)
6. [x] Modal judging `learn/collect_v2.py` → `learn/cases-v2.db` (16,376 judged turns)
7. [x] Melon v2: `learn/melon.py` (trainer, family cross-validation, 5% losing-pick limit) → `learn/melon.json`; runtime `head.Melon`
8. [x] Benchmarks: kit, crowd, domain, red team, and the referee (GLM 120 + Qwen 60, seed 77), Melon v2 vs core
9. [x] Report

## Log
- 04:57 Cron check-ins set (every 15 min until 06:52, final report at 07:13).
- Baseline written. Crowd bench: ours 49.77, example 45.83, best 58.90; hurried 37.24 is the weakest.
- Referee breakdown: every feasible GLM negotiation closed (82/82), Qwen 41/42; all points lost are price. 68 of 82 GLM deals close by
  us accepting the buyer's bid, at 95-98% of its limit.
- Saved runs `glm-150-7-grouped/memory` and `qwen-150-7-grouped/memory` are broken (seller never offered); excluded from habits.
- Domain bench (core, 30 x 2 seeds per archetype): 61.12 vs best 68.67. Weakest: Underpayer 36.96, TightSqueeze 45.74,
  RandomEverything 52.56, Hurried 53.13, HoldOut 55.29.
- Red team v1 found unsellable buyers (wait > deadline): fixed in the engine. Red team v2: 400 buyers, mean 14.95 points lost,
  worst 58.94. The worst buyers will not accept before round 5-6 but leave when the price stalls.
- Guard fix in seller.py: the head can no longer override the cooperative guard. test.py 7/7, official score 59.1 unchanged.
- Melon v2 dry run on the old library only: family-CV gain +0.0117, held-out +0.0058 (v1 +0.0000), but acts on 67% of turns, losing 14%.
  Added a 5% losing-pick limit to tuning.
- Melon v2 trained (family CV, max 5% losing picks): k 40, z 1.5, margin 0, 29 features. CV gain +0.0077/turn (acts 23%, lost 4.1%);
  held-out +0.0006 (domain held-out -0.0006, old held-out +0.0037). Runtime 22 ms per pick, loads in 1.1 s.
- Melon v2 vs core, full games: domain +0.38 (+0.10..+0.67), held-out archetypes +0.34 (-0.16..+0.84), red team +2.55 (+1.48..+3.67);
  kit 56.74 (0 deadlocks after the last-turn rule; 3 before), crowd 49.69 vs 49.77, official 59.1.
- Referee seed 77, Melon v2 vs core: GLM -0.35 (-0.90..+0.18), Qwen +0.76 (-0.90..+3.15), pooled +0.02. Changed 58/120 and 30/60 games.
- Structural finding: when the buyer's bid is acceptable, the allowed moves exclude hold, so no head can learn to counter above an
  acceptable bid, the one lever against LLM buyers (68/82 GLM deals close by us accepting their bid at 95-98% of the limit).
- Counter-once rule (SELLER_SPLIT env, seller.py): domain 0.15 +0.37, 0.2 +0.47, 0.3 +0.65, 0.5 +0.75; red team at 0.3: -3.05.
  Referee seed 77: 0.3 pooled +0.67 (+0.46..+0.89) [GLM +0.77, Qwen +0.47]; 0.5 pooled +0.39 (-0.89..+1.34).
- Combo (Melon v2 + split 0.3): domain +0.60 (+0.32..+0.89), held-out archetypes +0.52 (+0.02..+1.03), red team +1.76 (+0.60..+2.98).
- Running: combo on referee seed 77; core, split 0.3 and combo on fresh referee seed 78 (learn/head.json temporarily = melon.json;
  restore from .cache/head-v1.json if the run dies). OpenRouter spent this session so far: $0.021.
- Referee results (pooled GLM 120 + Qwen 60 vs core, paired):
  seed 77: split 0.3 +0.67 (+0.46..+0.89); combo +0.14 (-0.56..+1.04); Melon v2 +0.02 (-0.67..+0.91).
  seed 78 (fresh): split 0.3 +0.67 (+0.45..+0.91) [GLM 57.35->58.11, Qwen 52.22->52.71]; combo -0.88 (-2.39..+0.47).
  Seed 78 baseline: core GLM 57.35, Qwen 52.22; example GLM 53.64; best possible GLM 63.67, Qwen 60.76.
- Counter rule regressions (SELLER_SPLIT=0.3): test.py 7/7, official 59.1, kit 56.74, crowd 49.75 (was 49.77).
- Counter is now move 11 in the action space (seller._counter, head.NAMES "counter"); SELLER_SPLIT=0.3 reproduces the tested
  rule exactly (2220/2220 identical). Re-judging with move 11 on Modal → learn/cases-v3.db (running). OpenRouter spent: $0.109.
- Melon v3 (with counter move 11, cases-v3.db): CV +0.0077 (acts 16%, lost 3.9%), held-out +0.0006. Counter gain measured:
  domain +0.038 (359 better / 3 worse of 392), red team -0.147 (43 / 135 of 305).
- Full games vs core: Melon v3 domain +0.39, held-out archetypes +0.54 (+0.12..+1.08), red +2.56; veto (counter + Melon v3 veto)
  domain +0.63, held-out +0.68, red -0.52 (-1.01..-0.11).
- Referee: veto +0.63 on seed 77 (+0.45..+0.82) and seed 78 (+0.40..+0.86); Melon v3 alone -0.18 and -0.68 (not significant).
- Veto setup: test.py 7/7, official 59.1, kit 56.74, crowd 49.71. learn/head.json restored to v1.
- 174 counters to LLM buyers on both seeds: 63 accepted outright, 111 countered higher, 174 deals, 0 walks.
- OpenRouter spent this session: $0.124 (ledger 0.5427).
- 06:45 Report written: docs/melon-v2/REPORT.md. Plan step 8 and 9 done.
- Third referee seed 79: veto +0.57 pooled (+0.38..+0.78) [GLM 54.58->55.23, Qwen 54.10->54.51]. OpenRouter total this session $0.204.
- Remaining cron check-ins cancelled: work complete.
