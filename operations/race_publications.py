"""Owner-requested individual race selections, recovered from archived pre-race publications.

A run's forecast marks a race `single_race_assessment: true` when the owner asked for that
race on its own. That flag is written at publication time, so the daily-bundle versus
individual-race classification never uses hindsight. A pick counts only when the owner-facing
slip archived with the run shows every one of its runners: V6 on the combined Smart Tipping
Slip, V7 on its research slip. Expired, blocked or empty slips publish nothing, and nothing
is reconstructed.
"""
import hashlib
import re
from pathlib import Path

LEGS = {'WIN': 1, 'QUINELLA BOXED': 2, 'TRIFECTA BOXED': 3, 'FIRST FOUR BOXED': 4}
ALIASES = {'BB': 'WIN'}  # 'BB' on the slip is a best-bet WIN.
# Command issues titled "[STAGING ONLY]" (#264, #272, 27 Nov 2026) tested delivery; their slips
# were never owner selections. The archive carries no staging flag, so the runs are listed here.
STAGING_RUNS = frozenset({'45931603064-1-264', '45931603064-1-272'})
SLIPS = {'V6': ('combined-assessments.txt',), 'V7': ('research-slip.txt', 'v7-provisional.txt')}
NOTHING_PUBLISHED = ('No current selections', 'Prices expired')


def _slip(run_dir, model, hashes=None):
    for name in SLIPS[model]:
        path = Path(run_dir) / name
        if path.is_file():
            raw = path.read_bytes()
            # A slip whose bytes no longer match the delivery receipt is not evidence of publication.
            if hashes is not None and hashes.get(name) != hashlib.sha256(raw).hexdigest():
                return None
            return raw.decode('utf-8', errors='replace')
    return None


def _shows(text, numbers):
    shown = set(re.findall(r'#(\d+)\b', text))
    return all(str(n) in shown for n in numbers)


def individual_picks(run_dir, forecast, hashes=None, *, publication_at=None):
    """Yield (model, kind, pick) for every published individual-race selection in one run.

    hashes: the receipt's {file name: sha256}; when given, each slip must match it.
    """
    if Path(run_dir).name in STAGING_RUNS:
        return
    from operations.win_strategy import active
    scope = forecast.get('request_scope') or {}
    new_strategy = active(forecast.get('date'))
    explicit = bool(scope.get('exotics_requested'))
    published = publication_at or forecast.get('generated_at')
    requested_model = (str(scope.get('command') or '').removeprefix('EXOTICS '))[:3]
    for race in (forecast or {}).get('races') or []:
        if race.get('single_race_assessment') is not True:
            continue
        if new_strategy:
            from monty_operations import timestamp
            try:
                if timestamp(published) >= timestamp(race['scheduled_start']):
                    continue
            except (TypeError, ValueError, KeyError):
                continue
        for model in ('V6', 'V7'):
            if new_strategy and requested_model in ('RM6', 'RM7') and model != 'V' + requested_model[-1]:
                continue
            m = (race.get('models') or {}).get(model) or {}
            text = _slip(run_dir, model, hashes)
            if m.get('status') != 'SCORED' or not text or any(s in text for s in NOTHING_PUBLISHED):
                continue
            bet = str(m.get('progression_bet_type') or '').upper()
            bet = ALIASES.get(bet, bet)
            if new_strategy and not explicit:
                bet = 'WIN'
            if new_strategy and explicit and bet not in LEGS.keys() - {'WIN'}:
                continue
            legs = m.get('ordered_selections') or []
            if bet in LEGS and len(legs) >= LEGS[bet]:
                chosen = legs[:LEGS[bet]]
                numbers = [int(x['number']) for x in chosen]
                if _shows(text, numbers):
                    pick = dict(meeting=race['meeting'], race=str(race['race']), qualification='PROVISIONAL',
                                odds=chosen[0].get('odds'))
                    if bet == 'WIN':
                        pick['primary_number'] = numbers[0]
                    else:
                        pick.update(assessment_type=bet, primary_number=numbers[0],
                                    selections=[dict(number=n) for n in numbers])
                    if new_strategy:
                        pick['_scorecard_source'] = 'explicit_exotic' if explicit else 'individual_win'
                        pick['_published_at'] = published
                    yield model, 'best', pick
            for roughie in ([] if new_strategy else m.get('roughies') or []):
                ruffies = text[text.find('RUFFIES'):] if 'RUFFIES' in text else ''
                if roughie.get('number') is not None and _shows(ruffies, [roughie['number']]):
                    yield model, 'roughie', dict(meeting=race['meeting'], race=str(race['race']),
                                                 number=int(roughie['number']), odds=roughie.get('odds'),
                                                 qualification='PROVISIONAL')
