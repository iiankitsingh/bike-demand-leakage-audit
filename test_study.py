import unittest
import json
from pathlib import Path
import numpy as np
import pandas as pd
import study

class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=study.read_data()
        cls.frame=study.feature_frame(cls.raw)

    def test_data_identity(self):
        self.assertEqual(len(self.raw),17379)
        self.assertTrue((self.raw.casual+self.raw.registered==self.raw.cnt).all())
        self.assertTrue(self.raw.index.is_unique)

    def test_no_forbidden_features(self):
        for columns in study.MODELS.values():
            self.assertFalse(set(columns)&study.FORBIDDEN)
        self.assertFalse(set(study.MODELS["calendar_hgb"])&set(study.WEATHER))
        self.assertFalse(set(study.MODELS["calendar_lags_hgb"])&set(study.WEATHER))

    def test_strict_timestamps_and_split(self):
        s=study.slices(self.frame)
        self.assertLess(s["train"].index.max(),s["validation"].index.min())
        self.assertLess(s["validation"].index.max(),s["test"].index.min())
        self.assertEqual(sum(len(v) for v in s.values()),len(self.raw))
        for part in s.values():
            self.assertFalse(study.common(part)[study.LAGS].isna().any().any())

    def test_lags_use_exact_wall_clock_not_row_offset(self):
        for hours in (24,168):
            delta=pd.Timedelta(hours=hours)
            lag=self.frame[f"lag{hours}"]
            valid=self.raw.index-delta
            exists=valid.isin(self.raw.index)
            self.assertTrue(lag[~exists].isna().all())
            np.testing.assert_array_equal(lag[exists].to_numpy(),self.raw.cnt.reindex(valid[exists]).to_numpy())
            self.assertGreater(int((~exists).sum()),hours)

    def test_future_counts_do_not_change_earlier_features(self):
        cut=pd.Timestamp("2012-11-01")
        changed=self.raw.copy()
        changed.loc[changed.index>=cut,"cnt"]+=10000
        early=self.frame.index<cut
        pd.testing.assert_frame_equal(self.frame.loc[early,study.LAGS],study.feature_frame(changed).loc[early,study.LAGS])

    def test_metric_oracle(self):
        m=study.metrics([0,2],[1,4])
        self.assertEqual(m["mae"],1.5)
        self.assertAlmostEqual(m["rmse"],(2.5)**0.5)
        self.assertEqual(m["mean_error"],1.5)
        with self.assertRaises(ValueError):
            study.metrics([1],[1,2])

    def test_result_artifacts_match_metrics_and_baselines(self):
        result=json.loads(Path("results/metrics.json").read_text())
        splits=study.slices(self.frame)
        for period,file,key in [("validation","validation_predictions.csv","validation"),("test","holdout_predictions.csv","holdout")]:
            selected=study.common(splits[period])
            data=pd.read_csv(Path("results")/file,parse_dates=["timestamp"])
            np.testing.assert_array_equal(data.timestamp.to_numpy(),selected.index.to_numpy())
            np.testing.assert_array_equal(data.actual.to_numpy(),selected.cnt.to_numpy())
            np.testing.assert_array_equal(data.naive_24h.to_numpy(),selected.lag24.to_numpy())
            np.testing.assert_array_equal(data.naive_168h.to_numpy(),selected.lag168.to_numpy())
            np.testing.assert_array_equal(data.naive_mean_24_168.to_numpy(),selected[study.LAGS].mean(axis=1).to_numpy())
            for name in study.METHODS:
                calculated=study.metrics(data.actual,data[name])
                for metric,expected in result[key]["metrics"][name].items():
                    self.assertAlmostEqual(calculated[metric],expected,places=8)
        self.assertNotIn("observed_weather_oracle",result["eligible_rolling_methods"])
        self.assertNotIn("leaky_components_linear",result["eligible_rolling_methods"])

    def test_holdout_predictions_reproducible(self):
        parts={k:study.common(v) for k,v in study.slices(self.frame).items()}
        train=pd.concat([parts["train"],parts["validation"]])
        first,_=study.predict(train,parts["test"])
        second,_=study.predict(train,parts["test"])
        for name in study.METHODS:
            self.assertEqual(len(first[name]),len(parts["test"]))
            np.testing.assert_array_equal(first[name],second[name])
        self.assertEqual(study.metrics(parts["test"].cnt,first["leaky_components_linear"])["n"],len(parts["test"]))
        self.assertLess(study.metrics(parts["test"].cnt,first["leaky_components_linear"])["mae"],1e-8)
        self.assertGreater(study.metrics(parts["test"].cnt,first["calendar_lags_hgb"])["mae"],0)
        with self.assertRaises(ValueError):
            study.predict(parts["test"],parts["test"])

if __name__=="__main__":
    unittest.main()
