"""Signed-residual conditional quantile backtest, no point model retraining."""
import csv,gzip,io,math,argparse
from collections import deque,defaultdict
from bisect import bisect_left,insort
from pathlib import Path
from statistics import mean
from datetime import datetime,timedelta
MODELS=("naive_mean_24_168","calendar_lags_expanding")
LEVELS=(.5,.75,.9)
POLICIES=("raw_point","fixed_global","rolling_global","rolling_hour")
CUTOFF=datetime(2012,3,1)
WINDOW=timedelta(days=28);DELAY=timedelta(hours=1)
def read(path):
    with path.open(newline="") as f:
        rows=list(csv.DictReader(f))
    for r in rows:r["time"]=datetime.fromisoformat(r["timestamp"]);r["actual"]=int(r["actual"])
    assert len({r["time"] for r in rows})==len(rows)
    assert all(a["time"]<b["time"] for a,b in zip(rows,rows[1:]))
    return rows
def quantile(sorted_values,q):
    if not sorted_values or not 0<q<=1:raise ValueError("empty residual set or bad q")
    return sorted_values[math.ceil(q*len(sorted_values))-1]
def scores(actual,pred,q):
    short=max(0,actual-pred);excess=max(0,pred-actual)
    return int(actual<=pred),short,excess,q*short+(1-q)*excess
def remove(v,x):
    i=bisect_left(v,x);assert i<len(v) and v[i]==x;v.pop(i)
def predict(rows,model):
    residual=[r["actual"]-float(r[model]) for r in rows]
    fixed=[i for i,r in enumerate(rows) if r["time"]<=CUTOFF-DELAY]
    fixed_vals=sorted(residual[i] for i in fixed)
    recent=deque();ordered=[];gq=[deque() for _ in range(6)];gv=[[] for _ in range(6)];j=0
    for i,r in enumerate(rows):
        t=r["time"]
        while j<i and rows[j]["time"]<=t-DELAY:
            recent.append(j);insort(ordered,residual[j]);g=rows[j]["time"].hour//4;gq[g].append(j);insort(gv[g],residual[j]);j+=1
        while recent and rows[recent[0]]["time"]<t-WINDOW:
            k=recent.popleft();remove(ordered,residual[k]);g=rows[k]["time"].hour//4;assert gq[g].popleft()==k;remove(gv[g],residual[k])
        if t<CUTOFF:continue
        g=t.hour//4;use_bin=len(gv[g])>=30;point=float(r[model]);actual=r["actual"]
        pools={"raw_point":([],[]),"fixed_global":(fixed,fixed_vals),"rolling_global":(recent,ordered),"rolling_hour":(gq[g],gv[g]) if use_bin else (recent,ordered)}
        for policy,(idx,vals) in pools.items():
            for q in LEVELS:
                offset=quantile(vals,q) if vals else 0.;pred=max(0.,point+offset)
                hit,short,excess,loss=scores(actual,pred,q)
                yield (r["timestamp"],r["fold"],model,policy,q,actual,point,pred,offset,len(idx),rows[idx[0]]["timestamp"] if idx else "",rows[idx[-1]]["timestamp"] if idx else "",int(policy=="rolling_hour" and not use_bin),hit,short,excess,loss)
def write(path,header,rows):
    with path.open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n");w.writerow(header);w.writerows(rows)
def build(source,out):
    rows=read(source);assert len(rows)==8646 and sum(r["time"]<CUTOFF for r in rows)==1420
    out.mkdir(parents=True,exist_ok=True);groups=defaultdict(list);n=0
    with (out/"predictions.csv.gz").open("wb") as raw:
        with gzip.GzipFile(filename="",fileobj=raw,mode="wb",mtime=0) as gz:
            with io.TextIOWrapper(gz,encoding="utf-8",newline="") as f:
                w=csv.writer(f,lineterminator="\n");w.writerow(["timestamp","fold","model","policy","quantile","actual","point","prediction","offset","calibration_n","first_calibration","last_calibration","fallback","covered","shortfall","excess","pinball"])
                for model in MODELS:
                    for r in predict(rows,model):
                        w.writerow(r);n+=1
                        for fold in ("all",r[1]):groups[fold,r[2],r[3],r[4]].append(r)
    summary=[]
    for (fold,model,policy,q),rs in sorted(groups.items()):
        summary.append((fold,model,policy,q,len(rs),mean(r[13] for r in rs),mean(r[14] for r in rs),mean(r[15] for r in rs),mean(r[16] for r in rs),sum(r[12] for r in rs)))
    write(out/"summary.csv",["fold","model","policy","quantile","n","empirical_coverage","mean_shortfall","mean_excess","mean_pinball","fallback_count"],summary)
    print(f"{n} paired quantile predictions, {len(summary)} summary rows")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",required=True,type=Path);p.add_argument("--out",required=True,type=Path);a=p.parse_args();build(a.source,a.out)
