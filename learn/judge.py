"""Measure the best seller move at each turn of one negotiation.

    python3 learn/judge.py forge.exploit.LastRoundSqueeze 21 neg-014

Every allowed move is forced at that turn and the rest is played by the planner. The buyer's
random choices after that turn are redrawn REPLAYS times, the same way for every move, so moves
are compared on the same futures. Scores are the kit's own score_one.
"""
import importlib
import inspect
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "kit")]
import buyers
import crowd
from evaluate import score_one
from harness import load_policy, load_store, run_negotiation
from seller import ACTIONS, Seller

REPLAYS, GAIN, WINS, CLEAR = 5, 0.05, 4, 0.02
GENTLE = (9, 1, 2, 6, 3, 4, 5, 10, 7, 8)


class Steered(Seller):
    def __init__(self, store, policy, turn=None, action=None, redraw=None):
        super().__init__(store, policy)
        self.force, self.redraw, self.seen, self.buyer = (turn, action), redraw, [], None

    def steer(self, state, allowed):
        self.seen.append((self.turn, state, allowed))
        if self.turn != self.force[0]:
            return None
        if self.redraw is not None:
            self.buyer.rng.seed(self.redraw)
        return self.force[1] if self.force[1] in allowed else None


def families():
    from forge.base import Wild
    out = {f"kit.{k}": v for k, v in buyers.BUYERS.items()}
    out.update({f"crowd.{k}": v for k, v in crowd.BUYERS.items()})
    for path in sorted((ROOT / "forge").glob("*.py")):
        if path.stem in ("__init__", "base", "check", "score"):
            continue
        module = importlib.import_module(f"forge.{path.stem}")
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, Wild) and cls is not Wild and cls.__module__ == module.__name__:
                out[f"{path.stem}.{name}"] = cls
    return out


def find(name):
    group, label = name.split(".")
    if group == "kit":
        return buyers.BUYERS[label]
    if group == "crowd":
        return crowd.BUYERS[label]
    return getattr(importlib.import_module(f"forge.{group}"), label)


def cases(name, seed, n):
    cls = find(name)
    return cls, buyers.make_scenarios(load_store(), load_policy(), n, seed, {name.split(".")[1]: cls})


def play(case, cls, store, policy, turn=None, action=None, redraw=None):
    seller = Steered(store, policy, turn, action, redraw)
    seller.buyer = cls(case, store, random.Random(case["seed"]))
    result = run_negotiation(seller, seller.buyer, store, policy, case["id"])
    return score_one(result, case, store, policy)["score"], seller.seen, result


def verdict(scores):
    """scores: {action: [score per replay]}. Returns (label, gains): the gentlest move that clearly and
    reliably beats the planner and is within CLEAR of the best such move; 0 when no move beats the
    planner; None when it is unclear."""
    base = scores[0]
    gains = {a: sum(x - b for x, b in zip(v, base)) / len(v) for a, v in scores.items()}
    wins = {a: sum(x > b for x, b in zip(v, base)) for a, v in scores.items()}
    good = [a for a in GENTLE if a in gains and gains[a] >= GAIN and wins[a] >= WINS]
    if good:
        best = max(gains[a] for a in good)
        return next(a for a in good if gains[a] >= best - CLEAR), gains
    if all(g <= 0.01 for a, g in gains.items() if a):
        return 0, gains
    return None, gains


def replay(case, cls, store, policy, turn, allowed):
    """Scores per move over the redrawn futures. Stops early where the answer cannot change: a buyer
    whose futures all match after two redraws is treated as fixed, and a move that has already
    failed to win often enough, and is not ahead on average, is not replayed further."""
    scores = {a: [play(case, cls, store, policy, turn, a, k)[0] for k in range(2)] for a in allowed}
    if all(v[0] == v[1] for v in scores.values()):
        return {a: v * (REPLAYS // 2) + v[:REPLAYS % 2] for a, v in scores.items()}
    for k in range(2, REPLAYS):
        scores[0].append(play(case, cls, store, policy, turn, 0, k)[0])
        for a in allowed:
            v = scores[a]
            if a and len(v) == k:
                misses = sum(x <= b for x, b in zip(v, scores[0]))
                if misses <= REPLAYS - WINS or sum(x - b for x, b in zip(v, scores[0])) > 0:
                    v.append(play(case, cls, store, policy, turn, a, k)[0])
    return scores


def judge(case, cls, store, policy, turns=None):
    _, seen, result = play(case, cls, store, policy)
    out = []
    for turn, state, allowed in seen:
        if turns and turn not in turns:
            continue
        scores = replay(case, cls, store, policy, turn, allowed)
        label, gains = verdict(scores)
        out.append((turn, state, allowed, label, gains, scores))
    return result, out


def show(name, seed, neg):
    store, policy = load_store(), load_policy()
    cls, all_cases = cases(name, seed, int(neg.split("-")[1]) + 1)
    case = next(c for c in all_cases if c["id"] == neg)
    result, rows = judge(case, cls, store, policy)
    base = play(case, cls, store, policy)[0]
    print(f"{name} seed {seed} {neg}: ended {result['ended']}, score {base:.3f}")
    for m in result["transcript"]:
        items = [f"{i.get('sku')}x{i.get('qty')}@{i.get('unit_price')}" for i in m.get("items") or [] if isinstance(i, dict)]
        print(f"  r{m.get('round', 0):<2} {m['from']:6} {m['type']:9} {' '.join(items)}")
    names = {i: a for i, a in enumerate(ACTIONS)}
    for turn, _, allowed, label, gains, _ in rows:
        tag = "UNCLEAR" if label is None else "KEEP plan" if label == 0 else f"SHOULD {names[label]}"
        moves = "  ".join(f"{names[a]} {gains[a]:+.2f}" for a in allowed if a)
        print(f"  turn {turn:2}: {tag:16} | {moves}")


if __name__ == "__main__":
    show(sys.argv[1], int(sys.argv[2]), sys.argv[3])
