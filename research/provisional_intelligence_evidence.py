"""Reproduce Provisional Intelligence signal weights from committed evidence.

Source: operations/audit/roughies_240_results/HISTORICAL_RESULTS.json (market
model strata, $10+ bands). Prices there are scheduled-off exchange proxies, so
they are used only to estimate *retrospective market miscalibration* of a
stratum; no scheduled-off price is ever used as a decision-time input.

Weight = log((W + a) / (E + a)): observed wins W versus market-expected wins E,
shrunk toward zero by a prior of `a` expected wins. Signals with no
reproducible stratum in the committed evidence get weight 0 (neutral).

Run: python3 research/provisional_intelligence_evidence.py [--write]
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'operations/audit/roughies_240_results/HISTORICAL_RESULTS.json'
OUTPUT = ROOT / 'operations/provisional_intelligence_evidence.json'
PRIOR_EXPECTED_WINS = 30.0
BANDS = ('10-20', '20-40', '40-60', '60-inf')

STRATA = {
    'class_1_2_roughie': ('class', ('CL1', 'CL2')),
    'distance_1200_1599_roughie': ('distance', ('1200-1599',)),
}
# Signals retired after later, larger evidence contradicted them.
RETIRED = {
    'class_1_2_roughie': 'RQ 12-month study (3,748 settled QLD races, Dec 2025-Dec 2026): Class 1/2 $10+ runners won '
                         '0.77x the rate of all $10+ runners vs normalised SP (CI 0.54-1.11; both halves below 1). '
                         'Contradicts the exchange estimate (1.10, CI incl. 1). Retired to neutral, PI-2026-12-03.2.',
}
# Signals measured on the RQ 12-month study (research/rq_signal_study.py, SP benchmark).
RQ_STUDY = {
    'beaten_fav_step_up': dict(wins=80, expected_wins=69.82, runners=372,
                               note='Last start favourite, lost, today >=200m longer. Exploratory; owner-approved experimental use.'),
    'exchange_discount': dict(wins=31, expected_wins=58.27, runners=2550,
                              note='Exchange (Betfair, normalised) share <= bookmaker (normalised SP) share / 1.25; QLD test days '
                                   '(research/p1_market_movement.py, #463). Expected wins vs bookmaker market. ROI -69% at SP. '
                                   'Live input uses the owner\'s Betfair key; proposed, not enabled.'),
    'drifter': dict(wins=171, expected_wins=188.49, runners=2669,
                    note='Price at SP >=1.2x opening price (981 races with opening prices; research/form_combinations_study.py). '
                         'Live input compares with Monty\'s first price today. Owner-approved experimental use 4 Dec 2026.'),
}
# Continuous signals fitted directly (weight = fitted coefficient, not a win-ratio shrink).
CONTINUOUS = {
    'favourite_longshot': dict(shrunk_log_weight=0.1342, coefficient_per_sd=0.145, sd_log_market_prob=1.0802,
                               test_gain_nats_per_race=0.00885, ci95=[0.00365, 0.01382], test_races=1045,
                               note='research/form_combinations_study.py (#454): market-offset fit of log market probability '
                                    'against normalised SP, 3,748 QLD races, last 25% of days tested once. x = log of the '
                                    'runner\'s normalised market probability; weight per unit log-probability. '
                                    'Owner-approved experimental use 4 Dec 2026.'),
}
UNREPRODUCED = {
    'moderate_favourite': 'No favourite-price stratum in committed evidence; prior exploratory figure not reproducible here.',
    'small_field': 'No field-size stratum in committed evidence.',
    'market_discrepancy': 'Reported discrepancy used scheduled-off exchange prices; no decision-time cross-book evidence committed.',
    'verified_prior_start': 'No verified as-of prior-start data in forecasts; exchange-observed starts are not verified last starts.',
}


def stratum(data, dimension, values):
    out = {}
    for cohort in ('original', 'later'):
        rows = [r for r in data[cohort]['strata'] if r['model'] == 'market'
                and r['dimension'] == dimension and r['value'] in values and r['band'] in BANDS]
        wins = sum(r['wins'] for r in rows)
        expected = sum(r['runners'] * r['mean_market_probability'] for r in rows)
        out[cohort] = dict(runners=sum(r['runners'] for r in rows), wins=wins, expected_wins=round(expected, 4))
    wins = sum(c['wins'] for c in out.values())
    expected = sum(c['expected_wins'] for c in out.values())
    ratio = wins / expected if expected else None
    # Poisson 95% approximation for the observed/expected ratio.
    low = max(0.0, (wins - 1.96 * math.sqrt(wins)) / expected) if expected else None
    high = (wins + 1.96 * math.sqrt(wins)) / expected if expected else None
    weight = math.log((wins + PRIOR_EXPECTED_WINS) / (expected + PRIOR_EXPECTED_WINS))
    return dict(cohorts=out, wins=wins, expected_wins=round(expected, 4),
                observed_to_market_ratio=round(ratio, 4) if ratio else None,
                ratio_ci95_approx=[round(low, 4), round(high, 4)] if expected else None,
                shrunk_log_weight=round(weight, 4),
                status='EXPLORATORY — CI INCLUDES 1' if low is not None and low <= 1 <= high else 'DIRECTIONAL')


def main(write=False):
    raw = SOURCE.read_bytes()
    data = json.loads(raw)
    import hashlib
    report = dict(schema='monty.provisional_intelligence.evidence.v1',
                  source=str(SOURCE.relative_to(ROOT)), source_sha256=hashlib.sha256(raw).hexdigest(),
                  source_price_type=data['price_type'], source_status=data['performance_status'],
                  prior_expected_wins=PRIOR_EXPECTED_WINS, odds_scope='$10+ runners only (bands 10-20..60-inf)',
                  signals={name: stratum(data, *spec) for name, spec in STRATA.items()},
                  unreproduced={name: dict(shrunk_log_weight=0.0, reason=reason) for name, reason in UNREPRODUCED.items()},
                  retired={name: dict(shrunk_log_weight=0.0, reason=reason) for name, reason in RETIRED.items()},
                  rq_study={name: dict(v, shrunk_log_weight=round(math.log((v['wins'] + PRIOR_EXPECTED_WINS)
                                                                         / (v['expected_wins'] + PRIOR_EXPECTED_WINS)), 4))
                            for name, v in RQ_STUDY.items()},
                  continuous=CONTINUOUS,
                  note='Bucket 1200-1599m approximates the owner-listed 1201-1600m band.')
    text = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if write:
        OUTPUT.write_text(text)
    return report, text


if __name__ == '__main__':
    print(main('--write' in sys.argv)[1])
