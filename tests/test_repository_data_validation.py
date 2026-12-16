import shutil
import tempfile
import unittest
from pathlib import Path

from scripts.validate_repository_data import validate_repository


ROOT = Path(__file__).resolve().parents[1]


class RepositoryDataValidationTests(unittest.TestCase):
    def test_current_repository_data_passes_validation(self):
        self.assertEqual([], validate_repository(ROOT))

    def test_release_filename_must_match_reference_month(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            auxiliary = root / "data" / "auxiliary"
            reference = root / "data" / "reference"
            auxiliary.mkdir(parents=True)
            reference.mkdir(parents=True)
            shutil.copy2(ROOT / "data/auxiliary/nbs-resale-price-index-2026-11.json",
                         auxiliary / "nbs-resale-price-index-2026-10.json")
            shutil.copy2(ROOT / "data/reference/administrative-areas.schema.json",
                         reference / "administrative-areas.schema.json")

            errors = validate_repository(root)

        self.assertEqual(1, len(errors))
        self.assertIn("filename does not match reference month 2026-11", errors[0])

    def test_missing_month_inside_observed_range_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            auxiliary = root / "data" / "auxiliary"
            reference = root / "data" / "reference"
            auxiliary.mkdir(parents=True)
            reference.mkdir(parents=True)
            for month in ("2026-09", "2026-11"):
                shutil.copy2(ROOT / f"data/auxiliary/nbs-resale-price-index-{month}.json",
                             auxiliary / f"nbs-resale-price-index-{month}.json")
            shutil.copy2(ROOT / "data/reference/administrative-areas.schema.json",
                         reference / "administrative-areas.schema.json")

            errors = validate_repository(root)

        self.assertEqual(1, len(errors))
        self.assertIn("missing NBS reference month(s): 2026-10", errors[0])

    def test_invalid_administrative_area_dataset_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            auxiliary = root / "data" / "auxiliary"
            reference = root / "data" / "reference"
            auxiliary.mkdir(parents=True)
            reference.mkdir(parents=True)
            shutil.copy2(ROOT / "data/auxiliary/nbs-resale-price-index-2026-11.json",
                         auxiliary / "nbs-resale-price-index-2026-11.json")
            shutil.copy2(ROOT / "data/reference/administrative-areas.schema.json",
                         reference / "administrative-areas.schema.json")
            (reference / "administrative-areas-invalid.json").write_text("{}", encoding="utf-8")

            errors = validate_repository(root)

        self.assertEqual(1, len(errors))
        self.assertIn("unsupported schema_version", errors[0])

    def test_malformed_utf8_release_is_reported_without_crashing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            auxiliary = root / "data" / "auxiliary"
            reference = root / "data" / "reference"
            auxiliary.mkdir(parents=True)
            reference.mkdir(parents=True)
            (auxiliary / "nbs-resale-price-index-2026-11.json").write_bytes(b"{\xff}")
            shutil.copy2(ROOT / "data/reference/administrative-areas.schema.json",
                         reference / "administrative-areas.schema.json")

            errors = validate_repository(root)

        self.assertEqual(1, len(errors))
        self.assertIn("nbs-resale-price-index-2026-11.json", errors[0])
        self.assertIn("utf-8", errors[0])


if __name__ == "__main__":
    unittest.main()
