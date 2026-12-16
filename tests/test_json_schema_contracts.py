"""JSON Schema 契约层测试：双格式 NBS 记录 + 行政区数据双层校验。

与业务校验层（src/、scripts/validate_repository_data.py）相互独立，
本文件只验证声明式契约层的行为。
"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

import jsonschema  # noqa: E402


def _ten_cities(mom, yoy, ytd=None):
    cities = ["北京", "上海", "广州", "深圳", "成都", "重庆", "郑州", "青岛", "厦门", "温州"]
    rows = []
    for index, (city, m, y) in enumerate(zip(cities, mom, yoy)):
        row = {"city": city, "month_on_month_index": m, "year_on_year_index": y}
        if ytd is not None:
            row["year_to_date_index"] = ytd[index]
        rows.append(row)
    return rows


LEGACY_FIXTURE = {
    "metric": "existing_residential_sale_price_index",
    "series_type": "auxiliary_official_price_index",
    "unit": {"month_on_month": "previous_period=100",
             "year_on_year": "previous_year_same_month=100",
             "year_to_date": "previous_year_same_period=100"},
    "reference_month": "2026-05",
    "published_on": "2026-06-16",
    "base_period_note": "2026年起以2025年为新一轮对比基期且调整分类权数",
    "observations": _ten_cities([100.1] * 10, [93.5] * 10, [92.1] * 10),
    "source": {"url": "https://www.stats.gov.cn/sj/zxfbhjd/202606/t20260616_1963946.html",
               "table": "表2：2026年5月70个大中城市二手住宅销售价格指数",
               "transcription": "manual"},
    "coverage_note": "70城市辖区调查；不含县。",
}

CURRENT_FIXTURE = {
    "metric": "existing_residential_sale_price_index",
    "series_type": "auxiliary_official_price_index",
    "unit": "previous_period=100",
    "index_base_note": "2026年起以2025年为新一轮对比基期",
    "coverage_note": "国家统计局70城调查；绵阳未列入本期70城表",
    "observations": [{
        "city": city, "reference_month": "2026-11", "published_on": "2026-12-15",
        "month_on_month_index": 99.6, "year_on_year_index": 95.3,
        "year_to_date_index": 94.3,
    } for city in ["北京", "上海", "广州", "深圳", "成都", "重庆", "郑州", "青岛", "厦门", "温州"]],
    "source": {"url": "https://www.stats.gov.cn/sj/zxfb/202612/t20261215_1966077.html",
               "table": "表2：2026年11月70个大中城市二手住宅销售价格指数",
               "transcription": "manual", "published_on": "2026-12-15"},
}


class NbsFormatContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validators = {name: vjs.load_validator(path)
                          for name, path in vjs.NBS_SCHEMAS.items()}

    def test_detects_legacy_and_current_formats(self):
        self.assertEqual("legacy", vjs.detect_nbs_format(LEGACY_FIXTURE))
        self.assertEqual("current", vjs.detect_nbs_format(CURRENT_FIXTURE))

    def test_legacy_record_validates_against_legacy_contract(self):
        self.validators["legacy"].validate(LEGACY_FIXTURE)

    def test_current_record_validates_against_current_contract(self):
        self.validators["current"].validate(CURRENT_FIXTURE)

    def test_cross_format_rejected(self):
        with self.assertRaises(jsonschema.ValidationError):
            self.validators["current"].validate(LEGACY_FIXTURE)
        with self.assertRaises(jsonschema.ValidationError):
            self.validators["legacy"].validate(CURRENT_FIXTURE)

    def test_unrecognizable_format_rejected(self):
        with self.assertRaisesRegex(ValueError, "无法识别"):
            vjs.validate_nbs_payload({"unit": "unknown"}, self.validators)

    def test_truthfulness_requirements_not_relaxed(self):
        # 非官方 URL 在两种格式契约下都必须失败
        for validator in self.validators.values():
            bad = json.loads(json.dumps(
                CURRENT_FIXTURE if validator is self.validators["current"]
                else LEGACY_FIXTURE))
            bad["source"]["url"] = "https://example.com/fake"
            with self.assertRaises(jsonschema.ValidationError):
                validator.validate(bad)

    def test_review_defaults_documented_not_fabricated(self):
        # review 对象可选；不提供时校验通过（缺失≠已复核）
        self.validators["legacy"].validate(LEGACY_FIXTURE)


def _admin_fixture():
    return json.loads(json.dumps({
        "schema_version": "1.0.0", "dataset_kind": "administrative_area_reference",
        "as_of_date": "2026-12-16",
        "sources": [{"source_id": "s1", "authority": "demo", "url": "https://example.invalid/",
                     "retrieved_on": "2026-12-16", "version": "DEMO"}],
        "areas": [{"area_id": "a1", "kind": "statutory_area", "level": "prefecture",
                   "valid_from": "2020-01-01", "valid_to": None,
                   "names": [{"name": "D1", "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["s1"]}],
                   "parents": [{"parent_area_id": None, "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["s1"]}],
                   "administrative_codes": [], "source_ids": ["s1"]}],
        "source_mappings": [],
    }))


class AdministrativeAreaContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admin_validator = vjs.load_validator(vjs.ADMIN_SCHEMA)

    def test_valid_area_dataset_passes_schema_layer(self):
        self.admin_validator.validate(_admin_fixture())

    def test_missing_required_field_rejected_by_schema_layer(self):
        bad = _admin_fixture()
        del bad["areas"][0]["area_id"]
        with self.assertRaises(jsonschema.ValidationError):
            self.admin_validator.validate(bad)

    def test_unknown_field_rejected_by_schema_layer(self):
        bad = _admin_fixture()
        bad["areas"][0]["invented"] = True
        with self.assertRaises(jsonschema.ValidationError):
            self.admin_validator.validate(bad)

    def test_both_layers_independent_and_distinguishable(self):
        # 同一数据分别过两层：Schema 层通过后业务层仍可能拒绝（反之亦然）
        from admin_area_reference import validate_dataset
        good = _admin_fixture()
        self.admin_validator.validate(good)          # 契约层通过
        validate_dataset(good)                       # 业务层也通过
        bad_business = _admin_fixture()
        bad_business["areas"][0]["administrative_codes"] = [{
            "code": "000001", "valid_from": "2020-01-01", "valid_to": None, "source_id": "s1"}]
        bad_business["areas"].append({
            "area_id": "a2", "kind": "statutory_area", "level": "county",
            "valid_from": "2020-01-01", "valid_to": None,
            "names": [{"name": "D2", "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["s1"]}],
            "parents": [{"parent_area_id": "a1", "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["s1"]}],
            "administrative_codes": [{"code": "000001", "valid_from": "2020-01-01",
                                      "valid_to": None, "source_id": "s1"}],
            "source_ids": ["s1"]})
        self.admin_validator.validate(bad_business)  # 契约层通过（字符串代码合法）
        with self.assertRaises(ValueError):          # 业务层拒绝（代码跨区复用）
            validate_dataset(bad_business)


if __name__ == "__main__":
    unittest.main()
