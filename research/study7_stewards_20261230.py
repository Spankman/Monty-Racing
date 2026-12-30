"""Study 7 · QLD stewards excuses → immediate next start, exactly as preregistered.

Prereg: research/PREREG_STEWARDS_EXCUSE_20261217.md (646799e) + Amendment 1 + Amendment 2
(research/PREREG_STEWARDS_EXCUSE_AMENDMENT2_20261230.md). Aggregates only; hosted Actions only.
"""
from collections import Counter, defaultdict
import csv
from datetime import date
import gzip
import json
import math
import os
from pathlib import Path
import re
import sys

import numpy as np

from research.form_blend_dataset import AU, horse_name, iso
import unicodedata


def norm(value):
    """Same normalisation as research.human_astra_mar_20261230.norm, without its scipy import (live jobs)."""
    return ''.join(c for c in unicodedata.normalize('NFKC', str(value or '')).casefold() if c.isalnum())

ARCHIVES = dict(betfair='8fc8d0097233b68989c785fd4980168f62d6e457', stewards='f8752db3e85bb377a875d2ac9c9e5138efa48a2f',
                ledger='389217b56db527668fbbbbd184e04106c2db5475')
FILE = re.compile(r'^ANZ_Thoroughbreds_(2020|2021|2022|2023)_(0[1-9]|1[0-2])\.csv\.gz$')
S1_CATS = {'held_up', 'checked_hampered_crowded'}
ARMS = ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7')
GAPS = (7, 3, 14)               # 7 primary (Amendment 1); 3 and 14 descriptive only
SEED, REPS = 20261217, 5000
BONF = (0.05 / 14, 1 - 0.05 / 14)
GRID = np.round(np.arange(.80, 1.3001, .01), 2)
MIN = dict(dev_flagged=500, val_flagged=200, val_days=60, val_controls=100)


def number(value):
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) else None
    except (TypeError, ValueError):
        return None


def load_betfair(folder):
    races = {}
    files = sorted(p for p in Path(folder).iterdir() if FILE.match(p.name))
    if len(files) != 48:
        raise ValueError(f'expected_48_betfair_files:{len(files)}')
    for path in files:
        with gzip.open(path, 'rt', newline='') as fh:
            for row in csv.DictReader(fh):
                if row.get('RACING_TYPE') not in (None, '', 'Thoroughbred'):
                    continue
                state = str(row.get('STATE_CODE') or '').upper()
                if state not in AU:
                    continue
                text = iso(row.get('LOCAL_MEETING_DATE'))
                if not text:
                    continue
                day = date.fromisoformat(text)
                if not 2020 <= day.year <= 2023:
                    raise ValueError('row_outside_admitted_years')
                result = str(row.get('WIN_RESULT') or '').upper()
                if result not in ('WINNER', 'LOSER'):
                    continue
                key = (day.isoformat(), norm(row['TRACK']), str(row['RACE_NO']).split('.')[0])
                race = races.setdefault(key, dict(state=state, track=row['TRACK'], runners=[]))
                race['runners'].append(dict(name=horse_name(row.get('SELECTION_NAME')),
                                            tab=str(row.get('TAB_NUMBER') or '').split('.')[0],
                                            bsp=number(row.get('WIN_BSP')), won=result == 'WINNER',
                                            placed=str(row.get('PLACE_RESULT') or '').upper() == 'WINNER'))
    return races


def load_ledger(folder):
    out = {}
    for year in (2020, 2021, 2022, 2023):
        with gzip.open(Path(folder) / f'{year}.csv.gz', 'rt', newline='') as fh:
            for row in csv.DictReader(fh):
                out[(row['date'], norm(row['meeting']), str(row['race']), str(row['number']))] = (
                    number(row.get('finish_margin')), row.get('race_class') or '')
    return out


def load_stewards(folder):
    docs = []
    for path in sorted(Path(folder).glob('*/*.json')):
        doc = json.loads(path.read_text())
        if doc.get('date') and doc.get('races') and '2020-01-01' <= doc['date'] <= '2023-12-31':
            docs.append(dict(id=f"{doc['date']}/{doc.get('meeting')}", date=doc['date'], races=doc['races']))
    return docs


def grade(text):
    text = (text or '').lower()
    m = re.search(r'\bg(?:roup)?\s*([123])\b', text)
    if m:
        return ('stakes', 5 - int(m.group(1)))
    if 'listed' in text or re.search(r'\blr\b', text):
        return ('stakes', 1)
    m = re.search(r'\b(?:bm|benchmark)\s*(\d+)', text)
    if m:
        return ('bm', int(m.group(1)))
    m = re.search(r'\b(?:class|cl)\s*(\d)\b', text)
    if m:
        return ('class', int(m.group(1)))
    return None


def flags(row):
    events = [e for e in row.get('incidents') or [] if e.get('negated') is False]
    if any(e['incident'] in S1_CATS and e.get('role') in ('cause', 'unclear') for e in events):
        return None          # ambiguous or causal interference: excluded from both arms
    return dict(S1=any(e['incident'] in S1_CATS and e.get('role') == 'victim' for e in events),
                S2=any(e['incident'] == 'slow_or_awkward_begin' for e in events),
                S3=any(e['incident'] == 'wide_without_cover' for e in events),
                S6=any(e['incident'] == 'vet_findings' and e.get('vet_finding') == 'adverse' for e in events))


def crosswalk(docs, races):
    by_day = defaultdict(lambda: defaultdict(set))
    for (day, track, _), race in races.items():
        if race['state'] == 'QLD':
            by_day[day][track].update(r['name'] for r in race['runners'])
    links, diag = {}, Counter()
    for doc in docs:
        names = {horse_name(r.get('horse')) for rows in doc['races'].values() for r in rows if r.get('horse')}
        if not names:
            diag['report_no_names'] += 1
            continue
        cover = sorted(((len(names & pool) / len(names), track) for track, pool in by_day[doc['date']].items()), reverse=True)
        if cover and cover[0][0] >= .6 and (len(cover) == 1 or cover[1][0] < cover[0][0] / 2):
            links[doc['id']] = cover[0][1]
            diag['report_linked'] += 1
        else:
            diag['report_unlinked'] += 1
    return links, diag


def chronology(races):
    starts = defaultdict(list)
    for key, race in races.items():
        for i, r in enumerate(race['runners']):
            starts[r['name']].append((key[0], key, i))
    for value in starts.values():
        value.sort()
    return starts


def target_market(race):
    bsp = [r['bsp'] for r in race['runners']]
    if len(bsp) < 2 or sum(r['won'] for r in race['runners']) != 1 or not all(b is not None and b > 1 for b in bsp):
        return None
    raw = np.array([1 / b for b in bsp])
    return raw / raw.sum()


def pairs(docs, races, ledger, links):
    starts = chronology(races)
    out, diag = [], Counter()
    for doc in docs:
        track = links.get(doc['id'])
        if not track:
            continue
        for race_no, rows in doc['races'].items():
            if not rows:
                continue
            key = (doc['date'], track, str(race_no))
            race = races.get(key)
            if not race:
                diag['report_race_not_in_betfair'] += 1
                continue
            by_name = defaultdict(list)
            for row in rows:
                by_name[horse_name(row.get('horse'))].append(row)
            for r in race['runners']:
                matched = by_name.get(r['name'], [])
                if len(matched) > 1:
                    diag['ambiguous_name'] += 1
                    continue
                if matched:
                    f = flags(matched[0])
                    if f is None:
                        diag['excluded_cause_or_unclear'] += 1
                        continue
                    if not any(f.values()):
                        diag['incidental_comment_excluded'] += 1
                        continue
                    control = False
                else:
                    f, control = dict(S1=False, S2=False, S3=False, S6=False), True
                later = [s for s in starts[r['name']] if s[0] > doc['date']]
                if not later:
                    diag['no_observed_next_start'] += 1
                    continue
                same_day = [s for s in later if s[0] == later[0][0]]
                if len(same_day) > 1:
                    diag['next_start_ambiguous'] += 1
                    continue
                next_day, next_key, idx = later[0]
                target = races[next_key]
                p = target_market(target)
                if p is None:
                    diag['target_market_invalid'] += 1
                    continue
                runner = target['runners'][idx]
                margin, prior_class = ledger.get((key[0], key[1], key[2], r['tab']), (None, ''))
                _, next_class = ledger.get((next_key[0], next_key[1], next_key[2], runner['tab']), (None, ''))
                g0, g1 = grade(prior_class), grade(next_class)
                excuse = f['S1'] or f['S2'] or f['S3']
                s4 = (margin is not None and 0 <= margin <= 3) or r['placed']
                s5 = g0 is not None and g1 is not None and g0[0] == g1[0] and g1[1] <= g0[1]
                s7 = 10 <= runner['bsp'] <= 30
                out.append(dict(report=doc['id'], prior=doc['date'], day=next_day, market=f'{next_key}',
                                gap=(date.fromisoformat(next_day) - date.fromisoformat(doc['date'])).days,
                                control=control, p=float(p[idx]), bsp=runner['bsp'], won=runner['won'],
                                field=len(target['runners']), race_p=p.tolist(), idx=idx,
                                win_index=int(np.argmax([x['won'] for x in target['runners']])),
                                arm=dict(S1=f['S1'], S2=f['S2'], S3=f['S3'], S4=excuse and s4, S5=excuse and s5,
                                         S6=f['S6'], S7=excuse and s7),
                                restrict=dict(S1=True, S2=True, S3=True, S4=s4, S5=s5, S6=True, S7=s7)))
                diag['control_pairs' if control else 'incident_pairs'] += 1
    return out, diag


def arm_rows(rows, arm, split, gap):
    years = (lambda d: d <= '2022-12-31') if split == 'dev' else (lambda d: d >= '2023-01-01')
    base = [r for r in rows if years(r['day']) and r['gap'] >= gap and r['restrict'][arm]]
    flagged = [r for r in base if not r['control'] and r['arm'][arm]]
    controls = [r for r in base if r['control']]
    both = {r['report'] for r in flagged} & {r['report'] for r in controls}
    return [r for r in flagged if r['report'] in both], [r for r in controls if r['report'] in both]


def money(rows, net=True):
    by_market = defaultdict(float)
    for r in rows:
        by_market[r['market']] += (r['bsp'] if r['won'] else 0) - 1
    total = sum(v * .93 if net and v > 0 else v for v in by_market.values())
    return total / len(rows) if rows else None


def drawdown(rows):
    run = peak = worst = 0.
    for r in sorted(rows, key=lambda r: (r['day'], r['market'])):
        run += (r['bsp'] if r['won'] else 0) - 1
        peak = max(peak, run)
        worst = min(worst, run - peak)
    return round(worst, 2)


def ll(r, m=1.):
    p = np.array(r['race_p'])
    p[r['idx']] *= m
    p /= p.sum()
    return -math.log(p[r['win_index']])


def fit_m(rows):
    if not rows:
        return 1.
    scores = [(sum(ll(r, m) for r in rows), abs(m - 1), m) for m in GRID]
    return float(min(scores)[2])


def boot(flagged, controls, m):
    days = sorted({r['day'] for r in flagged} | {r['day'] for r in controls})
    index = {d: i for i, d in enumerate(days)}
    k = len(days)

    def sums(rows, value):
        out = np.zeros(k)
        for r in rows:
            out[index[r['day']]] += value(r)
        return out
    fw, fp, fn = sums(flagged, lambda r: r['won']), sums(flagged, lambda r: r['p']), sums(flagged, lambda r: 1)
    fr = sums(flagged, lambda r: (r['bsp'] if r['won'] else 0) - 1)
    cw, cp = sums(controls, lambda r: r['won']), sums(controls, lambda r: r['p'])
    gain = sums(flagged, lambda r: ll(r) - ll(r, m))
    draws = np.random.default_rng(SEED).multinomial(k, np.full(k, 1 / k), size=REPS)
    with np.errstate(divide='ignore', invalid='ignore'):
        ae = (draws @ fw) / (draws @ fp)
        roi = (draws @ fr) / (draws @ fn)
        contrast = ae - (draws @ cw) / (draws @ cp)
        g = (draws @ gain) / (draws @ fn)
    q = lambda x, a, b: [round(float(np.nanquantile(x, a)), 4), round(float(np.nanquantile(x, b)), 4)]  # noqa: E731
    return dict(ae95=q(ae, .025, .975), ae_bonf=q(ae, *BONF), roi_gross_bonf=q(roi, *BONF),
                contrast95=q(contrast, .025, .975), gain95=q(g, .025, .975), days=k)


def summarise(flagged, controls, m=None, intervals=False):
    if not flagged:
        return dict(bets=0)
    out = dict(bets=len(flagged), wins=sum(r['won'] for r in flagged), days=len({r['day'] for r in flagged}),
               races=len({r['market'] for r in flagged}),
               ae=round(sum(r['won'] for r in flagged) / sum(r['p'] for r in flagged), 4),
               roi_net=round(100 * money(flagged), 2), roi_gross=round(100 * money(flagged, net=False), 2),
               drawdown=drawdown(flagged), controls=len(controls),
               control_ae=round(sum(r['won'] for r in controls) / sum(r['p'] for r in controls), 4) if controls else None,
               bands={b: dict(bets=len(x), ae=round(sum(r['won'] for r in x) / sum(r['p'] for r in x), 3))
                      for b, lo, hi in (('<4', 0, 4), ('4–<10', 4, 10), ('10–30', 10, 30.0001), ('>30', 30.0001, 1e9))
                      for x in [[r for r in flagged if lo <= r['bsp'] < hi]] if x})
    if m is not None:
        out['gain_per_race'] = round(sum(ll(r) - ll(r, m) for r in flagged) / len(flagged), 6)
    if intervals and controls:
        out.update(boot(flagged, controls, m if m is not None else 1.))
    return out


def decide(arm, dev, val):
    if (dev.get('bets', 0) < MIN['dev_flagged'] or val.get('bets', 0) < MIN['val_flagged']
            or val.get('days', 0) < MIN['val_days'] or val.get('controls', 0) < MIN['val_controls']):
        return 'NEEDS DATA'
    ae_lo, ae_hi = val['ae_bonf']
    roi_lo, roi_hi = val['roi_gross_bonf']
    contrast = val['ae'] - val['control_ae']
    gain_lo = val['gain95'][0]
    if arm == 'S6':
        if ae_hi < 1 and contrast < 0 and gain_lo > 0:
            return 'KEEP (risk feature)'
        return 'KILL' if ae_lo >= 1 else 'NEEDS DATA'
    # ROI interval uses gross BSP per bet; the locked 7% charge applies at market level and only lowers ROI.
    if ae_lo > 1 and roi_lo > 0 and contrast > 0 and gain_lo > 0:
        return 'KEEP'
    if ae_hi <= 1 or roi_hi <= 0:
        return 'KILL'
    return 'NEEDS DATA'


def run(betfair_dir, stewards_dir, ledger_dir):
    races = load_betfair(betfair_dir)
    ledger = load_ledger(ledger_dir)
    docs = load_stewards(stewards_dir)
    links, link_diag = crosswalk(docs, races)
    rows, pair_diag = pairs(docs, races, ledger, links)
    report = dict(archives=ARCHIVES, reports=len(docs), crosswalk=dict(link_diag), join=dict(pair_diag), arms={},
                  timing={})
    for gap in GAPS:
        for year in ('2020', '2021', '2022', '2023'):
            yr = [r for r in rows if r['day'][:4] == year]
            report['timing'][f'{year}_gap{gap}'] = dict(
                incident_pairs=sum(not r['control'] for r in yr), control_pairs=sum(r['control'] for r in yr),
                excluded_by_timing=sum(r['gap'] < gap for r in yr))
    for arm in ARMS:
        result = {}
        for gap in GAPS:
            dev_f, dev_c = arm_rows(rows, arm, 'dev', gap)
            m = fit_m(dev_f) if gap == 7 else result.get('gap7', {}).get('m', 1.)
            val_f, val_c = arm_rows(rows, arm, 'val', gap)
            dev = summarise(dev_f, dev_c, m)
            val = summarise(val_f, val_c, m, intervals=gap == 7)
            entry = dict(m=m, dev=dev, val=val)
            if gap == 7:
                entry['decision'] = decide(arm, dev, val)
            result[f'gap{gap}'] = entry
        report['arms'][arm] = result
    return report


def render(r):
    lines = ['## Study 7 — QLD stewards excuses → next start (prereg 17 Dec + Amendments 1–2)', '',
             f"Betfair `{r['archives']['betfair'][:10]}` · stewards `{r['archives']['stewards'][:10]}` · ledger "
             f"`{r['archives']['ledger'][:10]}` · {r['reports']:,} reports · crosswalk {r['crosswalk']} · join {r['join']}", '',
             '| Arm | Decision | Dev bets A/E (m) | Val bets / days / ctrl | Val A/E (Bonf 99.29%) | Ctrl A/E | Val ROI net / gross | LL gain (95%) |',
             '|---|---|---|---|---|---|---|---|']
    for arm, res in r['arms'].items():
        g, d, v = res['gap7'], res['gap7']['dev'], res['gap7']['val']
        if not v.get('bets'):
            lines.append(f"| {arm} | {g['decision']} | {d.get('bets', 0)} | 0 | — | — | — | — |")
            continue
        lines.append(f"| {arm} | **{g['decision']}** | {d['bets']} · {d['ae']} (m={g['m']}) | {v['bets']} / {v['days']} / "
                     f"{v['controls']} | {v['ae']} ({v.get('ae_bonf', ['—', '—'])[0]}–{v.get('ae_bonf', ['—', '—'])[1]}) | "
                     f"{v['control_ae']} | {v['roi_net']}% / {v['roi_gross']}% | {v.get('gain_per_race')} "
                     f"({v.get('gain95', ['—', '—'])[0]}, {v.get('gain95', ['—', '—'])[1]}) |")
    lines += ['', '**Gap sensitivities (descriptive only) · val A/E:** ' + '; '.join(
        f"{arm} ≥3d {res['gap3']['val'].get('ae', '—')} (n={res['gap3']['val'].get('bets', 0)}), ≥14d "
        f"{res['gap14']['val'].get('ae', '—')} (n={res['gap14']['val'].get('bets', 0)})" for arm, res in r['arms'].items()),
        '', '**Timing (per target year):** ' + '; '.join(f"{k}: {v}" for k, v in r['timing'].items() if k.endswith('gap7')),
        '', 'Bookmaker-SP view: NEEDS DATA (no verified bookmaker SP; not substituted). Place markets not computed.']
    return '\n'.join(lines) + '\n'


def main(argv):
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Run only inside the authorised hosted workflow')
    report = run(*argv[:3])
    text = render(report)
    Path(os.environ['MONTY_SUMMARY_FILE']).write_text(text)
    Path(os.environ['MONTY_REPORT_JSON']).write_text(json.dumps(report, sort_keys=True, default=str, indent=1))
    print(text)


if __name__ == '__main__':
    main(sys.argv[1:])
