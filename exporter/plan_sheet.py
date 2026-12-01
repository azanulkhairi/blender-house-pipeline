"""Architectural presentation sheet (pure Python, no external dependencies).

Reads `design.json` produced by the Blender build and writes a professional
A3-style SVG drawing sheet: dimensioned floor plans with wall openings, door
swings and window symbols, a room schedule table, legend, north arrow, scale bar
and title block.  Also writes a matching CSV schedule.

Usage:
    python plan_sheet.py --design output/.../design.json --out plan.svg --csv schedule.csv
"""

import argparse
import csv
import html
import json
import math
from datetime import date
from pathlib import Path

PAGE_W = 1684
PAGE_H = 1191
MARGIN = 28

ZONE_FILL = {
    "public": "#f8e8cd",
    "private": "#dbe7f3",
    "service": "#e9e6dd",
    "circulation": "#f4f2ec",
}
ZONE_LABEL = {
    "public": "Publik",
    "private": "Privat",
    "service": "Servis",
    "circulation": "Sirkulasi",
}
FONT = "Arial, Helvetica, sans-serif"


def _esc(text):
    return html.escape(str(text), quote=True)


def _fmt(value, nd=1):
    return ("%." + str(nd) + "f") % float(value)


def _approx_scale(px_per_m):
    if px_per_m <= 0:
        return "1:100"
    mm_per_m = px_per_m / 96.0 * 25.4
    if mm_per_m <= 0:
        return "1:100"
    ratio = 1000.0 / mm_per_m
    ratio = int(round(ratio / 10.0)) * 10
    return "1:%d" % max(10, ratio)


def _text(x, y, text, size=11, anchor="start", fill="#1c1c1c", weight="normal",
          family=FONT, rotate=None, opacity=1.0):
    transform = ""
    if rotate is not None:
        transform = ' transform="rotate(%s %s %s)"' % (rotate, x, y)
    return ('<text x="%.2f" y="%.2f" font-family="%s" font-size="%.2f" '
            'text-anchor="%s" fill="%s" font-weight="%s" opacity="%.2f"%s>%s</text>'
            % (x, y, family, size, anchor, fill, weight, opacity, transform, _esc(text)))


def _line(x1, y1, x2, y2, stroke="#222", width=1.0, dash=None, opacity=1.0):
    extra = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" '
            'stroke-width="%.2f" opacity="%.2f"%s/>'
            % (x1, y1, x2, y2, stroke, width, opacity, extra))


def _rect(x, y, w, h, fill="none", stroke="none", width=1.0, opacity=1.0, rx=0):
    return ('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" '
            'fill="%s" stroke="%s" stroke-width="%.2f" opacity="%.2f"/>'
            % (x, y, w, h, rx, fill, stroke, width, opacity))


def _circle(x, y, r, fill="none", stroke="#222", width=1.0):
    return ('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s" stroke="%s" '
            'stroke-width="%.2f"/>' % (x, y, r, fill, stroke, width))


def _poly(points, fill="none", stroke="#222", width=1.0):
    pts = " ".join("%.2f,%.2f" % (p[0], p[1]) for p in points)
    return ('<polygon points="%s" fill="%s" stroke="%s" stroke-width="%.2f"/>'
            % (pts, fill, stroke, width))


class FloorRenderer:
    def __init__(self, plan, floor, x, y, w, h, number):
        self.plan = plan
        self.floor = floor
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.number = number
        self.width = plan["width"]
        self.depth = plan["depth"]
        self.wall_t = plan.get("wall_t", 0.18)
        pad_x = 58
        pad_y = 56
        self.scale = min((w - 2 * pad_x) / self.width, (h - 2 * pad_y) / self.depth)
        self.scale = max(4.0, self.scale)
        self.cx = x + w / 2.0
        self.cy = y + h / 2.0 + 8
        self.rooms = [r for r in plan["rooms"] if r["floor"] == floor]
        self.walls = [wl for wl in plan["walls"] if wl["floor"] == floor]
        self.openings = [op for op in plan["openings"] if op["floor"] == floor]
        self.room_by_id = {r["id"]: r for r in plan["rooms"]}
        self.room_by_key = {r["key"]: r for r in plan["rooms"]} if plan.get("rooms") else {}

    def tx(self, wx):
        return self.cx + wx * self.scale

    def ty(self, wy):
        return self.cy - wy * self.scale

    def build(self):
        out = []
        out.append(_rect(self.x, self.y, self.w, self.h, fill="#ffffff",
                         stroke="#d8d3c8", width=1.0, rx=4))
        out.append(_text(self.x + 16, self.y + 26,
                         "DENAH LANTAI %d" % self.number, size=15, weight="bold"))
        out.append(_text(self.x + 16, self.y + 44,
                         "skala gambar 1:%d" % self._ratio(), size=9, fill="#6b6b6b"))
        out.append(self._rooms_svg())
        out.append(self._walls_svg())
        out.append(self._openings_svg())
        out.append(self._labels_svg())
        out.append(self._dimensions_svg())
        out.append(self._content_border())
        return "".join(out)

    def _ratio(self):
        mm_per_m = self.scale / 96.0 * 25.4
        ratio = 1000.0 / mm_per_m if mm_per_m > 0 else 100
        return int(round(ratio / 10.0)) * 10

    def _content_border(self):
        p = 14
        return _rect(self.x + p, self.y + 52, self.w - 2 * p, self.h - 52 - p,
                     stroke="#e6e1d6", width=0.8)

    def _rooms_svg(self):
        out = []
        for room in self.rooms:
            x0, y0, x1, y1 = room["rect"]
            rx = self.tx(x0)
            ry = self.ty(y1)
            rw = (x1 - x0) * self.scale
            rh = (y1 - y0) * self.scale
            fill = ZONE_FILL.get(room["zone"], "#f4f2ec")
            out.append(_rect(rx, ry, rw, rh, fill=fill))
        return "".join(out)

    def _segment(self, axis, coord, a, b, exterior):
        width = max(2.4 if exterior else 1.5, self.wall_t * self.scale * (1.15 if exterior else 0.75))
        color = "#242424" if exterior else "#4c4c4c"
        if axis == "x":
            return _line(self.tx(a), self.ty(coord), self.tx(b), self.ty(coord),
                         color, width)
        return _line(self.tx(coord), self.ty(a), self.tx(coord), self.ty(b),
                     color, width)

    def _walls_svg(self):
        out = []
        for wall in self.walls:
            exterior = wall["zone"] == "exterior"
            a0, a1 = wall["start"], wall["end"]
            coord = wall["coord"]
            cur = a0
            for op in wall["openings"]:
                if op["a"] > cur:
                    out.append(self._segment(wall["axis"], coord, cur, op["a"], exterior))
                cur = max(cur, op["b"])
            if cur < a1:
                out.append(self._segment(wall["axis"], coord, cur, a1, exterior))
        return "".join(out)

    def _openings_svg(self):
        out = []
        for op in self.openings:
            if op["kind"] == "window":
                out.append(self._window_symbol(op))
            elif op["kind"] == "opening":
                out.append(self._cased_symbol(op))
            else:
                out.append(self._door_symbol(op))
        return "".join(out)

    def _cased_symbol(self, op):
        axis = op["axis"]
        coord = op["coord"]
        a, b = op["a"], op["b"]
        if axis == "x":
            y = self.ty(coord)
            x1, x2 = self.tx(a), self.tx(b)
            return "".join([_line(x1, y - 2.4, x1, y + 2.4, "#3a3a3a", 1.2),
                            _line(x2, y - 2.4, x2, y + 2.4, "#3a3a3a", 1.2),
                            _line(x1, y - 2.4, x2, y - 2.4, "#6f6f6f", 0.7, dash="4,2"),
                            _line(x1, y + 2.4, x2, y + 2.4, "#6f6f6f", 0.7, dash="4,2")])
        x = self.tx(coord)
        y1, y2 = self.ty(a), self.ty(b)
        return "".join([_line(x - 2.4, y1, x + 2.4, y1, "#3a3a3a", 1.2),
                        _line(x - 2.4, y2, x + 2.4, y2, "#3a3a3a", 1.2),
                        _line(x - 2.4, y1, x - 2.4, y2, "#6f6f6f", 0.7, dash="4,2"),
                        _line(x + 2.4, y1, x + 2.4, y2, "#6f6f6f", 0.7, dash="4,2")])

    def _window_symbol(self, op):
        axis = op["axis"]
        coord = op["coord"]
        a, b = op["a"], op["b"]
        if axis == "x":
            y = self.ty(coord)
            x1, x2 = self.tx(a), self.tx(b)
            out = [_line(x1, y - 1.6, x2, y - 1.6, "#3b6fa0", 1.4),
                   _line(x1, y + 1.6, x2, y + 1.6, "#3b6fa0", 1.4),
                   _line(x1, y - 4, x1, y + 4, "#3b6fa0", 1.0),
                   _line(x2, y - 4, x2, y + 4, "#3b6fa0", 1.0)]
            if b - a > 1.6:
                xm = (x1 + x2) / 2.0
                out.append(_line(xm, y - 1.6, xm, y + 1.6, "#3b6fa0", 0.8))
            return "".join(out)
        x = self.tx(coord)
        y1, y2 = self.ty(a), self.ty(b)
        out = [_line(x - 1.6, y1, x - 1.6, y2, "#3b6fa0", 1.4),
               _line(x + 1.6, y1, x + 1.6, y2, "#3b6fa0", 1.4),
               _line(x - 4, y1, x + 4, y1, "#3b6fa0", 1.0),
               _line(x - 4, y2, x + 4, y2, "#3b6fa0", 1.0)]
        if b - a > 1.6:
            ym = (y1 + y2) / 2.0
            out.append(_line(x - 1.6, ym, x + 1.6, ym, "#3b6fa0", 0.8))
        return "".join(out)

    def _door_symbol(self, op):
        axis = op["axis"]
        coord = op["coord"]
        a, b = op["a"], op["b"]
        room = self.room_by_key.get(op.get("room")) or self.room_by_id.get(op.get("room"))
        if room:
            cxw = (room["rect"][0] + room["rect"][2]) / 2.0
            cyw = (room["rect"][1] + room["rect"][3]) / 2.0
        else:
            cxw, cyw = 0.0, 0.0
        width = (b - a) * self.scale
        if width < 3:
            width = 3
        if axis == "x":
            side = 1.0 if cyw > coord else -1.0
            x1, x2 = self.tx(a), self.tx(b)
            y = self.ty(coord)
            y_end = y - side * width
            out = [_line(x1, y, x1, y_end, "#9a6a2f", 1.4),
                   _line(x1, y, x2, y, "#9a6a2f", 0.6, dash="3,2")]
            if side > 0:
                arc = "M %.2f %.2f A %.2f %.2f 0 0 1 %.2f %.2f" % (
                    x2, y, width, width, x1, y_end)
            else:
                arc = "M %.2f %.2f A %.2f %.2f 0 0 0 %.2f %.2f" % (
                    x2, y, width, width, x1, y_end)
            out.append('<path d="%s" fill="none" stroke="#9a6a2f" stroke-width="0.8"/>' % arc)
            return "".join(out)
        side = 1.0 if cxw > coord else -1.0
        x = self.tx(coord)
        y1, y2 = self.ty(a), self.ty(b)
        x_end = x + side * width
        out = [_line(x, y1, x_end, y1, "#9a6a2f", 1.4),
               _line(x, y1, x, y2, "#9a6a2f", 0.6, dash="3,2")]
        if side > 0:
            arc = "M %.2f %.2f A %.2f %.2f 0 0 0 %.2f %.2f" % (
                x, y2, width, width, x_end, y1)
        else:
            arc = "M %.2f %.2f A %.2f %.2f 0 0 1 %.2f %.2f" % (
                x, y2, width, width, x_end, y1)
        out.append('<path d="%s" fill="none" stroke="#9a6a2f" stroke-width="0.8"/>' % arc)
        return "".join(out)

    def _labels_svg(self):
        out = []
        for room in self.rooms:
            if room["kind"] in ("corridor",):
                continue
            x0, y0, x1, y1 = room["rect"]
            cx = self.tx((x0 + x1) / 2)
            cy = self.ty((y0 + y1) / 2)
            px_w = (x1 - x0) * self.scale
            px_h = (y1 - y0) * self.scale
            if px_w < 34 or px_h < 26:
                continue
            fs = max(6.8, min(11.5, min(px_w / 12.0, px_h / 7.0)))
            name = room["name"]
            if len(name) > 20:
                name = name[:19] + "."
            out.append(_text(cx, cy - fs * 0.15, name, size=fs, anchor="middle",
                             fill="#262626", weight="bold"))
            out.append(_text(cx, cy + fs * 0.95, "%s m²" % _fmt(room["area"], 1),
                             size=fs * 0.82, anchor="middle", fill="#5a5a5a"))
        return "".join(out)

    def _dimensions_svg(self):
        out = []
        W, D = self.width, self.depth
        y_dim = self.ty(-D / 2) + 30
        x1, x2 = self.tx(-W / 2), self.tx(W / 2)
        out.append(_line(x1, y_dim, x2, y_dim, "#555", 0.8))
        for xx in (x1, x2):
            out.append(_line(xx, y_dim - 5, xx, y_dim + 5, "#555", 1.0))
        out.append(_text((x1 + x2) / 2, y_dim - 6, "%s m" % _fmt(W, 1),
                         size=10, anchor="middle", fill="#404040"))
        x_dim = self.tx(-W / 2) - 30
        y1, y2 = self.ty(-D / 2), self.ty(D / 2)
        out.append(_line(x_dim, y1, x_dim, y2, "#555", 0.8))
        for yy in (y1, y2):
            out.append(_line(x_dim - 5, yy, x_dim + 5, yy, "#555", 1.0))
        out.append(_text(x_dim - 6, (y1 + y2) / 2, "%s m" % _fmt(D, 1),
                         size=10, anchor="middle", fill="#404040", rotate=-90))
        return "".join(out)


def _schedule_svg(plan, x, y, w, h):
    rows = [r for r in plan.get("schedule", []) if r.get("kind") != "corridor"]
    out = []
    out.append(_rect(x, y, w, h, fill="#ffffff", stroke="#d8d3c8", width=1.0, rx=4))
    out.append(_text(x + 16, y + 26, "DAFTAR RUANGAN / ROOM SCHEDULE",
                     size=14, weight="bold"))
    out.append(_text(x + 16, y + 44, "luas bruto dari centerline dinding",
                     size=9, fill="#6b6b6b"))
    area_y = y + 58
    row_h = 15.0
    header_h = 18.0
    avail = h - 70
    max_rows = max(1, int((avail - header_h) / row_h))
    n = len(rows)
    tables = max(1, min(3, int(math.ceil(n / float(max_rows)))))
    if n == 0:
        tables = 1
    gap = 16
    table_w = (w - 32 - gap * (tables - 1)) / tables
    per_table = int(math.ceil(n / float(tables))) if n else 0
    for t in range(tables):
        tx = x + 16 + t * (table_w + gap)
        chunk = rows[t * per_table:(t + 1) * per_table]
        out.append(_table(chunk, tx, area_y, table_w, row_h, header_h))
    return "".join(out)


def _table(rows, x, y, w, row_h, header_h):
    out = []
    cols = [
        ("Lt", 0.06), ("Ruangan", 0.39), ("Zona", 0.14),
        ("Dimensi (m)", 0.23), ("Luas (m²)", 0.18),
    ]
    xs = []
    acc = x
    for _, frac in cols:
        xs.append(acc)
        acc += w * frac
    header = ["Lt", "Ruangan", "Zona", "Dimensi (m)", "Luas (m²)"]
    out.append(_rect(x, y, w, header_h, fill="#efe9dc"))
    for i, label in enumerate(header):
        out.append(_text(xs[i] + 4, y + header_h - 5, label, size=8.5,
                         weight="bold", fill="#3a3a3a"))
    yy = y + header_h
    for i, row in enumerate(rows):
        if i % 2 == 0:
            out.append(_rect(x, yy, w, row_h, fill="#fbfaf6"))
        dims = "%s x %s" % (_fmt(row["width_m"], 1), _fmt(row["depth_m"], 1))
        values = [str(row["floor"]), row["name"][:34], ZONE_LABEL.get(row["zone"], row["zone"]),
                  dims, _fmt(row["area_m2"], 1)]
        for j, val in enumerate(values):
            align = "start"
            out.append(_text(xs[j] + 4, yy + row_h - 4, val, size=8.2,
                             fill="#242424", anchor=align))
        yy += row_h
    out.append(_rect(x, y, w, yy - y, stroke="#d8d3c8", width=0.7))
    return "".join(out)


def _legend_svg(plan, x, y, w):
    out = []
    out.append(_text(x, y, "LEGENDA ZONA", size=12, weight="bold"))
    yy = y + 18
    for idx, zone in enumerate(("public", "private", "service", "circulation")):
        col = idx % 2
        row = idx // 2
        bx = x + col * (w / 2)
        by = yy + row * 19
        out.append(_rect(bx, by, 14, 12, fill=ZONE_FILL[zone], stroke="#b9b2a4", width=0.7))
        out.append(_text(bx + 20, by + 10, ZONE_LABEL[zone], size=9.5))
    return "".join(out), yy + 2 * 19 + 6


def _north_svg(x, y, r=24):
    out = [_circle(x, y, r + 6, fill="#ffffff", stroke="#cfc8b8", width=0.8),
           _line(x, y + r, x, y - r, "#333", 1.1),
           _poly([(x, y - r - 6), (x - 6, y - r + 4), (x + 6, y - r + 4)],
                 fill="#333", stroke="#333", width=0.5)]
    out.append(_text(x, y + r + 18, "U", size=11, anchor="middle", weight="bold"))
    return "".join(out)


def _scale_bar_svg(plan, x, y, scale):
    candidates = [1, 2, 3, 5, 10, 20, 30]
    length = candidates[-1]
    for cand in candidates:
        if 60 <= cand * scale <= 150:
            length = cand
            break
    width = length * scale
    seg = width / 2.0
    out = [_text(x, y - 8, "SKALA GRAFIS", size=10, weight="bold"),
           _rect(x, y, seg, 9, fill="#2b2b2b"),
           _rect(x + seg, y, seg, 9, fill="#ffffff", stroke="#2b2b2b", width=0.7)]
    out.append(_text(x, y + 22, "0", size=8.5, anchor="middle"))
    out.append(_text(x + seg, y + 22, _fmt(length / 2.0, 1), size=8.5, anchor="middle"))
    out.append(_text(x + width, y + 22, "%d m" % length, size=8.5, anchor="middle"))
    return "".join(out)


def _title_block(plan, x, y, w, h, title, scale_hint):
    out = [_rect(x, y, w, h, fill="#fbfaf6", stroke="#cfc8b8", width=1.0, rx=3)]
    out.append(_text(x + 14, y + 24, "KETERANGAN PROYEK", size=12, weight="bold"))
    floors = plan.get("floors", 1)
    lines = [
        ("Proyek", title),
        ("Gaya", str(plan.get("style", "-")).title()),
        ("Bangunan", "%d lantai, %d kamar tidur, %d kamar mandi"
         % (floors, plan.get("bedrooms", 0), plan.get("bathrooms", 0))),
        ("Luas total", "%s m² (terbangun)" % _fmt(plan.get("total_area", 0), 1)),
        ("Luas efektif", "%s m² (efisiensi %d%%)"
         % (_fmt(plan.get("usable_area", 0), 1), int(round(plan.get("efficiency", 0) * 100)))),
        ("Dimensi", "%s x %s m" % (_fmt(plan.get("width", 0), 1), _fmt(plan.get("depth", 0), 1))),
        ("Skala gambar", scale_hint),
        ("Nomor gambar", "A-01  |  %s" % date.today().isoformat()),
    ]
    yy = y + 46
    for i, (label, value) in enumerate(lines):
        if i % 2 == 0:
            out.append(_rect(x + 8, yy, w - 16, 22, fill="#f5f2ea"))
        out.append(_text(x + 14, yy + 15, label, size=9, fill="#6b6b6b"))
        out.append(_text(x + 112, yy + 15, str(value), size=9, fill="#242424",
                         weight="bold" if i < 2 else "normal"))
        yy += 22
    out.append(_text(x + 14, y + h - 10,
                     "Gambar dibuat otomatis oleh blender_house_pipeline",
                     size=7.5, fill="#9a9a9a"))
    return "".join(out)


def build_sheet(plan, title=None, subtitle=None):
    title = title or plan.get("concept") or ("Rumah %s" % str(plan.get("style", "")).title())
    floors = plan.get("floors", 1)
    out = []
    out.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
               'viewBox="0 0 %d %d">' % (PAGE_W, PAGE_H, PAGE_W, PAGE_H))
    out.append('<defs><style>text{dominant-baseline:auto} .halo{paint-order:stroke;'
               'stroke:#fff;stroke-width:3px;stroke-linejoin:round}</style></defs>')
    out.append(_rect(0, 0, PAGE_W, PAGE_H, fill="#f7f4ec"))
    out.append(_rect(MARGIN, MARGIN, PAGE_W - 2 * MARGIN, PAGE_H - 2 * MARGIN,
                     fill="#ffffff", stroke="#2b2b2b", width=1.4))

    out.append(_rect(MARGIN, MARGIN, PAGE_W - 2 * MARGIN, 66, fill="#2b3a3f"))
    out.append(_text(MARGIN + 20, MARGIN + 30, title, size=22, fill="#ffffff", weight="bold"))
    sub = subtitle or ("RANCANGAN ARSITEKTUR  •  %s m²  •  %d LANTAI  •  %d KT / %d KM"
                       % (_fmt(plan.get("total_area", 0), 0), floors,
                          plan.get("bedrooms", 0), plan.get("bathrooms", 0)))
    out.append(_text(MARGIN + 20, MARGIN + 53, sub, size=11, fill="#d8e2e0"))
    out.append(_text(PAGE_W - MARGIN - 20, MARGIN + 30, "RENCANA LANTAI",
                     size=13, fill="#ffffff", anchor="end", weight="bold"))
    out.append(_text(PAGE_W - MARGIN - 20, MARGIN + 53, "floor plans & room schedule",
                     size=10, fill="#d8e2e0", anchor="end"))

    top = MARGIN + 78
    plans_h = 660
    cols = min(3, floors)
    rows = int(math.ceil(floors / float(cols)))
    gap = 14
    cell_w = (PAGE_W - 2 * MARGIN - 16 - gap * (cols - 1)) / cols
    cell_h = (plans_h - gap * (rows - 1)) / rows
    first_scale = None
    for f in range(floors):
        r = f // cols
        c = f % cols
        x = MARGIN + 8 + c * (cell_w + gap)
        y = top + r * (cell_h + gap)
        renderer = FloorRenderer(plan, f, x, y, cell_w, cell_h, f + 1)
        if first_scale is None:
            first_scale = renderer.scale
        out.append(renderer.build())

    bottom_y = top + plans_h + 12
    bottom_h = PAGE_H - MARGIN - 14 - bottom_y
    schedule_w = (PAGE_W - 2 * MARGIN - 24) * 0.615
    right_x = MARGIN + 8 + schedule_w + 16
    right_w = PAGE_W - MARGIN - 8 - right_x
    out.append(_schedule_svg(plan, MARGIN + 8, bottom_y, schedule_w, bottom_h))

    legend_svg, after_legend = _legend_svg(plan, right_x, bottom_y + 16, right_w)
    out.append(legend_svg)
    out.append(_north_svg(right_x + right_w - 42, bottom_y + 46, 22))
    scale = first_scale or 30.0
    out.append(_scale_bar_svg(plan, right_x + 8, bottom_y + 110, scale))
    tb_y = bottom_y + 156
    tb_h = bottom_y + bottom_h - tb_y - 6
    if tb_h < 120:
        tb_y = bottom_y + 96
        tb_h = bottom_y + bottom_h - tb_y - 6
    out.append(_title_block(plan, right_x, tb_y, right_w, max(120, tb_h),
                            title, _approx_scale(scale)))
    out.append("</svg>")
    return "".join(out)


def write_csv(plan, path):
    rows = [r for r in plan.get("schedule", []) if r.get("kind") != "corridor"]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["lantai", "ruangan", "jenis", "zona", "lebar_m",
                         "dalam_m", "luas_bruto_m2", "luas_netto_m2"])
        for r in rows:
            writer.writerow([r["floor"], r["name"], r["kind"], r["zone"],
                             r["width_m"], r["depth_m"], r["area_m2"], r["net_area_m2"]])
    return path


def load_plan(design_path):
    data = json.loads(Path(design_path).read_text(encoding="utf-8"))
    plan = data.get("plan")
    if plan is None:
        raise RuntimeError("design.json tidak berisi 'plan' (mode concept saja)")
    return plan, data


def main(argv=None):
    parser = argparse.ArgumentParser(description="Buat lembar presentasi arsitektur (SVG + CSV)")
    parser.add_argument("--design", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--csv", default=None)
    parser.add_argument("--title", default=None)
    parser.add_argument("--subtitle", default=None)
    args = parser.parse_args(argv)
    plan, data = load_plan(args.design)
    title = args.title or data.get("concept") or data.get("plan_summary", {}).get("concept")
    svg = build_sheet(plan, title=title, subtitle=args.subtitle)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    if args.csv:
        write_csv(plan, args.csv)
    print("PLAN_SHEET_WRITTEN", str(out))
    return out


if __name__ == "__main__":
    main()
