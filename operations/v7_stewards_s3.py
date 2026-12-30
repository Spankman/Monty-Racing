"""EXPERIMENTAL owner-override V7 nudge (30 Dec 2026): stewards S3, raced wide without cover at the last start.

Study 7 (prereg 17 Dec + Amendments 1–2, run 52718563146) left S3 at NEEDS DATA: dev 2020–22 A/E 1.093 on 1,868
next starts (fitted multiplier 1.12), 2023 A/E 1.32 on 385 (Bonferroni 0.92–1.75). Its locked rule says no live
change; the owner chose to override ("1 and 2"). It is labelled experimental, not proven.

Rule: a runner whose immediately previous start (today − days since run) is a QLD stewards report date on which the
horse was flagged 'wide without cover' (non-negated, not cause/unclear), with a gap of 7+ days, gets its V7
probability × 1.12, renormalised and bounded 0.85–1.15. No flag or no data → neutral.
Off switch: MONTY_V7_STEWARDS_S3=off. With/without vectors are kept for live scoring.
"""
from datetime import datetime, timedelta, timezone
import json
import math
import os
from zoneinfo import ZoneInfo

from operations.v7_form_ledger import bounded_normalise, clock

REVISION = 'V7-STEWARDS-S3-EXPERIMENTAL-20261230.1'
MULTIPLIER = 1.12
MIN_GAP = 7
INDEX = 'stewards/live-index/s3.json'
_cache = {}


def enabled():
    return os.getenv('MONTY_V7_STEWARDS_S3', '').strip().lower() not in ('off', 'false', '0', 'disabled')


def index():
    if 'doc' not in _cache:
        doc = None
        try:
            from operations.private_delivery import Sink
            raw = Sink(branch='factor-research').read(INDEX)
            doc = json.loads(raw) if raw else None
        except Exception:  # noqa: BLE001 — a missing index is neutral, never a failure
            doc = None
        _cache['doc'] = (doc or {}).get('horses') or {}
    return _cache['doc']


def name_key(text):
    from research.form_blend_dataset import horse_name
    return horse_name(text)


def last_start(runner, race_day):
    value = runner.get('days_since_run_log')
    if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        return None, None
    days = round(math.expm1(value))
    if days >= 730:
        return None, None
    return (race_day - timedelta(days=days)).isoformat(), days


def adjust(rows, runners, scheduled_start, now=None, flags_index=None):
    if not enabled():
        return rows, None
    start = clock(scheduled_start)
    now = now or datetime.now(timezone.utc)
    if not start or now >= start:
        return rows, None
    before = [row['probability'] for row in rows]
    if not math.isclose(sum(before), 1, abs_tol=1e-6):
        return rows, None
    flagged_index = index() if flags_index is None else flags_index
    if not flagged_index:
        return rows, None
    race_day = start.astimezone(ZoneInfo('Australia/Brisbane')).date()
    by_number = {str(r.get('number')): r for r in runners}
    delta, used = [], {}
    for row in rows:
        runner = by_number.get(str(row['number'])) or {}
        name = name_key(runner.get('name') or runner.get('horse') or row.get('horse'))
        prior, gap = last_start(runner, race_day)
        hit = bool(name and prior and gap is not None and gap >= MIN_GAP and prior in flagged_index.get(name, ()))
        delta.append(math.log(MULTIPLIER) if hit else 0.)
        if hit:
            used[str(row['number'])] = dict(last_start=prior, gap_days=gap)
    if not used:
        return rows, None
    after = bounded_normalise(before, delta)
    out = [dict(row, probability=p) for row, p in zip(rows, after)]
    return out, dict(revision=REVISION, status='APPLIED', experimental=True, multiplier=MULTIPLIER,
                     evidence='Study 7 S3 NEEDS DATA; owner override 30 Dec', flagged=used,
                     without={str(r['number']): p for r, p in zip(rows, before)},
                     with_factors={str(r['number']): p for r, p in zip(rows, after)})
