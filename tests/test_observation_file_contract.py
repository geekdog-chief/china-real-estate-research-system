"""H-37：标准化文件的 object/数组分流校验测试。"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "validate_json_schema", ROOT / "scripts/validate_json_schema.py")
vjs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vjs)

VALID_RECORD = {
    "schema_version": "1.0", "record_id": "h37-valid", "city": "成都",
    "district": None, "indicator": "demo_indicator",
    "value_raw": 1, "value_std": 1.0, "unit": "套", "stat_period": "2026-12",
    "published_at": None, "collected_at": "2026-12-17",
    "source": {"name": "demo", "url": None, "evidence": "demo"},
    "trust_tier": "A", "coverage_type": "SAMPLE", "review_status": "pending",
    "revision": 1, "supersedes": None,
}


class ObservationFileContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = vjs.load_validator(vjs.OBS_SCHEMA)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _write(self, name, payload):
        path = self.dir / name
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return path

    def test_single_object_file_passes(self):
        path = self._write("single.json", VALID_RECORD)
        vjs.validate_observation_file(path, self.validator)

    def test_valid_array_passes(self):
        path = self._write("array.json", [VALID_RECORD,
                                          dict(VALID_RECORD, record_id="h37-valid-2")])
        vjs.validate_observation_file(path, self.validator)

    def test_array_with_non_object_element_fails(self):
        path = self._write("bad.json", [VALID_RECORD, 42])
        with self.assertRaisesRegex(ValueError, "不是 object"):
            vjs.validate_observation_file(path, self.validator)

    def test_empty_array_fails(self):
        path = self._write("empty.json", [])
        with self.assertRaisesRegex(ValueError, "空数组"):
            vjs.validate_observation_file(path, self.validator)

    def test_invalid_record_inside_array_fails(self):
        bad = dict(VALID_RECORD)
        del bad["city"]
        path = self._write("invalid.json", [VALID_RECORD, bad])
        import jsonschema
        with self.assertRaises(jsonschema.ValidationError):
            vjs.validate_observation_file(path, self.validator)


if __name__ == "__main__":
    unittest.main()
