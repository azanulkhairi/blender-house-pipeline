"""Camera & lighting untuk mode fullhouse: konstruksi -> jadi -> eksterior -> room tour."""

import math

import bpy
from mathutils import Vector

import config as cfg
from architect_camera import _set_cam, _smooth
from materials import set_emission
from sky import setup_gradient_world


def _has(phases, key):
    return any(p["key"] == key for p in phases)


def setup_fullhouse_camera(scene, house, phases):
    landscape = cfg.WIDTH > cfg.HEIGHT
    cam_data = bpy.data.cameras.new("Camera_Fullhouse")
    cam_data.lens = 20.0 if landscape else 18.0
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = cfg.CAMERA_SENSOR_HEIGHT
    cam_data.clip_start = 0.08
    cam_data.clip_end = 200.0
    cam = bpy.data.objects.new("Camera_Dokumenter", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    by = {p["key"]: p for p in phases}
    construction_keys = [k for k in ("foundation", "structure", "shell", "openings",
                                     "interior", "landscape") if k in by]
    r_const = 13.5 if landscape else 19.5
    for i, key in enumerate(construction_keys):
        phase = by[key]
        for u in (0.0, 0.55):
            frame = int(round(phase["start_frame"] + u * (phase["end_frame"] - phase["start_frame"])))
            sweep = (i + u) / max(1, len(construction_keys))
            theta = math.radians(-58.0 + 116.0 * sweep)
            radius = r_const - 1.4 * sweep
            z = 5.2 + 2.2 * sweep
            pos = (math.sin(theta) * radius, -math.cos(theta) * radius, z)
            _set_cam(cam, frame, pos, (0.0, 0.0, 3.5))

    reveal = by["reveal"]
    r_reveal = 11.8 if landscape else 17.0
    _set_cam(cam, reveal["start_frame"], (math.sin(math.radians(-20)) * r_reveal,
                                          -math.cos(math.radians(-20)) * r_reveal, 5.6),
             (0.0, 0.0, 3.5))
    _set_cam(cam, reveal["end_frame"], (-1.0, -r_reveal * 0.92, 5.0), (0.0, 0.0, 3.4))

    if _has(phases, "exterior"):
        ext = by["exterior"]
        r_start, r_end = (10.8, 9.2) if landscape else (17.5, 14.9)
        z_start, z_gain = (4.0, 2.4) if landscape else (4.4, 3.4)
        for i in range(15):
            u = i / 14
            frame = int(round(ext["start_frame"] + u * (ext["end_frame"] - ext["start_frame"])))
            theta = math.radians(-42.0 + 384.0 * u)
            radius = r_start + (r_end - r_start) * u
            z = z_start + z_gain * u + 0.35 * math.sin(u * math.pi)
            _set_cam(cam, frame, (math.sin(theta) * radius, -math.cos(theta) * radius, z),
                     (0.0, 0.0, 3.5))

    if _has(phases, "tour"):
        tour = by["tour"]
        stops = [
            (0.00, (-3.1, -6.2, 2.30), (-3.1, -3.8, 2.00)),
            (0.07, (-3.1, -2.65, 2.25), (-1.2, -1.3, 1.85)),
            (0.17, (-1.00, -3.10, 2.25), (1.30, -0.80, 1.75)),
            (0.30, (0.20, 0.70, 2.25), (-2.80, 2.60, 1.75)),
            (0.42, (0.60, 0.70, 2.25), (3.20, 2.70, 1.75)),
            (0.51, (3.35, -0.50, 2.30), (3.35, 1.80, 3.90)),
            (0.59, (3.35, 1.60, 4.70), (3.35, 2.40, 5.30)),
            (0.69, (-0.60, -3.10, 5.45), (2.20, -1.20, 4.95)),
            (0.78, (-0.95, -1.85, 5.45), (-1.20, 0.20, 5.20)),
            (0.86, (-1.20, 0.80, 5.45), (-3.10, 2.60, 4.95)),
            (0.93, (-0.90, 0.20, 5.45), (1.00, 1.20, 5.20)),
            (1.00, (-0.80, 0.80, 5.45), (2.80, 2.80, 4.95)),
        ]
        span = tour["end_frame"] - tour["start_frame"]
        for u, pos, tgt in stops:
            _set_cam(cam, int(round(tour["start_frame"] + u * span)), pos, tgt)

    if _has(phases, "finale"):
        fin = by["finale"]
        _set_cam(cam, fin["start_frame"], (1.30, -3.90, 5.45), (0.0, 0.0, 3.60))
        _set_cam(cam, int(round(fin["start_frame"] + (fin["end_frame"] - fin["start_frame"]) * 0.35)),
                 (1.20, -6.00, 5.30), (0.0, 0.0, 3.60))
        _set_cam(cam, fin["end_frame"], (9.50, -11.00, 6.40), (0.0, 0.0, 3.50))
    _smooth(cam)

    events = [{"object": "camera", "phase": "foundation", "kind": "whoosh",
               "frame": 1, "end_frame": 1, "strength": 0.65}]
    if _has(phases, "exterior"):
        events.append({"object": "kamera", "phase": "exterior", "kind": "whoosh",
                       "frame": by["exterior"]["start_frame"],
                       "end_frame": by["exterior"]["start_frame"], "strength": 0.6})
    if _has(phases, "tour"):
        tour = by["tour"]
        span = tour["end_frame"] - tour["start_frame"]
        for label, u in (("living", 0.17), ("kitchen", 0.30), ("dining", 0.42),
                         ("bedroom", 0.69), ("bath", 0.86), ("study", 1.00)):
            frame = int(round(tour["start_frame"] + u * span))
            events.append({"object": "ruangan:" + label, "phase": "tour",
                           "kind": "chime", "frame": frame, "end_frame": frame,
                           "strength": 0.5})
    info = {
        "mode": "fullhouse",
        "lens_mm": cam_data.lens,
        "orientation": "landscape" if landscape else "portrait",
        "phases": [p["key"] for p in phases],
    }
    return cam, info, events


def setup_fullhouse_lighting(scene, house, phases, materials):
    by = {p["key"]: p for p in phases}
    reveal = by["reveal"]
    has_ext = _has(phases, "exterior")
    has_tour = _has(phases, "tour")
    has_fin = _has(phases, "finale")
    end = phases[-1]["end_frame"]

    sun_data = bpy.data.lights.new("Fullhouse_Sun", type="SUN")
    sun_data.angle = math.radians(4.5)
    sun = bpy.data.objects.new("Fullhouse_Sun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(40.0), math.radians(-20.0), math.radians(30.0))
    sun_keys = [(1, 2.35, (1.0, 0.96, 0.90)),
                (reveal["start_frame"], 1.95, (1.0, 0.90, 0.78)),
                (reveal["end_frame"], 1.70, (1.0, 0.84, 0.66))]
    if has_ext:
        sun_keys.append((by["exterior"]["end_frame"], 1.35, (1.0, 0.72, 0.46)))
    if has_tour:
        sun_keys.append((by["tour"]["end_frame"], 0.42, (0.72, 0.66, 0.78)))
    if has_fin:
        sun_keys.append((end, 0.10, (0.40, 0.52, 0.82)))
    else:
        sun_keys.append((end, 0.55, (0.85, 0.60, 0.45)))
    for frame, energy, color in sun_keys:
        sun.data.energy = energy
        sun.data.color = color
        sun.data.keyframe_insert(data_path="energy", frame=frame)
        sun.data.keyframe_insert(data_path="color", frame=frame)

    world_keys = [
        (1, (0.58, 0.74, 0.96, 1.0), (0.10, 0.28, 0.72, 1.0), 0.66),
        (reveal["end_frame"], (0.82, 0.86, 0.92, 1.0), (0.16, 0.34, 0.70, 1.0), 0.62),
    ]
    if has_ext:
        world_keys.append((by["exterior"]["end_frame"],
                           (0.92, 0.66, 0.42, 1.0), (0.20, 0.30, 0.52, 1.0), 0.55))
    if has_tour:
        world_keys.append((by["tour"]["end_frame"], (0.20, 0.12, 0.12, 1.0),
                           (0.010, 0.015, 0.035, 1.0), 0.30))
    if has_fin:
        world_keys.append((end, (0.03, 0.04, 0.08, 1.0),
                           (0.002, 0.004, 0.014, 1.0), 0.18))
    else:
        world_keys.append((end, (0.30, 0.16, 0.12, 1.0),
                           (0.02, 0.03, 0.09, 1.0), 0.32))
    setup_gradient_world(scene, world_keys)

    room_lights = []
    for i, room in enumerate(house.rooms):
        data = bpy.data.lights.new("Full_Lampu_%s" % room["key"], type="POINT")
        data.color = (1.0, 0.82, 0.62)
        data.shadow_soft_size = 0.6
        try:
            data.use_shadow = False
        except (AttributeError, TypeError):
            pass
        obj = bpy.data.objects.new("Full_Lampu_%s" % room["key"], data)
        scene.collection.objects.link(obj)
        x, y, z = room["center"]
        obj.location = (x, y, z + (2.35 if room["floor"] == 0 else 2.45))
        keys = [(1, 0.0), (reveal["start_frame"], 55.0),
                (min(end, reveal["end_frame"] + 60 + i * 8), 180.0)]
        if has_fin:
            keys.append((end, 240.0))
        for frame, energy in keys:
            data.energy = energy
            data.keyframe_insert(data_path="energy", frame=frame)
        room_lights.append(obj)

    lamp_mat = materials.get("lamp")
    if lamp_mat:
        lamp_keys = [(1, 0.0), (reveal["start_frame"], 1.0), (reveal["end_frame"], 4.0)]
        if has_fin:
            lamp_keys.append((end, 9.0))
        for frame, strength in lamp_keys:
            set_emission(lamp_mat, strength, frame=frame)

    for obj in [sun] + room_lights:
        _smooth(obj)
    return {"sun": sun, "room_lights": len(room_lights)}
