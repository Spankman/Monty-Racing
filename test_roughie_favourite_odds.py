"""Astra audit #8: a $25-$30 roughie in an open race (favourite $5+) must survive the board's slimmed pool."""
from operations.day_board import _slim
from operations.ruffies import roughie_price_ok


def test_slim_keeps_favourite_odds_for_open_race_roughie():
    row = dict(country='AU', meeting='Oakbank', race='6', number=10, horse='X', odds=27.0,
               favourite_odds=5.5, open_race_factor=1.1, ruffy_score_raw=0.2, ruffy_score=0.22)
    slim = _slim(row)
    assert slim['favourite_odds'] == 5.5
    assert roughie_price_ok(slim['odds'], '2026-12-19', slim.get('favourite_odds'))


def test_short_favourite_still_capped_at_25():
    slim = _slim(dict(meeting='M', race='1', number=1, odds=27.0, favourite_odds=3.0))
    assert not roughie_price_ok(slim['odds'], '2026-12-19', slim.get('favourite_odds'))
