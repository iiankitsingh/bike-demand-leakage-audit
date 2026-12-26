"""Independent, direct per-window oracle and prefix-invariance tests."""
import csv,json,math,hashlib,sys,unittest,random
from pathlib import Path
from datetime import datetime,timedelta
import study
INPUT=Path(sys.argv.pop(1)); OUT=Path(sys.argv.pop(1))
class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=study.load(INPUT)
        with (OUT/'predictions.csv').open(newline='') as f: cls.rec=list(csv.DictReader(f))
        cls.metrics=json.loads((OUT/'metrics.json').read_text())
    def test_oracle_every_decision(self):
        rows=self.rows
        idx=0
        # direct chronological per-window selection using absolute error with independent iteration
        for i,(t,fold,y,s,h) in enumerate(rows):
            if t<study.CUTOFF: continue
            q=self.rec[idx];idx+=1
            self.assertEqual(q['timestamp'],str(t));self.assertEqual(int(q['actual']),y)
            self.assertEqual(float(q['seasonal']),s);self.assertEqual(float(q['expanding']),h)
            self.assertEqual(float(q['equal']),(s+h)/2)
            for d in (7,28,56):
                start=t-timedelta(days=d)
                j=i
                while j and rows[j-1][0]>=start:j-=1
                mask=rows[j:i]
                candidates=(.5,.25,.75,0.,1.)
                # tie rule ordered by distance toward equal and then smaller
                chosen=min(candidates,key=lambda w:math.fsum(abs(a-w*a+w*b-y0) for _,_,y0,a,b in mask)) if mask else .5
                self.assertEqual(int(q[f'n{d}']),len(mask))
                self.assertEqual(float(q[f'weight{d}']),chosen,(i,d))
                self.assertAlmostEqual(float(q[f'adaptive{d}']),(1-chosen)*s+chosen*h,places=10)
        self.assertEqual(idx,7226)
    def test_metrics_recompute(self):
        for m in study.METHODS:
            for key,rs in [('pooled',self.rec)]+[(str(f),[r for r in self.rec if int(r['fold'])==f]) for f in range(2,7)]:
                errors=[float(r[m])-float(r['actual']) for r in rs]
                obj=self.metrics['methods'][m] if key=='pooled' else self.metrics['folds'][key][m]
                self.assertEqual(obj['n'],len(errors))
                self.assertAlmostEqual(obj['mae'],sum(abs(x) for x in errors)/len(errors),places=9)
                self.assertAlmostEqual(obj['rmse'],math.sqrt(sum(x*x for x in errors)/len(errors)),places=9)
                self.assertAlmostEqual(obj['bias'],sum(errors)/len(errors),places=9)
    def test_prefix_invariance_future_and_current(self):
        rows=self.rows[:2000]; cut=1700
        expected=study.adaptive(rows)
        changed=[(t,f,y+(100000 if i>=cut else 0),s,h) for i,(t,f,y,s,h) in enumerate(rows)]
        self.assertEqual(study.adaptive(changed)[:cut+1],expected[:cut+1])
        self.assertEqual(study.adaptive(rows[:cut+1]),expected[:cut+1])
        self.assertNotEqual(study.adaptive(changed)[cut+1:],expected[cut+1:])
    def test_time_cutoff_missing_and_tie(self):
        t=datetime(2012,3,1)
        rows=[(t-timedelta(days=7,seconds=1),1,20,0.,20.),(t-timedelta(days=7),1,10,10.,10.),(t,2,99,0.,20.)]
        w=study.adaptive(rows)
        self.assertEqual(w[0][7],(.5,0));self.assertEqual(w[2][7],(.5,1))
    def test_input_hash(self):
        self.assertEqual(hashlib.sha256(INPUT.read_bytes()).hexdigest(),self.metrics['source_sha256'])
    def test_bootstrap_independent_endpoints(self):
        contrasts=[(m,b) for m in ('equal','adaptive28') for b in ('seasonal','expanding')]
        for d in (7,14):
            per_fold=[]
            for fold in range(2,7):
                blockmap={}
                anchor=datetime(2012,2*fold-1,1)
                for r in self.rec:
                    if int(r['fold'])!=fold: continue
                    block=(datetime.fromisoformat(r['timestamp'])-anchor).days//d
                    y=float(r['actual'])
                    blockmap.setdefault(block,[]).append([abs(float(r[m])-y)-abs(float(r[b])-y) for m,b in contrasts])
                per_fold.append([(len(z),[sum(x[j] for x in z) for j in range(4)]) for z in blockmap.values()])
            sims=[[] for _ in contrasts]; rng=random.Random(55)
            for _ in range(2000):
                drawn=[]
                for fold in per_fold:
                    for b in fold: drawn.append(fold[rng.randrange(len(fold))])
                for j in range(4): sims[j].append(sum(x[1][j] for x in drawn)/sum(x[0] for x in drawn))
            for (m,b),z in zip(contrasts,sims):
                z.sort()
                for p,actual in zip((.025,.975),self.metrics['bootstrap'][str(d)]['ci'][m+' minus '+b]):
                    k=(len(z)-1)*p
                    expected=(1-(k-int(k)))*z[int(k)]+(k-int(k))*z[math.ceil(k)]
                    self.assertAlmostEqual(actual,expected,places=10)
    def test_bootstrap_bounds(self):
        for v in self.metrics['bootstrap'].values():
            for k,(lo,hi) in v['ci'].items():
                self.assertLessEqual(lo,hi);self.assertTrue(math.isfinite(lo) and math.isfinite(hi))
if __name__=='__main__':unittest.main()
