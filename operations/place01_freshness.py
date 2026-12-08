"""PLACE-01 P4 / owner directive 9 Dec: how fresh is the home-runner Betfair capture? Aggregates only.

Decrypts branch place-capture inside GitHub Actions (owner recovery key secret), never prints prices, runner
names or market ids. Reports per offset (T-300/180/60): snapshots, markets, isMarketDataDelayed share, age of
the last match at capture (taken_at - lastMatchTime), near-BSP and best-back coverage, and fields per market
type. No provider calls.
"""
import argparse
import gzip
import json
import os
import statistics
from datetime import datetime


def _ts(text):
    return datetime.fromisoformat(str(text).replace('Z', '+00:00'))


def summarise(rows):
    out = {}
    for off in sorted({r['offset'] for r in rows}, reverse=True):
        sub = [r for r in rows if r['offset'] == off]
        ages = [(_ts(r['taken_at']) - _ts(r['last_match'])).total_seconds() for r in sub if r.get('last_match')]
        runners = [x for r in sub for x in r.get('runners', []) if x.get('status') == 'ACTIVE']
        q = (lambda v, p: round(sorted(v)[min(len(v) - 1, int(p * len(v)))], 1)) if ages else None
        out[f'T-{off}'] = dict(
            snapshots=len(sub), markets=len({r['market_id'] for r in sub}),
            by_type={t: sum(r.get('market_type') == t for r in sub) for t in ('WIN', 'PLACE')},
            delayed_share=round(sum(bool(r.get('delayed')) for r in sub) / len(sub), 3),
            last_match_age_s=dict(median=round(statistics.median(ages), 1), p90=q(ages, .9), max=round(max(ages), 1),
                                  share_over_180s=round(sum(a > 180 for a in ages) / len(ages), 3)) if ages else None,
            inplay_share=round(sum(bool(r.get('inplay')) for r in sub) / len(sub), 3),
            near_bsp_share=round(sum(x.get('near') is not None for x in runners) / max(1, len(runners)), 3),
            best_back_share=round(sum(bool(x.get('back')) for x in runners) / max(1, len(runners)), 3),
            venues=len({r.get('venue') for r in sub}))
    return out


def load(sink, days):
    from operations.recovery_check import decryptor
    decrypt, cleanup = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
    rows = []
    try:
        for day in days:
            listing = sink.api(f'contents/place-capture/{day}?ref=place-capture', optional=True) or []
            for name in sorted(i['name'] for i in listing if isinstance(i, dict) and i['name'].endswith('.cms')):
                rows += json.loads(gzip.decompress(decrypt(sink.read(f'place-capture/{day}/{name}'))))
    finally:
        cleanup()
    return rows


def main(argv=None):
    from operations.private_delivery import Sink
    p = argparse.ArgumentParser()
    p.add_argument('days', nargs='+')
    args = p.parse_args(argv)
    report = dict(days=args.days, **summarise(load(Sink(branch='place-capture'), args.days)))
    text = json.dumps(report, indent=1)
    print(text)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as fh:
            fh.write('## PLACE-01 capture freshness (aggregates only)\n```json\n' + text + '\n```\n')


if __name__ == '__main__':
    main()
