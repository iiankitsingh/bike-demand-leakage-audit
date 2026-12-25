"""Time-aware, rolling one-hour bike-rental forecast and negative-control audit."""
from __future__ import annotations
import json
import pathlib
import platform

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression

from fetch_data import DATA_PATH,CSV_SHA,ZIP_SHA,URL,verify_bytes

TRAIN_END=pd.Timestamp("2012-09-01")
TEST_START=pd.Timestamp("2012-11-01")
TEST_END=pd.Timestamp("2013-01-01")
CALENDAR=["hour","weekday0","month","year","holiday","workingday","hour_sin","hour_cos"]
LAGS=["lag24","lag168"]
WEATHER=["weathersit","temp","atemp","hum","windspeed"]
FORBIDDEN={"casual","registered","cnt","instant"}
PARAMS={"max_iter":150,"max_leaf_nodes":31,"learning_rate":0.08,
        "l2_regularization":1.0,"min_samples_leaf":20,"random_state":42,"early_stopping":False}
MODELS={
    "calendar_hgb":CALENDAR,
    "calendar_lags_hgb":CALENDAR+LAGS,
    "observed_weather_oracle":CALENDAR+LAGS+WEATHER,
}
METHODS=["naive_24h","naive_168h","naive_mean_24_168",*MODELS,"leaky_components_linear"]
DEPLOYABLE=["naive_24h","naive_168h","naive_mean_24_168","calendar_hgb","calendar_lags_hgb"]

def read_data():
    raw=verify_bytes(DATA_PATH.read_bytes(),CSV_SHA)
    import io
    df=pd.read_csv(io.BytesIO(raw))
    stamp=pd.to_datetime(df.dteday,format="%Y-%m-%d")+pd.to_timedelta(df.hr,unit="h")
    df=df.assign(timestamp=stamp).set_index("timestamp").sort_index()
    if not df.index.is_unique or df.isna().any().any():
        raise ValueError("Unexpected duplicate timestamp or missing cell")
    if not (df.casual+df.registered).equals(df.cnt):
        raise ValueError("Source target identity changed")
    return df

def feature_frame(df):
    f=df.copy()
    f["hour"]=f.index.hour
    f["weekday0"]=f.index.dayofweek
    f["month"]=f.index.month
    f["year"]=f.index.year
    f["hour_sin"]=np.sin(2*np.pi*f["hour"]/24)
    f["hour_cos"]=np.cos(2*np.pi*f["hour"]/24)
    # Exact wall-clock offsets, never observation-row offsets.
    for hours in (24,168):
        f[f"lag{hours}"]=df.cnt.reindex(f.index-pd.Timedelta(hours=hours)).to_numpy()
    return f

def slices(f):
    return {"train":f.loc[f.index < TRAIN_END],
            "validation":f.loc[(f.index>=TRAIN_END)&(f.index<TEST_START)],
            "test":f.loc[(f.index>=TEST_START)&(f.index<TEST_END)]}

def common(f):
    # No fabrication of missing hours. Score identical rows for every method.
    return f.dropna(subset=LAGS)

def metrics(y,p):
    y=np.asarray(y,dtype=float);p=np.asarray(p,dtype=float)
    if y.shape!=p.shape or y.ndim!=1 or len(y)==0 or not np.isfinite(p).all() or not np.isfinite(y).all():
        raise ValueError("Metrics require finite same-length nonempty arrays")
    err=p-y
    return {"n":int(len(y)),"mae":float(np.mean(np.abs(err))),"rmse":float(np.sqrt(np.mean(err**2))),
            "mean_error":float(np.mean(err))}

def predict(train,evaluate):
    if not train.index.max()<evaluate.index.min():
        raise ValueError("Chronological ordering required")
    y=train.cnt.to_numpy()
    predictions={"naive_24h":evaluate.lag24.to_numpy(),"naive_168h":evaluate.lag168.to_numpy(),
                 "naive_mean_24_168":evaluate[LAGS].mean(axis=1).to_numpy()}
    for name,columns in MODELS.items():
        if set(columns)&FORBIDDEN:raise ValueError("Forbidden target-derived feature")
        model=HistGradientBoostingRegressor(**PARAMS)
        model.fit(train[columns],y)
        predictions[name]=np.maximum(0,model.predict(evaluate[columns]))
    # Deliberate negative control ONLY: unavailable contemporaneous outcome components.
    bad=LinearRegression().fit(train[["casual","registered"]],y)
    predictions["leaky_components_linear"]=bad.predict(evaluate[["casual","registered"]])
    return predictions,{"component_coefficients":bad.coef_.tolist(),"intercept":float(bad.intercept_)}

def evaluate(train,target):
    pred,bad=predict(train,target)
    results={name:metrics(target.cnt,p) for name,p in pred.items()}
    table=pd.DataFrame({"timestamp":target.index,"actual":target.cnt.to_numpy(),**pred})
    return results,table,bad

def main():
    raw=read_data(); frame=feature_frame(raw)
    parts=slices(frame)
    selected={k:common(v) for k,v in parts.items()}
    validation, vp, bad_v=evaluate(selected["train"],selected["validation"])
    # Predefined settings; no model/parameter selection from the test. Refit on all past common rows.
    test, tp, bad_t=evaluate(pd.concat([selected["train"],selected["validation"]]),selected["test"])
    coverage={}
    for k,part in parts.items():
        coverage[k]={"observed_rows":int(len(part)),"common_rows":int(len(selected[k])),
                     "missing_lag24":int(part.lag24.isna().sum()),"missing_lag168":int(part.lag168.isna().sum()),
                     "first":str(part.index.min()),"last":str(part.index.max())}
    timeline=pd.date_range(raw.index.min(),raw.index.max(),freq="h")
    missing=timeline.difference(raw.index)
    result={
        "source":{"name":"UCI Bike Sharing","doi":"10.24432/C5W894","license":"CC BY 4.0",
                  "provider_download":URL,"download_sha256":ZIP_SHA,"hour_csv_sha256":CSV_SHA},
        "environment":{"python":platform.python_version(),"platform":platform.system(),"os_release":platform.release(),
                       "architecture":platform.machine(),"numpy":np.__version__,"pandas":pd.__version__,
                       "scipy":scipy.__version__,"scikit_learn":sklearn.__version__},
        "audit":{"rows":int(len(raw)),"first":str(raw.index.min()),"last":str(raw.index.max()),
                 "expected_wall_clock_hours":int(len(timeline)),"absent_wall_clock_hours":int(len(missing)),
                 "missing_timestamps":[str(x) for x in missing],
                 "source_missing_cells":int(raw.isna().sum().sum()),
                 "exact_target_component_identity_rows":int(((raw.casual+raw.registered)==raw.cnt).sum())},
        "split":{"train_end_exclusive":str(TRAIN_END),"validation_end_exclusive":str(TEST_START),"test_end_exclusive":str(TEST_END),
                 "coverage":coverage,"final_fit_rows":len(selected["train"])+len(selected["validation"])},
        "model_features":MODELS,"model_parameters":PARAMS,"eligible_rolling_methods":DEPLOYABLE,
        "validation":{"metrics":validation,"leak_control":bad_v},
        "holdout":{"metrics":test,"leak_control":bad_t},
        "holdout_months":{str(month):{name:metrics(g.actual,g[name]) for name in METHODS}
                           for month,g in tp.groupby(tp.timestamp.dt.to_period("M"))},
    }
    output=pathlib.Path("results");output.mkdir(exist_ok=True)
    (output/"metrics.json").write_text(json.dumps(result,indent=2)+"\n")
    vp.to_csv(output/"validation_predictions.csv",index=False,float_format="%.12g",lineterminator="\n")
    tp.to_csv(output/"holdout_predictions.csv",index=False,float_format="%.12g",lineterminator="\n")
    print(json.dumps({"audit":{k:v for k,v in result["audit"].items() if k!="missing_timestamps"},
                      "coverage":coverage,"validation":validation,"holdout":test},indent=2))

if __name__=="__main__":
    main()
