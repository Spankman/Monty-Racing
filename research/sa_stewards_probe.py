"""One-off SA stewards site probe (owner 30 Dec). Prints robots.txt and link PATTERNS only — no report text."""
import re
import sys
import time
import urllib.request
import urllib.robotparser
from collections import Counter

UA = 'MontyResearchBot/1.0 (+https://github.com/Spankman/Monty-Racing; personal non-commercial research)'
DELAY = 10


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.headers.get('content-type', ''), r.read()


def main():
    hosts = [a for a in sys.argv[1:] if a.startswith('https://')]
    paths = [a for a in sys.argv[1:] if not a.startswith('https://')]
    for host in hosts:
        try:
            status, _, body = get(host + '/robots.txt')
        except Exception as exc:  # noqa: BLE001
            print(f'== {host}/robots.txt unavailable: {exc} — skipping host (robots must be readable)')
            continue
        print(f'== {host}/robots.txt status={status}\n{body.decode("utf-8", "replace")[:3000]}\n')
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(body.decode('utf-8', 'replace').splitlines())
        delay = max(DELAY, rp.crawl_delay(UA) or 0)
        for path in paths:
            if '|' in path:
                want, path = path.split('|', 1)
                if want not in host:
                    continue
            url = host + path
            if not rp.can_fetch(UA, url):
                print(f'robots disallows {url}')
                continue
            time.sleep(delay)
            try:
                status, ctype, page = get(url)
            except Exception as exc:  # noqa: BLE001
                print(f'{url}: {exc}')
                continue
            html = page.decode('utf-8', 'replace')
            hrefs = re.findall(r'''href=["']([^"'#]+)''', html)
            shapes = Counter(re.sub(r'\d+', '<n>', h) for h in hrefs)
            print(f'== {url} status={status} type={ctype} bytes={len(page)} links={len(hrefs)}')
            for shape, n in shapes.most_common(60):
                print(f'  {n:4d}  {shape}')
            seen = 0
            for h in dict.fromkeys(hrefs + re.findall(r'<loc>([^<]+)</loc>', html)):
                if re.search(r'steward|files/|calendar|results|event|meeting|hubfs|\\.pdf', h, re.I) and seen < 50:
                    print('   sample:', h)
                    seen += 1
            print()


if __name__ == '__main__':
    main()
