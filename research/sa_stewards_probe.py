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


if __name__ == '__main__' and not (len(sys.argv) > 1 and sys.argv[1] == 'pdf'):
    main()


def pdf_shape(url):
    """Print only structural counts for one report PDF (no source text)."""
    import io
    from pypdf import PdfReader
    time.sleep(DELAY)
    _, _, raw = get(url)
    text = '\n'.join(page.extract_text() or '' for page in PdfReader(io.BytesIO(raw)).pages)
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    print(f'== PDF {url[:90]}… pages={len(PdfReader(io.BytesIO(raw)).pages)} lines={len(lines)}')
    print('  race headings:', sum(bool(re.match(r'(?i)^race\s*\d+', l)) for l in lines))
    print('  CAPS name + (rider) + dash lines:', sum(bool(re.match(r"^[A-Z][A-Z' .()-]{2,40}\([A-Z]\.[^)]*\)\s*[–-]", l)) for l in lines))
    print('  CAPS name + dash lines:', sum(bool(re.match(r"^[A-Z][A-Z' .-]{2,40}\s*[–-]\s", l)) for l in lines))
    low = text.lower().replace('\n', ' ')
    for phrase in ('without cover', 'no cover', 'wide throughout', 'caught wide', 'three wide', 'four wide', 'five wide',
                   'wide on the turn', 'raced wide', 'wide and', 'trapped wide', 'deep'):
        print(f'  phrase {phrase!r}: {low.count(phrase)}')
    wl = [l for l in lines if 'wide' in l.lower()]
    print('  wide lines with CAPS run:', sum(bool(re.search(r"\b[A-Z][A-Z'’]+(?: [A-Z][A-Z'’]+)*\b", l)) for l in wl), 'of', len(wl))
    print('  wide-line shapes:', Counter(re.sub(r'[a-z]+', 'a', re.sub(r'[A-Z]{2,}', 'N', re.sub(r'\d+', '9', l)))[:24] for l in wl).most_common(5))
    shapes = Counter(re.sub(r'[a-z]+', 'a', re.sub(r'[A-Z]+', 'A', re.sub(r'\d+', '9', l)))[:30] for l in lines)
    for shape, n in shapes.most_common(12):
        print(f'  {n:4d}  {shape}')


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'pdf':
    for u in sys.argv[2:]:
        if not u.lower().endswith('.pdf'):
            _, _, page = get(u)
            links = re.findall(r'''href=["']([^"']+\.pdf)''', page.decode('utf-8', 'replace'), re.I)
            print(f'listing {u}: {len(links)} pdf links')
            for link in [l for l in links if re.search(r'/2026-1[12]-', l)][:5]:
                try:
                    pdf_shape(link)
                except Exception as exc:  # noqa: BLE001
                    print('pdf error', link[:80], exc)
            continue
    sys.exit(0)
