"""Owner-approved default publication policy, effective by Queensland racing date."""
EFFECTIVE_DATE = '2026-12-13'
HEADLINE = 'SWEET SPOT & ROUGHIES'


def active(day):
    return bool(day and day >= EFFECTIVE_DATE)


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
