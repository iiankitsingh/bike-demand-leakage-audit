import unittest, math
from fractions import Fraction as F
import numpy as np
from study import rank,quantile,paths,evaluate,widths
class Tests(unittest.TestCase):
    def test_rank_edge(self):
        self.assertEqual(rank(238,F(1,240)),239)
        self.assertTrue(math.isinf(quantile(np.arange(238),F(1,240))))
        self.assertEqual(quantile(np.arange(239),F(1,240)),238)
    def test_rank_inclusion(self):
        self.assertEqual(quantile([1,2,2,9],F(2,5)),2)
    def test_complete_causal(self):
        x=np.arange(9*24,dtype=float).reshape(9,24)
        d,y,c=paths(x); self.assertEqual(list(d),[7,8])
        np.testing.assert_equal(c[0],(x[6]+x[0])/2)
        x[7]+=1000; _,_,after=paths(x)
        np.testing.assert_equal(c[0],after[0])
        self.assertFalse(np.array_equal(c[1],after[1]))
    def test_missing(self):
        x=np.ones((15,24)); x[7,10]=np.nan
        d,_,_=paths(x); self.assertEqual(list(d),list(range(9,14)))
    def test_coverage_boundary_clip(self):
        y=np.array([[0,2,5]]); c=np.array([[1,1,1]])
        p,h,w,s=evaluate(y,c,np.array([1.,1.,4.]),F(1,10))
        self.assertEqual((p,h,w,s),(1,3,9.,9.))
    def test_unbounded(self):
        y=np.array([[0,3]]); c=np.array([[1,1]])
        p,h,w,s=evaluate(y,c,np.array([math.inf,math.inf]),F(1,10))
        self.assertEqual((p,h),(1,2)); self.assertTrue(math.isinf(w) and math.isinf(s))
    def test_widths(self):
        x=np.array([[1,2]*12,[3,4]*12,[5,6]*12],dtype=float)
        w=widths(x,np.array([1,2]*12),F(1,4))
        np.testing.assert_equal(w['path_max'],[6]*24)
        np.testing.assert_equal(w['scaled_path_max'],[5,10]*12)
        self.assertTrue(np.isinf(w['bonferroni']).all())
if __name__=='__main__': unittest.main()
