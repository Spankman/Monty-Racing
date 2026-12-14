"""Owner 15 Dec 2026 09:28: the $6–$7.99 Sweet Spot band bonus goes LIVE at 5% (ChatGPT/Work's registered lead,
research/SWEET_SPOT_MATCHED_EVIDENCE_20261214.md; previously shadow only).

V6 runners priced $6.00–$7.99 get a 5% relative boost to their rating when choosing each race's Sweet Spot
runner and when ranking Sweet Spot picks and fill-ins nationally. It never changes the $4–$10 band, roughies,
V7, or anything else. Each pick it decides is tagged band_bonus so the slip and scorecard can show it.
Switch off with "weight": 0 in operations/sweet_band_policy.json.
"""
import copy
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


def boost(forecast, version='V6'):
    """A copy whose `version` runner ratings are lifted 5% inside the band (ranking only, not renormalised),
    and the set of (meeting, race) keys where that changed the race's top-rated runner."""
    rule = policy()
    weight = rule.get('weight') or 0.0
    if not weight or str(forecast.get('date') or '') < rule.get('active_from', '9999'):
        return forecast, set()
    out = copy.deepcopy(forecast)
    changed = set()
    for race in out.get('races') or []:
        model = (race.get('models') or {}).get(version) or {}
        ranked = model.get('ranked_runners') or []
        if not ranked or not all(isinstance(r.get('probability'), (int, float)) for r in ranked):
            continue
        before = max(ranked, key=lambda r: r['probability'])['number']
        lifted = False
        for row in ranked:
            if in_band(row.get('odds'), rule):
                row['probability_before_band_bonus'] = row['probability']
                row['probability'] = row['probability'] * (1 + weight)
                row['band_bonus'] = weight
                lifted = True
        if lifted:
            # Ratings now sum slightly above 1: candidate_pool requires a probability vector, so rescale. Order
            # within the race is what the bonus is for; the rescale keeps the relative lift exact.
            total = sum(r['probability'] for r in ranked)
            for row in ranked:
                row['probability'] = row['probability'] / total
            after = max(ranked, key=lambda r: r['probability'])['number']
            if str(after) != str(before):
                changed.add((str(race['meeting']), str(race['race'])))
    return out, changed
