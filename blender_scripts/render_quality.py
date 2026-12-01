"""Photographic finishing: daylight portals, exposure and bloom.

The house generator places geometry; this module makes the render read like an
architectural photograph.  It adds soft area lights just inside every window so
rooms receive realistic daylight (instead of only bounce light), animates them
with the day/night schedule, and wires a subtle glare pass in the compositor so
lamps and bright glass bloom like a real camera.
"""

import math

import bpy
from mathutils import Vector


def _has(phases, key):
    return any(p["key"] == key for p in phases)


def _by_key(phases):
    return {p["key"]: p for p in phases}


def _smooth(obj):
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
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def _plan_portals(house):
    plan = getattr(house, "plan", None)
    if not plan:
        return []
    rooms = {r["id"]: r for r in plan.get("rooms", [])}
    out = []
    for op in plan.get("openings", []):
        kind = op.get("kind")
        if kind not in ("window", "entry"):
            continue
        axis = op.get("axis")
        coord = float(op.get("coord", 0.0))
        inward = 1.0 if coord < 0 else -1.0
        zc = (op["lo"] + op["hi"]) / 2.0
        width = float(op.get("width", 1.2))
        height = max(0.6, float(op["hi"] - op["lo"]))
        room = rooms.get(op.get("room"))
        if axis == "x":
            pos = (op["center"], coord + inward * 0.32, zc)
            target = (op["center"], coord + inward * 3.0, zc - 0.15)
            size = (width * 0.80, height * 0.80)
        else:
            pos = (coord + inward * 0.32, op["center"], zc)
            target = (coord + inward * 3.0, op["center"], zc - 0.15)
            size = (width * 0.80, height * 0.80)
        if room:
            rx, ry, rz = room["center"]
            target = (rx, ry, rz + 1.1)
        out.append({"pos": pos, "target": target, "size": size,
                    "area": width * height, "tag": op.get("id")})
    out.sort(key=lambda s: s["area"], reverse=True)
    return out[:44]


def _synthetic_portals(house):
    rooms = getattr(house, "rooms", None)
    if not isinstance(rooms, list) or not rooms or not isinstance(rooms[0], dict):
        return []
    hx = getattr(house, "width", 8.0) / 2.0
    hy = getattr(house, "depth", 7.0) / 2.0
    out = []
    for room in rooms:
        center = room.get("center")
        if not center:
            continue
        x, y, z = center
        candidates = [
            (x + hx, (-hx + 0.25, y), (-hx, 1.0)),
            (hx - x, (hx - 0.25, y), (hx, -1.0)),
            (y + hy, (x, -hy + 0.25), (-hy, 1.0)),
            (hy - y, (x, hy - 0.25), (hy, -1.0)),
        ]
        _dist, (px, py), _ = min(candidates, key=lambda c: c[0])
        size = (1.8, 1.5)
        out.append({"pos": (px, py, z + 1.55),
                    "target": (x, y, z + 1.05),
                    "size": size, "area": size[0] * size[1],
                    "tag": room.get("key", "room")})
    return out[:36]


def add_window_lights(scene, house, phases, max_lights=44):
    portals = _plan_portals(house)
    if not portals:
        portals = _synthetic_portals(house)
    if not portals:
        return []
    by = _by_key(phases)
    end = phases[-1]["end_frame"]
    construction = _has(phases, "foundation") and _has(phases, "interior")
    on_frame = by["interior"]["start_frame"] if construction else 1
    finale = by.get("finale")
    lights = []
    warm = (1.0, 0.945, 0.86)
    for portal in portals[:max_lights]:
        data = bpy.data.lights.new("Daylight_%s" % portal["tag"], type="AREA")
        data.color = warm
        data.shape = "RECTANGLE"
        data.size = max(0.4, portal["size"][0])
        data.size_y = max(0.4, portal["size"][1])
        try:
            data.spread = math.radians(85.0)
        except (AttributeError, TypeError):
            pass
        try:
            data.specular_factor = 0.28
        except (AttributeError, TypeError):
            pass
        base = max(24.0, min(90.0, portal["area"] * 30.0))
        obj = bpy.data.objects.new("Daylight_%s" % portal["tag"], data)
        scene.collection.objects.link(obj)
        obj.location = portal["pos"]
        direction = Vector(portal["target"]) - Vector(portal["pos"])
        if direction.length > 1e-4:
            obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        keys = [(1, 0.0), (max(1, on_frame - 1), 0.0), (on_frame, base)]
        if finale:
            keys.append((finale["start_frame"], base))
            fade = min(end, finale["start_frame"] + max(3, (finale["end_frame"] - finale["start_frame"]) // 3))
            keys.append((fade, base * 0.16))
            keys.append((end, base * 0.10))
        else:
            keys.append((end, base))
        for frame, energy in keys:
            data.energy = energy
            data.keyframe_insert(data_path="energy", frame=frame)
        _smooth(obj)
        lights.append(obj)
    return lights


def setup_compositor(scene):
    try:
        scene.use_nodes = True
        tree = scene.node_tree
        if tree is None:
            return
        tree.nodes.clear()
        rl = tree.nodes.new("CompositorNodeRLayers")
        rl.location = (-320, 0)
        glare = tree.nodes.new("CompositorNodeGlare")
        glare.location = (-60, 0)
        glare.glare_type = "FOG_GLOW"
        glare.quality = "HIGH"
        glare.threshold = 1.15
        glare.size = 7
        glare.mix = -0.82
        comp = tree.nodes.new("CompositorNodeComposite")
        comp.location = (260, 0)
        tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], comp.inputs["Image"])
    except (AttributeError, RuntimeError, TypeError, ValueError):
        pass


def configure_quality(scene, house, phases):
    try:
        scene.view_settings.exposure = 0.0
    except (AttributeError, TypeError):
        pass
    try:
        scene.render.use_compositing = True
        scene.render.use_sequencer = False
    except (AttributeError, TypeError):
        pass
    if scene.render.engine == "CYCLES":
        try:
            scene.cycles.use_denoising = True
        except (AttributeError, TypeError):
            pass
    setup_compositor(scene)
    lights = add_window_lights(scene, house, phases)
    return {"daylight_portals": len(lights)}
