"""Offline tests: real project CSV, synthetic chronology, quality and sync."""
import csv
import json
import math
import tempfile
import unittest
from pathlib import Path

from backend.services.forecast_service import (
    DATA_PATH, HORIZONS, INDICATORS, START, ForecastDataError, clipped,
    evaluate, fit_models, forecast, load_history, merge_synced, period_index,
    synced_value,
)

NOW = period_index("2026-12")


class ForecastTests(unittest.TestCase):
    def test_real_data_all_indicators_and_horizons(self):
        counts = [192, 192, 192, 121, 126, 69]
        for (indicator, expected) in zip(INDICATORS, counts):
            for h in HORIZONS:
                with self.subTest(indicator=indicator, horizon=h):
                    d = forecast(indicator, h, as_of=NOW, start="origin")
                    self.assertEqual(d["historical_valid"], expected)
                    self.assertEqual(len(d["forecast"]), h)
                    self.assertEqual(d["origin"], "2025-12")
                    self.assertEqual(d["forecast"][0]["period"], "2026-01")
                    self.assertEqual(d["max_lead_months"], h)
                    self.assertEqual(d["status"], "SUCCESS")
                    self.assertGreaterEqual(d["test_metrics"]["n"], 3)
                    json.dumps(d, allow_nan=False)
                    for row in d["forecast"]:
                        if row["prediction"] is None:
                            self.assertIsNone(row["lower"])
                            self.assertIsNone(row["upper"])
                        else:
                            self.assertTrue(math.isfinite(row["prediction"]))
                            lo, hi = INDICATORS[indicator][-2:]
                            if lo is not None:
                                self.assertGreaterEqual(row["prediction"], lo)
                            if hi is not None:
                                self.assertLessEqual(row["prediction"], hi)
                            if row["lower"] is not None:
                                self.assertLessEqual(row["lower"], row["prediction"])
                                self.assertLessEqual(row["prediction"], row["upper"])

    def test_no_tvdi_reference_months(self):
        d = forecast("tvdi", 12, as_of=NOW, start="origin")
        for row in d["forecast"]:
            if row["period"][-2:] in ("03", "10", "12"):
                self.assertIsNone(row["prediction"])
                self.assertEqual(row["status"], "INSUFFICIENT_SEASON_DATA")
        self.assertEqual(d["annual"][0]["valid_months"], 9)
        self.assertIsNone(d["annual"][0]["prediction"])

    def test_past_gap_and_insufficient_long_horizon(self):
        d = forecast("temperature", 6, as_of=NOW)
        self.assertEqual(d["gap_months"], 11)
        self.assertEqual(d["forecast"][0]["period"], "2026-12")
        self.assertEqual(d["forecast"][0]["lead_months"], 12)
        self.assertEqual(d["forecast"][-1]["period"], "2027-05")
        self.assertEqual(d["status"], "SUCCESS")
        d = forecast("temperature", 60, as_of=NOW)
        self.assertEqual(d["status"], "INSUFFICIENT_DATA")
        self.assertTrue(all(row["prediction"] is None for row in d["forecast"]))

    def test_sync_selection_quality_and_missing_months(self):
        rows = [
            {"period": "2025-12", "payload": {"climate": {"status": "SUCCESS", "temperature_c": 99}}},
            {"period": "2026-01", "payload": {"climate": {"status": "SUCCESS", "temperature_c": 20}}},
            {"period": "2026-03", "payload": {"climate": {"status": "INCOMPLETE", "temperature_c": 25}}},
            {"period": "2026-11", "payload": {"climate": {"status": "SUCCESS", "temperature_c": 24}}},
            {"period": "2026-12", "payload": {"climate": {"status": "SUCCESS", "temperature_c": 100}}},
        ]
        original = load_history("temperature")
        values, count = merge_synced(original, rows, "temperature", NOW)
        self.assertEqual(count, 2)
        self.assertEqual(values[191], original[period_index("2025-12")])
        self.assertEqual(values[192:195], [20, None, None])
        self.assertEqual(values[-1], 24)
        d = forecast("temperature", 6, sync_rows=rows, as_of=NOW)
        self.assertEqual(d["origin"], "2026-11")
        self.assertEqual(d["gap_months"], 0)
        self.assertEqual(d["sync_valid"], 2)

    def test_synced_index_quality(self):
        self.assertIsNone(synced_value({"modis": {"ndvi_status": "LOW_COVERAGE", "ndvi_mean": .7}}, "ndvi"))
        self.assertEqual(synced_value({"modis": {"ndvi_status": "SUCCESS", "ndvi_mean": .7}}, "ndvi"), .7)
        self.assertIsNone(synced_value({"tvdi": {"status": "SUCCESS", "tvdi_mean": 1.2}}, "tvdi"))
        self.assertIsNone(synced_value({"tvdi": ["bad"]}, "tvdi"))

    def test_models_no_future_leakage(self):
        v = [15 + i % 12 + 0.1 * (i // 12) for i in range(108)]
        a = evaluate(v, "temperature", [72], 12)
        v[72:84] = [100] * 12
        b = evaluate(v, "temperature", [72], 12)
        for key in a:
            self.assertEqual([x[3] for x in a[key]], [x[3] for x in b[key]])
        fits = fit_models(v[:72])
        self.assertAlmostEqual(fits["seasonal_sen"](72), 15.6)
        v[2] = None
        self.assertNotIn("holt_winters", fit_models(v[:72]))

    def test_model_selection_ignores_holdout_values(self):
        d = forecast("temperature", 12, as_of=NOW, start="origin")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "series.csv"
            with DATA_PATH.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                columns = reader.fieldnames
                rows = list(reader)
            for row in rows:
                if row["period"] >= d["test_start"]:
                    row["temperature_c_analysis"] = "80"
            with path.open("w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
            changed = forecast("temperature", 12, as_of=NOW, start="origin", path=path)
            self.assertEqual(d["selection"], changed["selection"])
            self.assertEqual(d["model"], changed["model"])
            self.assertNotEqual(d["test_metrics"]["mae"], changed["test_metrics"]["mae"])

    def test_sarima_recurrence(self):
        data=[float(i) for i in range(12)]
        for i in range(12,48):
            data.append(data[i-12]+0.75**(i-12))
        model=fit_models(data)["sarima"]
        self.assertAlmostEqual(model(48),data[36]+.75**36)
        self.assertAlmostEqual(model(60),model(48)+.75**48)
        self.assertNotIn("sarima",fit_models(data+[None]))

    def test_alerts_and_coverage(self):
        from backend.services.forecast_review import crossed,threshold
        self.assertIsNone(threshold("rainfall",[1]*9))
        self.assertTrue(crossed("tvdi",.8,.8))
        self.assertTrue(crossed("soil_moisture",.1,.2))
        self.assertFalse(crossed("rainfall",100,101))
        d=forecast("rainfall",12,start="origin",as_of=NOW)
        self.assertEqual(sum(d["diagnostics"]["signals"].values()),24)
        self.assertEqual(d["diagnostics"]["assessed"],24)
        self.assertEqual(len(d["forecast"][0]["models"]),5)
        self.assertEqual(d["forecast"][0]["models"][d["model"]],d["forecast"][0]["prediction"])

    def test_yearly_changes(self):
        d=forecast("temperature",24,start="origin",as_of=NOW)
        a,b=d["annual"]
        self.assertAlmostEqual(b["change"],b["prediction"]-a["prediction"])
        d=forecast("temperature",12,as_of=NOW)
        self.assertIsNone(d["annual"][0]["change"])

    def test_annual_aggregation(self):
        d = forecast("rainfall", 24, as_of=NOW, start="origin")
        self.assertAlmostEqual(d["annual"][0]["prediction"], sum(x["prediction"] for x in d["forecast"][:12]))
        d = forecast("temperature", 12, as_of=NOW, start="origin")
        self.assertAlmostEqual(d["annual"][0]["prediction"], sum(x["prediction"] for x in d["forecast"]) / 12)

    def test_invalid_input_and_absent_file(self):
        with self.assertRaises(ValueError):
            forecast("unknown", 6)
        with self.assertRaises(ValueError):
            forecast("temperature", 200)
        with self.assertRaises(ValueError):
            forecast("temperature", 6, start="bad")
        with self.assertRaises(ForecastDataError):
            load_history("temperature", Path("missing-file-for-test.csv"))
        self.assertEqual(clipped(-5, "rainfall"), (0, True))
        self.assertEqual(clipped(1.2, "tvdi"), (1, True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
