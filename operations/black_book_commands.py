"""Private Black Book commands and nightly maintenance."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from operations import black_book
from operations.private_delivery import BRANCH, REPO, Sink

BASE = f'https://github.com/{REPO}/blob/{BRANCH}/'


def publish_view(sink, document, mode, day, key, *, now=None, refresh=False):
    path = f'black-book/views/{key}.md'
    old = sink.read(path)
    content = black_book.render_master(document, mode, day, now=now).encode()
    if old != content and (old is None or refresh):
        sink.commit({path: content}, create_only=(path,) if old is None else (),
                    message='Private Black Book view [skip ci]')
    return BASE + path


def handle_issue(issue, sink, day):
    from operations import issue_delivery
    from operations.transport import command_title
    number = issue['number']
    if issue.get('user', {}).get('login') != 'Spankman':
        raise ValueError('Owner issue required')
    parsed = black_book.parse_command(command_title(issue['title']))
    if not parsed or issue_delivery.find(number, 'terminal'):
        return
    mode, name = parsed
    try:
        if mode in ('ADD', 'REMOVE'):
            black_book.update(sink, lambda doc: black_book.edit_horse(
                doc, mode, name, f'issue:{number}', source=f'owner issue #{number}', added_on=day, recorded_at=issue.get('created_at')))
        matched = black_book.maintain_day(sink, day) if mode == 'TODAY' else None
        doc = black_book.load_master(sink)
        if matched == 0:
            for horse in doc['horses']:
                horse['next_start'] = None
        link = (publish_view(sink, doc, mode, day, str(number))
                if mode in ('TODAY', 'RESULTS') else BASE + black_book.DISPLAY)
        return issue_delivery.report(number, 'terminal', f'Black Book {mode} · [Private view]({link}).')
    except ValueError:
        return issue_delivery.report(number, 'terminal', 'Black Book request needs verified identity or archive evidence.')


def morning(sink, day, issue=None, report=None, *, now=None):
    count = black_book.maintain_day(sink, day, now=now)
    key = 'morning-' + day
    if count or sink.read(f'black-book/views/{key}.md'):
        doc = black_book.load_master(sink)
        if not count:
            for horse in doc['horses']:
                horse['next_start'] = None
        link = publish_view(sink, doc, 'TODAY', day, key, now=now, refresh=True)
    if not count:
        return count
    issue = issue or 260
    from operations import issue_delivery
    (report or issue_delivery.report)(issue, 'black-book-morning-' + day,
                                      f'@Spankman Black Book morning update · {count} verified matches · [Private view]({link}).')
    return count


def main(argv=None):
    parser = argparse.ArgumentParser()
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument('--issue-file', type=Path)
    options.add_argument('--nightly', type=Path)
    args = parser.parse_args(argv)
    day = datetime.now(ZoneInfo('Australia/Brisbane')).date().isoformat()
    sink = Sink()
    if args.issue_file:
        handle_issue(json.loads(args.issue_file.read_text())['issue'], sink, day)
    else:
        doc = black_book.nightly(sink, args.nightly)
        removals = sorted((e for r in doc['horses'] for e in r['history'] if e['action'] == 'AUTO_REMOVE'),
                          key=lambda e: e['id'])
        from hashlib import sha256
        from operations.private_delivery import encoded
        from operations import issue_delivery
        removed = 0
        for event in removals:
            key = sha256((event['id'] + event['source']).encode()).hexdigest()
            path = f'black-book/notifications/{key}.json'
            if sink.read(path):
                continue
            link = publish_view(sink, doc, 'RESULTS', day, 'review-' + key)
            marker = 'black-book-review-' + key
            if issue_delivery.find(260, marker) or issue_delivery.report(
                    260, marker, f'@Spankman Black Book removal · [Private reason and results]({link}).'):
                sink.commit({path: encoded(dict(event_id=event['id'], issue=260))},
                            create_only=(path,), message='Acknowledge Black Book removal [skip ci]')
                removed += 1
        print(json.dumps(dict(active=sum(r['active'] for r in doc['horses']), review_removals=removed)))


if __name__ == '__main__':
    main()
