import copy
import json
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from admin_area_reference import FIELD_CONTRACTS, load_dataset, validate_dataset


class AdministrativeAreaReferenceTests(unittest.TestCase):
    def setUp(self):
        self.dataset = {
            "schema_version": "1.0.0",
            "dataset_kind": "administrative_area_reference",
            "as_of_date": "2026-12-16",
            "sources": [{
                "source_id": "demo-source",
                "authority": "DEMO fixture only",
                "url": "https://example.invalid/demo",
                "published_on": None,
                "retrieved_on": "2026-12-16",
                "version": "DEMO",
            }],
            "areas": [{
                "area_id": "demo-parent",
                "kind": "statutory_area",
                "level": "prefecture",
                "valid_from": "2020-01-01",
                "valid_to": None,
                "names": [{"name": "DEMO parent", "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["demo-source"]}],
                "parents": [{"parent_area_id": None, "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["demo-source"]}],
                "administrative_codes": [],
                "source_ids": ["demo-source"],
            }, {
                "area_id": "demo-child",
                "kind": "statutory_area",
                "level": "county",
                "valid_from": "2020-01-01",
                "valid_to": None,
                "names": [{"name": "DEMO child", "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["demo-source"]}],
                "parents": [{"parent_area_id": "demo-parent", "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["demo-source"]}],
                "administrative_codes": [{"code": "000001", "valid_from": "2020-01-01", "valid_to": None, "source_id": "demo-source"}],
                "source_ids": ["demo-source"],
            }, {
                "area_id": "demo-functional",
                "kind": "functional_area",
                "level": "functional",
                "valid_from": "2020-01-01",
                "valid_to": None,
                "names": [{"name": "DEMO management area", "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["demo-source"]}],
                "parents": [{"parent_area_id": "demo-parent", "valid_from": "2020-01-01", "valid_to": None, "source_ids": ["demo-source"]}],
                "administrative_codes": [],
                "source_ids": ["demo-source"],
            }],
            "source_mappings": [{
                "source_id": "demo-source",
                "source_area_code": "01",
                "area_id": "demo-child",
                "valid_from": "2020-01-01",
                "valid_to": None,
                "label": "DEMO survey code",
            }],
        }

    def test_schema_is_valid_json_and_has_separate_mapping_contract(self):
        schema = json.loads((ROOT / "data/reference/administrative-areas.schema.json")
                            .read_text(encoding="utf-8-sig"))
        self.assertEqual("https://json-schema.org/draft/2020-12/schema", schema["$schema"])
        self.assertIn("areas", schema["properties"])
        self.assertIn("source_mappings", schema["properties"])
        area = schema["$defs"]["area"]["properties"]
        self.assertIn("area_id", area)
        self.assertIn("valid_from", area)
        self.assertIn("administrative_codes", area)
        self.assertIn("names", area)
        schema_contracts = {
            "dataset": (schema["properties"], schema["required"]),
            "source": (schema["$defs"]["source"]["properties"], schema["$defs"]["source"]["required"]),
            "area": (schema["$defs"]["area"]["properties"], schema["$defs"]["area"]["required"]),
            "name_version": (schema["$defs"]["nameVersion"]["properties"], schema["$defs"]["nameVersion"]["required"]),
            "parent_version": (schema["$defs"]["parentVersion"]["properties"], schema["$defs"]["parentVersion"]["required"]),
            "code_version": (schema["$defs"]["codeVersion"]["properties"], schema["$defs"]["codeVersion"]["required"]),
            "source_mapping": (schema["$defs"]["sourceMapping"]["properties"], schema["$defs"]["sourceMapping"]["required"]),
        }
        for name, (properties, required) in schema_contracts.items():
            with self.subTest(contract=name):
                self.assertEqual(set(properties), FIELD_CONTRACTS[name][0])
                self.assertEqual(set(required), set(FIELD_CONTRACTS[name][1]))

    def test_accepts_valid_demo_fixture_without_treating_it_as_real_data(self):
        validate_dataset(self.dataset)
        self.assertEqual("DEMO", self.dataset["sources"][0]["version"])

    def test_preserves_multiple_name_and_code_periods_on_one_stable_area_id(self):
        historical = self.dataset["areas"][1]
        historical["names"].insert(0, {
            "name": "DEMO former name", "valid_from": "2020-01-01",
            "valid_to": "2023-12-31", "source_ids": ["demo-source"],
        })
        historical["names"][1]["valid_from"] = "2024-01-01"
        historical["administrative_codes"].append({
            "code": "000002", "valid_from": "2024-01-01", "valid_to": None,
            "source_id": "demo-source",
        })
        historical["administrative_codes"][0]["valid_to"] = "2023-12-31"
        validate_dataset(self.dataset)

    def test_rejects_integer_admin_code_to_preserve_leading_zeroes(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][1]["administrative_codes"][0]["code"] = 1
        with self.assertRaisesRegex(ValueError, "digit string"):
            validate_dataset(bad)

    def test_rejects_non_ascii_digits_in_administrative_codes(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][1]["administrative_codes"][0]["code"] = "５１０００１"
        with self.assertRaisesRegex(ValueError, "digit string"):
            validate_dataset(bad)

    def test_rejects_fields_outside_the_declared_schema(self):
        mutations = (
            (lambda data: data.update({"extra": "value"}), "dataset contains unknown field"),
            (lambda data: data["sources"][0].update({"extra": "value"}), "sources\[0\] contains unknown field"),
            (lambda data: data["areas"][1]["names"][0].update({"extra": "value"}), "areas\[1\]\.names contains unknown field"),
            (lambda data: data["source_mappings"][0].update({"extra": "value"}), "source_mappings\[0\] contains unknown field"),
        )
        for mutate, message in mutations:
            with self.subTest(message=message):
                bad = copy.deepcopy(self.dataset)
                mutate(bad)
                with self.assertRaisesRegex(ValueError, message):
                    validate_dataset(bad)

    def test_rejects_non_string_notes_and_malformed_https_urls(self):
        bad_notes = copy.deepcopy(self.dataset)
        bad_notes["areas"][0]["notes"] = 42
        with self.assertRaisesRegex(ValueError, "notes must be a string"):
            validate_dataset(bad_notes)

        for url in ("https://", "https://@example.invalid/path", "https://example.invalid/a b"):
            with self.subTest(url=url):
                bad_url = copy.deepcopy(self.dataset)
                bad_url["sources"][0]["url"] = url
                with self.assertRaisesRegex(ValueError, "url must use HTTPS"):
                    validate_dataset(bad_url)

    def test_rejects_missing_history_fields_required_by_schema(self):
        bad = copy.deepcopy(self.dataset)
        del bad["areas"][1]["names"][0]["valid_from"]
        with self.assertRaisesRegex(ValueError, "missing required fields: valid_from"):
            validate_dataset(bad)

    def test_rejects_mapping_to_unknown_area(self):
        bad = copy.deepcopy(self.dataset)
        bad["source_mappings"][0]["area_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "unknown source or area"):
            validate_dataset(bad)

    def test_rejects_cyclic_parent_hierarchy(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][0]["parents"][0]["parent_area_id"] = "demo-child"
        with self.assertRaisesRegex(ValueError, "cyclic parent hierarchy"):
            validate_dataset(bad)

    def test_allows_non_overlapping_parent_history_changes(self):
        good = copy.deepcopy(self.dataset)
        good["areas"][1]["parents"] = [
            {"parent_area_id": "demo-parent", "valid_from": "2020-01-01",
             "valid_to": "2021-12-31", "source_ids": ["demo-source"]},
            {"parent_area_id": "demo-functional", "valid_from": "2022-01-01",
             "valid_to": None, "source_ids": ["demo-source"]},
        ]
        validate_dataset(good)

    def test_rejects_overlapping_parent_history_with_different_parents(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][1]["parents"] = [
            {"parent_area_id": "demo-parent", "valid_from": "2020-01-01",
             "valid_to": "2021-06-30", "source_ids": ["demo-source"]},
            {"parent_area_id": "demo-functional", "valid_from": "2021-01-01",
             "valid_to": None, "source_ids": ["demo-source"]},
        ]
        with self.assertRaisesRegex(ValueError, "overlapping parent"):
            validate_dataset(bad)

    def test_rejects_open_interval_parent_overlap(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][1]["parents"] = [
            {"parent_area_id": "demo-parent", "valid_from": "2020-01-01",
             "valid_to": None, "source_ids": ["demo-source"]},
            {"parent_area_id": "demo-functional", "valid_from": "2020-01-01",
             "valid_to": None, "source_ids": ["demo-source"]},
        ]
        with self.assertRaisesRegex(ValueError, "overlapping parent"):
            validate_dataset(bad)

    def test_allows_same_name_with_overlapping_periods(self):
        good = copy.deepcopy(self.dataset)
        good["areas"][1]["names"] = [
            {"name": "DEMO child", "valid_from": "2020-01-01",
             "valid_to": None, "source_ids": ["demo-source"]},
            {"name": "DEMO child", "valid_from": "2020-01-01",
             "valid_to": "2020-12-31", "source_ids": ["demo-source"]},
        ]
        validate_dataset(good)

    def test_rejects_overlapping_name_history_with_different_names(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][1]["names"] = [
            {"name": "DEMO child", "valid_from": "2020-01-01",
             "valid_to": None, "source_ids": ["demo-source"]},
            {"name": "DEMO former name", "valid_from": "2020-06-01",
             "valid_to": None, "source_ids": ["demo-source"]},
        ]
        with self.assertRaisesRegex(ValueError, "overlapping name"):
            validate_dataset(bad)

    def test_rejects_parent_version_outside_parent_validity(self):
        bad = copy.deepcopy(self.dataset)
        # 子区域的父级关系起点早于父级自身存在时间（父级 2020-01-01 起）
        bad["areas"][1]["parents"][0]["valid_from"] = "2019-01-01"
        with self.assertRaisesRegex(ValueError, "outside the parent area"):
            validate_dataset(bad)

    def test_rejects_parent_version_outside_child_validity(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][1]["valid_from"] = "2022-01-01"  # 子区域 2022 才存在
        with self.assertRaisesRegex(ValueError, "outside the area"):
            validate_dataset(bad)

    def test_rejects_name_version_outside_area_validity(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][1]["names"][0]["valid_from"] = "2019-01-01"  # 早于区域存在
        with self.assertRaisesRegex(ValueError, "outside the area"):
            validate_dataset(bad)

    def test_rejects_unknown_parent_reference(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][1]["parents"][0]["parent_area_id"] = "no-such-area"
        with self.assertRaisesRegex(ValueError, "unknown parent area"):
            validate_dataset(bad)

    def test_rejects_overlapping_identity_period_order(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][0]["valid_from"] = "2025-01-01"
        bad["areas"][0]["valid_to"] = "2024-12-31"
        with self.assertRaisesRegex(ValueError, "after valid_to"):
            validate_dataset(bad)

    def test_rejects_functional_area_masquerading_as_statutory_area(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][2]["kind"] = "statutory_area"
        with self.assertRaisesRegex(ValueError, "kind and level"):
            validate_dataset(bad)

    def test_rejects_statutory_code_attached_to_functional_area(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][2]["administrative_codes"] = [{
            "code": "000003", "valid_from": "2020-01-01", "valid_to": None,
            "source_id": "demo-source",
        }]
        with self.assertRaisesRegex(ValueError, "functional areas cannot carry"):
            validate_dataset(bad)

    def test_rejects_official_code_reused_by_another_area(self):
        bad = copy.deepcopy(self.dataset)
        bad["areas"][0]["administrative_codes"] = [{
            "code": "000001", "valid_from": "2020-01-01", "valid_to": None,
            "source_id": "demo-source",
        }]
        with self.assertRaisesRegex(ValueError, "administrative code 000001 is assigned to multiple areas"):
            validate_dataset(bad)

    def test_rejects_overlapping_source_mapping_to_different_areas(self):
        bad = copy.deepcopy(self.dataset)
        bad["source_mappings"].append({
            "source_id": "demo-source", "source_area_code": "01",
            "area_id": "demo-parent", "valid_from": "2025-01-01",
            "valid_to": None, "label": "DEMO overlapping mapping",
        })
        with self.assertRaisesRegex(ValueError, "overlapping mappings to multiple areas"):
            validate_dataset(bad)

    def test_allows_non_overlapping_historical_source_mapping(self):
        historical = copy.deepcopy(self.dataset)
        historical["source_mappings"].append({
            "source_id": "demo-source", "source_area_code": "01",
            "area_id": "demo-parent", "valid_from": "2010-01-01",
            "valid_to": "2019-12-31", "label": "DEMO historical mapping",
        })
        validate_dataset(historical)


if __name__ == "__main__":
    unittest.main()
