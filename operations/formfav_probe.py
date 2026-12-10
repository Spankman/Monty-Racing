"""Probe how far back FormFav serves /form/meetings and /results (owner, 11 Dec). About 10 requests.
Prints counts only (no FormFav content): personal research, nothing redistributed."""
import json
import sys
from datetime import date, timedelta

from formfav_client import Client, FormFavError

OFFSETS = (7, 90, 365, 1095)


def probe(client, today, offsets=OFFSETS):
    out = dict(usage={k: v for k, v in client.get('/usage').items() if isinstance(v, (int, float, bool, str))})
    slugs = []
    for days in offsets:
        day = (today - timedelta(days=days)).isoformat()
        row = dict(date=day)
        try:
            q = dict(date=day, race_code='gallops', timezone='Australia/Brisbane')
            meetings = client.get('/form/meetings', q).get('meetings', [])
            for c in ('au', 'nz'):
                ms = [m for m in meetings if m.get('country') == c]
                row[c] = dict(meetings=len(ms), races=sum(len(m.get('races', [])) for m in ms))
            slugs += [m['slug'] for m in meetings if m.get('country') == 'au'][:3]
            au = next((m for m in meetings if m.get('country') == 'au' and m.get('races')), None)
            if au:
                p = dict(q, track=au['slug'], race=int(au['races'][0]['raceNumber']), country='au')
                res = client.get('/results', p)
                runners = res.get('runners') or res.get('results') or []
                row['results'] = dict(keys=sorted(res)[:12], runners=len(runners),
                                      positions=sum(1 for r in runners if isinstance(r, dict) and r.get('position') not in (None, '')))
                form = client.get('/form', p)
                row['form_runners'] = len(form.get('runners', []))
        except FormFavError as e:
            row['error'] = str(e)
            # Meetings list refused: try /results directly for tracks seen on recent days (race 1).
            for slug in slugs[:3]:
                try:
                    r = client.get('/results', dict(date=day, race_code='gallops', timezone='Australia/Brisbane',
                                                    track=slug, race=1, country='au'))
                    row.setdefault('direct_results', []).append(dict(ok=True, keys=len(r), placings=len(r.get('placings') or [])))
                except FormFavError as e2:
                    row.setdefault('direct_results', []).append(dict(ok=False, error=str(e2)[:30]))
        out[f'-{days}d'] = row
    return out


if __name__ == '__main__':
    offs = tuple(int(x) for x in sys.argv[1].split(',')) if len(sys.argv) > 1 else OFFSETS
    print(json.dumps(probe(Client(), date.today(), offs), indent=1))
    sys.exit(0)
