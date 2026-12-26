"""Point-forecast blends, Python standard library, frozen CSV input."""
import csv,json,hashlib,sys,math,random
from datetime import datetime,timedelta
from pathlib import Path
from bisect import bisect_left
W=(0.,.25,.5,.75,1.)
WINDOWS=(7,28,56)
CUTOFF=datetime(2012,3,1)
METHODS=('seasonal','expanding','equal','adaptive7','adaptive28','adaptive56')
BLOB='3203625d5db3bf29ddbe60e1eece77c1c758d387'
def load(path):
    data=Path(path).read_bytes()
    assert hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==BLOB
    rows=[]
    with open(path,newline='') as f:
        for q in csv.DictReader(f):
            rows.append((datetime.fromisoformat(q['timestamp']),int(q['fold']),int(q['actual']),float(q['naive_mean_24_168']),float(q['calendar_lags_expanding'])))
    assert len(rows)==8646 and all(x[0]<y[0] for x,y in zip(rows,rows[1:]))
    assert sum(r[0]<CUTOFF for r in rows)==1420
    assert all(math.isfinite(x) and x>=0 for r in rows for x in r[2:])
    return rows

def adaptive(rows):
    stamps=[r[0] for r in rows]
    errors=[[abs((1-w)*r[3]+w*r[4]-r[2]) for r in rows] for w in W]
    out=[]
    for i,r in enumerate(rows):
        ws={}
        for d in WINDOWS:
            lo=bisect_left(stamps,r[0]-timedelta(days=d),hi=i)
            if lo==i:
                ws[d]=(.5,0)
                continue
            j=min(range(len(W)),key=lambda j:(math.fsum(errors[j][lo:i]),abs(W[j]-.5),W[j]))
            ws[d]=(W[j],i-lo)
        out.append(ws)
    return out

def predictions(rows,weights):
    records=[]
    for r,ws in zip(rows,weights):
        t,fold,y,s,h=r
        if t<CUTOFF: continue
        x={'timestamp':t.isoformat(sep=' '),'fold':fold,'actual':y,'seasonal':s,'expanding':h,'equal':(s+h)/2}
        for d,(w,n) in ws.items():
            x[f'adaptive{d}']=(1-w)*s+w*h
            x[f'weight{d}']=w
            x[f'n{d}']=n
        records.append(x)
    return records

def metrics(records,key):
    er=[r[key]-r['actual'] for r in records]
    return {'n':len(er),'mae':math.fsum(map(abs,er))/len(er),'rmse':math.sqrt(math.fsum(e*e for e in er)/len(er)),'bias':math.fsum(er)/len(er)}
def pct(a,p):
    a=sorted(a); q=(len(a)-1)*p; i=int(q)
    return a[i]+(q-i)*(a[min(i+1,len(a)-1)]-a[i])
def bootstrap(records,d):
    contrasts=[(m,b) for m in ('equal','adaptive28') for b in ('seasonal','expanding')]
    folds={}
    for r in records:
        folds.setdefault(r['fold'],[]).append(r)
    blocks={}
    for k,rs in folds.items():
        # block boundaries coincide with two-month fold calendar starts (not first available label)
        start=datetime(2012,2*k-1,1)
        group={}
        for r in rs:
            b=(datetime.fromisoformat(r['timestamp'])-start).days//d
            group.setdefault(b,[]).append(r)
        blocks[k]=[(len(q),[math.fsum(abs(r[m]-r['actual'])-abs(r[b]-r['actual']) for r in q) for m,b in contrasts]) for q in group.values()]
    rng=random.Random(55)
    sims=[[] for c in contrasts]
    for _ in range(2000):
        chosen=[rng.choice(bl) for bl in blocks.values() for __ in bl]
        n=sum(x[0] for x in chosen)
        for j in range(len(contrasts)): sims[j].append(math.fsum(x[1][j] for x in chosen)/n)
    return {'blocks_per_fold':{k:len(v) for k,v in blocks.items()},'ci':{m+' minus '+b:[pct(z,.025),pct(z,.975)] for (m,b),z in zip(contrasts,sims)}}
def summarize(records,w,rows,path):
    data=Path(path).read_bytes()
    summary={'source_sha256':hashlib.sha256(data).hexdigest(),'git_blob':BLOB,'python':sys.version.split()[0],
        'protocol_sha256':hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),
        'n_input':len(rows),'n_warmup':len(rows)-len(records),'n_scored':len(records),
        'methods':{m:metrics(records,m) for m in METHODS},'folds':{str(k):{m:metrics([r for r in records if r['fold']==k],m) for m in METHODS} for k in range(2,7)},
        'bootstrap':{str(d):bootstrap(records,d) for d in (7,14)}}
    summary['weights']={}
    for d in WINDOWS:
        k=f'weight{d}'; n=f'n{d}'
        summary['weights'][str(d)]={'distribution':{str(w):sum(r[k]==w for r in records) for w in W},'switches':sum(a[k]!=b[k] for a,b in zip(records,records[1:])), 'fallback':sum(r[n]==0 for r in records),'min_prior_count':min(r[n] for r in records)}
    summary['paired_absolute_errors']={}
    for m in METHODS[2:]:
        for b in METHODS[:2]:
            gaps=[abs(r[m]-r['actual'])-abs(r[b]-r['actual']) for r in records]
            summary['paired_absolute_errors'][m+' minus '+b]={'mae_difference':math.fsum(gaps)/len(gaps),'wins':sum(g<0 for g in gaps),'ties':sum(g==0 for g in gaps),'losses':sum(g>0 for g in gaps)}
    return summary
def main():
    path,outdir=sys.argv[1:]; outdir=Path(outdir);outdir.mkdir(parents=True,exist_ok=True)
    rows=load(path); weights=adaptive(rows); rec=predictions(rows,weights); assert len(rec)==7226
    with (outdir/'predictions.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rec[0],lineterminator='\n');writer.writeheader();writer.writerows(rec)
    (outdir/'metrics.json').write_text(json.dumps(summarize(rec,weights,rows,path),indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
