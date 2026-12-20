"""Synthetic-only pre-off place metadata pilot guard. No file/network readers.

Return shape-only feasibility, never official completion or research eligibility.
Inputs must be independently produced and verified inside owner-controlled isolation.
"""
from datetime import date, datetime, timedelta, timezone
import re
import unittest
from research.astra_place_terms import three_terms

DAYS = frozenset(date.fromisoformat(d) for d in (
    "2020-06-10", "2020-06-13", "2021-06-09", "2021-06-12",
    "2022-06-08", "2022-06-11"))
MAX_PER_DAY = 4
MAX_PACKETS = 24
BRISBANE = timezone(timedelta(hours=10))
PACKET_FIELDS = frozenset({"day", "event_id", "market_id", "race_key", "actual_off_ms",
    "selection_ids", "identity_evidence_sha256", "off_evidence_sha256",
    "roster_evidence_sha256", "stream_evidence_sha256", "updates"})
UPDATE_FIELDS = frozenset({"day", "eventId", "id", "countryCode", "marketType",
    "numberOfWinners", "inPlay", "pt", "off", "active", "status", "complete",
    "numberOfActiveRunners"})
HASH_FIELDS = ("identity_evidence_sha256", "off_evidence_sha256",
              "roster_evidence_sha256", "stream_evidence_sha256")


def _digest(value):
    return type(value) is str and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _id(value, pattern):
    return type(value) is str and re.fullmatch(pattern, value) is not None


def packet_shape(packet):
    if type(packet) is not dict or set(packet) != PACKET_FIELDS:
        return False
    day = packet["day"]
    if type(day) is not date or day not in DAYS:
        return False
    if not _id(packet["event_id"], r"[0-9]+") or not _id(packet["market_id"], r"1\.[0-9]+"):
        return False
    if not _digest(packet["race_key"]) or not all(_digest(packet[k]) for k in HASH_FIELDS):
        return False
    off = packet["actual_off_ms"]
    if type(off) is not int or off <= 0:
        return False
    try:
        if datetime.fromtimestamp(off / 1000, BRISBANE).date() != day:
            return False
    except (ValueError, OSError, OverflowError):
        return False
    updates = packet["updates"]
    if type(updates) is not list or not updates or len(updates) > 10000:
        return False
    cores = []
    for update in updates:
        if type(update) is not dict or set(update) != UPDATE_FIELDS:
            return False
        if update["eventId"] != packet["event_id"] or update["off"] != off:
            return False
        if update["status"] not in ("OPEN", "SUSPENDED") or update["complete"] is not True:
            return False
        if type(update["active"]) is not list or type(update["numberOfActiveRunners"]) is not int:
            return False
        if update["numberOfActiveRunners"] != len(update["active"]):
            return False
        if type(update["pt"]) is not int or update["pt"] <= 0:
            return False
        cores.append({k: v for k, v in update.items()
                      if k not in {"eventId", "status", "complete", "numberOfActiveRunners"}})
    if updates[-1]["status"] != "OPEN":
        return False
    # day+1 is solely a structural earlier-date check, not an actual target race.
    return three_terms(day, day + timedelta(days=1), packet["market_id"],
                       packet["selection_ids"], cores)


def pilot_shapes(packets):
    """Only pure aggregate shape counts. No source credibility inferred from digests."""
    if type(packets) is not list or len(packets) > MAX_PACKETS:
        raise ValueError("PILOT_LIMIT")
    dates, markets, races = {}, set(), set()
    for packet in packets:
        if type(packet) is not dict or set(packet) != PACKET_FIELDS:
            raise ValueError("PILOT_PACKET_SCHEMA")
        day, market, race = packet["day"], packet["market_id"], packet["race_key"]
        if type(day) is not date or day not in DAYS or not _id(market, r"1\.[0-9]+") or not _digest(race):
            raise ValueError("PILOT_KEY")
        dates[day] = dates.get(day, 0) + 1
        if dates[day] > MAX_PER_DAY or market in markets or race in races:
            raise ValueError("PILOT_DUPLICATE_OR_LIMIT")
        markets.add(market)
        races.add(race)
    shape_count = sum(packet_shape(p) for p in packets)
    return {"packet_count": len(packets), "shape_candidates": shape_count,
            "shape_rejections": len(packets) - shape_count,
            "verified_terms": None, "verified_completion": None,
            "qualified_research_fields": None}


class PilotTests(unittest.TestCase):
    def setUp(self):
        day = date(2020,6,10)
        off = int(datetime(2020,6,10,15,0,tzinfo=BRISBANE).timestamp()*1000)
        self.p = dict(day=day,event_id="123",market_id="1.123",race_key="a"*64,
                      actual_off_ms=off,selection_ids=[1,2,3,4,5],
                      **{k: "b"*64 for k in HASH_FIELDS},
                      updates=[dict(day=day.isoformat(),eventId="123",id="1.123",countryCode="AU",
                          marketType="PLACE",numberOfWinners=3,inPlay=False,pt=off-60000,
                          off=off,active=[1,2,3,4,5],status="OPEN",complete=True,
                          numberOfActiveRunners=5)])

    def test_shape_not_admission(self):
        out = pilot_shapes([self.p])
        self.assertEqual(out["shape_candidates"],1)
        self.assertIsNone(out["verified_terms"])
        self.assertIsNone(out["verified_completion"])
        self.assertIsNone(out["qualified_research_fields"])

    def test_off_mismatch_and_inplay(self):
        for change in ({"off":self.p["actual_off_ms"]+1},{"pt":self.p["actual_off_ms"]},
                       {"inPlay":True},{"status":"CLOSED"},{"numberOfWinners":2},
                       {"eventId":"999"},{"active":[1,1,2,3,4]},{"complete":False},
                       {"numberOfActiveRunners":4},{"WINNER":1},{"pt":-1}):
            p = dict(self.p,updates=[dict(self.p["updates"][0],**change)])
            self.assertFalse(packet_shape(p))

    def test_roster_and_provenance(self):
        self.assertFalse(packet_shape(dict(self.p,selection_ids=[1,2,3,4,6])))
        self.assertFalse(packet_shape(dict(self.p,off_evidence_sha256="missing")))
        self.assertFalse(packet_shape(dict(self.p,actual_off_ms=1000)))
        self.assertFalse(packet_shape(dict(self.p,day=date(2023,1,1))))

    def test_duplicates_and_cap(self):
        with self.assertRaises(ValueError):
            pilot_shapes([self.p]*2)
        with self.assertRaises(ValueError):
            pilot_shapes([self.p]*25)
        five = [dict(self.p,market_id=f"1.{i}",race_key=f"{i:064x}") for i in range(5)]
        with self.assertRaises(ValueError):
            pilot_shapes(five)

    def test_outcome_keys(self):
        with self.assertRaises(ValueError):
            pilot_shapes([dict(self.p, finishing_positions=[1,2])])


if __name__ == "__main__":
    unittest.main()
