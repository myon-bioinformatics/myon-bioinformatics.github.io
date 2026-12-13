"""🧪 fluids — 作動流体（水・エタノール・メタノール）の物性と、水槽・管・樋の流れの閉じた式。

ここは閉じた式（float）だけ。整数シミュレーションは fluidlib/moniac_engine.py が受け持ち、両者のずれ（δ）をそのまま出す。

- Torricelli（小孔・非粘性）: dh/dt = -(Cd·a/A)·√(2gh)。ρ・μ が消えるので流体によらない。
- Hagen–Poiseuille（細管・層流）: Q = π r⁴ ρ g h / (8 μ L) = (π r⁴ g / (8 ν L))·h。
  h は時定数 τ = 8 ν L A / (π r⁴ g) で指数的に減る。速さは動粘度 ν = μ/ρ だけで決まる。
- 層流の前提は Re = v·D/ν < 2300 で確かめる。入口・出口損失は入れない。
- 🧊 温度: ``get_fluid(key, temp_c)`` で μ・ρ を温度表から引く（TEMP_TABLES）。温度での変わり方（形）を表から取り、
  基準温度（20 °C）では FLUIDS の値にそろえる（比を掛ける）ので、温度を指定しない計算は今までと 1 ビットも変わらない。
- 樋（開水路）: Manning（乱流、粘度によらない）と層流の薄い流れ（ν に効く）。断面は長方形と半円（竹）。
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace


G = 9.80665  # 標準重力加速度 [m/s²]
RE_LAMINAR = 2300.0


def bisection(below, lo: float, hi: float, steps: int = 200) -> float:
    """単調な条件の境目を二分法で探す。``below(x)`` が真なら境目は x より上（lo を x へ）。``steps`` 回後の中点。"""
    for _ in range(steps):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if below(mid) else (lo, mid)
    return 0.5 * (lo + hi)


@dataclass(frozen=True)
class Fluid:
    key: str
    name: str
    icon: str
    rho: float  # 密度 [kg/m³]
    mu: float  # 粘度 [Pa·s]
    mu_range: tuple[float, float]  # 文献間の幅 [Pa·s]
    temp_c: float
    sources: tuple[str, ...]
    placeholder: bool = False  # 仮置き（名前と色だけ。物性はまだ決めていない）

    @property
    def nu(self) -> float:
        """動粘度 [m²/s]。"""
        return self.mu / self.rho

    def to_dict(self) -> dict:
        d = asdict(self)
        d["nu"] = self.nu
        d["mu_range"] = list(self.mu_range)
        d["sources"] = list(self.sources)
        return d


FLUIDS: dict[str, Fluid] = {
    "water": Fluid(
        "water", "Water", "💧", 998.21, 1.0016e-3, (1.0016e-3, 1.002e-3), 20.0,
        ("Wikipedia: List of viscosities (1.0016 mPa·s, 20 °C)",
         "chem-casts water table (998.2 kg/m³, 1.002 mPa·s)"),
    ),
    "ethanol": Fluid(
        "ethanol", "Ethanol", "🍶", 789.45, 1.20e-3, (1.144e-3, 1.20e-3), 20.0,
        ("Wikipedia: Ethanol data page (Lange 0.78945 g/cm³ at 20 °C)",
         "Wikipedia infobox 1.2 mPa·s at 20 °C; CRC 44th ed table 1.144 mPa·s"),
    ),
    "methanol": Fluid(
        "methanol", "Methanol", "🧴", 791.1, 0.587e-3, (0.587e-3, 0.59e-3), 20.0,
        ("Flottweg viscosity table (0.587 mPa·s, 0.742 mm²/s at 20 °C; ρ = μ/ν)",),
    ),
}


# 🏷️ 仮置きの流体: 名前と色と粘度の倍率だけ先に置く（密度は水と同じ）。実験の流体一覧（REAL_FLUIDS）には入れない
#    Namekian Water はさらさら（水の 0.8 倍）、Poison Water はどろっと（水の 5 倍）。どちらも架空の値
_W = FLUIDS["water"]
PLACEHOLDER_MU_SCALE = {"namekian-water": 0.8, "poison-water": 5.0}
for _key, _name, _icon, _note in (("namekian-water", "Namekian Water", "🟢", "さらさら"),
                                  ("poison-water", "Poison Water", "☠️", "どろっと")):
    _k = PLACEHOLDER_MU_SCALE[_key]
    FLUIDS[_key] = replace(
        _W, key=_key, name=_name, icon=_icon, mu=_W.mu * _k,
        mu_range=(_W.mu_range[0] * _k, _W.mu_range[1] * _k),
        sources=(f"仮置き: 密度は水と同じ、粘度は水の {_k:g} 倍（{_note}。架空の値で、中身は後で決める）",),
        placeholder=True,
    )
REAL_FLUIDS = tuple(k for k, f in FLUIDS.items() if not f.placeholder)


# 🧊 温度表 (°C, μ [mPa·s], ρ [kg/m³])。μ は対数で、ρ はそのまま線形に補間する。表の外は扱わない
TEMP_TABLES: dict[str, dict] = {
    "water": {
        "points": [(0.0, 1.792, 999.8), (2.0, 1.6735, 999.9), (5.0, 1.5182, 1000.0), (10.0, 1.3059, 999.7),
                   (15.0, 1.1375, 999.1), (20.0, 1.0016, 998.2), (25.0, 0.8900, 997.0), (30.0, 0.7972, 995.6),
                   (35.0, 0.7191, 994.0), (40.0, 0.6527, 992.2)],
        "sources": ("Anton Paar Wiki: Viscosity of Water（IAPWS 2008、2–40 °C、ρ は 4 桁）",
                    "chem-casts water table（0 °C: 1.792 mPa·s, 999.8 kg/m³）"),
        # 別の出典（chem-casts）での値。二つの出典の幅を検証で見る
        "cross": {10.0: 1.308, 30.0: 0.797},
    },
    "ethanol": {
        "points": [(t, mu, (0.8063372 - 8.461834e-4 * t) * 1000.0) for t, mu in (
            (0.0, 1.720), (5.0, 1.546), (10.0, 1.394), (15.0, 1.261), (20.0, 1.144), (25.0, 1.040),
            (30.0, 0.949), (40.0, 0.794))],
        "sources": ("chemeurope Ethanol data page: μ（CHERIC Pure Component Properties）",
                    "Wikipedia Ethanol data page: ρ = −8.461834e-4·T + 0.8063372 g/cm³（Lange の表からの直線、R² 0.99999）"),
        # Kaye & Laby（Anton Paar Wiki）は 0 °C 1.873・30 °C 0.983 mPa·s。出典間で 3〜9 % ずれる
        "cross": {0.0: 1.873, 30.0: 0.983},
    },
    "methanol": {
        "points": [(0.0, 0.797, 810.0), (20.0, 0.594, 792.0), (25.0, 0.543, 787.0)],
        "sources": ("Anton Paar Wiki: Viscosity of Methanol（Kaye & Laby ほか、0–25 °C）",),
        "cross": {},
    },
}


def _table_for(fl: Fluid) -> dict:
    return TEMP_TABLES["water" if fl.placeholder else fl.key]


def table_value(key: str, temp_c: float) -> tuple[float, float]:
    """温度表そのものの (μ [mPa·s], ρ [kg/m³])。μ は ln μ を、ρ は ρ を、隣り合う点の間で直線にする。"""
    pts = _table_for(get_fluid(key))["points"]
    lo, hi = pts[0][0], pts[-1][0]
    if not lo <= temp_c <= hi:
        raise ValueError(f"{key}: {temp_c} °C is outside the table ({lo}–{hi} °C)")
    for (t0, m0, r0), (t1, m1, r1) in zip(pts, pts[1:]):
        if t0 <= temp_c <= t1:
            w = (temp_c - t0) / (t1 - t0)
            return math.exp(math.log(m0) + w * (math.log(m1) - math.log(m0))), r0 + w * (r1 - r0)
    return pts[-1][1], pts[-1][2]


def temperature_range(key: str) -> tuple[float, float]:
    pts = _table_for(get_fluid(key))["points"]
    return pts[0][0], pts[-1][0]


def get_fluid(key: str, temp_c: float | None = None, mu: float | None = None,
              mu_scale: float | None = None) -> Fluid:
    """流体を引く。

    - temp_c: 温度表の比で μ・ρ を動かす（基準温度なら元のまま）
    - mu: 粘度 [Pa·s] を直接決める（温度で動くのは密度だけになる）
    - mu_scale: 粘度を何倍にするか（温度を当てた後に掛ける）
    mu と mu_scale はどちらか一方だけ。どちらも省けば今までと 1 ビットも変わらない。
    """
    try:
        base = FLUIDS[key.lower()]
    except KeyError:
        raise KeyError(f"unknown fluid {key!r}; choose from {sorted(FLUIDS)}") from None
    if mu is not None and mu_scale is not None:
        raise ValueError("give mu or mu_scale, not both")
    fl = base
    if temp_c is not None and temp_c != base.temp_c:
        mu_t, rho_t = table_value(base.key, temp_c)
        mu_0, rho_0 = table_value(base.key, base.temp_c)
        k_mu, k_rho = mu_t / mu_0, rho_t / rho_0
        fl = replace(base, rho=base.rho * k_rho, mu=base.mu * k_mu,
                     mu_range=(base.mu_range[0] * k_mu, base.mu_range[1] * k_mu), temp_c=float(temp_c),
                     sources=base.sources + _table_for(base)["sources"])
    if mu is not None or mu_scale is not None:
        k = (mu / fl.mu) if mu is not None else mu_scale
        if not (isinstance(k, (int, float)) and math.isfinite(k) and k > 0):
            raise ValueError("mu and mu_scale must be positive and finite")
        note = f"μ を {fl.mu * k * 1e3:.6g} mPa·s に直接指定" if mu is not None else f"μ を {k:g} 倍に指定"
        fl = replace(fl, mu=fl.mu * k, mu_range=(fl.mu_range[0] * k, fl.mu_range[1] * k), sources=fl.sources + (note,))
    return fl


def fluid_table() -> list[dict]:
    return [f.to_dict() for f in FLUIDS.values()]


# --- 閉じた式 -------------------------------------------------------------

def poiseuille_tau(nu: float, tank_area: float, pipe_radius: float, pipe_length: float, g: float = G) -> float:
    """細管で排水する水槽の時定数 τ [s]。"""
    return 8.0 * nu * pipe_length * tank_area / (math.pi * pipe_radius ** 4 * g)


def poiseuille_head(h0: float, t: float, tau: float) -> float:
    return h0 * math.exp(-t / tau)


def pipe_mean_velocity(nu: float, head: float, pipe_radius: float, pipe_length: float, g: float = G) -> float:
    """細管の平均流速 v = r² g h / (8 ν L) [m/s]。"""
    return pipe_radius ** 2 * g * head / (8.0 * nu * pipe_length)


def reynolds(nu: float, velocity: float, diameter: float) -> float:
    return velocity * diameter / nu


def transport_delay(nu: float, head: float, pipe_radius: float, pipe_length: float, g: float = G) -> float:
    """水が細管を通り抜けるまでの遅れ L / v [s]（栓流近似）。"""
    return pipe_length / pipe_mean_velocity(nu, head, pipe_radius, pipe_length, g)


def torricelli_empty_time(h0: float, tank_area: float, orifice_area: float, cd: float, g: float = G) -> float:
    return tank_area / (cd * orifice_area) * math.sqrt(2.0 * h0 / g)


def torricelli_head(h0: float, t: float, tank_area: float, orifice_area: float, cd: float, g: float = G) -> float:
    s = math.sqrt(h0) - cd * orifice_area / tank_area * math.sqrt(g / 2.0) * t
    return s * s if s > 0 else 0.0


# --- 開水路（樋・竹の半円） ---------------------------------------------------

class Section:
    """樋の断面。rect（幅 size の長方形）と semicircle（半径 size の半円＝割った竹）。"""

    def __init__(self, shape: str, size: float):
        if shape not in ("rect", "semicircle"):
            raise ValueError("section shape must be 'rect' or 'semicircle'")
        if size <= 0:
            raise ValueError("section size must be positive")
        self.shape, self.size = shape, size

    def to_dict(self) -> dict:
        return {"shape": self.shape, "size": self.size}

    def area(self, h: float) -> float:
        if h <= 0:
            return 0.0
        if self.shape == "rect":
            return self.size * h
        r = self.size
        h = min(h, r)
        th = 2.0 * math.acos(1.0 - h / r)
        return r * r * (th - math.sin(th)) / 2.0

    def perimeter(self, h: float) -> float:
        if h <= 0:
            return 0.0
        if self.shape == "rect":
            return self.size + 2.0 * h
        r = self.size
        return r * 2.0 * math.acos(1.0 - min(h, r) / r)

    def top_width(self, h: float) -> float:
        """水面の幅。半円は 2√(h(2r − h))。"""
        if h <= 0:
            return 0.0
        if self.shape == "rect":
            return self.size
        r = self.size
        h = min(h, r)
        return 2.0 * math.sqrt(h * (2.0 * r - h))

    def max_area(self, max_depth: float | None = None) -> float:
        if self.shape == "semicircle":
            return math.pi * self.size ** 2 / 2.0
        if max_depth is None:
            raise ValueError("rect section needs max_depth")
        return self.size * max_depth

    def depth(self, area: float) -> float:
        """面積 → 水深。長方形は割り算、半円は二分法。"""
        if area <= 0:
            return 0.0
        if self.shape == "rect":
            return area / self.size
        if area >= self.area(self.size):
            return self.size
        r, acos, sin = self.size, math.acos, math.sin
        # ⚡ area(h) をその場で（0 < h < r なので area と同じ式・同じ順の演算 → 結果はビット単位で同じ）。1 回 60 段 × 毎ステップ呼ばれる
        return bisection(lambda h: r * r * ((th := 2.0 * acos(1.0 - h / r)) - sin(th)) / 2.0 < area, 0.0, r, 60)


def hydraulic_radius(section: Section, h: float) -> float:
    p = section.perimeter(h)
    return section.area(h) / p if p > 0 else 0.0


def channel_flow(section: Section, h: float, slope: float, law: str, *, nu: float, n_manning: float = 0.010,
                 beta: float | None = None, g: float = G) -> float:
    """樋の流量 Q [m³/s]。

    - manning（乱流・粗さ支配）: Q = A·R^(2/3)·√S / n。粘度によらない
    - laminar（層流の薄い流れ）: v = g·S·R² / (β·ν)。β は長方形の広い流れで 3、半円（半分満ちた管）で 2
    """
    a = section.area(h)
    if a <= 0:
        return 0.0
    r = hydraulic_radius(section, h)
    if law == "manning":
        return a * r ** (2.0 / 3.0) * math.sqrt(slope) / n_manning
    if law == "laminar":
        if beta is None:
            beta = 3.0 if section.shape == "rect" else 2.0
        return a * g * slope * r * r / (beta * nu)
    raise ValueError("channel law must be 'manning' or 'laminar'")


def normal_depth(section: Section, q: float, slope: float, law: str, *, nu: float, h_max: float,
                 n_manning: float = 0.010, beta: float | None = None, g: float = G) -> float:
    """一様な流れの水深（等流水深）を二分法で求める。"""
    return bisection(lambda h: channel_flow(section, h, slope, law, nu=nu, n_manning=n_manning, beta=beta, g=g) < q,
                     0.0, h_max)


def channel_reynolds(section: Section, h: float, q: float, nu: float) -> float:
    """開水路のレイノルズ数 Re = v·R/ν（目安: < 500 層流、> 2000 乱流）。"""
    a = section.area(h)
    return 0.0 if a <= 0 else (q / a) * hydraulic_radius(section, h) / nu


# --- 樋の継ぎ目・曲がり（流しそうめん） ------------------------------------------

def fall_time(drop: float, g: float = G) -> float:
    """段差 drop [m] を自由落下する時間 √(2·drop/g)。"""
    return math.sqrt(2.0 * drop / g) if drop > 0 else 0.0


def lip_flow(section: Section, h: float, lip: float, cd: float = 0.62, g: float = G,
             width: float | None = None) -> float:
    """継ぎ目の段（次の竹の縁が lip だけ高い）を越える流量。幅 = 縁の高さでの水面幅の長方形堰。
    width を渡すとその幅で計算する（縁に麺が積もって堰の頂が上がっても、幅は元の縁のまま、とみなすとき）。"""
    over = h - lip
    if over <= 0:
        return 0.0
    w = section.top_width(lip) if width is None else width
    return cd * (2.0 / 3.0) * w * math.sqrt(2.0 * g) * over ** 1.5


def lip_head(section: Section, q: float, lip: float, cd: float = 0.62, g: float = G,
             width: float | None = None) -> float:
    """lip_flow の逆: 流量 q が段を越えるときの水深（縁 + 越流水深）。"""
    w = section.top_width(lip) if width is None else width
    k = cd * (2.0 / 3.0) * w * math.sqrt(2.0 * g)
    return lip + (q / k) ** (2.0 / 3.0)


def superelevation(velocity: float, top_width: float, radius: float, g: float = G) -> float:
    """曲がりで外側の水面が内側より高くなる量 Δh = v²·B / (g·R)。"""
    return velocity * velocity * top_width / (g * radius)


ORIFICE_DELTA = 0.2  # 小孔の層流係数 δ（低い Re で Cd ≈ δ·√Re。Merritt 1967 の鋭いふちの小孔の目安）


def orifice_cd(re: float, cd_inf: float = 0.61, delta: float = ORIFICE_DELTA) -> float:
    """Re で変わる小孔の流量係数。低い Re では δ·√Re、高い Re では Cd∞ に近づく。
    二つを cd_inf·tanh(δ·√Re / cd_inf) でつなぐ（つなぎ方はこちらの選んだ近似。実測にある山は再現しない）。"""
    if re <= 0:
        return 0.0
    return cd_inf * math.tanh(delta * math.sqrt(re) / cd_inf)


def viscous_orifice(h: float, diameter: float, nu: float, cd_inf: float = 0.61, delta: float = ORIFICE_DELTA,
                    g: float = G) -> tuple[float, float]:
    """水深 h での (Cd, Re)。Re = v·d/ν、v = Cd·√(2gh) なので Cd = orifice_cd(Re) を二分法で解く。"""
    if h <= 0:
        return 0.0, 0.0
    k = math.sqrt(2.0 * g * h) * diameter / nu
    cd = bisection(lambda c: orifice_cd(c * k, cd_inf, delta) > c, 0.0, cd_inf, 60)
    return cd, cd * k


def side_spill(cell_length: float, h_outer: float, rim: float, cd: float = 0.62, g: float = G) -> float:
    """外側の水面が縁 rim を越えた分が、セルの長さ全体から横へあふれる流量（横越流堰）。"""
    over = h_outer - rim
    if over <= 0:
        return 0.0
    return cd * (2.0 / 3.0) * cell_length * math.sqrt(2.0 * g) * over ** 1.5


# --- 斜面に降る雨（運動波）の閉じた式 ---------------------------------------------

def plan_width(section: Section) -> float:
    """雨を受ける平面の幅。長方形は幅そのもの、半円は口の幅 2r（縁まで満ちた竹が受ける幅）。"""
    return section.size if section.shape == "rect" else 2.0 * section.size


def wave_celerity(section: Section, h: float, slope: float, law: str, *, nu: float, n_manning: float = 0.010,
                  beta: float | None = None, g: float = G, rel: float = 1e-4) -> float:
    """運動波の速さ c = dQ/dA = (dQ/dh) / B(h)。dQ/dh は中心差分（刻み h·rel）。"""
    if h <= 0:
        return 0.0
    dh = h * rel
    qp = channel_flow(section, h + dh, slope, law, nu=nu, n_manning=n_manning, beta=beta, g=g)
    qm = channel_flow(section, h - dh, slope, law, nu=nu, n_manning=n_manning, beta=beta, g=g)
    return (qp - qm) / (2.0 * dh) / section.top_width(h)


def overland_equilibrium(section: Section, intensity: float, length: float, slope: float, law: str, *, nu: float,
                         h_max: float, n_manning: float = 0.010, beta: float | None = None, g: float = G) -> dict:
    """一様な雨 i が長さ L の斜面に降るときの定常（運動波、Henderson & Wooding 1964）。

    特性線に沿って dh/dt = i、dx/dt = c(h) なので、上流端（x = 0、h = 0）から出た特性線は
    x(t) = Q(i·t) / (i·B) を進む。これが L に届く時刻が平衡到達時間 t_e で、そのとき出口の水深は
    h_e（Q(h_e) = i·B·L）。よって t_e = h_e / i。流量の形 Q(h) は何でもよい（べき乗則に限らない）。
    戻り値: Q_e（定常流出）、h_e、t_e、B（雨を受ける幅）。
    """
    b = plan_width(section)
    q_e = intensity * b * length
    h_e = normal_depth(section, q_e, slope, law, nu=nu, h_max=h_max, n_manning=n_manning, beta=beta, g=g)
    return {"Q_e": q_e, "h_e": h_e, "t_e": h_e / intensity, "B": b}


def overland_rise(section: Section, intensity: float, t: float, slope: float, law: str, *, nu: float,
                  n_manning: float = 0.010, beta: float | None = None, g: float = G) -> float:
    """立ち上がり（t < t_e）: 出口の水深は h = i·t、流量は Q(i·t)。べき乗則なら α(i·t)^m。"""
    return channel_flow(section, intensity * t, slope, law, nu=nu, n_manning=n_manning, beta=beta, g=g)


def overland_recession(section: Section, intensity: float, length: float, slope: float, law: str, t_after: float, *,
                       nu: float, h_max: float, n_manning: float = 0.010, beta: float | None = None,
                       g: float = G) -> float:
    """雨がやんでから t_after 後の出口の流量（定常から始まる減衰、Kibler & Woolhiser 1970 の式 19–21）。

    雨がやむと特性線に沿って h は変わらず x = x0 + c(h)·t_after。出口に届く特性線は、定常の分布
    Q(h) = i·B·x0 から出たものなので、Q(h)/(i·B) + c(h)·t_after = L を h について二分法で解く
    （左辺は h について単調増加）。
    """
    b = plan_width(section)
    eq = overland_equilibrium(section, intensity, length, slope, law, nu=nu, h_max=h_max, n_manning=n_manning,
                              beta=beta, g=g)
    kw = {"nu": nu, "n_manning": n_manning, "beta": beta, "g": g}

    def reach(h: float) -> float:
        return channel_flow(section, h, slope, law, **kw) / (intensity * b) + wave_celerity(
            section, h, slope, law, **kw) * t_after

    return channel_flow(section, bisection(lambda h: reach(h) < length, 0.0, eq["h_e"]), slope, law, **kw)


def overland_power_law(slope: float, law: str, *, nu: float, n_manning: float = 0.010, beta: float = 3.0,
                       g: float = G) -> tuple[float, float]:
    """広い平面（R ≈ h）のべき乗則 q = α·h^m（単位幅あたり）。Manning: α = √S/n、m = 5/3。層流: α = g·S/(β·ν)、m = 3。"""
    if law == "manning":
        return math.sqrt(slope) / n_manning, 5.0 / 3.0
    if law == "laminar":
        return g * slope / (beta * nu), 3.0
    raise ValueError("law must be 'manning' or 'laminar'")


def overland_t_e_power_law(intensity: float, length: float, alpha: float, m: float) -> float:
    """広い平面の平衡到達時間 t_e = (L / (α·i^(m−1)))^(1/m)（Woolhiser & Liggett 1967 の形）。"""
    return (length / (alpha * intensity ** (m - 1.0))) ** (1.0 / m)


# --- 溜まる → 閾値 → 一気に（鹿威し・ピタゴラスの杯・マリオットびん） --------------------

def tip_period(v_tip: float, q_in: float, t_dump: float = 0.0) -> float:
    """🎍 鹿威しの周期 T = V_tip / q + t_dump（傾いている間も注ぎ込みは続き、そのまま流れ出る前提）。"""
    if v_tip <= 0 or q_in <= 0:
        raise ValueError("v_tip and q_in must be positive")
    return v_tip / q_in + t_dump


def siphon_flow(cd: float, tube_area: float, head: float, g: float = G) -> float:
    """🍷 サイフォンの流量 Q = Cd·a·√(2g·H)。H は水面と出口の高さの差（Cd は管の損失をまとめた係数）。"""
    return cd * tube_area * math.sqrt(2.0 * g * head) if head > 0 else 0.0


def siphon_drain_time(tank_area: float, cd: float, tube_area: float, h_from: float, h_to: float, h_drop: float,
                      g: float = G) -> float:
    """🍷 注ぎ込みなしで、筒の水面が h_from から h_to まで下がる時間（出口は底より h_drop 下）。
    A·dh/dt = −Cd·a·√(2g(h + h_drop)) を解いて t = 2A/(Cd·a·√(2g))·(√(h_from + h_drop) − √(h_to + h_drop))。"""
    if h_from < h_to:
        raise ValueError("h_from must be >= h_to")
    return 2.0 * tank_area / (cd * tube_area * math.sqrt(2.0 * g)) * (
        math.sqrt(h_from + h_drop) - math.sqrt(h_to + h_drop))


def siphon_drain_time_with_inflow(tank_area: float, cd: float, tube_area: float, h_from: float, h_to: float,
                                  h_drop: float, q_in: float, g: float = G, steps: int = 20000) -> float:
    """🍷 注ぎ込み q_in がある間の排水時間。閉じた式にならないので RK4（steps 分割）で解く（物差し用の参照値）。
    q_in が出口での流量以上なら下がりきらないので ValueError。"""
    if siphon_flow(cd, tube_area, h_to + h_drop, g) <= q_in:
        raise ValueError("inflow exceeds the siphon at the intake; the cup never empties")

    def f(h: float) -> float:
        return (q_in - siphon_flow(cd, tube_area, h + h_drop, g)) / tank_area

    h, t = h_from, 0.0
    dt = siphon_drain_time(tank_area, cd, tube_area, h_from, h_to, h_drop, g) / steps
    for _ in range(10 * steps):
        k1 = f(h)
        k2 = f(h + 0.5 * dt * k1)
        k3 = f(h + 0.5 * dt * k2)
        k4 = f(h + dt * k3)
        h_next = h + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6.0
        if h_next <= h_to:  # 最後は線形に補間
            return t + dt * (h - h_to) / (h - h_next)
        h, t = h_next, t + dt
    raise RuntimeError("siphon reference did not converge")  # pragma: no cover


def mariotte_flow(cd: float, orifice_area: float, h_air: float, g: float = G) -> float:
    """🫗 マリオットびんの一定流量 Q = Cd·a·√(2g·h_air)。h_air は空気管の下端と出口の高さの差。"""
    return cd * orifice_area * math.sqrt(2.0 * g * h_air) if h_air > 0 else 0.0


def mariotte_constant_time(h0: float, h_air: float, tank_area: float, cd: float, orifice_area: float,
                           g: float = G) -> float:
    """🫗 水面が空気管の下端まで下がる（流量が一定のまま）時間 (h0 − h_air)·A / Q。"""
    if h0 <= h_air:
        return 0.0
    return (h0 - h_air) * tank_area / mariotte_flow(cd, orifice_area, h_air, g)


# --- 🍷 エタノール・水の混合物（蒸留と熟成） -----------------------------------------

M_ETHANOL, M_WATER = 46.068e-3, 18.015e-3  # モル質量 [kg/mol]
LATENT_ETHANOL, LATENT_WATER = 38.56e3, 40.66e3  # 沸点での蒸発熱 [J/mol]
RHO_WATER_20 = 998.203  # 20 °C の水 [kg/m³]（密度表は 20 °C の水に対する比）

# 101.3 kPa のエタノール（x: 液、y: 蒸気のモル分率）と沸点 [°C]。Perry's Chemical Engineers' Handbook Table 13-1
ETHANOL_WATER_VLE = (
    (0.0000, 0.0000, 100.0), (0.0190, 0.1700, 95.5), (0.0721, 0.3891, 89.0), (0.0966, 0.4375, 86.7),
    (0.1238, 0.4704, 85.3), (0.1661, 0.5089, 84.1), (0.2337, 0.5445, 82.7), (0.2608, 0.5580, 82.3),
    (0.3273, 0.5826, 81.5), (0.3965, 0.6122, 80.7), (0.5079, 0.6564, 79.8), (0.5198, 0.6599, 79.7),
    (0.5732, 0.6841, 79.3), (0.6763, 0.7385, 78.74), (0.7472, 0.7815, 78.41), (0.8943, 0.8943, 78.15),
    (1.0000, 1.0000, 78.3),
)
AZEOTROPE_X = 0.8943  # 共沸点（y = x、78.15 °C）

# 20 °C の水溶液の密度（20 °C の水に対する比）。質量% 0〜100 の 1 % 刻み。Wikipedia: Ethanol (data page)
_DENSITY_REL_20 = (
    1.00000, 0.99813, 0.99629, 0.99451, 0.99279, 0.99113, 0.98955, 0.98802, 0.98653, 0.98505,
    0.98361, 0.98221, 0.98084, 0.97948, 0.97816, 0.97687, 0.97560, 0.97431, 0.97301, 0.97169,
    0.97036, 0.96901, 0.96763, 0.96624, 0.96483, 0.96339, 0.96190, 0.96037, 0.95880, 0.95717,
    0.95551, 0.95381, 0.95207, 0.95028, 0.94847, 0.94662, 0.94473, 0.94281, 0.94086, 0.93886,
    0.93684, 0.93479, 0.93272, 0.93062, 0.92849, 0.92636, 0.92421, 0.92204, 0.91986, 0.91766,
    0.91546, 0.91322, 0.91097, 0.90872, 0.90645, 0.90418, 0.90191, 0.89962, 0.89733, 0.89502,
    0.89271, 0.89040, 0.88807, 0.88574, 0.88339, 0.88104, 0.87869, 0.87632, 0.87396, 0.87158,
    0.86920, 0.86680, 0.86440, 0.86200, 0.85958, 0.85716, 0.85473, 0.85230, 0.84985, 0.84740,
    0.84494, 0.84245, 0.83997, 0.83747, 0.83496, 0.83242, 0.82987, 0.82729, 0.82469, 0.82207,
    0.81942, 0.81674, 0.81401, 0.81127, 0.80848, 0.80567, 0.80280, 0.79988, 0.79688, 0.79383,
    0.79074,
)
# 同じデータページの「質量% → 体積%」の実測の行（ABV の換算の答え合わせ用）
ABV_CHECK_ROWS = ((4.0, 5.00), (10.0, 12.40), (18.0, 22.10), (25.0, 30.40), (30.0, 36.20), (39.0, 46.3),
                  (45.31, 53.00), (55.16, 63.0), (71.9, 78.3), (91.0, 94.00))


def vle_y(x: float) -> float:
    """液のエタノールのモル分率 x と釣り合う蒸気の y（表を直線でつなぐ）。"""
    return _vle_column(x, 1)


def bubble_t(x: float) -> float:
    """沸点 [°C]（表を直線でつなぐ）。"""
    return _vle_column(x, 2)


def _vle_column(x: float, col: int) -> float:
    rows = ETHANOL_WATER_VLE
    if x <= 0.0:
        return rows[0][col]
    if x >= 1.0:
        return rows[-1][col]
    for a, b in zip(rows, rows[1:]):
        if x <= b[0]:
            w = (x - a[0]) / (b[0] - a[0])
            return a[col] + w * (b[col] - a[col])
    return rows[-1][col]  # pragma: no cover


def density_20(mass_fraction: float) -> float:
    """20 °C の水溶液の密度 [kg/m³]（質量分率 0..1、1 % 刻みの表を直線でつなぐ）。"""
    w = min(max(mass_fraction, 0.0), 1.0) * 100.0
    i = min(int(w), 99)
    rel = _DENSITY_REL_20[i] + (w - i) * (_DENSITY_REL_20[i + 1] - _DENSITY_REL_20[i])
    return rel * RHO_WATER_20


def mix_mass(n_ethanol: float, n_water: float) -> float:
    return n_ethanol * M_ETHANOL + n_water * M_WATER


def mix_volume(n_ethanol: float, n_water: float) -> float:
    """混ぜた液の体積 [m³]（20 °C）。体積は足し算にならない（混ぜると縮む）ので密度表から。"""
    m = mix_mass(n_ethanol, n_water)
    return 0.0 if m <= 0 else m / density_20(n_ethanol * M_ETHANOL / m)


def abv(n_ethanol: float, n_water: float) -> float:
    """アルコール度数（20 °C の体積%）= 純エタノールの体積 / 液の体積 × 100。"""
    v = mix_volume(n_ethanol, n_water)
    return 0.0 if v <= 0 else 100.0 * (n_ethanol * M_ETHANOL / density_20(1.0)) / v


def mole_fraction(n_ethanol: float, n_water: float) -> float:
    total = n_ethanol + n_water
    return 0.0 if total <= 0 else n_ethanol / total


def moles_for_abv(abv_percent: float, volume_m3: float) -> tuple[float, float]:
    """度数と体積 [m³] から (エタノール, 水) のモル数。質量分率を二分法で探す。"""
    if not 0.0 <= abv_percent <= 100.0 or volume_m3 < 0:
        raise ValueError("abv must be within 0..100 and volume >= 0")
    w = bisection(lambda w: abv(w / M_ETHANOL, (1 - w) / M_WATER) < abv_percent, 0.0, 1.0, 80)
    mass = volume_m3 * density_20(w)
    return mass * w / M_ETHANOL, mass * (1 - w) / M_WATER


def latent_heat(y: float) -> float:
    """蒸気 1 mol をつくる熱 [J/mol]（モル分率で混ぜる）。"""
    return y * LATENT_ETHANOL + (1.0 - y) * LATENT_WATER


def rayleigh_log(x_end: float, x0: float) -> float:
    """Rayleigh 式 ln(W0/W) = ∫_{x_end}^{x0} dx / (y − x)。y(x) は表の直線なので区間ごとに厳密に積分する。"""
    if x_end > x0:
        raise ValueError("x_end must be <= x0")
    rows = ETHANOL_WATER_VLE
    total = 0.0
    for a, b in zip(rows, rows[1:]):
        lo, hi = max(a[0], x_end), min(b[0], x0)
        if hi <= lo:
            continue
        slope = (b[1] - a[1]) / (b[0] - a[0])  # y = a_y + slope (x − a_x)
        c0 = a[1] - slope * a[0]  # y − x = c0 + (slope − 1) x
        k = slope - 1.0
        f = lambda x: c0 + k * x
        if f(lo) <= 0 or f(hi) <= 0:
            raise ValueError("y − x must stay positive (below the azeotrope)")
        total += (hi - lo) / f(lo) if abs(k) < 1e-15 else math.log(f(hi) / f(lo)) / k
    return total


__all__ = [
    "FLUIDS", "Fluid", "G", "REAL_FLUIDS", "RE_LAMINAR", "TEMP_TABLES", "fluid_table", "get_fluid", "table_value",
    "temperature_range",
    "pipe_mean_velocity", "poiseuille_head", "poiseuille_tau", "reynolds",
    "torricelli_empty_time", "torricelli_head", "transport_delay",
    "Section", "channel_flow", "channel_reynolds", "hydraulic_radius", "normal_depth",
    "fall_time", "lip_flow", "lip_head", "side_spill", "superelevation",
    "ORIFICE_DELTA", "PLACEHOLDER_MU_SCALE", "orifice_cd", "viscous_orifice",
    "overland_equilibrium", "overland_power_law", "overland_recession", "overland_rise", "overland_t_e_power_law",
    "plan_width", "wave_celerity",
    "mariotte_constant_time", "mariotte_flow", "siphon_drain_time", "siphon_drain_time_with_inflow", "siphon_flow",
    "tip_period",
    "ABV_CHECK_ROWS", "AZEOTROPE_X", "ETHANOL_WATER_VLE", "LATENT_ETHANOL", "LATENT_WATER", "M_ETHANOL", "M_WATER",
    "abv", "bubble_t", "density_20", "latent_heat", "mix_mass", "mix_volume", "mole_fraction", "moles_for_abv",
    "rayleigh_log", "vle_y",
]
