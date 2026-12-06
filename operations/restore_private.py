"""Reuse the existing private-archive restore contract; never publish archive bytes."""
import base64
import json
import os
from pathlib import Path
import sys
import tempfile
import urllib.parse
import urllib.request
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from restore_archive import restore


def main():
    url=os.environ.get('V6_ARCHIVE_URL','').strip()
    if not url:
        print('Private archive source absent; existing artifact verification will decide readiness.')
        return
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Archive requires HTTPS without embedded credentials')
    headers={'User-Agent':'Monty-operations-restore','Accept':'application/vnd.github+json'}
    token=os.environ.get('V6_ARCHIVE_TOKEN','').strip()
    if token:headers['Authorization']='Bearer '+token
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args):raise ValueError('Archive redirects prohibited')
    opener=urllib.request.build_opener(NoRedirect)
    def fetch(uri, attempts=4):
        # GitHub occasionally answers 502/503/504 (6 Dec: an automatic RMR failed at start-up on one 502).
        # Retry only those transient gateway errors and network timeouts; anything else fails as before.
        import time, urllib.error
        if urllib.parse.urlsplit(uri).hostname!=parsed.hostname:raise ValueError('Archive host changed')
        for attempt in range(attempts):
            try:
                with opener.open(urllib.request.Request(uri,headers=headers),timeout=60) as r:
                    data=r.read(100_000_001)
                break
            except urllib.error.HTTPError as e:
                if e.code not in (502,503,504) or attempt==attempts-1:raise
            except (urllib.error.URLError, TimeoutError):
                if attempt==attempts-1:raise
            time.sleep(2*2**attempt)
        if len(data)>100_000_000:raise ValueError('Archive size limit')
        return data
    if parsed.hostname=='api.github.com' and '/contents/' in parsed.path:
        data=json.loads(fetch(url));sha=data['sha']
        blob=json.loads(fetch('https://api.github.com'+parsed.path.split('/contents/',1)[0]+'/git/blobs/'+sha))
        if blob.get('sha')!=sha or blob.get('encoding')!='base64':raise ValueError('Invalid archive blob')
        raw=base64.b64decode(blob['content'])
    else:raw=fetch(url)
    if len(raw)>100_000_000:raise ValueError('Archive size limit')
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'original.zip';p.write_bytes(raw)
        print('Original manifest-matching files restored:',restore(p))

if __name__=='__main__':main()
