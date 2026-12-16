"""Entirely invented fixtures. No network, archive or provider."""
import unittest
from research.stewards_excuse import *


def market(day,state="QLD",meeting="fixture"):
    field=[dict(id=i,horse="Fixture "+str(i),tab=i,verified=True,continuous=True,
                WIN_RESULT="WINNER" if i==1 else "LOSER",WIN_BSP=10+i,
                PLACE_RESULT="WINNER" if i<=2 else "LOSER",PLACE_BSP=3+i,
                margin=2,declared_class="BM65") for i in (1,2,3)]
    return dict(day=day,state=state,meeting=meeting,race=1,complete=True,
                runners=field,paid_slots=2,declared_class="BM65")


def report(day):
    return dict(date=day,meeting="fixture",complete=True,races={"1":[dict(horse="Fixture 1",tab=1,comment="Held up",
                role="victim",reviewed=["held_up"])]})


class Checks(unittest.TestCase):
    def setUp(self):
        self.day="2021-03-01"
        self.m=market(self.day)
        self.r=self.m["runners"][0]
        self.doc=report(self.day)
        self.target="2021-03-20"

    def test_clock(self):
        for change in (dict(complete=False),dict(races={}),dict(meeting="other")):
            self.assertIsNone(exposure(self.m,self.r,dict(self.doc,**change),self.target))

    def test_boundaries(self):
        for gap in GAPS:
            for n in (gap-1,gap):
                day=f"2021-03-{1+n:02}"
                self.assertEqual(exposure(self.m,self.r,self.doc,day,gap),
                                 None if n<gap else {"held_up"})
        with self.assertRaises(ValueError):
            exposure(self.m,self.r,self.doc,self.target,4)

    def test_roles(self):
        row=self.doc["races"]["1"][0]
        for role in ("cause","unclear",None,"own"):
            row["role"]=role
            self.assertIsNone(exposure(self.m,self.r,self.doc,self.target))
        for code in OWN:
            row.update(reviewed=[code],role="own_action")
            self.assertEqual(exposure(self.m,self.r,self.doc,self.target),{code})
            for role in ("unclear","cause"):
                row["role"]=role
                self.assertIsNone(exposure(self.m,self.r,self.doc,self.target))

    def test_counts_and_no_skipping(self):
        mid="2021-03-07"
        events=[(self.day,[self.m]),(mid,[market(mid)]),(self.target,[market(self.target)])]
        sets,audit=cohorts(events,{(self.day,"fixture"):self.doc},{})
        a=audit[2021]
        self.assertEqual(a["7d_excluded"],3)
        self.assertEqual(a["7d_control_excluded"],2)
        self.assertEqual(a["7d_incident_excluded"],1)
        self.assertEqual(a["3d_kept"],3)
        self.assertFalse(sets[7])
        self.assertFalse(sets[14])
        self.assertEqual(len(sets[3]["S1",0]),1)

    def test_identity(self):
        item=self.doc["races"]["1"][0]
        item["tab"]=2
        self.assertIsNone(exposure(self.m,self.r,self.doc,self.target))
        item["tab"]=1
        item["reviewed"]=[]
        item["mentions"]=["vet_findings"]
        self.assertIsNone(exposure(self.m,self.r,self.doc,self.target))

    def test_flags(self):
        for code,s in (("blocked_for_run","S1"),("slow_or_awkward_begin","S2"),
                       ("wide_without_cover","S3")):
            for price in (10,30):
                self.assertEqual(classify({code},self.r,dict(self.r,WIN_BSP=price)),{s,"S4","S5","S7"})
        self.assertEqual(classify({"adverse_vet"},self.r,self.r),{"S6"})
        self.assertEqual(classify({"checked"},dict(self.r,margin=None,PLACE_RESULT="LOSER"),
                         dict(self.r,WIN_BSP=31,declared_class="BM70")),{"S1"})

    def test_controls(self):
        target=market(self.target)
        rows,a=cohort([(self.day,[self.m]),(self.target,[target])],{(self.day,"fixture"):self.doc},{})
        self.assertEqual(a[2021]["join_rate"],1)
        self.assertEqual(rows["S1",1][0][-1][0],2)
        self.assertAlmostEqual(rows["S1",0][0][-1][3],9.3)
        target["runners"][1]["continuous"]=False
        target["runners"][2]["continuous"]=False
        rows,_=cohort([(self.day,[self.m]),(self.target,[target])],{(self.day,"fixture"):self.doc},{})
        self.assertFalse(rows)

    def test_intervening(self):
        middle=market("2021-03-05","NSW")
        rows,_=cohort([(self.day,[self.m]),(middle["day"],[middle]),(self.target,[market(self.target)])],
                      {(self.day,"fixture"):self.doc},{})
        self.assertFalse(rows)

    def test_guard(self):
        with self.assertRaises(ValueError):
            cohort([("2024-01-01",[])],{}, {},True)
        with self.assertRaises(ValueError):
            study({},None,None)

    def test_synthetic_replay(self):
        manifest=dict(years=list(range(2020,2024)),source_hashes=["fixture"],
                      backfill_signed_off=True,metadata_verified=True,authorised=True)
        def synthetic(years):
            days=[str(y)+"-01-01" for y in years]
            return [(d,[market(d)]) for d in days],{(d,"fixture"):report(d) for d in days+["2022-01-01"]}
        with self.assertRaises(ValueError):
            study(manifest,None,lambda _:False)
        result=study(manifest,synthetic,lambda _:True)
        self.assertEqual(result["validation"]["S1"]["signal"]["win_n"],1)
        self.assertEqual(set(result["decisions"].values()),{"NEEDS DATA"})
        self.assertEqual(set(result["sensitivity"]),{3,14})
        self.assertEqual(result["primary_days"],7)
        json.dumps(result,allow_nan=False)
