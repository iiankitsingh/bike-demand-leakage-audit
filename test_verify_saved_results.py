import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import verify_saved_results as verifier

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/"data/hour.csv"


class SavedReportTests(unittest.TestCase):
    def test_actual_original_artifacts(self):
        self.assertEqual(verifier.verify(SOURCE,ROOT/"results"),{
            "source_rows":17379,"absent_wall_clock_hours":165,
            "validation_common_rows":1404,"holdout_common_rows":1417,
            "holdout_month_rows":{"2012-11":679,"2012-12":738},
            "seasonal_baseline_values":8463,"metric_fields":112})

    def test_previously_unchecked_coverage_and_month_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"results";shutil.copytree(ROOT/"results",out)
            path=out/"metrics.json"
            original=json.loads(path.read_text())
            for change,message in (
                (lambda r:r["holdout_months"].pop("2012-12"),"holdout month coverage"),
                (lambda r:r["split"]["coverage"].pop("test"),"coverage metadata"),
                (lambda r:r["audit"].update(missing_timestamps=[]),"missing-hour list"),
                (lambda r:r["holdout_months"]["2012-12"]["calendar_hgb"].update(mae=999),"metric differs"),
                (lambda r:r["holdout_months"]["2012-11"]["calendar_hgb"].update(n=999),"wrong denominator"),
                (lambda r:r["eligible_rolling_methods"].append("leaky_components_linear"),"method labels"),
            ):
                r=json.loads(json.dumps(original));change(r);path.write_text(json.dumps(r))
                with self.subTest(message=message),self.assertRaisesRegex(ValueError,message):
                    verifier.verify(SOURCE,out)

    def test_exact_common_row_and_baseline_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"results";shutil.copytree(ROOT/"results",out)
            path=out/"holdout_predictions.csv";original=path.read_bytes()
            for change,message in (
                (lambda rows:rows[:-1],"common timestamps"),
                (lambda rows:rows[:-1]+rows[:1],"common timestamps"),
                (lambda rows:rows[:1]+rows[2:3]+rows[1:2]+rows[3:],"common timestamps"),
                (lambda rows:[{**rows[0],"naive_24h":"999999"}]+rows[1:],"seasonal baseline"),
            ):
                path.write_bytes(original)
                with path.open(newline="") as f:
                    reader=csv.DictReader(f);fields=reader.fieldnames;rows=list(reader)
                with path.open("w",newline="") as f:
                    writer=csv.DictWriter(f,fields);writer.writeheader();writer.writerows(change(rows))
                with self.subTest(message=message),self.assertRaisesRegex(ValueError,message):
                    verifier.verify(SOURCE,out)

    def test_source_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"hour.csv";path.write_bytes(SOURCE.read_bytes()+b"\n")
            with self.assertRaisesRegex(ValueError,"CSV hash differs"):
                verifier.verify(path,ROOT/"results")

    def test_actual_cli_offline_and_no_changes(self):
        original={p:p.read_bytes() for p in (ROOT/"results").iterdir() if p.is_file()}
        with tempfile.TemporaryDirectory() as tmp:
            args=[sys.executable,str(ROOT/"verify_saved_results.py")]
            one=subprocess.run(args,cwd=tmp,capture_output=True)
            two=subprocess.run(args,cwd=tmp,capture_output=True)
            self.assertEqual((one.returncode,one.stdout,one.stderr),(two.returncode,two.stdout,two.stderr))
            self.assertEqual(one.returncode,0,one.stderr)
            self.assertIn(b"no model fitting",one.stdout)
        self.assertEqual(original,{p:p.read_bytes() for p in original})


if __name__=="__main__":
    unittest.main()
