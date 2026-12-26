import os
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from study import make_features, common, fit, FEATURES, FORBIDDEN, score, block_sums, read_data, EDGES
from audit import verify

DATA=Path(os.environ.get("BIKE_DATA",Path(__file__).resolve().parents[1]/"data/hour.csv"))
RESULTS=Path(os.environ.get("BIKE_RESULTS",Path(__file__).resolve().parent/"results"))

class StudyChecks(unittest.TestCase):
    def test_forbidden_features(self):
        for features in FEATURES.values():self.assertFalse(set(features)&FORBIDDEN)
        self.assertEqual(FEATURES["calendar_lags"][-2:],["lag24","lag168"])

    def test_timestamp_gap_not_row_offset(self):
        index=pd.date_range("2012-01-01",periods=200,freq="h").delete(20)
        raw=pd.DataFrame(dict(cnt=np.arange(len(index)),holiday=0,workingday=1),index=index)
        f=make_features(raw)
        self.assertTrue(np.isnan(f.loc["2012-01-02 20:00","lag24"]))
        self.assertTrue(np.isnan(f.loc["2012-01-08 20:00","lag168"]))
        self.assertNotIn(pd.Timestamp("2012-01-08 20:00"),common(f).index)

    def test_prefix_invariance(self):
        raw=read_data(DATA);cutoff=pd.Timestamp("2012-05-01 11:00")
        perturbed=raw.copy();perturbed.loc[perturbed.index>=cutoff,"cnt"]+=999999
        original=make_features(raw);changed=make_features(perturbed)
        pd.testing.assert_frame_equal(original.loc[original.index<cutoff],changed.loc[changed.index<cutoff])
        cols=FEATURES["calendar_lags"]
        pd.testing.assert_series_equal(original.loc[cutoff,cols],changed.loc[cutoff,cols])

    def test_fit_rejects_inclusive_or_future_target(self):
        f=common(make_features(read_data(DATA)))
        row=f.loc[f.index>=EDGES[0]].iloc[:1]
        with self.assertRaisesRegex(ValueError,"strictly before"):fit(row,EDGES[0])

    def test_point_metrics(self):
        result=score([0,2],[2,1])
        self.assertAlmostEqual(result["mae"],1.5)
        self.assertAlmostEqual(result["rmse"],np.sqrt(2.5))
        self.assertAlmostEqual(result["mean_error"],0.5)
        with self.assertRaises(ValueError):score([0],[np.nan])

    def test_calendar_blocks_include_partial_and_gaps(self):
        frame=pd.DataFrame(dict(timestamp=pd.to_datetime(["2012-01-01","2012-01-08","2012-01-16"]),actual=[1,2,3],a=[2,0,3],b=[1,3,5]))
        s=block_sums(frame,pd.Timestamp("2012-01-01"),pd.Timestamp("2012-01-17"),7,"a","b")
        np.testing.assert_equal(s,[[1,1,0,1,0],[1,2,1,4,1],[1,0,2,0,4]])

    def test_independent_all_row_audit(self):
        r=verify(DATA,RESULTS)
        self.assertEqual(r["raw_records"],17379)
        self.assertEqual(r["verdict"],"all independent audit assertions passed")


if __name__=="__main__":unittest.main()
