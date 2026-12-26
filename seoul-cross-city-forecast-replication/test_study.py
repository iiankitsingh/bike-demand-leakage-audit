import unittest
from datetime import datetime,timedelta
from study import features,metrics,blend,FOLDS
class Test(unittest.TestCase):
    def test_timestamp_lags(self):
        t=datetime(2018,4,2,3)
        rows={t:(999,True,False),t-timedelta(hours=24):(10,False,True),t-timedelta(hours=168):(30,False,True)}
        f=features(rows,t)
        self.assertEqual(f[-2:],(10,30));self.assertEqual(f[4:6],(1,0))
        del rows[t-timedelta(hours=24)]
        self.assertIsNone(features(rows,t))
    def test_no_current_labels(self):
        t=datetime(2018,4,2,3);rows={t:(999,True,False),t-timedelta(hours=24):(10,False,True),t-timedelta(hours=168):(30,False,True)}
        before=features(rows,t);rows[t]=(100000,True,True);rows[t+timedelta(hours=1)]=(20,False,True)
        self.assertEqual(before,features(rows,t))
    def test_fold_order(self):
        for i,(s,e) in enumerate(FOLDS):
            self.assertLess(s,e)
            if i:self.assertEqual(s,FOLDS[i-1][1])
    def test_metrics(self):
        rows=[dict(actual=1,f=3),dict(actual=4,f=2)]
        self.assertEqual(metrics(rows,["f"])["f"],dict(mae=2,rmse=2,bias=0))
    def test_adapt_prefix(self):
        start=FOLDS[0][0]
        rows=[dict(timestamp=(start+timedelta(hours=i)).isoformat(),actual=20,seasonmean=0.,lag_exp=20.) for i in range(800)]
        a=blend([r.copy() for r in rows])
        new=[r.copy() for r in rows]
        for r in new[700:]:r["actual"]=0
        b=blend(new)
        self.assertEqual(a[0]["adapt_weight"],.5);self.assertEqual(a[168]["adapt_weight"],1.)
        self.assertEqual([r["adapt_weight"] for r in a[:701]],[r["adapt_weight"] for r in b[:701]])
