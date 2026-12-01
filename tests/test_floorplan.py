"""Pure-Python tests for the architectural floor-plan generator."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "blender_scripts"))
sys.path.insert(0, str(ROOT / "exporter"))

import config  # noqa: E402
import floorplan  # noqa: E402

SPECS = ROOT / "specs"


def load_specs():
    out = []
    for path in sorted(SPECS.glob("*.json")):
        brief = json.loads(path.read_text(encoding="utf-8"))
        out.append((path.name, brief, config.STYLES[brief.get("style", "modern")]))
    return out


class FloorplanTests(unittest.TestCase):
    def make_plan(self, brief, style, seed=7):
        return floorplan.generate_plan(brief.get("style", "modern"), style, brief, seed)

    def test_specs_generate_valid_plans(self):
        for name, brief, style in load_specs():
            with self.subTest(spec=name):
                plan = self.make_plan(brief, style)
                self.assertGreater(plan["width"], 6.0)
                self.assertGreater(plan["depth"], 6.0)
                self.assertEqual(plan["floors"], int(brief.get("floors", 2)))
                self.assertGreater(len(plan["rooms"]), 5)
                self.assertGreater(len(plan["walls"]), 8)
                self.assertGreater(len(plan["openings"]), 8)
                self.assertGreater(plan["efficiency"], 0.5)
                self.assertLessEqual(plan["efficiency"], 1.0)

    def test_rooms_do_not_overlap_and_stay_inside(self):
        for name, brief, style in load_specs():
            for seed in (1, 42, 2026):
                plan = self.make_plan(brief, style, seed)
                hx, hy = plan["width"] / 2.0, plan["depth"] / 2.0
                for floor in range(plan["floors"]):
                    rooms = [r for r in plan["rooms"] if r["floor"] == floor]
                    for i, a in enumerate(rooms):
                        ax0, ay0, ax1, ay1 = a["rect"]
                        self.assertGreaterEqual(ax0, -hx - 0.02)
                        self.assertLessEqual(ax1, hx + 0.02)
                        self.assertGreaterEqual(ay0, -hy - 0.02)
                        self.assertLessEqual(ay1, hy + 0.02)
                        self.assertGreater(ax1, ax0)
                        self.assertGreater(ay1, ay0)
                        for b in rooms[i + 1:]:
                            bx0, by0, bx1, by1 = b["rect"]
                            ox = min(ax1, bx1) - max(ax0, bx0)
                            oy = min(ay1, by1) - max(ay0, by0)
                            self.assertFalse(ox > 1e-3 and oy > 1e-3,
                                             "overlap %s/%s on %s" % (a["id"], b["id"], name))

    def test_every_room_has_a_door_and_usable_rooms_have_light(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 42)
            for room in plan["rooms"]:
                if room["kind"] == "corridor":
                    continue
                self.assertIsNotNone(room["door"], "%s tanpa pintu" % room["id"])
                if room["kind"] in ("living", "family", "dining", "kitchen", "study",
                                    "master", "bedroom", "relax", "bath"):
                    self.assertTrue(room["windows"], "%s tanpa jendela" % room["id"])

    def test_openings_fit_inside_walls(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 11)
            for wall in plan["walls"]:
                last_b = wall["start"]
                for op in wall["openings"]:
                    self.assertGreaterEqual(op["a"], wall["start"] - 0.05)
                    self.assertLessEqual(op["b"], wall["end"] + 0.05)
                    self.assertGreaterEqual(op["lo"], wall["z0"] - 0.02)
                    self.assertLessEqual(op["hi"], wall["z1"] + 0.02)
                    self.assertGreater(op["hi"], op["lo"])
                    self.assertGreaterEqual(op["a"], last_b - 1e-3)
                    last_b = op["b"]

    def test_program_counts_are_respected(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 5)
            beds = [r for r in plan["rooms"] if r["kind"] in ("bedroom", "master")]
            baths = [r for r in plan["rooms"] if r["kind"] == "bath"]
            self.assertEqual(len(beds), int(brief.get("bedrooms", 3)),
                             "jumlah kamar tidur %s" % name)
            self.assertGreaterEqual(len(baths), int(brief.get("bathrooms", 1)),
                                    "jumlah kamar mandi %s" % name)

    def test_stair_core_aligned_across_floors(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 9)
            if plan["floors"] <= 1:
                continue
            rects = []
            for floor in range(plan["floors"]):
                stair = next(r for r in plan["rooms"]
                             if r["floor"] == floor and r["kind"] == "stair")
                rects.append(tuple(round(v, 3) for v in stair["rect"]))
            self.assertEqual(len(set(rects)), 1, "tangga tidak sejajar %s" % name)

    def test_determinism(self):
        _, brief, style = load_specs()[0]
        a = self.make_plan(brief, style, 123)
        b = self.make_plan(brief, style, 123)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_room_ids_unique(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 3)
            ids = [r["id"] for r in plan["rooms"]]
            self.assertEqual(len(ids), len(set(ids)), "id duplikat %s" % name)

    def test_master_suite_is_connected(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 42)
            if not plan["has_master_suite"]:
                continue
            pairs = {frozenset(c["kinds"]) for c in plan["connections"]}
            self.assertIn(frozenset(("master", "walkin")), pairs,
                          "master tanpa walk-in terhubung: %s" % name)
            self.assertTrue(
                frozenset(("walkin", "bath")) in pairs
                or frozenset(("master", "bath")) in pairs,
                "master suite tanpa kamar mandi dalam: %s" % name)

    def test_open_plan_cased_openings(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 17)
            kinds = [c["kind"] for c in plan["connections"]]
            self.assertIn("opening", kinds, "tidak ada bukaan open plan: %s" % name)
            self.assertTrue(any(op["kind"] == "opening"
                                for op in plan["openings"]),
                            "bukaan open plan tidak masuk jadwal: %s" % name)

    def test_connections_join_adjacent_rooms(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 8)
            rooms = {r["id"]: r for r in plan["rooms"]}
            for conn in plan["connections"]:
                a, b = rooms[conn["a"]], rooms[conn["b"]]
                self.assertEqual(a["floor"], b["floor"])
                ax0, ay0, ax1, ay1 = a["rect"]
                bx0, by0, bx1, by1 = b["rect"]
                share_x = abs(ax1 - bx0) < 0.02 or abs(bx1 - ax0) < 0.02
                share_y = abs(ay1 - by0) < 0.02 or abs(by1 - ay0) < 0.02
                self.assertTrue(share_x or share_y,
                                "koneksi bukan antar-ruang bersebelahan: %s" % name)

    def test_habitable_rooms_all_get_daylight(self):
        for name, brief, style in load_specs():
            plan = self.make_plan(brief, style, 21)
            self.assertGreaterEqual(plan["daylight_ratio"], 0.999,
                                    "ruang layak tanpa jendela: %s" % name)


if __name__ == "__main__":
    unittest.main()
