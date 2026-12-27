"""Independent integer-hour source oracle and direct exact row/day aggregation."""
import argparse,csv,hashlib,json,math
from collections import Counter,defaultdict
from datetime import date
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def read(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))

def audit(root,out):
    hashes={'data/hour.csv':'e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f','results/validation_predictions.csv':'9a2ae2d5b561ed6b715c3de420b130897a7fe56ecda9fc9c175cd28a090f9004','results/holdout_predictions.csv':'6a4f2e7c20192a0d826fcf905a4eab56b1aab6c4545971188f6c5666c2b7e02a','results/metrics.json':'ffd98b416c3949cdec3450ad4f62a93bcc837c5fdf2f8a3909ada1d497449831'}
    for p,v in hashes.items():assert hashlib.sha256((root/p).read_bytes()).hexdigest()==v
    raw={}
    for r in read(root/'data/hour.csv'):
        h=int(r['hr']);assert 0<=h<24 and all(r.values());i=date.fromisoformat(r['dteday']).toordinal()*24+h;cnt=int(r['cnt']);assert i not in raw and cnt==int(r['casual'])+int(r['registered']);raw[i]=cnt
    assert len(raw)==17379 and max(raw)-min(raw)+1-len(raw)==165
    old=json.loads((root/'results/metrics.json').read_text());saved=read(out/'metrics.csv');index={(r['split'],r['cohort'],r['method']):r for r in saved};assert len(index)==len(saved)==30
    methods=('naive_24h','naive_168h','naive_mean_24_168','calendar_hgb','calendar_lags_hgb');assert old['eligible_rolling_methods']==list(methods)
    coverage={};checked=0
    for split,left,right in [('validation','2012-09-01','2012-11-01'),('holdout','2012-11-01','2013-01-01')]:
        start=date.fromisoformat(left).toordinal();end=date.fromisoformat(right).toordinal();days=list(range(start,end));assert len(days)==61
        observed={t for t in range(start*24,end*24) if t in raw};common={t for t in observed if t-24 in raw and t-168 in raw}
        rows=read(root/'results'/f'{split}_predictions.csv');data={}
        for r in rows:
            ds,ts=r['timestamp'].split(' ');hh,mm,ss=map(int,ts.split(':'));assert mm==ss==0 and 0<=hh<24;t=date.fromisoformat(ds).toordinal()*24+hh
            assert t in common and t not in data and int(r['actual'])==raw[t];p={m:Fraction(Decimal(r[m])) for m in methods};assert [p[m] for m in methods[:3]]==[raw[t-24],raw[t-168],Fraction(raw[t-24]+raw[t-168],2)];assert all(v>=0 for v in p.values());data[t]={m:p[m]-raw[t] for m in methods}
        assert set(data)==common and len(common)==(1404 if split=='validation' else 1417)
        observed_by=Counter(t//24 for t in observed);common_by=Counter(t//24 for t in common)
        cov={'expected_days':len(days),'expected_wall_clock_hours':24*len(days),'observed_rows':len(observed),'common_rows':len(common),'complete_observed_days':sum(observed_by[d]==24 for d in days),'complete_common_days':sum(common_by[d]==24 for d in days),'partial_common_days':sum(0<common_by[d]<24 for d in days),'zero_common_days':sum(common_by[d]==0 for d in days),'days_with_missing_target_labels':sum(observed_by[d]!=24 for d in days),'days_with_observed_rows_missing_lags':sum(common_by[d]!=observed_by[d] for d in days),'missing_target_hours':24*len(days)-len(observed),'observed_rows_excluded_missing_lags':len(observed)-len(common)};coverage[split]=cov
        for cohort,chosen in [('all_common',{d for d in days if common_by[d]}),('complete_common',{d for d in days if common_by[d]==24}),('partial_common',{d for d in days if 0<common_by[d]<24})]:
            eligible_hours=[t for t in common if t//24 in chosen];d=len(chosen);n=len(eligible_hours);assert d and n
            by_metric={}
            for m in methods:
                # Equal-day first via direct inverse-day-sized row weights, not per-day absolute sums as in main.
                micro=sum((abs(data[t][m])*Fraction(1,n) for t in eligible_hours),Fraction(0));macro=sum((abs(data[t][m])*Fraction(1,d*common_by[t//24]) for t in eligible_hours),Fraction(0))
                signed=defaultdict(Fraction)
                for t in eligible_hours:signed[t//24]+=data[t][m]
                assert set(signed)==chosen
                norm=sum((abs(v)*Fraction(1,d*common_by[k]) for k,v in signed.items()),Fraction(0));tot=sum(map(abs,signed.values()),Fraction(0));daily=tot/d if cohort=='complete_common' else None
                pool=1-tot/(micro*n) if micro else None;day=1-norm/macro if macro else None
                assert norm<=macro and tot<=micro*n
                r=index[split,cohort,m];assert int(r['days'])==d and int(r['common_hours'])==n
                values={'micro_hourly_mae_exact':micro,'equal_day_hourly_mae_exact':macro,'micro_minus_equal_day_exact':micro-macro,'equal_day_absolute_signed_residual_per_common_hour_exact':norm,'complete_day_absolute_signed_sum_exact':daily,'pooled_cancellation_fraction_exact':pool,'equal_day_cancellation_fraction_exact':day}
                for field,value in values.items():assert (Fraction(r[field]) if r[field] else None)==value,(split,cohort,m,field)
                assert tuple(int(r[x]) for x in ('positive_signed_day_count','negative_signed_day_count','zero_signed_day_count'))==(sum(v>0 for v in signed.values()),sum(v<0 for v in signed.values()),sum(v==0 for v in signed.values()))
                if cohort=='all_common':assert math.isclose(float(micro),old[split]['metrics'][m]['mae'],rel_tol=1e-10,abs_tol=1e-8)
                by_metric[m]=(micro,macro,norm,daily);checked+=1
            # Independent tie ranking via sorted exact metrics; first position of ties.
            for m,values in by_metric.items():
                r=index[split,cohort,m]
                for j,field in enumerate(('micro_rank','equal_day_rank','normalized_signed_aggregate_rank','complete_day_signed_sum_rank')):
                    v=values[j]
                    if v is None:assert not r[field]
                    else:assert int(r[field])==sorted(x[j] for x in by_metric.values()).index(v)+1
    assert checked==30
    cov=json.loads((out/'coverage.json').read_text());assert cov=={'source_sha256':hashes,'source_observed_rows':17379,'source_absent_wall_clock_hours':165,'eligible_methods':list(methods),'split_coverage':coverage,'aggregate_metric_rows':30}
    print('PASS: 17,379 integer-hour source records, 165 missing wall-clock labels, 2,821 original common timestamps, 8,463 seasonal baseline values, 30 exact weighting/cancellation summaries and ranks, 10 original eligible-method pooled MAEs; aggregate only')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,default=ROOT);p.add_argument('--out',type=Path,required=True);a=p.parse_args();audit(a.source,a.out)
