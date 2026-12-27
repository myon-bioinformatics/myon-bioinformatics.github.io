"""Numerically stable, domain-agnostic math primitives (stdlib only).

Replaces fragile ad-hoc formulas (catastrophic cancellation in 1 - cos(x),
quadratic formula b - sqrt(b^2 - 4c), and (exp(-r1*t) - exp(-r2*t)) / (r2 - r1)
near degenerate roots) with stable identities usable across physics, chemistry,
and pharmacokinetics modules.
"""

import math
from collections.abc import Callable
from functools import cache

from ssislib import load_vendored
from ssislib.vacuum_validation import _finite

# Machine epsilon convention aligned with PythDRagoras (_EPS = math.ulp(1.0)),
# paired with explicit named tolerances (SakAnalytics TOLERANCES pattern) rather than inline magic numbers.
MACHINE_EPS: float = math.ulp(1.0)
EPS_AGM_CONVERGENCE: float = 4.0 * MACHINE_EPS
EPS_UNIT_CLAMP: float = 1e-12
EPS_ODE_REGIME: float = 1e-12
EPS_TAYLOR_EXP: float = 1e-6
EPS_TAYLOR_TRIG: float = 1e-4
EPS_RAMP_SMALL: float = 1e-2

TOLERANCES: dict[str, float] = {
    "MACHINE_EPS": MACHINE_EPS,
    "EPS_AGM_CONVERGENCE": EPS_AGM_CONVERGENCE,
    "EPS_UNIT_CLAMP": EPS_UNIT_CLAMP,
    "EPS_ODE_REGIME": EPS_ODE_REGIME,
    "EPS_TAYLOR_EXP": EPS_TAYLOR_EXP,
    "EPS_TAYLOR_TRIG": EPS_TAYLOR_TRIG,
    "EPS_RAMP_SMALL": EPS_RAMP_SMALL,
}


def normalized_pair(a: float, b: float) -> tuple[float, float, float]:
    """Return a/(a+b), b/(a+b) and the parallel sum ab/(a+b) for positive inputs.

    Scale before adding. The parallel sum stays representable even when the
    smaller normalized weight rounds to zero.
    """
    a = _finite(a, "a", positive=True)
    b = _finite(b, "b", positive=True)
    scale = max(a, b)
    left, right = a / scale, b / scale
    total = left + right
    return left / total, right / total, min(a, b) / total


def balance_residual(initial: float, final: float, *changes: float) -> float:
    """Observed change minus signed increments in the same unit, accumulated once."""
    return math.fsum((_finite(final, "final"), -_finite(initial, "initial"),
                      *(-_finite(value, "change") for value in changes)))


@cache
def _metrics():
    return load_vendored("ssis_saka_metrics", "vendor/saka_metrics.py")


def _tolerance(value: float, name: str) -> float:
    """Zero requests exact comparison. Positive tolerances use SakAnalytics."""
    if type(value) in (int, float) and value == 0:
        return 0.0
    eps = _metrics().check_eps(value, name)
    if eps is None:
        raise ValueError(f"{name} must be specified")
    return eps


def near_zero(value: float, scale: float = 1.0, *, rel_tol: float = EPS_AGM_CONVERGENCE) -> bool:
    """Return True when ``|value| <= rel_tol * max(|scale|, 0)`` (relative zero check)."""
    value = _finite(value, "value")
    scale = _finite(scale, "scale")
    return abs(value) <= _tolerance(rel_tol, "rel_tol") * abs(scale)


def versine(theta: float) -> float:
    """Stable ``1 - cos(theta) = 2 * sin(theta / 2)^2`` without cancellation near 0."""
    theta = _finite(theta, "theta")
    s = math.sin(0.5 * theta)
    return 2.0 * s * s


def cos_diff(theta: float, theta0: float) -> float:
    """Stable ``cos(theta) - cos(theta0) = 2 * sin((theta0 + theta)/2) * sin((theta0 - theta)/2)``."""
    theta = _finite(theta, "theta")
    theta0 = _finite(theta0, "theta0")
    return 2.0 * math.sin(0.5 * (theta0 + theta)) * math.sin(0.5 * (theta0 - theta))


def complete_elliptic_k(k: float) -> float:
    """Complete elliptic integral of the first kind ``K(k)`` via arithmetic-geometric mean."""
    k = _finite(k, "k", nonnegative=True)
    if k >= 1.0:
        raise ValueError("k must be in [0, 1)")
    a = 1.0
    b = math.sqrt(1.0 - k * k)
    for _ in range(32):
        a_next = 0.5 * (a + b)
        b_next = math.sqrt(a * b)
        if near_zero(a_next - b_next, a_next, rel_tol=EPS_AGM_CONVERGENCE):
            a = a_next
            break
        a, b = a_next, b_next
    return math.pi / (2.0 * a)


def quadratic_positive_roots(b: float, c: float) -> tuple[float, float]:
    """Return ``(lambda_small, lambda_large)`` of ``lambda^2 - b*lambda + c = 0`` via Vieta's formula.

    Avoids catastrophic cancellation in ``0.5 * (b - sqrt(b^2 - 4c))`` when ``4c << b^2``.
    """
    b = _finite(b, "b", positive=True)
    c = _finite(c, "c", nonnegative=True)
    if c == 0.0:
        return 0.0, b
    half = 0.5 * b
    large = half + math.sqrt(max(0.0, half * half - c))
    small = c / large if large > 0.0 else 0.0
    return small, large


def exp_diff_ratio(r1: float, r2: float, t: float) -> float:
    """Stable ``(exp(-r1*t) - exp(-r2*t)) / (r2 - r1)`` for ``t >= 0``, smooth at ``r1 == r2``."""
    r1 = _finite(r1, "r1")
    r2 = _finite(r2, "r2")
    t = _finite(t, "t", nonnegative=True)
    if t == 0.0:
        return 0.0
    r_min = min(r1, r2)
    u = abs(r2 - r1) * t
    if u < EPS_TAYLOR_EXP:
        factor = 1.0 - 0.5 * u + (u * u) / 6.0 - (u * u * u) / 24.0
    else:
        factor = -math.expm1(-u) / u
    return t * math.exp(-r_min * t) * factor


def log_ratio_over_diff(r1: float, r2: float) -> float:
    """Stable ``ln(r1 / r2) / (r1 - r2)`` for positive ``r1, r2``, smooth at ``r1 == r2`` (``1 / r1``)."""
    r1 = _finite(r1, "r1", positive=True)
    r2 = _finite(r2, "r2", positive=True)
    rel = (r1 - r2) / r2
    if abs(rel) < EPS_TAYLOR_EXP:
        # ln(1 + rel) / (r2 * rel) = (1 - rel/2 + rel^2/3 - rel^3/4) / r2
        return (1.0 - 0.5 * rel + (rel * rel) / 3.0 - (rel * rel * rel) / 4.0) / r2
    return math.log1p(rel) / (r1 - r2)


def clamp_unit(value: float, *, tol: float = EPS_UNIT_CLAMP) -> float:
    """Clamp ``value`` into ``[-1, 1]`` within float rounding tolerance ``tol``."""
    value = _finite(value, "value")
    if abs(value) > 1.0 + _tolerance(tol, "tol"):
        raise ValueError(f"value {value} outside [-1, 1]")
    return max(-1.0, min(1.0, value))


def quadratic_largest_nonneg_root(a: float, b: float, c: float) -> float:
    """Stable non-negative root of ``a*x^2 + b*x + c = 0`` for ``a > 0, c <= 0``."""
    a = _finite(a, "a", positive=True)
    b = _finite(b, "b")
    c = _finite(c, "c")
    if c > 0.0:
        raise ValueError("c must be <= 0")
    if c == 0.0:
        return max(0.0, -b / a)
    disc = math.sqrt(max(0.0, b * b - 4.0 * a * c))
    if b >= 0.0:
        return (-2.0 * c) / (b + disc)
    return (-b + disc) / (2.0 * a)


def damped_second_order_state(
    x0: float,
    v0: float,
    damping: float,
    omega0: float,
    t: float,
) -> tuple[float, float, str]:
    """Exact state ``(x, v, regime)`` for ``x'' + 2*damping*x' + omega0^2*x = 0`` at ``t >= 0``.

    Uses relative regime classification and ``exp_diff_ratio`` on the overdamped branch
    so neither large rates nor near-critical damping suffer overflow or cancellation.
    """
    x0 = _finite(x0, "x0")
    v0 = _finite(v0, "v0")
    gamma = _finite(damping, "damping", nonnegative=True)
    w0 = _finite(omega0, "omega0", positive=True)
    t = _finite(t, "t", nonnegative=True)

    g_sq = gamma * gamma
    w_sq = w0 * w0
    disc = g_sq - w_sq
    scale = max(g_sq, w_sq)

    if disc < -EPS_ODE_REGIME * scale:
        regime = "underdamped"
        wd = math.sqrt(-disc)
        exp_t = math.exp(-gamma * t)
        cos_t, _, integral = harmonic_basis(wd, t)
        x = exp_t * (x0 * cos_t + (v0 + gamma * x0) * integral)
        v = exp_t * (v0 * cos_t - (gamma * v0 + w_sq * x0) * integral)
    elif near_zero(disc, scale, rel_tol=EPS_ODE_REGIME):
        regime = "critically_damped"
        b_coef = v0 + gamma * x0
        exp_t = math.exp(-gamma * t)
        x = exp_t * (x0 + b_coef * t)
        v = exp_t * (v0 - gamma * (b_coef * t))
    else:
        regime = "overdamped"
        # Vieta preserves the slow pole even if sqrt(disc) rounds to gamma.
        r_slow, r_fast = quadratic_positive_roots(2.0 * gamma, w_sq)
        diff_exp = exp_diff_ratio(r_slow, r_fast, t)
        x = x0 * math.exp(-r_slow * t) + (v0 + r_slow * x0) * diff_exp
        v = v0 * math.exp(-r_fast * t) - (r_slow * v0 + w_sq * x0) * diff_exp
    return x, v, regime


def harmonic_basis(omega: float, t: float) -> tuple[float, float, float]:
    """Return cosine, sine and the definite integral of cosine from 0 to t."""
    omega = _finite(omega, "omega")
    t = _finite(t, "t", nonnegative=True)
    u = omega * t
    sine = math.sin(u)
    if abs(u) < EPS_TAYLOR_TRIG:
        integral = t * (1.0 - u * _integrated_sine_weight(u))
    else:
        integral = sine / omega
    return math.cos(u), sine, integral


def _integrated_sine_weight(u: float) -> float:
    """Second integral of sin(omega*t) divided by t², with u = omega*t."""
    if abs(u) < EPS_RAMP_SMALL:
        z = u * u
        return u * (1.0 / 6.0 - z * (1.0 / 120.0 - z / 5040.0))
    return (1.0 - math.sin(u) / u) / u


def symmetric_harmonic_state(
    x1: float, x2: float, v1: float, v2: float,
    omega_plus: float, omega_minus: float, t: float,
) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """Return positions, velocities and modal half-sum/half-difference velocities.

    Keep the modal velocities for quadratic forms: recovering a small mode
    by adding large opposing velocities would lose significant digits.

    Apply the sum-mode propagator to each input, then correct only their
    difference. Equal frequencies keep even very small independent signals.
    """
    x1, x2 = _finite(x1, "x1"), _finite(x2, "x2")
    v1, v2 = _finite(v1, "v1"), _finite(v2, "v2")
    a = _finite(omega_plus, "omega_plus", nonnegative=True)
    b = _finite(omega_minus, "omega_minus", nonnegative=True)
    ca, sa, ia = harmonic_basis(a, t)
    cb, sb, ib = harmonic_basis(b, t)
    u, v = a * t, b * t
    dc = cos_diff(v, u) if max(u, v) < 1.0 else cb - ca
    di = ib - ia
    if max(u, v) < EPS_RAMP_SMALL:
        di = t * (u * _integrated_sine_weight(u) - v * _integrated_sine_weight(v))
    dx, dv = 0.5 * (x1 - x2), 0.5 * (v1 - v2)
    shift_x = dx * dc + dv * di
    shift_v = dx * (a * sa - b * sb) + dv * dc
    positions = (x1 * ca + v1 * ia + shift_x, x2 * ca + v2 * ia - shift_x)
    velocities = (v1 * ca - x1 * a * sa + shift_v, v2 * ca - x2 * a * sa - shift_v)
    plus = 0.5 * ((v1 + v2) * ca - (x1 + x2) * a * sa)
    minus = dv * cb - dx * b * sb
    return positions, velocities, (plus, minus)


def integrate_clockwise_rotation_2d(
    vx0: float,
    vy0: float,
    omega: float,
    t: float,
    *,
    ax: float = 0.0,
    ay: float = 0.0,
) -> tuple[float, float, float, float]:
    """Return (x, y, vx, vy) for v' = omega * (vy, -vx) + (ax, ay) over [0, t].

    Uses ``versine`` and small-angle Taylor series for ``sin(u)/u`` and ``(1 - cos(u))/u``
    so neither ``omega == 0`` nor ``omega * t -> 0`` suffers cancellation or division by zero.
    """
    vx0 = _finite(vx0, "vx0")
    vy0 = _finite(vy0, "vy0")
    ax, ay = _finite(ax, "ax"), _finite(ay, "ay")
    cos_u, sin_u, integral_cos = harmonic_basis(omega, t)
    vx = vx0 * cos_u + vy0 * sin_u
    vy = -vx0 * sin_u + vy0 * cos_u
    u = omega * t
    if abs(u) < EPS_TAYLOR_TRIG:
        u2 = u * u
        weight = 0.5 - u2 / 24.0 + u2 * u2 / 720.0
        integral_sin = t * u * weight
        cos2 = t * t * weight
    else:
        integral_sin = versine(u) / omega
        cos2 = integral_sin / omega
    x = vx0 * integral_cos + vy0 * integral_sin
    y = -vx0 * integral_sin + vy0 * integral_cos
    if ax or ay:
        # Integrate the rotation a second time, without subtracting a large drift.
        sin2 = t * (t * _integrated_sine_weight(u))
        x += ax * cos2 + ay * sin2
        y += ay * cos2 - ax * sin2
        vx += ax * integral_cos + ay * integral_sin
        vy += ay * integral_cos - ax * integral_sin
    return x, y, vx, vy


def exp1_ramp(x: float) -> float:
    """Stable ``x - (1 - exp(-x))`` for ``x >= 0``, avoiding cancellation for small ``x``."""
    return integrated_relaxation_weights(x)[1]


def to_polar(x: float, y: float) -> tuple[float, float]:
    """Convert Cartesian ``(x, y)`` to polar ``(r, theta)`` via ``hypot`` and ``atan2``."""
    x = _finite(x, "x")
    y = _finite(y, "y")
    return math.hypot(x, y), math.atan2(y, x)


def from_polar(r: float, theta: float) -> tuple[float, float]:
    """Convert polar ``(r, theta)`` to Cartesian ``(x, y)``."""
    r = _finite(r, "r")
    theta = _finite(theta, "theta")
    return r * math.cos(theta), r * math.sin(theta)


def spherical_normal_rate(latitude_deg: float, omega: float, *, include_poles: bool = False) -> float:
    """Normal angular speed ``omega * sin(latitude)`` on a rotating sphere (non-zero latitude)."""
    lat = _finite(latitude_deg, "latitude_deg")
    omega = _finite(omega, "omega", positive=True)
    if include_poles:
        if abs(lat) > 90.0 or lat == 0.0:
            raise ValueError("latitude_deg must be non-zero in [-90, 90]")
    elif lat <= -90.0 or lat >= 90.0 or lat == 0.0:
        raise ValueError("latitude_deg must be in (-90, 90) and non-zero")
    return omega * math.sin(math.radians(lat))


def harmonic_state(x0: float, v0: float, omega: float, t: float) -> tuple[float, float]:
    """Exact state ``(x, v)`` of undamped harmonic oscillator ``x'' + omega^2 * x = 0`` at ``t >= 0``."""
    x0 = _finite(x0, "x0")
    v0 = _finite(v0, "v0")
    omega = _finite(omega, "omega", nonnegative=True)
    c, s, disp_v = harmonic_basis(omega, t)
    x = x0 * c + v0 * disp_v
    v = -x0 * omega * s + v0 * c
    return x, v


def log1p_ramp(u: float) -> float:
    """Stable ``u - ln(1 + u)`` for ``u > -1``, avoiding cancellation for small ``|u|``."""
    u = _finite(u, "u")
    if u <= -1.0:
        raise ValueError("u must be > -1")
    if abs(u) < EPS_RAMP_SMALL:
        # Keep the relative truncation error below one ulp at |u| = 0.01.
        tail = 1.0 / 6.0 - u * (1.0 / 7.0 - u * (1.0 / 8.0 - u / 9.0))
        return u * u * (0.5 - u * (1.0 / 3.0 - u * (0.25 - u * (0.2 - u * tail))))
    return u - math.log1p(u)


def relaxation_weights(u: float) -> tuple[float, float]:
    """Initial and equilibrium weights after u >= 0 time constants.

    Compute both directly so neither the early rise nor the late tail is lost.
    """
    u = _finite(u, "u", nonnegative=True)
    return math.exp(-u), -math.expm1(-u)


def integrated_relaxation_weights(x: float) -> tuple[float, float]:
    """Integrals of the two weights from 0 to x, in normalized coordinates."""
    x = _finite(x, "x", nonnegative=True)
    rise = -math.expm1(-x)
    if x < EPS_RAMP_SMALL:
        return rise, x * x * (0.5 + x * (-1.0 / 6.0 + x * (1.0 / 24.0 + x * (-1.0 / 120.0 + x / 720.0))))
    return rise, x - rise


def integrated_relaxation_square(y0: float, y_eq: float, u: float) -> float:
    """Integrate the squared first-order response over normalized [0, u].

    Completing the square leaves two nonnegative terms. With h = tanh(u/2),
    the second weight u - 2h starts at u**3/12 and needs a local expansion.
    """
    y0 = _finite(y0, "y0")
    y_eq = _finite(y_eq, "y_eq")
    u = _finite(u, "u", nonnegative=True)
    weight = -0.5 * math.expm1(-2.0 * u)
    if y_eq == 0.0:
        return weight * y0 * y0
    h = math.tanh(0.5 * u)
    if u < EPS_RAMP_SMALL:
        z = u * u
        remainder = u * z * (1.0 / 12.0 + z * (-1.0 / 120.0 + z * 17.0 / 20160.0))
    else:
        remainder = u - 2.0 * h
    shifted = y0 + h * y_eq
    return weight * shifted * shifted + remainder * y_eq * y_eq


def first_order_relaxation(y0: float, y_eq: float, rate: float, t: float) -> float:
    """Exact first-order relaxation ``y_eq + (y0 - y_eq) * exp(-rate * t)``."""
    y0 = _finite(y0, "y0")
    y_eq = _finite(y_eq, "y_eq")
    rate = _finite(rate, "rate", nonnegative=True)
    t = _finite(t, "t", nonnegative=True)
    u = rate * t
    if math.isinf(u) or y0 == y_eq:
        return y_eq
    return math.sumprod((y0, y_eq), relaxation_weights(u))


def expm1_over(u: float) -> float:
    """Smooth ``(exp(u) - 1) / u`` avoiding 0/0 cancellation near ``u == 0``."""
    u = _finite(u, "u")
    if abs(u) < EPS_TAYLOR_EXP:
        return 1.0 + u * (0.5 + u * (1.0 / 6.0 + u / 24.0))
    return math.expm1(u) / u


def logistic_curve(y0: float, capacity: float, rate: float, t: float) -> tuple[float, float]:
    """Exact logistic state ``(y_t, t_inflection)`` for positive ``y0``, ``capacity``, ``rate``."""
    y0 = _finite(y0, "y0", positive=True)
    capacity = _finite(capacity, "capacity", positive=True)
    rate = _finite(rate, "rate", positive=True)
    t = _finite(t, "t", nonnegative=True)
    ratio = (capacity - y0) / y0
    y_t = capacity / (1.0 + ratio * math.exp(-rate * t))
    t_inflection = math.log(ratio) / rate if ratio > 1.0 else 0.0
    return y_t, t_inflection


def hill_saturation(x: float, k_half: float, n: float = 1.0) -> float:
    """Overflow-safe Hill saturation ``x^n / (k_half^n + x^n)`` for ``x >= 0``."""
    x = _finite(x, "x", nonnegative=True)
    k_half = _finite(k_half, "k_half", positive=True)
    n = _finite(n, "n", positive=True)
    if x == 0.0:
        return 0.0
    if n == 1.0:
        if x <= k_half:
            r = x / k_half
            return r / (1.0 + r)
        return 1.0 / (1.0 + k_half / x)
    if x <= k_half:
        r_n = (x / k_half) ** n
        return r_n / (1.0 + r_n)
    return 1.0 / (1.0 + (k_half / x) ** n)


def bisect_root(
    fn: Callable[[float], float],
    lo: float,
    hi: float,
    *,
    increasing: bool = True,
    max_iter: int = 80,
    xtol: float = 0.0,
) -> float:
    """Monotone bisection root finder on ``[lo, hi]``."""
    lo = _finite(lo, "lo")
    hi = _finite(hi, "hi")
    if lo > hi:
        raise ValueError("lo must be <= hi")
    xtol = _finite(xtol, "xtol", nonnegative=True)
    for _ in range(max_iter):
        if xtol > 0.0 and (hi - lo) <= xtol:
            break
        mid = 0.5 * (lo + hi)
        val = fn(mid)
        if (val < 0.0) if increasing else (val > 0.0):
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)







