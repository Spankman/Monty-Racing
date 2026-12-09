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


# Racecourse names that differ from the venue name the price board uses (8 Dec 2026: acceptances
# listed "Ladbrokes Cannon Park" while the board priced the same races as "Cairns"). Used only to
# PROPOSE a pairing; puntersedge_adapter.resolve_sponsored_meetings still requires matching runners.
COURSE_VENUES = {
    'cannon park': 'cairns', 'cluden park': 'townsville', 'callaghan park': 'rockhampton',
    'clifford park': 'toowoomba', 'ladbrokes park': 'sandown', 'ladbrokes park lakeside': 'sandown',
    'ladbrokes park hillside': 'sandown', 'mackay turf club': 'mackay', 'ellerslie': 'ellerslie',
}


def course_venue(name):
    """The board venue for a sponsored racecourse name, if a known course name ends it."""
    n = normal(name)
    for course, venue in sorted(COURSE_VENUES.items(), key=lambda kv: -len(kv[0])):
        if n == course or n.endswith(' ' + course):
            return venue
    return None


def restricted_tag(race_class):
    """Owner 9 Dec (option 2): maidens and 2yo races are on the slip, labelled so the owner can skip them."""
    import re
    c = str(race_class or '').lower()
    if 'maiden' in c or re.search(r'\bmdn\b', c):
        return 'MAIDEN'
    if re.search(r'\b2\s*-?\s*y(?:ear)?[\s-]*o(?:ld)?\b|two year old', c):
        return '2YO'
    return ''


SMALL_FIELD = 7


def race_tags(race_class, field_size=None):
    """Slip labels (owner 9 Dec): MAIDEN / 2YO, and SMALL FIELD when 7 or fewer runners take part."""
    tags = [restricted_tag(race_class)]
    if isinstance(field_size, int) and 0 < field_size <= SMALL_FIELD:
        tags.append(f'SMALL FIELD ({field_size})')
    return [t for t in tags if t]


def covers_every_order(bet_type, legs, field_size):
    """A boxed trifecta / first four whose legs are the whole field covers every finishing order (owner 9 Dec:
    show it IN ORDER instead, Monty's ranked order). Quinellas are unordered and never change."""
    return (str(bet_type or '').upper() in ('TRIFECTA BOXED', 'FIRST FOUR BOXED')
            and isinstance(field_size, int) and field_size > 0 and legs >= field_size)
