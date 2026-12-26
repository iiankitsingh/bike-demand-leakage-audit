from __future__ import annotations
import argparse,bisect,csv,hashlib,json,math,pathlib,random
from collections import defaultdict,deque
from datetime import datetime,timedelta
from fractions import Fraction
PRED_SHA='05f45c18c71974c5f8b921e66766043e900e127002c3c5565070456813ec2e75'; DATA_SHA='e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f'; BASE='3043ffdb432647883bc4044dd777067ffd0489e5'
MODEL={'seasonal':'naive_mean_24_168','hgb':'calendar_lags_expanding'}; POLICIES=('fixed','expanding','rolling','rolling_hour'); START=datetime(2012,3,1); ORIGIN=datetime(2012,1,1); SEED=2026122731
CONTRASTS=(('rolling_hour','fixed'),('rolling','fixed'),('rolling_hour','rolling'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def iso(t):return t.isoformat(sep=' ')
def rows(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def csvout(p,rr):
    with p.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rr[0]),lineterminator='\n');w.writeheader();w.writerows(rr)
def dump(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n')
def quant(scores,level):
    n=len(scores);k=((n+1)*level+99)//100
    if not 1<=k<=n:raise ValueError('insufficient calibration data')
    return k,scores[k-1]
def interval(pred,q,y,level):
    lo=max(0.,pred-q);hi=max(0.,pred+q);below=int(y<lo);above=int(y>hi);width=hi-lo;score=width+(200//(100-level))*(max(0.,lo-y)+max(0.,y-hi))
    return lo,hi,1-below-above,below,above,width,score
def load(source):
    pred=source/'rolling-origin-extension/results/predictions.csv';data=source/'data/hour.csv';assert sha(pred)==PRED_SHA and sha(data)==DATA_SHA
    p=rows(pred);d={datetime.fromisoformat(r['dteday'])+timedelta(hours=int(r['hr'])):r for r in rows(data)};res=[]
    for x in p:
        t=datetime.fromisoformat(x['timestamp']);a=float(x['actual']);assert a==int(d[t]['cnt']);assert int(x['fold'])==(t.month-1)//2+1
        assert float(x['naive_mean_24_168'])==(int(d[t-timedelta(hours=24)]['cnt'])+int(d[t-timedelta(hours=168)]['cnt']))/2
        res.append({'t':t,'fold':int(x['fold']),'y':a,**{m:float(x[k]) for m,k in MODEL.items()},'workingday':int(d[t]['workingday'])})
    assert len(res)==8646 and sum(r['fold']==1 for r in res)==1420 and all(a['t']<b['t'] for a,b in zip(res,res[1:]));return res
class History:
    def __init__(self):self.scores=[];self.times=deque()
    def add(self,t,e):bisect.insort(self.scores,e);self.times.append((t,e))
    def clear_old(self,limit):
        while self.times and self.times[0][0]<limit:
            _,e=self.times.popleft();i=bisect.bisect_left(self.scores,e);assert self.scores[i]==e;self.scores.pop(i)
    def record(self,level):
        k,q=quant(self.scores,level);return len(self.scores),k,q,self.times[0][0],self.times[-1][0]
def generate(source,out):
    data=load(source);records=[]
    for model,levels,delay in [('seasonal',(90,95),1),('hgb',(90,95),1),('hgb',(90,),24)]:
        cutoff=START-timedelta(hours=delay);fixed=History();exp=History();rolling=History();groups=[History() for _ in range(6)];idx=0
        for r in data:
            if r['t']<=cutoff:fixed.add(r['t'],abs(r[model]-r['y']))
        assert fixed.times and fixed.times[-1][0]<START
        for r in data:
            t=r['t']
            if t<START:continue
            ready=t-timedelta(hours=delay);limit=t-timedelta(days=28)
            while idx<len(data) and data[idx]['t']<=ready:
                a=data[idx];tt=a['t'];err=abs(a[model]-a['y']);exp.add(tt,err);rolling.add(tt,err);groups[tt.hour//4].add(tt,err);idx+=1
            rolling.clear_old(limit)
            for group in groups:group.clear_old(limit)
            group=groups[t.hour//4];sel=group if len(group.scores)>=30 else rolling
            for policy,history in [('fixed',fixed),('expanding',exp),('rolling',rolling),('rolling_hour',sel)]:
                for level in levels:
                    n,k,q,first,last=history.record(level);assert last<=ready<t
                    if policy.startswith('rolling'):assert first>=limit
                    lo,hi,hit,below,above,width,score=interval(r[model],q,r['y'],level)
                    records.append({'timestamp':iso(t),'fold':r['fold'],'hour_bin':t.hour//4,'workingday':r['workingday'],'model':model,'delay':delay,'level':level,'policy':policy,'cal_n':n,'cal_k':k,'cal_first':iso(first),'cal_last':iso(last),'fallback':int(policy=='rolling_hour' and sel is rolling),'forecast':r[model],'actual':r['y'],'q':q,'lo':lo,'hi':hi,'hit':hit,'below':below,'above':above,'width':width,'score':score})
    assert len(records)==7226*20;csvout(out/'intervals.csv',records)
    dump(out/'source_identity.json',{'commit':BASE,'pred_sha':PRED_SHA,'data_sha':DATA_SHA,'warmup_rows':1420,'evaluation_rows':7226,'methods':list(MODEL),'levels':[90,95],'delay_sensitivity_hours':24,'records':len(records)})
def typed(r):
    for k in ('fold','hour_bin','workingday','delay','level','cal_n','cal_k','fallback','hit','below','above'):r[k]=int(r[k])
    for k in ('forecast','actual','q','lo','hi','width','score'):r[k]=float(r[k])
    return r
def summarize(out):
    rr=[typed(r) for r in rows(out/'intervals.csv')];groups=defaultdict(list)
    for r in rr:
        k=(r['model'],r['delay'],r['level'],r['policy']);groups[(*k,'all','all')].append(r);groups[(*k,'fold',r['fold'])].append(r);groups[(*k,'hourbin',r['hour_bin'])].append(r);groups[(*k,'workingday',r['workingday'])].append(r)
    summary=[]
    for key,values in sorted(groups.items(),key=lambda z:tuple(map(str,z[0]))):
        n=len(values);m,d,l,p,kind,stratum=key;summary.append({'model':m,'delay':d,'level':l,'policy':p,'stratum_type':kind,'stratum':stratum,'n':n,'hits':sum(r['hit'] for r in values),'below':sum(r['below'] for r in values),'above':sum(r['above'] for r in values),'coverage':sum(r['hit'] for r in values)/n,'mean_width':math.fsum(r['width'] for r in values)/n,'mean_score':math.fsum(r['score'] for r in values)/n,'fallback_n':sum(r['fallback'] for r in values)})
    csvout(out/'summary.csv',summary)
    per={}
    for r in rr:
        if (r['model'],r['delay'],r['level'])==('hgb',1,90):per.setdefault(r['timestamp'],{})[r['policy']]=r
    assert len(per)==7226 and all(len(v)==4 for v in per.values());result=[]
    for x,y in CONTRASTS:
        paired=[]
        for t,r in sorted(per.items()):
            a,b=r[x],r[y];paired.append((datetime.fromisoformat(t),a['fold'],*(a[k]-b[k] for k in ('score','width','hit'))))
        point=[math.fsum(row[j] for row in paired)/len(paired) for j in (2,3,4)]
        for days in (7,14):
            block=defaultdict(list)
            for t,fold,s,w,h in paired:
                start=datetime(2012,2*fold-1,1);idx=(t-start).days//days;block[(fold,idx)].append((s,w,h))
            byfold=defaultdict(list)
            for (fold,idx),values in sorted(block.items()):byfold[fold].append((len(values),*(math.fsum(r[j] for r in values) for j in range(3))))
            rng=random.Random(SEED+days);draws=[[],[],[]]
            for _ in range(4000):
                picked=[v[rng.randrange(len(v))] for f,v in sorted(byfold.items()) for _ in range(len(v))];n=sum(p[0] for p in picked)
                for j in range(3):draws[j].append(math.fsum(p[j+1] for p in picked)/n)
            for j,metric in enumerate(('score','width','coverage')):
                s=sorted(draws[j]);q=lambda p: s[math.floor(p*(len(s)-1))]+(s[math.ceil(p*(len(s)-1))]-s[math.floor(p*(len(s)-1))])*(p*(len(s)-1)-math.floor(p*(len(s)-1)))
                result.append({'left':x,'right':y,'days':days,'metric':metric,'point':point[j],'low':q(.025),'high':q(.975),'draws':4000,'blocks':sum(map(len,byfold.values()))})
    csvout(out/'bootstrap.csv',result)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('generate','summarize'));p.add_argument('--source',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    if a.stage=='generate':generate(a.source,a.out)
    else:summarize(a.out)
