import unittest
from fractions import Fraction as F
from datetime import datetime,timedelta
from study import summarize,rank,eligible

class Controls(unittest.TestCase):
    def test_unequal_day_weight(self):
        s=summarize([[F(8)],[F(0),F(0),F(0)]],False);self.assertEqual(s[:5],[2,4,F(2),F(4),F(-2)])
    def test_signed_cancellation(self):
        s=summarize([[F(5),F(-5)]],False);self.assertEqual(s[5],0);self.assertEqual(s[7:9],[F(1),F(1)]);self.assertEqual(s[-1],1)
    def test_zero_denominator(self):
        s=summarize([[F(0),F(0)]],False);self.assertEqual(s[7:9],[None,None])
    def test_complete_total_only(self):
        s=summarize([[F(1)]*24],True);self.assertEqual(s[5:7],[F(1),F(24)])
        self.assertIsNone(summarize([[F(1)]*3],False)[6])
        with self.assertRaises(ValueError):summarize([[F(1)]*3],True)
    def test_exact_tied_ranks(self):self.assertEqual(rank([F(1),F(1),F(2)],F(1)),1);self.assertEqual(rank([F(1),F(1),F(2)],F(2)),3)
    def test_missing_lag(self):
        t=datetime(2012,11,1);raw={t:4,t-timedelta(hours=24):2};self.assertFalse(eligible(raw,t));raw[t-timedelta(hours=168)]=3;self.assertTrue(eligible(raw,t))

if __name__=='__main__':unittest.main()
