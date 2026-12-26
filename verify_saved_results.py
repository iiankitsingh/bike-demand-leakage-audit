"""Read-only stdlib verification of the original fixed-split bike forecast report."""
import argparse
import csv
from datetime import datetime, timedelta
import hashlib
import io
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV_SHA = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
ZIP_SHA = "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401"
METHODS = ("naive_24h","naive_168h","naive_mean_24_168","calendar_hgb",
           "calendar_lags_hgb","observed_weather_oracle","leaky_components_linear")
SPLIT_ENDS = ("2012-09-01","2012-11-01","2013-01-01")
HOUR = timedelta(hours=1)
LAG24 = 24*HOUR
LAG168 = 168*HOUR


def require(ok, message):
    if not ok:
        raise ValueError(message)


def raw_counts(path):
    data=path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == CSV_SHA, "Original hourly CSV hash differs")
    raw = {}
    with io.StringIO(data.decode("utf-8"),newline="") as stream:
        for row in csv.DictReader(stream):
            stamp = datetime.fromisoformat(row["dteday"]) + int(row["hr"])*HOUR
            require(stamp not in raw and all(row.values()), "Duplicate timestamp or missing source cell")
            total = int(row["cnt"])
            require(total == int(row["casual"]) + int(row["registered"]), "Target component identity differs")
            raw[stamp] = total
    require(len(raw) == 17379, "Unexpected source row count")
    return raw


def expected_report(raw):
    stamps = sorted(raw)
    first,last = stamps[0],stamps[-1]
    hours = (last-first)//HOUR + 1
    missing = [str(first+i*HOUR) for i in range(hours) if first+i*HOUR not in raw]
    audit = {"rows":len(raw),"first":str(first),"last":str(last),
             "expected_wall_clock_hours":hours,"absent_wall_clock_hours":len(missing),
             "missing_timestamps":missing,"source_missing_cells":0,
             "exact_target_component_identity_rows":len(raw)}
    bounds = [first,*map(datetime.fromisoformat,SPLIT_ENDS)]
    coverage, eligible = {}, {}
    for split,start,end in zip(("train","validation","test"),bounds,bounds[1:]):
        observed = [t for t in stamps if start<=t<end]
        common = [t for t in observed if t-LAG24 in raw and t-LAG168 in raw]
        eligible[split] = common
        coverage[split] = {"observed_rows":len(observed),"common_rows":len(common),
                           "missing_lag24":sum(t-LAG24 not in raw for t in observed),
                           "missing_lag168":sum(t-LAG168 not in raw for t in observed),
                           "first":str(observed[0]),"last":str(observed[-1])}
    partition = {"train_end_exclusive":str(bounds[1]),"validation_end_exclusive":str(bounds[2]),
                 "test_end_exclusive":str(bounds[3]),"coverage":coverage,
                 "final_fit_rows":len(eligible["train"])+len(eligible["validation"])}
    return audit,partition,eligible


def predictions(path, raw, eligible):
    with path.open(encoding="utf-8", newline="") as stream:
        reader=csv.DictReader(stream)
        require(tuple(reader.fieldnames or ()) == ("timestamp","actual",*METHODS),
                f"{path.name}: expected exact prediction columns")
        rows=list(reader)
    require(all(None not in r and all(v is not None for v in r.values()) for r in rows),
            f"{path.name}: malformed prediction row")
    times=[datetime.fromisoformat(r["timestamp"]) for r in rows]
    require(times == eligible, f"{path.name}: incomplete, duplicate, unexpected or reordered common timestamps")
    for r,t in zip(rows,times):
        y=raw[t];a=raw[t-LAG24];b=raw[t-LAG168]
        require(int(r["actual"]) == y, f"{t}: target differs")
        require((float(r["naive_24h"]),float(r["naive_168h"]),float(r["naive_mean_24_168"])) == (a,b,(a+b)/2),
                f"{t}: seasonal baseline differs")
        require(all(math.isfinite(float(r[m])) and float(r[m])>=0 for m in METHODS),
                f"{t}: missing, nonfinite or negative demand prediction")
    return rows


def metrics(rows, stated, name):
    require(set(stated)==set(METHODS), f"{name}: incomplete method coverage")
    for method in METHODS:
        errors=[float(r[method])-int(r["actual"]) for r in rows]
        n=len(errors)
        expected={"n":n,"mae":math.fsum(map(abs,errors))/n,
                  "rmse":math.sqrt(math.fsum(x*x for x in errors)/n),
                  "mean_error":math.fsum(errors)/n}
        actual=stated[method]
        require(set(actual)==set(expected), f"{name}/{method}: incomplete metric fields")
        require(type(actual["n"]) is int and actual["n"]==n, f"{name}/{method}: wrong denominator")
        # Saved CSVs use 12 significant digits; JSON metrics retain full precision.
        for field in ("mae","rmse","mean_error"):
            require(math.isclose(actual[field],expected[field],rel_tol=1e-10,abs_tol=1e-8),
                    f"{name}/{method}/{field}: metric differs")


def verify(source, out):
    raw=raw_counts(source)
    report=json.loads((out/"metrics.json").read_text(encoding="utf-8"))
    audit,partition,eligible=expected_report(raw)
    require(report["audit"]==audit,"Source audit metadata or exact missing-hour list differs")
    require(report["split"]==partition,"Split boundaries or coverage metadata differs")
    require(report["source"]["hour_csv_sha256"]==CSV_SHA and report["source"]["download_sha256"]==ZIP_SHA
            and report["source"]["doi"]=="10.24432/C5W894"
            and report["source"]["license"]=="CC BY 4.0"
            and report["source"]["provider_download"]=="https://archive.ics.uci.edu/static/public/275/bike%2Bsharing%2Bdataset.zip",
            "Recorded source identity differs")
    require(report["eligible_rolling_methods"]==list(METHODS[:5]),
            "Deployable-method labels differ (weather/leak controls must stay separate)")
    val=predictions(out/"validation_predictions.csv",raw,eligible["validation"])
    holdout=predictions(out/"holdout_predictions.csv",raw,eligible["test"])
    metrics(val,report["validation"]["metrics"],"validation")
    metrics(holdout,report["holdout"]["metrics"],"holdout")
    months={"2012-11","2012-12"}
    require(set(report["holdout_months"])==months,"Incomplete or unexpected holdout month coverage")
    for month in sorted(months):
        rows=[r for r in holdout if r["timestamp"][:7]==month]
        require(len(rows)==sum(t.strftime("%Y-%m")==month for t in eligible["test"]),f"{month}: missing target rows")
        metrics(rows,report["holdout_months"][month],month)
    return {"source_rows":len(raw),"absent_wall_clock_hours":audit["absent_wall_clock_hours"],
            "validation_common_rows":len(val),"holdout_common_rows":len(holdout),
            "holdout_month_rows":{m:sum(r["timestamp"][:7]==m for r in holdout) for m in sorted(months)},
            "seasonal_baseline_values":3*(len(val)+len(holdout)),
            "metric_fields":4*len(METHODS)*(2+len(months))}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=ROOT/"data/hour.csv")
    parser.add_argument("--out",type=Path,default=ROOT/"results",help="Existing original-format result directory")
    args=parser.parse_args()
    try:
        result=verify(args.source,args.out)
    except (OSError,ValueError,TypeError,KeyError,ZeroDivisionError) as error:
        parser.exit(1,f"Report verification failed: {error}\n")
    print(json.dumps(result,indent=2))
    print("Saved-report consistency only; no model fitting, remote archive fetch or deployment assessment.")


if __name__=="__main__":
    main()
