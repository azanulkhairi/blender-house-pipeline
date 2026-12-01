"""Kamera 9:16 orbit sinematik dan transisi pencahayaan siang -> senja -> malam."""

import math

import bpy
from mathutils import Vector

import config as cfg
from materials import set_emission
from sky import setup_gradient_world


def _smooth_curves(obj):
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
    if curves is not None:
        _smooth_curves_on(curves)
        return
    for layer in getattr(action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                _smooth_curves_on(bag.fcurves)


def _smooth_curves_on(curves):
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.handle_left_type = "AUTO_CLAMPED"
            kp.handle_right_type = "AUTO_CLAMPED"


def _ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def setup_camera(scene, house, phases):
    lens = cfg.CAMERA_FOCAL_MM
    tan_v = cfg.CAMERA_SENSOR_HEIGHT / (2.0 * lens)
    tan_h = tan_v * cfg.ASPECT
    half_w = max(house.width, house.depth) * 0.52 + 0.30
    half_h = (house.floors * house.level_h + 1.4) * 0.5
    dist_h = half_w / tan_h * cfg.CAMERA_MARGIN
    dist_v = half_h / tan_v * cfg.CAMERA_MARGIN
    radius = max(dist_h, dist_v)

    cam_data = bpy.data.cameras.new("Camera_9x16")
    cam_data.lens = lens
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = cfg.CAMERA_SENSOR_HEIGHT
    cam_data.clip_start = 0.1
    cam_data.clip_end = 200.0
    cam = bpy.data.objects.new("Camera_Sinematik", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    target = (0.0, 0.0, cfg.CAMERA_TARGET_Z)
    total = phases[-1]["end_frame"]
    key_count = 7
    for i in range(key_count):
        u = i / (key_count - 1)
        frame = int(round(1 + u * (total - 1)))
        e = _ease(u)
        theta = math.radians(cfg.ORBIT_MIN_DEG + (cfg.ORBIT_MAX_DEG - cfg.ORBIT_MIN_DEG) * e)
        r = radius * (1.075 - 0.135 * e)
        x = target[0] + math.sin(theta) * r
        y = target[1] - math.cos(theta) * r
        z = target[2] + r * 0.11 + 0.25 * math.sin(u * math.pi)
        cam.location = (x, y, z)
        direction = Vector((target[0] - x, target[1] - y, target[2] - z))
        cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=frame)
        cam.keyframe_insert(data_path="rotation_euler", frame=frame)
    _smooth_curves(cam)
    return cam, {"radius": round(radius, 2), "focal_mm": lens, "orbit_deg": [cfg.ORBIT_MIN_DEG, cfg.ORBIT_MAX_DEG]}


def _make_sun(scene):
    data = bpy.data.lights.new("Sun_Siang", type="SUN")
    data.angle = math.radians(6.0)
    obj = bpy.data.objects.new("Sun_Siang", data)
    scene.collection.objects.link(obj)
    obj.rotation_euler = (math.radians(38.0), math.radians(-18.0), math.radians(28.0))
    return obj


def _make_area(scene, name, location, size, rotation, color):
    data = bpy.data.lights.new(name, type="AREA")
    data.shape = "DISK"
    data.size = size
    data.color = color
    data.energy = 0.0
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    return obj


def setup_lighting(scene, house, phases, materials):
    sun = _make_sun(scene)
    warm = _make_area(scene, "Area_Hangat_Depan",
                      (0.0, -house.depth * 0.92, 3.4), 5.0,
                      (math.radians(62.0), 0.0, 0.0), (1.0, 0.62, 0.30))
    top = _make_area(scene, "Area_Atap_Lembut",
                     (0.0, 0.0, house.floors * house.level_h + 1.2), 6.0,
                     (0.0, 0.0, 0.0), (0.85, 0.90, 1.0))

    night_start = next(p["start_frame"] for p in phases if p["key"] == "night")
    dusk_start = int(night_start - 0.30 * cfg.FPS)
    end = phases[-1]["end_frame"]

    sun_keys = [
        (1, 1.65, (1.0, 0.95, 0.86)),
        (dusk_start, 1.35, (1.0, 0.74, 0.46)),
        (night_start, 0.85, (1.0, 0.44, 0.20)),
        (end, 0.14, (0.42, 0.55, 0.82)),
    ]
    for frame, energy, color in sun_keys:
        sun.data.energy = energy
        sun.data.color = color
        sun.data.keyframe_insert(data_path="energy", frame=frame)
        sun.data.keyframe_insert(data_path="color", frame=frame)

    world_keys = [
        (1, (0.60, 0.76, 0.98, 1.0), (0.10, 0.28, 0.72, 1.0), 0.52),
        (dusk_start, (0.98, 0.46, 0.20, 1.0), (0.18, 0.18, 0.40, 1.0), 0.46),
        (night_start, (0.22, 0.12, 0.15, 1.0), (0.012, 0.014, 0.035, 1.0), 0.30),
        (end, (0.03, 0.04, 0.08, 1.0), (0.002, 0.004, 0.014, 1.0), 0.20),
    ]
    setup_gradient_world(scene, world_keys)

    for frame, energy in [(1, 0.0), (dusk_start, 100.0), (night_start, 300.0), (end, 620.0)]:
        warm.data.energy = energy
        warm.data.keyframe_insert(data_path="energy", frame=frame)
    for frame, energy in [(1, 160.0), (dusk_start, 120.0), (night_start, 50.0), (end, 15.0)]:
        top.data.energy = energy
        top.data.keyframe_insert(data_path="energy", frame=frame)

    lamp_mat = materials.get("lamp")
    if lamp_mat:
        for frame, strength in [(1, 0.0), (dusk_start, 0.4), (night_start, 3.0), (end, 8.0)]:
            set_emission(lamp_mat, strength, frame=frame)

    for obj in (sun, warm, top):
        _smooth_curves(obj)
    return {"sun": sun, "warm": warm, "top": top, "dusk_frame": dusk_start, "night_frame": night_start}
