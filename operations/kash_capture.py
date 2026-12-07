"""Archive one bounded public Hub response per Brisbane day, privately encrypted."""
import gzip
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_BYTES = 4 * 1024 * 1024
BRISBANE = timezone(timedelta(hours=10))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def capture(url, sink, encrypt, *, opener=None, now=lambda: datetime.now(timezone.utc)):
    endpoint = urlsplit(url)
    if (endpoint.scheme != 'https' or endpoint.netloc not in ('www.betfair.com.au', 'betfair.com.au')
            or not endpoint.path.startswith('/hub/') or endpoint.query or endpoint.fragment):
        raise ValueError('A public Betfair Hub URL is required')
    if sink.api('').get('private') is not True:
        raise ValueError('Private archive required')
    day = now().astimezone(BRISBANE).date().isoformat()
    path = f'kash-capture/{day}/hub.json.gz.cms'
    if sink.read(path) is not None:
        return 'ALREADY_ARCHIVED'
    request = Request(url, headers={'User-Agent': 'Monty research archival contact'})
    with (opener or build_opener(NoRedirect()).open)(request, timeout=15) as response:
        body = response.read(MAX_BYTES + 1)
        if not body or len(body) > MAX_BYTES:
            raise ValueError('Hub response missing or too large')
        observed = now()
        if observed.astimezone(BRISBANE).date().isoformat() != day:
            raise ValueError('Capture crossed the Brisbane date boundary')
        from base64 import b64encode
        record = dict(schema='monty.kash-source.v1', source=url, observed_at=observed.isoformat(),
                      last_modified=response.headers.get('Last-Modified'),
                      source_sha256=sha256(body).hexdigest(), body_b64=b64encode(body).decode(),
                      publication_verified=False)
    packed = gzip.compress(json.dumps(record, separators=(',', ':')).encode(), mtime=0)
    sink.commit({path: encrypt(packed)}, message='Kash public Hub evidence (encrypted) [skip ci]')
    return 'ARCHIVED_UNVERIFIED'


def main():
    from operations.private_delivery import Sink
    from operations.quote_archive import encrypt

    print(capture(os.environ['MONTY_KASH_HUB_URL'], Sink(branch='betfair-kash-research'), encrypt))


if __name__ == '__main__':
    main()
