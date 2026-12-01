"""Architectural floor-plan generator (pure Python, no bpy).

This module turns a short brief (luas, lantai, kamar tidur, kamar mandi, gaya)
into a realistic, buildable floor plan instead of a rigid grid:

* zoning: public / private / service / circulation
* a central corridor with a stair core aligned on every floor
* rooms sized from a target program (areas) and balanced to a sensible width
* entrance, interior doors and windows sized by room function
* wall + opening schedules that both the Blender builder and the SVG
  presentation sheet consume.

Everything here is deterministic for a given seed and free of Blender imports so
it can be unit-tested with plain Python.
"""

import math
import random

WALL_T = 0.18
SLAB_T = 0.22
FLOOR_H = 3.05
GROUND_Z = 0.70
CORRIDOR_W = 1.15

ROOM_META = {
    "foyer": {"name": "Foyer", "zone": "public"},
    "living": {"name": "Ruang Keluarga", "zone": "public"},
    "family": {"name": "Ruang Keluarga 2", "zone": "public"},
    "dining": {"name": "Ruang Makan", "zone": "public"},
    "kitchen": {"name": "Dapur", "zone": "service"},
    "pantry": {"name": "Pantry", "zone": "service"},
    "laundry": {"name": "Ruang Cuci", "zone": "service"},
    "storage": {"name": "Gudang", "zone": "service"},
    "bath": {"name": "Kamar Mandi", "zone": "service"},
    "master": {"name": "Kamar Utama", "zone": "private"},
    "bedroom": {"name": "Kamar Tidur", "zone": "private"},
    "study": {"name": "Ruang Kerja", "zone": "private"},
    "relax": {"name": "Ruang Santai", "zone": "private"},
    "walkin": {"name": "Walk-in Closet", "zone": "private"},
    "stair": {"name": "Tangga", "zone": "circulation"},
    "corridor": {"name": "Koridor", "zone": "circulation"},
}

MIN_WIDTH = {
    "foyer": 2.0, "living": 3.2, "family": 3.0, "dining": 2.8,
    "kitchen": 2.4, "pantry": 1.8, "laundry": 1.8, "storage": 1.6,
    "bath": 1.8, "master": 3.2, "bedroom": 2.6, "study": 2.4,
    "relax": 2.6, "walkin": 1.6, "stair": 2.4, "corridor": 0.0,
}

# (sill above floor, head above floor, maximum opening width)
WINDOW_SPEC = {
    "foyer": (0.30, 2.30, 1.4),
    "living": (0.30, 2.55, 3.6),
    "family": (0.40, 2.45, 3.2),
    "dining": (0.75, 2.35, 2.8),
    "kitchen": (1.05, 2.20, 2.4),
    "pantry": (1.20, 2.15, 1.4),
    "laundry": (1.25, 2.15, 1.2),
    "storage": (1.50, 2.15, 1.0),
    "bath": (1.55, 2.25, 1.2),
    "master": (0.55, 2.45, 3.4),
    "bedroom": (0.85, 2.30, 2.6),
    "study": (0.75, 2.30, 2.6),
    "relax": (0.55, 2.45, 3.0),
    "walkin": (1.40, 2.20, 1.2),
    "stair": (1.00, 2.40, 1.4),
    "corridor": (0.95, 2.30, 0.9),
}

DOOR_SPEC = {
    "foyer": (2.30, 1.10), "living": (2.25, 1.20), "family": (2.25, 1.10),
    "dining": (2.20, 1.10), "kitchen": (2.20, 1.00), "pantry": (2.10, 0.85),
    "laundry": (2.10, 0.85), "storage": (2.10, 0.80), "bath": (2.10, 0.80),
    "master": (2.10, 0.95), "bedroom": (2.10, 0.90), "study": (2.10, 0.90),
    "relax": (2.10, 1.00), "walkin": (2.10, 0.80), "stair": (2.10, 1.00),
}
ENTRY_DOOR = (2.35, 1.15)

EPS = 1e-6


def _r(value, nd=4):
    return round(float(value), nd)


def _target_area(kind, floor_area):
    """Target gross area (m2) for a room kind within a floor plate."""
    table = {
        "foyer": max(5.0, min(9.0, 0.05 * floor_area)),
        "living": max(16.0, 0.26 * floor_area),
        "family": max(11.0, 0.12 * floor_area),
        "dining": max(9.0, 0.11 * floor_area),
        "kitchen": max(8.0, 0.10 * floor_area),
        "pantry": max(3.5, 0.035 * floor_area),
        "laundry": max(4.0, 0.045 * floor_area),
        "storage": max(3.0, 0.030 * floor_area),
        "bath": max(3.5, 0.040 * floor_area),
        "master": max(14.0, 0.20 * floor_area),
        "bedroom": max(10.0, 0.12 * floor_area),
        "study": max(8.0, 0.080 * floor_area),
        "relax": max(9.0, 0.095 * floor_area),
        "walkin": max(3.5, 0.035 * floor_area),
    }
    return table.get(kind, max(8.0, 0.08 * floor_area))


def footprint(area_m2, floors):
    """Return (width, depth) of the per-floor plate with a pleasing ratio."""
    floors = max(1, int(floors))
    plate = max(46.0, float(area_m2) / floors)
    width = max(7.6, math.sqrt(plate * 1.25))
    depth = max(6.9, plate / width)
    return _r(width, 2), _r(depth, 2)


def base_z(floor):
    return GROUND_Z + floor * FLOOR_H


def _allocate_bedrooms(bedrooms, floors):
    counts = {f: 0 for f in range(floors)}
    if bedrooms <= 0:
        return counts, False
    if floors <= 1:
        counts[0] = bedrooms
        return counts, False
    ground_bed = 1 if (floors == 2 and bedrooms >= 4) else 0
    counts[0] = ground_bed
    remaining = bedrooms - ground_bed
    upper = floors - 1
    per = remaining // upper
    extra = remaining % upper
    for k in range(upper):
        counts[k + 1] = per + (1 if k < extra else 0)
    if remaining > 0 and counts[1] == 0:
        for ff in range(2, floors):
            if counts[ff] > 0:
                counts[ff] -= 1
                counts[1] += 1
                break
    return counts, bool(ground_bed)


def _allocate_bathrooms(bathrooms, floors):
    bathrooms = max(1, bathrooms)
    counts = {f: 0 for f in range(floors)}
    if floors <= 1:
        counts[0] = bathrooms
        return counts, bathrooms
    ground = 1
    counts[0] = ground
    remaining = bathrooms - ground
    upper = floors - 1
    per = remaining // upper
    extra = remaining % upper
    for k in range(upper):
        counts[k + 1] = per + (1 if k < extra else 0)
    return counts, ground


def _program(brief, floors, width=10.0):
    """Turn the brief into a zone-aware room program per band.

    Floor 0 reads like a real house: guest/entry/living front band and a
    kitchen-dining-service rear band.  Upper floors place the master suite
    (master + walk-in closet + en-suite bathroom) together in one band so the
    rooms can share internal doors instead of hanging off the corridor.
    """
    bedrooms = max(0, int(brief.get("bedrooms") or 3))
    bathrooms = max(1, int(brief.get("bathrooms") or 2))
    bed_counts, ground_bed = _allocate_bedrooms(bedrooms, floors)
    bath_counts, ground_bath = _allocate_bathrooms(bathrooms, floors)
    program = {}
    for floor in range(floors):
        front = []
        back = []
        if floor == 0:
            front = ["foyer", "living"]
            back = ["kitchen", "dining"]
            if bath_counts.get(0):
                back.extend(["bath"] * bath_counts.get(0, 0))
            if bed_counts.get(0):
                front.extend(["bedroom"] * bed_counts.get(0, 0))
        else:
            n_bed = bed_counts.get(floor, 0)
            n_bath = bath_counts.get(floor, 0)
            if floor == 1 and n_bed > 0:
                front.append("master")
                front.append("walkin")
                if n_bath > 0:
                    front.append("bath")
                    n_bath -= 1
                n_bed -= 1
            if width >= 11.0 and n_bed > 0:
                front.append("bedroom")
                n_bed -= 1
            back.extend(["bedroom"] * n_bed)
            back.extend(["bath"] * n_bath)
            if not back:
                back = ["study"]
            if not front:
                front = ["family" if floor % 2 == 1 else "relax"]
        program[floor] = {"front": front, "back": back}
    return program, bedrooms, bathrooms


# Pairs of rooms that are expected to connect directly (not through corridor).
# The value is the kind of connection: a wide cased opening for open-plan
# living, a normal door for service/closet/en-suite rooms.
ADJACENCY = {
    frozenset(("foyer", "living")): "opening",
    frozenset(("living", "dining")): "opening",
    frozenset(("living", "family")): "opening",
    frozenset(("living", "relax")): "opening",
    frozenset(("family", "relax")): "opening",
    frozenset(("dining", "kitchen")): "opening",
    frozenset(("dining", "pantry")): "door",
    frozenset(("kitchen", "pantry")): "door",
    frozenset(("kitchen", "laundry")): "door",
    frozenset(("master", "walkin")): "opening",
    frozenset(("master", "bath")): "door",
    frozenset(("walkin", "bath")): "door",
    frozenset(("bedroom", "study")): "door",
}


def _apportion(weights, total_len, min_widths):
    """Split a band length into widths proportional to weights, honouring mins."""
    n = len(weights)
    if n == 0:
        return []
    weights = [max(0.0, float(w)) for w in weights]
    widths = [0.0] * n
    idx = list(range(n))
    remaining = float(total_len)
    while idx:
        if remaining <= EPS:
            for i in idx:
                widths[i] = 0.0
            break
        total = sum(weights[i] for i in idx)
        if total <= EPS:
            share = remaining / len(idx)
            for i in idx:
                widths[i] = share
            break
        provisional = {i: remaining * weights[i] / total for i in idx}
        below = [i for i in idx if provisional[i] < min_widths[i] - EPS]
        if not below:
            for i in idx:
                widths[i] = provisional[i]
            break
        if len(below) == len(idx):
            share = remaining / len(idx)
            for i in idx:
                widths[i] = share
            break
        for i in below:
            widths[i] = min_widths[i]
            remaining -= min_widths[i]
        idx = [i for i in idx if i not in below]
    return widths


def _balance_band(kinds, floor_area, total_len, zone, floor=0):
    """Grow a band program so no single room becomes implausibly wide."""
    kinds = list(kinds)
    if zone == "front":
        fillers = ["family", "relax"] if floor == 0 else ["study", "walkin", "relax"]
    else:
        fillers = ["pantry", "laundry", "storage"] if floor == 0 else \
            ["study", "storage", "laundry"]
    max_width = 6.4 if zone == "front" else 5.6
    max_rooms = 3 if zone == "front" else 4
    for _ in range(6):
        weights = [_target_area(k, floor_area) for k in kinds]
        mins = [MIN_WIDTH.get(k, 2.0) for k in kinds]
        widths = _apportion(weights, total_len, mins)
        if not widths:
            break
        biggest = max(range(len(kinds)), key=lambda i: widths[i])
        if widths[biggest] > max_width and len(kinds) < max_rooms and fillers:
            filler = fillers.pop(0)
            kinds.insert(biggest + 1, filler)
            continue
        break
    weights = [_target_area(k, floor_area) for k in kinds]
    mins = [MIN_WIDTH.get(k, 2.0) for k in kinds]
    widths = _apportion(weights, total_len, mins)
    return kinds, widths


def _room_name(kind, counters):
    meta = ROOM_META.get(kind, {"name": kind.title(), "zone": "service"})
    base = meta["name"]
    numbered = kind in ("bedroom", "bath", "study", "relax", "storage", "pantry",
                        "family", "walkin")
    if not numbered:
        return base
    counters[kind] = counters.get(kind, 0) + 1
    return "%s %d" % (base, counters[kind])


def _make_room(kind, floor, rect, zone, counters, base):
    x0, y0, x1, y1 = [_r(v) for v in rect]
    area = max(0.0, (x1 - x0) * (y1 - y0))
    name = _room_name(kind, counters)
    zone = ROOM_META.get(kind, {}).get("zone", zone)
    seq = counters.get("__seq__", 0)
    counters["__seq__"] = seq + 1
    room_id = "%s_%d_%d" % (kind, floor, seq)
    room = {
        "id": room_id,
        "key": room_id,
        "kind": kind,
        "name": name,
        "floor": floor,
        "zone": zone,
        "rect": [x0, y0, x1, y1],
        "width": _r(x1 - x0),
        "depth": _r(y1 - y0),
        "area": _r(area, 2),
        "net_area": _r(max(0.0, (x1 - x0 - WALL_T) * (y1 - y0 - WALL_T)), 2),
        "center": [_r((x0 + x1) / 2), _r((y0 + y1) / 2), _r(base)],
        "view_pos": [_r((x0 + x1) / 2), _r((y0 + y1) / 2), _r(base + 1.55)],
        "view_target": [_r((x0 + x1) / 2), _r((y0 + y1) / 2), _r(base + 1.15)],
        "door": None,
        "windows": [],
    }
    return room


def _add_wall(walls, wall_index, floor, zone, axis, coord, start, end, z0, z1, label):
    wid = "%s_%02d_%s" % (label, floor, len(walls))
    wall = {
        "id": wid,
        "floor": floor,
        "zone": zone,
        "axis": axis,
        "coord": _r(coord),
        "start": _r(start),
        "end": _r(end),
        "z0": _r(z0),
        "z1": _r(z1),
        "openings": [],
    }
    walls.append(wall)
    wall_index[(floor, zone, axis, _r(coord), _r(start))] = wall
    return wall


def _find_wall(walls, floor, axis, coord, zone=None):
    for wall in walls:
        if wall["floor"] != floor or wall["axis"] != axis:
            continue
        if zone is not None and wall["zone"] != zone:
            continue
        if abs(wall["coord"] - coord) < 0.02:
            return wall
    return None


def _opening_id(prefix, n):
    return "%s_%03d" % (prefix, n)


def _add_opening(openings, wall, a, b, lo, hi, kind, room, height_kind=None):
    start, end = wall["start"], wall["end"]
    a = max(start + 0.10, min(a, end - 0.10))
    b = max(start + 0.10, min(b, end - 0.10))
    if b - a < 0.35:
        return None
    lo = max(wall["z0"] + 0.02, lo)
    hi = min(wall["z1"] - 0.06, hi)
    if hi - lo < 0.35:
        return None
    op = {
        "id": _opening_id(kind[:3].upper(), len(openings)),
        "floor": wall["floor"],
        "wall": wall["id"],
        "axis": wall["axis"],
        "coord": wall["coord"],
        "center": _r((a + b) / 2),
        "width": _r(b - a),
        "a": _r(a),
        "b": _r(b),
        "lo": _r(lo),
        "hi": _r(hi),
        "kind": kind,
        "height_kind": height_kind or kind,
        "room": room["id"] if room else None,
    }
    wall["openings"].append(op)
    openings.append(op)
    return op


def _touches(rect, value, axis, total):
    lo, hi = (rect[0], rect[2]) if axis == "x" else (rect[1], rect[3])
    return abs(lo - value) < 0.02 or abs(hi - value) < 0.02


def _span_blocked(wall, a, b, margin=0.06):
    for op in wall["openings"]:
        if b > op["a"] - margin and a < op["b"] + margin:
            return True
    return False


def _add_adjacency_openings(walls, openings, rooms):
    """Connect architecturally related rooms directly.

    Wide cased openings join the open-plan social spaces (foyer/living/dining)
    while a master suite gets internal doors between bedroom, walk-in closet and
    en-suite bathroom.  Only rooms that truly share a full-height partition can
    be joined, so this never creates floating openings.
    """
    connections = []
    by_floor = {}
    for room in rooms:
        by_floor.setdefault(room["floor"], []).append(room)
    for floor, floor_rooms in by_floor.items():
        base = base_z(floor)
        for i, a in enumerate(floor_rooms):
            for b in floor_rooms[i + 1:]:
                pair = frozenset((a["kind"], b["kind"]))
                kind = ADJACENCY.get(pair)
                if kind is None:
                    continue
                ax0, ay0, ax1, ay1 = a["rect"]
                bx0, by0, bx1, by1 = b["rect"]
                if abs(ax1 - bx0) < 0.02:
                    coord = ax1
                    y0, y1 = max(ay0, by0), min(ay1, by1)
                elif abs(bx1 - ax0) < 0.02:
                    coord = bx0
                    y0, y1 = max(ay0, by0), min(ay1, by1)
                else:
                    continue
                overlap = y1 - y0
                if overlap < 1.1:
                    continue
                wall = _find_wall(walls, floor, "y", coord, "interior")
                if wall is None:
                    continue
                if kind == "opening":
                    width = min(2.4, overlap - 0.45)
                    lo, hi = base + 0.02, base + 2.32
                else:
                    width = min(0.95, overlap - 0.30)
                    lo, hi = base, base + 2.10
                if width < 0.80:
                    continue
                mid = (y0 + y1) / 2.0
                a0 = max(wall["start"] + 0.12, mid - width / 2.0)
                b0 = min(wall["end"] - 0.12, mid + width / 2.0)
                if b0 - a0 < 0.80 or _span_blocked(wall, a0, b0):
                    continue
                op = _add_opening(openings, wall, a0, b0, lo, hi, kind, None,
                                  a["kind"])
                if op is None:
                    continue
                op["adjacent"] = [a["id"], b["id"]]
                connections.append({
                    "floor": floor, "a": a["id"], "b": b["id"],
                    "kinds": [a["kind"], b["kind"]], "kind": kind,
                    "opening": op["id"],
                })
    return connections


def generate_plan(style_name, style_cfg, brief, seed=1):
    """Build a complete floor plan description from a short brief."""
    brief = dict(brief or {})
    rng = random.Random(int(seed) + 7717)
    area_m2 = float(brief.get("area_m2") or 200.0)
    floors = max(1, min(5, int(brief.get("floors") or style_cfg.get("floors", 2))))
    width, depth = footprint(area_m2, floors)
    floor_area = width * depth
    program, bedrooms, bathrooms = _program(brief, floors, width)
    has_stair = floors > 1
    stair_w = min(2.65, max(2.2, width * 0.18)) if has_stair else 0.0
    corr = CORRIDOR_W

    walls, openings, rooms = [], [], []
    wall_index = {}
    counters = {}

    def room_band(kinds, widths, x_start, y0, y1, floor, zone):
        out = []
        x = x_start
        base = base_z(floor)
        for kind, wdt in zip(kinds, widths):
            out.append(_make_room(kind, floor, (x, y0, x + wdt, y1), zone, counters, base))
            x += wdt
        return out, x

    for floor in range(floors):
        z0 = base_z(floor)
        z1 = z0 + FLOOR_H
        hx, hy = width / 2.0, depth / 2.0
        _add_wall(walls, wall_index, floor, "exterior", "x", -hy, -hx, hx, z0, z1, "Dinding_Depan")
        _add_wall(walls, wall_index, floor, "exterior", "x", hy, -hx, hx, z0, z1, "Dinding_Belakang")
        _add_wall(walls, wall_index, floor, "exterior", "y", -hx, -hy, hy, z0, z1, "Dinding_Kiri")
        _add_wall(walls, wall_index, floor, "exterior", "y", hx, -hy, hy, z0, z1, "Dinding_Kanan")
        _add_wall(walls, wall_index, floor, "interior", "x", -corr / 2.0, -hx, hx, z0, z1, "Sekat_Koridor_Depan")
        _add_wall(walls, wall_index, floor, "interior", "x", corr / 2.0, -hx, hx, z0, z1, "Sekat_Koridor_Belakang")

        front_kinds, front_widths = _balance_band(
            program[floor]["front"], floor_area, width, "front", floor)
        front_rooms, front_end = room_band(
            front_kinds, front_widths, -hx, -hy, -corr / 2.0, floor, "front")
        rooms.extend(front_rooms)
        acc = -hx
        for wdt in front_widths[:-1]:
            acc += wdt
            _add_wall(walls, wall_index, floor, "interior", "y", acc,
                      -hy, -corr / 2.0, z0, z1, "Sekat_Depan")
        if abs(front_end - hx) > 0.02:
            _add_wall(walls, wall_index, floor, "interior", "y", front_end,
                      -hy, -corr / 2.0, z0, z1, "Sekat_Depan")

        back_len = width - stair_w
        back_kinds, back_widths = _balance_band(
            program[floor]["back"], floor_area, back_len, "back", floor)
        back_rooms, back_end = room_band(
            back_kinds, back_widths, -hx, corr / 2.0, hy, floor, "back")
        rooms.extend(back_rooms)
        acc = -hx
        for wdt in back_widths[:-1]:
            acc += wdt
            _add_wall(walls, wall_index, floor, "interior", "y", acc,
                      corr / 2.0, hy, z0, z1, "Sekat_Belakang")
        if has_stair and abs(back_end - (hx - stair_w)) > 0.02:
            _add_wall(walls, wall_index, floor, "interior", "y", back_end,
                      corr / 2.0, hy, z0, z1, "Sekat_Belakang")

        if has_stair:
            stair_rect = (hx - stair_w, corr / 2.0, hx, hy)
            stair = _make_room("stair", floor, stair_rect, "circulation", counters, z0)
            stair["stair_width"] = _r(stair_w)
            rooms.append(stair)
            if abs(back_end - (hx - stair_w)) > 0.02:
                _add_wall(walls, wall_index, floor, "interior", "y", hx - stair_w,
                          corr / 2.0, hy, z0, z1, "Sekat_Tangga")

        corridor = _make_room("corridor", floor, (-hx, -corr / 2.0, hx, corr / 2.0),
                              "circulation", counters, z0)
        corridor["width"] = _r(width)
        corridor["depth"] = _r(corr)
        corridor["area"] = _r(width * corr, 2)
        corridor["net_area"] = corridor["area"]
        rooms.append(corridor)

    # ---- doors, windows and openings -------------------------------------
    entry = None
    for room in rooms:
        floor = room["floor"]
        base = base_z(floor)
        kind = room["kind"]
        x0, y0, x1, y1 = room["rect"]
        if kind == "corridor":
            for side, coord in (("kiri", -width / 2.0), ("kanan", width / 2.0)):
                wall = _find_wall(walls, floor, "y", coord, "exterior")
                if wall is None:
                    continue
                wdt = min(0.85, corr - 0.35)
                op = _add_opening(openings, wall, -wdt / 2.0, wdt / 2.0,
                                  base + 0.95, base + 2.30, "window", room, "corridor")
                if op:
                    room["windows"].append(op["id"])
            continue

        if kind == "stair":
            wall = _find_wall(walls, floor, "x", corr / 2.0, "interior")
            if wall is not None:
                a, b = x0 + 0.35, x1 - 0.35
                door = _add_opening(openings, wall, a, b, base, base + 2.10,
                                    "door", room, "stair")
                room["door"] = door
            for coord, axis in ((width / 2.0, "y"), (depth / 2.0, "x")):
                wall = _find_wall(walls, floor, axis, coord, "exterior")
                if wall is None:
                    continue
                lo, hi, maxw = WINDOW_SPEC["stair"]
                span0, span1 = (y0, y1) if axis == "y" else (x0, x1)
                wdt = min(maxw, (span1 - span0) - 1.0)
                if wdt < 0.6:
                    continue
                mid = (span0 + span1) / 2.0
                op = _add_opening(openings, wall, mid - wdt / 2.0, mid + wdt / 2.0,
                                  base + lo, base + hi, "window", room, "stair")
                if op:
                    room["windows"].append(op["id"])
            continue

        # interior door to the corridor
        is_front = (y0 + y1) / 2.0 < 0.0
        coord = -corr / 2.0 if is_front else corr / 2.0
        wall = _find_wall(walls, floor, "x", coord, "interior")
        d_h, d_w = DOOR_SPEC.get(kind, (2.10, 0.90))
        d_w = min(d_w, max(0.75, (x1 - x0) - 0.50))
        mid = (x0 + x1) / 2.0
        if kind == "foyer" and is_front:
            mid = min(max(mid, x0 + 0.9), x1 - 0.9)
        if wall is not None:
            door = _add_opening(openings, wall, mid - d_w / 2.0, mid + d_w / 2.0,
                                base, base + d_h, "door", room, kind)
            room["door"] = door
            room["view_pos"] = [_r(mid),
                                _r(coord + (-0.55 if is_front else 0.55)),
                                _r(base + 1.58)]
            ty = (y0 + y1) / 2.0
            room["view_target"] = [_r((x0 + x1) / 2.0),
                                   _r(ty + (-0.35 if is_front else 0.35)),
                                   _r(base + 1.15)]

        # exterior windows sized by function
        touched = []
        if abs(y0 - (-depth / 2.0)) < 0.02:
            touched.append(("x", -depth / 2.0))
        if abs(y1 - depth / 2.0) < 0.02:
            touched.append(("x", depth / 2.0))
        if abs(x0 - (-width / 2.0)) < 0.02:
            touched.append(("y", -width / 2.0))
        if abs(x1 - width / 2.0) < 0.02:
            touched.append(("y", width / 2.0))
        lo, hi, maxw = WINDOW_SPEC.get(kind, (0.9, 2.3, 2.2))
        for idx, (axis, coord) in enumerate(touched):
            if kind == "foyer" and abs(coord + depth / 2.0) < 0.02:
                continue  # entrance replaces the front window
            wall = _find_wall(walls, floor, axis, coord, "exterior")
            if wall is None:
                continue
            span0, span1 = (y0, y1) if axis == "y" else (x0, x1)
            margin = 1.0 if len(touched) == 1 else 1.15
            wdt = min(maxw, (span1 - span0) - margin)
            if idx > 0:
                wdt = min(wdt, 1.8)
            if wdt < 0.55:
                continue
            mid = (span0 + span1) / 2.0
            op = _add_opening(openings, wall, mid - wdt / 2.0, mid + wdt / 2.0,
                              base + lo, base + hi, "window", room, kind)
            if op:
                room["windows"].append(op["id"])

        # main entrance door on the foyer's front wall
        if kind == "foyer" and floor == 0:
            wall = _find_wall(walls, floor, "x", -depth / 2.0, "exterior")
            if wall is not None:
                e_h, e_w = ENTRY_DOOR
                mid = min(max((x0 + x1) / 2.0, x0 + e_w / 2.0 + 0.35),
                          x1 - e_w / 2.0 - 0.35)
                entry = _add_opening(openings, wall, mid - e_w / 2.0, mid + e_w / 2.0,
                                     base, base + e_h, "entry", room, "foyer")
                if entry:
                    room["entry"] = entry["id"]
                    side = 1.0 if mid + e_w / 2.0 + 1.0 < x1 else -1.0
                    s_w = 0.5
                    s_mid = mid + side * (e_w / 2.0 + 0.35 + s_w / 2.0)
                    if x0 + 0.2 < s_mid - s_w / 2.0 and s_mid + s_w / 2.0 < x1 - 0.2:
                        op = _add_opening(openings, wall, s_mid - s_w / 2.0,
                                          s_mid + s_w / 2.0, base + 0.30, base + 2.30,
                                          "window", room, "foyer")
                        if op:
                            room["windows"].append(op["id"])

    connections = _add_adjacency_openings(walls, openings, rooms)

    for wall in walls:
        wall["openings"].sort(key=lambda o: o["a"])

    rooms = [r for r in rooms if r["area"] > 0.01]
    rooms.sort(key=lambda r: (r["floor"], r["zone"], -r["area"]))
    schedule = _schedule(rooms)
    usable = sum(r["area"] for r in rooms if r["zone"] in ("public", "private", "service"))
    total = floor_area * floors
    habitable_kinds = ("living", "family", "dining", "kitchen", "study",
                       "master", "bedroom", "relax")
    habitable = sum(1 for r in rooms if r["kind"] in habitable_kinds)
    daylight = sum(1 for r in rooms
                   if r["kind"] in habitable_kinds and r["windows"])
    plan = {
        "style": style_name,
        "seed": int(seed),
        "width": width,
        "depth": depth,
        "floors": floors,
        "wall_t": WALL_T,
        "slab_t": SLAB_T,
        "floor_height": FLOOR_H,
        "ground_z": GROUND_Z,
        "corridor_w": corr,
        "footprint_area": _r(floor_area, 1),
        "total_area": _r(total, 1),
        "usable_area": _r(usable, 1),
        "efficiency": _r(usable / total if total else 0.0, 3),
        "bedrooms": bedrooms,
        "bathrooms": bathrooms,
        "roof": style_cfg.get("roof", "flat"),
        "stair_width": _r(stair_w, 2),
        "north_deg": 0.0,
        "program": {str(k): v for k, v in program.items()},
        "rooms": rooms,
        "walls": walls,
        "openings": openings,
        "connections": connections,
        "schedule": schedule,
        "entry": entry["id"] if entry else None,
        "daylight_rooms": daylight,
        "habitable_rooms": habitable,
        "daylight_ratio": _r(daylight / habitable if habitable else 0.0, 3),
        "has_master_suite": any(r["kind"] in ("master", "walkin") for r in rooms),
    }
    return plan


def _schedule(rooms):
    rows = []
    for r in rooms:
        if r["kind"] == "corridor":
            continue
        rows.append({
            "floor": r["floor"] + 1,
            "key": r["id"],
            "name": r["name"],
            "kind": r["kind"],
            "zone": r["zone"],
            "width_m": r["width"],
            "depth_m": r["depth"],
            "area_m2": r["area"],
            "net_area_m2": r["net_area"],
        })
    return rows


def plan_rooms(plan, floor=None, usable_only=True):
    out = []
    for r in plan["rooms"]:
        if floor is not None and r["floor"] != floor:
            continue
        if usable_only and r["kind"] == "corridor":
            continue
        out.append(r)
    return out


def summarize(plan):
    """Compact, JSON-friendly summary for metadata/design.json."""
    return {
        "style": plan["style"],
        "width_m": plan["width"],
        "depth_m": plan["depth"],
        "floors": plan["floors"],
        "footprint_m2": plan["footprint_area"],
        "total_area_m2": plan["total_area"],
        "usable_area_m2": plan["usable_area"],
        "efficiency": plan["efficiency"],
        "bedrooms": plan["bedrooms"],
        "bathrooms": plan["bathrooms"],
        "room_count": len([r for r in plan["rooms"] if r["kind"] != "corridor"]),
        "roof": plan["roof"],
        "has_master_suite": plan.get("has_master_suite", False),
        "daylight_ratio": plan.get("daylight_ratio", 0.0),
        "schedule": plan["schedule"],
    }
