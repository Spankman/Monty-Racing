"""Offline, synthetic-tested BASIC single-market BZ2 projection.

No network, file reader, CLI, logging, or outcome evaluation. Call only in a
permitted owner-controlled process after independent evidence is verified.
The returned packet is shape evidence only; never export it or infer eligibility.
"""
import bz2
import hashlib
import json
import unittest
from datetime import date, datetime
from research.astra_place_pilot import (
    DAYS, BRISBANE, HASH_FIELDS, PACKET_FIELDS, packet_shape
)

COMPRESSED_CAP = 2 * 1024 * 1024
EXPANDED_CAP = 16 * 1024 * 1024
MAX_RECORDS = 100000
MANIFEST_FIELDS = PACKET_FIELDS - {"updates"}


class ProjectionRejected(ValueError):
    """Fixed, non-data-bearing rejection reason."""


def reject(reason):
    raise ProjectionRejected(reason)


def _no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            reject("DUPLICATE_JSON_KEY")
        out[key] = value
    return out


def _bad_constant(_):
    reject("INVALID_JSON_CONSTANT")


def project(compressed, manifest):
    """Consume one bounded in-memory BZ2 file. Caller must verify provenance.
    Never print exceptions/raw input. Discard all price and settlement fields.
    """
    if type(manifest) is not dict or set(manifest) != MANIFEST_FIELDS:
        reject("MANIFEST_SCHEMA")
    day, off = manifest["day"], manifest["actual_off_ms"]
    if type(day) is not date or day not in DAYS or type(off) is not int or off <= 0:
        reject("MANIFEST_DATE_OFF")
    try:
        if datetime.fromtimestamp(off / 1000, BRISBANE).date() != day:
            reject("MANIFEST_DATE_OFF")
    except (ValueError, OSError, OverflowError):
        reject("MANIFEST_DATE_OFF")
    if type(compressed) is not bytes or not 0 < len(compressed) <= COMPRESSED_CAP:
        reject("COMPRESSED_LIMIT")
    if hashlib.sha256(compressed).hexdigest() != manifest["stream_evidence_sha256"]:
        reject("STREAM_DIGEST_MISMATCH")
    try:
        decoder = bz2.BZ2Decompressor()
        data = decoder.decompress(compressed, max_length=EXPANDED_CAP + 1)
    except (OSError, EOFError, ValueError):
        reject("INVALID_BZ2")
    if len(data) > EXPANDED_CAP:
        reject("EXPANDED_LIMIT")
    if not decoder.eof or decoder.unused_data:
        reject("TRUNCATED_OR_TRAILING_BZ2")
    if not data.endswith(b"\n"):
        reject("TRUNCATED_RECORD")
    updates, all_ids, removed = [], None, set()
    last_pt, post_boundary = -1, False
    for index, line in enumerate(data.splitlines(), 1):
        if index > MAX_RECORDS:
            reject("RECORD_LIMIT")
        try:
            envelope = json.loads(line, object_pairs_hook=_no_duplicates,
                                  parse_constant=_bad_constant)
        except ProjectionRejected:
            raise
        except (ValueError, UnicodeError, RecursionError):
            reject("INVALID_JSON")
        if type(envelope) is not dict or envelope.get("op") != "mcm":
            reject("ENVELOPE_SCHEMA")
        pt = envelope.get("pt")
        if type(pt) is not int or pt <= last_pt or pt <= 0:
            reject("PUBLISH_ORDER")
        last_pt = pt
        if pt >= off:
            # Only envelope timing is consulted; do not inspect post-off changes.
            post_boundary = True
            continue
        changes = envelope.get("mc")
        if type(changes) is not list or len(changes) != 1:
            reject("SINGLE_MARKET_REQUIRED")
        change = changes[0]
        if type(change) is not dict or change.get("id") != manifest["market_id"]:
            reject("MARKET_ID_MISMATCH")
        if "marketDefinition" not in change:
            if not updates:
                reject("MISSING_INITIAL_DEFINITION")
            continue
        d = change["marketDefinition"]
        if type(d) is not dict or d.get("eventId") != manifest["event_id"]:
            reject("EVENT_ID_MISMATCH")
        if (d.get("countryCode") != "AU" or d.get("marketType") != "PLACE"
                or d.get("inPlay") is not False or d.get("complete") is not True
                or d.get("status") not in ("OPEN", "SUSPENDED")
                or d.get("bspReconciled") is not False):
            reject("PREOFF_DEFINITION")
        runners = d.get("runners")
        if type(runners) is not list or not runners:
            reject("ROSTER_SCHEMA")
        ids, active, now_removed = set(), [], set()
        for runner in runners:
            if type(runner) is not dict:
                reject("ROSTER_SCHEMA")
            rid, status = runner.get("id"), runner.get("status")
            if type(rid) is not int or rid <= 0 or rid in ids:
                reject("ROSTER_ID")
            ids.add(rid)
            if status == "ACTIVE":
                active.append(rid)
            elif status == "REMOVED":
                now_removed.add(rid)
            else:
                reject("RUNNER_STATUS")
        if (all_ids is not None and ids != all_ids) or not removed <= now_removed:
            reject("INCOHERENT_ROSTER")
        all_ids, removed = ids, now_removed
        updates.append(dict(day=day.isoformat(), eventId=d["eventId"],
            id=change["id"], countryCode=d["countryCode"], marketType=d["marketType"],
            numberOfWinners=d.get("numberOfWinners"), inPlay=d["inPlay"],
            pt=pt, off=off, active=active, status=d["status"], complete=d["complete"],
            numberOfActiveRunners=d.get("numberOfActiveRunners")))
        if len(updates) > 10000:
            reject("DEFINITION_LIMIT")
    # A later envelope is necessary but cannot prove complete source coverage.
    if not post_boundary:
        reject("MISSING_CUTOFF_BOUNDARY")
    packet = dict(manifest, updates=updates)
    if not packet_shape(packet):
        reject("PILOT_SHAPE_REJECTED")
    return packet


class Tests(unittest.TestCase):
    def setUp(self):
        self.day = date(2020, 6, 10)
        self.off = int(datetime(2020,6,10,15,tzinfo=BRISBANE).timestamp()*1000)
        self.manifest = dict(day=self.day, event_id="123", market_id="1.123",
            race_key="a"*64, actual_off_ms=self.off, selection_ids=[1,2,3,4,5],
            **{k:"b"*64 for k in HASH_FIELDS})
        self.definition = dict(eventId="123",countryCode="AU",marketType="PLACE",
            inPlay=False,complete=True,status="OPEN",bspReconciled=False,
            numberOfWinners=3,numberOfActiveRunners=5,
            runners=[dict(id=i,status="ACTIVE") for i in range(1,6)])
    def entry(self, offset, definition=None):
        return dict(op="mcm",pt=self.off+offset,mc=[dict(id="1.123",
            marketDefinition=self.definition if definition is None else definition,
            rc=[dict(id=1,ltp=99.0)])])
    def run_data(self, lines):
        encoded=bz2.compress(b"".join(json.dumps(x).encode()+b"\n" for x in lines))
        return project(encoded,dict(self.manifest,
            stream_evidence_sha256=hashlib.sha256(encoded).hexdigest()))
    def test_allowlist_and_boundary(self):
        terminal=dict(self.definition,status="CLOSED",inPlay=True,
                      runners=[dict(id=1,status="WINNER")])
        packet=self.run_data([self.entry(-1000),self.entry(1,terminal)])
        self.assertEqual(len(packet["updates"]),1)
        self.assertNotIn("rc",repr(packet))
        self.assertNotIn("WINNER",repr(packet))
    def test_wrong_off_or_inplay(self):
        with self.assertRaises(ProjectionRejected):
            self.run_data([self.entry(-1000,dict(self.definition,inPlay=True)),self.entry(1)])
        with self.assertRaises(ProjectionRejected):
            self.run_data([self.entry(-1000)])
    def test_ambiguous_outcome_and_terms(self):
        for d in (dict(self.definition,numberOfWinners=2),
                  dict(self.definition,status="CLOSED"),
                  dict(self.definition,eventId="456"),
                  dict(self.definition,complete=False),
                  dict(self.definition,runners=[dict(id=1,status="WINNER")])):
            with self.assertRaises(ProjectionRejected):
                self.run_data([self.entry(-1000,d),self.entry(1)])
    def test_publish_order_and_identity(self):
        with self.assertRaisesRegex(ProjectionRejected,"PUBLISH_ORDER"):
            self.run_data([self.entry(-1000),self.entry(-1000),self.entry(1)])
        wrong=self.entry(-1000); wrong["mc"][0]["id"]="1.999"
        with self.assertRaisesRegex(ProjectionRejected,"MARKET_ID_MISMATCH"):
            self.run_data([wrong,self.entry(1)])
    def test_roster_change(self):
        changed=dict(self.definition,runners=[dict(id=i,status="ACTIVE") for i in range(2,7)])
        with self.assertRaisesRegex(ProjectionRejected,"INCOHERENT_ROSTER"):
            self.run_data([self.entry(-1000),self.entry(-500,changed),self.entry(1)])
    def test_digest_and_truncation(self):
        with self.assertRaisesRegex(ProjectionRejected,"STREAM_DIGEST_MISMATCH"):
            project(bz2.compress(b"x"),self.manifest)
        raw=bz2.compress(b"x\n")[:-2]
        with self.assertRaises(ProjectionRejected):
            project(raw,dict(self.manifest,stream_evidence_sha256=hashlib.sha256(raw).hexdigest()))
    def test_caps(self):
        with self.assertRaisesRegex(ProjectionRejected,"COMPRESSED_LIMIT"):
            project(b"x"*(COMPRESSED_CAP+1), self.manifest)
        raw=bz2.compress(b"x"*(EXPANDED_CAP+1))
        with self.assertRaisesRegex(ProjectionRejected,"EXPANDED_LIMIT"):
            project(raw,dict(self.manifest,stream_evidence_sha256=hashlib.sha256(raw).hexdigest()))
    def test_duplicate_keys(self):
        raw=bz2.compress(b'{"op":"mcm","pt":1,"pt":2}\n')
        with self.assertRaisesRegex(ProjectionRejected,"DUPLICATE_JSON_KEY"):
            project(raw,dict(self.manifest,stream_evidence_sha256=hashlib.sha256(raw).hexdigest()))
