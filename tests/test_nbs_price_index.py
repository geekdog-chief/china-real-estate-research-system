from datetime import date
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nbs_price_index import observation_from_release


NBS_URL = "https://www.stats.gov.cn/sj/zxfb/202612/t20261215_1966077.html"


class NbsPriceIndexTests(unittest.TestCase):
    def test_constructs_auxiliary_index_with_explicit_unit(self):
        item = observation_from_release(
            "成都", "2026-11", date(2026, 12, 15), 99.6, 95.3, 94.3, NBS_URL
        )
        self.assertEqual("previous_period=100", item.unit)
        self.assertEqual("auxiliary_official_price_index", item.series_type)
        self.assertEqual("existing_residential_sale_price_index", item.metric)

    def test_rejects_non_official_source(self):
        with self.assertRaises(ValueError):
            observation_from_release("成都", "2026-11", date(2026, 12, 15),
                                     99.6, 95.3, 94.3, "https://example.com/data")

    def test_rejects_invalid_month(self):
        with self.assertRaises(ValueError):
            observation_from_release("成都", "2026/11", date(2026, 12, 15),
                                     99.6, 95.3, 94.3, NBS_URL)

    def test_rejects_out_of_range_month(self):
        with self.assertRaises(ValueError):
            observation_from_release("成都", "2026-13", date(2026, 12, 15),
                                     99.6, 95.3, 94.3, NBS_URL)

    def test_rejects_non_positive_or_implausible_index(self):
        with self.assertRaises(ValueError):
            observation_from_release("成都", "2026-11", date(2026, 12, 15),
                                     0, 95.3, 94.3, NBS_URL)


if __name__ == "__main__":
    unittest.main()

