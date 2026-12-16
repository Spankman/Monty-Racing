from research.fav_vuln import *

p=dict(day=1,grade=("CL",1),rider="old",dist=1400)
p["return"]=False
c=dict(day=91,grade=("CL",2),rider="new",draw=10,dist=1200)
c["return"]=True
assert tests(c,p,12,1.8,1.5,{"old":.2,"new":.1})==set(TESTS+["base"])
p["return"]=True
p['day']=60
c["return"]=False
c.update(day=92,draw=9,dist=1201,grade=("CL",1))
assert tests(c,p,11,2.01,None,{})=={"base","F1"}
assert portfolios([2,2,7])=={}
assert "pair" not in portfolios([2,4,7,7])
assert portfolios([2,3,10,30,31])["band"]==[2,3]
assert portfolios([2,3,3,9])["pair"]==[1,2]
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
                             RACE_NO=1,DISTANCE=1600-200*day,TAB_NUMBER=i+1,SELECTION_NAME=f"Horse{i}",
                             WIN_RESULT="WINNER" if i==2 else "LOSER",WIN_BSP=2+2*i)
                    if day==1 and not i:
                        writer=csv.DictWriter(stream,fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    ks.append(dict(name=f"Horse{i}",tab_number=i+1,barrier=12-i,jockey=f"rider{i}"))
                path=Path("kr/krok",key)
                path.mkdir(parents=True)
                (path/"results.json").write_text(json.dumps(dict(data=[dict(id=day,date=key,track="Test",
                    race_type="t",race_no=1,race_class="BM60",runners=ks)])))
        data,a=evaluate(2020,LimitedKrok("kr/krok",None),{},defaultdict(deque))
        assert a["link_rate"]==1 and len(data["F2","fav"])==1 and not data["F6","fav"]
        assert len(data["F3","fav"])==len(data["F4","fav"])==2
        stats=describe(data["F3","pair"],1)
        assert stats["win_n"]==4 and stats["place_roi"] is None
        assert abs(stats["win_roi"]["value"]-1.86)<1e-8
        import research.fav_vuln as fv
        def simulated(year,*args):
            assert year<=args[0].ceiling
            return data,a
        fv.evaluate=simulated
        fv.decryptor=lambda *args:(None,lambda:None)
        for key in ("KR_SHA","BF_SHA","GITHUB_SHA","GITHUB_RUN_ID","MONTY_RECOVERY_KEY","MONTY_RECOVERY_PASSPHRASE"):
            os.environ[key]="synthetic"
        main()
        result=json.loads(next(Path("out").glob("*.json")).read_text())
        assert result["tests"]["F6"]["decision"]=="NEEDS DATA"
        assert next(Path("out").glob("*.md")).stat().st_size>100
    finally:
        os.chdir(cwd)
print("Study 2 checks passed")
