"""Independent full record audit without the production generator or state queues."""
import argparse
import bisect
import csv
import gzip
import math
from collections import defaultdict
from datetime import datetime,timedelta
from pathlib import Path
from statistics import fmean
import hashlib

def audit(source,out):
    pred=source/"rolling-origin-extension/results/predictions.csv"
    hour=source/"data/hour.csv"
    assert hashlib.sha256(pred.read_bytes()).hexdigest()=="05f45c18c71974c5f8b921e66766043e900e127002c3c5565070456813ec2e75"
    assert hashlib.sha256(hour.read_bytes()).hexdigest()=="e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
    with hour.open(newline="") as f:
        wc={datetime.fromisoformat(r["dteday"])+timedelta(hours=int(r["hr"])):(int(r["workingday"]),int(r["cnt"])) for r in csv.DictReader(f)}
    with pred.open(newline="") as f:
        raw=list(csv.DictReader(f))
    timestamps=[datetime.fromisoformat(r["timestamp"]) for r in raw]
    observed={t:r for t,r in zip(timestamps,raw)}
    ev=[t for t in timestamps if int(observed[t]["fold"])>1]
    models=("calendar_lags_expanding","naive_mean_24_168")
    pools={(m,h):([(t,abs(float(observed[t][m])-int(observed[t]["actual"]))) for t in timestamps if t.hour//4==h]) for m in models for h in range(6)}
    ptime={k:[t for t,e in v] for k,v in pools.items()}
    state={};last={};pending={};records=defaultdict(list);total=0
    def close(x,y):assert math.isclose(float(x),float(y),rel_tol=1e-11,abs_tol=1e-10),(x,y)
    with gzip.open(out/"records.csv.gz","rt",newline="") as f:
        for r in csv.DictReader(f):
            key=(r["model"],r["nominal_alpha"],r["delay"],r["policy"])
            model,alpha_s,lag_s,policy=key;alpha=float(alpha_s);lag=int(lag_s)
            t=datetime.fromisoformat(r["timestamp"]);src=observed[t];work,actual=wc[t];h=t.hour//4
            if key not in state:state[key]={};pending[key]=[];last[key]=0
            # Independent exact chronological slice; every row's history from source.
            assert ev[len(records[key+("all","all")])]==t
            cutoff=t-timedelta(hours=lag);start=t-timedelta(days=28)
            a=bisect.bisect_left(ptime[model,h],start);b=bisect.bisect_right(ptime[model,h],cutoff)
            values=sorted(e for _,e in pools[model,h][a:b]);released=0
            while last[key]<len(pending[key]) and pending[key][last[key]][0]<=cutoff:
                _,g,miss=pending[key][last[key]];last[key]+=1;released+=1
                s=state[key].get(g,alpha)
                if policy!="fixed":
                    s=s+.01*(alpha-miss)
                    state[key][g]=.01 if s<.01 else .30 if s>.30 else s
            g=(work,h) if policy=="adaptive_group" else (0,0)
            sa=state[key].get(g,alpha);rank=min(len(values),math.ceil((len(values)+1)*(1-sa)))
            radius=values[rank-1];prediction=float(src[model]);lo=max(0.,prediction-radius);hi=prediction+radius
            hit=int(lo<=actual<=hi);width=hi-lo
            score=width+(2/alpha)*(lo-actual if actual<lo else actual-hi if actual>hi else 0)
            assert int(r["fold"])==int(src["fold"]) and int(r["workday"])==work and int(r["hourbin"])==h and int(r["actual"])==actual
            for field,val in [("cal_n",len(values)),("rank",rank),("state_alpha",sa),("radius",radius),("prediction",prediction),("lower",lo),("upper",hi),("covered",hit),("width",width),("interval_score",score),("feedback_released",released)]:close(r[field],val)
            pending[key].append((t,g,1-hit))
            for strata,v in (("all","all"),("fold",r["fold"]),("group",f"{work}:{h}")):records[key+(strata,v)].append((hit,width,score))
            total+=1
    assert total==173424 and len(state)==24
    with (out/"summary.csv").open(newline="") as f:
        checked=0
        for r in csv.DictReader(f):
            key=tuple(r[k] for k in ("model","nominal_alpha","delay","policy","stratum","value"))
            v=records.pop(key)
            assert len(v)==int(r["n"])
            for i,c in enumerate(("coverage","mean_width","mean_score")):close(r[c],fmean(x[i] for x in v))
            checked+=1
        assert not records
    print(f"Independent chronological audit: {total:,} interval rows; {checked} aggregates; exact source timestamps, release cutoffs, ordered residuals, ranks, state, bounds and scores verified.")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();audit(a.source,a.out)
