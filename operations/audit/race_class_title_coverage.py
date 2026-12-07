"""Inspect explicit class evidence in publisher archives without exporting titles."""
import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import re
import sqlite3
import zipfile

MARKERS = {
    "benchmark": re.compile(r'\b(?:BM|BENCHMARK)\s*[-:]?\s*(\d{2,3})\b', re.I),
    "restricted_rating": re.compile(r'\b(?:0\s*[-–]\s*\d{2,3}|RATING[S]?\s+\d{2,3})\b', re.I),
    "explicit_open": re.compile(r'\bOPEN\b', re.I),
    "set_weights": re.compile(r'\b(?:SET WEIGHTS|SWP)\b', re.I),
    "fillies_mares": re.compile(r'\b(?:FILLIES|MARES|F&M)\b', re.I),
}


def title_rows(archive):
    for member in archive.namelist():
        if member.lower().endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(archive.read(member))) as nested:
                yield from title_rows(nested)
        elif member.lower().endswith('.csv'):
            with archive.open(member) as file:
                yield from csv.DictReader(io.TextIOWrapper(file, encoding='utf-8-sig', errors='replace'))


def audit(db, path):
    with sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True) as conn:
        markets = dict(conn.execute('''SELECT WIN_MARKET_ID, MIN(country)
            FROM exchange_runner WHERE RACING_TYPE='Thoroughbred' GROUP BY WIN_MARKET_ID
            HAVING COUNT(DISTINCT country)=1'''))
    by_market = {}
    conflicts = set()
    for file in sorted(path.glob('Betfair-ANZ-Thoroughbreds-*.zip')):
        with zipfile.ZipFile(file) as archive:
            for row in title_rows(archive):
                market = (row.get('WIN_MARKET_ID') or '').strip()
                country = markets.get(market)
                title = (row.get('WIN_MARKET_NAME') or '').strip()
                if country is None or not title:
                    continue
                prev = by_market.setdefault(market, title)
                if prev != title:
                    conflicts.add(market)
    coverage = Counter()
    markers = {'AU': Counter(), 'NZ': Counter()}
    benchmarks = {'AU': Counter(), 'NZ': Counter()}
    for market, title in by_market.items():
        if market in conflicts:
            coverage[markets[market] + '_conflicts'] += 1
            continue
        country = markets[market]
        coverage[country] += 1
        if country not in markers:
            continue
        for label, rule in MARKERS.items():
            hits = set(rule.findall(title))
            if hits:
                markers[country][label] += 1
            if label == 'benchmark' and len(hits) == 1:
                benchmarks[country][next(iter(hits))] += 1
    return dict(markets_with_consistent_title=coverage, marker_occurrences=markers,
                explicit_benchmark_values=benchmarks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('db', type=Path)
    parser.add_argument('publisher_backup', type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.db, args.publisher_backup), indent=2))
