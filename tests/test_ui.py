"""Pengujian elemen Page 1 agar kesepakatan visual tidak berubah diam-diam."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


PROJECT = Path(__file__).resolve().parents[1]


class ExecutiveVisualContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=30).run()

    def test_overview_renders_four_charts_without_errors(self) -> None:
        self.assertFalse(self.app.exception)
        self.assertEqual(len(self.app.get("plotly_chart")), 4)
        self.assertEqual(len(self.app.page_link), 7)

    def test_zoom_only_on_time_series(self) -> None:
        configs = [json.loads(chart.proto.config)
                   for chart in self.app.get("plotly_chart")]
        self.assertTrue(all(configs[i]["scrollZoom"] for i in (0, 1)))
        for i in (2, 3):
            self.assertFalse(configs[i]["scrollZoom"])
            self.assertFalse(configs[i]["displayModeBar"])
            self.assertFalse(configs[i]["doubleClick"])

    def test_popover_and_colored_insights_present(self) -> None:
        content = "\n".join(item.value for item in self.app.markdown)
        for required in ("nes-banner", "nes-kpi", "nes-insights-wrap",
                         "nes-insight blue", "nes-insight gold", "nes-insight pink"):
            self.assertIn(required, content)
        self.assertEqual(len(self.app.get("expander")), 3)
        self.assertTrue(any(b.label == "Terapkan" for b in self.app.button))
        self.assertTrue(any(b.label == "Reset" for b in self.app.button))


if __name__ == "__main__":
    unittest.main()
