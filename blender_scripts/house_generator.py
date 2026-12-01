"""Generator rumah cutaway modular sepenuhnya prosedural (bpy primitive + bmesh-friendly)."""

import math
import random

import bpy

from materials import build_material_set


class HouseBuilder:
    def __init__(self, seed, style_cfg, fps, phases):
        self.seed = int(seed)
        self.rng = random.Random(self.seed)
        self.style = style_cfg
        self.fps = int(fps)
        self.phases = phases
        self.by_key = {p["key"]: p for p in phases}
        self.mats = build_material_set(style_cfg["palette"], self.seed)
        self.events = []
        self.parts = []
        self.collection = bpy.data.collections.new("Diorama_Rumah")
        bpy.context.scene.collection.children.link(self.collection)
        self.width = round(self.rng.uniform(4.6, 5.2), 2)
        self.depth = round(self.rng.uniform(4.2, 4.8), 2)
        self.floors = int(style_cfg.get("floors", 2))
        self.rooms = min(3, int(style_cfg.get("rooms", 3)) + self.rng.choice([0, 0, 1]))
        self.level_h = 2.6
        self.slab_t = 0.16
        self.wall_t = 0.14
        self.foundation_top = 0.35
        self.room_centers = []

    def _link(self, obj):
        for coll in list(obj.users_collection):
            coll.objects.unlink(obj)
        self.collection.objects.link(obj)
        return obj

    def box(self, name, loc, dims, mat, bevel=0.035, rot=0.0):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        obj = bpy.context.object
        obj.name = name
        obj.dimensions = dims
        obj.rotation_euler.z = rot
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.data.materials.append(mat)
        if bevel > 0.0:
            mod = obj.modifiers.new("Bevel", "BEVEL")
            mod.width = min(bevel, min(dims) * 0.32)
            mod.segments = 2
            mod.affect = "EDGES"
            mod2 = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
            mod2.keep_sharp = True
        return self._link(obj)

    def cyl(self, name, loc, radius, depth, mat, vertices=20, rot=None, bevel=0.0):
        bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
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
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=8, radius=radius, location=loc)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        return self._link(obj)

    def cone(self, name, loc, r1, r2, depth, mat, vertices=16):
        bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=depth, location=loc)
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        return self._link(obj)

    def register(self, obj, phase_key, kind, drop=1.4, strength=1.0, delay=0.0, spin=0.0):
        phase = self.by_key[phase_key]
        jitter = self.rng.randint(0, max(1, int(0.22 * self.fps)))
        f0 = int(phase["start_frame"] + delay * self.fps + jitter)
        f1 = min(int(f0 + 0.50 * self.fps), int(phase["end_frame"]))
        if f1 <= f0:
            f1 = f0 + 1
        base = obj.location.copy()
        obj.scale = (0.001, 0.001, 0.001)
        obj.location.z = base.z + drop
        obj.keyframe_insert(data_path="scale", frame=f0)
        obj.keyframe_insert(data_path="location", frame=f0)
        if spin:
            obj.rotation_euler.z += spin
        obj.scale = (1.0, 1.0, 1.0)
        obj.location = base
        if spin:
            obj.rotation_euler.z -= spin
        obj.keyframe_insert(data_path="scale", frame=f1)
        obj.keyframe_insert(data_path="location", frame=f1)
        if spin:
            obj.keyframe_insert(data_path="rotation_euler", frame=f1)
        self._clamp_fcurves(obj)
        self.events.append({
            "object": obj.name,
            "phase": phase_key,
            "kind": kind,
            "frame": f0,
            "end_frame": f1,
            "strength": round(float(strength), 3),
        })
        self.parts.append(obj)
        return obj

    def _clamp_fcurves(self, obj):
        if obj.animation_data is None or obj.animation_data.action is None:
            return
        action = obj.animation_data.action
        curves = None
        try:
            legacy = getattr(action, "fcurves", None)
            if legacy is not None and len(legacy) > 0:
                curves = legacy
        except (AttributeError, RuntimeError, TypeError):
            curves = None
        if curves is not None:
            self._smooth(curves)
            return
        for layer in getattr(action, "layers", []):
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    self._smooth(bag.fcurves)

    def _smooth(self, curves):
        for fc in curves:
            fc.extrapolation = "CONSTANT"
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"

    def build_all(self):
        self.build_island()
        self.build_floors()
        self.build_walls()
        self.build_roof()
        self.build_openings()
        self.build_stairs()
        self.build_interior()
        return self.events, self.summary()

    def build_island(self):
        m = self.mats
        rad = max(self.width, self.depth) * 0.80
        self.register(self.cyl("Pulau_Base", (0, 0, -0.42), rad, 0.72, m["soil"], 48, bevel=0.08),
                      "foundation", "thud", drop=2.2, strength=1.0)
        self.register(self.cyl("Pulau_Rumput", (0, 0, -0.045), rad * 0.985, 0.10, m["grass"], 48),
                      "foundation", "thud", drop=2.4, strength=0.8, delay=0.10)
        self.register(self.box("Pondasi_Slab", (0, 0, self.foundation_top / 2),
                               (self.width + 0.55, self.depth + 0.55, self.foundation_top), m["concrete"], 0.05),
                      "foundation", "thud", drop=2.8, strength=1.0, delay=0.22)
        for i in range(7):
            a = self.rng.uniform(0, math.tau)
            r = self.rng.uniform(rad * 0.62, rad * 0.90)
            x, y = math.cos(a) * r, math.sin(a) * r
            if abs(x) < self.width * 0.55 and abs(y) < self.depth * 0.55:
                continue
            self.register(self.cone("PohonKecil_%02d" % i, (x, y, 0.42), 0.28, 0.0, 0.85, m["foliage"]),
                          "foundation", "thud", drop=1.8, strength=0.45, delay=0.45 + i * 0.03)
        for i in range(9):
            a = self.rng.uniform(0, math.tau)
            r = self.rng.uniform(rad * 0.55, rad * 0.95)
            x, y = math.cos(a) * r, math.sin(a) * r
            self.register(self.sphere("Batu_%02d" % i, (x, y, 0.10), self.rng.uniform(0.08, 0.17), m["concrete"]),
                          "foundation", "click", drop=1.5, strength=0.35, delay=0.55 + i * 0.02)

    def _slab_bottom(self, level):
        return self.foundation_top + level * self.level_h

    def build_floors(self):
        m = self.mats
        for level in range(self.floors):
            z = self._slab_bottom(level) + self.slab_t / 2
            self.register(self.box("Lantai_%d" % (level + 1), (0, 0, z),
                                   (self.width, self.depth, self.slab_t), m["wood"], 0.03),
                          "shell", "thud", drop=2.0, strength=1.0, delay=level * 0.35)
            for room in range(self.rooms):
                cx = -self.width / 2 + self.width * (room + 0.5) / self.rooms
                cy = self.depth * 0.16
                self.room_centers.append((cx, cy, level))
                self.register(self.box("Rug_%d_%d" % (level, room), (cx, cy, z + self.slab_t / 2 + 0.012),
                                       (self.width / self.rooms * 0.72, self.depth * 0.42, 0.025), m["fabric"], 0.01),
                              "interior", "click", drop=1.0, strength=0.4, delay=room * 0.08)

    def build_walls(self):
        m = self.mats
        for level in range(self.floors):
            zb = self._slab_bottom(level) + self.slab_t
            h = self.level_h - self.slab_t
            zc = zb + h / 2
            self.register(self.box("Dinding_Belakang_%d" % level, (0, self.depth / 2, zc),
                                   (self.width, self.wall_t, h), m["plaster"], 0.02),
                          "shell", "thud", drop=2.1, strength=1.0, delay=0.30 + level * 0.35)
            side_depth = self.depth * 0.52
            for sign in (-1, 1):
                self.register(self.box("Dinding_Samping_%d_%s" % (level, "L" if sign < 0 else "R"),
                                       (sign * self.width / 2, self.depth / 2 - side_depth / 2, zc),
                                       (self.wall_t, side_depth, h), m["plaster"], 0.02),
                              "shell", "thud", drop=2.0, strength=0.8, delay=0.48 + level * 0.35)
            for room in range(1, self.rooms):
                px = -self.width / 2 + self.width * room / self.rooms
                ph = h * 0.62
                self.register(self.box("Sekat_%d_%d" % (level, room), (px, self.depth * 0.22, zb + ph / 2),
                                       (self.wall_t, self.depth * 0.56, ph), m["plaster"], 0.02),
                              "shell", "thud", drop=1.5, strength=0.55, delay=0.62 + room * 0.06 + level * 0.3)

    def build_roof(self):
        m = self.mats
        top = self._slab_bottom(self.floors - 1) + self.level_h
        rd = self.depth * 0.66
        ry = self.depth / 2 - rd / 2
        if self.style.get("roof") == "gable":
            for sign in (-1, 1):
                panel = self.box("Atap_Miring_%s" % ("L" if sign < 0 else "R"),
                                 (sign * self.width * 0.26, ry, top + 0.42),
                                 (self.width * 0.56, rd + 0.25, 0.12), m["wood_dark"], 0.02,
                                 rot=math.radians(sign * 0.0))
                panel.rotation_euler.y = math.radians(sign * 20.0)
                self.register(panel, "openings", "click", drop=1.8, strength=0.7, delay=0.15)
        else:
            self.register(self.box("Atap_Datar", (0, ry, top + 0.10),
                                   (self.width + 0.35, rd + 0.25, 0.16), m["concrete"], 0.04),
                          "openings", "click", drop=1.9, strength=0.7, delay=0.15)
        self.register(self.box("Atap_Teras", (0, -self.depth / 2 + 0.10, top + 0.06),
                               (self.width + 0.2, 0.20, 0.12), m["wood"], 0.02),
                      "openings", "click", drop=1.5, strength=0.5, delay=0.28)

    def build_openings(self):
        m = self.mats
        for level in range(self.floors):
            zb = self._slab_bottom(level) + self.slab_t
            h = self.level_h - self.slab_t
            dx = -self.width / 2 + self.width / (self.rooms * 2)
            self.register(self.box("Pintu_Panel_%d" % level, (dx, self.depth / 2 - 0.02, zb + 0.95),
                                   (0.95, 0.06, 1.90), m["wood_dark"], 0.02),
                          "openings", "click", drop=1.2, strength=0.8, delay=0.34 + level * 0.3)
            for sx in (-0.52, 0.52):
                self.register(self.box("Pintu_Bingkai_%d_%s" % (level, "a" if sx < 0 else "b"),
                                       (dx + sx, self.depth / 2 - 0.04, zb + 0.98),
                                       (0.07, 0.10, 2.02), m["wood"], 0.01),
                              "openings", "click", drop=1.1, strength=0.5, delay=0.38 + level * 0.3)
            self.register(self.sphere("Pintu_Gagang_%d" % level, (dx + 0.32, self.depth / 2 - 0.10, zb + 0.95),
                                      0.045, m["metal"]),
                          "openings", "click", drop=0.9, strength=0.35, delay=0.44 + level * 0.3)
            for sign in (-1, 1):
                wx = sign * self.width * 0.30
                wy = self.depth / 2 + 0.01
                self.register(self.box("Jendela_Kaca_%d_%s" % (level, "L" if sign < 0 else "R"),
                                       (wx, wy, zb + h * 0.56), (1.30, 0.035, 0.95), m["glass"], 0.0),
                              "openings", "click", drop=1.3, strength=0.55, delay=0.55 + level * 0.3)
                self.register(self.box("Jendela_Bingkai_%d_%s" % (level, "L" if sign < 0 else "R"),
                                       (wx, wy + 0.02, zb + h * 0.56), (1.40, 0.06, 0.07), m["wood"], 0.01),
                              "openings", "click", drop=1.2, strength=0.4, delay=0.58 + level * 0.3)
                self.register(self.box("Jendela_Tiang_%d_%s" % (level, "L" if sign < 0 else "R"),
                                       (wx, wy + 0.02, zb + h * 0.56), (0.07, 0.06, 1.05), m["wood"], 0.01),
                              "openings", "click", drop=1.2, strength=0.4, delay=0.60 + level * 0.3)
        if self.floors > 1:
            self.build_stairs()

    def build_stairs(self):
        m = self.mats
        steps = 12
        x = self.width / 2 - 0.72
        y0 = -self.depth * 0.35
        run = self.depth * 0.62 / steps
        zb = self._slab_bottom(0) + self.slab_t
        for i in range(steps):
            z = zb + (i + 1) * (self.level_h - self.slab_t) / steps
            y = y0 + (i + 0.5) * run
            self.register(self.box("Tangga_%02d" % i, (x, y, z - 0.06),
                                   (1.05, run * 0.96, 0.12), m["wood"], 0.02),
                          "openings", "click", drop=1.4, strength=0.34, delay=0.72 + i * 0.022)
        self.register(self.box("Railing_Tangga", (x - 0.52, y0 + self.depth * 0.31, zb + 1.35),
                               (0.06, self.depth * 0.62, 0.06), m["metal"], 0.02),
                      "openings", "click", drop=1.2, strength=0.4, delay=0.95)

    def build_interior(self):
        m = self.mats
        used = []
        for room, (cx, cy, level) in enumerate(self.room_centers[: self.rooms]):
            zb = self._slab_bottom(level) + self.slab_t
            z = zb
            choice = (room + level + self.seed) % 4
            if choice == 0:
                self._sofa(cx, cy - 0.35, z, level, room)
                used.append("sofa")
            elif choice == 1:
                self._dining(cx, cy, z, level, room)
                used.append("meja makan")
            elif choice == 2:
                if level == 0:
                    self._sofa(cx, cy - 0.3, z, level, room)
                else:
                    self._bed(cx, cy, z, level, room)
                used.append("sofa" if level == 0 else "ranjang")
            else:
                self._bed(cx, cy - 0.2, z, level, room)
                used.append("ranjang")
            self._plant(cx + self.width / self.rooms * 0.34, cy - self.depth * 0.28, z,
                        level, room)
            self._pendant(cx, cy + 0.15, zb + self.level_h - self.slab_t - 0.05, level, room)
        self._kitchen(self.width / 2 - 0.55, self.depth * 0.30,
                      self._slab_bottom(0) + self.slab_t)
        used.append("dapur")
        self._tv(self.room_centers[0][0], self.depth * 0.46,
                 self._slab_bottom(0) + self.slab_t)
        used.append("tv")
        self._bookshelf(-self.width / 2 + 0.35, self.depth * 0.28,
                        self._slab_bottom(max(0, self.floors - 1)) + self.slab_t)
        used.append("rak buku")
        self.interior_types = used

    def _sofa(self, x, y, z, level, room):
        m = self.mats
        p = "interior"
        d = (room * 0.10 + level * 0.15)
        self.register(self.box("Sofa_Duduk_%d_%d" % (level, room), (x, y, z + 0.24),
                               (1.55, 0.72, 0.30), m["fabric"], 0.06), p, "click", 1.0, 0.75, d)
        self.register(self.box("Sofa_Sandaran_%d_%d" % (level, room), (x, y + 0.34, z + 0.60),
                               (1.55, 0.18, 0.70), m["fabric"], 0.05), p, "click", 1.0, 0.7, d + 0.06)
        for sx in (-0.78, 0.78):
            self.register(self.box("Sofa_Lengan_%d_%d_%s" % (level, room, "a" if sx < 0 else "b"),
                                   (x + sx, y, z + 0.45), (0.14, 0.72, 0.52), m["wood"], 0.03),
                          p, "click", 1.0, 0.5, d + 0.09)
        self.register(self.box("Meja_Kopi_%d_%d" % (level, room), (x, y - 0.85, z + 0.36),
                               (0.90, 0.50, 0.08), m["wood"], 0.03), p, "click", 1.0, 0.6, d + 0.16)

    def _dining(self, x, y, z, level, room):
        m = self.mats
        d = room * 0.10 + level * 0.15
        self.register(self.box("Meja_Makan_%d_%d" % (level, room), (x, y, z + 0.74),
                               (1.45, 0.85, 0.10), m["wood"], 0.03), "interior", "click", 1.0, 0.7, d)
        for sx in (-0.60, 0.60):
            for sy in (-0.32, 0.32):
                self.register(self.cyl("Kaki_Meja_%d_%d_%s_%s" % (level, room, sx, sy),
                                       (x + sx, y + sy, z + 0.36), 0.045, 0.72, m["metal"], 10),
                              "interior", "click", 1.0, 0.4, d + 0.05)
        for sx in (-0.50, 0.50):
            self.register(self.box("Kursi_%d_%d_%s" % (level, room, "a" if sx < 0 else "b"),
                                   (x + sx, y, z + 0.42), (0.40, 0.42, 0.08), m["wood"], 0.02),
                          "interior", "click", 1.0, 0.5, d + 0.12)

    def _bed(self, x, y, z, level, room):
        m = self.mats
        d = room * 0.10 + level * 0.15
        self.register(self.box("Ranjang_Rangka_%d_%d" % (level, room), (x, y, z + 0.26),
                               (1.65, 2.05, 0.34), m["wood_dark"], 0.04), "interior", "click", 1.0, 0.8, d)
        self.register(self.box("Ranjang_Kasur_%d_%d" % (level, room), (x, y - 0.05, z + 0.52),
                               (1.55, 1.90, 0.22), m["plaster"], 0.05), "interior", "click", 1.0, 0.6, d + 0.08)
        self.register(self.box("Ranjang_Selimut_%d_%d" % (level, room), (x, y - 0.42, z + 0.66),
                               (1.55, 1.05, 0.07), m["fabric"], 0.03), "interior", "click", 1.0, 0.5, d + 0.14)
        self.register(self.box("Ranjang_Bantal_%d_%d" % (level, room), (x, y + 0.70, z + 0.70),
                               (1.20, 0.38, 0.14), m["plaster"], 0.04), "interior", "click", 1.0, 0.4, d + 0.18)

    def _plant(self, x, y, z, level, room):
        m = self.mats
        self.register(self.cyl("Pot_%d_%d" % (level, room), (x, y, z + 0.22), 0.20, 0.42, m["accent"], 14),
                      "interior", "click", 1.0, 0.45, 0.22 + room * 0.06)
        for i in range(4):
            a = self.rng.uniform(0, math.tau)
            rr = self.rng.uniform(0.10, 0.30)
            self.register(self.cone("Daun_%d_%d_%d" % (level, room, i),
                                    (x + math.cos(a) * rr, y + math.sin(a) * rr, z + 0.72 + i * 0.13),
                                    0.26 - i * 0.03, 0.0, 0.62, m["foliage"], 10),
                          "interior", "click", 1.0, 0.35, 0.30 + i * 0.05)

    def _pendant(self, x, y, z, level, room):
        m = self.mats
        self.register(self.cyl("Lamp_Kabel_%d_%d" % (level, room), (x, y, z - 0.22), 0.012, 0.42, m["metal"], 8),
                      "interior", "click", 1.0, 0.3, 0.34 + room * 0.05)
        self.register(self.cone("Lamp_Cap_%d_%d" % (level, room), (x, y, z - 0.48),
                                0.06, 0.24, 0.20, m["metal"], 16),
                      "interior", "click", 1.0, 0.4, 0.38 + room * 0.05)
        self.register(self.sphere("Lamp_Bohlam_%d_%d" % (level, room), (x, y, z - 0.60),
                                  0.095, m["lamp"], 10),
                      "interior", "chime", 1.0, 0.55, 0.42 + room * 0.05)

    def _kitchen(self, x, y, z):
        m = self.mats
        self.register(self.box("Dapur_Meja", (x, y, z + 0.46), (0.62, 1.75, 0.90), m["plaster"], 0.03),
                      "interior", "click", 1.0, 0.7, 0.50)
        self.register(self.box("Dapur_Top", (x, y, z + 0.94), (0.68, 1.82, 0.08), m["concrete"], 0.02),
                      "interior", "click", 1.0, 0.5, 0.56)
        for i in range(2):
            self.register(self.box("Dapur_Kompor_%d" % i, (x, y - 0.35 + i * 0.38, z + 0.99),
                                   (0.30, 0.28, 0.018), m["metal"], 0.01),
                          "interior", "click", 1.0, 0.3, 0.62 + i * 0.04)

    def _tv(self, x, y, z):
        m = self.mats
        self.register(self.box("TV_Kabinet", (x, y, z + 0.28), (1.55, 0.38, 0.52), m["wood"], 0.03),
                      "interior", "click", 1.0, 0.6, 0.66)
        self.register(self.box("TV_Layar", (x, y + 0.05, z + 0.86), (1.30, 0.07, 0.72), m["glass"], 0.0),
                      "interior", "click", 1.0, 0.5, 0.72)

    def _bookshelf(self, x, y, z):
        m = self.mats
        self.register(self.box("Rak_Buku", (x, y, z + 0.90), (0.34, 1.30, 1.80), m["wood_dark"], 0.03),
                      "interior", "click", 1.0, 0.6, 0.80)
        for i in range(3):
            self.register(self.box("Rak_Buku_Buku_%d" % i, (x + 0.19, y - 0.30 + i * 0.34, z + 0.95),
                                   (0.06, 0.22, 0.30), m["accent"], 0.01),
                          "interior", "click", 1.0, 0.3, 0.86 + i * 0.04)

    def summary(self):
        kinds = {}
        for ev in self.events:
            kinds[ev["kind"]] = kinds.get(ev["kind"], 0) + 1
        return {
            "style": self.style.get("_style_name", "custom"),
            "seed": self.seed,
            "diorama_width_m": self.width,
            "diorama_depth_m": self.depth,
            "floors": self.floors,
            "rooms": self.rooms,
            "furniture_types": sorted(set(getattr(self, "interior_types", []))),
            "object_parts": len(self.parts),
            "construction_events": len(self.events),
            "events_by_kind": kinds,
            "roof": self.style.get("roof", "flat"),
        }
