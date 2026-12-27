import copy
import json
import unittest
from datetime import date,timedelta
from pathlib import Path
import study
from audit import audit


class Tests(unittest.TestCase):
    def test_saved_report(self):
        r=json.loads(Path("results.json").read_text())
        self.assertEqual(audit(r)["forecast_days"],1048)
        self.assertEqual(audit(r)["hourly_predictions"],25152)

    def test_corruption(self):
        r=json.loads(Path("results.json").read_text())
        r["rows"][0]["prediction_twice"]+=1
        with self.assertRaises(ValueError):
            audit(r)

    def test_missing_source_rejected(self):
        days=study.load()
        rows,_=study.evaluate(days)
        target=date.fromisoformat(rows[0]["date"])
        days.pop(target-timedelta(days=21))
        updated,excluded=study.evaluate(days)
        self.assertFalse(any(r["date"]==target.isoformat() for r in updated))
        self.assertIn(21,next(r["missing_lags"] for r in excluded if r["date"]==target.isoformat()))

    def test_prefix_invariance(self):
        days=study.load()
        rows,_=study.evaluate(days)
        target=date.fromisoformat(rows[len(rows)//2]["date"])
        original=[r for r in rows if r["date"]==target.isoformat()]
        for lead in (24,168):
            cutoff=target-timedelta(days=lead//24)
            mutated={d:tuple(v+10000 for v in a) if d>=cutoff else a for d,a in days.items()}
            replay,_=study.evaluate(mutated)
            picked=[r for r in replay if r["date"]==target.isoformat() and r["lead_hours"]==lead]
            self.assertEqual([r["prediction_twice"] for r in picked],[r["prediction_twice"] for r in original if r["lead_hours"]==lead])

    def test_exact_cancellation(self):
        r={"signed_error_twice":0,"sum_hourly_abs_error_twice":12}
        observed=study.metrics([r])
        self.assertEqual(observed["daily_total_mae"]["fraction"],"0")
        self.assertEqual(observed["mean_cancellation_gap"]["fraction"],"6")
        self.assertEqual(observed["hourly_mae"]["fraction"],"1/4")

    def test_deterministic_replay(self):
        self.assertEqual(study.run(),json.loads(Path("results.json").read_text()))


if __name__=="__main__":
    unittest.main()
