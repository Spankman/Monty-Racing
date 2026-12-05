"""Requested meeting vs provider venue names.

Providers sometimes prefix a sponsor ("Tab Park Gold Coast", "Sportsbet Ballarat"). A request for
"Gold Coast" must find that meeting. Matching is on whole words at the END of the name only, and an
exact name always wins over a sponsored one, so "Gold Coast" never matches "Gold Coast Polytrack".
"""
import re


def normal(name):
    return ' '.join(re.sub(r"[^a-z0-9' ]+", ' ', str(name or '').casefold()).split())


def same_meeting(requested, venue):
    a, b = normal(requested), normal(venue)
    if not a or not b:
        return False
    return a == b or b.endswith(' ' + a) or a.endswith(' ' + b)


def matching(requested, venues):
    """Venues naming the requested meeting: exact matches if any, otherwise sponsored-name matches."""
    venues = list(venues)
    exact = [v for v in venues if normal(v) == normal(requested)]
    return exact or [v for v in venues if same_meeting(requested, v)]
