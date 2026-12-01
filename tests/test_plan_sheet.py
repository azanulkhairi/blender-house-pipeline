"""Tests for the SVG architectural presentation sheet exporter."""

import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "blender_scripts"))
sys.path.insert(0, str(ROOT / "exporter"))

import config  # noqa: E402
import floorplan  # noqa: E402
import plan_sheet  # noqa: E402


class PlanSheetTests(unittest.TestCase):
    def setUp(self):
        brief = {
            "concept": "Rumah Uji 220 m2",
            "style": "modern",
            "area_m2": 220,
            "floors": 2,
            "bedrooms": 4,
            "bathrooms": 3,
        }
        self.plan = floorplan.generate_plan("modern", config.STYLES["modern"], brief, 42)

    def test_svg_contains_plans_labels_and_schedule(self):
        svg = plan_sheet.build_sheet(self.plan, title="Rumah Uji")
        self.assertTrue(svg.startswith("<svg"))
        self.assertTrue(svg.rstrip().endswith("</svg>"))
        self.assertIn("DENAH LANTAI 1", svg)
        self.assertIn("DENAH LANTAI 2", svg)
        self.assertIn("DAFTAR RUANGAN", svg)
        self.assertIn("LEGENDA ZONA", svg)
        self.assertIn("Rumah Uji", svg)
        for room in self.plan["schedule"][:6]:
            self.assertIn(room["name"].replace("&", "&amp;"), svg)

    def test_csv_schedule_matches_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "schedule.csv"
            plan_sheet.write_csv(self.plan, path)
            rows = list(csv.reader(path.read_text(encoding="utf-8").splitlines()))
            self.assertEqual(rows[0][0], "lantai")
            self.assertEqual(len(rows) - 1,
                             len([r for r in self.plan["schedule"]
                                  if r.get("kind") != "corridor"]))

    def test_svg_is_scalable_per_floor_count(self):
        for floors in (1, 2, 3, 4):
            brief = {"style": "modern", "area_m2": 180, "floors": floors,
                     "bedrooms": 4, "bathrooms": 2}
            plan = floorplan.generate_plan("modern", config.STYLES["modern"], brief, 3)
            svg = plan_sheet.build_sheet(plan, title="T")
            for f in range(floors):
                self.assertIn("DENAH LANTAI %d" % (f + 1), svg)


if __name__ == "__main__":
    unittest.main()
