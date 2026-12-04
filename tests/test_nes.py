import unittest
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from nes.business_time import business_hours_between
from nes.data_pipeline import (entry_band, make_demo_data, map_business_group,
                               parse_filename, process_raw_frame, tsi_band)
from nes.metrics import (filter_offers, monthly_summary, previous_period_comparison,
                         summarize, weekly_summary)


class BusinessHoursTests(unittest.TestCase):
    def setUp(self):
        self.holidays = {date(2025, 12, 25), date(2025, 12, 26)}
        self.ramadan = ((date(2025, 3, 1), date(2025, 3, 30)),)

    def hours(self, start, end):
        return business_hours_between(pd.Timestamp(start), pd.Timestamp(end),
                                      self.holidays, self.ramadan)

    def test_same_day(self):
        self.assertEqual(self.hours("2025-12-01 08:30", "2025-12-01 10:00"), 1.5)

    def test_precision_at_nes_boundary(self):
        for seconds in (-1, 0, 1, 10):
            with self.subTest(seconds=seconds):
                start = pd.Timestamp("2025-12-01 08:00")
                end = start + pd.Timedelta(hours=3, seconds=seconds)
                hours = self.hours(start, end)
                self.assertAlmostEqual(hours, 3 + seconds / 3600)
                self.assertEqual(hours <= 3, seconds <= 0)
                self.assertEqual(entry_band(hours), ">1–3 jam" if seconds <= 0 else ">3 jam")

    def test_precision_pipeline_classification(self):
        raw = pd.DataFrame({"FAC CODE": ["A", "B"],
                            "DATE EMAIL": ["2025-12-01 08:00"] * 2,
                            "START WF": ["2025-12-01 11:00:00", "2025-12-01 11:00:01"]})
        result = process_raw_frame(raw, set(), ())
        self.assertEqual(result["compliant"].tolist(), [True, False])
        self.assertEqual(result["late"].tolist(), [False, True])

    def test_lunch_is_excluded(self):
        self.assertEqual(self.hours("2025-12-01 11:30", "2025-12-01 13:30"), 1.0)

    def test_weekend_and_holiday(self):
        self.assertEqual(self.hours("2025-12-24 15:00", "2025-12-26 09:00"), 1.0)
        self.assertEqual(self.hours("2025-12-05 15:00", "2025-12-08 09:00"), 2.0)

    def test_ramadan_cutoff(self):
        self.assertEqual(self.hours("2025-03-03 14:30", "2025-03-03 15:30"), 0.5)

    def test_zero_is_valid(self):
        self.assertEqual(self.hours("2025-12-01 09:00", "2025-12-01 09:00"), 0.0)


class CleaningTests(unittest.TestCase):
    def test_filename_week_is_operational(self):
        result = parse_filename(Path("NES Adm Facultative RU_2025_Oktober_Minggu 1.xlsx"))
        self.assertEqual(result, (2025, 10, 1))
        self.assertIsNone(parse_filename(Path("report_final.xlsx")))

    def test_mapping_and_zero_tsi(self):
        self.assertEqual(map_business_group("NON MARINE", "CECCR"), "ENGINEERING")
        self.assertEqual(map_business_group("BONDS", "PERFORMANCEBOND"), "CASUALTY")
        self.assertEqual(map_business_group("BONDS", "BID BOND"), "CASUALTY")
        self.assertEqual(map_business_group("MOTOR", "ELECTRIC VEHICLE"), "MARINE")
        self.assertEqual(map_business_group("NON MARINE", "CECR"), "ENGINEERING")
        self.assertEqual(map_business_group("BONDS", "PERFORMANCE BOND"), "CASUALTY")
        # CLASS yang sah pada COB lain belum tentu sah untuk pasangan ini.
        self.assertEqual(map_business_group("AVIATION", "FIRE"), "Perlu Review")
        self.assertEqual(map_business_group("SOMETHING", "???"), "Perlu Review")
        self.assertEqual(tsi_band(0.0), "TSI Tidak Tersedia")
        self.assertEqual(entry_band(0), "≤1 jam")
        self.assertEqual(entry_band(3), ">1–3 jam")

    def test_reversed_dates_offer_preserved(self):
        df = pd.DataFrame({"FAC CODE": ["A", "A"], "DATE EMAIL": ["2025-12-01 10:00", "2025-12-01 08:00"],
                           "START WF": ["2025-12-01 09:00", "2025-12-01 08:00"],
                           "COB": ["BONDS", "BONDS"], "CLASS": ["BID BOND", "BID BOND"],
                           "TOTSI": [0, 0], "CURR RATE": [np.nan, 1]})
        result = process_raw_frame(df, set(), ())
        self.assertEqual(len(result), 2)
        self.assertTrue(bool(result.loc[0, "dates_swapped"]))
        self.assertEqual(result.loc[0, "entry_time_hours"], 1.0)
        self.assertEqual(result.loc[1, "entry_time_hours"], 0.0)
        self.assertTrue(result["entry_valid"].all())
        self.assertTrue((result["tsi_band"] == "TSI Tidak Tersedia").all())


class MetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = make_demo_data()

    def test_demo_reconciles(self):
        self.assertEqual(summarize(self.df)["offers"], 2609)
        self.assertEqual(len(monthly_summary(self.df)), 3)
        self.assertEqual(len(weekly_summary(self.df)), 12)
        x = summarize(self.df)
        self.assertEqual(x["ok"] + x["late"], x["valid"])
        self.assertGreater(x["offers"], x["valid"])

    def test_comparison_uses_equal_previous_span(self):
        comparison = previous_period_comparison(self.df, {"months": ["2025-11"],
                                                        "weeks": None, "groups": None})
        self.assertEqual(comparison["months"], ["2025-10"])
        self.assertIsNone(previous_period_comparison(self.df, {"months": None,
                                                               "weeks": None, "groups": None}))

    def test_filter_all_and_empty(self):
        self.assertEqual(len(filter_offers(self.df, {"months": None})), len(self.df))
        self.assertEqual(len(filter_offers(self.df, {"months": []})), 0)


if __name__ == "__main__":
    unittest.main()
