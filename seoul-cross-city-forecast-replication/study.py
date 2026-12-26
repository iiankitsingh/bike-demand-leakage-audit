import argparse,bisect,csv,hashlib,json,math
from collections import defaultdict
from datetime import datetime,timedelta
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

FOLDS=tuple((datetime(2018,m,1),datetime(2018,m+2,1) if m<10 else datetime(2018,12,1)) for m in (4,6,8,10))
METHODS=("season24","season168","seasonmean","calendar_exp","calendar_frozen","lag_exp","lag_frozen","equal")
WS=(0.,.25,.5,.75,1.);SEED=20261227;DRAWS=4000
PARAMS=dict(max_iter=150,max_leaf_nodes=31,learning_rate=.08,l2_regularization=1.,min_samples_leaf=20,random_state=42,early_stopping=False)
KEYS=("hour","weekday","month","year","holiday","workday","hour_sin","hour_cos","lag24","lag168")

def load(path):
    rows={}
    with path.open(encoding="latin-1",newline="") as f:
        for r in csv.DictReader(f):
            t=datetime.strptime(r["Date"],"%d/%m/%Y")+timedelta(hours=int(r["Hour"]))
            assert t not in rows and 0<=int(r["Hour"])<24
            assert r["Holiday"] in ("Holiday","No Holiday") and r["Functioning Day"] in ("Yes","No")
            y=int(r["Rented Bike Count"]);assert y>=0
            rows[t]=(y,r["Holiday"]=="Holiday",r["Functioning Day"]=="Yes")
    return rows

def features(rows,t):
    l24=t-timedelta(hours=24);l168=t-timedelta(hours=168)
    if l24 not in rows or l168 not in rows:return None
    holiday=rows[t][1];h=t.hour
    return (h,t.weekday(),t.month,t.year,int(holiday),int(t.weekday()<5 and not holiday),
        math.sin(h*math.tau/24),math.cos(h*math.tau/24),rows[l24][0],rows[l168][0])

def fit(x,y):
    m=HistGradientBoostingRegressor(**PARAMS)
    m.fit(x,y)
    return m

def pred(m,x):return np.maximum(m.predict(x),0.)

def forecasts(rows):
    ts=sorted(t for t in rows if features(rows,t) is not None)
    X=np.array([features(rows,t) for t in ts]);Y=np.array([rows[t][0] for t in ts])
    frozen_idx=bisect.bisect_left(ts,FOLDS[0][0])
    frozen_c=fit(X[:frozen_idx,:8],Y[:frozen_idx]);frozen_l=fit(X[:frozen_idx],Y[:frozen_idx])
    out=[];train=[]
    for fid,(start,end) in enumerate(FOLDS,1):
        i=bisect.bisect_left(ts,start);j=bisect.bisect_left(ts,end)
        assert i>0 and j>i and ts[i-1]<start<=ts[i] and ts[j-1]<end
        model_c=frozen_c if i==frozen_idx else fit(X[:i,:8],Y[:i]);model_l=frozen_l if i==frozen_idx else fit(X[:i],Y[:i])
        ce=pred(model_c,X[i:j,:8]);cf=pred(frozen_c,X[i:j,:8]);le=pred(model_l,X[i:j]);lf=pred(frozen_l,X[i:j])
        train.append(dict(fold=fid,start=start.isoformat(),end=end.isoformat(),n_train=i,n_frozen=frozen_idx,
                          latest_training_timestamp=ts[i-1].isoformat(),n_eval=j-i))
        for k,t in enumerate(ts[i:j]):
            a,b=map(float,X[i+k,-2:]);s=(a+b)/2
            out.append(dict(timestamp=t.isoformat(),fold=fid,actual=int(rows[t][0]),functioning=int(rows[t][2]),season24=a,season168=b,
                        seasonmean=s,calendar_exp=float(ce[k]),calendar_frozen=float(cf[k]),
                        lag_exp=float(le[k]),lag_frozen=float(lf[k]),equal=float((s+le[k])/2)))
    return out,train

def blend(rows):
    ts=[datetime.fromisoformat(r["timestamp"]) for r in rows]
    a=np.array([r["seasonmean"] for r in rows]);b=np.array([r["lag_exp"] for r in rows]);y=np.array([r["actual"] for r in rows])
    errors=np.abs(a[:,None]*(1-np.array(WS))+b[:,None]*np.array(WS)-y[:,None])
    sums=np.vstack((np.zeros(len(WS)),np.cumsum(errors,axis=0)))
    for i,r in enumerate(rows):
        lo=bisect.bisect_left(ts,ts[i]-timedelta(days=28))
        if i-lo<168:w=.5
        else:
            losses=(sums[i]-sums[lo])/(i-lo);best=min(losses)
            w=min((v for v,e in zip(WS,losses) if e<=best+1e-10),key=lambda z:(abs(z-.5),z))
        r["adapt_weight"]=w;r["adapt_n"]=i-lo;r["adaptive"]=(1-w)*r["seasonmean"]+w*r["lag_exp"]
    return rows

def metrics(rs,methods):
    if not rs:return {}
    y=np.array([r["actual"] for r in rs])
    out={}
    for m in methods:
        e=np.array([r[m] for r in rs])-y
        out[m]=dict(mae=float(np.mean(np.abs(e))),rmse=float(np.sqrt(np.mean(e**2))),bias=float(np.mean(e)))
    return out

def bootstrap(rs,pairs,days,subset):
    grouped=defaultdict(list);rng=np.random.default_rng(SEED+days+(1000 if subset else 0))
    methods=list(dict.fromkeys(m for pair in pairs for m in pair))
    for row in rs:
        fold=row["fold"]
        d=(datetime.fromisoformat(row["timestamp"])-FOLDS[fold-1][0]).days//days
        grouped[(fold,d)].append(row)
    stats={}
    for k,vs in grouped.items():
        e=np.array([[r[m]-r["actual"] for m in methods] for r in vs])
        stats[k]=(len(vs),np.sum(np.abs(e),axis=0),np.sum(e**2,axis=0))
    counts=np.zeros(DRAWS);aa=np.zeros((DRAWS,len(methods)));ss=np.zeros_like(aa)
    for fold in sorted(set(f for f,d in stats)):
        blocks=[stats[key] for key in sorted(stats) if key[0]==fold]
        ix=rng.integers(0,len(blocks),size=(DRAWS,len(blocks)))
        counts+=np.sum(np.array([v[0] for v in blocks])[ix],axis=1)
        aa+=np.sum(np.array([v[1] for v in blocks])[ix],axis=1)
        ss+=np.sum(np.array([v[2] for v in blocks])[ix],axis=1)
    mae=aa/counts[:,None];rmse=np.sqrt(ss/counts[:,None]);out={}
    for m,r in pairs:
        i,j=methods.index(m),methods.index(r);out[m+"-"+r]={k:[float(x) for x in np.quantile(vals[:,i]-vals[:,j],[.025,.975])] for k,vals in (("mae",mae),("rmse",rmse))}
    return dict(n_blocks=len(grouped),intervals=out)

def run(data,out):
    rows=load(data);ts=sorted(rows)
    assert len(ts)==8760 and ts[0]==datetime(2017,12,1) and ts[-1]==datetime(2018,11,30,23)
    assert all(b-a==timedelta(hours=1) for a,b in zip(ts,ts[1:]))
    with threadpool_limits(limits=1):rs,train=forecasts(rows)
    blend(rs)
    scored=[r for r in rs if r["timestamp"]>="2018-05-01"]
    pairs=(("lag_exp","seasonmean"),("lag_exp","lag_frozen"),("equal","seasonmean"),("equal","lag_exp"))
    sec_pairs=(("adaptive","equal"),("adaptive","seasonmean"),("adaptive","lag_exp"))
    sec_methods=("seasonmean","lag_exp","equal","adaptive")
    report=dict(n_source=len(rows),n_eval=len(rs),n_adapt_eval=len(scored),train=train,
        params=PARAMS,features=KEYS,pool=metrics(rs,METHODS),by_fold={str(f):metrics([r for r in rs if r["fold"]==f],METHODS) for f in range(1,5)},
        strata={str(s):dict(n=sum(r["functioning"]==s for r in rs),metrics=metrics([r for r in rs if r["functioning"]==s],METHODS)) for s in (0,1)},
        adaptive_pool=metrics(scored,sec_methods),adaptive_by_fold={str(f):metrics([r for r in scored if r["fold"]==f],sec_methods) for f in range(1,5)},
        adaptive_weights={str(w):sum(r["adapt_weight"]==w for r in scored) for w in WS},
        temporal={str(d):bootstrap(rs,pairs,d,False) for d in (7,14)},adaptive_temporal={str(d):bootstrap(scored,sec_pairs,d,True) for d in (7,14)})
    out.mkdir(parents=True,exist_ok=True)
    with (out/"predictions.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]),lineterminator="\n");w.writeheader();w.writerows(rs)
    (out/"metrics.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("data",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args();run(a.data,a.out)
