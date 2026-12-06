"""Pure IDEA-023 feature preparation; no provider/archive I/O or outcome scoring.

Inputs are normalized, evidence-admitted records, not raw settlement cards.
Canonical horse identifiers, connection keys and publication times belong to
the upstream admission step. Missing or unverified data must stay missing.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite


def require_clock(value):
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone-aware source and decision times are required")


@dataclass(frozen=True)
class Start:
    race: str
    horse: str
    off: datetime
    published: datetime
    position: int | None  # None only for a confirmed starter who did not finish.
    jockey: str | None = None
    trainer: str | None = None
    margin: float | None = None
    distance: int | None = None
    class_value: float | None = None
    going: float | None = None
    track: str | None = None
    runner_last_600_s: float | None = None
    was_favourite: bool | None = None


@dataclass(frozen=True)
class Card:
    race: str
    horse: str
    decision: datetime
    published: datetime
    jockey: str | None = None
    trainer: str | None = None
    distance: int | None = None
    class_value: float | None = None
    going: float | None = None
    track: str | None = None
    barrier: int | None = None
    weight: float | None = None


def difference(now, before):
    if now is None or before is None:
        return None
    return now - before


class AsOfHistory:
    def __init__(self, starts):
        self.records = {k: defaultdict(list) for k in ("horse", "jockey", "trainer")}
        seen = set()
        for row in sorted(starts, key=lambda row: row.off):
            require_clock(row.off)
            require_clock(row.published)
            if not row.race or not row.horse or row.published <= row.off or (row.position is not None and row.position < 1):
                raise ValueError("Invalid settled historical start")
            identity = (row.race, row.horse)
            if identity in seen:
                raise ValueError("Duplicate historical runner")
            seen.add(identity)
            for kind, mapping in self.records.items():
                key = getattr(row, kind)
                if key:
                    mapping[key].append(row)

    def earlier(self, field, key, card, since=None):
        return [
            row for row in self.records[field].get(key, ())
            if row.race != card.race and row.off < card.decision
            and row.published <= card.decision and (since is None or row.off >= since)
        ]

    def features(self, card, *, window_days, prior_rate, prior_starts):
        require_clock(card.decision)
        require_clock(card.published)
        if not card.horse or not card.race or card.published > card.decision:
            raise ValueError("Card identity and a pre-decision version are required")
        if window_days <= 0 or not isfinite(prior_starts) or prior_starts <= 0 or not 0 <= prior_rate <= 1:
            raise ValueError("Invalid shrinkage parameters")
        previous = self.earlier("horse", card.horse, card)
        last = previous[-1] if previous else None
        # A simultaneous pair for the same horse has no verified most recent start.
        last_five = previous[-5:]
        if len({row.off for row in last_five}) != len(last_five):
            raise ValueError("Ambiguous order of recent horse starts")
        since = card.decision - timedelta(days=window_days)

        def rate(kind, key):
            history = self.earlier(kind, key, card, since)
            if not history:
                return None, 0
            wins = sum(row.position == 1 for row in history)
            return (wins + prior_starts * prior_rate) / (len(history) + prior_starts), len(history)

        jockey, jockey_n = rate("jockey", card.jockey)
        trainer, trainer_n = rate("trainer", card.trainer)
        former_jockey, _ = rate("jockey", last.jockey if last else None)
        track_distance = [
            row for row in previous
            if card.track and card.distance is not None and row.track == card.track
            and row.distance == card.distance
        ]
        seconds = last.runner_last_600_s if last else None
        blind = {
            "observed_prior_starts": len(previous) if previous else None,
            "days_since_observed_run": (card.decision - last.off).total_seconds() / 86400 if last else None,
            "distance_change": difference(card.distance, last.distance) if last else None,
            "class_change": difference(card.class_value, last.class_value) if last else None,
            "going_change": difference(card.going, last.going) if last else None,
            "jockey_win_rate": jockey, "jockey_recent_starts": jockey_n,
            "trainer_win_rate": trainer, "trainer_recent_starts": trainer_n,
            "jockey_upgrade": difference(jockey, former_jockey),
            "barrier": card.barrier, "weight": card.weight,
            "last_runner_600_metres_per_second": 600 / seconds if seconds and isfinite(seconds) and seconds > 0 else None,
            "observed_course_distance_starts": len(track_distance) if track_distance else None,
            "observed_course_distance_wins": sum(row.position == 1 for row in track_distance) if track_distance else None,
        }
        for lag in range(1, 6):
            row = previous[-lag] if len(previous) >= lag else None
            blind[f"prior_position_{lag}"] = row.position if row else None
            blind[f"prior_margin_{lag}"] = row.margin if row else None
        market_aware = {"beaten_last_observed_favourite": (
            last.was_favourite and last.position != 1
            if last and last.was_favourite is not None else None
        )}
        return blind, market_aware
