"""P0 #837. Native runner acceptance only. No provider, publication or scoring credentials."""
import importlib.util
import json
import os
import platform
import statistics
import sys
import time
import unittest
from datetime import datetime, timezone

from operations import race_index
from test_race_index import RaceIndex


def fenced(winner, candidate, attempt):
    return bool(winner and candidate and winner == candidate and str(attempt) == "1")


def main():
    if not fenced(os.getenv("CLAIM_ID"), os.getenv("OWN_ID"), os.getenv("GITHUB_RUN_ATTEMPT")):
        raise SystemExit("No exclusive grant")
    if any(os.environ.get(x) for x in ("PUNTERSEDGE_API_KEY", "KROK_API_KEY", "MONTY_PRIVATE_RESULTS_TOKEN",
                                        "BETFAIR_PASSWORD", "GH_TOKEN", "GITHUB_TOKEN")):
        raise SystemExit("Unexpected credential")
    if os.environ.get("RUNNER_OS") == "Windows" and sys.platform != "win32":
        raise SystemExit("Wrong interpreter")
    def offline(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"):
            raise RuntimeError("offline replay only")
    sys.addaudithook(offline)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RaceIndex)
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or result.testsRun < 5:
        raise SystemExit(1)
    case = RaceIndex("test_newcastle_r5_newest_assessment_found")
    case.setUp()
    now = datetime(2026, 12, 8, 5, 15, tzinfo=timezone.utc)
    samples = []
    for _ in range(500):
        start = time.perf_counter_ns()
        record = race_index.lookup(case.index, "Newcastle", 5, now=now)
        if record["run_id"] != "run-b" or not record["prices"].startswith("EXPIRED"):
            raise SystemExit("Fixture mismatch")
        samples.append((time.perf_counter_ns() - start) / 1e6)
    print(json.dumps(dict(platform=sys.platform, python=platform.python_version(), runner=os.getenv("RUNNER_NAME"),
                          lane=os.getenv("LANE"), claim=os.getenv("CLAIM_ID"), tests=result.testsRun,
                          lookup_p50_ms=statistics.median(samples), lookup_p95_ms=sorted(samples)[474],
                          dependencies={x: bool(importlib.util.find_spec(x)) for x in
                                        ("numpy","scipy","pandas","sklearn","PIL","bs4","tzdata")},
                          provider_calls=0)))


if __name__ == "__main__":
    main()
