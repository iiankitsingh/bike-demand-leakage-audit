"""Chronological interval-feedback benchmark; standard-library only."""
import argparse
import bisect
import csv
import gzip
import hashlib
import io
import math
import random
from collections import defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path
from statistics import fmean

SOURCE_PRED = "05f45c18c71974c5f8b921e66766043e900e127002c3c5565070456813ec2e75"
SOURCE_HOUR = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
MODELS = ("calendar_lags_expanding", "naive_mean_24_168")
POLICIES = ("fixed", "adaptive_global", "adaptive_group")
ALPHAS = (.1, .05)
DELAYS = (1, 24)
GAIN = .01
CLIP = (.01, .30)
WINDOW = timedelta(days=28)
FIELDS = ["model", "nominal_alpha", "delay", "policy", "fold", "timestamp", "workday", "hourbin", "prediction", "actual", "cal_n", "rank", "state_alpha", "radius", "lower", "upper", "covered", "width", "interval_score", "feedback_released"]

def read_source(root):
    path = root / "rolling-origin-extension/results/predictions.csv"
    hours = root / "data/hour.csv"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == SOURCE_PRED
    assert hashlib.sha256(hours.read_bytes()).hexdigest() == SOURCE_HOUR
    with hours.open(newline="") as f:
        original = {datetime.fromisoformat(r["dteday"]) + timedelta(hours=int(r["hr"])): (int(r["workingday"]), int(r["cnt"])) for r in csv.DictReader(f)}
    rows = []
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            t = datetime.fromisoformat(r["timestamp"])
            work, actual = original[t]
            assert actual == int(r["actual"])
            rows.append((t,int(r["fold"]),work,t.hour//4,actual,*[float(r[m]) for m in MODELS]))
    assert len(rows)==8646 and sum(r[1]==1 for r in rows)==1420 and all(a[0]<b[0] for a,b in zip(rows,rows[1:]))
    return rows

def get_rank(n, alpha):
    if n <= 0: raise ValueError("calibration empty")
    return min(n, max(1, math.ceil((n+1)*(1-alpha))))

def update(alpha, nominal, miss):
    return max(CLIP[0], min(CLIP[1], alpha+GAIN*(nominal-miss)))

def generate(rows, model, alpha, delay, policy):
    delay_delta = timedelta(hours=delay)
    index=MODELS.index(model)+5
    hist=[deque() for _ in range(6)]
    sorted_hist=[[] for _ in range(6)]
    states=defaultdict(lambda: alpha)
    queue=deque()
    pos=0
    for j,r in enumerate(rows):
        t,fold,work,bin_,actual=r[:5]
        if fold==1: continue
        # Release eligible true labels in time order, then remove expired residuals.
        while pos<j and rows[pos][0]<=t-delay_delta:
            rr=rows[pos]; rr_t,rr_b=rr[0],rr[3]; error=abs(rr[4]-rr[index])
            hist[rr_b].append((rr_t,error));bisect.insort(sorted_hist[rr_b],error);pos+=1
        for q,s in zip(hist,sorted_hist):
            while q and q[0][0]<t-WINDOW:
                _,err=q.popleft();s.pop(bisect.bisect_left(s,err))
        released=0
        while queue and queue[0][0]<=t-delay_delta:
            _, group, miss=queue.popleft();released+=1
            if policy!="fixed": states[group]=update(states[group],alpha,miss)
        group=(work,bin_) if policy=="adaptive_group" else (0,0)
        a=states[group] if policy!="fixed" else alpha
        n=len(sorted_hist[bin_]);rank=get_rank(n,a);radius=sorted_hist[bin_][rank-1]
        pred=r[index];lower=max(0.,pred-radius);upper=pred+radius
        hit=int(lower<=actual<=upper);width=upper-lower
        score=width+2/alpha*max(lower-actual,actual-upper,0)
        queue.append((t,group,1-hit))
        yield [model,alpha,delay,policy,fold,t.isoformat(" "),work,bin_,pred,actual,n,rank,a,radius,lower,upper,hit,width,score,released]

def summarize(records):
    groups=defaultdict(list)
    for r in records:
        key=tuple(r[:4])
        groups[key+("all","all")].append(r)
        groups[key+("fold",str(r[4]))].append(r)
        groups[key+("group",f"{r[6]}:{r[7]}")].append(r)
    out=[]
    for key,v in sorted(groups.items()):
        out.append([*key,len(v),fmean(float(r[16]) for r in v),fmean(float(r[17]) for r in v),fmean(float(r[18]) for r in v)])
    return out

def bootstrap(records):
    d=defaultdict(dict)
    for r in records:
        if r[0]==MODELS[0] and r[1]==.1 and r[2]==1 and r[3] in ("fixed","adaptive_group"):
            d[(r[4],r[5])][r[3]]=r
    assert len(d)==7226
    out=[]
    for days in (7,14):
        byfold=defaultdict(list)
        grouped=defaultdict(list)
        anchors={f:min(datetime.fromisoformat(t) for ff,t in d if ff==f) for f,_ in d}
        for (f,t),v in d.items():
            assert set(v)=={"fixed","adaptive_group"}
            z=v["adaptive_group"];w=v["fixed"]
            block=(datetime.fromisoformat(t)-anchors[f]).days//days
            grouped[(f,block)].append([z[i]-w[i] for i in (16,17,18)])
        for (f,_),rs in sorted(grouped.items()):
            byfold[f].append((len(rs),*[sum(x[i] for x in rs) for i in range(3)]))
        rng=random.Random(20261226+days);draw=[[] for _ in range(3)]
        for _ in range(2000):
            chosen=[rng.choice(blocks) for blocks in byfold.values() for _ in blocks]
            n=sum(x[0] for x in chosen)
            for i in range(3):draw[i].append(sum(x[i+1] for x in chosen)/n)
        for i,name in enumerate(("coverage","width","interval_score")):
            values=sorted(draw[i]);out.append([days,name,values[49],values[1949]])
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,required=True);args=p.parse_args()
    rows=read_source(args.source);args.out.mkdir(parents=True,exist_ok=True)
    records=[]
    for m in MODELS:
        for a in ALPHAS:
            for delay in DELAYS:
                for policy in POLICIES:
                    records.extend(generate(rows,m,a,delay,policy))
    assert len(records)==173424
    with (args.out/"records.csv.gz").open("wb") as raw:
        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as compressed:
            with io.TextIOWrapper(compressed,encoding="utf-8",newline="") as text:
                w=csv.writer(text,lineterminator="\n");w.writerow(FIELDS);w.writerows(records)
    for filename,fields,table in (("summary.csv",FIELDS[:4]+["stratum","value","n","coverage","mean_width","mean_score"],summarize(records)),("bootstrap.csv",["block_days","metric","lo","hi"],bootstrap(records))):
        with (args.out/filename).open("w",newline="") as f:
            w=csv.writer(f,lineterminator="\n");w.writerow(fields);w.writerows(table)
if __name__=="__main__":main()
