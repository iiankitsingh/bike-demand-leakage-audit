import unittest
from datetime import datetime,timedelta
from fractions import Fraction
from compare import quantile,scores,predict,CUTOFF,MODELS
class Controls(unittest.TestCase):
    def test_order_statistic(self):
        vals=[-3,-1,0,5];self.assertEqual(quantile(vals,.5),-1);self.assertEqual(quantile(vals,.75),0);self.assertEqual(quantile(vals,.9),5)
    def test_rank_matches_exact_rational(self):
        for n in range(1,1500):
            for q in (Fraction(1,2),Fraction(3,4),Fraction(9,10)):
                self.assertEqual(quantile(range(1,n+1),float(q)),(q.numerator*n+q.denominator-1)//q.denominator)
    def test_pinball(self):
        self.assertEqual(scores(20,10,.75),(0,10,0,7.5));self.assertEqual(scores(10,20,.75),(1,0,10,2.5))
    def test_tie(self):
        self.assertEqual(scores(10,10,.9),(1,0,0,0))
    def test_future_invariance(self):
        t=CUTOFF-timedelta(days=2);rows=[]
        for j in range(72):
            stamp=t+timedelta(hours=j);rows.append({"time":stamp,"timestamp":stamp.isoformat(),"fold":"2","actual":10+j%7,MODELS[0]:10})
        initial=list(predict(rows,MODELS[0]))
        perturbed=[dict(r,actual=r["actual"]+500) if r["time"]>=CUTOFF+timedelta(hours=5) else r for r in rows]
        revised=list(predict(perturbed,MODELS[0]))
        cutoff=(CUTOFF+timedelta(hours=5)).isoformat()
        self.assertEqual([x[:13] for x in initial if x[0]<=cutoff and x[0]!=cutoff],[x[:13] for x in revised if x[0]<=cutoff and x[0]!=cutoff])
        self.assertEqual([x[6:13] for x in initial if x[0]==cutoff],[x[6:13] for x in revised if x[0]==cutoff])
    def test_empty_pool(self):
        with self.assertRaises(ValueError):quantile([],.5)
if __name__=="__main__":unittest.main()
