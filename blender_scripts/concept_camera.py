"""Kamera arsitektural untuk mode concept: establishing shot, orbit 360,
tur ruangan yang difokuskan ke jendela, lalu hero shot malam."""

import math

import bpy
from mathutils import Vector

import config as cfg
from architect_camera import _set_cam, _smooth

TOUR_PRIORITY = {
    "living": 0, "foyer": 1, "kitchen": 2, "dining": 3, "master": 4,
    "bedroom": 5, "bath": 6, "study": 7, "relax": 8, "family": 9,
}
SKIP_KINDS = ("corridor", "stair", "walkin", "storage", "pantry", "laundry",
              "bath")


def _has(phases, key):
    return any(p["key"] == key for p in phases)


def _pick_rooms(rooms, limit=10):
    usable = [r for r in rooms if r["kind"] not in SKIP_KINDS and r["area"] > 3.0]
    ranked = sorted(usable, key=lambda r: (TOUR_PRIORITY.get(r["kind"], 20),
                                           r["floor"], -r["area"]))
    picked = []
    for r in ranked:
        if len(picked) >= limit:
            break
        if not any(p["kind"] == r["kind"] and p["floor"] == r["floor"] for p in picked):
            picked.append(r)
    if len(picked) < min(limit, len(usable)):
        for r in ranked:
            if len(picked) >= limit:
                break
            if r not in picked:
                picked.append(r)
    picked.sort(key=lambda r: (r["floor"], TOUR_PRIORITY.get(r["kind"], 20)))
    return picked


def _place(cam, frame, pos, target, focus=None):
    _set_cam(cam, frame, pos, target)
    if focus is not None and cam.data.dof is not None:
        cam.data.dof.focus_distance = max(0.2, float(focus))
        cam.data.dof.keyframe_insert(data_path="focus_distance", frame=frame)


def _dist(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def _orbit_pos(size, height, u, start_deg=-38.0, sweep_deg=396.0,
               r0=1.30, r1=1.12, z0=0.42, z1=0.78, landscape=True):
    theta = math.radians(start_deg + sweep_deg * u)
    base = size * (1.05 if landscape else 1.55)
    radius = base * (r0 + (r1 - r0) * u)
    z = height * (z0 + (z1 - z0) * u) + 0.35 * math.sin(u * math.pi)
    return (math.sin(theta) * radius, -math.cos(theta) * radius, z)


def _room_view(house, room, index):
    """Eye-level camera inside the room, opposite the door wall.

    Keeping the camera near the corner opposite the entry door gives a wide,
    natural architectural interior shot and stops the tour from clipping
    through door leaves, wardrobes or corridor walls.
    """
    x0, y0, x1, y1 = room["rect"]
    base = room["center"][2]
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    plan = getattr(house, "plan", {})
    openings = {op["id"]: op for op in plan.get("openings", [])}
    door = room.get("door")
    if not isinstance(door, dict):
        door = openings.get(door)
    focus = getattr(house, "room_focus", {}).get(room["id"])
    fx, fy, fz = focus if focus else (cx, cy, base + 1.08)
    inset_x = min(0.95, max(0.55, (x1 - x0) * 0.22))
    inset_y = min(0.95, max(0.55, (y1 - y0) * 0.22))
    # stand in the corner opposite the furniture focus so the shot frames it
    if abs(fx - cx) < 0.25:
        cam_x = x0 + inset_x if index % 2 == 0 else x1 - inset_x
    else:
        cam_x = x0 + inset_x if fx >= cx else x1 - inset_x
    if abs(fy - cy) < 0.25:
        cam_y = y0 + inset_y if index % 2 == 0 else y1 - inset_y
    else:
        cam_y = y0 + inset_y if fy >= cy else y1 - inset_y
    if door and door.get("axis") == "y" and abs(cam_x - door["coord"]) < 0.35:
        cam_x = (x0 + x1) / 2.0
    pos = (cam_x, cam_y, base + 1.60)
    tgt = (fx, fy, base + 1.08)
    return pos, tgt


def setup_concept_camera(scene, house, phases):
    landscape = cfg.WIDTH > cfg.HEIGHT
    cam_data = bpy.data.cameras.new("Camera_Concept")
    cam_data.lens = 21.0 if landscape else 19.0
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = cfg.CAMERA_SENSOR_HEIGHT
    cam_data.clip_start = 0.06
    cam_data.clip_end = 500.0
    try:
        cam_data.dof.use_dof = True
        cam_data.dof.aperture_fstop = 5.6
    except (AttributeError, TypeError):
        pass
    cam = bpy.data.objects.new("Camera_Dokumenter", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    size = max(house.width, house.depth)
    height = house.base_z(house.floors - 1) + house.floor_h
    target_z = min(height * 0.52, house.base_z(house.floors - 1) + 1.7)
    by = {p["key"]: p for p in phases}

    construction_keys = [k for k in ("foundation", "structure", "shell", "openings",
                                     "interior", "landscape") if k in by]
    for i, key in enumerate(construction_keys):
        phase = by[key]
        span = max(1, phase["end_frame"] - phase["start_frame"])
        for j, u_local in enumerate((0.0, 0.55, 1.0)):
            frame = int(round(phase["start_frame"] + u_local * span))
            sweep = (i + u_local * 0.9) / max(1.0, len(construction_keys))
            theta = math.radians(-52.0 + 108.0 * sweep)
            radius = size * ((1.30 if landscape else 1.90) - 0.18 * sweep)
            z = height * (0.36 + 0.34 * sweep) + 0.30 * math.sin(sweep * math.pi)
            pos = (math.sin(theta) * radius, -math.cos(theta) * radius, z)
            tgt = (0.0, 0.0, target_z)
            _place(cam, frame, pos, tgt, focus=_dist(pos, tgt))

    if _has(phases, "reveal"):
        reveal = by["reveal"]
        span = max(1, reveal["end_frame"] - reveal["start_frame"])
        for j, u in enumerate((0.0, 0.45, 1.0)):
            frame = int(round(reveal["start_frame"] + u * span))
            theta = math.radians(-34.0 + 22.0 * u)
            radius = size * ((1.18 if landscape else 1.72) - 0.10 * u)
            z = height * (0.44 + 0.10 * u)
            pos = (math.sin(theta) * radius, -math.cos(theta) * radius, z)
            tgt = (0.0, 0.0, target_z)
            _place(cam, frame, pos, tgt, focus=_dist(pos, tgt))

    if _has(phases, "exterior"):
        ext = by["exterior"]
        span = max(1, ext["end_frame"] - ext["start_frame"])
        for i in range(21):
            u = i / 20.0
            frame = int(round(ext["start_frame"] + u * span))
            pos = _orbit_pos(size, height, u, -40.0, 392.0, 1.22, 1.06,
                             0.40, 0.72, landscape)
            tgt = (0.0, 0.0, target_z)
            _place(cam, frame, pos, tgt, focus=_dist(pos, tgt))

    tour_rooms = []
    if _has(phases, "tour"):
        tour = by["tour"]
        span = max(1, tour["end_frame"] - tour["start_frame"])
        tour_rooms = _pick_rooms(house.rooms, limit=10)
        n = max(1, len(tour_rooms))
        stops = []
        for i, room in enumerate(tour_rooms):
            start = int(round(tour["start_frame"] + (i / float(n)) * span))
            end = int(round(tour["start_frame"] + ((i + 1) / float(n)) * span))
            pos, tgt = _room_view(house, room, i)
            stops.append((max(tour["start_frame"], start),
                          min(tour["end_frame"], end), pos, tgt))
        for i, (start, end, pos, tgt) in enumerate(stops):
            push = tuple(Vector(pos) + (Vector(tgt) - Vector(pos)) * 0.24)
            hold_end = max(start + 1, end - 1)
            _place(cam, start, pos, tgt, focus=_dist(pos, tgt))
            _place(cam, hold_end, push, tgt, focus=_dist(push, tgt))
            # hold the pushed framing until one frame before the next cut so
            # the camera never interpolates through the separating wall
            if i + 1 < len(stops):
                next_start = stops[i + 1][0]
                if next_start - 1 > hold_end:
                    _place(cam, next_start - 1, push, tgt, focus=_dist(push, tgt))

    if _has(phases, "finale"):
        fin = by["finale"]
        span = max(1, fin["end_frame"] - fin["start_frame"])
        start = (size * 1.05, -size * 1.48, 1.75)
        mid = (math.sin(math.radians(-30)) * size * 1.35,
               -math.cos(math.radians(-30)) * size * 1.35, height * 0.78)
        end = (size * 0.85, -size * 1.25, height * 1.20)
        for u, pos, tgt in ((0.0, start, (0.0, 0.0, 1.75)),
                            (0.45, mid, (0.0, 0.0, target_z)),
                            (1.0, end, (0.0, 0.0, target_z))):
            frame = int(round(fin["start_frame"] + u * span))
            _place(cam, frame, pos, tgt, focus=_dist(pos, tgt))
    _smooth(cam)

    events = [{"object": "camera", "phase": "foundation", "kind": "whoosh",
               "frame": 1, "end_frame": 1, "strength": 0.60}]
    if _has(phases, "exterior"):
        events.append({"object": "kamera", "phase": "exterior", "kind": "whoosh",
                       "frame": by["exterior"]["start_frame"],
                       "end_frame": by["exterior"]["start_frame"], "strength": 0.55})
    if _has(phases, "tour"):
        tour = by["tour"]
        span = max(1, tour["end_frame"] - tour["start_frame"])
        n = max(1, len(tour_rooms))
        for i, room in enumerate(tour_rooms):
            if room["kind"] in ("living", "kitchen", "dining", "master",
                                "bedroom", "bath", "study", "family", "relax"):
                frame = int(round(tour["start_frame"] + ((i + 0.5) / n) * span))
                events.append({"object": "ruangan:" + room["id"], "phase": "tour",
                               "kind": "chime", "frame": frame, "end_frame": frame,
                               "strength": 0.5})
    info = {
        "mode": "concept",
        "lens_mm": cam_data.lens,
        "orientation": "landscape" if landscape else "portrait",
        "phases": [p["key"] for p in phases],
        "tour_rooms": [r["id"] for r in tour_rooms],
        "dof_fstop": 5.6,
    }
    return cam, info, events
