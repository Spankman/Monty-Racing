from research.matching_dev import *
assert LimitedKrok(".",None).folder("2023-01-01")==[]
links=[True,False,True]
assert opposition([2,3,4],[1,3,4],links,[True]*3,True)==[{"F5_fav"},set(),{"F5_pair","F5_third"}]
assert not any(opposition([2,3,4],[1,3,4],[False,True,True],[True]*3,True))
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
                    race_type="t",race_no=1,race_class="BM60",runners=ks[:-1])])))
        def trial(ind):
            picked=defaultdict(set)
            data,a=evaluate(2020,LimitedKrok("kr/krok",None),{},defaultdict(deque),{},ind,picked)
            return data,picked,a
        before,x,a=trial(False)
        after,y,b=trial(True)
        assert a==b and a["linked"]==22 and not x["F3_fav"] and len(y["F3_fav"])==2
        assert len(y["F3_band"])==14 and x["T4"]==y["T4"]
        import research.matching_dev as md
        def fake(decrypt,ind):
            data,picked,a=trial(ind)
            return {k:describe(data[k],1) for k in KEYS},picked,{2020:a}
        md.replay=fake
        md.decryptor=lambda *args:(None,lambda:None)
        for key in ("GITHUB_RUN_ID","MONTY_RECOVERY_KEY","MONTY_RECOVERY_PASSPHRASE"):
            os.environ[key]="synthetic"
        main()
        assert json.loads(next(Path("out").glob("*.json")).read_text())["tests"]["F3_band"]["net"]==14
    finally:
        os.chdir(cwd)
print("matching checks passed")
