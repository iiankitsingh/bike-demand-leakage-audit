import csv,json,math,hashlib,sys,random
from datetime import datetime,timedelta
from pathlib import Path
from collections import defaultdict
START=datetime(2012,1,1)
END=datetime(2013,1,1)
CUTOFF=START-timedelta(hours=168)
HORIZONS=(24,48,168)
METHODS=("calendar","daily_nearest","daily_mean","weekly_nearest","weekly_mean","blend")
LAGS={h:(h+24,h+48,168*(h//168+1),168*(h//168+2)) for h in HORIZONS}
ALL_LAGS=sorted(set(l for x in LAGS.values() for l in x))
SOURCE_SHA="e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
def load(path):
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==SOURCE_SHA
    out={}
    with open(path,newline="") as f:
        for r in csv.DictReader(f):
            t=datetime.fromisoformat(r["dteday"])+timedelta(hours=int(r["hr"]))
            assert t not in out
            out[t]=int(r["cnt"])
            assert int(r["cnt"])==int(r["casual"])+int(r["registered"])
    assert len(out)==17379
    return out
def calendar_fit(rows):
    groups=defaultdict(list)
    for t,y in rows.items():
        if t<CUTOFF: groups[(t.weekday(),t.hour)].append(y)
    assert len(groups)==168
    return {k:math.fsum(v)/len(v) for k,v in groups.items()}
def predict(rows,clf,t,h):
    issue=t-timedelta(hours=h)
    needed=[t-timedelta(hours=l) for l in LAGS[h]]
    assert all(k<issue for k in needed)
    a,b,c,d=[rows[k] for k in needed]
    daily=(a+b)/2; weekly=(c+d)/2
    return (clf[(t.weekday(),t.hour)],a,daily,c,weekly,(daily+weekly)/2)
def forecasts(rows):
    calendar=calendar_fit(rows)
    out=[]
    for t in sorted(rows):
        if not START<=t<END or any(t-timedelta(hours=l) not in rows for l in ALL_LAGS):continue
        q={"timestamp":str(t),"actual":rows[t],"fold":(t.month-1)//2+1,"weekend":int(t.weekday()>=5)}
        for h in HORIZONS:
            q[f"issue_{h}"]=str(t-timedelta(hours=h))
            for m,v in zip(METHODS,predict(rows,calendar,t,h)):q[f"{m}_{h}"]=v
        out.append(q)
    return out
def metrics(rows,key):
    er=[r[key]-r["actual"] for r in rows]
    return {"n":len(er),"mae":math.fsum(abs(e) for e in er)/len(er),"rmse":math.sqrt(math.fsum(e*e for e in er)/len(er)),"bias":math.fsum(er)/len(er)}
def pct(a,p):
    z=sorted(a);x=(len(z)-1)*p;i=int(x)
    return z[i]+(x-i)*(z[min(i+1,len(z)-1)]-z[i])
CONTRASTS=("blend","weekly_mean","daily_mean")
def bootstrap(records,d):
    byfold=defaultdict(list)
    for r in records:byfold[r["fold"]].append(r)
    blocks={}
    for k,rs in sorted(byfold.items()):
        anchor=datetime(2012,2*k-1,1)
        byblock=defaultdict(list)
        for r in rs:byblock[(datetime.fromisoformat(r["timestamp"])-anchor).days//d].append(r)
        blocks[k]=[(len(q),[math.fsum(abs(r[m+"_168"]-r["actual"])-abs(r[m+"_24"]-r["actual"]) for r in q) for m in CONTRASTS]) for q in byblock.values()]
    rng=random.Random(1973); sims=[[] for m in CONTRASTS]
    for _ in range(2000):
        z=[rng.choice(block) for block in blocks.values() for __ in block];n=sum(x[0] for x in z)
        for j in range(len(CONTRASTS)):sims[j].append(math.fsum(x[1][j] for x in z)/n)
    return {"blocks_per_fold":{k:len(v) for k,v in blocks.items()},"ci":{m:[pct(z,.025),pct(z,.975)] for m,z in zip(CONTRASTS,sims)}}
def summarize(rows,records):
    methods={f"{m}_{h}":metrics(records,f"{m}_{h}") for h in HORIZONS for m in METHODS}
    return {"source_sha256":SOURCE_SHA,"protocol_sha256":hashlib.sha256(Path(__file__).with_name("PROTOCOL.md").read_bytes()).hexdigest(),
        "python":sys.version.split()[0],"expected_hours":int((END-START).total_seconds()/3600),"observed_hours":sum(START<=t<END for t in rows),
        "eligible_hours":len(records),"training_rows":sum(t<CUTOFF for t in rows),"calendar_cutoff":str(CUTOFF),"lags":LAGS,"all_lags":ALL_LAGS,
        "metrics":methods,"fold_metrics":{str(i):{k:metrics([r for r in records if r["fold"]==i],k) for k in methods} for i in range(1,7)},
        "weekday_weekend":{str(i):{k:metrics([r for r in records if r["weekend"]==i],k) for k in methods} for i in (0,1)},
        "lead_contrast":{m:methods[m+"_168"]["mae"]-methods[m+"_24"]["mae"] for m in CONTRASTS},
        "bootstrap":{str(d):bootstrap(records,d) for d in (7,14)}}
def main():
    src,out=sys.argv[1:];out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rows=load(src);records=forecasts(rows)
    with (out/"predictions.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,records[0].keys(),lineterminator="\n");w.writeheader();w.writerows(records)
    (out/"metrics.json").write_text(json.dumps(summarize(rows,records),indent=2,sort_keys=True)+"\n")
if __name__=="__main__":main()
