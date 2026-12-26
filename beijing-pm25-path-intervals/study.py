import csv, io, zipfile, hashlib, math, json
from datetime import date, timedelta
from fractions import Fraction as F
from pathlib import Path
import numpy as np

START, SHAPE_END, CAL_END, END = map(date.fromisoformat, ("2013-03-01","2015-01-01","2016-01-01","2017-03-01"))
N = (END-START).days
LEVELS = [F(4,5),F(9,10),F(19,20)]
DIGEST="b04da438b2f331ac0ffd45aebdfec0d20d2367feb5f6948c4b1f7ce1191e33c4"
METHODS=["pooled","per_hour","path_max","scaled_path_max","bonferroni"]
def rank(n, alpha):
    return math.ceil((n+1)*(1-alpha))
def quantile(x, alpha):
    n=len(x); k=rank(n,alpha)
    return float(np.sort(x)[k-1]) if n and k<=n else math.inf
def load():
    raw=Path("data/source.zip").read_bytes(); assert hashlib.sha256(raw).hexdigest()==DIGEST
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        nested=z.read("PRSA2017_Data_20130301-20170228.zip")
    with zipfile.ZipFile(io.BytesIO(nested)) as z:
        for filename in sorted(z.namelist()):
            if not filename.endswith(".csv"): continue
            x=np.full((N,24),np.nan); seen=set(); station=None
            with z.open(filename) as f:
                for r in csv.DictReader(io.TextIOWrapper(f,encoding="utf-8")):
                    d=(date(int(r["year"]),int(r["month"]),int(r["day"]))-START).days
                    h=int(r["hour"]); assert 0<=d<N and 0<=h<24 and (d,h) not in seen
                    seen.add((d,h)); station=station or r["station"]; assert station==r["station"]
                    if r["PM2.5"]!="NA": x[d,h]=float(r["PM2.5"]); assert x[d,h]>=0
            assert len(seen)==N*24
            yield station,x
def paths(x):
    complete=np.isfinite(x).all(axis=1)
    ds=np.arange(7,len(x))
    good=complete[ds]&complete[ds-1]&complete[ds-7]
    ds=ds[good]
    return ds,x[ds],(x[ds-1]+x[ds-7])/2
def widths(errors, scale, alpha):
    return dict(pooled=np.repeat(quantile(errors.ravel(),alpha),24),
        per_hour=np.array([quantile(errors[:,h],alpha) for h in range(24)]),
        path_max=np.repeat(quantile(errors.max(1),alpha),24),
        scaled_path_max=scale*quantile((errors/scale).max(1),alpha),
        bonferroni=np.array([quantile(errors[:,h],alpha/24) for h in range(24)]))
def evaluate(y,c,w,alpha):
    lo=np.maximum(0,c-w); hi=c+w
    cover=(lo<=y)&(y<=hi)
    width=hi-lo
    score=width+float(2/alpha)*(np.maximum(lo-y,0)+np.maximum(y-hi,0))
    return int(cover.all(1).sum()),int(cover.sum()),float(width.sum()),float(score.sum())
def main():
    reports=[]; quality=[]; calibration=[]; center_hash=hashlib.sha256()
    for name,x in load():
        ds,y,c=paths(x); err=np.abs(y-c)
        for d, row in zip(ds,c):
            center_hash.update((name+","+str(START+timedelta(days=int(d)))+","+",".join(f"{v:.2f}" for v in row)+"\n").encode())
        cut1=(SHAPE_END-START).days; cut2=(CAL_END-START).days
        shape=ds<cut1; cal=(ds>=cut1)&(ds<cut2); ev=ds>=cut2
        complete=np.isfinite(x).all(1)
        quality.append(dict(station=name,rows=N*24,missing_hours=int(np.isnan(x).sum()),shape_days=int(shape.sum()),cal_days=int(cal.sum()),eval_days=int(ev.sum()),shape_excluded=cut1-int(shape.sum()),cal_excluded=cut2-cut1-int(cal.sum()),eval_excluded=N-cut2-int(ev.sum()),incomplete_target_days=int((~complete).sum()),incomplete_previous_day=int((~complete[:-1]).sum()),incomplete_previous_week=int((~complete[:-7]).sum())))
        scale=np.maximum(1,err[shape].mean(0))
        for level in LEVELS:
            alpha=1-level
            for method,w in widths(err[cal],scale,alpha).items():
                a,b,s,t=evaluate(y[ev],c[ev],w,alpha); n=int(ev.sum())
                reports.append(dict(station=name,nominal=str(level),method=method,days=n,path_covered=a,hour_covered=b,mean_width=s/(24*n),mean_interval_score=t/(24*n)))
                calibration.append(dict(station=name,nominal=str(level),method=method,n_cal=int(cal.sum()),scale=[float(s) for s in scale],widths=[float(i) for i in w]))
    assert len(quality)==12
    for level in LEVELS:
        for method in METHODS:
            sub=[r for r in reports if r['nominal']==str(level) and r['method']==method]; n=sum(r["days"] for r in sub)
            reports.append(dict(station="ALL_MICRO",nominal=str(level),method=method,days=n,path_covered=sum(r['path_covered'] for r in sub),hour_covered=sum(r['hour_covered'] for r in sub),mean_width=sum(r['mean_width']*r['days'] for r in sub)/n,mean_interval_score=sum(r['mean_interval_score']*r['days'] for r in sub)/n))
    def save(name,rows):
        with open(name,"w",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    save("metrics.csv",reports); save("data_quality.csv",quality); save("calibration.csv",calibration)
    Path("centers.sha256").write_text(center_hash.hexdigest()+"\n")
if __name__=="__main__": main()
