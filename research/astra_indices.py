"""Offline research only. Caller certifies identities, roster and complete start history."""
from dataclasses import dataclass
from datetime import date
from math import exp, isfinite, log
from fractions import Fraction


@dataclass(frozen=True)
class Start:
    day: date
    known: date | None
    rank: int
    starters: int
    official_completed: bool = False


def features(day, roster, history, *, verified=False):
    return feature_controls(day, roster, history, verified=verified)[0]


def feature_controls(day, roster, history, *, verified=False):
    if not verified or not 2020 <= day.year <= 2022:
        raise ValueError("unverified or outside development")
    if len(roster) < 2 or len(set(roster)) != len(roster) or set(roster) != set(history):
        raise ValueError("roster mismatch")
    levels, latest, changes, scores = {}, {}, {}, {}
    for horse in roster:
        rows = sorted(history[horse], key=lambda x: x.day)
        if any(not 2020 <= x.day.year or x.day >= day for x in rows):
            raise ValueError("history outside permitted dates")
        recent = [x for x in rows if (day - x.day).days <= 365]
        if len(recent) < 4 or len(set(x.day for x in recent)) != len(recent):
            raise ValueError("insufficient or ambiguous history")
        values = []
        for x in recent[-4:]:
            if ((x.official_completed is not True and (not x.known or not x.day <= x.known < day))
                    or type(x.rank) is not int
                    or type(x.starters) is not int or not 1 <= x.rank <= x.starters
                    or x.starters < 2):
                raise ValueError("unknown or invalid result")
            values.append(Fraction(x.starters - x.rank, x.starters - 1))
        level = sum(values) / 4
        change = (sum(values[2:]) - sum(values[:2])) / 2
        levels[horse], changes[horse] = float(level), float(change)
        latest[horse] = float(sum(values[2:]) / 2)
        scores[horse] = (level + change) / 2
    first, second = sorted(scores, key=scores.get, reverse=True)[:2]
    gap = float(scores[first] - scores[second])
    return (levels, changes, first if gap else None, 100 * gap), latest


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



def comparator_forecasts(frozen, latest_two, bsp):
    """Predeclared development contrasts on exactly the same full field."""
    level, change, _, _ = frozen
    if set(latest_two) != set(level) or set(bsp) != set(level):
        raise ValueError("Comparator roster mismatch")
    output = benchmarks(frozen, bsp)
    leader = frozen[2]
    fixed = {h: p * exp(.10 if h == leader else 0) for h, p in output['market'].items()}
    total = sum(fixed.values())
    output['fixed_leader'] = {h: w / total for h, w in fixed.items()}
    if any(not isfinite(value) or not 0 <= value <= 1 for value in latest_two.values()):
        raise ValueError("Invalid latest-two strength")
    scores = {'four_starts': level, 'latest_two': latest_two,
              'four_plus_momentum': {h: level[h] + change[h] for h in level}}
    for name, values in scores.items():
        weights = {h: exp(value) for h, value in values.items()}
        total = sum(weights.values())
        output['form_' + name] = {h: weight / total for h, weight in weights.items()}
        if name == 'latest_two':
            weights = {h: weight * output['market'][h] for h, weight in weights.items()}
            market_total = sum(weights.values())
            output['market_latest_two'] = {h: weight / market_total for h, weight in weights.items()}
    return output


def predictability_controls(frozen, bsp, *, race_class, benchmark_grade, meeting_tier,
                            lightly_raced_count, track_condition=None, distance=None):
    """A2 evaluation covariates; the registered gap remains a separation score."""
    _, _, leader, index = frozen
    market = benchmarks(frozen, bsp)['market']
    if lightly_raced_count is not None and (
            type(lightly_raced_count) is not int or not 0 <= lightly_raced_count <= len(market)):
        raise ValueError("Invalid lightly raced runner count")
    concentration = max(0.0, 1 + sum(p * log(p) for p in market.values()) / log(len(market)))
    return dict(index=index, form_leader=leader, market_probability=market.get(leader),
                field_size=len(market), market_concentration=concentration,
                race_class=race_class, benchmark_grade=benchmark_grade, meeting_tier=meeting_tier,
                lightly_raced_fraction=None if lightly_raced_count is None else lightly_raced_count / len(market),
                light_history_missing=lightly_raced_count is None, track_condition=track_condition,
                distance_bin=(distance // 200) * 200 if type(distance) is int and distance > 0 else None)


def place_momentum(starts):
    """Separate four-start Plan B. Inputs are ordered, admitted prior starts only."""
    if len(starts) != 4:
        return None
    scores = []
    for row in starts:
        placed, size = row.get('placed'), row.get('starters')
        if (row.get('three_place_verified') is not True or type(placed) is not bool
                or row.get('starters_verified') is not True or type(size) is not int or size <= 3
                or row.get('standard_distinct_places_verified') is not True):
            return None
        scores.append(int(placed) - 3 / size)
    return (sum(scores[2:]) - sum(scores[:2])) / 2
