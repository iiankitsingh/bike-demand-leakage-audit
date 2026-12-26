"""Retrospective expanding-window and frozen-model evaluation (see PROTOCOL.md)."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor

SOURCE_SHA = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
SOURCE_COMMIT = "80b93da771b9a1901f6a7aa8f123ea20a3905bbf"
PROTOCOL_SHA = "1b48d9d723c3e7be0d040842007f6a305428427d728822b23b16d9e9c207bc29"
ROOT = Path(__file__).resolve().parent
EDGES = pd.to_datetime(["2012-01-01","2012-03-01","2012-05-01","2012-07-01",
                        "2012-09-01","2012-11-01","2013-01-01"])
CALENDAR = ["hour","weekday0","month","year","holiday","workingday","hour_sin","hour_cos"]
LAGS = ["lag24","lag168"]
FEATURES = {"calendar": CALENDAR, "calendar_lags": CALENDAR + LAGS}
PARAMS = dict(max_iter=150,max_leaf_nodes=31,learning_rate=0.08,l2_regularization=1.0,
              min_samples_leaf=20,random_state=42,early_stopping=False)
SEASONAL = ["naive_24h","naive_168h","naive_mean_24_168"]
METHODS = SEASONAL + ["calendar_expanding","calendar_lags_expanding","calendar_frozen","calendar_lags_frozen"]
CONTRASTS = {
    "primary_expanding_minus_mean": ("calendar_lags_expanding","naive_mean_24_168"),
    "secondary_expanding_minus_frozen": ("calendar_lags_expanding","calendar_lags_frozen"),
}
FORBIDDEN = {"casual","registered","cnt","actual","instant","weathersit","temp","atemp","hum","windspeed"}


def read_data(path: Path) -> pd.DataFrame:
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("hour.csv SHA does not match fixed source")
    raw = pd.read_csv(path)
    ts = pd.to_datetime(raw.dteday, format="%Y-%m-%d") + pd.to_timedelta(raw.hr, unit="h")
    raw = raw.assign(timestamp=ts).set_index("timestamp").sort_index()
    if len(raw) != 17379 or not raw.index.is_unique or raw.isna().any().any():
        raise ValueError("Unexpected source rows, duplicate timestamp, or missing cell")
    if not (raw.casual + raw.registered).equals(raw.cnt):
        raise ValueError("Source target identity changed")
    return raw


def make_features(raw: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=raw.index)
    f["actual"] = raw.cnt
    f["hour"] = f.index.hour
    f["weekday0"] = f.index.dayofweek
    f["month"] = f.index.month
    f["year"] = f.index.year
    f["holiday"] = raw.holiday
    f["workingday"] = raw.workingday
    f["hour_sin"] = np.sin(2*np.pi*f.hour/24)
    f["hour_cos"] = np.cos(2*np.pi*f.hour/24)
    for h in (24,168):
        f[f"lag{h}"] = raw.cnt.reindex(f.index-pd.Timedelta(hours=h)).to_numpy()
    return f


def common(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.dropna(subset=LAGS)


def fit(train: pd.DataFrame, cutoff: pd.Timestamp) -> dict[str, HistGradientBoostingRegressor]:
    if train.empty or train.index.max() >= cutoff:
        raise ValueError("Training target time must be strictly before prediction fold")
    models = {}
    for name, features in FEATURES.items():
        if set(features) & FORBIDDEN:
            raise ValueError("Unavailable feature")
        models[name] = HistGradientBoostingRegressor(**PARAMS).fit(train[features], train.actual)
    return models


def predict(models: dict, target: pd.DataFrame, suffix: str) -> dict[str, np.ndarray]:
    return {
        f"{name}_{suffix}": np.maximum(0, model.predict(target[FEATURES[name]]))
        for name, model in models.items()
    }


def score(y, p) -> dict:
    y,p = np.asarray(y,dtype="float64"),np.asarray(p,dtype="float64")
    if y.ndim != 1 or y.shape != p.shape or len(y)==0 or not np.isfinite(y).all() or not np.isfinite(p).all():
        raise ValueError("Expected nonempty matching finite vectors")
    e=p-y
    return dict(n=len(e), mae=float(np.abs(e).mean()), rmse=float(np.sqrt(np.square(e).mean())),
                mean_error=float(e.mean()))


def contrast(table: pd.DataFrame, first: str, second: str) -> dict:
    a,b=score(table.actual,table[first]),score(table.actual,table[second])
    return {key: a[key]-b[key] for key in ("mae","rmse")}


def block_sums(table: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp,
               days: int, first: str, second: str) -> np.ndarray:
    """Each row: n, absolute error sums A/B, squared error sums A/B."""
    n_blocks=math.ceil((end-start)/pd.Timedelta(days=days))
    s=np.zeros((n_blocks,5),dtype=float)
    pos=((pd.to_datetime(table.timestamp)-start)//pd.Timedelta(days=days)).to_numpy()
    if np.any(pos<0) or np.any(pos>=n_blocks):
        raise ValueError("Timestamp outside fold")
    e1=table[first].to_numpy()-table.actual.to_numpy()
    e2=table[second].to_numpy()-table.actual.to_numpy()
    for i, v in enumerate([np.ones(len(pos)),np.abs(e1),np.abs(e2),e1**2,e2**2]):
        s[:,i]=np.bincount(pos,weights=v,minlength=n_blocks)
    return s


def bootstrap(tables: list[pd.DataFrame], days: int, draws: int=4000) -> dict:
    """Fold-stratified paired resampling of whole calendar blocks, no iid hours."""
    seed=20261226+days
    output={}
    for cname,(first,second) in CONTRASTS.items():
        rng=np.random.default_rng(seed)  # identical bootstrap indices for both paired contrasts
        sampled=np.zeros((draws,5))
        sizes=[]
        for start,end,table in zip(EDGES[:-1],EDGES[1:],tables):
            s=block_sums(table,start,end,days,first,second)
            sizes.append(s[:,0].astype(int).tolist())
            inds=rng.integers(0,len(s),size=(draws,len(s)))
            sampled+=s[inds].sum(axis=1)
        if np.any(sampled[:,0]==0):
            raise ValueError("Empty bootstrap draw")
        n=sampled[:,0]
        values={
            "mae": (sampled[:,1]-sampled[:,2])/n,
            "rmse": np.sqrt(sampled[:,3]/n)-np.sqrt(sampled[:,4]/n),
        }
        output[cname]={
            "point":contrast(pd.concat(tables,ignore_index=True),first,second),
            "intervals": {key: np.quantile(v,[.025,.975],method="linear").tolist() for key,v in values.items()},
            "draws":draws,"seed":seed,"calendar_block_days":days,
            "blocks_per_fold":[len(x) for x in sizes],
            "eligible_rows_per_block":sizes,
        }
    return output


def run(data: Path, out: Path) -> dict:
    if hashlib.sha256((ROOT/"PROTOCOL.md").read_bytes()).hexdigest()!=PROTOCOL_SHA:
        raise ValueError("Protocol modified after registration")
    frame=make_features(read_data(data))
    selected=common(frame)
    frozen_train=selected.loc[selected.index<EDGES[0]]
    frozen=fit(frozen_train,EDGES[0])
    fold_tables=[]; fold_models=[]; folds=[]
    for i,(start,end) in enumerate(zip(EDGES[:-1],EDGES[1:]),1):
        train=selected.loc[selected.index<start]
        observed=frame.loc[(frame.index>=start)&(frame.index<end)]
        target=common(observed)
        models=frozen if i==1 else fit(train,start)  # same training in first fold
        preds={
            "naive_24h":target.lag24.to_numpy(),
            "naive_168h":target.lag168.to_numpy(),
            "naive_mean_24_168":(target.lag24.to_numpy()+target.lag168.to_numpy())/2,
            **predict(models,target,"expanding"),
            **predict(frozen,target,"frozen"),
        }
        tab=pd.DataFrame(dict(fold=i,timestamp=target.index,actual=target.actual.to_numpy(),**preds))
        folds.append({
            "fold":i,"start":str(start),"end_exclusive":str(end),
            "expected_hours":int((end-start)/pd.Timedelta(hours=1)),
            "observed_hours":len(observed),"eligible_hours":len(target),
            "missing_lag24":int(observed.lag24.isna().sum()),
            "missing_lag168":int(observed.lag168.isna().sum()),
            "missing_either_lag":len(observed)-len(target),
            "expanding_training_rows":len(train),"expanding_training_last":str(train.index.max()),
            "frozen_training_rows":len(frozen_train),"frozen_training_last":str(frozen_train.index.max()),
            "metrics":{k:score(tab.actual,tab[k]) for k in METHODS},
            "contrasts":{k:contrast(tab,*v) for k,v in CONTRASTS.items()},
        })
        fold_tables.append(tab)
        print("fold",i,"train",len(train),"score",len(tab),"primary",folds[-1]["contrasts"]["primary_expanding_minus_mean"],flush=True)
    pooled=pd.concat(fold_tables,ignore_index=True)
    result={
        "protocol_sha256":PROTOCOL_SHA,"source_csv_sha256":SOURCE_SHA,"original_study_sha":SOURCE_COMMIT,
        "environment":{"python":platform.python_version(),"platform":platform.system(),
                       "arch":platform.machine(),"numpy":np.__version__,"pandas":pd.__version__,
                       "scipy":scipy.__version__,"scikit_learn":sklearn.__version__},
        "methods":METHODS,"features":FEATURES,"hgb_params":PARAMS,
        "folds":folds,"pooled":{k:score(pooled.actual,pooled[k]) for k in METHODS},
        "contrasts":{k:contrast(pooled,*v) for k,v in CONTRASTS.items()},
        "paired_bootstrap": {str(days):bootstrap(fold_tables,days) for days in (7,14)},
    }
    out.mkdir(parents=True,exist_ok=True)
    pooled.to_csv(out/"predictions.csv",index=False,columns=["fold","timestamp","actual",*METHODS],
                  float_format="%.17g",lineterminator="\n")
    (out/"metrics.json").write_text(json.dumps(result,indent=2)+"\n")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",type=Path,default=ROOT.parent/"data/hour.csv")
    parser.add_argument("--output",type=Path,default=ROOT/"results")
    args=parser.parse_args()
    result=run(args.data,args.output)
    print(json.dumps({"pooled":result["pooled"],"contrasts":result["contrasts"]},indent=2))
