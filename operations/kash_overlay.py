"""Research-only Kash weighting inside the existing PI overlay."""
from datetime import datetime, timedelta
from math import fsum, isfinite, log
import re

WEIGHTS = (0, .025, .05, .10)


def _clock(value):
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise ValueError('Kash timestamps require timezone')
    return stamp


def contributions(race, rows, config):
    """Return logit terms only for an attested, complete Betfair WIN field."""
    weight = config['weight']
    mode = config.get('mode', 'pool')
    if isinstance(weight, bool) or weight not in WEIGHTS or mode not in ('pool', 'market_residual'):
        raise ValueError('Invalid Kash research configuration')
    evidence = race.get('pi_kash_evidence')
    if not weight or not isinstance(evidence, dict) or evidence.get('verified') is not True:
        return {}
    try:
        if (race['country'] != 'AU' or evidence['source'] != 'BETFAIR_KASH_PUBLIC'
                or not re.fullmatch(r'1\.[0-9]+', race['betfair_win_market_id'])
                or evidence['market_id'] != race['betfair_win_market_id']
                or not re.fullmatch(r'[0-9a-f]{64}', evidence['source_sha256'])):
            return {}
        published, observed, captured, jump = map(_clock, (evidence['published_at'],
            evidence['observed_at'], race['captured_at'], race['scheduled_start']))
        if not (published <= observed < captured < jump - timedelta(minutes=1)
                and timedelta(0) <= captured - published <= timedelta(seconds=config['max_age_seconds'])):
            return {}
        numbers = [str(r['number']) for r in rows]
        crosswalk = race['betfair_selection_ids']
        ids = [crosswalk[n] for n in numbers]
        supplied = {r['selection_id']: r['rated_price'] for r in evidence['runners']}
        if (len(ids) != len(set(ids)) or set(numbers) != set(crosswalk)
                or any(not isinstance(i, str) or not i.isascii() or not i.isdigit() for i in ids)
                or len(supplied) != len(evidence['runners']) or set(ids) != set(supplied)):
            return {}
        prices = [supplied[i] for i in ids]
        if any(type(v) not in (int, float) or not isfinite(v) or v <= 1 for v in prices):
            return {}
        rated = [1 / price for price in prices]
        if mode == 'market_residual':
            if any(r['odds'] <= 1 for r in rows):
                return {}
            reference = [1 / r['odds'] for r in rows]
            total_reference = fsum(reference)
        else:
            reference = [r['probability'] for r in rows]
            total_reference = 1
        total_rated = fsum(rated)
        return {number: weight * (log(k / total_rated) - log(p / total_reference))
                for number, k, p in zip(numbers, rated, reference, strict=True)}
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        return {}
