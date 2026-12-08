"""Authenticated owner-private scorecard readback. No acquisition or writes."""
import base64
from datetime import date
from hashlib import sha1
import json
import re
import subprocess

REPOSITORY = 'Spankman/Monty-Private-Archive'
BRANCH = 'monty-operational-private-results'
PATH = 'scorecards/cumulative.json'
BASE = f'repos/{REPOSITORY}'


def read(endpoint):
    result = subprocess.run(['gh', 'api', endpoint, '--method', 'GET'],
                            capture_output=True, timeout=10, check=True)
    return json.loads(result.stdout)


def _display(card):
    """The owner's two simple tables, lifetime first; None for a card that predates them."""
    from operations.scorecard_simple import render
    simple = card.get('simple')
    return render(simple, 'lifetime', simple.get('notes', ())) if simple else None


def retrieve(get=read):
    try:
        if get(BASE).get('private') is not True:
            return {'command': 'SC', 'status': 'PRIVATE_ARCHIVE_UNVERIFIED'}
        commit = get(f'{BASE}/git/ref/heads/{BRANCH}')['object']['sha']
        if not re.fullmatch(r'[a-f0-9]{40}', commit):
            raise ValueError('Malformed archive ref')
        entry = get(f'{BASE}/contents/{PATH}?ref={commit}')
        if entry.get('path') != PATH or entry.get('encoding') != 'base64':
            raise ValueError('Unexpected scorecard file')
        raw = base64.b64decode(''.join(entry['content'].split()), validate=True)
        blob = sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
        if blob != entry['sha']:
            raise ValueError('Scorecard content does not match pinned blob')
        card = json.loads(raw)
        if (card.get('schema') != 'monty.scorecard-rollup.v1' or card.get('hypothetical') is not True
                or not isinstance(card.get('groups'), dict) or not isinstance(card.get('dates'), dict)):
            raise ValueError('Unrecognised cumulative scorecard')
        dates = sorted(date.fromisoformat(day).isoformat() for day in card['dates'])
        return dict(command='SC', status='ARCHIVE_HASH_VERIFIED', archive_commit=commit,
                    scorecard_blob=blob, scorecard_url=f'https://github.com/{REPOSITORY}/blob/{commit}/{PATH}',
                    coverage_through=dates[-1] if dates else None,
                    counts_are_archived_hypotheticals=True,
                    settlement_and_inception_coverage='INCOMPLETE_OR_NOT_INDEPENDENTLY_VERIFIED',
                    display=_display(card), scorecard=card)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        return {'command': 'SC', 'status': 'SCORECARD_UNAVAILABLE_OR_UNVERIFIED'}
