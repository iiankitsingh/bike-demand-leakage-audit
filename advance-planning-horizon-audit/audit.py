import unittest,sys,csv,json,math,random
from fractions import Fraction
from datetime import datetime,date,timedelta
from pathlib import Path
import study
SRC=Path(sys.argv.pop(1));OUT=Path(sys.argv.pop(1))
class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with SRC.open(newline="") as f:
            cls.raw={datetime.combine(date.fromisoformat(r["dteday"]),datetime.min.time()).replace(hour=int(r["hr"])):int(r["cnt"]) for r in csv.DictReader(f)}
        with (OUT/"predictions.csv").open(newline="") as f:cls.saved=list(csv.DictReader(f))
        cls.m=json.loads((OUT/"metrics.json").read_text())
    def test_complete_common_rows_and_independent_rational_oracle(self):
        raw=self.raw;cut=datetime(2011,12,25);train={}
        for t,c in raw.items():
            if t<cut:train.setdefault((t.weekday(),t.hour),[]).append(c)
        self.assertEqual(sum(map(len,train.values())),self.m["training_rows"])
        union={48,72,96,168,192,216,336,504};expected=[]
        for t in sorted(raw):
            if t.year==2012 and all(t-timedelta(hours=l) in raw for l in union):expected.append(t)
        self.assertEqual(list(map(lambda r:datetime.fromisoformat(r["timestamp"]),self.saved)),expected)
        for r,t in zip(self.saved,expected):
            self.assertEqual(int(r["actual"]),raw[t]);self.assertEqual(int(r["fold"]),(t.month+1)//2)
            for h in (24,48,168):
                issue=datetime.fromisoformat(r[f"issue_{h}"]);self.assertEqual(issue,t-timedelta(hours=h))
                lag_sets={24:(48,72,168,336),48:(72,96,168,336),168:(192,216,336,504)}
                tt=[t-timedelta(hours=l) for l in lag_sets[h]];self.assertTrue(all(x<issue for x in tt));self.assertLessEqual(cut,issue)
                a,b,c,d=list(map(raw.__getitem__,tt));w=train[(t.weekday(),t.hour)]
                vals=(Fraction(sum(w),len(w)),a,Fraction(a+b,2),c,Fraction(c+d,2),Fraction(a+b+c+d,4))
                for name,v in zip(("calendar","daily_nearest","daily_mean","weekly_nearest","weekly_mean","blend"),vals):
                    self.assertAlmostEqual(float(r[f"{name}_{h}"]),float(v),places=11)
    def test_metrics_all_groups(self):
        for k,obj in self.m["metrics"].items():
            for rs,expected in [(self.saved,obj)]+[([r for r in self.saved if int(r["fold"])==f],self.m["fold_metrics"][str(f)][k]) for f in range(1,7)]+[([r for r in self.saved if int(r["weekend"])==w],self.m["weekday_weekend"][str(w)][k]) for w in (0,1)]:
                errors=[float(r[k])-int(r["actual"]) for r in rs];self.assertEqual(expected["n"],len(errors))
                self.assertAlmostEqual(expected["mae"],sum(abs(x) for x in errors)/len(errors),places=9)
                self.assertAlmostEqual(expected["rmse"],math.sqrt(sum(x*x for x in errors)/len(errors)),places=9)
                self.assertAlmostEqual(expected["bias"],sum(errors)/len(errors),places=9)
    def test_prefix_invariance_and_boundary(self):
        raw=self.raw;cal=study.calendar_fit(raw)
        for r in [self.saved[0],self.saved[len(self.saved)//2],self.saved[-1]]:
            t=datetime.fromisoformat(r["timestamp"])
            for h in (24,48,168):
                issue=t-timedelta(hours=h);changed={k:v+100000 if k>=issue else v for k,v in raw.items()}
                self.assertEqual(study.predict(raw,cal,t,h),study.predict(changed,study.calendar_fit(changed),t,h))
                self.assertEqual(study.predict(raw,cal,t,h),study.predict({k:v for k,v in raw.items() if k<issue},cal,t,h))
                lag=t-timedelta(hours=study.LAGS[h][0])
                altered=dict(raw);altered[lag]+=100
                self.assertEqual(study.predict(altered,cal,t,h)[1]-study.predict(raw,cal,t,h)[1],100)
    def test_bootstrap_independent(self):
        for d in (7,14):
            blocks=[]
            for f in range(1,7):
                anchor=datetime(2012,f*2-1,1);bl={}
                for r in self.saved:
                    if int(r["fold"])!=f:continue
                    idx=(datetime.fromisoformat(r["timestamp"])-anchor).days//d;y=int(r["actual"])
                    bl.setdefault(idx,[]).append([abs(float(r[m+"_168"])-y)-abs(float(r[m+"_24"])-y) for m in study.CONTRASTS])
                blocks.append([(len(q),[sum(x[i] for x in q) for i in range(3)]) for q in bl.values()])
            sims=[[] for _ in range(3)];rng=random.Random(1973)
            for _ in range(2000):
                chosen=[f[rng.randrange(len(f))] for f in blocks for __ in f]
                n=sum(x[0] for x in chosen)
                for i in range(3):sims[i].append(sum(x[1][i] for x in chosen)/n)
            for m,z in zip(study.CONTRASTS,sims):
                z.sort()
                for pct,reported in zip((.025,.975),self.m["bootstrap"][str(d)]["ci"][m]):
                    x=(len(z)-1)*pct;lo=int(x);hi=math.ceil(x)
                    self.assertAlmostEqual(reported,z[lo]*(1-(x-lo))+z[hi]*(x-lo),places=10)
    def test_coverage(self):
        obs=sum(t.year==2012 for t in self.raw)
        self.assertEqual(obs,self.m["observed_hours"]);self.assertEqual(8784,self.m["expected_hours"]);self.assertEqual(len(self.saved),self.m["eligible_hours"])
if __name__=="__main__":unittest.main()
