"""Direct reference: slice eligible history by timestamp, sort each signed pool."""
import csv,gzip,sys,math,statistics as st
from datetime import datetime,timedelta
from pathlib import Path
from collections import defaultdict
from bisect import bisect_left,bisect_right
from fractions import Fraction
def eq(a,b):assert math.isclose(float(a),float(b),abs_tol=1e-10,rel_tol=1e-12),(a,b)
def audit(source,out):
    with source.open(newline="") as f:rows=list(csv.DictReader(f))
    ts=[datetime.fromisoformat(r["timestamp"]) for r in rows]
    cutoff=datetime(2012,3,1);delay=timedelta(hours=1);window=timedelta(days=28)
    model_names=("naive_mean_24_168","calendar_lags_expanding");policies=("raw_point","fixed_global","rolling_global","rolling_hour")
    residuals={m:[int(r["actual"])-float(r[m]) for r in rows] for m in model_names}
    starts=bisect_left(ts,cutoff);fixed_end=bisect_right(ts,cutoff-delay)
    assert starts==fixed_end==1420 and len(rows)==8646
    seen=set();groups=defaultdict(list);cache={}
    with gzip.open(out/"predictions.csv.gz","rt",newline="") as f:
        for r in csv.DictReader(f):
            t=datetime.fromisoformat(r["timestamp"]);i=bisect_left(ts,t);assert i>=starts and ts[i]==t
            model,policy,q=r["model"],r["policy"],Fraction(r["quantile"])
            key=(i,model,policy,q);assert key not in seen;seen.add(key)
            assert model in model_names and policy in policies and q in (Fraction(1,2),Fraction(3,4),Fraction(9,10))
            ckey=(i,model,policy)
            if ckey not in cache:
                lower=bisect_left(ts,t-window);upper=bisect_right(ts,t-delay)
                fallback=False
                if policy=="raw_point":idx=[]
                elif policy=="fixed_global":idx=list(range(fixed_end))
                elif policy=="rolling_global":idx=list(range(lower,upper))
                else:
                    idx=[j for j in range(lower,upper) if ts[j].hour//4==t.hour//4]
                    if len(idx)<30:idx=list(range(lower,upper));fallback=True
                vals=sorted(residuals[model][j] for j in idx)
                cache[ckey]=(idx,vals,fallback)
            idx,vals,fallback=cache[ckey]
            assert int(r["calibration_n"])==len(idx) and int(r["fallback"])==int(fallback)
            assert r["first_calibration"]==(rows[idx[0]]["timestamp"] if idx else "")
            assert r["last_calibration"]==(rows[idx[-1]]["timestamp"] if idx else "")
            rank=(q.numerator*len(vals)+q.denominator-1)//q.denominator
            offset=vals[rank-1] if vals else 0.;point=float(rows[i][model]);pred=max(0.,point+offset);actual=int(rows[i]["actual"])
            assert int(r["actual"])==actual and r["fold"]==rows[i]["fold"]
            eq(r["point"],point);eq(r["offset"],offset);eq(r["prediction"],pred)
            low=max(0.,actual-pred);high=max(0.,pred-actual);hit=int(actual<=pred);loss=float(q)*low+float(1-q)*high
            assert int(r["covered"])==hit;eq(r["shortfall"],low);eq(r["excess"],high);eq(r["pinball"],loss)
            for fold in ("all",r["fold"]):groups[fold,model,policy,str(float(q))].append((hit,low,high,loss,int(fallback)))
            # Each consecutive group has only one active i; release old cached histories.
            if len(cache)>8:cache={k:v for k,v in cache.items() if k[0]==i}
    assert len(seen)==(len(rows)-starts)*2*4*3==173424
    with (out/"summary.csv").open(newline="") as f:summaries=list(csv.DictReader(f))
    assert len(summaries)==len(groups)==144
    for r in summaries:
        g=groups[r["fold"],r["model"],r["policy"],r["quantile"]]
        assert int(r["n"])==len(g)
        for i,k in enumerate(("empirical_coverage","mean_shortfall","mean_excess","mean_pinball")):eq(r[k],st.mean(x[i] for x in g))
        assert int(r["fallback_count"])==sum(x[4] for x in g)
    print("Independent direct-history audit matched all 173,424 predictions, source cutoffs, losses, and 144 summaries.")
if __name__=="__main__":audit(Path(sys.argv[1]),Path(sys.argv[2]))
