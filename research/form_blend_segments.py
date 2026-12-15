"""Form blend venue tiers and carnival windows.

Loads research/form_blend_venues.json (stdlib only). Name matching uses
operations.meeting_names.normal and course_venue.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from operations.meeting_names import course_venue, normal

_PATH = Path(__file__).with_name("form_blend_venues.json")
with _PATH.open(encoding="utf-8") as f:
    _DATA = json.load(f)

_METRO = {normal(v) for v in _DATA["metro"]}
_PROVINCIAL = {normal(v) for v in _DATA["provincial"]}
_REMOTE_EXTRA = {normal(v) for v in _DATA["remote_extra"]}
_REMOTE_STATES = set(_DATA["remote_states"])
_CARNIVALS = _DATA["carnivals"]


def _candidates(venue: str) -> list[str]:
    n = normal(venue)
    cands = [n]
    cv = course_venue(venue)
    if cv and normal(cv) not in cands:
        cands.append(normal(cv))
    return cands


def tier(venue: str, state: str) -> str:
    """metro | provincial | country | remote.

    Listed metro/provincial first (after normal / course_venue).
    Else remote if state in remote_states or venue in remote_extra;
    otherwise country.
    """
    for cand in _candidates(venue):
        if cand in _METRO:
            return "metro"
        if cand in _PROVINCIAL:
            return "provincial"
    if state in _REMOTE_STATES or any(c in _REMOTE_EXTRA for c in _candidates(venue)):
        return "remote"
    return "country"


def carnival(state: str, dt: date) -> bool:
    """True if dt falls in any inclusive MM-DD carnival window for state.

    Windows that wrap the year (start > end, e.g. NZ 12-20 to 01-10) are handled.
    """
    windows = _CARNIVALS.get(state)
    if not windows:
        return False
    mmdd = dt.strftime("%m-%d")
    for start, end in windows:
        if start <= end:
            if start <= mmdd <= end:
                return True
        else:
            # wraps year-end
            if mmdd >= start or mmdd <= end:
                return True
    return False
