from bisect import bisect_left
from itertools import accumulate

GRID = 60
DEADLOCK = 0.25
KNOWN = 4
HOLDS = 0.9
STALL = 0.03
MOVE = 0.04
BLUR = 0.85


def later(belief, g, turn, share):
    alive, best, total, room = 1.0, (0.0, 0.0), 0.0, max(1e-9, 1 - share)
    for t in range(turn + 1, belief.rounds + 1):
        level = (belief.ceiling(g, t) - share) / room
        chance = alive * belief.says_yes(g, t)
        if level >= 0:
            if g.deadline is None:
                total += chance
                best = BLUR * total, min(1.0, level)
                alive -= chance
            else:
                clear = 1.0 if t >= KNOWN else BLUR
                if chance * clear * (1 + level) > best[0] * (1 + best[1]):
                    best = chance * clear, min(1.0, level)
        alive *= 1 - belief.leaves(g, t)
    return best[0], best[1], max(0.0, 1 - best[0])


def tails(values):
    return list(accumulate(reversed(values), initial=0.0))[::-1]


def quote(belief, guesses, turn, share, full, least, cap, held=None):
    last, room, gain = turn >= belief.rounds, max(1e-9, 1 - share), full - least
    spare = HOLDS * (least + held * gain) if held is not None and held >= 0 else 0.0
    now, after, base, tops = [], [], 0.0, []
    for g in guesses:
        chance, level, rest = (0.0, 0.0, 0.0) if last else later(belief, g, turn, share)
        rest = -DEADLOCK if last else rest * spare
        top, yes = (belief.ceiling(g, turn) - share) / room + 1e-9, belief.says_yes(g, turn)
        stay = 1 - belief.leaves(g, turn)
        now.append((top, g.weight * yes, g.weight * yes * stay * chance, g.weight * yes * stay * rest))
        after.append((level, g.weight * stay * chance))
        base += g.weight * stay * rest
        if g.weight > 0.01 and 0 <= top - 2e-9 <= cap:
            tops.append(top - 2e-9)
    now.sort()
    after.sort()
    edges, ends = [r[0] for r in now], [r[0] for r in after]
    sold, kept, lost = (tails([r[n] for r in now]) for n in (1, 2, 3))
    above, below = tails([c for _, c in after]), list(accumulate((x * c for x, c in after), initial=0.0))
    levels = {k / GRID * cap for k in range(GRID + 1)} | set(tops)
    levels |= {held} if held is not None and 0 <= held <= cap else set()
    best = None
    for x in sorted(levels, reverse=True):
        k, m = bisect_left(edges, x), bisect_left(ends, x)
        wait = base + least * above[0] + gain * (x * above[m] + below[m])
        value = least + x * gain
        bored = 0.0 if last else STALL * max(0.0, 1 - (cap - x) * room / MOVE)
        score = value * sold[k] + (1 - bored) * (wait - value * kept[k] - lost[k])
        if best is None or score > best[0] + 1e-12:
            best = score, x
    return best
