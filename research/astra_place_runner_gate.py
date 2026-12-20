"""Status-only bounded morning Windows home-runner wrapper for pinned source preflight.
No new Betfair calls, raw archives in logs or external reports. The inactive
workflow template establishes restricted ACLs on NEW dedicated directories.
"""
import json
import os
from pathlib import Path
import sys
import unittest
from datetime import date, datetime, timedelta, timezone

from research.astra_place_source_preflight import DAYS

ZONE = timezone(timedelta(hours=10))
RUN_DATE = date(2026,12,21)
# The owner approved daytime sharing; this specific run must start by 07:20,
# leaving a large margin before the protected 08:10 morning capture.
START_MINUTE, LAST_START_MINUTE = 410, 440
COUNTS = frozenset(("result_race_candidates","result_clock_key_present",
    "meeting_race_candidates","meeting_clock_key_present","meeting_dated_roster_key_present",
    "place_market_candidates","ambiguous_market_or_race","missing_or_ambiguous_race",
    "unique_venue_number_candidates","missing_race_identity","roster_not_exact",
    "exact_tab_name_roster_candidates","active_roster_gt_three_candidates"))
ZERO = frozenset(("verified_actual_off","verified_market_event_rosters","eligible_fields"))


def gate(env, now, platform):
    name=env.get("MONTY_ASTRA_EXPECTED_RUNNER")
    return (platform=="win32" and now.tzinfo is not None
        and now.astimezone(ZONE).date()==RUN_DATE
        and START_MINUTE<=now.astimezone(ZONE).hour*60+now.astimezone(ZONE).minute<=LAST_START_MINUTE
        and env.get("GITHUB_ACTIONS")=="true"
        and env.get("GITHUB_REPOSITORY")=="Spankman/Monty-Private-Archive"
        and env.get("GITHUB_RUN_ATTEMPT")=="1" and env.get("RUNNER_OS")=="Windows"
        and env.get("RUNNER_ENVIRONMENT")=="self-hosted"
        and bool(name) and env.get("RUNNER_NAME")==name
        and env.get("MONTY_ASTRA_OWNER_LOCAL")=="on"
        and env.get("MONTY_ASTRA_LOCAL_ACL_VERIFIED")=="on"
        and env.get("GITHUB_RUN_ID","").isdigit())


def safe_report(report):
    """Exact fixed dates and allowlisted nonnegative integers only."""
    if type(report) is not dict or set(report)!=set(DAYS):
        return False
    for fields in report.values():
        if type(fields) is not dict or not ZERO|{"download_authorised"}<=set(fields):
            return False
        if fields["download_authorised"] is not False:
            return False
        if set(fields)-COUNTS-ZERO-{"download_authorised"}:
            return False
        if any(type(fields[k]) is not int or fields[k]!=0 for k in ZERO):
            return False
        if any(type(fields[k]) is not int or not 0<=fields[k]<=10000 for k in set(fields)&COUNTS):
            return False
    return True


def main():
    env=os.environ
    if len(sys.argv)!=2 or not gate(env,datetime.now(ZONE),sys.platform):
        print("BLOCKED: PRIVATE_MORNING_WINDOW_GUARD")
        return 1
    try:
        root=Path(sys.argv[1]).resolve()
        # Directory created by the workflow only after restricting Windows ACL.
        report_dir=Path(env["LOCALAPPDATA"])/"MontyAstraPrivate"/env["GITHUB_RUN_ID"]
        if not report_dir.is_dir() or report_dir.resolve()!=report_dir:
            raise ValueError("REPORT_PATH")
        output=report_dir/"source-preflight-counts.json"
        if output.exists():
            raise ValueError("NO_OVERWRITE")
        from research.astra_place_source_preflight import local_run
        report=local_run(root)
        if not safe_report(report):
            raise ValueError("REPORT_ALLOWLIST")
        # Owner-local aggregate only. No upload, no output to Actions beyond state.
        with output.open("x",encoding="utf-8") as f:
            json.dump(report,f,sort_keys=True)
        print("SOURCE_DIAGNOSTIC_COMPLETE_NO_ACQUISITION")
        return 0
    except Exception:
        print("BLOCKED: PRIVATE_SOURCE_CHECK_OR_REPORT")
        return 1


class Tests(unittest.TestCase):
    def setUp(self):
        self.env=dict(GITHUB_ACTIONS="true",GITHUB_REPOSITORY="Spankman/Monty-Private-Archive",
            GITHUB_RUN_ATTEMPT="1",RUNNER_OS="Windows",RUNNER_ENVIRONMENT="self-hosted",
            RUNNER_NAME="synthetic",MONTY_ASTRA_EXPECTED_RUNNER="synthetic",
            MONTY_ASTRA_OWNER_LOCAL="on",MONTY_ASTRA_LOCAL_ACL_VERIFIED="on",GITHUB_RUN_ID="1")
        self.now=datetime(2026,12,21,7,0,tzinfo=ZONE)
    def test_authorised_shape(self):
        self.assertTrue(gate(self.env,self.now,"win32"))
    def test_other_runner_or_no_consent(self):
        for key in self.env:
            if key=="GITHUB_RUN_ID":
                value="invalid"
            else:
                value=""
            self.assertFalse(gate(dict(self.env,**{key:value}),self.now,"win32"))
        self.assertFalse(gate(self.env,self.now,"linux"))
    def test_brisbane_window(self):
        for now in (datetime(2026,12,21,6,49,tzinfo=ZONE),
                    datetime(2026,12,21,7,21,tzinfo=ZONE),
                    datetime(2026,12,22,7,0,tzinfo=ZONE)):
            self.assertFalse(gate(self.env,now,"win32"))
    def test_report_allowlist(self):
        row=dict(verified_actual_off=0,verified_market_event_rosters=0,
                 eligible_fields=0,download_authorised=False,result_clock_key_present=1)
        data={d:dict(row) for d in DAYS}
        self.assertTrue(safe_report(data))
        for change in ({"raw":"secret"},{"eligible_fields":1},{"download_authorised":True},
                       {"result_clock_key_present":"text"},{"result_clock_key_present":-1}):
            self.assertFalse(safe_report(dict(data,**{DAYS[0]:dict(row,**change)})))
        self.assertFalse(safe_report({DAYS[0]:row}))


if __name__=="__main__":
    if sys.argv[1:]==["--self-test"]:
        unittest.main(argv=[sys.argv[0]])
    else:
        raise SystemExit(main())
