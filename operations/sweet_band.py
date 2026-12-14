"""Owner 15 Dec 2026 09:32: the $6–$7.99 price band is a 5% FORM FACTOR in the V6 rating, alongside the 10% expert
tips: rating = 85% V6 (market + form) + 10% tip share + 5% band share. Live from 16 Dec.

Band share: the 5% is split equally among the race's runners priced $6.00–$7.99 (none in band: no band factor,
and V6 keeps that 5%). Applied together with the tips in operations/tips_blend.apply, so best bets, Sweet Spot
and roughies all use the same rating. V7 is unchanged. Switch off with "weight": 0 in sweet_band_policy.json.
"""
import json
from pathlib import Path

POLICY = Path(__file__).with_name('sweet_band_policy.json')


def policy():
    try:
        return json.loads(POLICY.read_text())
    except (OSError, ValueError):
        return dict(weight=0.0, low=6.0, high=8.0)


def in_band(odds, rule=None):
    rule = rule or policy()
    return isinstance(odds, (int, float)) and rule.get('low', 6.0) <= odds < rule.get('high', 8.0)


def weight_for(day):
    rule = policy()
    if str(day or '') < rule.get('active_from', '9999'):
        return 0.0
    return float(rule.get('weight') or 0.0)


def shares(ranked, rule=None):
    """{number: band share} summing to 1 over in-band runners, or {} if none."""
    band = [r for r in ranked if in_band(r.get('odds'), rule)]
    return {int(r['number']): 1 / len(band) for r in band} if band else {}
