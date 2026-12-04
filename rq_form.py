"""Parse Racing Queensland official form guides into frozen V6 history inputs.

Input: `pdftotext -layout` text of frm_<CODE>_<YYYYMMDD>.pdf (RQ open data).
The authority lists each runner's official career record and last (up to)
five race starts, already resolved to the horse; trials are excluded.

Leakage guard: RQ regenerates guides after a meeting with that day's results.
Only starts dated strictly before the race date are used, so a later copy
can never contribute same-day or future information.

Features follow monty_v6/monty/features.py exactly, using the official last
start and career record (owner rule: verified actual starts, never exchange
substitutes). Unverifiable values stay missing rather than guessed.
"""
import math
import re
from datetime import date, datetime

RACE = re.compile(r'^(\d{1,2}) (\d{1,2}:\d{2}[AP]M) (.+?) (\d{3,4})M\s*$')
RACE_START = re.compile(r'^(\d{1,2}) (\d{1,2}:\d{2}[AP]M) (.+?)\s*$')
RACE_TAIL = re.compile(r'^(.*?)\s*(\d{3,4})M\s*$')
RUNNER = re.compile(r'^(\d{2})\. (.+?)\s{2,}\((\d+)\)\s')
CAREER = re.compile(r'Career:\s*(\d+)-(\d+)-(\d+)-(\d+)')
START = re.compile(r'^\s*([A-Z]{1,3}|\d+)-(\d+)\s+([A-Z][A-Z0-9 .]{0,6}?)\s+(\d{3,4})\s+(\S+)\s+'
                   r'(\d{1,2})/(\d{1,2})/(\d{4})\s+(.*)$')
FOOTER = re.compile(r'^(1st\.{5}|Match Ups:)')
PAGE = re.compile(r'^\d{1,2}/\d{1,2}/\d{4}\s+Page \d+ of \d+\s*$')


def is_race_meeting(text):
    """Barrier-trial guides carry no prize money and zero weights; races do."""
    return '1st: $' in text


def fold(name):
    name = re.sub(r'\(.*?\)|\(LATE:.*$', '', name.upper())
    return re.sub(r'[^A-Z0-9]', '', name)


def numeric_class(text):
    match = re.search(r'(?:BM|BENCHMARK)\s*(\d+)', str(text).upper())
    return float(match.group(1)) if match else math.nan


def parse(text):
    """Return {race_number: dict(distance_m, class_text, runners={number: ...})}."""
    races, race, runner = {}, None, None
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if PAGE.match(line.strip()):
            continue
        header = RACE.match(line)
        if not header and RACE_START.match(line) and index + 1 < len(lines):
            # Long race names wrap; the distance then ends the next line.
            tail = RACE_TAIL.match(lines[index + 1].strip())
            if tail and not RUNNER.match(lines[index + 1]):
                first = RACE_START.match(line)
                header = re.match(r'^(\d{1,2}) (\S+) (.+) (\d{3,4})$', ' '.join(
                    [first.group(1), first.group(2), (first.group(3) + ' ' + tail.group(1)).strip(), tail.group(2)]))
        if header:
            race = dict(number=int(header.group(1)), time=header.group(2), class_text=header.group(3).strip(),
                        distance_m=int(header.group(4)), runners={})
            races[race['number']] = race
            runner = None
            continue
        if race is None:
            continue
        if FOOTER.match(line.strip()):
            runner = None
            continue
        head = RUNNER.match(line)
        if head:
            runner = dict(number=str(int(head.group(1))), name=head.group(2).strip(), career=None, starts=[])
            race['runners'][runner['number']] = runner
            continue
        if runner is None:
            continue
        career = CAREER.search(line)
        if career and runner['career'] is None:
            runner['career'] = tuple(int(x) for x in career.groups())
            continue
        start = START.match(line)
        if start and not line.lstrip().startswith('Trial'):
            finish, field, venue, distance, going, d, m, y, rest = start.groups()
            # Class ends at "(Race N)" or, when the class wraps, at a wide gap.
            cls = re.split(r'\(Race|\s{3,}', rest)[0].strip()
            number = (re.search(r'\(Race\s*(\d+)\)', rest) or [None, 0])[1]
            price = re.search(r'\$(\d+(?:\.\d+)?)(F?)\s*$', line)
            runner['starts'].append(dict(
                sp=float(price.group(1)) if price else None, was_fav=bool(price and price.group(2)),
                finish=int(finish) if finish.isdigit() else None, field=int(field), venue=venue.strip(),
                distance_m=int(distance), going=going, date=date(int(y), int(m), int(d)).isoformat(),
                class_text=cls.strip(), race=int(number)))
    return races


def features(race_day, race, runner):
    """V6 feature values for one runner, plus an audit record.

    race_day: date of the target race. Starts on/after it are discarded.
    """
    day = race_day if isinstance(race_day, date) else date.fromisoformat(str(race_day))
    starts = sorted((s for s in runner['starts'] if date.fromisoformat(s['date']) < day), key=lambda s: s['date'])
    audit = dict(listed_starts=len(runner['starts']), usable_starts=len(starts), career=runner['career'], used=[])
    out = {}
    if runner['career'] is None:
        audit['blocked'] = 'career record not parsed'
        return out, audit
    career_starts, career_wins = runner['career'][:2]
    later_runs = runner['starts'][len(starts):]
    later_wins = sum(1 for s in later_runs if s['finish'] == 1)
    current_bm = numeric_class(race['class_text'])
    if math.isfinite(current_bm):
        out['benchmark_class'] = current_bm
    if starts:
        last = starts[-1]
        days = (day - date.fromisoformat(last['date'])).days
        out.update(days_since_run_log=math.log1p(min(days, 730)), resuming_60d=float(days >= 60),
                   quick_backup_7d=float(days <= 7),
                   distance_change_km=(race['distance_m'] - last['distance_m']) / 1000,
                   up_200m=float(race['distance_m'] - last['distance_m'] >= 200),
                   down_200m=float(last['distance_m'] - race['distance_m'] >= 200))
        last_bm = numeric_class(last['class_text'])
        if math.isfinite(current_bm) and math.isfinite(last_bm):
            out['benchmark_class_change'] = current_bm - last_bm
        audit['used'].append('last_start')
    # A regenerated guide may list same-day runs; its career line may or may
    # not include them. Accept whichever reading is consistent, else block.
    if len(starts) == min(5, career_starts):
        n, w = career_starts, career_wins
    elif later_runs and len(starts) == min(5, career_starts - len(later_runs)):
        n, w = career_starts - len(later_runs), career_wins - later_wins
    else:
        audit['blocked'] = 'listed starts inconsistent with career record'
        return out, audit
    out.update(observed_starts_log=math.log1p(n), observed_win_rate=(w + .5) / (n + 5))
    wins = [1.0 if s['finish'] == 1 else 0.0 for s in starts]
    if True:  # consistency above guarantees the listed starts are the latest min(5, n)
        r3, r5 = wins[-3:], wins[-5:]
        out.update(last3_win_rate=(sum(r3) + .3) / (len(r3) + 3), last5_win_rate=(sum(r5) + .5) / (len(r5) + 5))
        within = [s for s, won in zip(starts, wins) if (day - date.fromisoformat(s['date'])).days <= 365]
        # All year starts are known if fewer than five listed or the oldest listed is outside the year.
        if len(starts) < 5 or (day - date.fromisoformat(starts[0]['date'])).days > 365:
            yw = sum(1.0 for s in within if s['finish'] == 1)
            out.update(year_starts_log=math.log1p(len(within)), year_win_rate=(yw + .5) / (len(within) + 5))
    audit['used'].append('career_and_recent')
    return out, audit


def beaten_fav_step_up(race_day, race, runner):
    """1.0 if the last start (before race day) was as favourite, lost, and today is >=200 m longer; 0.0 if
    known otherwise; None if unknown (no prior start or no favourite marker)."""
    day = race_day if isinstance(race_day, date) else date.fromisoformat(str(race_day))
    prior = sorted((s for s in runner['starts'] if date.fromisoformat(s['date']) < day), key=lambda s: s['date'])
    if not prior or prior[-1].get('sp') is None:
        return None
    last = prior[-1]
    return float(bool(last.get('was_fav')) and last.get('finish') != 1 and race['distance_m'] - last['distance_m'] >= 200)
