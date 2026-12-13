"""Owner-approved default publication policy, effective by Queensland racing date."""
from math import isfinite

EFFECTIVE_DATE = '2026-12-13'
MINIMUM_THREE_START = '2026-12-14'
HEADLINE = 'SWEET SPOT & ROUGHIES'


def active(day):
    return bool(day and day >= EFFECTIVE_DATE)


CONFIDENCE_LEGEND = '↑ stronger · → standard · ↓ weaker'
CONFIDENCE_LEVELS = (('↑', 'stronger'), ('→', 'standard'), ('↓', 'weaker'))


def minimum_three_active(day):
    return bool(day and day >= MINIMUM_THREE_START)


def confidence_arrow(kind, row):
    qualification = row.get('qualification')
    if qualification == 'STANDARD':
        return '↑'
    if qualification == 'RELAXED':
        if kind == 'sweet_spot':
            return '→'
        ev = row.get('numerical_expected_value')
        if type(ev) in (int, float) and isfinite(ev):
            if ev > 0:
                return '→'
            if ev < 0:
                return '↓'
    return ''


def board_coverage(summary):
    count = ((summary or {}).get('v6') or {}).get('races')
    if type(count) is int and count >= 0:
        return f'{count} races assessed by V6 for this slip'
    return ''


def win_only(result):
    """Project a saved assessment as WIN while retaining its full model rankings."""
    result = dict(result)
    if result.get('ordered_selections'):
        result['ordered_selections'] = result['ordered_selections'][:1]
        result['progression_bet_type'] = 'WIN'
    if result.get('diagnostic_assessment'):
        result['diagnostic_assessment'] = win_only(result['diagnostic_assessment'])
    return result


def exotics_requested(request, scope):
    """An explicit command setting overrides the command that originally captured the race."""
    return request.get('exotics_requested', scope.get('exotics_requested', False))
