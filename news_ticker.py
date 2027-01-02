"""Personal-use, read-only ticker; deliberately independent of Monty.

Owner 2 Jan 2027: Yeppoon weather, weather warnings, breaking and Australian news, Yeppoon and Mount Isa news, sport and
live scores. Two scrolling lines lie on top of each other and take turns. As the end of one comes onto the screen, the
other starts behind it, so the news runs as one stream. Each line is built just before it is needed, so scores stay fresh.
"""
import datetime as dt
import email.utils
import json
import math
import queue
import re
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET

TOP = "https://www.abc.net.au/news/feed/10719986/rss.xml"
JUST_IN = "https://www.abc.net.au/news/feed/51120/rss.xml"
NEWS = "https://www.sbs.com.au/news/topic/australia/feed"
# Owner's choice, 2 Jan 2027, in place of the Guardian. 2GB, 4BC and Sky News Australia have no feed that answers.
AUSTRALIAN = "https://news.google.com/rss/search?q=site:theaustralian.com.au/nation%20when:1d&hl=en-AU&gl=AU&ceid=AU:en"
COURIER_MAIL = "https://news.google.com/rss/search?q=site:couriermail.com.au/news/queensland%20when:1d&hl=en-AU&gl=AU&ceid=AU:en"
WORLD, WORLD_2 = "https://www.gbnews.com/feeds/news/world.rss", "https://moxie.foxnews.com/google-publisher/world.xml"      # owner's choice, 2 Jan 2027
SPORT = "https://www.abc.net.au/news/feed/2942460/rss.xml"
WARNINGS = "https://www.bom.gov.au/fwo/IDZ00056.warnings_qld.xml"
LOCAL = "https://news.google.com/rss/search?q=%22{}%22%20when:7d&hl=en-AU&gl=AU&ceid=AU:en"
YEPPOON, MOUNT_ISA = LOCAL.format("Yeppoon"), LOCAL.format("Mount%20Isa")
ABC_YEPPOON, ABC_MOUNT_ISA = "https://www.abc.net.au/news/feed/18678/rss.xml", "https://www.abc.net.au/news/feed/15188/rss.xml"
NORTH_WEST_STAR = "https://www.northweststar.com.au/rss.xml"      # 4LM publishes no written news (checked 2 Jan 2027)
# Owner 2 Jan 2027: boxing results only. Australians first, then everyone.
BOXING_WORLD = "https://news.google.com/rss/search?q=boxing%20(beats%20OR%20defeats%20OR%20stops%20OR%20outpoints%20OR%20%22knocks%20out%22)%20when:3d&hl=en-AU&gl=AU&ceid=AU:en"
BOXING = LOCAL.format("Tszyu%22%20OR%20%22Opetaia%22%20OR%20%22Australian%20boxing")
WEATHER = ("https://api.open-meteo.com/v1/forecast?latitude=-23.13&longitude=150.74"
           "&current=temperature_2m,weather_code,wind_gusts_10m"
           "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
           "&timezone=Australia%2FBrisbane&forecast_days=2")
SCORES = "https://site.api.espn.com/apis/site/v2/sports/{}/scoreboard"      # free but unofficial: it could stop any day
# Owner 2 Jan 2027: only cricket, NRL, AFL, big rugby union games and boxing. No free live boxing scores exist, so boxing is results from the news.
LEAGUES = (("BBL", "cricket/8044"), ("NRL", "rugby-league/3"), ("AFL", "australian-football/afl"), ("Super Rugby", "rugby/242041"),
           ("Rugby Test", "rugby/289234"), ("Rugby Championship", "rugby/244293"), ("Six Nations", "rugby/180659"), ("Rugby World Cup", "rugby/164205"))
BIG_RUGBY = ("Australia", "New Zealand", "South Africa", "England", "Ireland", "France", "Argentina", "Scotland", "Wales", "Fiji", "British and Irish Lions")
CRICKET = "https://site.web.api.espn.com/apis/v2/scoreboard/header?sport=cricket&region=au&lang=en"

# Owner 2 Jan 2027: ASX and entertainment. Yahoo's prices are free but unofficial, and ASX prices run about 20 minutes late.
PRICES = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=5d&interval=1d"
MARKET = (("ASX 200", "%5EAXJO", "{:,.1f}"), ("All Ords", "%5EAORD", "{:,.1f}"), ("BHP", "BHP.AX", "${:,.2f}"), ("CBA", "CBA.AX", "${:,.2f}"),
          ("Aussie dollar", "AUDUSD=X", "US{:.1f}c"), ("Gold", "GC=F", "US${:,.0f}"))
BUSINESS = "https://news.google.com/rss/search?q=site:theaustralian.com.au/business%20ASX%20when:3d&hl=en-AU&gl=AU&ceid=AU:en"
SHOWBIZ, SHOWBIZ_2 = "https://www.gbnews.com/feeds/celebrity.rss", "https://moxie.foxnews.com/google-publisher/entertainment.xml"
SHOWBIZ_AU = "https://news.google.com/rss/search?q=site:news.com.au/entertainment%20when:2d&hl=en-AU&gl=AU&ceid=AU:en"

MAX_BYTES = 2 * 1024 * 1024
HOUR = 3600
SPEED = 90                         # must match <scrollspeed> in MontyDashboard.xml. Kodi applies it per real screen pixel
BAR = 1755                         # width of the ticker in MontyDashboard.xml
GAP = 200                          # space between one line and the next
SHORTEST = 2600                    # a line must be longer than the bar, so the line before last is gone when its turn comes
START_DELAY = 1.0                  # Kodi waits about 50 frames, then fades in, before it moves a new line
STRIP = 4500                       # longest run of one section, in pixels
BRISBANE = dt.timezone(dt.timedelta(hours=10))
GOLD, RED, BLUE, GREEN = "FFE0B84C", "FFFF6B5E", "FF8CCBF0", "FF9BD6A6"
# Widths of the characters from space to ~ in Kodi's font, per 1000 of its size. Used to time each strip.
WIDTHS = (260,269,408,646,572,831,732,225,300,300,551,572,268,322,268,372,572,572,572,572,572,572,572,572,572,572,268,268,572,572,572,434,899,639,650,632,730,556,519,728,741,339,273,619,524,907,760,781,605,781,622,549,556,731,600,930,586,566,572,329,372,329,572,444,281,561,615,480,615,564,344,615,618,258,258,534,258,935,618,605,615,615,413,479,361,618,508,786,529,510,470,380,551,380,572)
NEARBY = ("yeppoon", "capricorn", "central coast", "fitzroy", "keppel", "rockhampton", "mount isa", "north west", "gulf", "cyclone", "heatwave")
DULL = re.compile(r"court list|weather (report|forecast)|air quality|\btides?\b|funeral notice|for sale|real estate|horoscope|race (tips|results)|\*\*|x-rated|raunchy|bikini|cleavage|\|", re.I)

RESULT = re.compile(r"\b(beats?|defeats|defeated|stops|stopped|knocks? out|knocked out|outpoints?|outpointed|outclass(es|ed)|retains|dethrones|finishes|shuts out|loses to|KO.?s|TKO.?s|draw in|claims world title|wins .*(title|belt|decision))\b", re.I)
NOT_RESULT = re.compile(r"\b(could|would|will|should|if|how|why|when|who|can|ever|best|of the year|20\d\d|predict\w*|odds|preview|says?|claims he|MMA|UFC|Rizin|kickbox\w*|boxing day|police|vehicles?|drivers?)\b|\?", re.I)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "BlinkieKodi/PersonalRSS"})
    with urllib.request.urlopen(req, timeout=6) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Feed too large")
    return data


def clean(value):
    # Avoid Kodi markup and control characters in remote labels.
    return re.sub(r"\s+", " ", re.sub(r"[\[\]\x00-\x1f]", " ", re.sub("[\u200b-\u200f\ufeff]", "", str(value)))).strip()[:180]


def stamp(value):
    try:
        d = email.utils.parsedate_to_datetime(value)
    except (ValueError, TypeError):
        d = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("No timezone")
    return d.timestamp()


def entries(data, now, max_age):
    """[(published, title)] newest first."""
    if re.search(br"<!\s*(DOCTYPE|ENTITY)", data, re.I):
        raise ValueError("Unsafe RSS")
    root = ET.fromstring(data)
    out = {}
    for node in root.findall(".//item") + root.findall(".//{*}entry"):
        title = clean(node.findtext("{*}title", ""))
        published = (node.findtext("{*}pubDate") or node.findtext("{*}published")
                     or node.findtext("{*}updated"))
        try:
            when = stamp(published or "")
        except (ValueError, TypeError, OverflowError):
            continue
        if -300 <= now - when <= max_age and title:
            out.setdefault(title, when)
    return sorted(((when, title) for title, when in out.items()), reverse=True)


def clock(when):
    t = dt.datetime.fromtimestamp(when, BRISBANE)
    return "{}:{:02d}{}".format(t.hour % 12 or 12, t.minute, "am" if t.hour < 12 else "pm")


def condition(code):
    code = int(code)
    return ("Clear" if code == 0 else "Cloudy" if code in (1, 2, 3)
            else "Fog" if code in (45, 48) else "Rain" if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82)
            else "Thunderstorms" if code in (95, 96, 99) else "Mixed conditions")


def weather(data, now):
    payload = json.loads(data)
    cur, daily = payload["current"], payload["daily"]
    # Brisbane is UTC+10 year-round; Open-Meteo returns local ISO times.
    observed = dt.datetime.fromisoformat(cur["time"]).replace(tzinfo=BRISBANE)
    age = now - observed.timestamp()
    if not -1800 <= age <= 7200:
        raise ValueError("Weather is stale")
    vals = [float(cur["temperature_2m"])] + [float(daily[k][i]) for i in (0, 1) for k in ("temperature_2m_min", "temperature_2m_max")]
    if not all(math.isfinite(v) and -50 <= v <= 65 for v in vals):
        raise ValueError("Invalid weather")
    if daily["time"][0] != observed.date().isoformat() or vals[1] > vals[2] or vals[3] > vals[4]:
        raise ValueError("Invalid forecast day")
    rain = [int(daily["precipitation_probability_max"][i] or 0) for i in (0, 1)]
    gust = float(cur.get("wind_gusts_10m") or 0)
    return ["Yeppoon {:.0f}°C, {}{}".format(vals[0], condition(cur["weather_code"]).lower(), ", gusts to {:.0f} km/h".format(gust) if gust >= 40 else ""),
            "Today {:.0f} to {:.0f}°C, {}% chance of rain".format(vals[1], vals[2], rain[0]),
            "Tomorrow {:.0f} to {:.0f}°C, {}, {}% chance of rain  (Open-Meteo)".format(vals[3], vals[4], condition(daily["weather_code"][1]).lower(), rain[1])]


def warnings(data, now):
    """Current Queensland warnings: near Yeppoon or Mount Isa first, boating last. The Bureau lists only current ones."""
    out = []
    for when, title in entries(data, now, 7 * 24 * HOUR):
        text = re.sub(r"^\d\d/\d\d:\d\d\s+E[SD]T\s+", "", title)
        if re.match(r"(Cancellation|Final)\b", text, re.I):
            continue
        low = text.lower()
        day = "" if now - when < 12 * HOUR else dt.datetime.fromtimestamp(when, BRISBANE).strftime("%a") + " "
        out.append((not any(k in low for k in NEARBY), "marine" in low or "wind warning summary" in low, -when, "{}, issued {}{}".format(text, day, clock(when))))
    return [item[3] for item in sorted(out)[:4]]


def local(data, now):
    """Google News search results, as 'headline (source)'. Court lists, weather pages and the like are dropped."""
    out = []
    for _, title in entries(data, now, 7 * 24 * HOUR):
        headline, _, source = title.rpartition(" - ")
        headline = headline.removesuffix(" - " + source)
        if len(headline.split()) > 3 and not DULL.search(headline) and not re.search(r"\.(?!au$)[a-z]{2,4}$", source, re.I):    # real mastheads, not stray websites
            out.append("{} ({})".format(headline, source))
    return out[:3]


def price(data, now, name, shape):
    """'ASX 200 8,994.5, down 0.9% (Thu close)'. The change is from the close on the trading day before."""
    found = json.loads(data)["chart"]["result"][0]
    meta, value, at = found["meta"], float(found["meta"]["regularMarketPrice"]), float(found["meta"]["regularMarketTime"])
    if not math.isfinite(value) or value <= 0 or not -300 <= now - at <= 7 * 24 * HOUR:
        raise ValueError("No current price")
    day = lambda t: dt.datetime.fromtimestamp(t + meta.get("gmtoffset", meta["currentTradingPeriod"]["regular"].get("gmtoffset", 0)), dt.timezone.utc).date()
    closes = (found.get("indicators", {}).get("quote") or [{}])[0].get("close") or []
    before = [c for t, c in zip(found.get("timestamp") or [], closes) if c and day(t) < day(at)]
    text = name + " " + shape.format(value * 100 if "c" in shape else value)
    if before:
        change = (value / before[-1] - 1) * 100
        text += ", " + ("steady" if abs(change) < .05 else "[COLOR {}]{} {:.1f}%[/COLOR]".format(GREEN if change > 0 else RED, "up" if change > 0 else "down", abs(change)))
    return text + ("" if now - at < HOUR or not name.startswith(("ASX", "All", "BHP", "CBA")) else " ({} close)".format(day(at).strftime("%a")))


def bouts(data, now):
    """Headlines that report how a fight ended. The same bout from several papers counts once."""
    out, names = [], []
    for _, title in entries(data, now, 3 * 24 * HOUR):
        headline, _, source = title.rpartition(" - ")
        words = set(re.findall(r"\b[A-Z][a-z]{3,}\b", headline))
        if headline and RESULT.search(headline) and not NOT_RESULT.search(headline) and not any(len(words & old) > 1 for old in names):
            names.append(words)
            out.append("{} ({})".format(headline, source))
    return out[:4]


def event(league, home, away, state, detail, when, now, cricket=False):
    """One match as (rank, text), or None when it is not today's news. home, away: (name, score)."""
    if state == "pre":
        return (2, "{}: {} v {}, {}".format(league, home[0], away[0], clock(when))) if 0 <= when - now <= 14 * HOUR else None
    if state == "post" and now - when > 30 * HOUR or state not in ("in", "post"):
        return None
    scored = any(re.search(r"\d", str(s)) for _, s in (home, away))
    off = re.search(r"abandon|postpon|cancel", detail, re.I)
    if not scored or off:
        return (1, "{}: {} v {}, {}".format(league, home[0], away[0], detail.lower())) if off else None
    if cricket:
        text = " v ".join((name + " " + (re.sub(r", target \d+", "", str(score)) if state == "post" else str(score))).strip() for name, score in (home, away))
    else:
        text = "{} {}, {} {}".format(home[0], home[1], away[0], away[1])
    ending = "" if cricket and state == "in" else " (" + ("full time" if state == "post" and not cricket else detail) + ")"
    return (0 if state == "in" else 1, "{}: {}{}".format(league, text, ending))


def scoreboard(data, now, league, cricket=False):
    out = []
    for e in json.loads(data).get("events") or []:
        try:
            match = e["competitions"][0]
            status = match.get("status") or e["status"]
            kind = (e.get("status") or status)["type"]
            sides = {c.get("homeAway"): (clean(c["team"].get("displayName" if cricket else "shortDisplayName") or c["team"]["displayName"]), clean(c.get("score") or ""))
                     for c in match["competitors"]}
            if league == "Rugby Test" and not any(name in BIG_RUGBY for name, _ in sides.values()):
                continue
            detail = clean(status.get("summary") if cricket and status.get("summary") else kind.get("shortDetail") if kind.get("state") == "in" else kind.get("description") or "")
            out.append(event(league, sides["home"], sides["away"], kind.get("state"), detail, stamp(e["date"]), now, cricket))
        except (KeyError, IndexError, TypeError, ValueError):
            continue
    return [x for x in out if x]


def internationals(data, now):
    """Australia's cricket matches, men and women, wherever they are playing."""
    out = []
    for sport in json.loads(data).get("sports") or []:
        for league in sport.get("leagues") or []:
            for e in league.get("events") or []:
                try:
                    a, b = [(clean(c["displayName"]), clean(c.get("score") or "")) for c in e["competitors"]]
                    if any(re.fullmatch(r"Australia( Women)?", x[0]) for x in (a, b)):
                        out.append(event("Cricket", a, b, e.get("status"), clean((e.get("fullStatus") or {}).get("summary") or e.get("summary") or ""), stamp(e["date"]), now, True))
                except (KeyError, TypeError, ValueError):
                    continue
    return [x for x in out if x]


class Feeds:
    """Remembers each feed for a while, so strips can be rebuilt without asking again. One failure never affects another."""
    def __init__(self, get=fetch, clock_=time.time):
        self.get, self.clock, self.kept, self.last_scores = get, clock_, {}, []

    def read(self, url, parse, every=5 * 60, keep=HOUR):
        """Parsed feed, or None if it has failed for longer than keep."""
        now = self.clock()
        tried, good, value = self.kept.get(url, (-math.inf, -math.inf, None))
        if now - tried >= (min(every, 120) if value is None else every):
            tried = now
            try:
                value, good = parse(self.get(url), now), now
            except Exception:
                pass
            self.kept[url] = (tried, good, value)
        return value if now - good <= keep else None


def headlines(feeds, url, count, max_age=24 * HOUR):
    now = feeds.clock()
    return [t for when, t in feeds.read(url, lambda d, n: entries(d, n, 7 * 24 * HOUR)) or [] if now - when <= max_age][:count]


def scores(feeds):
    live = any(rank == 0 for rank, _ in feeds.last_scores)
    every = 60 if live else 5 * 60
    found = list(feeds.read(CRICKET, internationals, every, 15 * 60) or [])
    for name, path in LEAGUES:
        found += feeds.read(SCORES.format(path), lambda d, now, name=name, path=path: scoreboard(d, now, name, path.startswith("cricket")), every, 15 * 60) or []
        # The plain address drops last night's games, so yesterday (UTC) is asked for by date as well.
        yesterday = dt.datetime.fromtimestamp(feeds.clock() - 24 * HOUR, dt.timezone.utc).strftime("%Y%m%d")
        found += [x for x in feeds.read(SCORES.format(path) + "?dates=" + yesterday, lambda d, now, name=name, path=path: scoreboard(d, now, name, path.startswith("cricket")), 30 * 60, 2 * HOUR) or []
                  if x not in found and x[0] == 1]
    feeds.last_scores = found
    return sorted(found, key=lambda x: x[0])[:12]


def sections(feeds):
    """The running order: [(tag, colour, function returning items)]. Scores come round twice."""
    seen = set()

    def fresh(items):
        out = []
        for item in items:
            key = re.sub(r"[^a-z0-9]", "", item.lower())[:60]
            if key not in seen:
                seen.add(key)
                out.append(item)
        return out

    def breaking():
        found = [t for url in (TOP, JUST_IN, SPORT) for t in headlines(feeds, url, 25, 6 * HOUR)]
        return fresh([re.sub(r"^Breaking:\s*", "", t, flags=re.I) for t in found if re.match(r"Breaking:", t, re.I)][:3])

    def alerts():
        found = feeds.read(WARNINGS, warnings, 5 * 60, 30 * 60)
        if found is None:
            return ["Warnings feed is not answering. Check bom.gov.au"]
        return [x + "  (BOM)" for x in found] or ["No current warnings for Queensland  (BOM)"]

    def plain(url, count, source, max_age=24 * HOUR):
        return lambda: [t + "  (" + source + ")" for t in fresh([t for t in headlines(feeds, url, 25, max_age) if not re.match(r"Breaking:", t, re.I) and not re.match(r"[A-Z.' -]{6,}: ", t)])[:count]]      # a name in capitals is an opinion piece

    def scored(rank):
        return lambda: [text for r, text in scores(feeds) if (r == 0) == rank]

    def market():
        found = [feeds.read(PRICES.format(code), lambda d, now, name=name, shape=shape: price(d, now, name, shape), 5 * 60, 30 * 60) for name, code, shape in MARKET]
        return [x for x in found if x] + fresh(feeds.read(BUSINESS, local, 20 * 60, 6 * HOUR) or [])[:2]

    def showbiz():
        found = plain(SHOWBIZ, 5, "GB News")(), plain(SHOWBIZ_2, 5, "Fox News")(), fresh(feeds.read(SHOWBIZ_AU, local, 20 * 60, 6 * HOUR) or [])
        return [t for items in found for t in [t for t in items if not DULL.search(t)][:2]]

    now_scores = [("LIVE", RED, scored(True)), ("SCORES", GOLD, scored(False))]
    return ([("BREAKING", RED, breaking), ("WEATHER", BLUE, lambda: feeds.read(WEATHER, weather, 10 * 60) or []), ("WARNINGS", RED, alerts)] + now_scores
            + [("ASX", BLUE, market), ("JUST IN", GOLD, plain(JUST_IN, 3, "ABC", 6 * HOUR)), ("TOP STORIES", GOLD, plain(TOP, 4, "ABC")),
               ("YEPPOON", GREEN, lambda: plain(ABC_YEPPOON, 2, "ABC", 7 * 24 * HOUR)() + fresh(feeds.read(YEPPOON, local, 20 * 60, 6 * HOUR) or [])),
               ("MOUNT ISA", GREEN, lambda: plain(NORTH_WEST_STAR, 3, "North West Star", 7 * 24 * HOUR)() + plain(ABC_MOUNT_ISA, 2, "ABC", 7 * 24 * HOUR)()
                + [t for t in fresh(feeds.read(MOUNT_ISA, local, 20 * 60, 6 * HOUR) or []) if "North West Star" not in t][:2])] + now_scores
            + [("AUSTRALIA", GOLD, lambda: fresh(feeds.read(AUSTRALIAN, local, 20 * 60, 6 * HOUR) or []) + plain(NEWS, 2, "SBS")()),
               ("QUEENSLAND", GOLD, lambda: fresh(feeds.read(COURIER_MAIL, local, 20 * 60, 6 * HOUR) or [])),
               ("WORLD", GOLD, lambda: plain(WORLD, 3, "GB News")() + plain(WORLD_2, 3, "Fox News")()), ("ENTERTAINMENT", GOLD, showbiz), ("SPORT", GOLD, plain(SPORT, 4, "ABC")), ("BOXING RESULTS", GOLD, lambda: fresh((feeds.read(BOXING, bouts, 20 * 60, 6 * HOUR) or []) + (feeds.read(BOXING_WORLD, bouts, 20 * 60, 6 * HOUR) or []))[:4])])


def width(text):
    """Pixels the text takes up, ignoring colour markup."""
    text = re.sub(r"\[/?(COLOR|B)[^\]]*\]", "", text)
    return 27 / 1000 * sum(WIDTHS[ord(c) - 32] if 32 <= ord(c) < 127 else 600 for c in text)


LEAD = " " * math.ceil((BAR + GAP) / width(" "))      # starts each line just beyond the right-hand edge, so it scrolls in
TAIL = " " * 250                   # what Kodi goes on to after a line: blank, so it never starts the line again


def strips(tag, colour, items):
    """One section as one or more runs of text, each starting with its coloured tag."""
    head, out = "[COLOR {}][B]{}[/B][/COLOR]    ".format(colour, tag), []
    for item in items:
        if out and width(out[-1] + "     •     " + item) <= STRIP:
            out[-1] += "     •     " + item
        else:
            out.append(head + item)
    return out


def lines(feeds):
    """Every line in turn, for ever. Short sections share a line."""
    line = ""                      # what is left at the end of a round runs on into the next, so the bar is never empty
    while True:
        anything = False
        for tag, colour, items in sections(feeds):
            try:
                ready = strips(tag, colour, items())
            except Exception:
                ready = []
            for text in ready:
                anything = True
                line += (" " * 12 if line else "") + text
                if width(line) >= SHORTEST:
                    yield line
                    line = ""
        if not anything:
            line = "News feeds are not answering. Trying again shortly."
            yield line + " " * max(0, math.ceil((SHORTEST - width(line)) / width(" ")))
            line = ""


def scroll(stop, screen, next_line, clock_=time.monotonic):
    """Keep the two lines taking turns.

    screen.on() is False while the ticker is hidden, when Kodi stops moving it. screen.show(i, text, tail) sets a line.
    screen.speed() is how fast this box should scroll. screen.finished(i) is True once Kodi has gone past the text, which
    gives the real speed: Kodi runs faster than it should when it draws more often than its clock ticks.
    next_line() returns text, or None if it is not ready.
    """
    rate, turn, moving, t, last, latest = None, 0, {}, 0, clock_(), None
    while not stop.wait(.2):
        now = clock_()
        if not screen.on():
            last = now
            continue
        t, last = t + now - last, now
        for i, line in list(moving.items()):
            gone = t - line["start"]
            line["at"] = max(0, gone - START_DELAY) * (rate or screen.speed())
            finished = gone > 3 and screen.finished(i)
            if finished:
                real = line["length"] / (gone - START_DELAY)
                rate = (rate + real) / 2 if rate else real
            if gone > 1 and not line["tail"]:
                screen.show(i, line["text"], TAIL)       # set second, so Kodi always begins with the text
                line["tail"] = True
            if finished or line["at"] > line["length"] * (1 if rate else 1.2) + 900:      # Kodi never answered: clear it before it repeats
                screen.show(i, "", "")
                del moving[i]
        ahead = moving.get(1 - turn)
        if turn in moving or ahead and ahead["at"] < ahead["length"] - BAR + (0 if rate else 700):
            continue
        latest = latest or next_line()
        if latest:
            text, latest = LEAD + latest, None
            screen.show(turn, text, "")
            moving[turn] = {"text": text, "length": width(text), "start": t, "at": 0, "tail": False}
            turn = 1 - turn


def run(stop, screen, get=fetch):
    """Worker lifetime is owned by the dashboard; never touches Monty credentials."""
    waiting = queue.Queue(maxsize=1)           # only the next line is built ahead

    def build():
        for line in lines(Feeds(get)):
            while not stop.is_set():
                try:
                    waiting.put(line, timeout=1)
                    break
                except queue.Full:
                    continue
            if stop.is_set() or line.startswith("News feeds are not") and stop.wait(60):
                return

    def next_line():
        try:
            return waiting.get_nowait()
        except queue.Empty:
            return None

    threading.Thread(target=build, daemon=True).start()
    scroll(stop, screen, next_line)
