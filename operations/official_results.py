"""Official Racing Australia results pages -> cached settlement snapshots.

Offline conversion only: callers pass page bytes already retained in the private
archive. Nothing here fetches, schedules or publishes. The output envelope is the
one `python -m operations.scorecard ARCHIVE --cached-results DIR` already reads.

Racing Australia results pages give finishing order, saddlecloth numbers,
scratchings, abandonments and starting prices. They carry no TAB fixed prices or
exotic dividends: a winning WIN bet settles at the official SP, and an exotic hit
stays HIT_NO_DIVIDEND unless a dividend from a named source is supplied.
"""
import hashlib
import html
import re

RACE_HEADER = re.compile(r'Race (\d+) - ([0-9:]+[AP]M)')


def _text(fragment):
    fragment = re.sub(r'<!--.*?-->|<[^>]+>', ' ', fragment, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(fragment)).strip()


def parse_meeting(page):
    """Return {race_number: dict(time, abandoned, runners)} from one results page."""
    races = {}
    parts = RACE_HEADER.split(page)
    for i in range(1, len(parts) - 1, 3):
        number, chunk = int(parts[i]), parts[i + 2]
        nxt = RACE_HEADER.search(chunk)
        head = chunk[:nxt.start()] if nxt else chunk
        if number in races and (races[number]['runners'] or races[number]['abandoned']):
            continue  # The page lists race headers twice (index, then detail).
        if 'Race Abandoned' in head and 'race-strip-fields' not in head:
            races[number] = dict(time=parts[i + 1], abandoned=True, runners=[])
            continue
        start = head.find('race-strip-fields')
        if start < 0:
            continue
        table = head[start:head.find('</table>', start)]
        runners = []
        for css, row in re.findall(r"<tr class='((?:Even|Odd)Row[^']*)'>(.*?)</tr>", table, flags=re.S):
            cells = [_text(c) for c in re.findall(r'<td[^>]*>(.*?)</td>',
                                                  re.sub(r'<!--.*?-->', '', row, flags=re.S), flags=re.S)]
            if len(cells) < 11:
                raise ValueError(f'Unexpected results row layout in race {number}')
            sp = re.match(r'\$([0-9.]+)', cells[-1])
            runners.append(dict(number=int(cells[2].rstrip('e')), horse=cells[3], finish=cells[1],
                                scratched='Scratched' in css, sp=float(sp.group(1)) if sp else None))
        races[number] = dict(time=parts[i + 1], abandoned=False, runners=runners)
    return races


def to_results(meeting_name, races):
    """Convert parsed races into the scorecard's result records for one Monty meeting name."""
    out = []
    for number, race in sorted(races.items()):
        record = dict(country='AU', venue=meeting_name, race_number=number, source_time=race['time'])
        if race['abandoned']:
            out.append(dict(record, status='abandoned', placings=[], scratched=[]))
            continue
        finishers = [r for r in race['runners'] if not r['scratched'] and r['finish'].isdigit()]
        record.update(status='final', scratched=[r['number'] for r in race['runners'] if r['scratched']],
                      placings=[dict(number=r['number'], position=int(r['finish']), sp=r['sp'])
                                for r in finishers],
                      non_finishers=[r['number'] for r in race['runners']
                                     if not r['scratched'] and not r['finish'].isdigit()])
        out.append(record)
    return out


def snapshot(day, pages, dividends=None):
    """pages: [(monty_meeting_name, source_url, page_bytes)] -> cached settlement envelope.

    dividends: optional {(meeting_name, race_number): [dict(code, amount, source)]}
    for exotic hits; each entry must name its source.
    """
    results, sources = [], []
    for meeting, url, raw in pages:
        sources.append(dict(meeting=meeting, url=url, sha256=hashlib.sha256(raw).hexdigest()))
        for record in to_results(meeting, parse_meeting(raw.decode('utf-8', 'replace'))):
            extra = (dividends or {}).get((meeting, record['race_number']))
            if extra:
                if any(not d.get('source') for d in extra):
                    raise ValueError('Every supplied dividend must name its source')
                record['dividends'] = dict(exotics=extra)
            results.append(record)
    return dict(date=str(day), country='AU', truncated=False,
                source_reference='Racing Australia official results pages (FreeFields/Results.aspx)',
                sources=sources, results=results)
