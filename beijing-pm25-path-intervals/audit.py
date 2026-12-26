"""Independent arithmetic, parsing and split audit; no imports from study."""
import csv, io, zipfile, ast, math, bisect, hashlib
from fractions import Fraction as F
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

def q(v, a):
    ordered=sorted(v)
    k=-(-((len(v)+1)*(1-a)).numerator//((len(v)+1)*(1-a)).denominator)
    return ordered[k-1] if k<=len(v) else None

def close(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-8),(a,b)

def main():
    metrics={(r['station'],r['nominal'],r['method']):r for r in csv.DictReader(open('metrics.csv'))}
    cq={(r['station'],r['nominal'],r['method']):r for r in csv.DictReader(open('calibration.csv'))}
    quality={r['station']:r for r in csv.DictReader(open('data_quality.csv'))}
    center_hash=hashlib.sha256(); n_hour=n_path=n_metric=0; aggregate=defaultdict(lambda:[0,0,0,0.,0.])
    nested=zipfile.ZipFile(io.BytesIO(zipfile.ZipFile('data/source.zip').read('PRSA2017_Data_20130301-20170228.zip')))
    for member in nested.namelist():
        if not member.endswith('.csv'): continue
        rows=list(csv.DictReader(io.TextIOWrapper(nested.open(member),encoding='utf-8')))
        name=rows[0]['station']; data={}
        for row in rows:
            stamp=datetime(*[int(row[k]) for k in ('year','month','day','hour')])
            assert stamp not in data
            data[stamp]=None if row['PM2.5']=='NA' else F(row['PM2.5'])
        assert len(data)==35064
        assert sum(x is None for x in data.values())==int(quality[name]['missing_hours'])
        groups=defaultdict(list)
        for origin in sorted(k for k in data if k.hour==0):
            targets=[origin+timedelta(hours=h) for h in range(24)]
            prev=[t-timedelta(days=1) for t in targets]
            week=[t-timedelta(days=7) for t in targets]
            assert max(prev+week)<origin
            if any(data.get(t) is None for t in targets+prev+week): continue
            y=[data[t] for t in targets]
            c=[(data[a]+data[b])/2 for a,b in zip(prev,week)]
            e=[abs(a-b) for a,b in zip(y,c)]
            assert all((v*100).denominator==1 for v in c)
            fmt=lambda v: str(int(v)) + '.' + f'{int(v*100)%100:02d}'
            center_hash.update((name+','+str(origin.date())+','+','.join(fmt(v) for v in c)+'\n').encode())
            group='shape' if origin.year<2015 else 'cal' if origin.year==2015 else 'eval'
            groups[group].append((y,c,e))
            n_path+=1; n_hour+=24
        for g in ('shape','cal','eval'): assert len(groups[g])==int(quality[name][g+'_days'])
        scale=[max(F(1),sum(e[h] for _,_,e in groups['shape'])/len(groups['shape'])) for h in range(24)]
        cal=[r[2] for r in groups['cal']]
        for level in [F(4,5),F(9,10),F(19,20)]:
            a=1-level; pooled=q([x for row in cal for x in row],a)
            raw=q([max(row) for row in cal],a)
            scaled=q([max(x/s for x,s in zip(row,scale)) for row in cal],a)
            ws={'pooled':[pooled]*24,'per_hour':[q([row[h] for row in cal],a) for h in range(24)],
                'path_max':[raw]*24,'scaled_path_max':[None if scaled is None else scaled*s for s in scale],
                'bonferroni':[q([row[h] for row in cal],a/24) for h in range(24)]}
            for method,w in ws.items():
                key=(name,str(level),method); r=metrics[key]; cr=cq[key]
                cw=[float(x.strip()) for x in cr['widths'][1:-1].split(',')]
                for x,t in zip(w,cw):
                    if x is None: assert math.isinf(t)
                    else: close(x,t)
                for x,t in zip(scale,ast.literal_eval(cr['scale'])): close(x,t)
                path=hours=0; total_width=total_score=0.; days=groups['eval']
                for y,c,_ in days:
                    cover=[]
                    for yt,ct,wt in zip(y,c,w):
                        if wt is None:
                            cover.append(True); total_width=total_score=math.inf; continue
                        lo=max(F(0),ct-wt); hi=ct+wt
                        cover.append(lo<=yt<=hi)
                        width=hi-lo
                        total_width+=float(width)
                        total_score+=float(width+2/a*max(lo-yt,yt-hi,F(0)))
                    path+=all(cover); hours+=sum(cover)
                assert path==int(r['path_covered']) and hours==int(r['hour_covered']), (key,path,hours,r)
                assert len(days)==int(r['days'])
                close(total_width/(24*len(days)),r['mean_width']); close(total_score/(24*len(days)),r['mean_interval_score'])
                aa=aggregate[(str(level),method)]
                for i,val in enumerate((len(days),path,hours,total_width,total_score)): aa[i]+=val
                n_metric+=1
    for (level,method),(n,path,hours,width,score) in aggregate.items():
        r=metrics[('ALL_MICRO',level,method)]
        assert (n,path,hours)==(int(r['days']),int(r['path_covered']),int(r['hour_covered']))
        close(width/(n*24),r['mean_width']); close(score/(n*24),r['mean_interval_score'])
        n_metric+=1
    assert center_hash.hexdigest()==Path("centers.sha256").read_text().strip()
    print(f'Independent Fraction audit PASS: {n_path:,} complete station-days, {n_hour:,} target centers, {n_metric} records; exact coverage and bounded widths/score tolerance 1e-10.')
if __name__=='__main__': main()
