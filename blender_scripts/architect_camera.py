"""Cinematic camera: 360-degree exterior orbit, then room-by-room walkthrough."""

import math

import bpy
from mathutils import Vector

import config as cfg
from materials import set_emission
from sky import setup_gradient_world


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


def _set_cam(cam, frame, pos, target):
    cam.location = pos
    direction = Vector(target) - Vector(pos)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert(data_path="location", frame=frame)
    cam.keyframe_insert(data_path="rotation_euler", frame=frame)


def setup_architect_camera(scene, house, phases):
    exterior, interior, finale = phases
    cam_data = bpy.data.cameras.new("Camera_Arsitektur")
    landscape = cfg.WIDTH > cfg.HEIGHT
    cam_data.lens = 20.0 if landscape else 18.0
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = cfg.CAMERA_SENSOR_HEIGHT
    cam_data.clip_start = 0.08
    cam_data.clip_end = 200.0
    cam = bpy.data.objects.new("Camera_Walkthrough", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    target_ext = (0.0, 0.0, 3.5)
    orbit_frames = 15
    r_start = 10.8 if landscape else 17.5
    r_end = 9.2 if landscape else 14.9
    z_start = 4.0 if landscape else 4.4
    z_gain = 2.4 if landscape else 3.4
    for i in range(orbit_frames):
        u = i / (orbit_frames - 1)
        frame = int(round(1 + u * (exterior["end_frame"] - 1)))
        theta = math.radians(-42.0 + 384.0 * u)
        radius = r_start + (r_end - r_start) * u
        z = z_start + z_gain * u + 0.35 * math.sin(u * math.pi)
        pos = (math.sin(theta) * radius, -math.cos(theta) * radius, z)
        _set_cam(cam, frame, pos, target_ext)

    stops = [
        (0.00, (-3.1, -6.2, 2.30), (-3.1, -3.8, 2.00), "approach"),
        (0.07, (-3.1, -2.65, 2.25), (-1.2, -1.3, 1.85), "foyer"),
        (0.17, (-1.00, -3.10, 2.25), (1.30, -0.80, 1.75), "living"),
        (0.30, (0.20, 0.70, 2.25), (-2.80, 2.60, 1.75), "kitchen"),
        (0.42, (0.60, 0.70, 2.25), (3.20, 2.70, 1.75), "dining"),
        (0.51, (3.35, -0.50, 2.30), (3.35, 1.80, 3.90), "stairs-lower"),
        (0.59, (3.35, 1.60, 4.70), (3.35, 2.40, 5.30), "stairs-upper"),
        (0.69, (-0.60, -3.10, 5.45), (2.20, -1.20, 4.95), "bedroom"),
        (0.78, (-0.95, -1.85, 5.45), (-1.20, 0.20, 5.20), "bedroom-door"),
        (0.86, (-1.20, 0.80, 5.45), (-3.10, 2.60, 4.95), "bath"),
        (0.93, (-0.90, 0.20, 5.45), (1.00, 1.20, 5.20), "study-door"),
        (1.00, (-0.80, 0.80, 5.45), (2.80, 2.80, 4.95), "study"),
    ]
    span = interior["end_frame"] - interior["start_frame"]
    for u, pos, tgt, label in stops:
        frame = int(round(interior["start_frame"] + u * span))
        _set_cam(cam, frame, pos, tgt)

    f_start = finale["start_frame"]
    f_end = finale["end_frame"]
    _set_cam(cam, f_start, (1.30, -3.90, 5.45), (0.0, 0.0, 3.60))
    _set_cam(cam, int(round(f_start + (f_end - f_start) * 0.35)),
             (1.20, -6.00, 5.30), (0.0, 0.0, 3.60))
    _set_cam(cam, f_end, (9.50, -11.00, 6.40), (0.0, 0.0, 3.50))
    _smooth(cam)

    events = [{"object": "camera", "phase": "exterior", "kind": "whoosh",
               "frame": 1, "end_frame": 1, "strength": 0.75}]
    for u, pos, tgt, label in stops:
        if label in ("living", "kitchen", "dining", "bedroom", "bath", "study"):
            frame = int(round(interior["start_frame"] + u * span))
            events.append({"object": "ruangan:" + label, "phase": "interior",
                           "kind": "chime", "frame": frame, "end_frame": frame,
                           "strength": 0.55})
    info = {
        "mode": "architect",
        "exterior_frames": [exterior["start_frame"], exterior["end_frame"]],
        "interior_frames": [interior["start_frame"], interior["end_frame"]],
        "tour_stops": [s[3] for s in stops],
        "focal_mm": cam_data.lens,
        "orbit_deg": [-42, 342],
    }
    return cam, info, events


def setup_architect_lighting(scene, house, phases, materials):
    exterior, interior, finale = phases
    sun_data = bpy.data.lights.new("Arsitektur_Sun", type="SUN")
    sun_data.angle = math.radians(4.0)
    sun = bpy.data.objects.new("Arsitektur_Sun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(42.0), math.radians(-22.0), math.radians(32.0))

    keys = [
        (1, 2.45, (1.0, 0.96, 0.90)),
        (exterior["end_frame"], 1.55, (1.0, 0.78, 0.54)),
        (interior["end_frame"], 0.42, (0.72, 0.66, 0.78)),
        (finale["end_frame"], 0.10, (0.40, 0.52, 0.82)),
    ]
    for frame, energy, color in keys:
        sun.data.energy = energy
        sun.data.color = color
        sun.data.keyframe_insert(data_path="energy", frame=frame)
        sun.data.keyframe_insert(data_path="color", frame=frame)

    world_keys = [
        (1, (0.58, 0.74, 0.96, 1.0), (0.10, 0.28, 0.72, 1.0), 0.66),
        (exterior["end_frame"], (0.90, 0.70, 0.50, 1.0), (0.22, 0.32, 0.55, 1.0), 0.58),
        (interior["end_frame"], (0.20, 0.12, 0.12, 1.0), (0.010, 0.015, 0.035, 1.0), 0.30),
        (finale["end_frame"], (0.03, 0.04, 0.08, 1.0), (0.002, 0.004, 0.014, 1.0), 0.18),
    ]
    world = setup_gradient_world(scene, world_keys)

    room_lights = []
    for i, room in enumerate(house.rooms):
        data = bpy.data.lights.new("Lampu_%s" % room["key"], type="POINT")
        data.color = (1.0, 0.82, 0.62)
        data.shadow_soft_size = 0.6
        try:
            data.use_shadow = False
        except (AttributeError, TypeError):
            pass
        obj = bpy.data.objects.new("Lampu_%s" % room["key"], data)
        scene.collection.objects.link(obj)
        x, y, z = room["center"]
        obj.location = (x, y, z + 2.35 if room["floor"] == 0 else z + 2.45)
        for frame, energy in [(1, 0.0), (exterior["end_frame"], 55.0),
                              (interior["start_frame"] + i * 12, 180.0),
                              (finale["end_frame"], 240.0)]:
            data.energy = energy
            data.keyframe_insert(data_path="energy", frame=frame)
        room_lights.append(obj)

    lamp_mat = materials.get("lamp")
    if lamp_mat:
        for frame, strength in [(1, 0.0), (exterior["end_frame"], 1.0),
                                (interior["start_frame"], 4.5),
                                (finale["end_frame"], 9.0)]:
            set_emission(lamp_mat, strength, frame=frame)

    for obj in [sun] + room_lights:
        _smooth(obj)
    return {"sun": sun, "room_lights": len(room_lights), "world": world}
