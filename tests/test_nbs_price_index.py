from datetime import date
import sys
from pathlib import Path
import unittest
import json
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nbs_price_index import (
    NbsResalePriceIndex,
    observation_from_release,
    observations_from_release_file,
)


NBS_URL = "https://www.stats.gov.cn/sj/zxfb/202612/t20261215_1966077.html"


class NbsPriceIndexTests(unittest.TestCase):
    def test_all_repository_monthly_records_load_with_ten_provenanced_observations(self):
        files = sorted((Path(__file__).resolve().parents[1] / "data" / "auxiliary").glob("*.json"))
        expected_months = ["2025-12"] + [f"2026-{month:02d}" for month in range(1, 12)]
        self.assertEqual(expected_months,
                         [path.stem.removeprefix("nbs-resale-price-index-") for path in files])
        for path in files:
            with self.subTest(file=path.name):
                items = observations_from_release_file(path)
                self.assertEqual(10, len(items))
                self.assertEqual(1, len({item.reference_month for item in items}))
                self.assertEqual(10, len({item.city for item in items}))
                self.assertEqual(path.stem.removeprefix("nbs-resale-price-index-"),
                                 items[0].reference_month)

    def test_latest_release_matches_official_nbs_table_two(self):
        path = Path(__file__).resolve().parents[1] / "data/auxiliary/nbs-resale-price-index-2026-11.json"
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        expected = {
            "北京": (99.6, 99.4, 94.7),
            "上海": (100.3, 103.3, 97.3),
            "广州": (99.8, 99.1, 94.5),
            "深圳": (99.7, 100.4, 95.8),
            "成都": (99.6, 95.3, 94.3),
            "重庆": (99.8, 97.5, 95.3),
            "郑州": (99.9, 96.4, 93.5),
            "青岛": (99.8, 95.9, 94.1),
            "厦门": (99.8, 97.3, 94.5),
            "温州": (99.6, 96.0, 94.3),
        }
        actual = {
            item["city"]: (item["month_on_month_index"], item["year_on_year_index"],
                           item["year_to_date_index"])
            for item in payload["observations"]
        }
        self.assertEqual(expected, actual)
        self.assertEqual("2026-12-15", payload["source"]["published_on"])
        self.assertEqual("表2：2026年11月70个大中城市二手住宅销售价格指数",
                         payload["source"]["table"])
        self.assertEqual(NBS_URL, payload["source"]["url"])

    def test_loader_rejects_duplicate_or_missing_city_coverage(self):
        path = Path(__file__).resolve().parents[1] / "data/auxiliary/nbs-resale-price-index-2026-06.json"
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        payload["observations"][0]["city"] = payload["observations"][1]["city"]
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "bad.json"
            candidate.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "city coverage"):
                observations_from_release_file(candidate)

    def test_loader_rejects_index_table_or_month_metadata_conflicts(self):
        path = Path(__file__).resolve().parents[1] / "data/auxiliary/nbs-resale-price-index-2026-06.json"
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        payload["observations"][0]["reference_month"] = "2026-05"
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "bad.json"
            candidate.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "conflicts"):
                observations_from_release_file(candidate)

    def test_loader_reports_invalid_numeric_observations_as_data_errors(self):
        path = Path(__file__).resolve().parents[1] / "data/auxiliary/nbs-resale-price-index-2026-06.json"
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        payload["observations"][0]["month_on_month_index"] = None
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "bad.json"
            candidate.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid index observation"):
                observations_from_release_file(candidate)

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

    def test_rejects_lookalike_or_credentialed_source_hosts(self):
        for source_url in (
            "https://www.stats.gov.cn.evil.example/data",
            "https://www.stats.gov.cn@evil.example/data",
            "https://www.stats.gov.cn:444/data",
        ):
            with self.subTest(source_url=source_url):
                with self.assertRaisesRegex(ValueError, "official NBS"):
                    observation_from_release("成都", "2026-11", date(2026, 12, 15),
                                             99.6, 95.3, 94.3, source_url)

    def test_loader_rejects_lookalike_nbs_source_host(self):
        path = Path(__file__).resolve().parents[1] / "data/auxiliary/nbs-resale-price-index-2026-06.json"
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        payload["source"]["url"] = "https://www.stats.gov.cn.evil.example/source"
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "bad.json"
            candidate.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "official NBS"):
                observations_from_release_file(candidate)

    def test_rejects_invalid_month(self):
        for month in ("2026/11", "2026-1", "2026- 1", "2026-1 ", "２０２６-01"):
            with self.subTest(month=month):
                with self.assertRaisesRegex(ValueError, "reference_month must use YYYY-MM"):
                    observation_from_release("成都", month, date(2026, 12, 15),
                                             99.6, 95.3, 94.3, NBS_URL)

    def test_rejects_wrong_runtime_types_with_data_errors(self):
        with self.assertRaisesRegex(ValueError, "city must be a non-empty string"):
            observation_from_release(5101, "2026-11", date(2026, 12, 15),
                                     99.6, 95.3, 94.3, NBS_URL)
        with self.assertRaisesRegex(ValueError, "index values must be numeric"):
            observation_from_release("成都", "2026-11", date(2026, 12, 15),
                                     True, 95.3, 94.3, NBS_URL)
        with self.assertRaisesRegex(ValueError, "source_url must be an official"):
            observation_from_release("成都", "2026-11", date(2026, 12, 15),
                                     99.6, 95.3, 94.3, None)

    def test_rejects_out_of_range_month(self):
        with self.assertRaises(ValueError):
            observation_from_release("成都", "2026-13", date(2026, 12, 15),
                                     99.6, 95.3, 94.3, NBS_URL)

    def test_year_to_date_is_optional_when_release_does_not_publish_it(self):
        item = observation_from_release(
            "成都", "2026-01", date(2026, 2, 13), 99.6, 95.0, None,
            "https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202602/t20260213_1962617.html"
        )
        self.assertIsNone(item.year_to_date_index)

    def test_rejects_non_positive_or_implausible_index(self):
        with self.assertRaises(ValueError):
            observation_from_release("成都", "2026-11", date(2026, 12, 15),
                                     0, 95.3, 94.3, NBS_URL)

    def test_rejects_metric_unit_or_series_relabeling(self):
        for field, value in (("metric", "transaction_price"),
                             ("unit", "yuan_per_square_meter"),
                             ("series_type", "official_transaction_price")):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, "metric, unit, and series_type"):
                    NbsResalePriceIndex(
                        city="成都", reference_month="2026-11", published_on=date(2026, 12, 15),
                        month_on_month_index=99.6, year_on_year_index=95.3,
                        year_to_date_index=94.3, source_url=NBS_URL,
                        **{field: value},
                    )


if __name__ == "__main__":
    unittest.main()

