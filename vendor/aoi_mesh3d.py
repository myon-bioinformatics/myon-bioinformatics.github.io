"""Self-contained 3D mesh validation, physical transforms, and GLB/STL/USDZ export (stdlib only).

Designed to be vendored verbatim as a single standalone file (for example into
a browser Pyodide room) without importing any sibling ``triglib`` modules.

Conventions:
- Mesh dicts follow the Plotly ``mesh3d`` subset used by 3D Studio:
  ``{"type": "mesh3d", "x": [...], "y": [...], "z": [...], "i": [...], "j": [...], "k": [...]}``.
- Default physical authoring/3D-print frame is right-handed **Z-up** in millimeters.
- glTF 2.0 / WebXR AR export (``mesh3d_to_glb``) converts to right-handed **Y-up**
  in meters using the proper rotation ``(x, y, z) -> (x, z, -y)`` (det = +1),
  preserving outward triangle winding and signed volume.
- USDZ (``mesh3d_scene_to_usdz``) uses the same Y-up metres and holds several meshes as separate prims, so a whole
  workspace opens in one AR viewer.
"""

from __future__ import annotations

import base64
import io
import json
import math
import re
import struct
import zipfile

MAX_VERTICES = 100_000
MAX_TRIANGLES = 200_000
UNIT_TO_METERS = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "in": 0.0254,
}

_MESH_KEYS = frozenset(("type", "x", "y", "z", "i", "j", "k"))
_DEGENERATE_REL_TOL = 1e-12
_NORMAL_EPS = 1e-12
_GLB_MAGIC = b"glTF"
_GLB_VERSION = 2
_CHUNK_JSON = 0x4E4F534A
_CHUNK_BIN = 0x004E4942
_DEFAULT_COLOR_RGBA = (0.231, 0.510, 0.627, 1.0)

__all__ = (
    "MAX_VERTICES",
    "MAX_TRIANGLES",
    "UNIT_TO_METERS",
    "unit_scale_to_meters",
    "validate_mesh3d",
    "transform_mesh3d",
    "inspect_mesh3d",
    "mesh3d_to_stl_ascii",
    "mesh3d_to_stl_binary",
    "mesh3d_to_glb",
    "mesh3d_scene_to_usdz",
    "parse_glb_summary",
    "mesh3d_export_payload",
    "silhouette_edges_mesh3d",
    "mesh3d_vertex_centroid",
    "move_mesh3d_preserving_contour",
)


def _finite(value, name):
    if type(value) not in (int, float):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def _zero(value):
    return 0.0 if value == 0.0 else value


def _safe_name(name, fallback="mesh3d"):
    if not isinstance(name, str):
        name = str(name)
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_")
    return cleaned or fallback


def _vec3(value, name):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError(f"{name} must be a sequence of 3 finite numbers")
    return (_finite(value[0], f"{name}[0]"), _finite(value[1], f"{name}[1]"), _finite(value[2], f"{name}[2]"))


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _len_sq(v):
    return v[0] * v[0] + v[1] * v[1] + v[2] * v[2]


def _check_positive_int(value, name):
    if type(value) is not int or value < 1:
        raise ValueError(f"{name} must be a positive integer")
    return value


def unit_scale_to_meters(unit="mm"):
    """Return the multiplicative factor converting ``unit`` to meters."""
    if not isinstance(unit, str) or unit not in UNIT_TO_METERS:
        allowed = ", ".join(UNIT_TO_METERS)
        raise ValueError(f"unit must be one of: {allowed}")
    return UNIT_TO_METERS[unit]


def validate_mesh3d(mesh, max_vertices=MAX_VERTICES, max_triangles=MAX_TRIANGLES):
    """Validate and normalize a Plotly-compatible ``mesh3d`` dictionary.

    Enforces exact keys ``type, x, y, z, i, j, k``, finite non-bool vertex
    coordinates, non-bool integer face indices within range, and 3 distinct
    vertices per triangle.
    """
    max_vertices = _check_positive_int(max_vertices, "max_vertices")
    max_triangles = _check_positive_int(max_triangles, "max_triangles")
    if not isinstance(mesh, dict):
        raise ValueError("mesh must be a dict")
    if set(mesh.keys()) != _MESH_KEYS:
        raise ValueError("mesh must have exact keys: type, x, y, z, i, j, k")
    if mesh["type"] != "mesh3d":
        raise ValueError("mesh type must be 'mesh3d'")

    coords = {}
    n_verts = None
    for axis in ("x", "y", "z"):
        seq = mesh[axis]
        if not isinstance(seq, (list, tuple)):
            raise ValueError(f"mesh {axis} must be a list or tuple")
        if n_verts is None:
            n_verts = len(seq)
            if n_verts < 3 or n_verts > max_vertices:
                raise ValueError(f"vertex count must be between 3 and {max_vertices}")
        elif len(seq) != n_verts:
            raise ValueError("mesh x, y, z arrays must have equal length")
        coords[axis] = [_zero(_finite(v, f"{axis}[{idx}]")) for idx, v in enumerate(seq)]

    faces = {}
    n_tris = None
    for key in ("i", "j", "k"):
        seq = mesh[key]
        if not isinstance(seq, (list, tuple)):
            raise ValueError(f"mesh {key} must be a list or tuple")
        if n_tris is None:
            n_tris = len(seq)
            if n_tris < 1 or n_tris > max_triangles:
                raise ValueError(f"triangle count must be between 1 and {max_triangles}")
        elif len(seq) != n_tris:
            raise ValueError("mesh i, j, k arrays must have equal length")
        out = []
        for idx, v in enumerate(seq):
            if type(v) is not int or v < 0 or v >= n_verts:
                raise ValueError(f"{key}[{idx}] must be an int in [0, {n_verts})")
            out.append(v)
        faces[key] = out

    fi, fj, fk = faces["i"], faces["j"], faces["k"]
    for idx in range(n_tris):
        if fi[idx] == fj[idx] or fj[idx] == fk[idx] or fk[idx] == fi[idx]:
            raise ValueError(f"triangle {idx} must reference 3 distinct vertices")

    return {
        "type": "mesh3d",
        "x": coords["x"],
        "y": coords["y"],
        "z": coords["z"],
        "i": fi,
        "j": fj,
        "k": fk,
    }


def _rotation_matrix_xyz(rx_deg, ry_deg, rz_deg):
    rx = math.radians(rx_deg)
    ry = math.radians(ry_deg)
    rz = math.radians(rz_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    # R = Rz @ Ry @ Rx
    return (
        (cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx),
        (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx),
        (-sy, cy * sx, cy * cx),
    )


def transform_mesh3d(
    mesh,
    scale=1.0,
    translate=(0.0, 0.0, 0.0),
    rotate_xyz_deg=(0.0, 0.0, 0.0),
    up_axis="z",
    target_up_axis="z",
    ground_to_floor=False,
):
    """Apply scale, XYZ rotation, right-handed up-axis conversion, grounding, and translation.

    Axis conversions are proper rotations (det = +1) preserving outward winding:
    - ``z -> y``: ``(x, y, z) -> (x, z, -y)``
    - ``y -> z``: ``(x, y, z) -> (x, -z, y)``
    When ``ground_to_floor`` is True, the mesh is shifted along ``target_up_axis``
    so its minimum coordinate is 0 before ``translate`` is added.
    """
    data = validate_mesh3d(mesh)
    if up_axis not in ("y", "z"):
        raise ValueError("up_axis must be 'y' or 'z'")
    if target_up_axis not in ("y", "z"):
        raise ValueError("target_up_axis must be 'y' or 'z'")
    if type(ground_to_floor) is not bool:
        raise ValueError("ground_to_floor must be a bool")

    if isinstance(scale, (tuple, list)):
        sx, sy, sz = _vec3(scale, "scale")
    else:
        s = _finite(scale, "scale")
        sx, sy, sz = s, s, s
    if sx <= 0.0 or sy <= 0.0 or sz <= 0.0:
        raise ValueError("scale components must be > 0")

    tx, ty, tz = _vec3(translate, "translate")
    rx, ry, rz = _vec3(rotate_xyz_deg, "rotate_xyz_deg")
    has_rot = (rx != 0.0 or ry != 0.0 or rz != 0.0)
    r0, r1, r2 = _rotation_matrix_xyz(rx, ry, rz) if has_rot else ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

    out_x, out_y, out_z = [], [], []
    for vx, vy, vz in zip(data["x"], data["y"], data["z"]):
        px, py, pz = vx * sx, vy * sy, vz * sz
        if has_rot:
            qx = r0[0] * px + r0[1] * py + r0[2] * pz
            qy = r1[0] * px + r1[1] * py + r1[2] * pz
            qz = r2[0] * px + r2[1] * py + r2[2] * pz
            px, py, pz = qx, qy, qz
        if up_axis == "z" and target_up_axis == "y":
            px, py, pz = px, pz, -py
        elif up_axis == "y" and target_up_axis == "z":
            px, py, pz = px, -pz, py
        out_x.append(px)
        out_y.append(py)
        out_z.append(pz)

    if ground_to_floor:
        if target_up_axis == "y":
            shift = -min(out_y)
            out_y = [v + shift for v in out_y]
        else:
            shift = -min(out_z)
            out_z = [v + shift for v in out_z]

    final_x = [_zero(_finite(v + tx, "x")) for v in out_x]
    final_y = [_zero(_finite(v + ty, "y")) for v in out_y]
    final_z = [_zero(_finite(v + tz, "z")) for v in out_z]

    return {
        "type": "mesh3d",
        "x": final_x,
        "y": final_y,
        "z": final_z,
        "i": data["i"],
        "j": data["j"],
        "k": data["k"],
    }


def inspect_mesh3d(mesh, unit="mm"):
    """Compute bounds, real-world dimensions, volume, surface area, and manifold diagnostics."""
    data = validate_mesh3d(mesh)
    scale_m = unit_scale_to_meters(unit)

    xs, ys, zs = data["x"], data["y"], data["z"]
    fi, fj, fk = data["i"], data["j"], data["k"]
    n_verts = len(xs)
    n_tris = len(fi)

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    dx, dy, dz = max_x - min_x, max_y - min_y, max_z - min_z
    cx, cy, cz = 0.5 * (min_x + max_x), 0.5 * (min_y + max_y), 0.5 * (min_z + max_z)
    size_m = [_zero(dx * scale_m), _zero(dy * scale_m), _zero(dz * scale_m)]

    used_verts = set()
    edge_counts = {}
    undirected_edges = set()
    surface_area = 0.0
    signed_volume = 0.0
    degenerate_count = 0

    for idx in range(n_tris):
        ia, ib, ic = fi[idx], fj[idx], fk[idx]
        used_verts.add(ia)
        used_verts.add(ib)
        used_verts.add(ic)

        for u, v in ((ia, ib), (ib, ic), (ic, ia)):
            edge_counts[(u, v)] = edge_counts.get((u, v), 0) + 1
            undirected_edges.add((u, v) if u < v else (v, u))

        a = (xs[ia], ys[ia], zs[ia])
        b = (xs[ib], ys[ib], zs[ib])
        c = (xs[ic], ys[ic], zs[ic])
        ab = _sub(b, a)
        ac = _sub(c, a)
        bc = _sub(c, b)
        cross = _cross(ab, ac)
        cross_len = math.sqrt(_len_sq(cross))
        max_edge_sq = max(_len_sq(ab), _len_sq(ac), _len_sq(bc))
        if max_edge_sq == 0.0 or cross_len <= _DEGENERATE_REL_TOL * max_edge_sq:
            degenerate_count += 1
        surface_area += 0.5 * cross_len
        signed_volume += _dot(a, _cross(b, c)) / 6.0

    non_manifold_edge_count = sum(1 for count in edge_counts.values() if count > 1)
    boundary_edge_count = sum(
        1 for (u, v), count in edge_counts.items() if edge_counts.get((v, u), 0) != count
    )
    is_closed = n_tris >= 4 and non_manifold_edge_count == 0 and boundary_edge_count == 0
    outward_oriented = is_closed and signed_volume > 0.0
    printable_watertight = outward_oriented and degenerate_count == 0
    ar_ready = n_tris >= 1 and degenerate_count < n_tris and max(size_m) > 0.0
    volume = abs(signed_volume)
    scale_cm = scale_m * 100.0

    return {
        "vertex_count": n_verts,
        "triangle_count": n_tris,
        "used_vertex_count": len(used_verts),
        "unused_vertex_count": n_verts - len(used_verts),
        "unit": unit,
        "scale_to_meters": scale_m,
        "bounds": {
            "min": [_zero(min_x), _zero(min_y), _zero(min_z)],
            "max": [_zero(max_x), _zero(max_y), _zero(max_z)],
            "size": [_zero(dx), _zero(dy), _zero(dz)],
            "center": [_zero(cx), _zero(cy), _zero(cz)],
        },
        "size_m": size_m,
        "surface_area": _zero(surface_area),
        "surface_area_m2": _zero(surface_area * scale_m * scale_m),
        "signed_volume": _zero(signed_volume),
        "volume": _zero(volume),
        "volume_cm3": _zero(volume * scale_cm * scale_cm * scale_cm),
        "edge_count": len(undirected_edges),
        "boundary_edge_count": boundary_edge_count,
        "non_manifold_edge_count": non_manifold_edge_count,
        "degenerate_triangle_count": degenerate_count,
        "is_closed": is_closed,
        "outward_oriented": outward_oriented,
        "printable_watertight": printable_watertight,
        "ar_ready": ar_ready,
    }


def _face_normal(a, b, c):
    cross = _cross(_sub(b, a), _sub(c, a))
    length = math.sqrt(_len_sq(cross))
    if length <= _NORMAL_EPS:
        return (0.0, 0.0, 0.0)
    return (_zero(cross[0] / length), _zero(cross[1] / length), _zero(cross[2] / length))

def _unit_view_direction(view_direction):
    vx, vy, vz = _vec3(view_direction, "view_direction")
    length = math.sqrt(vx * vx + vy * vy + vz * vz)
    if length == 0.0:
        raise ValueError("view_direction must be a non-zero vector")
    return (vx / length, vy / length, vz / length)


def _check_epsilon(epsilon):
    value = _finite(epsilon, "epsilon")
    if value < 0.0 or value >= 1.0:
        raise ValueError("epsilon must satisfy 0 <= epsilon < 1")
    return value


def silhouette_edges_mesh3d(mesh, view_direction, *, epsilon=1e-12):
    """Extract the visible silhouette (contour) edges of a ``mesh3d`` dict.

    ``view_direction`` points from the mesh **toward the viewer** (the
    negation of a camera forward vector), in the same frame as the mesh
    coordinates; it need not be unit length but must be non-zero. A face is
    front-facing when ``dot(unit_normal, unit_view) > epsilon``, back-facing
    when the dot is ``< -epsilon``, and edge-on (including degenerate faces,
    whose normal is zero) otherwise. Winding therefore matters: outward CCW
    winding, as ``inspect_mesh3d`` assumes, gives the outer contour.

    An undirected edge is a contour edge when at least one incident face is
    front-facing and at least one is not (back-facing or edge-on), or when it
    is a boundary edge (exactly one incident face, included regardless of
    facing so open sheets keep their outline). The front-inclusive tie-break
    makes axis-aligned views exact: a cube viewed along ``+Z`` yields its 4
    top perimeter edges, not the hidden bottom square. Non-manifold edges
    (3+ incident faces) follow the same any-front / any-non-front rule and
    are counted in ``non_manifold_edge_count``.

    Returns a dict with sorted ``edges`` / ``boundary_edges`` as ``(u, v)``
    index tuples with ``u < v``, their total ``perimeter`` length in mesh
    units, and front/back/edge-on/degenerate face counts. This is the
    combinatorial contour only: no projection, occlusion, or hidden-line
    removal beyond face facing.
    """
    data = validate_mesh3d(mesh)
    view = _unit_view_direction(view_direction)
    eps = _check_epsilon(epsilon)
    xs, ys, zs = data["x"], data["y"], data["z"]

    signs = []
    front = back = edge_on = degenerate = 0
    for ia, ib, ic in zip(data["i"], data["j"], data["k"]):
        a = (xs[ia], ys[ia], zs[ia])
        b = (xs[ib], ys[ib], zs[ib])
        c = (xs[ic], ys[ic], zs[ic])
        normal = _face_normal(a, b, c)
        if normal == (0.0, 0.0, 0.0):
            degenerate += 1
            signs.append(0)
            edge_on += 1
            continue
        facing = _dot(normal, view)
        if facing > eps:
            signs.append(1)
            front += 1
        elif facing < -eps:
            signs.append(-1)
            back += 1
        else:
            signs.append(0)
            edge_on += 1

    incident = {}
    for face_idx, (ia, ib, ic) in enumerate(zip(data["i"], data["j"], data["k"])):
        for u, v in ((ia, ib), (ib, ic), (ic, ia)):
            edge = (u, v) if u < v else (v, u)
            incident.setdefault(edge, []).append(signs[face_idx])

    edges = []
    boundary_edges = []
    non_manifold = 0
    perimeter = 0.0
    for edge in sorted(incident):
        face_signs = incident[edge]
        if len(face_signs) > 2:
            non_manifold += 1
        is_boundary = len(face_signs) == 1
        if is_boundary:
            boundary_edges.append(edge)
        if is_boundary or (1 in face_signs and any(s != 1 for s in face_signs)):
            edges.append(edge)
            u, v = edge
            perimeter += math.sqrt(
                (xs[u] - xs[v]) ** 2 + (ys[u] - ys[v]) ** 2 + (zs[u] - zs[v]) ** 2
            )

    return {
        "edges": edges,
        "boundary_edges": boundary_edges,
        "perimeter": _zero(perimeter),
        "front_face_count": front,
        "back_face_count": back,
        "edge_on_face_count": edge_on,
        "degenerate_face_count": degenerate,
        "non_manifold_edge_count": non_manifold,
    }


def mesh3d_vertex_centroid(mesh):
    """Return the mean of the mesh vertices as an ``(x, y, z)`` tuple.

    This is the vertex centroid (every vertex weighted equally), not the
    volume centroid and not the bounds center from ``inspect_mesh3d``.
    """
    data = validate_mesh3d(mesh)
    n = len(data["x"])
    return (
        _zero(sum(data["x"]) / n),
        _zero(sum(data["y"]) / n),
        _zero(sum(data["z"]) / n),
    )


def move_mesh3d_preserving_contour(mesh, delta, view_direction, *, epsilon=1e-12, tolerance=1e-9):
    """Rigidly translate a selected object and verify its contour is preserved.

    The move itself is delegated to ``transform_mesh3d(translate=delta)``;
    topology, winding, and face normals are unchanged by translation, so the
    silhouette edge set for a fixed ``view_direction`` must be identical
    before and after. The returned report proves it instead of assuming it:

    - ``contour_edges_before`` / ``contour_edges_after`` and
      ``perimeter_before`` / ``perimeter_after`` from
      ``silhouette_edges_mesh3d``;
    - ``max_relative_offset_error``: largest change in any vertex offset from
      the vertex centroid (shape preservation, O(n));
    - ``max_edge_length_error``: largest change over all unique mesh edges;
    - ``vertex_centroid_before`` / ``vertex_centroid_after`` (the latter is
      the former plus ``delta`` up to ``max_centroid_error``);
    - ``contour_preserved``: edge sets equal and every error within
      ``tolerance * max(1, coordinate scale)``.

    Returns ``{"mesh": moved_mesh, ...report...}``. ``delta`` and
    ``view_direction`` are validated strictly (finite, non-bool; view
    non-zero); ``tolerance`` must be finite and ``>= 0``.
    """
    data = validate_mesh3d(mesh)
    dx, dy, dz = _vec3(delta, "delta")
    tol = _finite(tolerance, "tolerance")
    if tol < 0.0:
        raise ValueError("tolerance must be >= 0")
    # Validate view/epsilon once here so bad input fails before any move.
    _unit_view_direction(view_direction)
    _check_epsilon(epsilon)

    moved = transform_mesh3d(data, translate=(dx, dy, dz))
    before = silhouette_edges_mesh3d(data, view_direction, epsilon=epsilon)
    after = silhouette_edges_mesh3d(moved, view_direction, epsilon=epsilon)
    centroid_before = mesh3d_vertex_centroid(data)
    centroid_after = mesh3d_vertex_centroid(moved)

    max_offset_error = 0.0
    for axis, center_before, center_after in zip(
        ("x", "y", "z"), centroid_before, centroid_after
    ):
        for old, new in zip(data[axis], moved[axis]):
            error = abs((new - center_after) - (old - center_before))
            if error > max_offset_error:
                max_offset_error = error

    unique_edges = set()
    for ia, ib, ic in zip(data["i"], data["j"], data["k"]):
        for u, v in ((ia, ib), (ib, ic), (ic, ia)):
            unique_edges.add((u, v) if u < v else (v, u))
    max_edge_error = 0.0
    for u, v in unique_edges:
        old_len = math.sqrt(
            (data["x"][u] - data["x"][v]) ** 2
            + (data["y"][u] - data["y"][v]) ** 2
            + (data["z"][u] - data["z"][v]) ** 2
        )
        new_len = math.sqrt(
            (moved["x"][u] - moved["x"][v]) ** 2
            + (moved["y"][u] - moved["y"][v]) ** 2
            + (moved["z"][u] - moved["z"][v]) ** 2
        )
        error = abs(new_len - old_len)
        if error > max_edge_error:
            max_edge_error = error

    centroid_error = max(
        abs(centroid_after[0] - (centroid_before[0] + dx)),
        abs(centroid_after[1] - (centroid_before[1] + dy)),
        abs(centroid_after[2] - (centroid_before[2] + dz)),
    )
    scale = max(
        [1.0]
        + [abs(v) for axis in ("x", "y", "z") for v in data[axis]]
        + [abs(dx), abs(dy), abs(dz)]
    )
    perimeter_error = abs(after["perimeter"] - before["perimeter"])
    preserved = (
        before["edges"] == after["edges"]
        and max_offset_error <= tol * scale
        and max_edge_error <= tol * scale
        and perimeter_error <= tol * scale
        and centroid_error <= tol * scale
    )
    return {
        "mesh": moved,
        "delta": (dx, dy, dz),
        "contour_edges_before": before["edges"],
        "contour_edges_after": after["edges"],
        "perimeter_before": before["perimeter"],
        "perimeter_after": after["perimeter"],
        "vertex_centroid_before": centroid_before,
        "vertex_centroid_after": centroid_after,
        "max_relative_offset_error": _zero(max_offset_error),
        "max_edge_length_error": _zero(max_edge_error),
        "max_perimeter_error": _zero(perimeter_error),
        "max_centroid_error": _zero(centroid_error),
        "contour_preserved": preserved,
    }


def _scaled_for_stl(mesh, unit, target_unit, ground_to_floor):
    factor = unit_scale_to_meters(unit) / unit_scale_to_meters(target_unit)
    return transform_mesh3d(
        mesh,
        scale=factor,
        up_axis="z",
        target_up_axis="z",
        ground_to_floor=ground_to_floor,
    )


def mesh3d_to_stl_ascii(mesh, name="mesh3d", unit="mm", target_unit="mm", ground_to_floor=False):
    """Serialize a Z-up ``mesh3d`` dict to ASCII STL text scaled to ``target_unit``."""
    data = _scaled_for_stl(mesh, unit, target_unit, ground_to_floor)
    safe = _safe_name(name)
    xs, ys, zs = data["x"], data["y"], data["z"]
    lines = [f"solid {safe}"]
    for ia, ib, ic in zip(data["i"], data["j"], data["k"]):
        a = (xs[ia], ys[ia], zs[ia])
        b = (xs[ib], ys[ib], zs[ib])
        c = (xs[ic], ys[ic], zs[ic])
        nx, ny, nz = _face_normal(a, b, c)
        lines.append(f"  facet normal {nx:.6g} {ny:.6g} {nz:.6g}")
        lines.append("    outer loop")
        lines.append(f"      vertex {a[0]:.6g} {a[1]:.6g} {a[2]:.6g}")
        lines.append(f"      vertex {b[0]:.6g} {b[1]:.6g} {b[2]:.6g}")
        lines.append(f"      vertex {c[0]:.6g} {c[1]:.6g} {c[2]:.6g}")
        lines.append("    endloop")
        lines.append("  endfacet")
    lines.append(f"endsolid {safe}")
    return "\n".join(lines) + "\n"


def mesh3d_to_stl_binary(mesh, header="Aoi triglib.mesh3d STL", unit="mm", target_unit="mm", ground_to_floor=False):
    """Serialize a Z-up ``mesh3d`` dict to binary STL bytes scaled to ``target_unit``."""
    data = _scaled_for_stl(mesh, unit, target_unit, ground_to_floor)
    raw_header = str(header).encode("ascii", errors="replace")
    # Strict STL readers treat headers beginning with "solid" as ASCII STL.
    if raw_header.lower().startswith(b"solid"):
        raw_header = b"binary-" + raw_header
    header_bytes = raw_header[:80].ljust(80, b"\x00")

    xs, ys, zs = data["x"], data["y"], data["z"]
    n_tris = len(data["i"])
    chunks = [header_bytes, struct.pack("<I", n_tris)]
    for ia, ib, ic in zip(data["i"], data["j"], data["k"]):
        a = (xs[ia], ys[ia], zs[ia])
        b = (xs[ib], ys[ib], zs[ib])
        c = (xs[ic], ys[ic], zs[ic])
        nx, ny, nz = _face_normal(a, b, c)
        chunks.append(
            struct.pack(
                "<12fH",
                nx, ny, nz,
                a[0], a[1], a[2],
                b[0], b[1], b[2],
                c[0], c[1], c[2],
                0,
            )
        )
    return b"".join(chunks)


def _validate_color_rgba(color_rgba):
    if not isinstance(color_rgba, (tuple, list)) or len(color_rgba) != 4:
        raise ValueError("color_rgba must be a sequence of 4 finite numbers in [0, 1]")
    out = []
    for idx, ch in enumerate(color_rgba):
        val = _finite(ch, f"color_rgba[{idx}]")
        if val < 0.0 or val > 1.0:
            raise ValueError(f"color_rgba[{idx}] must be in [0, 1]")
        out.append(_zero(val))
    return out


def mesh3d_to_glb(
    mesh,
    name="mesh3d",
    unit="mm",
    up_axis="z",
    ground_to_floor=True,
    color_rgba=_DEFAULT_COLOR_RGBA,
):
    """Serialize a ``mesh3d`` dict to glTF 2.0 binary (``.glb``) bytes for AR/WebXR.

    Output coordinates are right-handed Y-up in meters, optionally grounded at ``y = 0``.
    """
    rgba = _validate_color_rgba(color_rgba)
    data = transform_mesh3d(
        mesh,
        scale=unit_scale_to_meters(unit),
        up_axis=up_axis,
        target_up_axis="y",
        ground_to_floor=ground_to_floor,
    )
    safe = _safe_name(name)
    xs, ys, zs = data["x"], data["y"], data["z"]
    fi, fj, fk = data["i"], data["j"], data["k"]
    n_verts = len(xs)
    n_tris = len(fi)

    # Accumulate area-weighted vertex normals (unnormalized face cross product).
    nx_acc = [0.0] * n_verts
    ny_acc = [0.0] * n_verts
    nz_acc = [0.0] * n_verts
    for ia, ib, ic in zip(fi, fj, fk):
        a = (xs[ia], ys[ia], zs[ia])
        b = (xs[ib], ys[ib], zs[ib])
        c = (xs[ic], ys[ic], zs[ic])
        cx, cy, cz = _cross(_sub(b, a), _sub(c, a))
        for idx in (ia, ib, ic):
            nx_acc[idx] += cx
            ny_acc[idx] += cy
            nz_acc[idx] += cz

    pos_buf = bytearray()
    norm_buf = bytearray()
    min_pos = [math.inf, math.inf, math.inf]
    max_pos = [-math.inf, -math.inf, -math.inf]

    for idx in range(n_verts):
        packed_pos = struct.pack("<3f", xs[idx], ys[idx], zs[idx])
        px, py, pz = struct.unpack("<3f", packed_pos)
        pos_buf.extend(packed_pos)
        if px < min_pos[0]:
            min_pos[0] = px
        if py < min_pos[1]:
            min_pos[1] = py
        if pz < min_pos[2]:
            min_pos[2] = pz
        if px > max_pos[0]:
            max_pos[0] = px
        if py > max_pos[1]:
            max_pos[1] = py
        if pz > max_pos[2]:
            max_pos[2] = pz

        nx, ny, nz = nx_acc[idx], ny_acc[idx], nz_acc[idx]
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nlen <= _NORMAL_EPS:
            nx, ny, nz = 0.0, 1.0, 0.0
        else:
            nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
        norm_buf.extend(struct.pack("<3f", _zero(nx), _zero(ny), _zero(nz)))

    if n_verts <= 65535:
        idx_fmt = "<3H"
        idx_component_type = 5123  # UNSIGNED_SHORT
    else:
        idx_fmt = "<3I"
        idx_component_type = 5125  # UNSIGNED_INT

    idx_buf = bytearray()
    for ia, ib, ic in zip(fi, fj, fk):
        idx_buf.extend(struct.pack(idx_fmt, ia, ib, ic))

    pos_offset = 0
    pos_len = len(pos_buf)
    norm_offset = pos_offset + pos_len
    norm_len = len(norm_buf)
    idx_offset = norm_offset + norm_len
    idx_len = len(idx_buf)

    bin_buf = bytearray()
    bin_buf.extend(pos_buf)
    bin_buf.extend(norm_buf)
    bin_buf.extend(idx_buf)
    bin_pad = (-len(bin_buf)) % 4
    if bin_pad:
        bin_buf.extend(b"\x00" * bin_pad)

    gltf = {
        "asset": {"version": "2.0", "generator": "Aoi triglib.mesh3d"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": safe, "mesh": 0}],
        "materials": [
            {
                "name": safe,
                "doubleSided": True,
                "pbrMetallicRoughness": {
                    "baseColorFactor": rgba,
                    "metallicFactor": 0.1,
                    "roughnessFactor": 0.7,
                },
            }
        ],
        "meshes": [
            {
                "name": safe,
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "NORMAL": 1},
                        "indices": 2,
                        "material": 0,
                        "mode": 4,
                    }
                ],
            }
        ],
        "buffers": [{"byteLength": len(bin_buf)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": pos_offset, "byteLength": pos_len, "target": 34962},
            {"buffer": 0, "byteOffset": norm_offset, "byteLength": norm_len, "target": 34962},
            {"buffer": 0, "byteOffset": idx_offset, "byteLength": idx_len, "target": 34963},
        ],
        "accessors": [
            {
                "bufferView": 0,
                "componentType": 5126,
                "count": n_verts,
                "type": "VEC3",
                "min": [_zero(v) for v in min_pos],
                "max": [_zero(v) for v in max_pos],
            },
            {
                "bufferView": 1,
                "componentType": 5126,
                "count": n_verts,
                "type": "VEC3",
            },
            {
                "bufferView": 2,
                "componentType": idx_component_type,
                "count": 3 * n_tris,
                "type": "SCALAR",
            },
        ],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    json_pad = (-len(json_bytes)) % 4
    if json_pad:
        json_bytes += b" " * json_pad

    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    header = struct.pack("<4sII", _GLB_MAGIC, _GLB_VERSION, total_length)
    json_chunk = struct.pack("<II", len(json_bytes), _CHUNK_JSON) + json_bytes
    bin_chunk = struct.pack("<II", len(bin_buf), _CHUNK_BIN) + bytes(bin_buf)
    return header + json_chunk + bin_chunk


def _merged_mesh3d(meshes):
    """One ``mesh3d`` holding every mesh in ``meshes``, for bounds and inspection."""
    merged = {"type": "mesh3d", "x": [], "y": [], "z": [], "i": [], "j": [], "k": []}
    for mesh in meshes:
        base = len(merged["x"])
        for axis in ("x", "y", "z"):
            merged[axis].extend(mesh[axis])
        for face in ("i", "j", "k"):
            merged[face].extend(index + base for index in mesh[face])
    return merged


def _usd_numbers(values):
    return ", ".join(f"{_zero(round(value, 9)):.9g}" for value in values)


def mesh3d_scene_to_usdz(parts, unit="mm", ground_to_floor=True, fit_m=None, name="mesh3d"):
    """Serialize ``[{"mesh": mesh3d, "color_rgba"?: [r, g, b, a]}, ...]`` to one USDZ package (bytes).

    Every mesh becomes its own prim, in right-handed Y-up metres, with the scene centred on the origin and, when
    ``ground_to_floor`` is True, standing on ``y = 0``. Sizes follow ``unit``; ``fit_m`` instead scales the whole
    scene so that its longest side is that many metres. Faces keep flat normals, so edges stay visible.

    The package follows the usdz specification: an uncompressed zip whose only file, the default layer, starts on a
    64-byte boundary.
    """
    if not isinstance(parts, (list, tuple)) or not parts or not all(isinstance(part, dict) and "mesh" in part for part in parts):
        raise ValueError("parts must be a non-empty list of {'mesh': mesh3d}")
    if type(ground_to_floor) is not bool:
        raise ValueError("ground_to_floor must be a bool")
    safe = _safe_name(name)
    colors = [_validate_color_rgba(part.get("color_rgba", _DEFAULT_COLOR_RGBA)) for part in parts]
    meshes = [transform_mesh3d(part["mesh"], scale=unit_scale_to_meters(unit), target_up_axis="y") for part in parts]
    everything = validate_mesh3d(_merged_mesh3d(meshes))
    low = [min(everything[axis]) for axis in ("x", "y", "z")]
    high = [max(everything[axis]) for axis in ("x", "y", "z")]
    factor = 1.0
    if fit_m is not None:
        target, longest = _finite(fit_m, "fit_m"), max(b - a for a, b in zip(low, high))
        if target <= 0.0 or longest <= 0.0:
            raise ValueError("fit_m needs a positive length and a mesh with some size")
        factor = target / longest
    shift = [-(low[0] + high[0]) / 2, -low[1] if ground_to_floor else 0.0, -(low[2] + high[2]) / 2]

    prims, materials = [], []
    for number, (mesh, color) in enumerate(zip(meshes, colors), 1):
        corners = list(zip(*([(value + move) * factor for value in mesh[axis]] for axis, move in zip(("x", "y", "z"), shift))))
        points, normals = [], []
        for face in zip(mesh["i"], mesh["j"], mesh["k"]):
            a, b, c = (corners[index] for index in face)
            # Scaled up first: the normal of a millimetre face must not fall under the degenerate-face limit.
            size = max(abs(v) for side in (_sub(b, a), _sub(c, a)) for v in side) or 1.0
            normal = _face_normal(*(tuple(v / size for v in point) for point in (a, b, c)))
            points += [a, b, c]
            normals += [normal if any(normal) else (0.0, 1.0, 0.0)] * 3
        lows = [min(point[axis] for point in points) for axis in range(3)]
        highs = [max(point[axis] for point in points) for axis in range(3)]
        triples = lambda rows: ", ".join(f"({_usd_numbers(row)})" for row in rows)  # noqa: E731
        prims.append(f"""
    def Mesh "object_{number}" (
        prepend apiSchemas = ["MaterialBindingAPI"]
    )
    {{
        uniform bool doubleSided = 1
        float3[] extent = [{triples([lows, highs])}]
        int[] faceVertexCounts = [{", ".join(["3"] * len(mesh["i"]))}]
        int[] faceVertexIndices = [{", ".join(map(str, range(len(points))))}]
        rel material:binding = </Workspace/Materials/material_{number}>
        normal3f[] normals = [{triples(normals)}] (
            interpolation = "vertex"
        )
        point3f[] points = [{triples(points)}]
        uniform token subdivisionScheme = "none"
    }}
""")
        materials.append(f"""
        def Material "material_{number}"
        {{
            token outputs:surface.connect = </Workspace/Materials/material_{number}/surface.outputs:surface>

            def Shader "surface"
            {{
                uniform token info:id = "UsdPreviewSurface"
                color3f inputs:diffuseColor = ({_usd_numbers(color[:3])})
                float inputs:metallic = 0.1
                float inputs:opacity = {_usd_numbers(color[3:])}
                float inputs:roughness = 0.7
                token outputs:surface
            }}
        }}
""")
    layer = f"""#usda 1.0
(
    defaultPrim = "Workspace"
    doc = "Aoi triglib.mesh3d"
    metersPerUnit = 1
    upAxis = "Y"
)

def Xform "Workspace" (
    kind = "component"
)
{{{"".join(prims)}
    def Scope "Materials"
    {{{"".join(materials)}    }}
}}
""".encode("ascii")

    entry = zipfile.ZipInfo(f"{safe}.usda", date_time=(1980, 1, 1, 0, 0, 0))
    gap = -(30 + len(entry.filename) + 4) % 64   # a local header is 30 bytes and the name; an extra field has 4 of its own
    entry.extra = struct.pack("<HH", 0x1986, gap) + bytes(gap)
    package = io.BytesIO()
    with zipfile.ZipFile(package, "w", zipfile.ZIP_STORED) as archive:
        archive.writestr(entry, layer)
    return package.getvalue()


def parse_glb_summary(data):
    """Validate a GLB 2.0 byte payload and return its structural summary."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError("data must be bytes-like")
    raw = bytes(data)
    if len(raw) < 20:
        raise ValueError("GLB payload is truncated")

    magic, version, total_length = struct.unpack_from("<4sII", raw, 0)
    if magic != _GLB_MAGIC:
        raise ValueError("invalid GLB magic header")
    if version != _GLB_VERSION:
        raise ValueError(f"unsupported GLB version: {version}")
    if total_length != len(raw):
        raise ValueError("GLB header length does not match byte length")

    offset = 12
    gltf_json = None
    has_bin = False
    bin_length = 0
    while offset < len(raw):
        if offset + 8 > len(raw):
            raise ValueError("truncated GLB chunk header")
        chunk_len, chunk_type = struct.unpack_from("<II", raw, offset)
        offset += 8
        if chunk_len % 4 != 0:
            raise ValueError("GLB chunk length is not 4-byte aligned")
        if offset + chunk_len > len(raw):
            raise ValueError("truncated GLB chunk payload")
        chunk_data = raw[offset:offset + chunk_len]
        offset += chunk_len
        if chunk_type == _CHUNK_JSON:
            if gltf_json is not None:
                raise ValueError("duplicate GLB JSON chunk")
            try:
                gltf_json = json.loads(chunk_data.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError("invalid GLB JSON chunk") from exc
        elif chunk_type == _CHUNK_BIN:
            if has_bin:
                raise ValueError("duplicate GLB BIN chunk")
            has_bin = True
            bin_length = chunk_len

    if not isinstance(gltf_json, dict):
        raise ValueError("GLB payload missing JSON chunk")
    asset = gltf_json.get("asset")
    if not isinstance(asset, dict) or asset.get("version") != "2.0":
        raise ValueError("GLB asset.version must be '2.0'")

    accessors = gltf_json.get("accessors", [])
    meshes = gltf_json.get("meshes", [])
    materials = gltf_json.get("materials", [])
    if not meshes or not meshes[0].get("primitives"):
        raise ValueError("GLB payload has no mesh primitive")
    prim = meshes[0]["primitives"][0]
    attrs = prim.get("attributes", {})
    pos_idx = attrs.get("POSITION")
    if type(pos_idx) is not int or not 0 <= pos_idx < len(accessors):
        raise ValueError("GLB primitive missing valid POSITION accessor")
    pos_acc = accessors[pos_idx]
    idx_acc_index = prim.get("indices")
    if type(idx_acc_index) is int and 0 <= idx_acc_index < len(accessors):
        tri_count = int(accessors[idx_acc_index]["count"]) // 3
    else:
        tri_count = int(pos_acc["count"]) // 3

    mat_idx = prim.get("material")
    double_sided = bool(
        type(mat_idx) is int and 0 <= mat_idx < len(materials) and materials[mat_idx].get("doubleSided")
    )

    return {
        "version": version,
        "byte_length": len(raw),
        "bin_length": bin_length,
        "vertex_count": int(pos_acc["count"]),
        "triangle_count": tri_count,
        "bounds_min": pos_acc.get("min"),
        "bounds_max": pos_acc.get("max"),
        "has_normals": "NORMAL" in attrs,
        "double_sided": double_sided,
        "generator": asset.get("generator"),
        "json": gltf_json,
    }


def mesh3d_export_payload(mesh, fmt="glb", unit="mm", ground_to_floor=True, name="mesh3d", fit_m=None):
    """Build a JSON-serializable export payload (base64 bytes + inspection summary).

    ``usdz`` also takes a list of ``{"mesh": ..., "color_rgba": ...}`` and ``fit_m`` (see ``mesh3d_scene_to_usdz``).
    """
    safe = _safe_name(name)
    if fmt == "glb":
        raw = mesh3d_to_glb(mesh, name=safe, unit=unit, up_axis="z", ground_to_floor=ground_to_floor)
        mime = "model/gltf-binary"
        filename = f"{safe}.glb"
    elif fmt == "stl":
        raw = mesh3d_to_stl_binary(mesh, unit=unit, target_unit="mm", ground_to_floor=ground_to_floor)
        mime = "model/stl"
        filename = f"{safe}.stl"
    elif fmt == "stl-ascii":
        raw = mesh3d_to_stl_ascii(mesh, name=safe, unit=unit, target_unit="mm", ground_to_floor=ground_to_floor).encode("ascii")
        mime = "model/stl"
        filename = f"{safe}.stl"
    elif fmt == "usdz":
        parts = mesh if isinstance(mesh, (list, tuple)) else [{"mesh": mesh}]
        raw = mesh3d_scene_to_usdz(parts, unit=unit, ground_to_floor=ground_to_floor, fit_m=fit_m, name=safe)
        mesh = _merged_mesh3d([part["mesh"] for part in parts])
        mime = "model/vnd.usdz+zip"
        filename = f"{safe}.usdz"
    else:
        raise ValueError("fmt must be one of: glb, stl, stl-ascii, usdz")

    return {
        "format": fmt,
        "filename": filename,
        "type": mime,
        "bytes": len(raw),
        "base64": base64.b64encode(raw).decode("ascii"),
        "inspection": inspect_mesh3d(mesh, unit=unit),
    }
