"""Retrospective common-origin complete-day forecast aggregation audit."""
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "data/hour.csv"
SOURCE_SHA = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"
RULES = {(24, "daily"): (2, 3), (24, "weekly"): (7, 14),
         (168, "daily"): (8, 9), (168, "weekly"): (14, 21)}


def load(source=SOURCE):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("Source fingerprint mismatch")
    days = defaultdict(dict)
    with source.open(newline="") as f:
        for row in csv.DictReader(f):
            d, h, n = date.fromisoformat(row["dteday"]), int(row["hr"]), int(row["cnt"])
            if not 0 <= h < 24 or h in days[d] or n < 0:
                raise ValueError("Invalid or duplicate observation")
            days[d][h] = n
    return {d: tuple(hours[h] for h in range(24)) for d, hours in days.items()
            if len(hours) == 24}


def evaluate(days):
    all_lags = sorted({lag for pair in RULES.values() for lag in pair})
    rows, excluded = [], []
    d = date(2012, 1, 1)
    while d.year == 2012:
        missing = [lag for lag in [0, *all_lags] if d - timedelta(days=lag) not in days]
        if missing:
            excluded.append({"date": d.isoformat(), "missing_lags": missing})
        else:
            y = days[d]
            for (lead, method), pair in RULES.items():
                sources = [d - timedelta(days=lag) for lag in pair]
                assert all(s < d - timedelta(hours=lead) for s in sources)
                pred2 = [a + b for a, b in zip(*(days[s] for s in sources), strict=True)]
                err2 = [p - 2 * a for p, a in zip(pred2, y, strict=True)]
                rows.append({"date": d.isoformat(), "lead_hours": lead, "method": method,
                             "source_dates": [s.isoformat() for s in sources],
                             "actual_total": sum(y), "prediction_twice": sum(pred2),
                             "signed_error_twice": sum(err2),
                             "sum_hourly_abs_error_twice": sum(map(abs, err2))})
        d += timedelta(days=1)
    return rows, excluded


def number(x):
    return {"fraction": str(x), "decimal": round(float(x), 9)}


def metrics(rows):
    n = len(rows)
    signed = sum(r["signed_error_twice"] for r in rows)
    daily = sum(abs(r["signed_error_twice"]) for r in rows)
    hourly = sum(r["sum_hourly_abs_error_twice"] for r in rows)
    assert daily <= hourly
    return {"days": n, "daily_total_mae": number(Fraction(daily, 2*n)),
            "mean_sum_hourly_abs_error": number(Fraction(hourly, 2*n)),
            "hourly_mae": number(Fraction(hourly, 48*n)),
            "mean_cancellation_gap": number(Fraction(hourly-daily, 2*n)),
            "daily_bias": number(Fraction(signed, 2*n)),
            "absolute_error_retention": number(Fraction(daily, hourly)) if hourly else None}


def compare(rows):
    pairs = defaultdict(dict)
    for r in rows:
        pairs[r["date"]][r["method"]] = r
    counts = {"daily_total": {"daily": 0, "weekly": 0, "tie": 0},
              "hourly_sum": {"daily": 0, "weekly": 0, "tie": 0}, "strict_opposite": 0}
    for p in pairs.values():
        winners = []
        for label, key in [("daily_total", "signed_error_twice"),
                           ("hourly_sum", "sum_hourly_abs_error_twice")]:
            a, b = abs(p["daily"][key]), abs(p["weekly"][key])
            w = "daily" if a < b else "weekly" if b < a else "tie"
            counts[label][w] += 1
            winners.append(w)
        counts["strict_opposite"] += set(winners) == {"daily", "weekly"}
    return counts


def summarize(rows):
    groups = {"all": rows}
    for label in ("weekday", "weekend"):
        groups[label] = [r for r in rows if (date.fromisoformat(r["date"]).weekday() < 5) == (label == "weekday")]
    for start in range(1, 13, 2):
        groups[f"{start:02d}-{start+1:02d}"] = [r for r in rows if start <= date.fromisoformat(r["date"]).month <= start+1]
    result = {}
    for key, group in groups.items():
        result[key] = {}
        for lead in (24,168):
            lead_rows = [r for r in group if r["lead_hours"]==lead]
            result[key][str(lead)] = {"methods": {method: metrics([r for r in lead_rows if r["method"]==method])
                                                  for method in ("daily","weekly")}, "winners":compare(lead_rows)}
    return result


def run():
    days = load()
    rows, excluded = evaluate(days)
    return {"source_sha256": SOURCE_SHA, "protocol_sha256":hashlib.sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest(),
            "complete_source_days":len(days),"target_days":len(rows)//4,"excluded":excluded,
            "rows":rows,"summary":summarize(rows)}


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args=parser.parse_args()
    args.out.write_text(json.dumps(run(),indent=2,sort_keys=True)+"\n")
