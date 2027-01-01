"""Closed-form effective potential for power-law central-force motion.

Attractive specific force ``-k / r**n`` (``k > 0``) with specific angular
momentum ``h = r**2 * theta_dot`` separates the radial motion into

    E = vr**2 / 2 + V_eff(r),   V_eff(r) = V(r) + h**2 / (2 r**2),

with ``V(r) = -k / ((n - 1) r**(n - 1))`` for ``n != 1`` and
``V(r) = k * log(r)`` (zero at ``r = 1``) for ``n == 1``.  Allowed radii
are those with ``E >= V_eff(r)``; turning points are where equality holds
and ``vr = 0``.

This is the SSIS closed-form layer for github.io #1114: it supplies the
effective-potential curve, the energy level and the turning radii that
the workshop assembly overlays on the numerical orbit.  The generic
mathematics (Binet transform, stability sign) lives in Aoi
(``research/central_force_math.py``); time integration lives in
FluidFullSpeedSimulation (``central_force_sim`` /
``central_force_error_sim``); the inverse-cube ``r(theta)`` closed form
lives in ``inverse_cube_orbit_reference`` and the inverse-square ellipse
in ``kepler_orbit_reference``.

Turning points are elementary only for ``n = 2`` (quadratic in ``r``) and
``n = 3`` (``V_eff`` is a single ``1 / r**2`` term).  For other exponents
the potential curve is still exact, but turning radii belong to a
numerical root find, so ``central_force_turning_points`` refuses them
instead of approximating silently.
"""

import math

from ssislib.vacuum_validation import _finite

_MAX_SAMPLES = 4096


def _check_exponent(exponent):
    return _finite(exponent, "exponent", positive=True)


def central_force_effective_potential(
    r_m: float = 1.0,
    *,
    exponent: float = 2.0,
    k: float = 1.0,
    h_m2_s: float = 0.5,
) -> dict[str, float]:
    """Return ``V``, the centrifugal term and ``V_eff`` at radius ``r_m``.

    All quantities are specific (per unit mass): energy in J/kg, ``h`` in
    m^2/s, and ``k`` in m^(n+1)/s^2 for the chosen exponent.
    """
    r = _finite(r_m, "r_m", positive=True)
    n = _check_exponent(exponent)
    kk = _finite(k, "k", positive=True)
    h = _finite(h_m2_s, "h_m2_s")
    if n == 1.0:
        potential = kk * math.log(r)
    else:
        potential = -kk / ((n - 1.0) * r ** (n - 1.0))
    centrifugal = h * h / (2.0 * r * r)
    return {
        "r_m": r,
        "exponent": n,
        "potential_j_per_kg": potential,
        "centrifugal_j_per_kg": centrifugal,
        "effective_potential_j_per_kg": potential + centrifugal,
    }


def central_force_circular_orbit(
    *,
    exponent: float = 2.0,
    k: float = 1.0,
    h_m2_s: float = 0.5,
) -> dict[str, float | str | None]:
    """Circular-orbit radius and radial stability for ``-k / r**n``.

    ``V_eff'(r) = k / r**n - h**2 / r**3`` vanishes at
    ``r**(3 - n) = h**2 / k``.  The extremum is a stable minimum for
    ``n < 3``, an unstable maximum for ``n > 3``, and degenerate at
    ``n = 3`` where ``V_eff = (h**2 - k) / (2 r**2)`` is monotone (flat
    only when ``h**2 == k``, the unstable-circle case of the
    inverse-cube reference).
    """
    n = _check_exponent(exponent)
    kk = _finite(k, "k", positive=True)
    h = _finite(h_m2_s, "h_m2_s")
    if h == 0.0:
        return {
            "exponent": n,
            "r_circular_m": None,
            "stability": "none_radial_fall",
            "effective_potential_j_per_kg": None,
        }
    if n == 3.0:
        stability = "degenerate_flat" if h * h == kk else "degenerate_monotone"
        return {
            "exponent": n,
            "r_circular_m": None,
            "stability": stability,
            "effective_potential_j_per_kg": None,
        }
    r_circ = (h * h / kk) ** (1.0 / (3.0 - n))
    state = central_force_effective_potential(r_circ, exponent=n, k=kk, h_m2_s=h)
    return {
        "exponent": n,
        "r_circular_m": r_circ,
        "stability": "stable" if n < 3.0 else "unstable",
        "effective_potential_j_per_kg": state["effective_potential_j_per_kg"],
    }


def central_force_turning_points(
    *,
    exponent: float = 2.0,
    k: float = 1.0,
    h_m2_s: float = 0.5,
    energy_j_per_kg: float = -0.375,
) -> dict[str, float | str | list[float]]:
    """Exact turning radii (``E == V_eff(r)``) for ``n = 2`` and ``n = 3``.

    ``n = 2``: ``E r**2 + k r - h**2 / 2 = 0``.  Bound motion (``E < 0``,
    above the circular minimum) has two positive roots -- periapsis and
    apoapsis; unbound motion has one.  ``n = 3``:
    ``E = (h**2 - k) / (2 r**2)`` has at most one positive root, and
    none when ``E`` and ``h**2 - k`` have opposite signs (the particle
    either always falls in or always escapes, matching the regime split
    in ``inverse_cube_orbit_reference``).
    """
    n = _check_exponent(exponent)
    kk = _finite(k, "k", positive=True)
    h = _finite(h_m2_s, "h_m2_s")
    energy = _finite(energy_j_per_kg, "energy_j_per_kg")
    if n not in (2.0, 3.0):
        raise ValueError(
            "exact turning points are elementary only for exponent 2 or 3; "
            "use the effective-potential curve with a numerical root find "
            "for other exponents"
        )
    roots: list[float] = []
    if n == 2.0:
        if energy == 0.0:
            if h != 0.0:
                roots = [h * h / (2.0 * kk)]
        else:
            disc = kk * kk + 2.0 * energy * h * h
            if disc >= 0.0:
                root_disc = math.sqrt(disc)
                far = (-kk - root_disc) / (2.0 * energy)
                # Rationalise the cancelling root (-k + sqrt(disc))/(2E).
                # Close to E=0, the subtraction can round to zero and lose
                # a real turning point. Divide before multiplying by h to
                # avoid squaring h unnecessarily. Keep the repeated root
                # identical at the circular limit (disc == 0).
                near = far if root_disc == 0.0 else h * (h / (kk + root_disc))
                roots = sorted(r for r in (far, near) if r > 0.0)
    else:
        coeff = 0.5 * (h * h - kk)
        if coeff != 0.0 and energy != 0.0 and (coeff > 0.0) == (energy > 0.0):
            roots = [math.sqrt(coeff / energy)]
    if len(roots) == 2:
        classification = "bound_between_turning_points"
    elif len(roots) == 1:
        classification = "single_turning_point"
    else:
        classification = "no_turning_point"
    return {
        "exponent": n,
        "energy_j_per_kg": energy,
        "turning_radii_m": roots,
        "classification": classification,
    }


def central_force_effective_potential_curve(
    sample_count: int = 41,
    *,
    exponent: float = 2.0,
    k: float = 1.0,
    h_m2_s: float = 0.5,
    energy_j_per_kg: float = -0.375,
    r_min_m: float = 0.2,
    r_max_m: float = 3.0,
) -> dict[str, object]:
    """Sample ``V_eff(r)`` against the constant energy level for overlay.

    Rows carry ``r_m``, ``effective_potential_j_per_kg``,
    ``energy_j_per_kg`` (the horizontal level) and
    ``radial_kinetic_j_per_kg = E - V_eff`` (negative where the radius is
    classically forbidden), so an assembly can draw the curve, the level
    and the allowed band from one definition.  Radii are log-spaced so
    the centrifugal wall near the centre stays resolved.
    """
    if type(sample_count) is not int or not 2 <= sample_count <= _MAX_SAMPLES:
        raise ValueError(f"sample_count must be an int in [2, {_MAX_SAMPLES}]")
    n = _check_exponent(exponent)
    kk = _finite(k, "k", positive=True)
    h = _finite(h_m2_s, "h_m2_s")
    energy = _finite(energy_j_per_kg, "energy_j_per_kg")
    r_min = _finite(r_min_m, "r_min_m", positive=True)
    r_max = _finite(r_max_m, "r_max_m", positive=True)
    if r_max <= r_min:
        raise ValueError("r_max_m must be > r_min_m")
    log_lo, log_hi = math.log(r_min), math.log(r_max)
    samples = []
    for i in range(sample_count):
        r = math.exp(log_lo + (log_hi - log_lo) * i / (sample_count - 1))
        v_eff = central_force_effective_potential(
            r, exponent=n, k=kk, h_m2_s=h
        )["effective_potential_j_per_kg"]
        samples.append(
            {
                "step": i,
                "r_m": r,
                "effective_potential_j_per_kg": v_eff,
                "energy_j_per_kg": energy,
                "radial_kinetic_j_per_kg": energy - v_eff,
            }
        )
    turning = (
        central_force_turning_points(
            exponent=n, k=kk, h_m2_s=h, energy_j_per_kg=energy
        )
        if n in (2.0, 3.0)
        else {"turning_radii_m": [], "classification": "numerical_root_find"}
    )
    return {
        "exponent": n,
        "energy_j_per_kg": energy,
        "specific_angular_momentum_m2_s": h,
        "turning_radii_m": turning["turning_radii_m"],
        "classification": turning["classification"],
        "samples": samples,
    }
