"""Offline research only. Caller certifies identities, roster and complete start history."""
from dataclasses import dataclass
from datetime import date
from math import exp, isfinite
from fractions import Fraction


@dataclass(frozen=True)
class Start:
    day: date
    known: date
    rank: int
    starters: int


def features(day, roster, history, *, verified=False):
    if not verified or not 2020 <= day.year <= 2022:
        raise ValueError("unverified or outside development")
    if len(roster) < 2 or len(set(roster)) != len(roster) or set(roster) != set(history):
        raise ValueError("roster mismatch")
    levels, changes, scores = {}, {}, {}
    for horse in roster:
        rows = sorted(history[horse], key=lambda x: x.day)
        if any(not 2020 <= x.day.year or x.day >= day for x in rows):
            raise ValueError("history outside permitted dates")
        recent = [x for x in rows if (day - x.day).days <= 365]
        if len(recent) < 4 or len(set(x.day for x in recent)) != len(recent):
            raise ValueError("insufficient or ambiguous history")
        values = []
        for x in recent[-4:]:
            if (not x.known or not x.day <= x.known < day or type(x.rank) is not int
                    or type(x.starters) is not int or not 1 <= x.rank <= x.starters
                    or x.starters < 2):
                raise ValueError("unknown or invalid result")
            values.append(Fraction(x.starters - x.rank, x.starters - 1))
        level = sum(values) / 4
        change = (sum(values[2:]) - sum(values[:2])) / 2
        levels[horse], changes[horse] = float(level), float(change)
        scores[horse] = (level + change) / 2
    first, second = sorted(scores, key=scores.get, reverse=True)[:2]
    gap = float(scores[first] - scores[second])
    return levels, changes, first if gap else None, 100 * gap


def benchmarks(frozen, bsp):
    """Evaluation only. No outcomes, market input isolated from features."""
    level, change, leader, index = frozen
    if set(bsp) != set(level) or any(not isfinite(v) or v <= 1 for v in bsp.values()):
        raise ValueError("invalid benchmark")

    def normalise(adjust):
        w = {h: exp(adjust(h)) / bsp[h] for h in level}
        total = sum(w.values())
        return {h: v / total for h, v in w.items()}

    return dict(market=normalise(lambda h: 0),
                level=normalise(level.get),
                momentum=normalise(lambda h: level[h] + change[h]),
                separation=normalise(lambda h: index / 100 if h == leader else 0))

