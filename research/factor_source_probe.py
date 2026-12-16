"""Probe free §7 factor sources from GitHub Actions (owner 16 Dec 2026). See research/FACTOR_SOURCES_20261216.md.

For a few sample pages per source: HTTP status, size, content type and which expected field words appear. Raw pages
are saved only to the private archive (branch factor-research). Polite: identified agent, delay between requests.
"""
import gzip
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

AGENT = 'MontyRacing-personal-research/1.0 (non-commercial)'
BRANCH = 'factor-research'
SAMPLES = {
    'S1_ra_racebook_stewards': (['https://publishingservices.racingaustralia.horse/racebooks/Rosehill/14/',
                                 'https://publishingservices.racingaustralia.horse/racebooks/The_Valley_03102025/14/',
                                 'https://publishingservices.racingaustralia.horse/racebooks/Flemington/42/'],
                                ['stewards', 'began', 'wide', 'without cover', 'race 1']),
    'S2_rns_results_sectionals': (['https://www.racingandsports.com/horse-racing-results/australia/cranbourne/2021-10-08/r5',
                                   'https://www.racingandsports.com/horse-racing-results/australia/ascot/2021-01-23/R1'],
                                  ['sectional', '600m', '400m', '200m']),
    'S3_rns_speedmap': (['https://racingandsports.com.au/form-guide/thoroughbred/australia/ballarat/2024-07-05/R1/speedmap',
                         'https://racingandsports.com.au/form-guide/thoroughbred/australia/flemington/2024-07-06/R5/speedmap'],
                        ['AES', 'AFS', 'Settling']),
    'S4_rq_stewards': (['https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/doom/20260221/stewards-report',
                        'https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/twba/20260725/stewards-report'],
                       ['STEWARDS REPORT', 'RAIL', 'PENETROMETER', 'veterinary']),
    'S5_rsa_stewards_gear': (['https://countryracingsa.com.au/files/22766_mbr131124.pdf',
                              'https://racingsa.com.au/files/21070_151123_mbr.pdf',
                              'https://countryracingsa.com.au/race/gear-changes/5320666'],
                             ['Blinkers', 'First Time', 'Stewards', 'gear']),
    'S6_rwwa_stewards': (['https://static.p.racingwa.com.au/race-files/5196036/0/steward/belmont22082026%20bwl-1787389446983.pdf'],
                         ['STEWARDS', 'Rail']),
    'S7_tas_stewards': (['https://tasracing.com.au/hubfs/2026-07-19%20-%20Tasmanian%20Racing%20Club%20-%20Stewards%20Report.pdf'],
                        ['STEWARDS REPORT', 'No report']),
    'S8_breednet_trials': (['https://www.breednet.com.au/trial-results/australia/randwick/2025-07-22',
                            'https://breednet.com.au/trial-results/australia/scone/2025-02-26/9'],
                           ['Barrier Trial', 'Time', ' x ']),
    'S9_breednet_results': (['https://breednet.com.au/race-results/Ascot/2025-03-01'],
                            ['Prizemoney', ' x ', 'Track']),
    'S13_ra_gear_changes_key': (['https://www.racingaustralia.horse/FreeFields/GearChanges.aspx?Key=2026Nov15,WA,Geraldton'],
                                ['FIRST TIME', 'Gelded', 'Blinkers']),
    'S14_rq_sectional_pdf': (['https://www.racingqueensland.com.au/RacingFile.ashx?path=/Sectional/20241008_IPS_G.pdf',
                              'https://www.racingqueensland.com.au/industry/thoroughbred/thoroughbred-sectionals'],
                             ['Sectional', '600']),
    'S15_hoofmetrics': (['https://hoofmetrics.com/', 'https://www.hoofmetrics.com/'], ['jockey', 'trainer', 'A/E']),
    'S16_ra_pedigree': (['https://racingaustralia.horse/FreeServices/PedigreeSearch.aspx'], ['Pedigree', 'Sire', 'Dam']),
    'S10_ra_freefields': (['https://www.racingaustralia.horse/FreeFields/Calendar.aspx?State=NSW'],
                          ['GearChanges', 'Form', 'Results']),
}


def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.headers.get('Content-Type', ''), response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get('Content-Type', '') if error.headers else '', b''
    except Exception as error:          # DNS, TLS, timeout: recorded, never fatal
        return type(error).__name__, '', b''


def probe(fetch=get, delay=3.0):
    now = datetime.now(timezone.utc)
    stamp = now.strftime('%Y%m%dT%H%M%SZ')
    files, report = {}, {}
    for source, (urls, words) in SAMPLES.items():
        rows = []
        for url in urls:
            code, kind, body = fetch(url)
            text = body.decode('utf-8', 'replace') if 'pdf' not in kind.lower() else ''
            hits = {w: (w.lower() in text.lower()) for w in words} if text else {}
            name = re.sub(r'[^A-Za-z0-9]+', '_', url.split('//', 1)[1])[:120]
            if code == 200 and body:
                files[f'probe/{stamp}/{source}/{name}.gz'] = gzip.compress(body, mtime=0)
            rows.append(dict(url=url, http=code, content_type=kind, bytes=len(body),
                             sha256=hashlib.sha256(body).hexdigest(), field_hits=hits,
                             pdf=('pdf' in kind.lower() or body[:4] == b'%PDF')))
            time.sleep(delay)
        ok = [r for r in rows if r['http'] == 200 and r['bytes']]
        report[source] = dict(reachable=f'{len(ok)}/{len(rows)}', rows=rows)
    files[f'probe/{stamp}/report.json'] = json.dumps(dict(probed_at=now.isoformat(), sources=report), indent=1).encode()
    return files, report


def main():
    files, report = probe()
    for source, item in report.items():          # public log: reachability and field hits only, no content
        print(source, item['reachable'], [(r['http'], r['bytes'], sum(r['field_hits'].values()), r['pdf'])
                                          for r in item['rows']])
    token = os.environ.get('MONTY_PRIVATE_RESULTS_TOKEN')
    if token:
        import operations.acquire_rq_form as rq
        rq.BRANCH = BRANCH
        rq.commit(files, 'Factor source probe [skip ci]', token)
    return 0


if __name__ == '__main__':
    sys.exit(main())
