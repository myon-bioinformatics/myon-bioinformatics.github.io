# SPDX-License-Identifier: MIT
"""Renderer-independent 2D/3D paths: anchors, lines, polygons and sampled curves.

Geometry transferred from DRAgoWing dragowing.py at fc49381259d0b8568e3a2e37a66d45f9380475ff.
Styles, labels, axis titles, coordinate transforms for display and rendering belong
to consumers; the returned coordinates are in the caller's original units.
"""
# MIT License
#
# Copyright (c) 2026 myon
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

import math


def _number(value, name):
    if (type(value) not in (int, float)
            or (type(value) is int and abs(value) > 2**53 - 1)
            or not math.isfinite(value)):
        raise ValueError(f"{name} must be a finite portable number")
    return float(value)


def _de_casteljau(points, t):
    pts = [list(p) for p in points]
    while len(pts) > 1:
        pts = [[(1.0 - t) * a[i] + t * b[i] for i in range(len(a))]
               for a, b in zip(pts, pts[1:])]
    return tuple(pts[0])


def spatial_paths(anchors=None, elements=(), *, dims=2):
    """Resolve named anchors and sample paths without any rendering dependency.

    Supply 2D/3D coordinates, names, or {"anchor": reference, "offset": vector}
    as point references. Elements have type line/polyline/polygon/bezier or
    circle/ellipse (2D only). Polygon and ellipse paths close exactly; optional
    closed=True closes a line/polyline/bezier. Bézier uses 2..16 control points
    and 2..256 steps (default 24); circle/ellipse uses center, rx, optional ry
    (default rx) and 8..256 steps (default 48). Both include endpoints.
    Returns {"anchors": {name: point}, "paths": [list of points]} in input order.
    No inferred coordinates, styles, unit conversions or interpolation of
    simulation observations; sampling applies only to explicit curve geometry.
    """
    if type(dims) is not int or dims not in (2, 3):
        raise ValueError("dims must be 2 or 3")

    def coords(seq, name="point"):
        if not isinstance(seq, (list, tuple)) or len(seq) != dims:
            raise ValueError(f"{name} requires {dims} coordinates")
        return tuple(_number(v, name) for v in seq)

    if anchors is None:
        anchors = {}
    if not isinstance(anchors, dict) or len(anchors) > 512:
        raise ValueError("anchors must be a mapping of at most 512 named points")
    anchor_map = {}
    for key, val in anchors.items():
        if (not isinstance(key, str) or not key.strip() or len(key) > 128
                or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in key)):
            raise ValueError("anchor names must be nonempty printable strings")
        anchor_map[key] = coords(val, f"anchor {key}")

    if not isinstance(elements, (list, tuple)) or len(elements) > 256:
        raise ValueError("elements must be a sequence of at most 256 items")
    if not anchor_map and not elements:
        raise ValueError("at least one anchor or element required")

    def resolve_point(ref, depth=0):
        if isinstance(ref, str):
            if ref not in anchor_map:
                raise ValueError(f"unknown anchor: {ref}")
            return anchor_map[ref]
        if isinstance(ref, dict):
            if depth >= 128:
                raise ValueError("anchor reference nesting exceeds 128")
            if not set(ref) <= {"anchor", "offset"} or "anchor" not in ref:
                raise ValueError("anchor reference dict supports only anchor and optional offset")
            base = resolve_point(ref["anchor"], depth + 1)
            if "offset" not in ref:
                return base
            off = coords(ref["offset"], "offset")
            return tuple(_number(a + b, "offset result") for a, b in zip(base, off))
        return coords(ref)

    paths = []
    for el in elements:
        if (not isinstance(el, dict) or not isinstance(el.get("type"), str)
                or not all(isinstance(key, str) for key in el)):
            raise ValueError("each element must be a dict with a string type")
        kind = el["type"]
        if kind in ("line", "polyline"):
            allowed = {"type", "points", "closed"}
            min_pts = 2
        elif kind == "polygon":
            allowed = {"type", "points"}
            min_pts = 3
        elif kind == "bezier":
            allowed = {"type", "points", "steps", "closed"}
            min_pts = 2
        elif kind in ("circle", "ellipse"):
            if dims != 2:
                raise ValueError(f"{kind} requires dims=2")
            allowed = {"type", "center", "rx", "ry", "steps"}
        else:
            raise ValueError(f"unsupported spatial element type: {kind}")
        if set(el) - allowed:
            raise ValueError(f"unsupported geometry keys for {kind}: {sorted(set(el) - allowed)}")

        if kind in ("line", "polyline", "polygon", "bezier"):
            raw_pts = el.get("points")
            if not isinstance(raw_pts, (list, tuple)) or len(raw_pts) < min_pts:
                raise ValueError(f"{kind} requires at least {min_pts} points")
            if kind == "bezier" and len(raw_pts) > 16:
                raise ValueError("bezier requires 2..16 control points")
            pts = [resolve_point(p) for p in raw_pts]
            if kind == "bezier":
                steps = el.get("steps", 24)
                if type(steps) is not int or not 2 <= steps <= 256:
                    raise ValueError("bezier steps must be an integer in 2..256")
                ctrl = pts
                pts = [_de_casteljau(ctrl, i / steps) for i in range(steps + 1)]
            closed = el.get("closed", False) if kind != "polygon" else True
            if type(closed) is not bool:
                raise ValueError("closed must be boolean")
            if closed and pts[0] != pts[-1]:
                pts.append(pts[0])
        else:
            if "center" not in el or "rx" not in el:
                raise ValueError(f"{kind} requires center and rx")
            cx, cy = resolve_point(el["center"])
            rx = _number(el["rx"], "rx")
            ry = _number(el.get("ry", rx), "ry")
            if rx <= 0 or ry <= 0:
                raise ValueError("radii must be positive")
            steps = el.get("steps", 48)
            if type(steps) is not int or not 8 <= steps <= 256:
                raise ValueError(f"{kind} steps must be an integer in 8..256")
            pts = [(cx + rx * math.cos(2.0 * math.pi * i / steps),
                    cy + ry * math.sin(2.0 * math.pi * i / steps))
                   for i in range(steps)]
            pts.append(pts[0])
        if not all(math.isfinite(v) for p in pts for v in p):
            raise ValueError("computed path coordinates must be finite")
        paths.append(pts)
    return {"anchors": anchor_map, "paths": paths}
