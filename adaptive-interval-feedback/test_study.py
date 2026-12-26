import unittest
from datetime import datetime,timedelta
from pathlib import Path
import study

class TestAdaptiveIntervals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=study.read_source(Path(__file__).resolve().parent.parent)

    def test_rank(self):
        self.assertEqual(study.get_rank(100,.1),91)
        self.assertEqual(study.get_rank(10,.01),10)
        with self.assertRaises(ValueError):study.get_rank(0,.1)

    def test_miss_and_hit_feedback(self):
        self.assertAlmostEqual(study.update(.1,.1,1),.091)
        self.assertAlmostEqual(study.update(.1,.1,0),.101)
        self.assertEqual(study.update(.01,.1,1),.01)
        self.assertEqual(study.update(.3,.1,0),.3)

    def test_delay_and_feedback(self):
        result=list(study.generate(self.rows[:1445],study.MODELS[0],.1,24,"adaptive_global"))
        t0=datetime.fromisoformat(result[0][5])
        for r in result:
            if datetime.fromisoformat(r[5])-t0<timedelta(hours=24):
                self.assertEqual(r[12],.1)
                self.assertEqual(r[-1],0)
        self.assertTrue(any(r[-1]>0 for r in result))

    def test_future_label_invariance(self):
        cutoff=1500;rows=list(self.rows[:1525]);alter=list(rows)
        target=alter[cutoff];alter[cutoff]=(*target[:4],target[4]+100000,*target[5:])
        for delay in (1,24):
            for policy in study.POLICIES:
                before=list(study.generate(rows,study.MODELS[0],.1,delay,policy))
                after=list(study.generate(alter,study.MODELS[0],.1,delay,policy))
                # Issued interval is invariant at the perturbed timestamp and every earlier origin;
                # actual, hit and score may differ at the perturbed timestamp only.
                idx=cutoff-1420
                self.assertEqual(before[:idx],after[:idx])
                self.assertEqual(before[idx][10:16],after[idx][10:16])
                for orig,new in zip(before[idx+1:],after[idx+1:]):
                    if datetime.fromisoformat(orig[5])-target[0] < timedelta(hours=delay):
                        self.assertEqual(orig,new)

    def test_static_reproduces_published_primary(self):
        rows=list(study.generate(self.rows,study.MODELS[0],.1,1,"fixed"))
        self.assertEqual(len(rows),7226)
        self.assertAlmostEqual(sum(r[16] for r in rows)/len(rows)*100,89.75,places=2)
        self.assertAlmostEqual(sum(r[18] for r in rows)/len(rows),375.87,places=2)

if __name__=="__main__":unittest.main()
