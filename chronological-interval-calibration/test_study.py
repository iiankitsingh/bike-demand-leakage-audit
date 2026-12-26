import unittest
from datetime import datetime,timedelta
import study
class Test(unittest.TestCase):
 def test_finite_higher(self):
  self.assertEqual(study.quant(list(range(19)),90),(18,17));self.assertEqual(study.quant(list(range(19)),95),(19,18))
  with self.assertRaises(ValueError):study.quant([1,2],95)
 def test_no_negative(self):self.assertEqual(study.interval(3,5,0,90),(0,8,1,0,0,8,8))
 def test_inclusive_and_miss(self):
  self.assertEqual(study.interval(10,2,8,90),(8,12,1,0,0,4,4));self.assertEqual(study.interval(10,2,13,95),(8,12,0,0,1,4,44))
 def test_history_duplicate_values(self):
  h=study.History();t=datetime(2012,3,1);h.add(t,2);h.add(t+timedelta(hours=1),2);h.add(t+timedelta(hours=2),1);h.clear_old(t+timedelta(hours=1));self.assertEqual(h.scores,[1,2]);self.assertEqual(len(h.times),2)
if __name__=='__main__':unittest.main()
