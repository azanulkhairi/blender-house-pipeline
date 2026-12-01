"""Full enclosed 2-storey Scandinavian house with individually furnished rooms."""

import math
import random

import bpy

from materials import build_material_set, make_solid, set_emission


class ArchitectHouse:
    def __init__(self, seed, style_cfg, fps):
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.style = style_cfg
        self.fps = int(fps)
        self.mats = build_material_set(style_cfg["palette"], self.seed)
        self.collection = bpy.data.collections.new("Rumah_Lengkap")
        bpy.context.scene.collection.children.link(self.collection)
        self.width = 8.6
        self.depth = 7.6
        self.wall_t = 0.18
        self.floor_h = 3.0
        self.slab_t = 0.20
        self.ground_z = 0.70
        self.upper_z = 3.90
        self.rooms = []
        self.events = []
        self.extra_materials()

    def extra_materials(self):
        m = self.mats
        m["birch"] = make_solid("MAT_Birch", (0.86, 0.85, 0.80, 1.0), roughness=0.78)
        m["roof"] = make_solid("MAT_RoofShingle", (0.20, 0.19, 0.19, 1.0), roughness=0.88)
        m["tile"] = make_solid("MAT_Tile", (0.86, 0.84, 0.79, 1.0), roughness=0.62)
        m["screen"] = make_solid("MAT_Screen", (0.03, 0.04, 0.05, 1.0), roughness=0.22)
        m["art"] = make_solid("MAT_Art", (0.62, 0.44, 0.32, 1.0), roughness=0.85)
        m["warm"] = make_solid("MAT_WarmAccent", (0.72, 0.48, 0.30, 1.0), roughness=0.80)

    def _link(self, obj):
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        self.collection.objects.link(obj)
        return obj

    def box(self, name, loc, dims, mat, bevel=0.025, rot=None):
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
            mod.width = min(bevel, min(dims) * 0.30)
            mod.segments = 2
            mod.affect = "EDGES"
            wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
            wn.keep_sharp = True
        return self._link(obj)

    def cyl(self, name, loc, radius, depth, mat, vertices=18, bevel=0.0):
        bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        if bevel > 0.0:
            mod = obj.modifiers.new("Bevel", "BEVEL")
            mod.width = bevel
            mod.segments = 2
        return self._link(obj)

    def sphere(self, name, loc, radius, mat, segments=12):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=8, radius=radius, location=loc)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        return self._link(obj)

    def cone(self, name, loc, r1, r2, depth, mat, vertices=14):
        bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=depth, location=loc)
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
        return self.box(name, (cx, cy, cz), (dx, dy, dz), mat, 0.012)

    def wall_x(self, name, y, x0, x1, z0, z1, openings, mat):
        cur = x0
        for a, b, lo, hi in sorted(openings):
            if a > cur:
                self.wallbox(name + "_p", (cur + a) / 2, y, (z0 + z1) / 2, a - cur, self.wall_t, z1 - z0, mat)
            if lo > z0:
                self.wallbox(name + "_s", (a + b) / 2, y, (z0 + lo) / 2, b - a, self.wall_t, lo - z0, mat)
            if hi < z1:
                self.wallbox(name + "_h", (a + b) / 2, y, (hi + z1) / 2, b - a, self.wall_t, z1 - hi, mat)
            cur = b
        if cur < x1:
            self.wallbox(name + "_e", (cur + x1) / 2, y, (z0 + z1) / 2, x1 - cur, self.wall_t, z1 - z0, mat)

    def wall_y(self, name, x, y0, y1, z0, z1, openings, mat):
        cur = y0
        for a, b, lo, hi in sorted(openings):
            if a > cur:
                self.wallbox(name + "_p", x, (cur + a) / 2, (z0 + z1) / 2, self.wall_t, a - cur, z1 - z0, mat)
            if lo > z0:
                self.wallbox(name + "_s", x, (a + b) / 2, (z0 + lo) / 2, self.wall_t, b - a, lo - z0, mat)
            if hi < z1:
                self.wallbox(name + "_h", x, (a + b) / 2, (hi + z1) / 2, self.wall_t, b - a, z1 - hi, mat)
            cur = b
        if cur < y1:
            self.wallbox(name + "_e", x, (cur + y1) / 2, (z0 + z1) / 2, self.wall_t, y1 - cur, z1 - z0, mat)

    def window_x(self, name, cx, y, z0, z1, w):
        m = self.mats
        zc = (z0 + z1) / 2
        h = z1 - z0
        self.box(name + "_kaca", (cx, y, zc), (w - 0.08, 0.025, h - 0.08), m["glass"], 0.0)
        for zz in (z0, z1):
            self.box(name + "_bingkai", (cx, y, zz), (w, 0.09, 0.07), m["birch"], 0.01)
        for xx in (cx - w / 2, cx + w / 2):
            self.box(name + "_bingkai", (xx, y, zc), (0.07, 0.09, h), m["birch"], 0.01)
        self.box(name + "_mullion", (cx, y, zc), (0.045, 0.07, h), m["birch"], 0.008)
        self.box(name + "_mullion2", (cx, y, z0 + h * 0.42), (w, 0.07, 0.045), m["birch"], 0.008)
        self.box(name + "_ambang", (cx, y - 0.10, z0 - 0.03), (w + 0.10, 0.22, 0.05), m["wood"], 0.02)

    def window_y(self, name, x, cy, z0, z1, w):
        m = self.mats
        zc = (z0 + z1) / 2
        h = z1 - z0
        self.box(name + "_kaca", (x, cy, zc), (0.025, w - 0.08, h - 0.08), m["glass"], 0.0)
        for zz in (z0, z1):
            self.box(name + "_bingkai", (x, cy, zz), (0.09, w, 0.07), m["birch"], 0.01)
        for yy in (cy - w / 2, cy + w / 2):
            self.box(name + "_bingkai", (x, yy, zc), (0.09, 0.07, h), m["birch"], 0.01)
        self.box(name + "_mullion", (x, cy, zc), (0.07, 0.045, h), m["birch"], 0.008)
        self.box(name + "_ambang", (x - 0.10, cy, z0 - 0.03), (0.22, w + 0.10, 0.05), m["wood"], 0.02)

    def door_x(self, name, cx, y, z0, h, w=1.2, leaf=True):
        m = self.mats
        for xx in (cx - w / 2, cx + w / 2):
            self.box(name + "_kusen", (xx, y, z0 + h / 2), (0.08, 0.12, h), m["birch"], 0.01)
        self.box(name + "_header", (cx, y, z0 + h), (w + 0.16, 0.12, 0.09), m["birch"], 0.01)
        if leaf:
            self.box(name + "_daun", (cx, y, z0 + (h - 0.06) / 2),
                     (w - 0.10, 0.07, h - 0.08), m["wood_dark"], 0.02)
            self.sphere(name + "_gagang", (cx + w * 0.30, y - 0.08, z0 + 1.05), 0.045, m["metal"])

    def door_y(self, name, x, cy, z0, h, w=1.2, leaf=False):
        m = self.mats
        for yy in (cy - w / 2, cy + w / 2):
            self.box(name + "_kusen", (x, yy, z0 + h / 2), (0.12, 0.08, h), m["birch"], 0.01)
        self.box(name + "_header", (x, cy, z0 + h), (0.12, w + 0.16, 0.09), m["birch"], 0.01)
        if leaf:
            self.box(name + "_daun", (x, cy, z0 + (h - 0.06) / 2),
                     (0.07, w - 0.10, h - 0.08), m["wood_dark"], 0.02)

    def build_all(self):
        self.build_site()
        self.build_structure()
        self.build_stairs()
        self.build_ground_rooms()
        self.build_upper_rooms()
        self.build_landscape()
        return [], self.summary(), self.rooms

    def build_site(self):
        m = self.mats
        rad = 8.4
        self.cyl("Site_Lahan", (0, 0, -0.42), rad, 0.84, m["soil"], 56, bevel=0.10)
        self.cyl("Site_Rumput", (0, 0, -0.015), rad * 0.985, 0.09, m["grass"], 56)
        self.box("Fondasi_Pondok", (0, 0, 0.25), (self.width + 0.5, self.depth + 0.5, 0.50), m["concrete"], 0.05)
        self.box("Lantai_Ground", (0, 0, 0.60), (self.width, self.depth, self.slab_t), m["wood"], 0.02)

        ox0, ox1, oy0, oy1 = 2.4, 4.3, -0.8, 2.2
        self.box("Lantai_Atas_Kiri", ((-4.3 + ox0) / 2, 0, self.upper_z - self.slab_t / 2),
                 (ox0 + 4.3, self.depth, self.slab_t), m["wood"], 0.02)
        self.box("Lantai_Atas_Depan", ((ox0 + ox1) / 2, (-3.8 + oy0) / 2, self.upper_z - self.slab_t / 2),
                 (ox1 - ox0, oy0 + 3.8, self.slab_t), m["wood"], 0.02)
        self.box("Lantai_Atas_Belakang", ((ox0 + ox1) / 2, (oy1 + 3.8) / 2, self.upper_z - self.slab_t / 2),
                 (ox1 - ox0, 3.8 - oy1, self.slab_t), m["wood"], 0.02)

    def build_structure(self):
        m = self.mats
        W, D = self.width, self.depth
        hx, hy = W / 2, D / 2
        z0, z1 = self.ground_z, self.ground_z + self.floor_h
        u0, u1 = self.upper_z, self.upper_z + self.floor_h

        front_g = [(-3.7, -2.5, z0, z0 + 2.30), (-1.5, 2.5, z0 + 0.55, z0 + 2.80),
                   (2.9, 4.1, z0 + 0.55, z0 + 2.80)]
        back_g = [(-3.7, -1.5, z0 + 0.60, z0 + 2.75), (0.5, 4.1, z0 + 0.20, z0 + 2.80)]
        left_g = [(-1.0, 1.2, z0 + 0.60, z0 + 2.75)]
        right_g = [(-2.2, -0.2, z0 + 0.60, z0 + 2.75), (1.0, 3.0, z0 + 0.60, z0 + 2.75)]
        self.wall_x("Dinding_Depan_G", -hy, -hx, hx, z0, z1, front_g, m["plaster"])
        self.wall_x("Dinding_Belakang_G", hy, -hx, hx, z0, z1, back_g, m["plaster"])
        self.wall_y("Dinding_Kiri_G", -hx, -hy, hy, z0, z1, left_g, m["plaster"])
        self.wall_y("Dinding_Kanan_G", hx, -hy, hy, z0, z1, right_g, m["plaster"])
        self.door_x("Pintu_Masuk", -3.1, -hy, z0, 2.30, 1.20, leaf=True)
        for i, (a, b, lo, hi) in enumerate(front_g[1:]):
            self.window_x("Jendela_Depan_G%d" % i, (a + b) / 2, -hy, lo, hi, b - a)
        for i, (a, b, lo, hi) in enumerate(back_g):
            self.window_x("Jendela_Belakang_G%d" % i, (a + b) / 2, hy, lo, hi, b - a)
        for i, (a, b, lo, hi) in enumerate(left_g):
            self.window_y("Jendela_Kiri_G%d" % i, -hx, (a + b) / 2, lo, hi, b - a)
        for i, (a, b, lo, hi) in enumerate(right_g):
            self.window_y("Jendela_Kanan_G%d" % i, hx, (a + b) / 2, lo, hi, b - a)

        front_u = [(-1.9, -0.3, u0 + 0.60, u0 + 2.70), (0.5, 2.1, u0, u0 + 2.40),
                   (2.5, 4.1, u0 + 0.60, u0 + 2.70)]
        back_u = [(-0.2, 3.4, u0 + 0.60, u0 + 2.70)]
        left_u = [(0.8, 2.8, u0 + 0.70, u0 + 2.60)]
        right_u = [(-2.8, -0.6, u0 + 0.60, u0 + 2.70)]
        self.wall_x("Dinding_Depan_U", -hy, -hx, hx, u0, u1, front_u, m["plaster"])
        self.wall_x("Dinding_Belakang_U", hy, -hx, hx, u0, u1, back_u, m["plaster"])
        self.wall_y("Dinding_Kiri_U", -hx, -hy, hy, u0, u1, left_u, m["plaster"])
        self.wall_y("Dinding_Kanan_U", hx, -hy, hy, u0, u1, right_u, m["plaster"])
        for i, (a, b, lo, hi) in enumerate(front_u):
            if lo > u0 + 0.1:
                self.window_x("Jendela_Depan_U%d" % i, (a + b) / 2, -hy, lo, hi, b - a)
            else:
                self.door_x("Pintu_Balkon", (a + b) / 2, -hy, u0, 2.40, 1.60, leaf=False)
        for i, (a, b, lo, hi) in enumerate(back_u):
            self.window_x("Jendela_Belakang_U%d" % i, (a + b) / 2, hy, lo, hi, b - a)
        for i, (a, b, lo, hi) in enumerate(left_u):
            self.window_y("Jendela_Kiri_U%d" % i, -hx, (a + b) / 2, lo, hi, b - a)
        for i, (a, b, lo, hi) in enumerate(right_u):
            self.window_y("Jendela_Kanan_U%d" % i, hx, (a + b) / 2, lo, hi, b - a)

        self.wall_y("Sekat_Hall", -2.0, -hy, -1.0, z0, z1, [(-3.20, -2.10, z0, z0 + 2.25)], m["plaster"])
        self.door_y("Pintu_Hall", -2.0, -2.65, z0, 2.25, 1.10, leaf=False)
        self.wall_y("Sekat_Kamar", -1.0, -hy, 0.2, u0, u1, [(-2.40, -1.30, u0, u0 + 2.25)], m["plaster"])
        self.door_y("Pintu_Kamar", -1.0, -1.85, u0, 2.25, 1.10, leaf=False)
        self.wall_y("Sekat_Kamar_Belakang", -1.0, 0.2, hy, u0, u1, [], m["plaster"])
        self.wall_x("Sekat_Studi", 0.2, -hx, -1.0, u0, u1, [], m["plaster"])
        self.wall_x("Sekat_Studi2", 0.2, -1.0, hx, u0, u1, [(1.60, 2.60, u0, u0 + 2.25)], m["plaster"])
        self.door_x("Pintu_Studi", 2.1, 0.2, u0, 2.25, 1.00, leaf=False)
        self.wall_x("Sekat_Bath_U", 0.2, -hx, -1.0, u0, u1, [(-3.20, -2.30, u0, u0 + 2.10)], m["plaster"])
        self.door_x("Pintu_Bath_U", -2.75, 0.2, u0, 2.10, 0.90, leaf=False)

        self.build_roof()
        self.build_balcony()
        self.build_terrace()

    def build_roof(self):
        m = self.mats
        eave_y = self.depth / 2 + 0.55
        ridge_z = self.upper_z + self.floor_h + 1.45
        eave_z = self.upper_z + self.floor_h + 0.12
        dy = eave_y
        dz = ridge_z - eave_z
        angle = math.atan2(dz, dy)
        length = math.hypot(dy, dz) + 0.12
        for sign in (-1, 1):
            self.box("Atap_Miring_%s" % ("D" if sign < 0 else "B"),
                     (0, sign * dy / 2, (ridge_z + eave_z) / 2),
                     (self.width + 1.1, length, 0.20), m["roof"], 0.02,
                     rot=(-sign * angle, 0, 0))
        self.box("Atap_Ridge", (0, 0, ridge_z + 0.02), (self.width + 1.15, 0.30, 0.16), m["roof"], 0.03)
        for sign in (-1, 1):
            x = sign * self.width / 2
            self.plane_mesh("Atap_Gable_%s" % ("L" if sign < 0 else "R"),
                            [(x, -self.depth / 2, self.upper_z + self.floor_h),
                             (x, self.depth / 2, self.upper_z + self.floor_h),
                             (x, 0, ridge_z)], [(0, 1, 2)], m["plaster"], 0.16)
        for i in range(4):
            y = -self.depth / 2 + 0.9 + i * 1.9
            self.box("Kasau_Atap_%d" % i, (0, y, self.upper_z + self.floor_h - 0.18),
                     (self.width - 0.2, 0.12, 0.20), m["wood_dark"], 0.02)

    def build_balcony(self):
        m = self.mats
        y = -self.depth / 2 - 0.65
        self.box("Balkon_Deck", (0.9, y, self.upper_z - 0.06), (3.2, 1.3, 0.14), m["wood"], 0.03)
        for i in range(7):
            xx = -0.6 + i * 0.5
            self.box("Balkon_Papan_%d" % i, (xx, y, self.upper_z + 0.02), (0.44, 1.25, 0.025), m["wood"], 0.01)
        gy = y - 0.66
        for xx in (-0.65, 0.9, 2.45):
            self.box("Balkon_Tiang_%s" % xx, (xx, gy, self.upper_z + 0.58), (0.06, 0.06, 1.18), m["metal"], 0.01)
        self.box("Balkon_Kaca", (0.9, gy, self.upper_z + 0.62), (3.05, 0.025, 1.10), m["glass"], 0.0)
        self.box("Balkon_Railing", (0.9, gy, self.upper_z + 1.19), (3.15, 0.08, 0.07), m["wood"], 0.02)

    def build_terrace(self):
        m = self.mats
        y = -self.depth / 2 - 0.75
        self.box("Terasa_Deck", (1.3, y, 0.55), (4.8, 1.5, 0.14), m["wood"], 0.03)
        for i in range(8):
            xx = -1.0 + i * 0.62
            self.box("Terasa_Papan_%d" % i, (xx, y, 0.63), (0.56, 1.45, 0.025), m["wood"], 0.01)
        for i in range(3):
            self.box("Terasa_Tangga_%d" % i, (1.3, y - 0.85 - i * 0.34, 0.42 - i * 0.14),
                     (2.3, 0.34, 0.14), m["wood"], 0.02)
        self.box("Jalur_Masuk", (-3.1, -5.6, 0.03), (1.20, 2.6, 0.06), m["concrete"], 0.02)

    def build_stairs(self):
        m = self.mats
        steps = 15
        x = 3.35
        y0 = -0.6
        run = 2.8 / steps
        for i in range(steps):
            z = self.ground_z + (i + 1) * (self.upper_z - self.ground_z) / steps
            y = y0 + (i + 0.5) * run
            self.box("Tangga_%02d" % i, (x, y, z - 0.07), (1.30, run * 0.96, 0.14), m["wood"], 0.018)
        for sx in (-0.68, 0.68):
            self.box("Tangga_Railing_%s" % sx, (x + sx, y0 + 1.4, self.ground_z + 1.55),
                     (0.055, 2.85, 0.055), m["metal"], 0.015)
            for i in range(0, steps, 3):
                yy = y0 + (i + 0.5) * run
                zz = self.ground_z + (i + 1) * (self.upper_z - self.ground_z) / steps
                self.box("Tangga_Tiang_%s_%d" % (sx, i), (x + sx, yy, zz + 0.45),
                         (0.045, 0.045, 0.90), m["metal"], 0.01)

    def _add_room(self, key, name, floor, center, view_pos, view_target):
        self.rooms.append({
            "key": key, "name": name, "floor": floor,
            "center": center, "view_pos": view_pos, "view_target": view_target,
        })

    def build_ground_rooms(self):
        m = self.mats
        gz = self.ground_z
        self._add_room("hall", "Foyer / Pintu Masuk", 0,
                       (-3.15, -2.45, gz), (-3.15, -2.9, gz + 1.55), (-1.0, -1.4, gz + 1.35))
        self._add_room("living", "Ruang Keluarga", 0,
                       (0.6, -1.8, gz), (0.3, -2.7, gz + 1.55), (1.3, -0.5, gz + 1.10))
        self._add_room("kitchen", "Dapur", 0,
                       (-1.9, 2.35, gz), (-0.7, 1.0, gz + 1.55), (-2.9, 2.7, gz + 1.15))
        self._add_room("dining", "Ruang Makan", 0,
                       (2.5, 2.25, gz), (1.6, 0.9, gz + 1.55), (3.0, 2.8, gz + 1.15))
        self._sofa(0.8, -2.7, gz)
        self.box("Ruang_Rug", (0.8, -1.9, gz + 0.02), (3.0, 2.2, 0.03), m["fabric"], 0.01)
        self.box("TV_Konsol", (1.0, -0.55, gz + 0.28), (1.90, 0.40, 0.50), m["wood"], 0.03)
        self.box("TV_Layar", (1.0, -0.62, gz + 0.90), (1.55, 0.07, 0.90), m["screen"], 0.01)
        self.cyl("Lamp-Berat_Living", (2.6, -2.6, gz + 0.80), 0.20, 1.60, m["birch"], 14)
        self.cone("Lamp-Cap_Living", (2.6, -2.6, gz + 1.68), 0.05, 0.30, 0.24, m["birch"], 16)
        self.sphere("Lamp-Bohlam_Living", (2.6, -2.6, gz + 1.52), 0.11, m["lamp"])
        self._plant(-1.3, -3.0, gz, 1.15)
        self.box("Seni_Dinding_Living", (1.8, 0.04, gz + 2.05), (0.95, 0.05, 0.70), m["art"], 0.02)
        self._kitchen(-2.0, 2.7, gz)
        self._dining(2.6, 2.4, gz)
        self.box("Loteng_Rak", (-4.05, -2.2, gz + 1.30), (0.35, 1.50, 0.08), m["wood"], 0.02)
        self.box("Foyer_Bench", (-4.0, -3.2, gz + 0.26), (0.42, 1.10, 0.45), m["wood"], 0.03)
        for i in range(3):
            self.cyl("Foyer_Hook_%d" % i, (-4.15, -3.5 + i * 0.30, gz + 1.55), 0.025, 0.10, m["metal"], 8)

    def build_upper_rooms(self):
        m = self.mats
        uz = self.upper_z
        self._add_room("bedroom", "Kamar Utama", 1,
                       (1.7, -1.8, uz), (0.4, -2.9, uz + 1.55), (2.2, -1.0, uz + 1.10))
        self._add_room("bath", "Kamar Mandi", 1,
                       (-2.8, 2.0, uz), (-2.6, 0.75, uz + 1.55), (-3.1, 2.6, uz + 1.10))
        self._add_room("study", "Ruang Kerja / Reading Loft", 1,
                       (1.8, 2.1, uz), (0.1, 0.75, uz + 1.55), (2.6, 2.9, uz + 1.15))
        self._bed(2.1, -2.0, uz)
        self.box("Kamar_Rug", (2.1, -0.7, uz + 0.02), (2.9, 1.7, 0.03), m["fabric"], 0.01)
        for sx in (0.75, 3.45):
            self.box("Nightstand_%s" % sx, (sx, -3.25, uz + 0.28), (0.48, 0.42, 0.50), m["wood"], 0.03)
            self.cyl("Lampu_Tidur_%s" % sx, (sx, -3.25, uz + 0.68), 0.13, 0.26, m["birch"], 12)
            self.sphere("Bohlam_Tidur_%s" % sx, (sx, -3.25, uz + 0.58), 0.07, m["lamp"])
        self.box("Lemari_Baju", (4.05, -1.5, uz + 1.10), (0.45, 2.10, 2.20), m["wood"], 0.03)
        self.box("Bangku_Kamar", (2.1, -0.2, uz + 0.26), (1.30, 0.40, 0.45), m["fabric"], 0.04)
        self.box("Seni_Kamar", (3.0, 0.05, uz + 2.10), (0.80, 0.05, 0.60), m["art"], 0.02)
        self._bath(-2.8, 2.2, uz)
        self.box("Meja_Kerja", (2.5, 2.9, uz + 0.76), (1.80, 0.70, 0.09), m["wood"], 0.03)
        for sx in (1.75, 3.25):
            self.box("Kaki_Meja_%s" % sx, (sx, 2.9, uz + 0.36), (0.08, 0.60, 0.72), m["metal"], 0.01)
        self.box("Kursi_Kerja", (2.5, 2.15, uz + 0.48), (0.52, 0.52, 0.10), m["fabric"], 0.03)
        self.box("Rak_Buku", (4.05, 1.6, uz + 1.05), (0.38, 1.40, 2.10), m["wood_dark"], 0.03)
        for i in range(4):
            self.box("Buku_%d" % i, (3.84, 1.2 + i * 0.22, uz + 1.35), (0.06, 0.16, 0.32), m["accent"], 0.01)
        self._plant(0.2, 3.2, uz, 0.95)
        self._pendant(2.5, 2.9, uz + 2.70)

    def _sofa(self, x, y, z):
        m = self.mats
        self.box("Sofa_Base", (x, y, z + 0.26), (2.60, 0.95, 0.36), m["fabric"], 0.07)
        self.box("Sofa_Back", (x, y + 0.42, z + 0.66), (2.60, 0.22, 0.80), m["fabric"], 0.06)
        for sx in (-1.35, 1.35):
            self.box("Sofa_Arm_%s" % sx, (x + sx, y, z + 0.50), (0.18, 0.95, 0.60), m["fabric"], 0.04)
        for sx in (-0.62, 0.62):
            self.box("Sofa_Bantal_%s" % sx, (x + sx, y - 0.16, z + 0.57), (1.10, 0.58, 0.16), m["plaster"], 0.05)
        self.box("Meja_Kopi", (x, y - 1.15, z + 0.38), (1.10, 0.60, 0.10), m["wood"], 0.03)
        self.cyl("Meja_Kopi_Kaki", (x, y - 1.15, z + 0.18), 0.09, 0.36, m["metal"], 10)

    def _kitchen(self, x, y, z):
        m = self.mats
        self.box("Dapur_Deret", (x - 1.55, y, z + 0.46), (0.62, 3.20, 0.88), m["plaster"], 0.03)
        self.box("Dapur_Counter", (x - 1.55, y, z + 0.93), (0.70, 3.30, 0.08), m["concrete"], 0.02)
        for i in range(2):
            self.box("Kompor_%d" % i, (x - 1.55, y - 0.75 + i * 0.42, z + 0.98),
                     (0.30, 0.30, 0.02), m["metal"], 0.01)
        self.box("Dapur_Pulau", (x + 0.55, y + 0.35, z + 0.47), (1.55, 0.90, 0.90), m["wood"], 0.04)
        self.box("Pulau_Top", (x + 0.55, y + 0.35, z + 0.95), (1.70, 1.02, 0.08), m["concrete"], 0.02)
        for i in range(3):
            yy = y - 0.10 + i * 0.45
            self.cyl("Stool_%d" % i, (x + 1.45, yy, z + 0.36), 0.20, 0.10, m["wood_dark"], 14)
            self.cyl("Stool_Kaki_%d" % i, (x + 1.45, yy, z + 0.18), 0.035, 0.36, m["metal"], 8)
        self._pendant(x + 0.55, y + 0.35, z + 2.55)

    def _dining(self, x, y, z):
        m = self.mats
        self.box("Meja_Makan", (x, y, z + 0.77), (2.10, 1.05, 0.10), m["wood"], 0.03)
        for sx in (-0.86, 0.86):
            for sy in (-0.40, 0.40):
                self.box("Kaki_Makan_%s_%s" % (sx, sy), (x + sx, y + sy, z + 0.37),
                         (0.10, 0.10, 0.74), m["wood_dark"], 0.015)
        for sy in (-0.85, 0.85):
            for sx in (-0.65, 0.0, 0.65):
                self.box("Kursi_Makan_%s_%s" % (sx, sy), (x + sx, y + sy, z + 0.46),
                         (0.48, 0.48, 0.09), m["fabric"], 0.03)
                self.box("Kursi_Belakang_%s_%s" % (sx, sy), (x + sx, y + sy * 1.18, z + 0.82),
                         (0.48, 0.08, 0.62), m["wood"], 0.03)
        self.box("Sideboard", (x, 3.55, z + 0.45), (2.30, 0.42, 0.85), m["wood"], 0.03)
        self.box("Seni_Makan", (x, 3.68, z + 1.70), (1.10, 0.05, 0.75), m["art"], 0.02)
        self._pendant(x, y, z + 2.60)

    def _bed(self, x, y, z):
        m = self.mats
        self.box("Ranjang_Rangka", (x, y, z + 0.30), (1.95, 2.25, 0.42), m["wood_dark"], 0.04)
        self.box("Kasur", (x, y - 0.04, z + 0.62), (1.85, 2.15, 0.28), m["plaster"], 0.06)
        self.box("Selimut", (x, y - 0.50, z + 0.82), (1.85, 1.15, 0.08), m["fabric"], 0.04)
        for sx in (-0.46, 0.46):
            self.box("Bantal_%s" % sx, (x + sx, y + 0.78, z + 0.88), (0.72, 0.40, 0.16), m["plaster"], 0.05)
        self.box("Headboard", (x, y + 1.16, z + 0.86), (2.05, 0.14, 1.10), m["fabric"], 0.05)

    def _bath(self, x, y, z):
        m = self.mats
        self.box("Bath_Vanity", (x - 0.85, y + 0.9, z + 0.45), (0.75, 0.95, 0.85), m["wood"], 0.03)
        self.box("Bath_Wastafel", (x - 0.85, y + 0.9, z + 0.91), (0.62, 0.70, 0.08), m["tile"], 0.03)
        self.cyl("Bath_Kran", (x - 0.85, y + 1.18, z + 1.10), 0.025, 0.34, m["metal"], 8)
        self.box("Bath_Toilet", (x + 0.9, y + 1.0, z + 0.26), (0.42, 0.62, 0.45), m["tile"], 0.05)
        self.cyl("Bath_Toilet_Duduk", (x + 0.9, y + 0.92, z + 0.52), 0.24, 0.08, m["tile"], 16)
        self.box("Bath_Shower_Lantai", (x + 0.9, y - 0.35, z + 0.03), (1.45, 1.30, 0.06), m["tile"], 0.02)
        self.box("Bath_Shower_Kaca", (x + 0.20, y - 0.35, z + 1.05), (0.03, 1.30, 2.05), m["glass"], 0.0)
        self.cyl("Bath_Handuk", (x - 1.35, y + 0.9, z + 1.10), 0.06, 0.42, m["fabric"], 10)

    def _plant(self, x, y, z, scale=1.0):
        m = self.mats
        self.cyl("Pot_%s_%s" % (x, y), (x, y, z + 0.26 * scale), 0.24 * scale, 0.48 * scale, m["accent"], 16)
        for i in range(5):
            a = self.rng.uniform(0, math.tau)
            r = self.rng.uniform(0.08, 0.30) * scale
            self.sphere("Daun_%s_%s_%d" % (x, y, i),
                        (x + math.cos(a) * r, y + math.sin(a) * r,
                         z + (0.72 + i * 0.16) * scale), (0.26 - i * 0.025) * scale, m["foliage"])

    def _pendant(self, x, y, z):
        m = self.mats
        self.cyl("Lamp_Kabel_%s_%s" % (x, y), (x, y, z - 0.30), 0.012, 0.58, m["metal"], 8)
        self.cone("Lamp_Cap_%s_%s" % (x, y), (x, y, z - 0.66), 0.06, 0.30, 0.26, m["birch"], 18)
        self.sphere("Lamp_Bohlam_%s_%s" % (x, y), (x, y, z - 0.82), 0.10, m["lamp"], 12)

    def build_landscape(self):
        m = self.mats
        for i, (x, y, s) in enumerate([(-6.0, -3.5, 1.0), (-5.6, 3.6, 0.85),
                                       (6.1, -3.2, 1.1), (6.2, 3.8, 0.9),
                                       (-1.5, 6.2, 0.8), (3.0, 6.0, 1.0)]):
            self.cyl("Birch_Batang_%d" % i, (x, y, 0.9 * s), 0.10 * s, 1.8 * s, m["birch"], 12)
            for j in range(3):
                self.sphere("Birch_Mahkota_%d_%d" % (i, j),
                            (x + self.rng.uniform(-0.35, 0.35), y + self.rng.uniform(-0.35, 0.35),
                             2.05 * s + j * 0.48 * s), (0.72 - j * 0.13) * s, m["foliage"])
        for i in range(14):
            a = self.rng.uniform(0, math.tau)
            r = self.rng.uniform(5.2, 7.8)
            x, y = math.cos(a) * r, math.sin(a) * r
            if abs(x) < 5.0 and abs(y) < 4.6:
                continue
            self.sphere("Semak_%d" % i, (x, y, 0.28), self.rng.uniform(0.22, 0.42), m["foliage"])
        for i in range(7):
            a = self.rng.uniform(0, math.tau)
            r = self.rng.uniform(5.4, 7.9)
            self.sphere("Batu_Taman_%d" % i, (math.cos(a) * r, math.sin(a) * r, 0.10),
                        self.rng.uniform(0.12, 0.26), m["concrete"])
        for i, (x, y) in enumerate([(-4.6, -5.4), (4.6, -5.2), (-4.8, 5.0), (4.8, 5.2)]):
            self.cyl("Lampu_Taman_%d" % i, (x, y, 0.36), 0.07, 0.70, m["metal"], 10)
            self.sphere("Lampu_Taman_Cahaya_%d" % i, (x, y, 0.74), 0.11, m["lamp"])

    def _phase_for_object(self, name):
        if name.startswith(("Site_", "Fondasi_", "Lantai_Ground")):
            return "foundation"
        if name.startswith(("Dinding_", "Sekat_")):
            return "structure"
        if name.startswith(("Atap_", "Balkon_", "Terasa_", "Jalur_Masuk")):
            return "shell"
        if name.startswith(("Jendela_", "Pintu_", "Tangga_")):
            return "openings"
        if name.startswith(("Birch_", "Semak_", "Batu_Taman_", "Lampu_Taman")):
            return "landscape"
        return "interior"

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

    def animate_construction(self, phases, fps):
        rng = random.Random(self.seed + 991)
        by = {p["key"]: p for p in phases}
        reveal = by["reveal"]
        for obj in self.collection.objects:
            name = obj.name
            key = self._phase_for_object(name)
            phase = by.get(key, by.get("interior", reveal))
            front = ("Depan" in name or name.startswith("Pintu_Masuk")
                     or name.startswith("Balkon_") or name.startswith("Terasa_"))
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

    def summary(self):
        return {
            "style": self.style.get("_style_name", "scandi"),
            "seed": self.seed,
            "mode": "architect",
            "width_m": self.width,
            "depth_m": self.depth,
            "floors": 2,
            "rooms": [{"key": r["key"], "name": r["name"], "floor": r["floor"] + 1} for r in self.rooms],
            "room_count": len(self.rooms),
            "roof": "gable",
            "features": ["full enclosed exterior", "360-degree orbit", "room-by-room walkthrough",
                         "balcony", "terrace", "open-plan living", "scandinavian palette"],
            "object_count": len(self.collection.objects),
        }
