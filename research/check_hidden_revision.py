from research.hidden_form_revision import *

p=dict(lost=True,margin=2,poor=True,grade=grade("Class 4"),distance=1200,vol=500,min=2,bsp=6)
assert flags(p,grade("CL3"),1400)=={"H2R","H3","small_margin"}
assert flags(dict(p,margin=None,vol=499),grade("CL3"),1400)==set()
assert "H3" in flags(dict(p,min=3,bsp=12),None,None)
assert not flags(None,None,1200)
assert grade("Group 1")>grade("Listed")
assert grade("2yo BM64") is None
assert "H2R" not in flags(dict(p,grade=grade("BM68")),grade("BM64"),1200)
assert "same_trip_grade" in flags(p,p["grade"],1200)
assert LimitedKrok(".",None).folder("2023-01-01")==[]
assert LimitedKrok(".",None).folder("2024-01-01")==[]
assert np.allclose(settle([3,5,2],[1,0,0],np.array([True,True,False]),1)[2],.93)
assert np.isclose(sum(fair([1.1,4,7],2)),2)
a=defaultdict(list)
f=[dict(WIN_RESULT=y,WIN_BSP=2) for y in ("WINNER","LOSER")]
for i in range(3):
    record(a,str(i),f,None,"unknown",[{"H3"},set()],Counter())
s=summary(a["H3"],fit(a["H3"]))
assert s["win_ae"]["value"]==2 and s["place_ae"] is None and s["gain"]["value"]>0
assert verdict(s,s,1)=="NEEDS NEW DATA"
print("offline checks passed")

import tempfile
with tempfile.TemporaryDirectory() as temp:
    old=os.getcwd()
    os.chdir(temp)
    try:
        Path("bf/betfair").mkdir(parents=True)
        with gzip.open("bf/betfair/ANZ_Thoroughbreds_2020_01.csv.gz","wt") as out:
            for day in range(1,5):
                datekey=f"2020-01-0{day}"
                runners=[]
                for i in range(1,9):
                    horse=f"Test {i}"
                    runners.append(dict(tab_number=i,name=horse,margin=1.5,finish_position=i))
                    row=dict(LOCAL_MEETING_DATE=datekey,WIN_MARKET_ID=str(day),STATE_CODE="NSW",
                             TRACK="Test",RACE_NO="1",DISTANCE=1200,TAB_NUMBER=i,SELECTION_NAME=horse,
                             WIN_RESULT="WINNER" if i==1 else "LOSER",WIN_BSP=8,
                             WIN_INPLAY_MIN_PRICE_TAKEN=2,WIN_INPLAY_VOLUME=600)
                    if day==1 and i==1:
                        writer=csv.DictWriter(out,fieldnames=list(row))
                        writer.writeheader()
                    if not(day==3 and i==8):
                        writer.writerow(row)
                folder=Path("kr/krok",datekey)
                folder.mkdir(parents=True)
                race=dict(id=day,date=datekey,track="Test",race_type="t",race_no=1,
                          race_class=f"BM{80-day*5}",runners=runners)
                (folder/"results.json").write_text(json.dumps(dict(data=[race])))
        rows,audit=replay(2020,LimitedKrok("kr/krok",None),{})
        assert [x[-1][0] for x in rows["H3"]]==[7,6,6]
        assert [x[-1][0] for x in rows["H2R"]]==[3,2,2]
        assert audit["krok_starters"]==32
    finally:
        os.chdir(old)
print("replay checks passed")
