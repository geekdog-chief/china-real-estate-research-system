"""H-31：人口记录口径说明检查。"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POP = json.loads(
    (ROOT / "data/standardized/population-cities.json").read_text(encoding="utf-8"))


class PopulationNotesTests(unittest.TestCase):
    def test_population_notes_never_say_per_capita(self):
        for r in POP:
            self.assertNotIn("人均口径", r.get("notes") or "",
                             f"{r['record_id']} 人口记录误用人均口径")
            self.assertIn(r["indicator"], ("resident_population_year_end",
                             "floating_population_year_end"))

    def test_revision_logged_for_fixed_records(self):
        fixed = [r for r in POP
                 if any(e.get("step") == "notes-fix" for e in r.get("review_log", []))]
        self.assertGreaterEqual(len(fixed), 14)


if __name__ == "__main__":
    unittest.main()
