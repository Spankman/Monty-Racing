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
    for host in ('https://racingsa.com.au', 'https://www.countryracingsa.com.au'):
        status, _, body = get(host + '/robots.txt')
        print(f'== {host}/robots.txt status={status}\n{body.decode("utf-8", "replace")[:3000]}\n')
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(body.decode('utf-8', 'replace').splitlines())
        delay = max(DELAY, rp.crawl_delay(UA) or 0)
        for path in sys.argv[1:]:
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
            for h in hrefs:
                if re.search(r'steward|files/|calendar|results', h, re.I):
                    print('   sample:', h)
            print()


if __name__ == '__main__':
    main()
