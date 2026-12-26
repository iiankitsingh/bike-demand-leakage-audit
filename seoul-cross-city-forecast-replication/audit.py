"""Independent readback oracle: raw dates, metrics, adaptive weights and bootstrap."""
import argparse,bisect,csv,json,math
from collections import defaultdict
from datetime import datetime,timedelta
from pathlib import Path
import numpy as np

def close(a,b,tol=1e-8):
    assert abs(a-b)<tol,(a,b)

def q(values,p):
    values=sorted(values);k=(len(values)-1)*p;i=math.floor(k)
    return values[i]+(k-i)*(values[min(i+1,len(values)-1)]-values[i])

def verify_metrics(rs,table):
    for m,v in table.items():
        if not rs:raise AssertionError("Empty metric group")
        errors=[r[m]-r["actual"] for r in rs];n=len(rs)
        close(v["mae"],math.fsum(abs(e) for e in errors)/n)
        close(v["rmse"],math.sqrt(math.fsum(e*e for e in errors)/n))
        close(v["bias"],math.fsum(errors)/n)

def verify_resample(rs,reported,days,seed,anchors):
    grouped=defaultdict(list)
    for r in rs:
        k=(r["t"]-anchors[r["fold"]]).days//days
        grouped[r["fold"],k].append(r)
    assert len(grouped)==reported["n_blocks"]
    rng=np.random.default_rng(seed)
    contrasts=[tuple(k.split("-")) for k in reported["intervals"]]
    names=sorted(set(x for pair in contrasts for x in pair))
    stats={}
    for k,subset in grouped.items():
        stats[k]=(len(subset),{m:(math.fsum(abs(r[m]-r["actual"]) for r in subset),
                    math.fsum((r[m]-r["actual"])**2 for r in subset)) for m in names})
    plans={}
    for f in sorted(anchors):
        ks=sorted(k for k in stats if k[0]==f)
        if ks:plans[f]=(ks,rng.integers(len(ks),size=(4000,len(ks))))
    draws={k:{"mae":[],"rmse":[]} for k in reported["intervals"]}
    for j in range(4000):
        chosen=[stats[ks[i]] for ks,matrix in plans.values() for i in matrix[j]]
        n=sum(v[0] for v in chosen)
        a={m:math.fsum(v[1][m][0] for v in chosen)/n for m in names}
        r={m:math.sqrt(math.fsum(v[1][m][1] for v in chosen)/n) for m in names}
        for m,ref in contrasts:
            draws[m+"-"+ref]["mae"].append(a[m]-a[ref])
            draws[m+"-"+ref]["rmse"].append(r[m]-r[ref])
    checked=0
    for label,ds in draws.items():
        for method,vals in ds.items():
            for index,p in enumerate((.025,.975)):
                close(q(vals,p),reported["intervals"][label][method][index]);checked+=1
    return checked

def run(data,out):
    with data.open(encoding="latin-1",newline="") as f:
        raw={datetime.strptime(row["Date"],"%d/%m/%Y").replace(hour=int(row["Hour"])):(int(row["Rented Bike Count"]),row["Functioning Day"]=="Yes") for row in csv.DictReader(f)}
    with (out/"predictions.csv").open(newline="") as f:
        rr=[]
        for row in csv.DictReader(f):
            rr.append({**{k:float(v) for k,v in row.items() if k!="timestamp"}, "t":datetime.fromisoformat(row["timestamp"])})
    report=json.loads((out/"metrics.json").read_text());anchors={i+1:datetime(2018,m,1) for i,m in enumerate((4,6,8,10))}
    assert len(raw)==8760
    assert len(rr)==report["n_eval"]
    eligible=[t for t in sorted(raw) if all(t-timedelta(hours=lag) in raw for lag in (24,168))]
    expected=[t for t in eligible if t>=anchors[1]]
    assert [r["t"] for r in rr]==expected
    for train in report["train"]:
        start=datetime.fromisoformat(train["start"]);end=datetime.fromisoformat(train["end"])
        previous=[t for t in eligible if t<start]
        assert len(previous)==train["n_train"] and previous[-1].isoformat()==train["latest_training_timestamp"]
        assert sum(start<=t<end for t in eligible)==train["n_eval"]
    stamps=[r["t"] for r in rr]
    adaptive=0
    for i,r in enumerate(rr):
        t=r["t"];actual,working=raw[t]
        assert r["actual"]==actual and r["functioning"]==working
        lag1=raw[t-timedelta(days=1)][0];lag2=raw[t-timedelta(days=7)][0]
        assert r["season24"]==lag1 and r["season168"]==lag2 and r["seasonmean"]==(lag1+lag2)/2
        close(r["equal"],(r["seasonmean"]+r["lag_exp"])/2)
        assert all(r[m]>=0 and math.isfinite(r[m]) for m in report["pool"])
        left=bisect.bisect_left(stamps,t-timedelta(days=28));history=rr[left:i]
        if len(history)<168:w=.5
        else:
            scores={w:math.fsum(abs((1-w)*v["seasonmean"]+w*v["lag_exp"]-v["actual"]) for v in history)/len(history) for w in (0.,.25,.5,.75,1.)}
            best=min(scores.values());w=min((w for w in scores if scores[w]-best<=1e-10),key=lambda z:(abs(z-.5),z))
        assert r["adapt_weight"]==w and r["adapt_n"]==len(history)
        close(r["adaptive"],(1-w)*r["seasonmean"]+w*r["lag_exp"]);adaptive+=1
    scored=[r for r in rr if r["t"]>=datetime(2018,5,1)]
    assert len(scored)==report["n_adapt_eval"]
    verify_metrics(rr,report["pool"]);verify_metrics(scored,report["adaptive_pool"])
    for f in range(1,5):
        verify_metrics([r for r in rr if r["fold"]==f],report["by_fold"][str(f)])
        verify_metrics([r for r in scored if r["fold"]==f],report["adaptive_by_fold"][str(f)])
    for s in (0,1):
        subset=[r for r in rr if r["functioning"]==s]
        assert len(subset)==report["strata"][str(s)]["n"];verify_metrics(subset,report["strata"][str(s)]["metrics"])
    endpoints=0
    for d in (7,14):
        endpoints+=verify_resample(rr,report["temporal"][str(d)],d,20261227+d,anchors)
        endpoints+=verify_resample(scored,report["adaptive_temporal"][str(d)],d,20261227+d+1000,anchors)
    (out/"audit.json").write_text(json.dumps(dict(independent_target_lag_checks=len(rr),independent_adaptive_weights=adaptive,bootstrap_endpoints=endpoints,training_boundary_checks=4),sort_keys=True,indent=2)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();run(a.data,a.out)
