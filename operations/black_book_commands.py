"""Private Black Book commands and nightly maintenance."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from operations import black_book
from operations.private_delivery import BRANCH, REPO, Sink

BASE = f'https://github.com/{REPO}/blob/{BRANCH}/'


def publish_view(sink, document, mode, day, key):
    path = f'black-book/views/{key}.md'
    if not sink.read(path):
        sink.commit({path: black_book.render_master(document, mode, day).encode()},
                    create_only=(path,), message='Private Black Book view [skip ci]')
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
                doc, mode, name, f'issue:{number}', source=f'owner issue #{number}', added_on=day))
        if mode == 'TODAY':
            black_book.maintain_day(sink, day)
        doc = black_book.load_master(sink)
        link = (publish_view(sink, doc, mode, day, str(number))
                if mode in ('TODAY', 'RESULTS') else BASE + black_book.DISPLAY)
        return issue_delivery.report(number, 'terminal', f'Black Book {mode} · [Private view]({link}).')
    except ValueError:
        return issue_delivery.report(number, 'terminal', 'Black Book request needs verified identity or archive evidence.')


def morning(sink, day, issue=None, report=None, *, now=None):
    count = black_book.maintain_day(sink, day, now=now)
    if not count:
        return count
    issue = issue or 260
    from operations import issue_delivery
    link = publish_view(sink, black_book.load_master(sink), 'TODAY', day, 'morning-' + day)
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
        pending = []
        for event in removals:
            key = sha256((event['id'] + event['source']).encode()).hexdigest()
            path = f'black-book/notifications/{key}.json'
            if not sink.read(path):
                pending.append((event, path))
        removed = len(pending)
        if pending:
            from operations.worker import day_request_issue
            from operations import issue_delivery
            issue = day_request_issue(day) or 260
            batch = sha256(''.join(path for _, path in pending).encode()).hexdigest()[:16]
            link = publish_view(sink, doc, 'RESULTS', day, 'review-' + batch)
            if issue_delivery.report(issue, 'black-book-review-' + batch,
                    f'@Spankman Black Book nightly review · {removed} removals · [Private reasons and results]({link}).'):
                sink.commit({path: encoded(dict(event_id=event['id'], issue=issue))
                             for event, path in pending},
                            message='Acknowledge delivered Black Book removal notifications [skip ci]')
        print(json.dumps(dict(active=sum(r['active'] for r in doc['horses']), review_removals=removed)))


if __name__ == '__main__':
    main()
