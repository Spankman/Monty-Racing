"""Astra historical inventory only; no prices, downloads, orders or results.

Run only on the owner-approved Australian home runner with existing Betfair
credentials injected into the process environment. No credentials or session
tokens are written or emitted. The only historical endpoint is the documented
GetAdvBasketDataSize. No retries, redirect following, or fallback host.
"""
import calendar
import datetime as dt
import json
import math
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import unittest

LOGIN = "https://identitysso.betfair.com.au/api/login"
COUNT = "https://historicdata.betfair.com.au/api/GetAdvBasketDataSize"
FIRST = dt.date(2020, 1, 1)
LAST = dt.date(2022, 12, 31)
ANCHORS = {"2020-01": 2749, "2020-02": 2750, "2020-03": 2731}
PREVIOUS_TOTAL = 98648
CREDENTIALS = ("BETFAIR_APP_KEY", "BETFAIR_USERNAME", "BETFAIR_PASSWORD")


class InventoryError(Exception):
    pass


class TransportError(InventoryError):
    """Sanitized phase + category; never stores the underlying exception."""
    def __init__(self, phase, category, detail=None):
        super().__init__("TRANSPORT_BLOCKED")
        self.phase = phase
        self.category = category
        self.detail = detail


def transport_category(exc):
    # Never stringify exceptions, response bodies, headers, hostnames or credentials.
    if isinstance(exc, urllib.error.HTTPError):
        return "HTTP_STATUS", exc.code
    if isinstance(exc, urllib.error.URLError):
        exc = exc.reason
    if isinstance(exc, ssl.SSLCertVerificationError):
        return "TLS_CERTIFICATE", getattr(exc, "verify_code", None)
    if isinstance(exc, ssl.SSLError):
        return "TLS_PROTOCOL", getattr(exc, "errno", None)
    if isinstance(exc, socket.gaierror):
        return "DNS", exc.errno
    if isinstance(exc, TimeoutError):
        return "TIMEOUT", None
    if isinstance(exc, ConnectionRefusedError):
        return "CONNECTION_REFUSED", exc.errno
    if isinstance(exc, ConnectionResetError):
        return "CONNECTION_RESET", exc.errno
    if isinstance(exc, OSError):
        return "OS_NETWORK", getattr(exc, "winerror", None) or exc.errno
    return "UNCLASSIFIED_TRANSPORT", None


# Only reveal exact known Betfair hostnames and non-account-specific routes.
_REDIRECT_HOSTS = frozenset({
    "historicdata.betfair.com", "historicdata.betfair.com.au", "identitysso.betfair.com",
    "identitysso.betfair.com.au", "www.betfair.com", "www.betfair.com.au",
    "betfair.com", "betfair.com.au", "myaccount.betfair.com", "myaccount.betfair.com.au",
})
_REDIRECT_PATHS = frozenset({
    "/", "/home", "/login", "/mydata", "/apidocs", "/api/login",
    "/api/GetAdvBasketSize", "/api/GetAdvBasketDataSize",
    "/ExchangeHistoricalStore/v1.0/api/GetAdvBasketSize",
    "/ExchangeHistoricalStore/v1.0/api/GetAdvBasketDataSize",
})


def redirect_metadata(original, status, location):
    # Parse only. Never follow redirects or disclose an arbitrary path/hostname.
    try:
        target = urllib.parse.urlsplit(urllib.parse.urljoin(original, location))
        host = target.hostname
        known = host in _REDIRECT_HOSTS
        path = target.path or "/"
        return {
            "http_status": status if status in (301, 302, 303, 307, 308) else None,
            "scheme": target.scheme if target.scheme in ("http", "https") else "OTHER",
            "host": host if known else "OTHER_HOST",
            "path": path if known and path in _REDIRECT_PATHS else "OTHER_PATH",
            "query_present": bool(target.query),
            "fragment_present": bool(target.fragment),
            "userinfo_present": target.username is not None or target.password is not None,
        }
    except (TypeError, ValueError):
        return {"http_status": status if status in (301, 302, 303, 307, 308) else None,
                "destination": "UNPARSEABLE"}


class RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        original = req.full_url if req is not None else ""
        phase = ("AU_SSO_LOGIN" if original == LOGIN else "HISTORICAL_COUNT"
                 if original == COUNT else "UNKNOWN")
        raise TransportError(phase, "REDIRECT_REJECTED",
                             redirect_metadata(original, code, newurl))


def request_json(url, body, headers):
    if url not in (LOGIN, COUNT):
        raise InventoryError("ENDPOINT_REJECTED")
    request = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Accept": "application/json", **headers})
    opener = urllib.request.build_opener(RejectRedirect())
    phase = "AU_SSO_LOGIN" if url == LOGIN else "HISTORICAL_COUNT"
    try:
        with opener.open(request, timeout=15) as response:
            if response.geturl() != url:
                raise InventoryError("ENDPOINT_REJECTED")
            if response.headers.get_content_type() != "application/json":
                raise InventoryError("CONTENT_TYPE_REJECTED")
            data = response.read(65537)
        if len(data) > 65536:
            raise InventoryError("RESPONSE_TOO_LARGE")
        return json.loads(data)
    except (urllib.error.URLError, OSError) as error:
        category, detail = transport_category(error)
        raise TransportError(phase, category, detail) from None
    except TransportError:
        raise
    except InventoryError as error:
        raise TransportError(phase, error.args[0]) from None
    except (ValueError, UnicodeError):
        raise TransportError(phase, "INVALID_JSON") from None


def filters(start, end):
    if type(start) is not dt.date or type(end) is not dt.date or not FIRST <= start <= end <= LAST:
        raise InventoryError("DATE_RANGE_REJECTED")
    return {"sport": "Horse Racing", "plan": "Basic Plan",
            "fromDay": start.day, "fromMonth": start.month, "fromYear": start.year,
            "toDay": end.day, "toMonth": end.month, "toYear": end.year,
            "eventId": None, "eventName": None, "marketTypesCollection": ["PLACE"],
            "countriesCollection": ["AU"], "fileTypeCollection": ["M"]}


def count(token, start, end, post=request_json):
    if not isinstance(token, str) or not token:
        raise InventoryError("NO_SESSION")
    response = post(COUNT, json.dumps(filters(start, end)).encode("utf-8"),
                    {"Content-Type": "application/json", "ssoid": token})
    if not isinstance(response, dict) or set(response) != {"fileCount", "totalSizeMB"}:
        raise InventoryError("COUNT_SCHEMA_REJECTED")
    n, mb = response["fileCount"], response["totalSizeMB"]
    if type(n) is not int or not 0 <= n <= 1_000_000 or type(mb) not in (int, float) or not math.isfinite(mb) or not 0 <= mb <= 100_000:
        raise InventoryError("COUNT_VALUE_REJECTED")
    return {"file_count": n, "size_mb": mb}


def login(credentials, post=request_json):
    key, username, password = credentials
    if not all(isinstance(v, str) and v for v in credentials):
        raise InventoryError("CREDENTIALS_MISSING")
    response = post(LOGIN, urllib.parse.urlencode({"username": username, "password": password}).encode(),
                    {"X-Application": key, "Content-Type": "application/x-www-form-urlencoded"})
    if not isinstance(response, dict) or response.get("status") != "SUCCESS" or not isinstance(response.get("token"), str) or not response["token"]:
        raise InventoryError("LOGIN_FAILED")
    return response["token"]


def inventory(token, post=request_json, pace=time.sleep):
    # One cross-channel canary, then only the 33 previously unmeasured months.
    march = count(token, dt.date(2020, 3, 1), dt.date(2020, 3, 31), post)
    if march["file_count"] != ANCHORS["2020-03"]:
        raise InventoryError("MARCH_ANCHOR_MISMATCH")
    result = {m: {"file_count": n, "source": "previous portal"} for m, n in ANCHORS.items()}
    result["2020-03"] = {**march, "source": "API cross-check"}
    for year in range(2020, 2023):
        for month in range(1, 13):
            key = f"{year}-{month:02}"
            if key in result:
                continue
            pace(0.5)
            result[key] = {**count(token, dt.date(year, month, 1),
                                  dt.date(year, month, calendar.monthrange(year, month)[1]), post),
                           "source": "API"}
    pace(0.5)
    full = count(token, FIRST, LAST, post)
    total = sum(row["file_count"] for row in result.values())
    return {"status": "RECONCILED" if total == full["file_count"] == PREVIOUS_TOTAL else "COUNT_MISMATCH",
            "months": result, "sum_months": total, "full_period_api": full,
            "previous_full_portal_count": PREVIOUS_TOTAL,
            "difference_sum_api": total - full["file_count"],
            "difference_api_portal": full["file_count"] - PREVIOUS_TOTAL,
            "qualified_research_fields": None}


class Tests(unittest.TestCase):
    def test_transport_category(self):
        cases = [
            (urllib.error.URLError(socket.gaierror(11001, "secret")), ("DNS", 11001)),
            (urllib.error.URLError(TimeoutError("secret")), ("TIMEOUT", None)),
            (urllib.error.URLError(ssl.SSLCertVerificationError(1, "secret")), ("TLS_CERTIFICATE", None)),
            (urllib.error.HTTPError("https://example.com/secret", 403, "secret", {}, None), ("HTTP_STATUS", 403)),
            (urllib.error.URLError(ConnectionRefusedError(10061, "secret")), ("CONNECTION_REFUSED", 10061)),
            (urllib.error.URLError("secret"), ("UNCLASSIFIED_TRANSPORT", None)),
        ]
        for failure, expected in cases:
            self.assertEqual(transport_category(failure), expected)

    def test_transport_reports_fixed_phase(self):
        from unittest.mock import patch, Mock
        for url, phase in ((LOGIN, "AU_SSO_LOGIN"), (COUNT, "HISTORICAL_COUNT")):
            opener = Mock()
            opener.open.side_effect = urllib.error.URLError(socket.gaierror(11001, "secret"))
            with patch("urllib.request.build_opener", return_value=opener):
                with self.assertRaises(TransportError) as caught:
                    request_json(url, b"", {})
            self.assertEqual(caught.exception.phase, phase)
            self.assertEqual(caught.exception.category, "DNS")
            self.assertNotIn("secret", str(caught.exception))

    def test_redirect_destination_redaction(self):
        data = redirect_metadata(COUNT, 302, "https://historicdata.betfair.com.au/api/GetAdvBasketDataSize?secret=value#private")
        self.assertEqual(data["host"], "historicdata.betfair.com.au")
        self.assertEqual(data["path"], "/api/GetAdvBasketDataSize")
        self.assertTrue(data["query_present"])
        self.assertTrue(data["fragment_present"])
        self.assertNotIn("secret", json.dumps(data))
        data = redirect_metadata(COUNT, 307, "https://name:password@random-account.example/private/1234?token=abc")
        self.assertEqual(data["host"], "OTHER_HOST")
        self.assertEqual(data["path"], "OTHER_PATH")
        self.assertTrue(data["userinfo_present"])
        self.assertNotIn("random-account", json.dumps(data))
        self.assertNotIn("password", json.dumps(data))
        self.assertNotIn("1234", json.dumps(data))

    def test_redirect_no_follow_and_phase(self):
        from unittest.mock import patch, Mock
        request = urllib.request.Request(COUNT)
        handler = RejectRedirect()
        with self.assertRaises(TransportError) as direct:
            handler.redirect_request(request, None, 307, "", {}, "https://historicdata.betfair.com.au/api/GetAdvBasketDataSize")
        self.assertEqual(direct.exception.phase, "HISTORICAL_COUNT")
        self.assertEqual(direct.exception.detail["http_status"], 307)
        opener = Mock()
        opener.open.side_effect = direct.exception
        with patch("urllib.request.build_opener", return_value=opener):
            with self.assertRaises(TransportError) as caught:
                request_json(COUNT, b"", {})
        self.assertEqual(opener.open.call_count, 1)
        self.assertEqual(caught.exception.detail["host"], "historicdata.betfair.com.au")

    def test_filter_leap(self):
        p = filters(dt.date(2020, 2, 1), dt.date(2020, 2, 29))
        self.assertEqual(p["toDay"], 29)
        self.assertEqual(p["countriesCollection"], ["AU"])
        self.assertEqual(p["marketTypesCollection"], ["PLACE"])
        self.assertEqual(p["fileTypeCollection"], ["M"])

    def test_locked_dates(self):
        for a, b in [(dt.date(2019,12,31), FIRST), (LAST,dt.date(2023,1,1)), (LAST,FIRST)]:
            with self.assertRaises(InventoryError):
                filters(a,b)

    def test_endpoint_lock(self):
        self.assertEqual(COUNT, "https://historicdata.betfair.com.au/api/GetAdvBasketDataSize")
        for url in ("https://example.com",
                    "https://historicdata.betfair.com/api/GetAdvBasketDataSize",
                    "https://historicdata.betfair.com.au/api/DownloadFile",
                    "https://historicdata.betfair.com.au/api/DownloadListOfFiles"):
            with self.assertRaises(InventoryError):
                request_json(url, b"", {})

    def test_redirect(self):
        with self.assertRaises(InventoryError):
            RejectRedirect().redirect_request(None,None,302,"",{}, "https://example.com")

    def test_invalid_count(self):
        for response in ([], {"fileCount": True, "totalSizeMB": 2}, {"fileCount": 1, "totalSizeMB": -1},
                         {"fileCount": 1, "totalSizeMB": 2, "data": "unexpected"}):
            with self.assertRaises(InventoryError):
                count("synthetic", FIRST, LAST, lambda *a: response)

    def test_missing_login(self):
        with self.assertRaises(InventoryError):
            login(("","",""), lambda *a: self.fail("request not allowed"))

    def test_canary_stops(self):
        calls = []
        def fake(*args):
            calls.append(args[0])
            return {"fileCount": 1, "totalSizeMB": 1}
        with self.assertRaisesRegex(InventoryError, "MARCH_ANCHOR_MISMATCH"):
            inventory("synthetic", fake, lambda s: None)
        self.assertEqual(calls, [COUNT])

    def test_full_inventory(self):
        calls = []
        def fake(url, body, headers):
            self.assertEqual(url, COUNT)
            self.assertEqual(headers["ssoid"], "synthetic")
            p = json.loads(body)
            calls.append(p)
            self.assertEqual(p["marketTypesCollection"], ["PLACE"])
            self.assertEqual(p["countriesCollection"], ["AU"])
            self.assertEqual(p["fileTypeCollection"], ["M"])
            n = 2731 if p["fromMonth"] == 3 and p["fromYear"] == 2020 else 2740
            if p["fromYear"] != p["toYear"]:
                n = 8230 + 33 * 2740
            return {"fileCount": n, "totalSizeMB": 5}
        out = inventory("synthetic", fake, lambda s: None)
        self.assertEqual(len(calls), 35)
        self.assertEqual(len(out["months"]), 36)
        self.assertEqual(out["difference_sum_api"], 0)
        self.assertEqual(out["status"], "COUNT_MISMATCH")
        self.assertIsNone(out["qualified_research_fields"])


def main():
    if sys.argv[1:] == ["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
        return
    if sys.argv[1:] or os.environ.get("MONTY_ASTRA_METADATA") != "on" or sys.platform != "win32":
        print(json.dumps({"status": "NOT_AUTHORISED_HOME_RUNNER"}))
        raise SystemExit(1)
    try:
        token = login(tuple(os.environ.get(k, "") for k in CREDENTIALS))
        print(json.dumps({"phase": "AU_SSO_LOGIN", "status": "SUCCESS"}), flush=True)
        report = inventory(token)
        print(json.dumps(report, sort_keys=True))
        raise SystemExit(0 if report["status"] == "RECONCILED" else 2)
    except TransportError as exc:
        print(json.dumps({"status": "BLOCKED", "phase": exc.phase,
                          "category": exc.category, "detail": exc.detail}))
        raise SystemExit(1)
    except Exception as exc:
        # Do not print exception messages, response bodies, headers or credentials.
        status = exc.args[0] if type(exc) is InventoryError else type(exc).__name__
        print(json.dumps({"status": "BLOCKED", "reason": status}))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
