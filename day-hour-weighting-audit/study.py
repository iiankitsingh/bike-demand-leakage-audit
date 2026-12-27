"""Exact fixed-archive bike evaluation weighting and signed-error aggregation."""
import argparse,csv,hashlib,json,math
from collections import defaultdict
from datetime import datetime,timedelta
from fractions import Fraction as F
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
FILES={'data/hour.csv':'e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f','results/validation_predictions.csv':'9a2ae2d5b561ed6b715c3de420b130897a7fe56ecda9fc9c175cd28a090f9004','results/holdout_predictions.csv':'6a4f2e7c20192a0d826fcf905a4eab56b1aab6c4545971188f6c5666c2b7e02a','results/metrics.json':'ffd98b416c3949cdec3450ad4f62a93bcc837c5fdf2f8a3909ada1d497449831'}
METHODS=('naive_24h','naive_168h','naive_mean_24_168','calendar_hgb','calendar_lags_hgb')
SPLITS={'validation':('2012-09-01','2012-11-01'),'holdout':('2012-11-01','2013-01-01')}
HOUR=timedelta(hours=1)

def read(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))

def verify(root):
    for p,d in FILES.items():
        if hashlib.sha256((root/p).read_bytes()).hexdigest()!=d:raise ValueError(f'Changed source archive: {p}')

def source(root):
    raw={}
    for r in read(root/'data/hour.csv'):
        t=datetime.fromisoformat(r['dteday'])+int(r['hr'])*HOUR;y=int(r['cnt'])
        if t in raw or not all(r.values()) or y!=int(r['casual'])+int(r['registered']):raise ValueError('Invalid original source row')
        raw[t]=y
    assert len(raw)==17379 and int((max(raw)-min(raw))/HOUR)+1-len(raw)==165
    return raw

def eligible(raw,t):return t in raw and t-24*HOUR in raw and t-168*HOUR in raw

def collect(root,raw,split):
    a,b=map(datetime.fromisoformat,SPLITS[split]);days=(b-a).days;day_rows={ (a+timedelta(days=i)).date():[] for i in range(days)};observed_by={d:0 for d in day_rows}
    hourly=[a+i*HOUR for i in range(days*24)];common=[t for t in hourly if eligible(raw,t)];observed=[t for t in hourly if t in raw]
    for t in observed:observed_by[t.date()]+=1
    inputs=read(root/'results'/f'{split}_predictions.csv');times=[datetime.fromisoformat(r['timestamp']) for r in inputs]
    if times!=common:raise ValueError('Incomplete or reordered archived common timestamps')
    for t,r in zip(times,inputs):
        actual=int(r['actual']);x=raw[t-24*HOUR];y=raw[t-168*HOUR];assert actual==raw[t]
        values={m:F(r[m]) for m in METHODS};assert [values[m] for m in METHODS[:3]]==[x,y,F(x+y,2)] and all(v>=0 for v in values.values())
        day_rows[t.date()].append({m:v-actual for m,v in values.items()})
    complete=sum(len(v)==24 for v in day_rows.values());partial=sum(0<len(v)<24 for v in day_rows.values());empty=sum(not v for v in day_rows.values())
    coverage={'expected_days':days,'expected_wall_clock_hours':days*24,'observed_rows':len(observed),'common_rows':len(common),'complete_observed_days':sum(v==24 for v in observed_by.values()),'complete_common_days':complete,'partial_common_days':partial,'zero_common_days':empty,'days_with_missing_target_labels':sum(v<24 for v in observed_by.values()),'days_with_observed_rows_missing_lags':sum(len(day_rows[d])<o for d,o in observed_by.items()),'missing_target_hours':days*24-len(observed),'observed_rows_excluded_missing_lags':len(observed)-len(common)}
    if days!=61 or len(common)!=(1404 if split=='validation' else 1417):raise ValueError('Original coverage differs')
    return day_rows,coverage

def summarize(groups,complete):
    sizes=[len(x) for x in groups];n=sum(sizes);d=len(groups)
    if not d or not n:raise ValueError('Empty scored cohort')
    abs_sums=[sum(map(abs,g),F(0)) for g in groups];signed=[sum(g,F(0)) for g in groups]
    micro=sum(abs_sums)/n;macro=sum(a/k for a,k in zip(abs_sums,sizes))/d;aggregated=sum(abs(s)/k for s,k in zip(signed,sizes))/d
    if complete and not all(k==24 for k in sizes):raise ValueError('Noncomplete group in complete cohort')
    daily=sum(map(abs,signed))/d if complete else None
    if aggregated>macro or sum(map(abs,signed))>sum(abs_sums):raise AssertionError('Triangle bound violated')
    cpool=1-sum(map(abs,signed))/sum(abs_sums) if sum(abs_sums) else None
    cday=1-aggregated/macro if macro else None
    return [d,n,micro,macro,micro-macro,aggregated,daily,cpool,cday,sum(s>0 for s in signed),sum(s<0 for s in signed),signed.count(0)]

def rank(values,x):return 1+sum(v<x for v in values)

def build(root,out):
    verify(root);raw=source(root);legacy=json.loads((root/'results/metrics.json').read_text());assert legacy['eligible_rolling_methods']==list(METHODS)
    rows=[];coverage={}
    for split in SPLITS:
        day_rows,coverage[split]=collect(root,raw,split)
        for cohort in ('all_common','complete_common','partial_common'):
            selected=[v for v in day_rows.values() if (bool(v) if cohort=='all_common' else len(v)==24 if cohort=='complete_common' else 0<len(v)<24)]
            if not selected:continue
            stats={m:summarize([[r[m] for r in day] for day in selected],cohort=='complete_common') for m in METHODS}
            for m,v in stats.items():
                if cohort=='all_common' and not math.isclose(float(v[2]),legacy[split]['metrics'][m]['mae'],rel_tol=1e-10,abs_tol=1e-8):raise ValueError('Archived micro MAE differs')
                ranks=[rank([a[j] for a in stats.values()],v[j]) for j in (2,3,5)]
                daily_rank=rank([a[6] for a in stats.values()],v[6]) if v[6] is not None else ''
                rows.append([split,cohort,m,*['' if x is None else str(x) for x in v],*ranks,daily_rank])
    out.mkdir(parents=True,exist_ok=True)
    assert len(rows)==30
    header=['split','cohort','method','days','common_hours','micro_hourly_mae_exact','equal_day_hourly_mae_exact','micro_minus_equal_day_exact','equal_day_absolute_signed_residual_per_common_hour_exact','complete_day_absolute_signed_sum_exact','pooled_cancellation_fraction_exact','equal_day_cancellation_fraction_exact','positive_signed_day_count','negative_signed_day_count','zero_signed_day_count','micro_rank','equal_day_rank','normalized_signed_aggregate_rank','complete_day_signed_sum_rank']
    with (out/'metrics.csv').open('w',newline='') as f:w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows(rows)
    (out/'coverage.json').write_text(json.dumps({'source_sha256':FILES,'source_observed_rows':17379,'source_absent_wall_clock_hours':165,'eligible_methods':list(METHODS),'split_coverage':coverage,'aggregate_metric_rows':len(rows)},sort_keys=True,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,default=ROOT);p.add_argument('--out',type=Path,required=True);a=p.parse_args();build(a.source,a.out)
