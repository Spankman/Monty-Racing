from research.trainer_intent import *

p=dict(day=1,grade=("BM",70),dist=1600,rider="a",close=True)
p["return"]=True
c=dict(day=50,grade=("BM",65),dist=1200,rider="b")
r={"a":.10,"b":.15}
assert moves(c,p,r,"t",{("t","T1"):(30,7,4)})==set(TESTS)
assert "T5" not in moves(c,p,r,"t",{("t","T1"):(29,7,4)})
assert "T5" not in moves(c,p,r,"t",{("t","T1"):(30,5,4.5)})
assert moves(c,dict(p,close=False),r,"t",{})=={"T2"}
assert moves(c,None,r,"t",{})==set()
assert "T3" not in moves(dict(c,day=91),p,r,"t",{})
assert band(10)==band(30)=="10-30"
assert LimitedKrok(".",None).folder("2023-01-01")==[]
assert LimitedKrok(".",None).folder("2024-01-01")==[]
import tempfile,gzip,csv
with tempfile.TemporaryDirectory() as tmp:
    cwd=os.getcwd()
    os.chdir(tmp)
    try:
        Path("bf/betfair").mkdir(parents=True)
        with gzip.open("bf/betfair/ANZ_Thoroughbreds_2020_01.csv.gz","wt") as stream:
            for day in (1,2):
                key=f"2020-01-0{day}"
                ks=[]
                for i in range(12):
                    row=dict(LOCAL_MEETING_DATE=key,WIN_MARKET_ID=day,STATE_CODE="NSW",TRACK="Test",
                             RACE_NO=1,DISTANCE=2000-400*day,TAB_NUMBER=i+1,SELECTION_NAME=f"Horse{i}",
                             WIN_RESULT="WINNER" if i==2 else "LOSER",WIN_BSP=2+2*i)
                    if day==1 and not i:
                        writer=csv.DictWriter(stream,fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    ks.append(dict(name=f"Horse{i}",tab_number=i+1,barrier=12-i,jockey=f"rider{i}",trainer="A",margin=2))
                path=Path("kr/krok",key)
                path.mkdir(parents=True)
                (path/"results.json").write_text(json.dumps(dict(data=[dict(id=day,date=key,track="Test",
                    race_type="t",race_no=1,race_class="BM60",runners=ks)])))
        data,a=evaluate(2020,LimitedKrok("kr/krok",None),{},defaultdict(deque),{})
        assert a["link_rate"]==1 and len(data["T4"])==1
        stats=describe(data["T4"],1)
        assert stats["win_n"]==12 and stats["place_roi"] is None
        assert abs(stats["win_roi"]["value"]+.5)<1e-8
        import research.trainer_intent as fv
        def simulated(year,*args):
            assert year<=args[0].ceiling
            return data,a
        fv.evaluate=simulated
        fv.decryptor=lambda *args:(None,lambda:None)
        for key in ("KR_SHA","BF_SHA","GITHUB_SHA","GITHUB_RUN_ID","MONTY_RECOVERY_KEY","MONTY_RECOVERY_PASSPHRASE"):
            os.environ[key]="synthetic"
        main()
        result=json.loads(next(Path("out").glob("*.json")).read_text())
        assert result["tests"]["T6a"]["decision"]=="NEEDS DATA"
        assert next(Path("out").glob("*.md")).stat().st_size>100
    finally:
        os.chdir(cwd)
print("Study 3 checks passed")
