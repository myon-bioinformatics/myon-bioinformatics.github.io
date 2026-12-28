"""Small synthetic hair specimen for the existing Plotly mesh3d editor.

Straight bundles are triangular prisms with horizontal cross-sections. A
horizontal cut above the scalp changes only each crossing bundle's tip
position, not its root or face indices. This is a geometric specimen, not
a physically simulated hairstyle or an imported hair asset.
"""

import math


def hair_mesh(spec, *, cut=False):
    """Generate the scalp and straight bundles from the manuscript's TOON data."""
    if not isinstance(spec, dict) or set(spec) != {
        "radii", "angles", "around", "length", "bundle_radius", "cut_z"
    } or type(cut) is not bool:
        raise ValueError("invalid hair specimen fields")
    radii = spec["radii"]
    angles = spec["angles"]
    around = spec["around"]

    def bounded(value, lower, upper):
        return type(value) in (int, float) and lower <= value <= upper

    if (not isinstance(radii, list) or len(radii) != 3
            or not all(bounded(v, 0.1, 10) for v in radii)
            or not isinstance(angles, list) or not 1 <= len(angles) <= 8
            or not all(bounded(v, 5, 85) for v in angles)
            or sorted(set(angles)) != angles
            or type(around) is not int or not 3 <= around <= 24
            or not bounded(spec["length"], 0.01, 10)
            or not bounded(spec["bundle_radius"], 0.001, min(radii) / 6)
            or not bounded(spec["cut_z"], radii[2], 20)):
        raise ValueError("invalid hair specimen dimensions")
    # One pole, one equatorial ring, one base centre and six vertices per
    # bundle; enforce the existing editor's bounds before allocating a mesh.
    bundles = len(angles) * around
    if 2 + around + 7 * bundles > 1000 or 2 * around + 10 * bundles > 2000:
        raise ValueError("hair specimen exceeds mesh3d limits")

    rx, ry, rz = radii
    vertices = [(0, 0, rz)]
    faces = []
    # Use the actual follicle vertices as scalp ring vertices.
    for angle in [*angles, 90]:
        sin_theta, cos_theta = math.sin(math.radians(angle)), math.cos(math.radians(angle))
        for column in range(around):
            phi = math.tau * column / around
            vertices.append((rx * sin_theta * math.cos(phi),
                             ry * sin_theta * math.sin(phi),
                             rz * cos_theta if angle != 90 else 0))
    for column in range(around):
        faces.append((0, 1 + column, 1 + (column + 1) % around))
    for row in range(len(angles)):
        for column in range(around):
            a = 1 + row * around + column
            b = 1 + row * around + (column + 1) % around
            faces.extend(((a, a + around, b + around), (a, b + around, b)))
    centre = len(vertices)
    vertices.append((0, 0, 0))
    for column in range(around):
        a = 1 + bundles + column
        b = 1 + bundles + (column + 1) % around
        faces.append((centre, b, a))

    roots = vertices[1:1 + bundles]
    for root in roots:
        # Unit outward normal is the normalized gradient of the ellipsoid.
        normal = tuple(value / radius ** 2 for value, radius in zip(root, radii, strict=True))
        norm = math.hypot(*normal)
        tip = tuple(value + spec["length"] * n / norm
                    for value, n in zip(root, normal, strict=True))
        plane = spec["cut_z"]
        if cut and tip[2] > plane:
            # Exact line-plane intersection: plane > every root z.
            t = (plane - root[2]) / (tip[2] - root[2])
            tip = (root[0] + t * (tip[0] - root[0]), root[1] + t * (tip[1] - root[1]), plane)
        first = len(vertices)
        for x, y, z in (root, tip):
            for corner in range(3):
                phi = math.tau * corner / 3
                r = spec["bundle_radius"]
                vertices.append((x + r * math.cos(phi), y + r * math.sin(phi), z))
        faces.extend(((first, first + 2, first + 1), (first + 3, first + 4, first + 5)))
        for corner in range(3):
            a, b = first + corner, first + (corner + 1) % 3
            faces.extend(((a, b, b + 3), (a, b + 3, a + 3)))

    return {"type": "mesh3d",
            **{key: list(values) for key, values in zip("xyz", zip(*vertices), strict=True)},
            **{key: list(values) for key, values in zip("ijk", zip(*faces), strict=True)}}
