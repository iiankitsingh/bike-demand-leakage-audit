"""Independent standard-library audit: recompute chronological sets and exact ranks."""
import argparse,bisect,csv,hashlib,math,pathlib,random,statistics
from collections import defaultdict
from datetime import datetime,timedelta
from fractions import Fraction

def rows(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def SHA(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def equal(a,b,atol=1e-10):assert math.isclose(float(a),float(b),rel_tol=1e-13,abs_tol=atol),(a,b)
def mean(a):return math.fsum(a)/len(a)
def main(src,out):
    data_path=src/'data/hour.csv';point_path=src/'rolling-origin-extension/results/predictions.csv';assert SHA(data_path)=='e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f' and SHA(point_path)=='05f45c18c71974c5f8b921e66766043e900e127002c3c5565070456813ec2e75';original=rows(data_path);point=rows(point_path);data={datetime.fromisoformat(r['dteday'])+timedelta(hours=int(r['hr'])):r for r in original};assert len(data)==len(original)==17379
    times=[datetime.fromisoformat(r['timestamp']) for r in point];assert len(set(times))==8646 and times==sorted(times);actual=[int(data[t]['cnt']) for t in times];assert actual==[int(float(p['actual'])) for p in point];start=datetime(2012,3,1);assert bisect.bisect_left(times,start)==1420
    for t,r in zip(times,point):assert float(r['naive_mean_24_168'])==(int(data[t-timedelta(days=1)]['cnt'])+int(data[t-timedelta(days=7)]['cnt']))/2
    expected_series={'seasonal':[float(r['naive_mean_24_168']) for r in point],'hgb':[float(r['calendar_lags_expanding']) for r in point]}
    raw=rows(out/'intervals.csv');assert len(raw)==144520;bykey={(r['timestamp'],r['model'],int(r['delay']),int(r['level']),r['policy']):r for r in raw};assert len(bykey)==len(raw);summaries=defaultdict(list);paired=defaultdict(dict)
    for model,delay,levels in [('seasonal',1,[90,95]),('hgb',1,[90,95]),('hgb',24,[90])]:
        errors=[abs(a-p) for a,p in zip(actual,expected_series[model])];fixed_end=bisect.bisect_right(times,start-timedelta(hours=delay));fixed=sorted(errors[:fixed_end]);assert fixed_end>1000
        for i in range(1420,len(point)):
            t=times[i];ts=t.isoformat(sep=' ');eligible_end=bisect.bisect_right(times,t-timedelta(hours=delay));assert eligible_end<=i;window_start=bisect.bisect_left(times,t-timedelta(days=28));ix=list(range(window_start,eligible_end));same=[j for j in ix if times[j].hour//4==t.hour//4];fallback=len(same)<30;same=ix if fallback else same
            exp=sorted(errors[:eligible_end]);rolling=sorted(errors[window_start:eligible_end]);hour=sorted(errors[j] for j in same)
            for policy,sorted_res,first,last in [('fixed',fixed,0,fixed_end-1),('expanding',exp,0,eligible_end-1),('rolling',rolling,window_start,eligible_end-1),('rolling_hour',hour,same[0],same[-1])]:
                for level in levels:
                    r=bykey[(ts,model,delay,level,policy)];n=len(sorted_res);rank=math.ceil(Fraction((n+1)*level,100));q=sorted_res[rank-1];forecast=expected_series[model][i];y=actual[i];lo=max(0,forecast-q);hi=max(0,forecast+q);width=hi-lo;below=int(y<lo);above=int(y>hi);hit=int(lo<=y<=hi);score=width+float(Fraction(200,100-level))*(lo-y if below else y-hi if above else 0)
                    ints={'cal_n':n,'cal_k':rank,'fallback':int(policy=='rolling_hour' and fallback),'hit':hit,'below':below,'above':above,'fold':(t.month-1)//2+1,'hour_bin':t.hour//4,'workingday':int(data[t]['workingday'])}
                    for k,v in ints.items():assert int(r[k])==v,(ts,model,delay,level,policy,k,r[k],v)
                    for k,v in {'forecast':forecast,'actual':y,'q':q,'lo':lo,'hi':hi,'width':width,'score':score}.items():equal(r[k],v)
                    assert r['cal_first']==times[first].isoformat(sep=' ') and r['cal_last']==times[last].isoformat(sep=' ')
                    for ty,st in [('all','all'),('fold',str(ints['fold'])),('hourbin',str(ints['hour_bin'])),('workingday',str(ints['workingday']))]:summaries[(model,delay,level,policy,ty,st)].append((hit,below,above,width,score,ints['fallback']))
                    if model=='hgb' and delay==1 and level==90:paired[t][policy]=(score,width,hit)
    sm=rows(out/'summary.csv');assert len(sm)==len(summaries)==280
    for r in sm:
        k=(r['model'],int(r['delay']),int(r['level']),r['policy'],r['stratum_type'],r['stratum']);v=summaries[k];n=len(v);assert n==int(r['n']);assert sum(x[0] for x in v)==int(r['hits']) and sum(x[1] for x in v)==int(r['below']) and sum(x[2] for x in v)==int(r['above']);assert sum(x[5] for x in v)==int(r['fallback_n']);equal(r['coverage'],mean([x[0] for x in v]));equal(r['mean_width'],mean([x[3] for x in v]));equal(r['mean_score'],mean([x[4] for x in v]))
    bs=rows(out/'bootstrap.csv');assert len(bs)==18;lookup={(r['left'],r['right'],int(r['days']),r['metric']):r for r in bs}
    for left,right in [('rolling_hour','fixed'),('rolling','fixed'),('rolling_hour','rolling')]:
        for days in (7,14):
            groups=defaultdict(list);allv=[]
            for t,pol in sorted(paired.items()):
                f=(t.month-1)//2+1;startf=datetime(2012,2*f-1,1);key=(f,(t-startf).days//days);delta=tuple(a-b for a,b in zip(pol[left],pol[right]));allv.append(delta);groups[key].append(delta)
            grouped=defaultdict(list)
            for (f,ix),d in sorted(groups.items()):grouped[f].append((len(d),*(math.fsum(x[j] for x in d) for j in range(3))))
            rng=random.Random(2026122731+days);samples=[[],[],[]]
            for _ in range(4000):
                picked=[]
                for f in sorted(grouped):
                    for j in range(len(grouped[f])):picked.append(grouped[f][rng.randrange(len(grouped[f]))])
                n=sum(x[0] for x in picked)
                for j in range(3):samples[j].append(math.fsum(x[j+1] for x in picked)/n)
            for j,metric in enumerate(('score','width','coverage')):
                r=lookup[left,right,days,metric];assert int(r['blocks'])==len(groups) and int(r['draws'])==4000;equal(r['point'],mean([x[j] for x in allv]));p=statistics.quantiles(samples[j],n=40,method='inclusive');equal(r['low'],p[0]);equal(r['high'],p[-1])
    print('PASS: 17,379 source rows; 8,646 point predictions and exact seasonal values; 144,520 chronological interval rows, eligible sets/quantiles/metrics; 280 summaries; 18 paired bootstrap contrasts, 36 endpoints.')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();main(a.source,a.out)
