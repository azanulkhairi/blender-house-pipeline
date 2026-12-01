"""Parametric concept house built on a real architectural floor plan.

`floorplan.generate_plan()` decides zoning, circulation, the stair core, room
sizes, doors and windows.  This module turns that plan into a fully detailed
Blender model: plinth, slabs, walls with real openings, glazing, doors, stair
flights, flat or gable roofs with gutters, entrance canopy, terrace, balcony,
furniture scaled to each room, lighting fixtures and landscape.
"""

import math
import random

import bpy

import floorplan
from materials import build_material_set, make_solid, make_emission, set_emission


class ConceptHouse:
    ROOM_FLOOR = {
        "living": "floor", "family": "floor", "dining": "floor", "relax": "floor",
        "bedroom": "floor", "master": "floor", "study": "floor", "walkin": "floor",
        "foyer": "tile", "kitchen": "tile", "bath": "tile", "laundry": "tile",
        "pantry": "tile", "storage": "tile", "corridor": "terrazzo",
    }

    def __init__(self, seed, style_cfg, fps, spec=None):
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.style = dict(style_cfg)
        self.style_name = self.style.get("_style_name", "modern")
        self.fps = int(fps)
        self.brief = dict(spec or {})
        self.plan = floorplan.generate_plan(
            self.style_name, self.style, self.brief, self.seed)
        self.width = self.plan["width"]
        self.depth = self.plan["depth"]
        self.floors = self.plan["floors"]
        self.floor_h = self.plan["floor_height"]
        self.ground_z = self.plan["ground_z"]
        self.wall_t = self.plan["wall_t"]
        self.slab_t = self.plan["slab_t"]
        self.corridor_w = self.plan["corridor_w"]
        self.rooms = self.plan["rooms"]
        self.rooms_by_id = {r["id"]: r for r in self.rooms}
        self.opening_by_id = {op["id"]: op for op in self.plan["openings"]}
        self.events = []
        self.room_focus = {}
        self.site_r = round(max(self.width, self.depth) * 0.78 + 2.6, 2)
        self.mats = build_material_set(self.style["palette"], self.seed)
        self.collection = bpy.data.collections.new("Rumah_Konsep")
        bpy.context.scene.collection.children.link(self.collection)
        self.extra_materials()
        self._resolve_style_materials()

    # ------------------------------------------------------------------ setup
    def extra_materials(self):
        m = self.mats
        m.setdefault("birch", make_solid("MAT_Birch", (0.84, 0.84, 0.80, 1.0), roughness=0.78))
        m["roof"] = m["roof_tile"] if self.style.get("roof") == "gable" else m["roof_metal"]
        m["warm"] = make_solid("MAT_WarmAccent", (0.72, 0.48, 0.30, 1.0), roughness=0.80)
        m["wardrobe"] = make_solid("MAT_Wardrobe", (0.72, 0.66, 0.58, 1.0), roughness=0.72)
        m["counter"] = m["marble"] if self.style_name in ("modern", "minimal", "futuristic") \
            else m["concrete"]
        m["headboard"] = m["fabric"]
        m["mirror"] = make_solid("MAT_Mirror", (0.72, 0.78, 0.82, 1.0),
                                 roughness=0.06, metallic=0.92)

    def _resolve_style_materials(self):
        m = self.mats
        style = self.style_name
        if style == "industrial":
            self.ext_mat = m["concrete"]
            self.int_mat = m["concrete"]
            self.frame_mat = m["metal_dark"]
            self.glass_mat = m["glass"]
        elif style == "futuristic":
            self.ext_mat = m["plaster"]
            self.int_mat = m["white"]
            self.frame_mat = m["metal_dark"]
            self.glass_mat = m["glass"]
        elif style == "tropical":
            self.ext_mat = m["plaster"]
            self.int_mat = m["plaster"]
            self.frame_mat = m["wood_dark"]
            self.glass_mat = m["glass"]
        elif style == "classic":
            self.ext_mat = m["plaster"]
            self.int_mat = m["plaster"]
            self.frame_mat = m["wood_dark"]
            self.glass_mat = m["glass"]
        else:
            self.ext_mat = m["plaster"]
            self.int_mat = m["plaster"]
            self.frame_mat = m["frame"]
            self.glass_mat = m["glass"]

    def base_z(self, floor):
        return floorplan.base_z(floor)

    # --------------------------------------------------------------- geometry
    def _link(self, obj):
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        self.collection.objects.link(obj)
        return obj

    def box(self, name, loc, dims, mat, bevel=0.02, rot=None):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        obj = bpy.context.object
        obj.name = name
        obj.dimensions = dims
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if rot:
            obj.rotation_euler = rot
        obj.data.materials.append(mat)
        if bevel > 0.0:
            mod = obj.modifiers.new("Bevel", "BEVEL")
            mod.width = min(bevel, min(dims) * 0.28)
            mod.segments = 2
            mod.affect = "EDGES"
            wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
            wn.keep_sharp = True
        return self._link(obj)

    def cyl(self, name, loc, radius, depth, mat, vertices=18, bevel=0.0, rot=None):
        bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius,
                                            depth=depth, location=loc)
        obj = bpy.context.object
        obj.name = name
        if rot:
            obj.rotation_euler = rot
        obj.data.materials.append(mat)
        if bevel > 0.0:
            mod = obj.modifiers.new("Bevel", "BEVEL")
            mod.width = bevel
            mod.segments = 2
        return self._link(obj)

    def sphere(self, name, loc, radius, mat, segments=12):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=8,
                                             radius=radius, location=loc)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        return self._link(obj)

    def cone(self, name, loc, r1, r2, depth, mat, vertices=16):
        bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2,
                                        depth=depth, location=loc)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        return self._link(obj)

    def plane_mesh(self, name, verts, faces, mat, thickness=0.05):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        self.collection.objects.link(obj)
        obj.data.materials.append(mat)
        mod = obj.modifiers.new("Solidify", "SOLIDIFY")
        mod.thickness = thickness
        return obj

    def wallbox(self, name, cx, cy, cz, dx, dy, dz, mat):
        return self.box(name, (cx, cy, cz), (dx, dy, dz), mat, 0.010)

    # ------------------------------------------------------------- wall shells
    def wall_x(self, name, y, x0, x1, z0, z1, openings, mat):
        cur = x0
        for a, b, lo, hi in sorted(openings):
            a, b = max(a, x0 + 0.05), min(b, x1 - 0.05)
            if b <= a:
                continue
            if a > cur + 1e-4:
                self.wallbox(name + "_p", (cur + a) / 2, y, (z0 + z1) / 2,
                             a - cur, self.wall_t, z1 - z0, mat)
            if lo > z0 + 1e-4:
                self.wallbox(name + "_s", (a + b) / 2, y, (z0 + lo) / 2,
                             b - a, self.wall_t, lo - z0, mat)
            if hi < z1 - 1e-4:
                self.wallbox(name + "_h", (a + b) / 2, y, (hi + z1) / 2,
                             b - a, self.wall_t, z1 - hi, mat)
            cur = b
        if cur < x1 - 1e-4:
            self.wallbox(name + "_e", (cur + x1) / 2, y, (z0 + z1) / 2,
                         x1 - cur, self.wall_t, z1 - z0, mat)

    def wall_y(self, name, x, y0, y1, z0, z1, openings, mat):
        cur = y0
        for a, b, lo, hi in sorted(openings):
            a, b = max(a, y0 + 0.05), min(b, y1 - 0.05)
            if b <= a:
                continue
            if a > cur + 1e-4:
                self.wallbox(name + "_p", x, (cur + a) / 2, (z0 + z1) / 2,
                             self.wall_t, a - cur, z1 - z0, mat)
            if lo > z0 + 1e-4:
                self.wallbox(name + "_s", x, (a + b) / 2, (z0 + lo) / 2,
                             self.wall_t, b - a, lo - z0, mat)
            if hi < z1 - 1e-4:
                self.wallbox(name + "_h", x, (a + b) / 2, (hi + z1) / 2,
                             self.wall_t, b - a, z1 - hi, mat)
            cur = b
        if cur < y1 - 1e-4:
            self.wallbox(name + "_e", x, (cur + y1) / 2, (z0 + z1) / 2,
                         self.wall_t, y1 - cur, z1 - z0, mat)

    # ---------------------------------------------------------- windows/doors
    def _window_x(self, name, cx, y, z0, z1, w, outward, glass, frame, sill=True):
        zc, h = (z0 + z1) / 2, z1 - z0
        self.box(name + "_kaca", (cx, y, zc), (w - 0.08, 0.03, h - 0.08), glass, 0.0)
        for zz in (z0, z1):
            self.box(name + "_rail", (cx, y, zz), (w, 0.10, 0.06), frame, 0.008)
        for xx in (cx - w / 2, cx + w / 2):
            self.box(name + "_jamb", (xx, y, zc), (0.06, 0.10, h), frame, 0.008)
        panels = 2 if w > 1.6 else 1
        for i in range(1, panels):
            xx = cx - w / 2 + i * w / panels
            self.box(name + "_mullion_%d" % i, (xx, y, zc), (0.05, 0.08, h), frame, 0.006)
        if h > 1.6:
            self.box(name + "_transom", (cx, y, z0 + h * 0.66), (w, 0.08, 0.05), frame, 0.006)
        if sill:
            self.box(name + "_ambang", (cx, y + outward * 0.10, z0 - 0.04),
                     (w + 0.16, 0.30, 0.07), self.mats["stone"], 0.02)

    def _window_y(self, name, x, cy, z0, z1, w, outward, glass, frame, sill=True):
        zc, h = (z0 + z1) / 2, z1 - z0
        self.box(name + "_kaca", (x, cy, zc), (0.03, w - 0.08, h - 0.08), glass, 0.0)
        for zz in (z0, z1):
            self.box(name + "_rail", (x, cy, zz), (0.10, w, 0.06), frame, 0.008)
        for yy in (cy - w / 2, cy + w / 2):
            self.box(name + "_jamb", (x, yy, zc), (0.10, 0.06, h), frame, 0.008)
        panels = 2 if w > 1.6 else 1
        for i in range(1, panels):
            yy = cy - w / 2 + i * w / panels
            self.box(name + "_mullion_%d" % i, (x, yy, zc), (0.08, 0.05, h), frame, 0.006)
        if h > 1.6:
            self.box(name + "_transom", (x, cy, z0 + h * 0.66), (0.08, w, 0.05), frame, 0.006)
        if sill:
            self.box(name + "_ambang", (x + outward * 0.10, cy, z0 - 0.04),
                     (0.30, w + 0.16, 0.07), self.mats["stone"], 0.02)

    def _door_x(self, name, cx, y, z0, h, w, frame, leaf, side=1.0, open_leaf=False):
        zc = z0 + h / 2
        for xx in (cx - w / 2, cx + w / 2):
            self.box(name + "_kusen", (xx, y, zc), (0.09, 0.13, h + 0.05), frame, 0.008)
        self.box(name + "_header", (cx, y, z0 + h + 0.02), (w + 0.18, 0.13, 0.10), frame, 0.008)
        if open_leaf:
            hinge = cx - w / 2
            self.box(name + "_daun", (hinge + 0.02, y + side * w / 2, zc),
                     (0.05, w - 0.08, h - 0.06), leaf, 0.012)
            self.sphere(name + "_gagang", (hinge + 0.06, y + side * (w - 0.20), zc - 0.05),
                        0.035, self.mats["metal"])
        else:
            self.box(name + "_daun", (cx, y, zc), (w - 0.10, 0.07, h - 0.06), leaf, 0.015)
            for dx in (-0.16, 0.16):
                self.box(name + "_panel_%s" % dx, (cx + dx, y + 0.05, zc),
                         (w * 0.24, 0.015, h * 0.55), frame, 0.004)
            self.sphere(name + "_gagang", (cx + w * 0.30, y + 0.09, zc - 0.05),
                        0.04, self.mats["metal"])

    def _door_y(self, name, x, cy, z0, h, w, frame, leaf, side=1.0, open_leaf=False):
        zc = z0 + h / 2
        for yy in (cy - w / 2, cy + w / 2):
            self.box(name + "_kusen", (x, yy, zc), (0.13, 0.09, h + 0.05), frame, 0.008)
        self.box(name + "_header", (x, cy, z0 + h + 0.02), (0.13, w + 0.18, 0.10), frame, 0.008)
        if open_leaf:
            hinge = cy - w / 2
            self.box(name + "_daun", (x + side * w / 2, hinge + 0.02, zc),
                     (w - 0.08, 0.05, h - 0.06), leaf, 0.012)
        else:
            self.box(name + "_daun", (x, cy, zc), (0.07, w - 0.10, h - 0.06), leaf, 0.015)
            self.sphere(name + "_gagang", (x + 0.09, cy + w * 0.30, zc - 0.05),
                        0.04, self.mats["metal"])

    def _cased_opening_x(self, name, cx, y, z0, z1, w, frame):
        zc, h = (z0 + z1) / 2, z1 - z0
        self.box(name + "_lintel", (cx, y, z1), (w + 0.12, 0.15, 0.11), frame, 0.008)
        for xx in (cx - w / 2, cx + w / 2):
            self.box(name + "_jamb", (xx, y, zc), (0.06, 0.15, h), frame, 0.006)
        self.box(name + "_ambang", (cx, y, z0 + 0.015), (w, 0.16, 0.03),
                 self.mats["stone"], 0.004)

    def _cased_opening_y(self, name, x, cy, z0, z1, w, frame):
        zc, h = (z0 + z1) / 2, z1 - z0
        self.box(name + "_lintel", (x, cy, z1), (0.15, w + 0.12, 0.11), frame, 0.008)
        for yy in (cy - w / 2, cy + w / 2):
            self.box(name + "_jamb", (x, yy, zc), (0.15, 0.06, h), frame, 0.006)
        self.box(name + "_ambang", (x, cy, z0 + 0.015), (0.16, w, 0.03),
                 self.mats["stone"], 0.004)

    def _opening_name(self, op):
        wall = op.get("wall", "Dinding")
        if op["kind"] == "entry":
            return "Pintu_Masuk"
        prefix = "Jendela" if op["kind"] == "window" else "Pintu"
        return "%s_%s_%s" % (prefix, wall, op["id"])

    def build_openings(self):
        for op in self.plan["openings"]:
            axis = op["axis"]
            coord = op["coord"]
            kind = op["kind"]
            hk = op.get("height_kind", "living")
            name = self._opening_name(op)
            outward = -1.0 if coord < 0 else 1.0
            if kind in ("window",):
                glass = self.mats["glass_frost"] if hk in ("bath", "laundry", "storage") \
                    else self.glass_mat
                if axis == "x":
                    self._window_x(name, op["center"], coord, op["lo"], op["hi"],
                                   op["width"], outward, glass, self.frame_mat)
                else:
                    self._window_y(name, coord, op["center"], op["lo"], op["hi"],
                                   op["width"], outward, glass, self.frame_mat)
            elif kind == "opening":
                portal_mat = self.mats["birch"]
                if axis == "x":
                    self._cased_opening_x(name, op["center"], coord, op["lo"],
                                          op["hi"], op["width"], portal_mat)
                else:
                    self._cased_opening_y(name, coord, op["center"], op["lo"],
                                          op["hi"], op["width"], portal_mat)
            elif kind in ("door", "entry"):
                room = self.rooms_by_id.get(op["room"])
                if axis == "x":
                    if room:
                        side = 1.0 if room["center"][1] > coord else -1.0
                    else:
                        side = 1.0
                    entry = kind == "entry"
                    self._door_x(name, op["center"], coord, op["lo"],
                                 op["hi"] - op["lo"], op["width"], self.frame_mat,
                                 self.mats["wood_dark"], side, open_leaf=False)
                else:
                    if room:
                        side = 1.0 if room["center"][0] > coord else -1.0
                    else:
                        side = 1.0
                    self._door_y(name, coord, op["center"], op["lo"],
                                 op["hi"] - op["lo"], op["width"], self.frame_mat,
                                 self.mats["wood_dark"], side, open_leaf=False)

    # ------------------------------------------------------------------- site
    def build_site(self):
        m = self.mats
        self.cyl("Site_Lahan", (0, 0, -0.42), self.site_r, 0.84, m["soil"], 64, bevel=0.10)
        self.cyl("Site_Rumput", (0, 0, -0.015), self.site_r * 0.985, 0.09, m["grass"], 64)
        # large lawn that hides the diorama edge and reads as a real building lot
        span = max(self.site_r * 7.0, 120.0)
        self.box("Site_Ground", (0, 0, -0.02), (span, span, 0.04), m["grass"], 0.0)
        self.box("Fondasi_Pondok", (0, 0, 0.25),
                 (self.width + 0.60, self.depth + 0.60, 0.50), m["stone"], 0.05)
        self.box("Fondasi_Plint", (0, 0, self.ground_z - 0.03),
                 (self.width + 0.24, self.depth + 0.24, 0.10), m["concrete"], 0.02)

    def build_slabs(self):
        m = self.mats
        hx, hy = self.width / 2.0, self.depth / 2.0
        self.box("Lantai_Ground", (0, 0, self.ground_z - self.slab_t / 2),
                 (self.width, self.depth, self.slab_t), m["concrete"], 0.02)
        stair_w = self.plan.get("stair_width") or 0.0
        for floor in range(1, self.floors):
            z = floorplan.base_z(floor)
            if stair_w > 0.01:
                sx = hx - stair_w
                sy = self.corridor_w / 2.0
                self.box("Lantai_%02d_A" % floor, ((-hx + sx) / 2, 0, z - self.slab_t / 2),
                         (sx + hx, self.depth, self.slab_t), m["concrete"], 0.02)
                self.box("Lantai_%02d_B" % floor, ((sx + hx) / 2, (-hy + sy) / 2,
                                                   z - self.slab_t / 2),
                         (hx - sx, sy + hy, self.slab_t), m["concrete"], 0.02)
            else:
                self.box("Lantai_%02d" % floor, (0, 0, z - self.slab_t / 2),
                         (self.width, self.depth, self.slab_t), m["concrete"], 0.02)
        self._build_ceilings()

    def _build_ceilings(self):
        m = self.mats
        hx, hy = self.width / 2.0, self.depth / 2.0
        stair_w = self.plan.get("stair_width") or 0.0
        for floor in range(self.floors):
            if floor < self.floors - 1:
                zc = floorplan.base_z(floor) + self.floor_h - self.slab_t - 0.012
                void = stair_w > 0.01
            else:
                zc = floorplan.base_z(floor) + self.floor_h - 0.03
                void = False
            if void:
                sx = hx - stair_w
                sy = self.corridor_w / 2.0
                self.plane_mesh("Plafon_%02d_A" % floor,
                                [(-hx, -hy, zc), (sx, -hy, zc), (sx, sy, zc), (-hx, sy, zc)],
                                [(0, 1, 2, 3)], m["white"], 0.02)
                self.plane_mesh("Plafon_%02d_B" % floor,
                                [(sx, -hy, zc), (hx, -hy, zc), (hx, sy, zc), (sx, sy, zc)],
                                [(0, 1, 2, 3)], m["white"], 0.02)
            else:
                self.plane_mesh("Plafon_%02d" % floor,
                                [(-hx, -hy, zc), (hx, -hy, zc), (hx, hy, zc), (-hx, hy, zc)],
                                [(0, 1, 2, 3)], m["white"], 0.02)

    def build_floor_finish(self):
        m = self.mats
        for room in self.rooms:
            if room["kind"] == "stair":
                continue
            x0, y0, x1, y1 = room["rect"]
            w, d = x1 - x0, y1 - y0
            if w < 0.2 or d < 0.2:
                continue
            mat = m.get(self.ROOM_FLOOR.get(room["kind"], "wood"), m["wood"])
            z = floorplan.base_z(room["floor"]) + 0.012
            self.box("Finishing_Lantai_" + room["id"], ((x0 + x1) / 2, (y0 + y1) / 2, z),
                     (w - 0.02, d - 0.02, 0.024), mat, 0.006)

    # ----------------------------------------------------------------- walls
    def build_walls(self):
        for wall in self.plan["walls"]:
            mat = self.ext_mat if wall["zone"] == "exterior" else self.int_mat
            openings = [(o["a"], o["b"], o["lo"], o["hi"]) for o in wall["openings"]]
            if wall["axis"] == "x":
                self.wall_x(wall["id"], wall["coord"], wall["start"], wall["end"],
                            wall["z0"], wall["z1"], openings, mat)
            else:
                self.wall_y(wall["id"], wall["coord"], wall["start"], wall["end"],
                            wall["z0"], wall["z1"], openings, mat)
        self.build_openings()

    # ---------------------------------------------------------------- stairs
    def build_stairs(self):
        if self.floors <= 1:
            return
        m = self.mats
        sw = self.plan.get("stair_width") or 2.4
        hx = self.width / 2.0
        x0 = hx - sw
        y0 = self.corridor_w / 2.0
        y1 = self.depth / 2.0
        run = (y1 - y0) - 0.55
        step_w = max(0.9, sw - 1.0)
        xc = x0 + 0.30 + step_w / 2.0
        steps = 16
        for floor in range(self.floors - 1):
            z0 = floorplan.base_z(floor)
            z1 = floorplan.base_z(floor + 1)
            for i in range(steps):
                t = (i + 1) / steps
                z = z0 + t * (z1 - z0)
                y = y0 + 0.30 + (i + 0.5) * run / steps
                self.box("Tangga_%02d_%02d" % (floor, i), (xc, y, z - 0.07),
                         (step_w, run / steps * 0.94, 0.14), m["wood"], 0.012)
            angle = math.atan2(z1 - z0, run)
            for side in (-1, 1):
                sx = xc + side * (step_w / 2.0 + 0.05)
                self.box("Tangga_Railing_%02d_%s" % (floor, side),
                         (sx, y0 + 0.30 + run / 2.0, (z0 + z1) / 2.0 + 0.92),
                         (0.045, run + 0.1, 0.045), m["metal_dark"], 0.008,
                         rot=(angle, 0, 0))
                for i in range(0, steps, 3):
                    yy = y0 + 0.30 + (i + 0.5) * run / steps
                    zz = z0 + (i + 1) * (z1 - z0) / steps
                    self.box("Tangga_Tiang_%02d_%s_%d" % (floor, side, i),
                             (sx, yy, zz + 0.46), (0.035, 0.035, 0.92),
                             m["metal_dark"], 0.006)

    # ------------------------------------------------------------------ roof
    def build_roof(self):
        m = self.mats
        top = floorplan.base_z(self.floors - 1) + self.floor_h
        if self.plan["roof"] == "gable":
            self._gable_roof(top, m)
        else:
            self._flat_roof(top, m)

    def _flat_roof(self, top, m):
        W, D = self.width, self.depth
        over = 0.9
        ex, ey = W / 2.0 + over, D / 2.0 + over
        # deep cantilevered slab with a shadow-gap fascia and timber soffit
        self.box("Atap_Dek", (0, 0, top + 0.16), (W + 2 * over, D + 2 * over, 0.26),
                 m["concrete"], 0.02)
        self.box("Atap_Fascia_D", (0, -ey, top + 0.11),
                 (W + 2 * over, 0.10, 0.36), m["wood_dark"], 0.008)
        self.box("Atap_Fascia_B", (0, ey, top + 0.11),
                 (W + 2 * over, 0.10, 0.36), m["wood_dark"], 0.008)
        self.box("Atap_Fascia_K", (-ex, 0, top + 0.11),
                 (0.10, D + 2 * over, 0.36), m["wood_dark"], 0.008)
        self.box("Atap_Fascia_R", (ex, 0, top + 0.11),
                 (0.10, D + 2 * over, 0.36), m["wood_dark"], 0.008)
        self.box("Atap_Soffit", (0, 0, top + 0.015),
                 (W + 2 * over - 0.18, D + 2 * over - 0.18, 0.02),
                 m["wood_dark"], 0.004)
        # set-back parapet so the roof reads as a floating plane
        hx, hy = W / 2 + 0.12, D / 2 + 0.12
        for sx in (-1, 1):
            self.box("Atap_Parapet_X_%s" % sx, (sx * hx, 0, top + 0.55),
                     (0.16, D + 0.42, 0.55), m["plaster"], 0.02)
            self.box("Atap_Coping_X_%s" % sx, (sx * hx, 0, top + 0.85),
                     (0.24, D + 0.48, 0.06), m["stone"], 0.015)
        for sy in (-1, 1):
            self.box("Atap_Parapet_Y_%s" % sy, (0, sy * hy, top + 0.55),
                     (W + 0.42, 0.16, 0.55), m["plaster"], 0.02)
            self.box("Atap_Coping_Y_%s" % sy, (0, sy * hy, top + 0.85),
                     (W + 0.48, 0.24, 0.06), m["stone"], 0.015)
        stair_w = self.plan.get("stair_width") or 0.0
        if stair_w > 0.01:
            self.box("Atap_Skylight", (W / 2 - stair_w / 2, D / 2 - 1.2, top + 0.32),
                     (min(1.8, stair_w - 0.4), 1.3, 0.08), self.glass_mat, 0.0)
        if self.style_name in ("modern", "futuristic", "industrial"):
            for i in range(3):
                for j in range(2):
                    x = -W / 2 + 1.2 + i * 1.35
                    y = -D / 2 + 1.0 + j * 1.35
                    self.box("Atap_Solar_%d_%d" % (i, j), (x, y, top + 0.46),
                             (1.20, 1.10, 0.04), m["solar"], 0.008,
                             rot=(math.radians(10), 0, 0))
        if self.style_name == "industrial":
            self.box("Atap_HVAC", (-W / 2 + 1.6, D / 2 - 1.6, top + 0.60),
                     (1.5, 1.5, 0.8), m["metal"], 0.03)
        for i, (x, y) in enumerate([(W / 2 - 1.0, -D / 2 + 1.0),
                                    (W / 2 - 1.0, D / 2 - 1.0),
                                    (-W / 2 + 1.0, D / 2 - 1.0)]):
            self.box("Atap_Planter_%d" % i, (x, y, top + 0.50), (0.9, 0.9, 0.55),
                     m["concrete"], 0.02)
            for j in range(3):
                self.sphere("Atap_Tanaman_%d_%d" % (i, j),
                            (x + self.rng.uniform(-0.2, 0.2),
                             y + self.rng.uniform(-0.2, 0.2), top + 0.88),
                            0.22, m["foliage"])

    def _gable_roof(self, top, m):
        """Front-facing gable: ridge runs front-to-back so the street sees a
        pitched triangular gable instead of a flat eave."""
        W, D = self.width, self.depth
        over_x, over_y = 0.85, 0.95
        eave_x = W / 2.0 + over_x
        ridge_z = top + max(1.35, min(2.1, W * 0.17))
        eave_z = top + 0.10
        dx, dz = eave_x, ridge_z - eave_z
        angle = math.atan2(dz, dx)
        length = math.hypot(dx, dz) + 0.12
        roof_mat = m["roof_tile"] if self.style_name in ("tropical", "classic") else m["roof"]
        for sign in (-1, 1):
            tag = "K" if sign < 0 else "R"
            self.box("Atap_Miring_%s" % tag,
                     (sign * dx / 2.0, 0, (ridge_z + eave_z) / 2.0),
                     (length, D + 2 * over_y, 0.20), roof_mat, 0.015,
                     rot=(0, sign * angle, 0))
            self.box("Atap_Fascia_%s" % tag,
                     (sign * eave_x, 0, eave_z - 0.10),
                     (0.10, D + 2 * over_y, 0.26), m["wood_dark"], 0.010)
            self.cyl("Atap_Talang_%s" % tag,
                     (sign * (eave_x + 0.06), 0, eave_z - 0.20),
                     0.075, D + 2 * over_y, m["metal_dark"], 12,
                     rot=(math.radians(90), 0, 0))
            # raking bargeboards on both gable ends
            for side in (-1, 1):
                self.box("Atap_Barge_%s_%s" % (tag, side),
                         (sign * dx / 2.0, side * (D / 2.0 + over_y - 0.06),
                          (ridge_z + eave_z) / 2.0),
                         (length, 0.09, 0.22), m["wood_dark"], 0.010,
                         rot=(0, sign * angle, 0))
        self.box("Atap_Ridge", (0, 0, ridge_z + 0.02),
                 (0.32, D + 2 * over_y, 0.16), roof_mat, 0.02)
        for sign in (-1, 1):
            y = sign * D / 2.0
            tag = "D" if sign < 0 else "B"
            self.plane_mesh("Atap_Gable_%s" % tag,
                            [(-W / 2, y, top), (W / 2, y, top), (0, y, ridge_z)],
                            [(0, 1, 2)], m["plaster"], 0.16)
            self.box("Atap_Gable_Vent_%s" % tag,
                     (0, y + sign * 0.09, top + (ridge_z - top) * 0.42),
                     (1.1, 0.06, 0.45), m["wood_dark"], 0.010)
        for i in range(4):
            x = -W / 2 + 0.9 + i * max(0.8, (W - 1.8) / 3)
            self.box("Atap_Purlin_%d" % i, (x, 0, top - 0.18),
                     (0.10, D - 0.2, 0.18), m["wood_dark"], 0.015)
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.cyl("Atap_Pipa_%s_%s" % (sx, sy),
                         (sx * (eave_x - 0.15), sy * (D / 2.0 + 0.30),
                          (eave_z + self.ground_z) / 2.0),
                         0.055, eave_z - self.ground_z, m["metal_dark"], 10)

    # -------------------------------------------------------------- entrance
    def _foyer_entry(self):
        entry_id = self.plan.get("entry")
        if not entry_id:
            return None, None
        op = self.opening_by_id.get(entry_id)
        if not op:
            return None, None
        foyer = self.rooms_by_id.get(op.get("room"))
        return op, foyer

    def build_entrance(self):
        m = self.mats
        op, foyer = self._foyer_entry()
        if not op:
            return
        ex = op["center"]
        fy = -self.depth / 2.0
        z = self.ground_z
        fw = foyer["width"] if foyer else 3.0
        canopy_w = min(max(2.6, min(fw, 3.6)), self.width - 1.0)
        canopy_y = fy - 1.05
        canopy_z = z + 2.55
        self.box("Kanopi_Atap", (ex, canopy_y, canopy_z),
                 (canopy_w, 1.85, 0.14), m["wood"], 0.02)
        self.box("Kanopi_Fascia", (ex, canopy_y - 0.90, canopy_z - 0.12),
                 (canopy_w, 0.10, 0.26), m["wood_dark"], 0.01)
        post_mat = m["wood_dark"] if self.style_name in ("tropical", "classic") else m["metal_dark"]
        for sx in (-1, 1):
            self.box("Kanopi_Tiang_%s" % sx,
                     (ex + sx * (canopy_w / 2.0 - 0.16), canopy_y - 0.70, z + 1.30),
                     (0.09, 0.09, 2.50), post_mat, 0.012)
        self.box("Terasa_Pintu_Dek", (ex, fy - 0.58, z - 0.09),
                 (canopy_w + 0.5, 1.45, 0.18), m["stone"], 0.02)
        for i in range(3):
            self.box("Kanopi_Tangga_%d" % i,
                     (ex, fy - 1.20 - i * 0.34, z - 0.27 - i * 0.22),
                     (canopy_w - 0.2 - i * 0.2, 0.34, 0.18), m["stone"], 0.015)
        self.box("Kanopi_Papan_Nama", (ex + canopy_w / 2.0 - 0.45, fy + 0.06, z + 1.55),
                 (0.55, 0.06, 0.32), m["wood_dark"], 0.01)
        self.sphere("Kanopi_Lampu", (ex - canopy_w / 2.0 + 0.30, fy + 0.10, z + 2.05),
                    0.09, m["lamp"])
        self.cyl("Kanopi_Lampu_Kabel", (ex - canopy_w / 2.0 + 0.30, fy + 0.10, z + 2.28),
                 0.012, 0.36, m["metal_dark"], 8)

    def build_terrace(self):
        m = self.mats
        fy = -self.depth / 2.0
        living = next((r for r in self.rooms if r["kind"] in ("living", "family")
                       and r["floor"] == 0), None)
        cx = living["center"][0] if living else 0.0
        tw = min(4.6, (living["width"] if living else 3.6) + 0.4)
        ty = fy - 1.0
        z = self.ground_z
        self.box("Terasa_Deck", (cx, ty, z - 0.10), (tw, 1.9, 0.18), m["deck"], 0.02)
        planks = max(5, int(tw / 0.28))
        for i in range(planks):
            xx = cx - tw / 2 + (i + 0.5) * tw / planks
            self.box("Terasa_Papan_%d" % i, (xx, ty, z - 0.005),
                     (tw / planks * 0.86, 1.8, 0.025), m["deck"], 0.008)
        for i in range(3):
            self.box("Terasa_Tangga_%d" % i, (cx + tw / 2 - 0.9, ty - 1.10 - i * 0.33,
                                              z - 0.28 - i * 0.22),
                     (1.8 - i * 0.15, 0.33, 0.18), m["stone"], 0.015)
        self._outdoor_lounge(cx, ty + 0.35, z + 0.10)

    def _outdoor_lounge(self, x, y, z):
        m = self.mats
        for sx in (-0.85, 0.85):
            self.box("Terasa_Kursi_%s" % sx, (x + sx, y, z + 0.22),
                     (0.75, 0.80, 0.30), m["fabric"], 0.05)
            self.box("Terasa_Kursi_Belakang_%s" % sx, (x + sx, y + 0.32, z + 0.52),
                     (0.75, 0.16, 0.55), m["fabric"], 0.04)
        self.box("Terasa_Meja", (x, y - 0.10, z + 0.34),
                 (0.85, 0.55, 0.08), m["wood"], 0.02)
        self.cyl("Terasa_Meja_Kaki", (x, y - 0.10, z + 0.16),
                 0.05, 0.32, m["metal_dark"], 10)
        self.cyl("Terasa_Pot", (x + 1.55, y + 0.35, z + 0.26),
                 0.22, 0.48, m["concrete"], 14)
        for i in range(4):
            self.sphere("Terasa_Tanaman_%d" % i,
                        (x + 1.55 + self.rng.uniform(-0.16, 0.16),
                         y + 0.35 + self.rng.uniform(-0.16, 0.16), z + 0.66 + i * 0.08),
                        0.20 - i * 0.02, m["foliage"])

    def build_balcony(self):
        if self.floors <= 1:
            return
        m = self.mats
        master = next((r for r in self.rooms
                       if r["kind"] == "master" and r["floor"] == 1), None)
        if master is None:
            return
        fy = -self.depth / 2.0
        cx = master["center"][0]
        bw = min(4.0, master["width"] - 0.4)
        y = fy - 0.70
        z = floorplan.base_z(1)
        self.box("Balkon_Deck", (cx, y, z - 0.08), (bw, 1.35, 0.16), m["deck"], 0.02)
        for i in range(max(5, int(bw / 0.28))):
            xx = cx - bw / 2 + (i + 0.5) * bw / max(5, int(bw / 0.28))
            self.box("Balkon_Papan_%d" % i, (xx, y, z + 0.015),
                     (bw / max(5, int(bw / 0.28)) * 0.86, 1.25, 0.025), m["deck"], 0.008)
        gy = y - 0.63
        for xx in (cx - bw / 2 + 0.10, cx + bw / 2 - 0.10):
            self.box("Balkon_Tiang_%s" % xx, (xx, gy, z + 0.58),
                     (0.06, 0.06, 1.16), m["metal_dark"], 0.01)
        self.box("Balkon_Kaca", (cx, gy, z + 0.62), (bw - 0.1, 0.025, 1.08),
                 self.glass_mat, 0.0)
        self.box("Balkon_Railing", (cx, gy, z + 1.18), (bw, 0.09, 0.06),
                 m["metal_dark"], 0.012)
        self.cyl("Balkon_Pot", (cx - bw / 2 + 0.35, y + 0.35, z + 0.26),
                 0.20, 0.44, m["concrete"], 14)
        for i in range(4):
            self.sphere("Balkon_Tanaman_%d" % i,
                        (cx - bw / 2 + 0.35 + self.rng.uniform(-0.14, 0.14),
                         y + 0.35 + self.rng.uniform(-0.14, 0.14), z + 0.62 + i * 0.08),
                        0.18 - i * 0.02, m["foliage"])

    # ------------------------------------------------------------- furniture
    def _room_geom(self, room):
        x0, y0, x1, y1 = room["rect"]
        return x0, y0, x1, y1, (x0 + x1) / 2, (y0 + y1) / 2, room["width"], room["depth"]

    def _has_window(self, room, axis, coord):
        for opening_id in room.get("windows", []):
            op = self.opening_by_id.get(opening_id)
            if op and op["axis"] == axis and abs(op["coord"] - coord) < 0.05:
                return True
        return False

    def build_room_furniture(self):
        for room in self.rooms:
            if room["kind"] in ("stair",):
                continue
            getattr(self, "_furnish_" + room["kind"], self._furnish_generic)(room)

    def _furnish_corridor(self, room):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.box("Koridor_Runner_" + room["id"], (cx, cy, z + 0.018),
                 (w - 0.4, 0.85, 0.02), m["fabric"], 0.004)
        for i in range(2):
            xx = x0 + (i + 0.5) * w / 2
            self.box("Koridor_Konsol_%s_%d" % (room["id"], i), (xx, y0 + 0.22, z + 0.38),
                     (0.9, 0.28, 0.06), m["wood"], 0.01)
            self.box("Koridor_Seni_%s_%d" % (room["id"], i), (xx, y0 + 0.14, z + 1.55),
                     (0.7, 0.04, 0.5), m["art"], 0.01)
        for i in range(max(2, int(w / 2.6))):
            xx = x0 + (i + 0.5) * w / max(2, int(w / 2.6))
            self.cyl("Koridor_Downlight_%s_%d" % (room["id"], i),
                     (xx, cy, z + self.floor_h - 0.06), 0.10, 0.04, m["lamp"], 14)

    def _furnish_generic(self, room):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.room_focus[room["id"]] = (cx, cy, z + 1.0)
        self._pendant(room, cx, cy, z)
        self._plant(room, x1 - 0.45, y0 + 0.45, z, 0.9)

    def _furnish_foyer(self, room):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.room_focus[room["id"]] = (cx, y0 + 0.75, z + 1.05)
        self.box("Furn_Foyer_Rug_" + room["id"], (cx, cy, z + 0.02),
                 (min(2.2, w - 0.4), min(1.4, d - 0.8), 0.02), m["fabric"], 0.004)
        self.box("Furn_Foyer_Bench_" + room["id"], (cx, y0 + 0.75, z + 0.28),
                 (min(1.6, w - 0.5), 0.42, 0.48), m["wood"], 0.03)
        self.box("Furn_Foyer_Console_" + room["id"], (x0 + 0.28, cy, z + 0.42),
                 (0.35, min(1.5, d - 1.2), 0.82), m["wood"], 0.02)
        self.box("Furn_Foyer_Mirror_" + room["id"], (x0 + 0.14, cy, z + 1.55),
                 (0.04, min(1.2, d - 1.6), 1.0), m["mirror"], 0.004)
        self._plant(room, x1 - 0.45, y1 - 0.55, z, 1.0)
        self._pendant(room, cx, cy, z)

    def _furnish_living(self, room):
        self._living_set(room, scale=1.0)

    def _furnish_family(self, room):
        self._living_set(room, scale=0.85)

    def _furnish_relax(self, room):
        self._living_set(room, scale=0.8)

    def _living_set(self, room, scale=1.0):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        px = "Furn_Living_" + room["id"] + "_"
        sofa_w = min(2.6 * scale, max(1.3, w - 0.7))
        sofa_d = min(0.95 * scale, max(0.7, d - 0.7))
        sofa_y = y0 + sofa_d / 2 + 0.35
        tv_y = y1 - 0.34
        self.room_focus[room["id"]] = (cx, (sofa_y + tv_y) / 2.0, z + 1.05)
        self.box(px + "Sofa", (cx, sofa_y, z + 0.28), (sofa_w, sofa_d, 0.36),
                 m["fabric"], 0.06)
        self.box(px + "Sofa_Back", (cx, sofa_y + sofa_d / 2 - 0.06, z + 0.66),
                 (sofa_w, 0.20, 0.78), m["fabric"], 0.05)
        for sx in (-sofa_w / 2 + 0.10, sofa_w / 2 - 0.10):
            self.box(px + "Sofa_Arm_%s" % round(sx, 2), (cx + sx, sofa_y, z + 0.50),
                     (0.16, sofa_d, 0.58), m["fabric"], 0.04)
        self.box(px + "Rug", (cx, cy + 0.10, z + 0.018),
                 (min(3.4 * scale, w - 0.5), min(2.2 * scale, d - 0.7), 0.02),
                 m["fabric_light"], 0.004)
        self.box(px + "TV_Console", (cx, tv_y, z + 0.30),
                 (min(2.1 * scale, w - 0.6), 0.40, 0.52), m["wood"], 0.03)
        self.box(px + "TV", (cx, tv_y - 0.22, z + 0.95),
                 (min(1.55 * scale, w - 0.9), 0.06, 0.82), m["screen"], 0.008)
        if d > 3.4 and w > 3.4:
            self.box(px + "Coffee", (cx, (sofa_y + tv_y) / 2, z + 0.38),
                     (min(1.1 * scale, w - 1.6), 0.58, 0.09), m["marble"], 0.02)
            self.cyl(px + "Coffee_Kaki", (cx, (sofa_y + tv_y) / 2, z + 0.18),
                     0.08, 0.34, m["metal_dark"], 10)
        self._plant(room, x0 + 0.45, y0 + 0.55, z, 1.05)
        self.box(px + "Art", (x0 + 0.14, cy, z + 2.0),
                 (0.05, min(1.4, d - 1.4), min(0.8, (d - 1.4) * 0.55)), m["art"], 0.01)
        # TV feature wall
        self.box(px + "FeatureWall", (cx, tv_y - 0.32, z + 1.55),
                 (min(3.0, w - 0.5), 0.05, 2.0), m["wood_dark"], 0.008)
        # slim sheer curtains flanking each window instead of covering it
        for coord, axis in ((x0, "y"), (x1, "y"), (y0, "x"), (y1, "x")):
            if not self._has_window(room, axis, coord):
                continue
            inward = 0.16 if coord < ((x0 + x1) / 2.0 if axis == "y"
                                      else (y0 + y1) / 2.0) else -0.16
            for side in (-1, 1):
                if axis == "y":
                    self.box(px + "Curtain_%s_%s" % (round(coord, 1), side),
                             (coord + inward, cy + side * min(1.0, (d - 0.8) / 2.0),
                              z + 1.55), (0.05, 0.40, 1.85), m["fabric_light"], 0.008)
                else:
                    self.box(px + "Curtain_%s_%s" % (round(coord, 1), side),
                             (cx + side * min(1.1, (w - 0.8) / 2.0), coord + inward,
                              z + 1.55), (0.40, 0.05, 1.85), m["fabric_light"], 0.008)
        self.cyl(px + "FloorLamp_Kaki", (x0 + 0.50, y1 - 0.60, z + 0.72),
                 0.035, 1.44, m["metal_dark"], 10)
        self.cone(px + "FloorLamp_Cap", (x0 + 0.50, y1 - 0.60, z + 1.48),
                  0.09, 0.24, 0.24, m["birch"], 16)
        self.sphere(px + "FloorLamp_Bulb", (x0 + 0.50, y1 - 0.60, z + 1.38),
                    0.07, m["lamp"])
        self._pendant(room, cx, cy, z)

    def _furnish_kitchen(self, room):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.room_focus[room["id"]] = (cx, cy, z + 1.0)
        cw = min(3.4, w - 0.5)
        counter_y = y1 - 0.34
        self.box("Furn_Kitchen_Counter_" + room["id"], (cx, counter_y, z + 0.46),
                 (cw, 0.62, 0.88), m["plaster"], 0.02)
        self.box("Furn_Kitchen_Top_" + room["id"], (cx, counter_y, z + 0.92),
                 (cw + 0.06, 0.70, 0.07), m["counter"], 0.012)
        for i in range(int(cw / 0.6)):
            xx = cx - cw / 2 + (i + 0.5) * cw / max(1, int(cw / 0.6))
            self.box("Furn_Kitchen_Door_%s_%d" % (room["id"], i),
                     (xx, counter_y - 0.32, z + 0.46), (cw / max(1, int(cw / 0.6)) * 0.9, 0.03, 0.78),
                     m["wood"], 0.006)
        self.box("Furn_Kitchen_Sink_" + room["id"], (cx - cw * 0.16, counter_y, z + 0.96),
                 (0.55, 0.38, 0.04), m["metal"], 0.006)
        self.cyl("Furn_Kitchen_Faucet_" + room["id"], (cx - cw * 0.16, counter_y + 0.14, z + 1.12),
                 0.022, 0.30, m["metal"], 10)
        for i in range(2):
            self.cyl("Furn_Kitchen_Burner_%s_%d" % (room["id"], i),
                     (cx + cw * 0.18, counter_y - 0.12 + i * 0.24, z + 0.98),
                     0.11, 0.015, m["metal_dark"], 14)
        self.box("Furn_Kitchen_Upper_" + room["id"], (cx, y1 - 0.14, z + 1.85),
                 (cw * 0.7, 0.32, 0.70), m["wood_light"], 0.02)
        self.box("Furn_Kitchen_Fridge_" + room["id"], (x1 - 0.38, y1 - 0.40, z + 0.95),
                 (0.65, 0.65, 1.85), m["metal"], 0.03)
        self.box("Furn_Kitchen_Backsplash_" + room["id"], (cx, counter_y + 0.31, z + 1.32),
                 (cw, 0.05, 0.66), m["tile"], 0.005)
        self.box("Furn_Kitchen_Hood_" + room["id"], (cx + cw * 0.18, counter_y - 0.02, z + 2.00),
                 (0.72, 0.48, 0.26), m["metal"], 0.020)
        self.cyl("Furn_Kitchen_Hood_Duct_" + room["id"],
                 (cx + cw * 0.18, counter_y - 0.02, z + 2.18),
                 0.10, 0.34, m["metal_dark"], 10)
        for k in range(2):
            self.box("Furn_Kitchen_Shelf_%s_%d" % (room["id"], k),
                     (x0 + 0.55, y1 - 0.20, z + 1.55 + k * 0.38),
                     (min(1.0, w * 0.35), 0.26, 0.05), m["wood"], 0.005)
        if d > 3.4 and w > 3.4:
            ix, iy = cx, (y0 + cy) / 2
            self.box("Furn_Kitchen_Island_" + room["id"], (ix, iy, z + 0.47),
                     (min(1.8, w - 1.2), 0.90, 0.90), m["wood"], 0.03)
            self.box("Furn_Kitchen_Island_Top_" + room["id"], (ix, iy, z + 0.95),
                     (min(1.95, w - 1.0), 1.02, 0.07), m["counter"], 0.012)
            for i in range(2):
                self.cyl("Furn_Kitchen_Stool_%s_%d" % (room["id"], i),
                         (ix - 0.35 + i * 0.70, iy - 0.75, z + 0.32),
                         0.19, 0.08, m["wood_dark"], 14)
            self._pendant(room, ix, iy, z)
        else:
            self._pendant(room, cx, cy, z)

    def _furnish_dining(self, room):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.room_focus[room["id"]] = (cx, cy, z + 1.0)
        tw = min(2.2, w - 1.1)
        td = min(1.0, d - 1.2)
        self.box("Furn_Dining_Table_" + room["id"], (cx, cy, z + 0.75),
                 (tw, td, 0.09), m["wood"], 0.02)
        for sx in (-tw / 2 + 0.12, tw / 2 - 0.12):
            for sy in (-td / 2 + 0.10, td / 2 - 0.10):
                self.box("Furn_Dining_Leg_%s_%s_%s" % (room["id"], round(sx, 2), round(sy, 2)),
                         (cx + sx, cy + sy, z + 0.37), (0.08, 0.08, 0.72),
                         m["wood_dark"], 0.01)
        chair_w = min(0.46, tw / 3.2)
        for sy in (-1, 1):
            for i in range(3):
                xx = cx + (i - 1) * (tw / 3.0)
                yy = cy + sy * (td / 2 + 0.30)
                self.box("Furn_Dining_Chair_%s_%s_%d" % (room["id"], sy, i),
                         (xx, yy, z + 0.44), (chair_w, chair_w, 0.08),
                         m["fabric"], 0.02)
                self.box("Furn_Dining_Back_%s_%s_%d" % (room["id"], sy, i),
                         (xx, yy + sy * 0.20, z + 0.76), (chair_w, 0.07, 0.56),
                         m["wood"], 0.02)
        self.box("Furn_Dining_Sideboard_" + room["id"], (cx, y1 - 0.28, z + 0.45),
                 (min(2.2, w - 0.8), 0.40, 0.85), m["wood"], 0.02)
        self._pendant(room, cx, cy, z)

    def _furnish_bedroom(self, room):
        self._bed_set(room, master=False)

    def _furnish_master(self, room):
        self._bed_set(room, master=True)

    def _bed_set(self, room, master=False):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.room_focus[room["id"]] = (cx, cy, z + 1.0)
        scale = 1.0 if master else 0.9
        bed_w = min(1.85 * scale, max(0.90, d - 1.5))
        bed_l = min(2.10 * scale, max(1.35, w - 1.4))
        left_open = not self._has_window(room, "y", x0)
        right_open = not self._has_window(room, "y", x1)
        if left_open or right_open:
            if left_open:
                head_x, head_left = x0 + 0.16, True
            else:
                head_x, head_left = x1 - 0.16, False
            bed_cx = head_x + (bed_l / 2 + 0.08) * (1 if head_left else -1)
            self.box("Furn_Bed_Frame_" + room["id"], (bed_cx, cy, z + 0.30),
                     (bed_l, bed_w + 0.10, 0.36), m["wood_dark"], 0.03)
            self.box("Furn_Bed_Mattress_" + room["id"], (bed_cx, cy, z + 0.60),
                     (bed_l - 0.10, bed_w, 0.26), m["white"], 0.04)
            self.box("Furn_Bed_Duvet_" + room["id"], (bed_cx + (0.20 if head_left else -0.20),
                                                     cy, z + 0.80),
                     (bed_l * 0.62, bed_w, 0.09), m["fabric"], 0.02)
            self.box("Furn_Bed_Head_" + room["id"], (head_x, cy, z + 0.86),
                     (0.14, bed_w + 0.20, 1.05), m["headboard"], 0.03)
            self.box("Furn_Bed_HeadArt_" + room["id"],
                     (head_x + (0.12 if head_left else -0.12), cy, z + 1.85),
                     (0.05, bed_w * 0.72, 0.52), m["art"], 0.010)
            for sy in (-1, 1):
                ny = cy + sy * (bed_w / 2 + 0.38)
                if y0 + 0.20 < ny < y1 - 0.20:
                    self.box("Furn_Bed_Night_%s_%s" % (room["id"], sy),
                             (head_x + (0.35 if head_left else -0.35), ny, z + 0.28),
                             (0.42, 0.42, 0.48), m["wood"], 0.02)
                    self.cyl("Furn_Bed_Lamp_%s_%s" % (room["id"], sy),
                             (head_x + (0.35 if head_left else -0.35), ny, z + 0.60),
                             0.10, 0.22, m["lamp"], 12)
            wardrobe_x = x1 - 0.30 if head_left else x0 + 0.30
            if w > 3.3:
                self.box("Furn_Bed_Wardrobe_" + room["id"], (wardrobe_x, cy, z + 1.10),
                         (0.48, min(2.0, d - 0.8), 2.15), m["wardrobe"], 0.02)
        else:
            bed_d = min(2.10 * scale, max(1.15, d - 1.3))
            bed_cx = cx
            bed_cy = y1 - bed_d / 2 - 0.10
            self.box("Furn_Bed_Frame_" + room["id"], (bed_cx, bed_cy, z + 0.30),
                     (bed_w, bed_d, 0.36), m["wood_dark"], 0.03)
            self.box("Furn_Bed_Mattress_" + room["id"], (bed_cx, bed_cy, z + 0.60),
                     (bed_w - 0.06, bed_d - 0.10, 0.26), m["white"], 0.04)
            self.box("Furn_Bed_Duvet_" + room["id"], (bed_cx, bed_cy - 0.25, z + 0.80),
                     (bed_w, bed_d * 0.60, 0.09), m["fabric"], 0.02)
            self.box("Furn_Bed_Head_" + room["id"], (bed_cx, y1 - 0.16, z + 0.86),
                     (bed_w + 0.18, 0.14, 1.05), m["headboard"], 0.03)
            self.box("Furn_Bed_HeadArt_" + room["id"],
                     (bed_cx, y1 - 0.16, z + 1.85),
                     (bed_w * 0.72, 0.05, 0.52), m["art"], 0.010)
            for sx in (-1, 1):
                nx = bed_cx + sx * (bed_w / 2 + 0.36)
                if x0 + 0.20 < nx < x1 - 0.20:
                    self.box("Furn_Bed_Night_%s_%s" % (room["id"], sx),
                             (nx, y1 - 0.45, z + 0.28), (0.42, 0.42, 0.48),
                             m["wood"], 0.02)
                    self.cyl("Furn_Bed_Lamp_%s_%s" % (room["id"], sx),
                             (nx, y1 - 0.45, z + 0.60), 0.10, 0.22, m["lamp"], 12)
            if w > 3.3:
                self.box("Furn_Bed_Wardrobe_" + room["id"], (x1 - 0.30, cy, z + 1.10),
                         (0.48, min(1.9, d - 0.9), 2.15), m["wardrobe"], 0.02)
        self.box("Furn_Bed_Rug_" + room["id"], (cx, cy, z + 0.018),
                 (min(2.7, w - 0.7), min(1.7, d - 0.7), 0.02), m["fabric_light"], 0.004)
        self.box("Furn_Bed_Art_" + room["id"], (x0 + 0.14, cy, z + 2.05),
                 (0.05, min(1.2, d - 1.6), 0.7), m["art"], 0.01)
        for coord, axis in ((x0, "y"), (x1, "y"), (y0, "x"), (y1, "x")):
            if not self._has_window(room, axis, coord):
                continue
            inward = 0.16 if coord < ((x0 + x1) / 2.0 if axis == "y"
                                      else (y0 + y1) / 2.0) else -0.16
            for side in (-1, 1):
                if axis == "y":
                    self.box("Furn_Bed_Curtain_%s_%s_%s"
                             % (room["id"], round(coord, 1), side),
                             (coord + inward, cy + side * min(0.9, (d - 0.8) / 2.0),
                              z + 1.55), (0.05, 0.36, 1.85), m["fabric_light"], 0.008)
                else:
                    self.box("Furn_Bed_Curtain_%s_%s_%s"
                             % (room["id"], round(coord, 1), side),
                             (cx + side * min(1.0, (w - 0.8) / 2.0), coord + inward,
                              z + 1.55), (0.36, 0.05, 1.85), m["fabric_light"], 0.008)
        self.box("Furn_Bed_Bench_" + room["id"], (cx, y0 + 0.55, z + 0.26),
                 (min(1.4, w - 1.0), 0.40, 0.44), m["fabric"], 0.03)
        self._plant(room, x1 - 0.40, y0 + 0.45, z, 0.9)
        self._pendant(room, cx, cy, z)

    def _furnish_walkin(self, room):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.room_focus[room["id"]] = (cx, cy, z + 1.05)
        self.box("Furn_Walkin_Shelf_" + room["id"], (x0 + 0.28, cy, z + 1.15),
                 (0.46, min(2.2, d - 0.6), 2.10), m["wardrobe"], 0.02)
        self.box("Furn_Walkin_Island_" + room["id"], (cx, cy, z + 0.48),
                 (min(1.2, w - 1.2), min(0.7, d - 1.4), 0.90), m["wood"], 0.02)
        self.box("Furn_Walkin_Mirror_" + room["id"], (x1 - 0.14, cy, z + 1.45),
                 (0.04, min(0.9, d - 1.2), 1.6), m["mirror"], 0.004)
        self._pendant(room, cx, cy, z)

    def _furnish_bath(self, room):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.room_focus[room["id"]] = (cx, cy, z + 1.05)
        self.box("Furn_Bath_Shower_" + room["id"], (cx, y0 + 0.75, z + 0.04),
                 (max(0.7, w - 0.35), 1.25, 0.07), m["tile"], 0.012)
        self.box("Furn_Bath_Shower_Glass_" + room["id"], (cx, y0 + 1.42, z + 1.05),
                 (max(0.7, w - 0.30), 0.03, 2.0), self.glass_mat, 0.0)
        self.cyl("Furn_Bath_Shower_Head_" + room["id"], (cx + w * 0.28, y0 + 1.30, z + 2.05),
                 0.03, 0.42, m["metal"], 8)
        self.box("Furn_Bath_Toilet_" + room["id"], (cx, cy + 0.10, z + 0.26),
                 (0.42, 0.62, 0.45), m["white"], 0.03)
        self.cyl("Furn_Bath_Toilet_Seat_" + room["id"], (cx, cy + 0.02, z + 0.52),
                 0.23, 0.07, m["white"], 16)
        self.box("Furn_Bath_Vanity_" + room["id"], (cx, y1 - 0.50, z + 0.45),
                 (max(0.7, min(1.6, w - 0.5)), 0.55, 0.85), m["wardrobe"], 0.02)
        self.box("Furn_Bath_Sink_" + room["id"], (cx, y1 - 0.50, z + 0.90),
                 (max(0.55, min(1.3, w - 0.7)), 0.42, 0.07), m["marble"], 0.012)
        self.cyl("Furn_Bath_Faucet_" + room["id"], (cx, y1 - 0.62, z + 1.10),
                 0.02, 0.28, m["metal"], 8)
        self.box("Furn_Bath_Mirror_" + room["id"], (cx, y1 - 0.14, z + 1.55),
                 (max(0.6, min(1.2, w - 0.6)), 0.04, 0.85), m["mirror"], 0.004)
        self.cyl("Furn_Bath_Towel_" + room["id"], (x0 + 0.20, cy + 0.35, z + 1.25),
                 0.025, 0.80, m["metal"], 8, rot=(0, math.radians(90), 0))
        self.box("Furn_Bath_Mat_" + room["id"], (cx, y0 + 1.55, z + 0.03),
                 (max(0.7, min(1.2, w - 0.5)), 0.55, 0.03), m["fabric_light"], 0.004)
        self.sphere("Furn_Bath_Light_" + room["id"], (cx, cy + 0.5, z + self.floor_h - 0.08),
                    0.08, m["lamp"])

    def _furnish_kitchenette(self, room):
        self._furnish_kitchen(room)

    def _furnish_study(self, room):
        m = self.mats
        x0, y0, x1, y1, cx, cy, w, d = self._room_geom(room)
        z = room["center"][2]
        self.room_focus[room["id"]] = (cx, y1 - 0.55, z + 1.05)
        desk_w = min(1.8, w - 0.7)
        self.box("Furn_Study_Desk_" + room["id"], (cx, y1 - 0.40, z + 0.75),
                 (desk_w, 0.66, 0.08), m["wood"], 0.02)
        for sx in (-desk_w / 2 + 0.10, desk_w / 2 - 0.10):
            self.box("Furn_Study_Leg_%s_%s" % (room["id"], sx),
                     (cx + sx, y1 - 0.40, z + 0.36), (0.07, 0.56, 0.72),
                     m["metal_dark"], 0.01)
        self.box("Furn_Study_Chair_" + room["id"], (cx, y1 - 0.95, z + 0.46),
                 (0.50, 0.50, 0.10), m["fabric"], 0.02)
        self.box("Furn_Study_Monitor_" + room["id"], (cx, y1 - 0.60, z + 1.18),
                 (0.75, 0.05, 0.48), m["screen"], 0.008)
        self.box("Furn_Study_Shelf_" + room["id"], (x1 - 0.28, cy, z + 1.10),
                 (0.40, min(1.5, d - 0.7), 2.05), m["wood"], 0.02)
        for i in range(4):
            self.box("Furn_Study_Book_%s_%d" % (room["id"], i),
                     (x1 - 0.46, cy - 0.45 + i * 0.22, z + 1.35),
                     (0.06, 0.16, 0.30), m["accent"], 0.006)
        self._plant(room, x0 + 0.40, y0 + 0.45, z, 0.9)
        self._pendant(room, cx, cy, z)

    _furnish_pantry = _furnish_generic
    _furnish_laundry = _furnish_generic
    _furnish_storage = _furnish_generic

    def _plant(self, room, x, y, z, scale=1.0):
        m = self.mats
        prefix = "Furn_Plant_%s_%s_%s" % (room["id"], round(x, 2), round(y, 2))
        self.cyl(prefix + "_Pot", (x, y, z + 0.24 * scale),
                 0.22 * scale, 0.46 * scale, m["concrete"], 16)
        for i in range(5):
            a = self.rng.uniform(0, math.tau)
            r = self.rng.uniform(0.07, 0.26) * scale
            self.sphere(prefix + "_Leaf_%d" % i,
                        (x + math.cos(a) * r, y + math.sin(a) * r,
                         z + (0.66 + i * 0.14) * scale),
                        (0.24 - i * 0.02) * scale,
                        m["foliage"] if i % 2 else m["foliage2"])

    def _pendant(self, room, x, y, z):
        m = self.mats
        prefix = "Furn_Pendant_%s" % room["id"]
        top = z + self.floor_h - 0.05
        self.cyl(prefix + "_Cable", (x, y, top - 0.28), 0.012, 0.52, m["metal_dark"], 8)
        self.cone(prefix + "_Shade", (x, y, top - 0.60), 0.06, 0.26, 0.22, m["birch"], 18)
        self.sphere(prefix + "_Bulb", (x, y, top - 0.74), 0.09, m["lamp"], 12)

    # ---------------------------------------------------------------- garden
    def build_landscape(self):
        m = self.mats
        r = self.site_r
        # Tall trees stay to the sides and rear so they never block the hero
        # camera orbit; the front yard is kept low with shrubs and lighting.
        tree_pts = [(-r * 0.78, r * 0.34, 0.95), (-r * 0.66, r * 0.64, 0.85),
                    (r * 0.78, r * 0.36, 1.00), (r * 0.66, r * 0.66, 0.90),
                    (-r * 0.22, r * 0.84, 0.85), (r * 0.30, r * 0.82, 0.95)]
        for i, (x, y, s) in enumerate(tree_pts):
            self.cyl("Birch_Batang_%d" % i, (x, y, 0.90 * s), 0.10 * s, 1.80 * s,
                     m["birch"], 12)
            for j in range(4):
                self.sphere("Birch_Mahkota_%d_%d" % (i, j),
                            (x + self.rng.uniform(-0.35, 0.35),
                             y + self.rng.uniform(-0.35, 0.35),
                             2.02 * s + j * 0.40 * s),
                            (0.70 - j * 0.10) * s,
                            m["foliage"] if j % 2 else m["foliage2"])
        for i in range(16):
            a = self.rng.uniform(0, math.tau)
            rad = self.rng.uniform(r * 0.62, r * 0.94)
            x, y = math.cos(a) * rad, math.sin(a) * rad
            if abs(x) < self.width / 2 + 0.8 and abs(y) < self.depth / 2 + 0.8:
                continue
            self.sphere("Semak_%d" % i, (x, y, 0.28),
                        self.rng.uniform(0.22, 0.42), m["foliage"] if i % 2 else m["foliage2"])
        for i in range(9):
            a = self.rng.uniform(0, math.tau)
            rad = self.rng.uniform(r * 0.70, r * 0.95)
            self.sphere("Batu_Taman_%d" % i, (math.cos(a) * rad, math.sin(a) * rad, 0.10),
                        self.rng.uniform(0.12, 0.26), m["gravel"])
        path_x = self.plan["rooms"][0]["center"][0]
        entry = self.opening_by_id.get(self.plan.get("entry"))
        if entry:
            path_x = entry["center"]
        self.box("Jalur_Masuk", (path_x, -self.depth / 2 - 3.2, 0.03),
                 (1.35, 4.2, 0.06), m["path"], 0.02)
        for i in range(5):
            self.box("Jalur_Batu_%d" % i, (path_x + (0.55 if i % 2 else -0.45),
                                          -self.depth / 2 - 1.6 - i * 0.75, 0.07),
                     (0.85, 0.5, 0.05), m["stone"], 0.01)
        for i, (x, y) in enumerate([(-r * 0.52, -r * 0.60), (r * 0.52, -r * 0.58),
                                    (-r * 0.56, r * 0.58), (r * 0.56, r * 0.60)]):
            self.cyl("Lampu_Taman_%d" % i, (x, y, 0.36), 0.06, 0.68, m["metal_dark"], 10)
            self.sphere("Lampu_Taman_Cahaya_%d" % i, (x, y, 0.74), 0.10, m["lamp"])
        self._fence(r)

    def _fence(self, r):
        m = self.mats
        for side in (-1, 1):
            for i in range(6):
                x = -r * 0.72 + i * r * 0.28
                y = side * (r * 0.62)
                self.box("Pagar_Tiang_%s_%d" % (side, i), (x, y, 0.45),
                         (0.09, 0.09, 0.90), m["wood_dark"], 0.01)
                if i < 5:
                    self.box("Pagar_Bilah_%s_%d" % (side, i), (x + r * 0.14, y, 0.45),
                             (r * 0.28 - 0.09, 0.04, 0.78), m["wood"], 0.008)

    # ------------------------------------------------- structural expression
    def build_structure_frames(self):
        m = self.mats
        W, D = self.width, self.depth
        hx, hy = W / 2.0, D / 2.0
        steel = self.style_name in ("industrial", "futuristic")
        top = floorplan.base_z(self.floors - 1) + self.floor_h
        if steel:
            mat = m["metal_dark"]
            # Exposed steel frame kept in the wall plane so it frames the shell
            # without dropping columns into the middle of rooms.
            for fl in range(self.floors):
                z0 = floorplan.base_z(fl)
                zc = z0 + self.floor_h / 2.0
                for x in (-hx, hx):
                    for y in (-hy, hy):
                        self.box("Dinding_Kolom_%02d_%s_%s"
                                 % (fl, round(x, 1), round(y, 1)), (x, y, zc),
                                 (0.22, 0.22, self.floor_h), mat, 0.010)
                zb = z0 + self.floor_h - 0.16
                self.box("Dinding_Balok_%02d_D" % fl, (0, -hy, zb),
                         (W, 0.18, 0.26), mat, 0.008)
                self.box("Dinding_Balok_%02d_B" % fl, (0, hy, zb),
                         (W, 0.18, 0.26), mat, 0.008)
                self.box("Dinding_Balok_%02d_K" % fl, (-hx, 0, zb),
                         (0.18, D, 0.26), mat, 0.008)
                self.box("Dinding_Balok_%02d_R" % fl, (hx, 0, zb),
                         (0.18, D, 0.26), mat, 0.008)
        # expressed corner fins outside the facade (all styles)
        fin = m["metal_dark"] if steel else m["wood_dark"]
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.box("Dinding_Sirip_%s_%s" % (sx, sy),
                         (sx * (hx + 0.03), sy * (hy + 0.03),
                          (self.ground_z + top) / 2.0),
                         (0.16, 0.16, top - self.ground_z), fin, 0.012)

    def build_facade_details(self):
        m = self.mats
        W, D = self.width, self.depth
        hx, hy = W / 2.0, D / 2.0
        top = floorplan.base_z(self.floors - 1) + self.floor_h
        # stone plinth wrapping the base
        self.box("Dinding_Plinth_D", (0, -hy - 0.04, self.ground_z + 0.10),
                 (W + 0.30, 0.11, 0.24), m["stone"], 0.008)
        self.box("Dinding_Plinth_B", (0, hy + 0.04, self.ground_z + 0.10),
                 (W + 0.30, 0.11, 0.24), m["stone"], 0.008)
        self.box("Dinding_Plinth_K", (-hx - 0.04, 0, self.ground_z + 0.10),
                 (0.11, D + 0.30, 0.24), m["stone"], 0.008)
        self.box("Dinding_Plinth_R", (hx + 0.04, 0, self.ground_z + 0.10),
                 (0.11, D + 0.30, 0.24), m["stone"], 0.008)
        # floor-line spandrel bands
        band = m["concrete"] if self.style_name == "industrial" else m["wood_dark"]
        for fl in range(1, self.floors):
            z = floorplan.base_z(fl) - 0.06
            self.box("Dinding_Band_%02d_D" % fl, (0, -hy - 0.02, z),
                     (W + 0.26, 0.07, 0.20), band, 0.006)
            self.box("Dinding_Band_%02d_B" % fl, (0, hy + 0.02, z),
                     (W + 0.26, 0.07, 0.20), band, 0.006)
            self.box("Dinding_Band_%02d_K" % fl, (-hx - 0.02, 0, z),
                     (0.07, D + 0.26, 0.20), band, 0.006)
            self.box("Dinding_Band_%02d_R" % fl, (hx + 0.02, 0, z),
                     (0.07, D + 0.26, 0.20), band, 0.006)
        # rainwater downpipes
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.cyl("Atap_Downpipe_%s_%s" % (sx, sy),
                         (sx * (hx + 0.12), sy * (hy + 0.12),
                          (self.ground_z + top) / 2.0),
                         0.055, top - self.ground_z, m["metal_dark"], 10)
        # entry sconces, canopy light and address plaque
        op, foyer = self._foyer_entry()
        if op:
            ex = op["center"]
            fy = -hy
            for sx in (-1, 1):
                self.box("Dinding_Sconce_%s" % sx,
                         (ex + sx * 1.05, fy - 0.12, self.ground_z + 1.95),
                         (0.10, 0.13, 0.24), m["metal_dark"], 0.010)
                self.sphere("Lampu_Sconce_Cahaya_%s" % sx,
                            (ex + sx * 1.05, fy - 0.20, self.ground_z + 1.88),
                            0.06, m["lamp"])
            self.box("Dinding_Plakat_Nama", (ex + 1.55, fy - 0.07, self.ground_z + 1.45),
                     (0.52, 0.06, 0.30), m["wood_dark"], 0.010)
        # timber slat cladding accent for warm palettes
        if self.style_name in ("modern", "minimal", "scandi", "tropical"):
            x0 = -hx + 0.7
            for i in range(8):
                self.box("Dinding_Kisi_%d" % i,
                         (x0 + i * 0.16, -hy - 0.06, self.ground_z + 1.35),
                         (0.07, 0.07, 2.2), m["wood_dark"], 0.005)

    def build_services(self):
        m = self.mats
        hx, hy = self.width / 2.0, self.depth / 2.0
        top = floorplan.base_z(self.floors - 1) + self.floor_h
        # split AC condensers on the service side
        for fl in range(min(self.floors, 2)):
            z = floorplan.base_z(fl) + 1.15
            y = -1.2 + fl * 2.6
            self.box("Dinding_AC_%02d" % fl, (hx + 0.24, y, z),
                     (0.32, 0.85, 0.60), m["white"], 0.020)
            for i in range(4):
                self.box("Dinding_AC_Vent_%02d_%d" % (fl, i),
                         (hx + 0.41, y - 0.30 + i * 0.18, z),
                         (0.02, 0.06, 0.48), m["metal_dark"], 0.002)
            self.box("Dinding_AC_Bracket_%02d" % fl, (hx + 0.20, y, z - 0.38),
                     (0.34, 0.92, 0.05), m["metal_dark"], 0.006)
        # rooftop water tank + pump
        tx, ty = -hx + 1.3, hy - 1.3
        self.box("Atap_WaterTank_Frame", (tx, ty, top + 0.16),
                 (1.30, 1.30, 0.22), m["metal_dark"], 0.010)
        self.cyl("Atap_WaterTank", (tx, ty, top + 0.82), 0.55, 1.10, m["white"], 20)
        self.cyl("Atap_WaterTank_Cap", (tx, ty, top + 1.40), 0.30, 0.12, m["metal"], 16)
        self.cyl("Atap_WaterPump", (tx + 1.05, ty, top + 0.32), 0.18, 0.40,
                 m["metal"], 12)

    # ------------------------------------------------------- outdoor context
    def _parked_car(self, x, y, z):
        m = self.mats
        body = m["accent"]
        self.box("Jalur_Mobil_Badan", (x, y, z + 0.58), (1.82, 4.10, 0.62), body, 0.12)
        self.box("Jalur_Mobil_Kabin", (x, y - 0.15, z + 1.08), (1.62, 2.05, 0.56),
                 m["glass"], 0.10)
        self.box("Jalur_Mobil_Atap", (x, y - 0.15, z + 1.32), (1.50, 1.75, 0.06),
                 body, 0.04)
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.cyl("Jalur_Mobil_Roda_%s_%s" % (sx, sy),
                         (x + sx * 0.83, y + sy * 1.36, z + 0.31),
                         0.31, 0.22, m["metal_dark"], 16,
                         rot=(0, math.radians(90), 0))

    def build_carport_and_gate(self):
        m = self.mats
        hx, hy = self.width / 2.0, self.depth / 2.0
        z = self.ground_z
        op, _foyer = self._foyer_entry()
        ex = op["center"] if op else 0.0
        cx = ex - 4.6 if ex >= 0 else ex + 4.6
        cx = max(-self.site_r + 3.4, min(self.site_r - 3.4, cx))
        cy = -hy - 2.7
        # carport slab and roof
        self.box("Jalur_Carport_Lantai", (cx, cy, z - 0.10), (3.5, 5.4, 0.16),
                 m["path"], 0.02)
        self.box("Kanopi_Carport_Atap", (cx, cy, z + 2.55), (3.6, 5.5, 0.16),
                 m["concrete"], 0.02)
        self.box("Kanopi_Carport_Fascia", (cx, cy - 2.68, z + 2.40),
                 (3.6, 0.10, 0.30), m["wood_dark"], 0.01)
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.box("Kanopi_Carport_Tiang_%s_%s" % (sx, sy),
                         (cx + sx * 1.55, cy + sy * 2.45, z + 1.30),
                         (0.12, 0.12, 2.60), m["metal_dark"], 0.010)
        # driveway from gate to carport
        gate_y = cy - 3.4
        self.box("Jalur_Driveway", (cx, (gate_y + cy - 1.7) / 2.0, 0.015),
                 (3.6, abs(cy - 1.7 - gate_y), 0.06), m["path"], 0.02)
        self.box("Jalur_Trotoar_Masuk", (ex, (gate_y - hy) / 2.0, 0.02),
                 (1.30, abs(gate_y - hy), 0.06), m["stone"], 0.015)
        # boundary wall with a gate aligned to the driveway
        half = math.sqrt(max(0.0, self.site_r ** 2 - gate_y ** 2)) - 0.5
        half = max(3.2, min(half, self.width / 2.0 + 4.2))
        wall_h = 1.75
        gate = 1.9
        for side, (x0, x1) in enumerate(((-half, cx - gate), (cx + gate, half))):
            if x1 - x0 <= 0.3:
                continue
            self.box("Pagar_Dinding_%d" % side, ((x0 + x1) / 2.0, gate_y, z + wall_h / 2.0),
                     (x1 - x0, 0.18, wall_h), m["plaster"], 0.010)
            self.box("Pagar_Cap_%d" % side, ((x0 + x1) / 2.0, gate_y, z + wall_h + 0.05),
                     (x1 - x0, 0.26, 0.10), m["stone"], 0.008)
        for px in (cx - gate, cx + gate):
            self.box("Pagar_Pilar_Gerbang_%s" % round(px, 1),
                     (px, gate_y, z + 1.05), (0.38, 0.38, 2.10), m["stone"], 0.015)
            self.sphere("Pagar_Lampu_Gerbang_%s" % round(px, 1),
                        (px, gate_y - 0.24, z + 2.12), 0.10, m["lamp"])
        # slatted metal gate leaves
        for side in (-1, 1):
            gx = cx + side * gate / 2.0
            self.box("Pagar_Gerbang_Rangka_%s" % side, (gx, gate_y, z + 0.90),
                     (gate - 0.1, 0.06, 0.09), m["metal_dark"], 0.006)
            for i in range(6):
                self.box("Pagar_Gerbang_Bilah_%s_%d" % (side, i),
                         (gx + (i - 2.5) * 0.28, gate_y, z + 0.90),
                         (0.06, 0.05, 1.55), m["metal_dark"], 0.004)
        self.box("Pagar_Mailbox", (cx + gate + 0.75, gate_y - 0.12, z + 1.15),
                 (0.30, 0.24, 0.42), m["metal_dark"], 0.015)

    def build_pool(self):
        if self.style_name not in ("modern", "tropical", "futuristic", "minimal"):
            return
        if self.brief.get("pool") is False:
            return
        m = self.mats
        z = self.ground_z
        px = self.width / 2.0 + 3.0
        if px + 1.6 > self.site_r - 0.6:
            px = -px
        if abs(px) + 1.6 > self.site_r - 0.6:
            return
        py = 0.6
        self.box("Terasa_Kolam_Basin", (px, py, z - 0.28), (2.8, 5.2, 0.56),
                 m["concrete"], 0.02)
        self.box("Terasa_Kolam_Air", (px, py, z + 0.03), (2.45, 4.85, 0.10),
                 m["water"], 0.0)
        for sx in (-1, 1):
            self.box("Terasa_Kolam_Coping_X_%s" % sx,
                     (px + sx * 1.46, py, z + 0.10), (0.16, 5.4, 0.10),
                     m["stone"], 0.008)
        for sy in (-1, 1):
            self.box("Terasa_Kolam_Coping_Y_%s" % sy,
                     (px, py + sy * 2.66, z + 0.10), (2.8, 0.16, 0.10),
                     m["stone"], 0.008)
        for i in range(3):
            self.box("Terasa_Kolam_Tangga_%d" % i,
                     (px - 0.75 + i * 0.28, py + 2.15, z - 0.10 - i * 0.12),
                     (0.30, 0.9, 0.20), m["tile"], 0.010)
        self.box("Terasa_Kolam_Dek", (px + (1.9 if px > 0 else -1.9), py, z - 0.05),
                 (1.6, 5.2, 0.10), m["deck"], 0.02)
        for sy in (-1.4, 1.4):
            self.box("Terasa_Kolam_Kursi_%s" % sy,
                     (px + (2.15 if px > 0 else -2.15), py + sy, z + 0.22),
                     (0.62, 1.30, 0.22), m["fabric"], 0.04)
        self.cyl("Terasa_Kolam_Payung", (px + (2.15 if px > 0 else -2.15), py, z + 1.30),
                 0.06, 2.40, m["metal_dark"], 10)
        self.cone("Terasa_Kolam_Payung_Atap", (px + (2.15 if px > 0 else -2.15), py, z + 2.45),
                  0.10, 1.30, 0.35, m["fabric_light"], 18)
        self.sphere("Terasa_Kolam_Lampu", (px, py - 2.35, z - 0.02), 0.10, m["lamp"])

    # ------------------------------------------------------------ ceiling
    def build_ceiling_lights(self):
        m = self.mats
        for room in self.rooms:
            if room["kind"] in ("corridor", "stair") or room["area"] < 5.0:
                continue
            x0, y0, x1, y1 = room["rect"]
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            base = floorplan.base_z(room["floor"])
            zc = base + self.floor_h - 0.07
            count = max(1, min(3, int(room["area"] / 7.0)))
            for i in range(count):
                t = (i + 1) / (count + 1)
                xx = x0 + t * (x1 - x0)
                self.sphere("Lampu_Downlight_%s_%d" % (room["id"], i),
                            (xx, cy, zc), 0.075, m["lamp"], 10)
            if room["kind"] in ("living", "family", "dining", "master"):
                self.box("Lampu_Cove_%s" % room["id"],
                         (cx, y0 + 0.22, zc + 0.02),
                         (max(0.6, x1 - x0 - 0.5), 0.06, 0.03), m["lamp"], 0.004)

    def build_style_accents(self):
        m = self.mats
        style = self.style_name
        top = floorplan.base_z(self.floors - 1) + self.floor_h
        fy = -self.depth / 2.0
        if style in ("modern", "minimal"):
            self.box("Dekor_Wood_Screen", (self.width / 2 - 1.4, fy - 0.06, 2.3),
                     (1.8, 0.08, 2.4), m["wood"], 0.02)
            for i in range(6):
                self.box("Dekor_Wood_Slat_%d" % i,
                         (self.width / 2 - 2.2 + i * 0.30, fy - 0.11, 2.3),
                         (0.07, 0.06, 2.4), m["wood_dark"], 0.006)
            self.box("Dekor_Cornice", (0, fy - 0.04, top - 0.12),
                     (self.width - 0.2, 0.10, 0.14), m["wood_dark"], 0.01)
        elif style == "futuristic":
            for floor in range(self.floors):
                z = floorplan.base_z(floor) + self.floor_h - 0.10
                for sy in (-1, 1):
                    self.box("Dekor_Neon_Y_%02d_%s" % (floor, sy),
                             (0, sy * (self.depth / 2 + 0.02), z),
                             (self.width - 0.4, 0.05, 0.05), m["neon"], 0.008)
            for sx in (-1, 1):
                self.box("Dekor_Neon_X_%s" % sx,
                         (sx * (self.width / 2 + 0.02), 0, top - 0.35),
                         (0.05, self.depth - 0.4, 0.06), m["neon"], 0.008)
            for i in range(4):
                self.box("Dekor_Fin_%d" % i,
                         (-self.width / 2 + 0.9 + i * 0.5, fy - 0.35, 2.5),
                         (0.08, 0.55, 3.2), m["metal_dark"], 0.008,
                         rot=(math.radians(-12), 0, 0))
        elif style == "industrial":
            for floor in range(self.floors):
                z = floorplan.base_z(floor) + self.floor_h - 0.22
                for i in range(4):
                    x = -self.width / 2 + (i + 0.5) * self.width / 4
                    self.box("Dekor_Beam_%02d_%d" % (floor, i), (x, fy - 0.05, z),
                             (0.16, 0.16, 0.26), m["metal_dark"], 0.01)
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        self.box("Dekor_Column_%02d_%s_%s" % (floor, sx, sy),
                                 (sx * (self.width / 2 + 0.05), sy * (self.depth / 2 + 0.05),
                                  floorplan.base_z(floor) + self.floor_h / 2),
                                 (0.16, 0.16, self.floor_h), m["metal_dark"], 0.01)
        elif style == "tropical":
            for i in range(8):
                self.box("Dekor_Louver_%d" % i,
                         (-1.2 + i * 0.32, fy - 0.12, 2.2),
                         (0.06, 0.10, 1.6), m["wood_dark"], 0.006,
                         rot=(math.radians(28), 0, 0))
            for i in range(3):
                self.cyl("Dekor_Column_%d" % i,
                         (-2.0 + i * 2.0, fy - 0.55, 1.35),
                         0.11, 2.55, m["wood_dark"], 14)
        elif style == "classic":
            for sx in (-1, 1):
                self.cyl("Dekor_Classic_Column_%s" % sx,
                         (sx * 2.0, fy - 0.55, 1.30), 0.13, 2.45, m["white"], 18)
                self.box("Dekor_Classic_Cap_%s" % sx,
                         (sx * 2.0, fy - 0.55, 2.56), (0.40, 0.40, 0.16),
                         m["white"], 0.02)
            self.box("Dekor_Classic_Cornice", (0, fy - 0.06, top - 0.16),
                     (self.width - 0.1, 0.16, 0.22), m["white"], 0.02)

    # --------------------------------------------------------------- assembly
    def build_all(self):
        self.build_site()
        self.build_slabs()
        self.build_floor_finish()
        self.build_walls()
        self.build_structure_frames()
        self.build_stairs()
        self.build_roof()
        self.build_facade_details()
        self.build_services()
        self.build_entrance()
        self.build_terrace()
        self.build_balcony()
        self.build_room_furniture()
        self.build_ceiling_lights()
        self.build_landscape()
        self.build_pool()
        self.build_carport_and_gate()
        self.build_style_accents()
        return [], self.summary(), self.rooms

    # ------------------------------------------------------------ animation
    def _clamp_fcurves(self, obj):
        action = obj.animation_data.action if obj.animation_data else None
        if action is None:
            return
        curves = None
        try:
            legacy = getattr(action, "fcurves", None)
            if legacy is not None and len(legacy) > 0:
                curves = legacy
        except (AttributeError, RuntimeError, TypeError):
            curves = None
        if curves is None:
            for layer in getattr(action, "layers", []):
                for strip in layer.strips:
                    for bag in getattr(strip, "channelbags", []):
                        curves = list(curves or []) + list(bag.fcurves)
        for fc in curves or []:
            fc.extrapolation = "CONSTANT"
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"

    def _phase_for_object(self, name):
        if name.startswith(("Site_", "Fondasi_", "Lantai_")):
            return "foundation"
        if name.startswith(("Dinding_", "Sekat_")):
            return "structure"
        if name.startswith(("Atap_", "Balkon_", "Terasa_", "Jalur_", "Kanopi_",
                            "Plafon_", "Pagar_")):
            return "shell"
        if name.startswith(("Jendela_", "WIN_", "Pintu_", "ENT_", "Tangga_")):
            return "openings"
        if name.startswith(("Birch_", "Semak_", "Batu_Taman", "Lampu_Taman")):
            return "landscape"
        return "interior"

    def animate_construction(self, phases, fps):
        rng = random.Random(self.seed + 991)
        by = {p["key"]: p for p in phases}
        reveal = by["reveal"]
        for obj in self.collection.objects:
            name = obj.name
            key = self._phase_for_object(name)
            phase = by.get(key, by.get("interior", reveal))
            front = ("Depan" in name or name.startswith(("Pintu_Masuk", "Kanopi_",
                                                          "Terasa_", "Balkon_", "Jalur_")))
            if front:
                f0 = reveal["start_frame"] + rng.randint(0, max(1, int(0.30 * fps)))
                f1 = min(f0 + int(1.20 * fps), reveal["end_frame"])
                drop = 0.8
                kind = "thud"
            else:
                f0 = phase["start_frame"] + rng.randint(0, max(1, int(0.28 * fps)))
                f1 = min(f0 + int(0.55 * fps), phase["end_frame"])
                drop = 1.2 if key in ("foundation", "structure", "shell") else 0.9
                kind = "thud" if key in ("foundation", "structure", "shell") else "click"
            f1 = max(f1, f0 + 1)
            base = obj.location.copy()
            obj.scale = (0.001, 0.001, 0.001)
            obj.location.z = base.z + drop
            obj.keyframe_insert(data_path="scale", frame=f0)
            obj.keyframe_insert(data_path="location", frame=f0)
            obj.scale = (1.0, 1.0, 1.0)
            obj.location = base
            obj.keyframe_insert(data_path="scale", frame=f1)
            obj.keyframe_insert(data_path="location", frame=f1)
            self._clamp_fcurves(obj)
            self.events.append({
                "object": name, "phase": key, "kind": kind,
                "frame": f0, "end_frame": f1,
                "strength": round(rng.uniform(0.45, 1.0), 3),
            })
        return self.events

    # ---------------------------------------------------------------- summary
    def summary(self):
        brief_area = self.brief.get("area_m2")
        plan_summary = floorplan.summarize(self.plan)
        return {
            "style": self.style_name,
            "concept": self.brief.get("concept", self.style_name),
            "seed": self.seed,
            "mode": "concept",
            "area_m2": float(brief_area) if brief_area else self.plan["total_area"],
            "footprint_m2": self.plan["footprint_area"],
            "built_area_m2": self.plan["total_area"],
            "usable_area_m2": self.plan["usable_area"],
            "efficiency": self.plan["efficiency"],
            "width_m": self.width,
            "depth_m": self.depth,
            "floors": self.floors,
            "bedrooms": self.plan["bedrooms"],
            "bathrooms": self.plan["bathrooms"],
            "rooms": [{"key": r["id"], "name": r["name"], "floor": r["floor"] + 1,
                       "zone": r["zone"], "area_m2": r["area"],
                       "size_m": [r["width"], r["depth"]]} for r in self.rooms],
            "room_count": len([r for r in self.rooms if r["kind"] != "corridor"]),
            "roof": self.plan["roof"],
            "features": [
                "zoning public / private / service",
                "central corridor + aligned stair core",
                "master suite with walk-in closet and en-suite bathroom",
                "open-plan cased openings between social spaces",
                "function-sized windows and doors, 100% daylight in habitable rooms",
                "structural columns, floor bands and expressed facade fins",
                "carport, driveway, boundary wall and slatted gate",
                "landscape, pool and rooftop services where the lot allows",
                "furniture, curtains and lighting scaled per room",
                "parametric %d-storey %s house" % (self.floors, self.style_name),
                "full construction timelapse",
                "360-degree exterior orbit",
                "room-by-room walkthrough",
                "floor-plan and schedule presentation sheet",
            ],
            "connections": self.plan.get("connections", []),
            "daylight_ratio": self.plan.get("daylight_ratio", 0.0),
            "has_master_suite": self.plan.get("has_master_suite", False),
            "schedule": self.plan["schedule"],
            "plan": self.plan,
            "plan_summary": plan_summary,
            "object_count": len(self.collection.objects),
        }
