"""Independent row/metric/bootstrap audit, without importing study.py."""
import argparse
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import numpy as np

SHA="e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
FOLD_BOUNDS=[dt.datetime.fromisoformat(s) for s in (
    "2012-01-01","2012-03-01","2012-05-01","2012-07-01","2012-09-01","2012-11-01","2013-01-01")]
METHODS=["naive_24h","naive_168h","naive_mean_24_168","calendar_expanding","calendar_lags_expanding","calendar_frozen","calendar_lags_frozen"]
CONTRASTS={
 "primary_expanding_minus_mean":("calendar_lags_expanding","naive_mean_24_168"),
 "secondary_expanding_minus_frozen":("calendar_lags_expanding","calendar_lags_frozen"),
}


def require_close(actual, expected):
    if not math.isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-9):
        raise AssertionError((actual,expected))


def row_metrics(records, method):
    errors=[float(r[method])-int(r["actual"]) for r in records]
    n=len(errors)
    return dict(n=n,mae=math.fsum(abs(e) for e in errors)/n,
                rmse=math.sqrt(math.fsum(e*e for e in errors)/n),
                mean_error=math.fsum(errors)/n)


def verify(data,output):
    assert hashlib.sha256(data.read_bytes()).hexdigest()==SHA
    raw={}
    with data.open() as f:
        for r in csv.DictReader(f):
            stamp=dt.datetime.fromisoformat(r["dteday"])+dt.timedelta(hours=int(r["hr"]))
            assert stamp not in raw
            raw[stamp]=int(r["cnt"])
            assert raw[stamp]==int(r["casual"])+int(r["registered"])
    assert len(raw)==17379
    p=output/"predictions.csv"
    with p.open() as f:
        records=list(csv.DictReader(f))
    metrics=json.loads((output/"metrics.json").read_text())
    observed_count=0; eligible_count=0; fold_records=[]
    for i,(start,end) in enumerate(zip(FOLD_BOUNDS,FOLD_BOUNDS[1:]),1):
        fold=[r for r in records if int(r["fold"])==i]
        obs=sorted(x for x in raw if start<=x<end)
        eligible=[x for x in obs if x-dt.timedelta(hours=24) in raw and x-dt.timedelta(hours=168) in raw]
        observed_count+=len(obs);eligible_count+=len(eligible)
        assert [dt.datetime.fromisoformat(r["timestamp"]) for r in fold]==eligible
        report=metrics["folds"][i-1]
        assert report["fold"]==i and report["expected_hours"]==(end-start).total_seconds()/3600
        assert report["observed_hours"]==len(obs)
        assert report["eligible_hours"]==len(eligible)
        assert report["missing_either_lag"]==len(obs)-len(eligible)
        assert report["missing_lag24"]==sum(x-dt.timedelta(hours=24) not in raw for x in obs)
        assert report["missing_lag168"]==sum(x-dt.timedelta(hours=168) not in raw for x in obs)
        prior=sorted(x for x in raw if x<start and x-dt.timedelta(hours=24) in raw and x-dt.timedelta(hours=168) in raw)
        assert report["expanding_training_rows"]==len(prior)
        assert dt.datetime.fromisoformat(report["expanding_training_last"])==prior[-1]<start
        for r,x in zip(fold,eligible):
            a=raw[x-dt.timedelta(hours=24)];b=raw[x-dt.timedelta(hours=168)]
            assert int(r["actual"])==raw[x]
            assert float(r["naive_24h"])==a and float(r["naive_168h"])==b
            assert float(r["naive_mean_24_168"])==(a+b)/2
            assert all(math.isfinite(float(r[k])) and float(r[k])>=0 for k in METHODS)
            if i==1:
                assert r["calendar_expanding"]==r["calendar_frozen"]
                assert r["calendar_lags_expanding"]==r["calendar_lags_frozen"]
        for m in METHODS:
            for k,v in row_metrics(fold,m).items():require_close(report["metrics"][m][k],v)
        for key,(a,b) in CONTRASTS.items():
            ma,mb=row_metrics(fold,a),row_metrics(fold,b)
            for metric in ("mae","rmse"):require_close(report["contrasts"][key][metric],ma[metric]-mb[metric])
        fold_records.append(fold)
    assert eligible_count==len(records)
    for m in METHODS:
        for k,v in row_metrics(records,m).items():require_close(metrics["pooled"][m][k],v)
    for key,(a,b) in CONTRASTS.items():
        ma,mb=row_metrics(records,a),row_metrics(records,b)
        for m in ("mae","rmse"):require_close(metrics["contrasts"][key][m],ma[m]-mb[m])
    # Separate per-block accumulation via Python lists and math.fsum,
    # then scalar per-draw arithmetic using independently built groups.
    for days in (7,14):
        for key,(a,b) in CONTRASTS.items():
            rng=np.random.default_rng(20261226+days)
            saved=metrics["paired_bootstrap"][str(days)][key]
            sums=[]
            selections=[]
            for i,(start,end,fold) in enumerate(zip(FOLD_BOUNDS,FOLD_BOUNDS[1:],fold_records)):
                groups=[[] for _ in range(math.ceil((end-start).days/days))]
                for r in fold:
                    groups[(dt.datetime.fromisoformat(r["timestamp"])-start).days//days].append(r)
                assert list(map(len,groups))==saved["eligible_rows_per_block"][i]
                blocks=[]
                for group in groups:
                    ea=[float(r[a])-int(r["actual"]) for r in group]
                    eb=[float(r[b])-int(r["actual"]) for r in group]
                    blocks.append((len(group),math.fsum(map(abs,ea)),math.fsum(map(abs,eb)),
                                   math.fsum(x*x for x in ea),math.fsum(x*x for x in eb)))
                sums.append(blocks)
                selections.append(rng.integers(0,len(blocks),size=(4000,len(blocks))))
            maes=[];rmses=[]
            for d in range(4000):
                selected=[blocks[int(idx)] for blocks,indices in zip(sums,selections) for idx in indices[d]]
                n,a1,b1,a2,b2=[math.fsum(row[col] for row in selected) for col in range(5)]
                maes.append((a1-b1)/n)
                rmses.append(math.sqrt(a2/n)-math.sqrt(b2/n))
            for name,values in (("mae",maes),("rmse",rmses)):
                values.sort()
                # Explicit linear percentile interpolation.
                for idx,q in enumerate((.025,.975)):
                    pos=q*(len(values)-1); lower=math.floor(pos); upper=math.ceil(pos)
                    endpoint=values[lower]+(pos-lower)*(values[upper]-values[lower])
                    require_close(saved["intervals"][name][idx],endpoint)
    return dict(raw_records=len(raw),expected_source_hours=int((max(raw)-min(raw)).total_seconds()/3600)+1,
                observed_evaluation_hours=observed_count,paired_evaluation_rows=eligible_count,
                audited_fold_metric_cells=6*len(METHODS)*4,bootstrap_percentile_endpoints=16,
                verdict="all independent audit assertions passed")


if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--data",type=Path,required=True);ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args();result=verify(args.data,args.output);print(json.dumps(result,indent=2))
