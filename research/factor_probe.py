"""One-off anonymous availability audit. No persistent response bodies."""
import collections
import datetime
import json
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from lxml import html

SAMPLES = {
  "splits": [
    "https://lb-oci.racingandsports.com/horse-racing-results/australia/ascot/2026-12-12/r3",
    "https://lb-oci.racingandsports.com/horse-racing-results/australia/ascot/2026-11-07/r7",
    "https://lb-oci.racingandsports.com/horse-racing-results/australia/cranbourne/2026-12-11/r6"
  ],
  "speed": [
    "https://lb-oci.racingandsports.com/form-guide/thoroughbred/australia/warren/2026-12-11/R1/speedmap",
    "https://lb-oci.racingandsports.com/form-guide/thoroughbred/australia/warren/2026-12-11/R2/speedmap",
    "https://lb-oci.racingandsports.com/form-guide/thoroughbred/australia/canterbury/2026-12-11/R6/speedmap"
  ],
  "gear": [
    "https://puntcdn.com/form-guides-sportsbet/20260201_sale_393047.pdf",
    "https://puntcdn.com/form-guides/20260307_flemington_431744_booklet.pdf",
    "https://puntcdn.com/form-guides-sportsbet/20250816_caulfield_319085.pdf"
  ],
  "sa": [
    "https://www.racingsa.com.au/assets/downloads/PNLA020624.pdf?v=1721786005",
    "https://www.racingsa.com.au/files/20666_mbr230823.pdf",
    "https://www.racingsa.com.au/files/20662_mprk190823.pdf"
  ],
  "nsw": [
    "https://www.racingnsw.com.au/wp-content/uploads/stewards_reports/31102016BLNA.pdf",
    "https://www.racingnsw.com.au/wp-content/uploads/stewards_reports/31082017WAGG.pdf",
    "https://www.racingnsw.com.au/wp-content/uploads/stewards_reports/23062016BEAU.pdf"
  ],
  "qld": [
    "https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/gcst/20261212/stewards-report",
    "https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/scst/20261204/stewards-report",
    "https://www.racingqueensland.com.au/racing/full-calendar/thoroughbred/meeting/scst/20260911/stewards-report"
  ],
  "vic": [
    "https://www.racing.com/form/2026-09-12/flemington/stewards-report",
    "https://www.racing.com/form/2026-09-16/caulfield-heath/race/1/stewards-report",
    "https://www.racing.com/form/2026-09-09/sportsbet-sandown-hillside/stewards-report"
  ],
  "guide": [
    "https://www.racingqueensland.com.au/RacingFile.ashx?path=%2FThoroughbredMeetingFiles%2Ffrm_CRNN_20260209.pdf",
    "https://www.racingqueensland.com.au/RacingFile.ashx?path=%2FThoroughbredMeetingFiles%2Ffrm_GCPT_20230401.pdf",
    "https://www.racingqueensland.com.au/RacingFile.ashx?path=%2FThoroughbredMeetingFiles%2Ffra_MKAY_20251206.pdf"
  ],
  "tas": [
    "https://test.tasracing.com.au/wp-content/uploads/2025/10/2025-10-12_Launceston_Stridemaster-details-simple.pdf",
    "https://test.tasracing.com.au/wp-content/uploads/2025/11/2025-11-12_Launceston_Stridemaster-details-simple.pdf",
    "https://test.tasracing.com.au/wp-content/uploads/2025/03/2025-03-21_Launceston_Stridemaster-details-simple.pdf"
  ]
}
INDEX = "https://www.racingqueensland.com.au/industry/thoroughbred/thoroughbred-sectionals"
AGENT = "MontyResearch"
rules = {}
last = {}


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, url):
        target = urllib.parse.urlsplit(url)
        if target.scheme != "https" or target.netloc != req.host:
            raise ValueError("cross-site redirect")
        return super().redirect_request(req, fp, code, msg, headers, url)


def read(url):
    host = urllib.parse.urlsplit(url).netloc
    time.sleep(max(0, last.get(host, 0) + 3 - time.monotonic()))
    last[host] = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.build_opener(SafeRedirect).open(req, timeout=15) as r:
        body = r.read(12000001)
    if len(body) > 12000000:
        raise ValueError("oversize")
    return body


def fetch(url):
    host = urllib.parse.urlsplit(url).netloc
    if host not in rules:
        policy = urllib.robotparser.RobotFileParser()
        try:
            policy.parse(read("https://" + host + "/robots.txt").decode(errors="replace").splitlines())
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            policy.parse([])
        rules[host] = policy
    if not rules[host].can_fetch(AGENT, url):
        raise PermissionError()
    return read(url)


def tables(doc, kind):
    for table in doc.xpath("//table"):
        cols = {}
        for tr in table.xpath(".//tr"):
            cells = [" ".join(c.text_content().split()) for c in tr.xpath("./th|./td")]
            names = [c.lower() for c in cells]
            if "horse" in names and ("aes" if kind == "speed" else "200m") in names:
                cols = {v:i for i,v in enumerate(names)}
                continue
            if not cols or len(cells) <= max(cols.values()):
                continue
            row = {k:cells[i] for k,i in cols.items()}
            if kind == "speed" and re.fullmatch(r"\d+[a-z]?", row.get("tab",""), re.I):
                flags = {k:bool(re.fullmatch(r"\d+(?:\.\d+)?", row.get(k,""))) for k in ("aes","afs","bp","wt")}
                flags["pedigree_pair"] = bool(re.search(r"\([A-Z]{2,3}\)\s*[-–].+\([A-Z]{2,3}\)", row["horse"]))
                yield flags
            if kind == "splits" and re.fullmatch(r"R\d+", row.get("race",""), re.I):
                flags = {}
                for d in ("800m","600m","400m","200m"):
                    flags[d] = bool(re.search(r"\d+:\d\d\.\d+", row.get(d,"")))
                    flags[d+"_ordinal"] = bool(re.search(r"\d+(st|nd|rd|th)", row.get(d,"")))
                yield flags


PATTERNS = {
    "gear": {"changes":r"gear changes", "gelded":r"\bgelded\b", "reapplied":r"(?<!off )\bagain\b", "off":r"off (?:again|first time)"},
    "guide":{"claim_marker":r"\ba\d(?:\.\d)?\b|claiming \d", "weight":r"\d{2}(?:\.\d)?\s*kg", "pedigree":r"sire.+dam", "claim_barred":r"cannot claim"},
    "position":{"map":r"position map","pace":r"pace|leader|midfield"},
    "sectional":{"200m":r"\b200\s*m\b","600m":r"\b600\s*m\b","time":r"\d+\.\d{2}","position":r"position|in running|\(\d+\)"},
    "stewards":{"report":r"steward", "slow":r"slow (?:to begin|away|into stride)|began slowly", "wide":r"raced wide|wide without cover|three wide", "interference":r"interference|checked|hampered|held up|crowded"}
}


def parse(kind, body):
    if kind in ("speed","splits"):
        return list(tables(html.fromstring(body),kind))
    if body.startswith(b"%PDF"):
        txt = subprocess.run(["pdftotext","-layout","-","-"],input=body, capture_output=True,
                             check=True,timeout=25).stdout.decode(errors="replace")
    else:
        doc = html.fromstring(body)
        for el in doc.xpath("//script|//style|//nav|//footer"):
            el.drop_tree()
        txt = doc.text_content()
    txt = " ".join(txt.lower().split())
    if len(txt)<100 or "just a moment..." in txt[:150]:
        return []
    if kind == "gear":
        txt = " ".join(re.findall(r"gear changes.{0,550}", txt))
    patterns = PATTERNS.get("sectional" if kind=="tas" else kind, PATTERNS["stewards"])
    return [{k:bool(re.search(v, txt)) for k,v in patterns.items()}]


def linked(doc, kind):
    urls = []
    for href in doc.xpath("//a/@href"):
        u = urllib.parse.urljoin(INDEX,href).split("#")[0]
        p = urllib.parse.urlsplit(u)
        path = urllib.parse.unquote_plus(u).lower()
        if p.scheme!="https" or p.netloc!="www.racingqueensland.com.au" or not path.endswith(".pdf"):
            continue
        if ("/thoroughbredpositionmap/" if kind=="position" else "/sectional/") in path and u not in urls:
            urls.append(u)
    return urls[:3]


def main():
    samples = dict(SAMPLES)
    for kind in ("position","sectional"):
        samples[kind] = []
    try:
        doc = html.fromstring(fetch(INDEX))
        for kind in ("position","sectional"):
            samples[kind] = linked(doc,kind)
    except Exception as exc:
        print("index",type(exc).__name__)
    for kind,urls in samples.items():
        counts = collections.Counter()
        n = success = 0
        for i,url in enumerate(urls):
            event = dict(source=kind, sample=i+1, utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
            if kind in ("position","sectional"):
                event["path"] = urllib.parse.urlsplit(url).path + "?path=" + urllib.parse.quote(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("path",[""])[0])
            try:
                body = fetch(url)
                success += 1
                rows = parse(kind,body)
                hits = collections.Counter()
                for row in rows:
                    hits.update(row)
                counts.update(hits)
                n += len(rows)
                event.update(http="ok", denominator=len(rows), present=dict(hits))
            except Exception as exc:
                event.update(error=type(exc).__name__, status=getattr(exc,"code",None))
            print(json.dumps(event), flush=True)
        print(json.dumps(dict(source=kind, attempted=len(urls), fetched=success, denominator=n,
              unit="table rows" if kind in ("speed","splits") else "documents",
              percent={k:round(100*v/n,2) for k,v in counts.items()} if n else None)),flush=True)


if __name__ == "__main__":
    main()
