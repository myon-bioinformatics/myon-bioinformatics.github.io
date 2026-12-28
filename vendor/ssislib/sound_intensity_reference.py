"""Independent sound intensity and level closed-form reference (stdlib only).

SI units: watt (W), metre (m), watt per square metre (W/m²), decibel (dB).

Sound speed stays in ``sound_speed_reference``. Doppler shift stays in
``doppler_shift_reference``. This module exposes spherical spreading and
the intensity level.

Sign conventions
----------------
- Acoustic power and radius are positive.
- Intensity ``I = P / (4 π r²)`` falls with the square of distance.
- Level ``β = 10 log10(I / I0)`` uses the reference intensity
  ``I0 = 1e-12 W/m²``. The level may be negative when ``I < I0``.
"""

from __future__ import annotations

import math

from ssislib.vacuum_validation import _finite

REFERENCE_INTENSITY_W_M2 = 1.0e-12

__all__ = (
    "REFERENCE_INTENSITY_W_M2",
    "sound_intensity_level",
    "spherical_sound_intensity",
)


def spherical_sound_intensity(power_w: float, radius_m: float) -> float:
    """Return spherical intensity ``I = P / (4 π r²)`` [W/m²]."""
    power = _finite(power_w, "power_w", positive=True)
    radius = _finite(radius_m, "radius_m", positive=True)
    intensity = power / (4.0 * math.pi * radius * radius)
    return _finite(intensity, "spherical_sound_intensity")


def sound_intensity_level(
    intensity_w_m2: float,
    reference_w_m2: float = REFERENCE_INTENSITY_W_M2,
) -> float:
    """Return intensity level ``β = 10 log10(I / I0)`` [dB]."""
    intensity = _finite(intensity_w_m2, "intensity_w_m2", positive=True)
    reference = _finite(reference_w_m2, "reference_w_m2", positive=True)
    return _finite(10.0 * math.log10(intensity / reference), "sound_intensity_level")
