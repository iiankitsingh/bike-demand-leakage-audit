"""Independent exact-rational audit against original source (no study import)."""
import csv
import hashlib
import json
from collections import Counter
from datetime import datetime, timedelta
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent


def require(condition):
    if not condition:
        raise ValueError("Independent check failed")


def audit(report, source=HERE.parent/"data/hour.csv"):
    require(hashlib.sha256(source.read_bytes()).hexdigest() == report["source_sha256"] ==
            "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f")
    require(hashlib.sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest()==report["protocol_sha256"]==
            "6399a2947fed228c4dfe671032d3ea063b2bee3763688e5ba0da73fee7d6837a")
    obs={}
    with source.open(newline="") as stream:
        for r in csv.DictReader(stream):
            stamp=datetime.fromisoformat(r["dteday"])+timedelta(hours=int(r["hr"]))
            require(stamp not in obs)
            obs[stamp]=int(r["cnt"])
    day=lambda d:[obs.get(d+timedelta(hours=h)) for h in range(24)]
    complete=lambda d:None not in day(d)
    rows={}
    for r in report["rows"]:
        key=(r["date"],r["lead_hours"],r["method"])
        require(key not in rows)
        rows[key]=r
    expected=set()
    exclusion=[]
    d=datetime(2012,1,1)
    while d.year==2012:
        label=d.date().isoformat()
        missing=[lag for lag in (0,2,3,7,8,9,14,21) if not complete(d-timedelta(days=lag))]
        if missing:
            exclusion.append({"date":label,"missing_lags":missing})
        else:
            for lead in (24,168):
                origin=d-timedelta(hours=lead)
                for method,step in (("daily",1),("weekly",7)):
                    dates=[]
                    candidate=d
                    while len(dates)<2:
                        candidate-=timedelta(days=step)
                        if candidate+timedelta(hours=23)<origin:
                            dates.append(candidate)
                    actual=day(d)
                    predictions=[sum(Fraction(obs[t+timedelta(hours=h)],2) for t in dates) for h in range(24)]
                    errors=[p-a for p,a in zip(predictions,actual)]
                    k=(label,lead,method)
                    expected.add(k)
                    require(rows[k]=={"date":label,"lead_hours":lead,"method":method,
                             "source_dates":[t.date().isoformat() for t in dates],
                             "actual_total":sum(actual),"prediction_twice":2*sum(predictions),
                             "signed_error_twice":2*sum(errors),
                             "sum_hourly_abs_error_twice":2*sum(map(abs,errors))})
        d+=timedelta(days=1)
    require(expected==set(rows) and exclusion==report["excluded"])
    require(report["target_days"]==len(expected)//4)
    require(report["complete_source_days"]==sum(complete(datetime.combine(t,datetime.min.time())) for t in set(x.date() for x in obs)))
    cohorts={"all":lambda d:True,"weekday":lambda d:d.weekday()<5,"weekend":lambda d:d.weekday()>=5}
    for m in range(1,13,2):
        cohorts[f"{m:02d}-{m+1:02d}"]=lambda d,m=m:d.month in (m,m+1)
    require(set(report["summary"])==set(cohorts))
    metric_count=0
    for label,select in cohorts.items():
        for lead in (24,168):
            info=report["summary"][label][str(lead)]
            winners={"daily_total":Counter({"daily":0,"weekly":0,"tie":0}),"hourly_sum":Counter({"daily":0,"weekly":0,"tie":0}),"strict_opposite":0}
            dates=sorted({key[0] for key in expected if key[1]==lead and select(datetime.fromisoformat(key[0]))})
            for method in ("daily","weekly"):
                rr=[rows[(d,lead,method)] for d in dates]
                e=[Fraction(r["signed_error_twice"],2) for r in rr]
                h=[Fraction(r["sum_hourly_abs_error_twice"],2) for r in rr]
                n=len(dates)
                calculated={"daily_total_mae":sum(map(abs,e))/n,
                            "mean_sum_hourly_abs_error":sum(h)/n,
                            "hourly_mae":sum(h)/(24*n),
                            "mean_cancellation_gap":sum(t-abs(s) for s,t in zip(e,h))/n,
                            "daily_bias":sum(e)/n,
                            "absolute_error_retention":sum(map(abs,e))/sum(h)}
                observed=info["methods"][method]
                require(observed["days"]==n and set(observed)==set(calculated)|{"days"})
                for key,value in calculated.items():
                    require(observed[key]=={"fraction":str(value),"decimal":round(float(value),9)})
                    metric_count+=1
            for d in dates:
                pair=[rows[(d,lead,method)] for method in ("daily","weekly")]
                w=[]
                for label2,k in [("daily_total","signed_error_twice"),("hourly_sum","sum_hourly_abs_error_twice")]:
                    a,b=[abs(r[k]) for r in pair]
                    result="daily" if a<b else "weekly" if b<a else "tie"
                    winners[label2][result]+=1; w.append(result)
                winners["strict_opposite"]+=int(set(w)=={"daily","weekly"})
            require(winners==info["winners"])
    return {"forecast_days":len(expected),"hourly_predictions":len(expected)*24,"metrics":metric_count,"excluded_days":len(exclusion)}


if __name__=="__main__":
    import sys
    print(json.dumps(audit(json.loads(Path(sys.argv[1]).read_text())),sort_keys=True))
