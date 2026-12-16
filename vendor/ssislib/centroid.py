# SPDX-License-Identifier: MIT
"""Weighted point centroids, generalized from FFSS foot_gait.py (MIT)."""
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
#
import math


def centroid(points, weights=None):
    """Return the center of equal-dimensional points, with optional nonnegative weights."""
    rows = [tuple(point) for point in points]
    if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("expected nonempty points of equal dimension")
    masses = [1] * len(rows) if weights is None else list(weights)
    if len(masses) != len(rows):
        raise ValueError("expected one weight per point")

    def finite(x):
        return type(x) in (int, float) and math.isfinite(x)

    if not all(finite(x) for row in rows for x in row):
        raise ValueError("coordinates must be finite numbers")
    if not all(finite(w) and w >= 0 for w in masses) or not any(masses):
        raise ValueError("expected nonnegative finite weights with positive sum")
    if weights is None:
        return [sum(column) / len(rows) for column in zip(*rows)]
    total = math.fsum(masses)
    return [math.fsum(w / total * x for w, x in zip(masses, column, strict=True))
            for column in zip(*rows)]
