#!/usr/bin/env python3
"""unitcalc: 単位付き計算（青いプロジェクト第2弾の道具。標準ライブラリのみ・1 ファイル）。

量 = 中心 m ± 半径 r（どちらも厳密な有理数）と次元 d（ビット詰めの int 1 つ）。
  * + - * / // % と冪は有理数のまま厳密に計算する。float は受け付けない。r = 0 が厳密な値。
  * 近似が避けられないのは「根（√ など）」と「有限桁での表示」だけ。そこでは近似の途中式を残し、
    真の値との差 δ を丸めずに厳密な値で出す（根は [下限, 上限] の誤差球、表示は余りの分数）。
  * 次元は 8bit x 32 スロットを 1 つの int に詰める。掛け算 = 足し算、割り算 = 引き算、一致 = int の比較。
    入力（足し引き・冪・// %）でも出力（-> 単位）でも次元を守り、守れなければ止まる。
  * 単位は表（Reg）で持つ。SI 基本単位と、SI 2019 の定義値から厳密に決まる定数（R_gas, N_A, k_B …）で始め、
    SI 以外の単位や個数・金額のような次元は --dim / -D で足せる。足した単位も同じ仕組みで、別経路は置かない。

  python research/unitcalc.py "3 kW * 2 h -> kWh"     # 式は引用符で囲む（* のため）
  python research/unitcalc.py --steps "2 m^2 ^ (1/2)" # 近似の途中式も出す
  printf '1 kWh -> J\n7 h // 2 h\n' | python research/unitcalc.py   # 式が無ければ 1 行 1 式で標準入力

単位付き算出工房の入口（SSIS・FFSS の関数を単位つきで呼ぶ。名前の末尾 length_m, speed_mps を単位として読む）:
  python research/unitcalc.py --names heat_capacity_j_per_kg_k         # 🏷 名前 → 単位と SI 基本単位の次元
  python research/unitcalc.py --path ../SciSeqInfSuites --call ssislib.acoustic_pipe_reference:acoustic_pipe_harmonics 'length_m=50 cm'
  python research/unitcalc.py --survey SSIS=../SciSeqInfSuites FFSS=../FluidFullSpeedSimulation   # 🔎 使われている単位
  python research/unitcalc.py --path ../SciSeqInfSuites --sweep ssislib  # 🧹 全関数を既定値と SI 基本単位で呼び比べる
  olnm aoi research.unitcalc --call ssislib.acoustic_pipe_reference:acoustic_pipe_harmonics 'length_m=50 cm'   # OLNM_CHECKOUTS から探す

終了コード（docs/propositions.md の 64 以上＝システム側の失敗に合わせる）:
  0 = 計算できた（近似の δ は出力に出る。終了コードでは区別しない）
  65 = 入力の誤り（構文・未知の単位・次元違反・0 での割り算など）  66 = 式がない  70 = 内部の不変条件が破れた
"""
import argparse
import functools
import json
import math
import platform
import re
import statistics
import sys
import time
import urllib.parse
from fractions import Fraction as F

MAX_VALUE_BITS = 12000  # 有理数の分子・分母。巨大演算と整数文字列変換を制限する
MAX_EXPR_CHARS = 16384
MAX_NESTING = 128

PREC = 64   # 根を求める有効ビット数。CLI の --bits が書き換える

# ---- 次元: 1 スロット 8bit x 32。指数 e は e+32 を 0..63 で持つ（-32..31）。bit7 は桁上がり防止のガード --------
W, SLOTS, E0 = 8, 32, 32
ONES = int.from_bytes(b'\x01' * SLOTS, 'little')
BIAS, GUARD = ONES * E0, ONES << 7
RANGE = GUARD | (GUARD >> 1)
DIM0 = BIAS                                  # 無次元（全スロットの指数 0）
Z = F(0)


class CalcError(Exception):
    """入力の誤り。終了コード 65。"""


class ParseError(CalcError):
    pass


class UnitError(CalcError):
    pass


class DomainError(CalcError):
    pass


class DimRange(CalcError):
    """指数が -32..31 を超えた。"""


class DimFrac(CalcError):
    """次元の指数が整数にならない（例: √m）。"""


class DimError(CalcError):
    def __init__(self, a, b, op):
        CalcError.__init__(self, 'dim mismatch')
        self.a, self.b, self.op = a, b, op


def _chk(t):
    # 全スロットで (bit7, bit6) = (1, 0) なら -32..31 に収まっている。bit7 が 0 なら下溢れ、bit6 が 1 なら上溢れ
    if t & RANGE != GUARD:
        raise DimRange('次元の指数が -32..31 を超えた')
    return t ^ GUARD


def d_mul(a, b):
    """次元の積 = スロットごとの足し算。ガードを立ててから BIAS を引くのでスロット間の借りが出ない。"""
    return _chk(((a + b) | GUARD) - BIAS)


def d_div(a, b):
    """次元の商 = スロットごとの引き算。"""
    return _chk(((a | GUARD) - b) + BIAS)


def d_unpack(d):
    return [((d >> (W * i)) & 255) - E0 for i in range(SLOTS)]


def d_pack(es):
    if any(not -E0 <= e < E0 for e in es):
        raise DimRange('次元の指数が -32..31 を超えた')
    return sum((e + E0) << (W * i) for i, e in enumerate(es))


def d_scale(d, p, q):
    """各指数を p/q 倍する。整数にならなければ DimFrac。"""
    out = []
    for e in d_unpack(d):
        x = e * p
        if x % q:
            raise DimFrac('次元の指数が整数にならない（%d/%d 倍）' % (p, q))
        out.append(x // q)
    return d_pack(out)


# ---- 量 --------------------------------------------------------------------------------------------------
def _nn(a, b):
    if not b:
        return a
    return a + tuple(x for x in b if x not in a) if a else b


def _q(x):
    if isinstance(x, Q):
        return x
    if isinstance(x, (int, F)):
        return Q(F(x))
    raise TypeError('float など厳密でない数は使えない: %r' % (x,))


class Q:
    """m ± r、次元 d、途中式 n（近似が入ったときだけ文字列が入る）。"""
    __slots__ = ('m', 'r', 'd', 'n')

    def __init__(s, m, r=Z, d=DIM0, n=()):
        for value in (m, r):
            if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_VALUE_BITS:
                raise DomainError("数値が大きすぎる")
        s.m, s.r, s.d, s.n = m, r, d, n

    def __repr__(s):
        return 'Q(%s ± %s, d=%#x)' % (s.m, s.r, s.d)

    def __neg__(s):
        return Q(-s.m, s.r, s.d, s.n)

    def __add__(s, o):
        o = _q(o)
        if s.d != o.d:
            raise DimError(s.d, o.d, '+')
        return Q(s.m + o.m, s.r + o.r, s.d, _nn(s.n, o.n))
    __radd__ = __add__

    def __sub__(s, o):
        o = _q(o)
        if s.d != o.d:
            raise DimError(s.d, o.d, '-')
        return Q(s.m - o.m, s.r + o.r, s.d, _nn(s.n, o.n))

    def __rsub__(s, o):
        return _q(o) - s

    def __mul__(s, o):
        o = _q(o)
        d = d_mul(s.d, o.d)
        if not s.r and not o.r:
            return Q(s.m * o.m, Z, d, _nn(s.n, o.n))
        return Q(s.m * o.m, abs(s.m) * o.r + abs(o.m) * s.r + s.r * o.r, d, _nn(s.n, o.n))
    __rmul__ = __mul__

    def __truediv__(s, o):
        o = _q(o)
        if not s.r and not o.r:
            d = d_div(s.d, o.d)
            if not o.m:
                raise ZeroDivisionError('0 で割る')
            return Q(s.m / o.m, Z, d, _nn(s.n, o.n))
        return s * _inv(o)

    def __rtruediv__(s, o):
        return _q(o) / s

    def __floordiv__(s, o):
        """切り捨ての商。次元は s/o。厳密な量どうしだけ（近似値は切り捨ての境が決まらない）。"""
        o = _q(o)
        _exact(s, o)
        return Q(F(s.m // o.m), Z, d_div(s.d, o.d))

    def __mod__(s, o):
        """余り = s − (s // o) x o。次元は s のまま（o が 円/個 のような割合でもよい）。"""
        o = _q(o)
        _exact(s, o)
        return Q(s.m - (s.m // o.m) * o.m, Z, s.d)

    def __pow__(s, e):
        e = F(e)
        p, q = e.numerator, e.denominator
        if abs(p) > 10000 or q > 64:
            raise DomainError('冪が大きすぎる')
        d = d_scale(s.d, p, q)
        return _ipow(_root(s, q) if q > 1 else s, p, d)


def _exact(s, o):
    if s.r or o.r:
        raise DomainError('近似値には // % を使えない')
    if not o.m:
        raise ZeroDivisionError('0 で割る')


def _inv(o):
    if abs(o.m) <= o.r:
        raise ZeroDivisionError('0 を含む範囲で割る')
    d = d_div(DIM0, o.d)
    if not o.r:
        return Q(1 / o.m, Z, d, o.n)
    t = o.m * o.m - o.r * o.r                 # 1/(m±r) は m/(m²−r²) ± r/(m²−r²) に含まれる
    return Q(o.m / t, o.r / t, d, o.n)


def _ipow(x, p, d):
    if not x.r:
        if (max(x.m.numerator.bit_length(), x.m.denominator.bit_length()) - 1) * abs(p) > MAX_VALUE_BITS:
            raise DomainError("冪の結果が大きすぎる")
        return Q(x.m ** p, Z, d, x.n)
    res, b, k = Q(F(1), Z, DIM0, x.n), (x if p >= 0 else _inv(x)), abs(p)
    while k:                                  # 二乗の繰り返し（指数のビットを下から見る）
        if k & 1:
            res = res * b
        k >>= 1
        if k:
            b = b * b
    return res


def _iroot(n, q):
    """⌊n^(1/q)⌋（n ≥ 0）。q=2 は math.isqrt、それ以外はビット長から始める整数 Newton。"""
    if q == 2:
        return math.isqrt(n)
    if n < 2:
        return n
    x = 1 << -(-n.bit_length() // q)          # 2^⌈bits/q⌉ ≥ 根
    while True:
        y = ((q - 1) * x + n // x ** (q - 1)) // q
        if y >= x:
            return x
        x = y


def _scaled(z, sh):
    """⌊z · 2^sh⌋（シフトだけで、割り算は 1 回）。"""
    n, d = z.numerator, z.denominator
    return (n << sh) // d if sh >= 0 else n // (d << -sh)


def _root(x, q):
    """x の q 乗根。完全冪なら厳密、そうでなければ誤差球（途中式つき）。"""
    d = d_scale(x.d, 1, q)
    neg = False
    if x.m < 0 and not x.r:
        if q % 2 == 0:
            raise DomainError('負の数の %d 乗根' % q)
        neg, x = True, Q(-x.m, Z, x.d, x.n)
    lo, hi = x.m - x.r, x.m + x.r
    if lo < 0:
        raise DomainError('負を含む範囲の根')
    if not x.r:
        a, b = _iroot(lo.numerator, q), _iroot(lo.denominator, q)
        if a ** q == lo.numerator and b ** q == lo.denominator:
            return Q(F(-a if neg else a, b), Z, d, x.n)
    e2 = hi.numerator.bit_length() - hi.denominator.bit_length()    # ≈ log2(hi)（±1）
    k = PREC - e2 // q                                              # 根が約 PREC ビットになるずらし幅
    sh = q * k
    if max(hi.numerator.bit_length() + max(sh, 0), hi.denominator.bit_length() + max(-sh, 0)) > MAX_VALUE_BITS:
        raise DomainError("根の中間値が大きすぎる")
    nlo, nhi = _scaled(lo, sh), _scaled(hi, sh)
    rlo, rhi = _iroot(nlo, q), _iroot(nhi, q)
    note = '%s(%s): N=⌊x·2^%d⌋=%d  r=⌊N^(1/%d)⌋=%d  N−r^%d=%d  → 真の値 ∈ [%d, %d]/2^%d' % (
        '√' if q == 2 else '∛' if q == 3 else '%d乗根' % q, hi if x.r else x.m, sh, nhi, q, rhi, q,
        nhi - rhi ** q, rlo, rhi + 1, k)
    sc = F(1, 1 << (k + 1)) if k >= -1 else F(1 << -(k + 1))
    m, r = (rlo + rhi + 1) * sc, (rhi + 1 - rlo) * sc
    return Q(-m if neg else m, r, d, _nn(x.n, (note,)))


def _pi():
    """π の誤差球。Machin の式 16·atan(1/5) − 4·atan(1/239) を整数の割り算だけで足し、切り捨てた分を半径に数える。"""
    sh = PREC + 16

    def atan_inv(x):
        t = total = (1 << sh) // x
        k = 0
        while t:
            t //= x * x
            k += 1
            total += -(t // (2 * k + 1)) if k & 1 else t // (2 * k + 1)
        return total, 2 * k + 1                    # 各項の切り捨ては 2 未満、打ち切った残りは 1 未満

    (a, ea), (b, eb) = atan_inv(5), atan_inv(239)
    note = 'π: 16·atan(1/5) − 4·atan(1/239)（Machin）を 2^-%d 刻みで足した → 真の値 ∈ [%d, %d]/2^%d' % (
        sh, 16 * a - 4 * b - 16 * ea - 4 * eb, 16 * a - 4 * b + 16 * ea + 4 * eb, sh)
    return Q(F(16 * a - 4 * b, 1 << sh), F(16 * ea + 4 * eb, 1 << sh), DIM0, (note,))


class Eq:
    """左辺 = 右辺（式の形だけ。次元と値の確認は run が行う）。"""
    __slots__ = ('l', 'r')

    def __init__(s, l, r):
        s.l, s.r = l, r


# ---- 単位表 ----------------------------------------------------------------------------------------------
BASE = ['kg', 'm', 's', 'A', 'K', 'mol', 'cd']
PREFIX = {'y': F(1, 10 ** 24), 'z': F(1, 10 ** 21), 'a': F(1, 10 ** 18), 'f': F(1, 10 ** 15), 'p': F(1, 10 ** 12),
          'n': F(1, 10 ** 9), '\u00b5': F(1, 10 ** 6), '\u03bc': F(1, 10 ** 6), 'u': F(1, 10 ** 6), 'm': F(1, 10 ** 3), 'c': F(1, 10 ** 2),
          'd': F(1, 10), 'da': F(10), 'h': F(100), 'k': F(10 ** 3), 'M': F(10 ** 6), 'G': F(10 ** 9),
          'T': F(10 ** 12), 'P': F(10 ** 15), 'E': F(10 ** 18), 'Z': F(10 ** 21), 'Y': F(10 ** 24)}
_J, _PA = dict(kg=1, m=2, s=-2), dict(kg=1, m=-1, s=-2)
# (記号, SI 組立値に対する倍率, 基本単位の指数, 接頭辞を付けられるか)。倍率はすべて厳密な定義値
TABLE = [
    ('m', 1, dict(m=1), 1), ('g', F(1, 1000), dict(kg=1), 1), ('s', 1, dict(s=1), 1), ('A', 1, dict(A=1), 1),
    ('K', 1, dict(K=1), 1), ('mol', 1, dict(mol=1), 1), ('cd', 1, dict(cd=1), 1),
    ('N', 1, dict(kg=1, m=1, s=-2), 1), ('Pa', 1, _PA, 1), ('J', 1, _J, 1), ('W', 1, dict(kg=1, m=2, s=-3), 1),
    ('C', 1, dict(A=1, s=1), 1), ('V', 1, dict(kg=1, m=2, s=-3, A=-1), 1), ('F', 1, dict(kg=-1, m=-2, s=4, A=2), 1),
    ('ohm', 1, dict(kg=1, m=2, s=-3, A=-2), 1), ('S', 1, dict(kg=-1, m=-2, s=3, A=2), 1),
    ('Wb', 1, dict(kg=1, m=2, s=-2, A=-1), 1), ('T', 1, dict(kg=1, s=-2, A=-1), 1),
    ('H', 1, dict(kg=1, m=2, s=-2, A=-2), 1), ('Hz', 1, dict(s=-1), 1), ('rad', 1, {}, 1), ('sr', 1, {}, 1),
    ('L', F(1, 1000), dict(m=3), 1), ('t', 1000, dict(kg=1), 1), ('eV', F('1.602176634e-19'), _J, 1),
    ('cal', F('4.184'), _J, 1), ('Wh', 3600, _J, 1), ('bar', 100000, _PA, 1), ('atm', 101325, _PA, 0),
    ('Torr', F(101325, 760), _PA, 0), ('mmHg', F('133.322387415'), _PA, 0), ('pct', F(1, 100), {}, 0),
    ('ppm', F(1, 10 ** 6), {}, 0),
    ('min', 60, dict(s=1), 0), ('h', 3600, dict(s=1), 0), ('d', 86400, dict(s=1), 0),
    ('in', F('0.0254'), dict(m=1), 0), ('ft', F('0.3048'), dict(m=1), 0), ('yd', F('0.9144'), dict(m=1), 0),
    ('mi', F('1609.344'), dict(m=1), 0), ('lb', F('0.45359237'), dict(kg=1), 0),
    # SSIS・FFSS の名前に出る単位（--survey で数えた）。yr はユリウス年（両方とも 365.25 d で計算している）
    ('angstrom', F(1, 10 ** 10), dict(m=1), 0), ('M', 1000, dict(mol=1, m=-3), 1), ('Eq', 1, dict(mol=1), 1),
    ('yr', 31557600, dict(s=1), 0),
]
# SI 2019 の定義値（厳密）。名前は単位と衝突しないよう添字つき。R_gas と F_Far は定義値の積で、これも厳密
CONSTS = [
    ('c_0', F(299792458), dict(m=1, s=-1)), ('h_P', F('6.62607015e-34'), dict(kg=1, m=2, s=-1)),
    ('k_B', F('1.380649e-23'), dict(kg=1, m=2, s=-2, K=-1)), ('N_A', F('6.02214076e23'), dict(mol=-1)),
    ('q_e', F('1.602176634e-19'), dict(A=1, s=1)), ('g_n', F('9.80665'), dict(m=1, s=-2)),
    ('T_0', F('273.15'), dict(K=1)),                              # 0 °C の定義（温度の値。差ではない）
]
SYN = {'\u03a9': 'ohm', '\u2126': 'ohm', 'l': 'L', '\u00c5': 'angstrom', '\u212b': 'angstrom', '\u03c0': 'pi'}
AFFINE = ('degC', '°C', '℃', 'degF', '°F', '℉')
ALIAS_ORDER = ('J', 'N', 'Pa', 'W', 'C', 'V', 'F', 'ohm', 'S', 'Wb', 'T', 'H', 'Hz')   # 次元の呼び名（同じ次元は先勝ち）
SUP = str.maketrans('0123456789-', '⁰¹²³⁴⁵⁶⁷⁸⁹⁻')


def sup(n):
    return str(n).translate(SUP)


def shown_unit(label):
    """📐 A unit as people read it: ``kg/m^3`` → ``kg/m³``, ``s^-2`` → ``s⁻²``. Only whole-number powers change, and the
    result is still a unit this module reads back; the machine record keeps the unit as written."""
    return re.sub(r'\^(-?\d+)(?!\.?\d)', lambda m: sup(m.group(1)), label)


class Reg:
    """単位表と次元スロットの名前。テストで汚し合わないよう、インスタンスごとに持つ。"""

    def __init__(s):
        s.names = list(BASE)
        s.t = {}
        for sym, k, ex, pre in TABLE:
            s.t[sym] = (Q(F(k), Z, s.dim(**ex)), bool(pre))
        for sym, k, ex in CONSTS:
            s.t[sym] = (Q(k, Z, s.dim(**ex)), False)
        s.t['R_gas'] = (s.t['N_A'][0] * s.t['k_B'][0], False)
        s.t['F_Far'] = (s.t['N_A'][0] * s.t['q_e'][0], False)
        s.t['pi'] = (_pi(), False)                          # 無理数なので誤差球。deg = π/180 rad も同じ球に載る
        s.t['deg'] = (s.t['pi'][0] / 180, False)
        s.alias = {}
        for sym in ALIAS_ORDER:
            s.alias.setdefault(s.t[sym][0].d, sym)

    def dim(s, /, **ex):
        es = [0] * SLOTS
        for name, e in ex.items():
            es[s.names.index(name)] = e
        return d_pack(es)

    def add_dim(s, name):
        """新しい基本次元（個数・金額など）。同名の単位（倍率 1）も同時にできる。"""
        s._free(name)
        if len(s.names) >= SLOTS:
            raise CalcError('次元スロットが満杯（%d）' % SLOTS)
        s.names.append(name)
        s.t[name] = (Q(F(1), Z, s.dim(**{name: 1})), False)

    def define(s, name, q, prefixable=False):
        s._free(name)
        if q.r or not q.m:
            raise CalcError('単位の定義は 0 でない厳密な値だけ: %s' % name)
        s.t[name] = (Q(q.m, Z, q.d), prefixable)

    def _free(s, name):
        """足したい名前が空いているか。接頭辞つきで読める名前（kg, mm など）も使用済みとして断る。"""
        try:
            s.unit(name)
        except UnitError:
            if name not in AFFINE:
                return
        raise CalcError('すでにある名前: %s' % name)

    def unit(s, name):
        name = SYN.get(name, name)
        if name in s.t:
            return s.t[name][0]
        for n in (2, 1):                                   # 'da' を 'd' より先に見る
            p, rest = name[:n], name[n:]
            if p in PREFIX and rest in s.t and s.t[rest][1]:
                return Q(PREFIX[p]) * s.t[rest][0]
        if name in AFFINE:
            raise UnitError('%s は原点がずれる単位（倍率だけでは換算できない）。差は K で書く' % name)
        raise UnitError('未知の単位: %s' % name)

    def dim_str(s, d):
        parts = [s.names[i] + (sup(e) if e != 1 else '') for i, e in enumerate(d_unpack(d)) if e and i < len(s.names)]
        return '·'.join(parts) or '無次元'


# 換算の表には載せない（次元を決めない）が、数のあとに単位として書く語。病院・介護・算数の式に出る数え方と、割合・角度の記号
COUNTED = frozenset(('円', '人', '歳', '回', '錠', '滴', '日', '月', '単位', '人時', '仕事', '%', '‰', '°', 'Bq', 'Osm', 'mOsm'))
_WORDS = frozenset(('in', 'as', 'am', 'at', 'pm', 'pH', 'pi'))   # 単位としても読めるが、文ではまず英語の語・pH・円周率


@functools.lru_cache(maxsize=None)
def is_unit(label):
    """🏷 書かれた文字が単位か（mL/kg, m², mL/min/1.73m², 回/min, ℃）。文や式の中で単位を見分けて強調する側が、語の一覧を
    持たずに尋ねるための入口。計算には使わない: 数え方（円・人）や % もここでは単位、物理定数の名前（N_A）は単位ではない。"""
    atoms = [re.fullmatch(r'(?:\d+(?:\.\d+)?)?([^\d⁰¹²³⁴-⁹⁻^]*)(?:\^[-−]?\d+|⁻?[⁰¹²³⁴-⁹]+)?', x) if x else None
             for x in re.split(r'[/·⋅*]', re.sub(r'[()]', '', label))] if isinstance(label, str) else [None]
    names = [x and x[1] for x in atoms]
    if None in names or not any(names):
        return False
    reg, constants = Reg(), {name for name, *_ in CONSTS} | {'R_gas', 'F_Far'}

    def known(name):
        if not name or name in COUNTED or name in AFFINE:
            return True
        try:
            return name not in _WORDS | constants and bool(reg.unit(name))
        except UnitError:
            return False
    return all(map(known, names))


_SI_NUMBER = re.compile(r'([-−]?\d+(?:\.\d+)?)(?:\s?×\s?10(?:\^([-−]?\d+)\^?|([⁻⁰¹²³⁴-⁹]+)))?')


# 綴りが同じで意味が複数ある単位: 綴り → {意味が 1 つに決まる書き方: その意味を選ぶ分野・量の名前}。SI 基本単位での形（m, s, K …）でも選べる
_MEANINGS = {'pt': {'in/72': '長さ 印刷 組版 文字'}, 'M': {'mol/L': '濃度 化学'},
             'a': {'yr': '時間 年 天文 地質', '100*m^2': '面積 土地 農業'},
             'C': {'degC': '温度 気温', 'A*s': '電荷 電気'}, 'F': {'degF': '温度 気温', 'C/V': '電気容量 電気'}}


def si_base(label, number=None, kind=None, sig=5):
    """🧭 単位（と、あればその前の数値）を SI 基本単位で書いた文字。km/h → 'm·s⁻¹'、('km/h', '60') → '≈ 16.667 m·s⁻¹'、
    ('kWh', '3') → '1.08×10⁷ kg·m²·s⁻²'、('℃', '25') → '298.15 K'。文や表で単位のあとに添える側が、換算を持たずに尋ねる入口。

    添えるものがなければ None: もう基本単位だけで書いてある（kg, m/s², kg/m³）、数え方（円・回/min・%）、無次元、単位でない文字、
    綴りが同じで意味が複数あるもの（pt, M, a, C, F。読み違えた値を添えないため。mol/L や ℃ と書けば添える）。
    kind は書き手が言う「何の量か」: 分野・量の名前（長さ, 印刷, 濃度, 時間, 面積, 温度, 電気 …）か、SI 基本単位での形（m, m², s, K, mol/m³, s·A）。
    意味が複数ある綴りは kind で 1 つに決まったときだけ添える（('pt', '12', '長さ') → '≈ 0.0042333 m'、('a', '3', 's') → '9.4673×10⁷ s' の形）。
    ほかの単位では、kind が SI 基本単位での形で、単位の次元と合わないときに None（('km/h', '60', 'm') → None）。
    数値が読めないときは単位の形だけを返す。値は厳密に換算し、有効 sig 桁（1..15）に収まらないときだけ四捨五入して ≈ を付ける。
    10⁶ 以上と 10⁻⁴ 未満は a×10ⁿ で書く。"""
    if type(sig) is not int or not 1 <= sig <= 15:
        raise CalcError('sig は 1..15 の整数が必要')
    if kind is not None and (not isinstance(kind, str) or not kind.strip()):
        raise CalcError('kind は分野・量の名前か、SI 基本単位での形の文字が必要')
    reg, said = Reg(), None
    if kind is not None:                                  # SI 基本単位での形なら次元、そうでなければ名前
        try:
            shape = evaluate(re.sub(r'\^[-−]', '^-', kind.strip().replace('⋅', '·')), reg)[0]
            said = shape.d if shape.m == 1 else None
        except (CalcError, ZeroDivisionError):
            pass
    chosen = [meaning for meaning, names in _MEANINGS.get(label, {}).items() if kind is not None and (
        kind.strip() in names.split() or said is not None and said == (
            reg.unit('K').d if meaning in AFFINE else evaluate(meaning, reg)[0].d))]
    if not is_unit(label) and len(chosen) != 1:
        return None
    spelled = chosen[0] if len(chosen) == 1 else re.sub(r'\^[-−]', '^-', label.replace('⋅', '·'))
    affine = {'degC': (F(1), F('273.15')), 'degF': (F(5, 9), F('459.67'))}.get(
        {'°C': 'degC', '℃': 'degC', '°F': 'degF', '℉': 'degF'}.get(spelled, spelled))
    atoms = {x[1] for x in (re.fullmatch(r'(?:\d+(?:\.\d+)?)?([^\d⁰¹²³⁴-⁹⁻^]*).*', part) for part in
                            re.split(r'[/·*]', re.sub(r'[()]', '', label.replace('⋅', '·')))) if x and x[1]}   # 書かれた綴りの側（選んだ意味の側ではない）
    try:
        if affine:
            factor, dim = affine[0], reg.unit('K').d
        elif atoms & set(COUNTED) or atoms & set(AFFINE) or len(chosen) != 1 and atoms & set(_MEANINGS):
            return None          # 綴りが同じで意味が複数ある（pt は表では p+t、M は mol/L・メガ、a は年・アール、C と F は ℃ と ℉ の略）: kind で決まらなければ添えない
        else:
            quantity = evaluate(spelled, reg)[0]
            factor, dim = quantity.m, quantity.d
    except (CalcError, ZeroDivisionError):
        return None
    if dim == DIM0 or (factor == 1 and not affine and atoms <= set(BASE)) or said not in (None, dim):
        return None
    base, read = reg.dim_str(dim), _SI_NUMBER.fullmatch(number.replace(',', '').strip()) if isinstance(number, str) else None
    if not read:
        return base
    value = F(read[1].replace('−', '-')) * F(10) ** int((read[2] or (read[3] or '0').translate(_SUPD).replace('⁻', '-')).replace('−', '-'))
    value = (value + affine[1]) * factor if affine else value * factor
    if value == 0:
        return '0 ' + base
    digits, scale, rest = _cut(abs(value), sig)
    if rest * 2 >= 1:                                     # 四捨五入（切り捨てた残りが半分以上なら上げる）
        digits += 1
    text = str(digits).rstrip('0') or '0'
    power = len(str(digits)) - 1 - scale
    shown = (text[0] + ('.' + text[1:] if len(text) > 1 else '') + '×10' + sup(power) if not -4 <= power < 6
             else _fmt(digits, scale, True))
    return ('≈ ' if rest else '') + ('-' if value < 0 else '') + shown + ' ' + base


# ---- 構文 ------------------------------------------------------------------------------------------------
_TOK = re.compile(r'\s*(?:(?P<n>\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|(?P<i>[^\W\d][\w°]*)'
                  r'|(?P<o>->|//|==|[-+*/^%(),=]))')
_SUPD = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹', '0123456789')
FUNCS = {'sqrt': F(1, 2), 'cbrt': F(1, 3)}


def tokenize(text):
    if len(text) > MAX_EXPR_CHARS:
        raise ParseError("式が長すぎる")
    depth = 0
    for ch in text:
        depth += (ch == "(") - (ch == ")")
        if depth > MAX_NESTING:
            raise ParseError("括弧が深すぎる")
    text = text.translate({ord('×'): '*', ord('·'): '*', ord('⋅'): '*', ord('÷'): '/', ord('−'): '-', ord('→'): '->'})
    text = re.sub('(⁻?)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)', lambda m: '^' + ('-' if m.group(1) else '') + m.group(2).translate(_SUPD), text)
    out, pos = [], 0
    while text[pos:].strip():
        m = _TOK.match(text, pos)
        if not m:
            raise ParseError('読めない文字: %r' % text[pos:pos + 8].strip())
        pos = m.end()
        out.append((m.lastgroup, m.group(m.lastgroup)))
    return out


class Parser:
    def __init__(s, text, reg):
        s.reg, s.t, s.i = reg, tokenize(text), 0

    def peek(s, k=0):
        return s.t[s.i + k] if s.i + k < len(s.t) else (None, None)

    def take(s):
        tok = s.peek()
        s.i += 1
        return tok

    def want(s, v):
        if s.take()[1] != v:
            raise ParseError("'%s' が必要" % v)

    def stmt(s):
        """式 [-> 単位 | to 単位]、または 左辺 = 右辺。戻り値は (量 か Eq, 目標の単位 Q か None, 目標の表記)。"""
        x, tgt, label = s.expr(), None, ''
        if s.peek()[1] in ('=', '=='):
            s.take()
            x = Eq(x, s.expr())
        elif s.peek()[1] in ('->', 'to'):
            s.take()
            a = s.i
            if s.peek()[0] != 'i':
                raise ParseError('-> の後に単位が必要')
            tgt = s.unit_chain()
            label = ''.join(v for _, v in s.t[a:s.i])
        if s.peek()[0] is not None:
            raise ParseError('余分な入力: %s' % s.peek()[1])
        return x, tgt, label

    def expr(s):
        x = s.term()
        while s.peek()[1] in ('+', '-'):
            op = s.take()[1]
            y = s.term()
            x = x + y if op == '+' else x - y
        return x

    def term(s):
        x = s.factor()
        while s.peek()[1] in ('*', '/', '//', '%'):
            op = s.take()[1]
            y = s.factor()
            x = x * y if op == '*' else x / y if op == '/' else x // y if op == '//' else x % y
        return x

    def factor(s):
        if s.peek()[1] in ('-', '+'):
            op = s.take()[1]
            x = s.factor()
            return -x if op == '-' else x
        x = s.atom()
        if s.peek()[1] == '^':
            s.take()
            x = x ** s.exponent()
        return x

    def exponent(s):
        sign = -1 if s.peek()[1] == '-' else 1
        if s.peek()[1] in ('-', '+'):
            s.take()
        k, v = s.take()
        if k == 'n':
            return sign * s.num(v)
        if v != '(':
            raise ParseError('^ の後に数が必要')
        x = s.expr()
        s.want(')')
        if x.r or x.d != DIM0:
            raise ParseError('指数は厳密な無次元の数でなければならない')
        return sign * x.m

    @staticmethod
    def num(v):
        if len(v) > 3500:
            raise ParseError("数値リテラルが長すぎる")
        m = re.search('[eE]([+-]?\\d+)$', v)
        if m and abs(int(m.group(1))) > 1000:
            raise ParseError('10 の冪が大きすぎる: %s' % v)
        return F(v)

    def atom(s):
        k, v = s.peek()
        if k == 'n':
            s.take()
            return s.then_unit(Q(s.num(v)))
        if k == 'i':
            if v in FUNCS and s.peek(1)[1] == '(':
                s.take()
                s.take()
                x = s.expr()
                s.want(')')
                return s.then_unit(x ** FUNCS[v])
            return s.unit_chain()
        if v == '(':
            s.take()
            x = s.expr()
            s.want(')')
            return s.then_unit(x)
        raise ParseError('式が途中で終わった' if k is None else '予期しない: %s' % v)

    def then_unit(s, x):
        """無次元の値（数・括弧・関数の結果）の直後に単位名が続けば、その単位を掛ける。"""
        if x.d == DIM0 and s.peek()[0] == 'i' and s.peek()[1] != 'to':
            return x * s.unit_chain()
        return x

    def unit_chain(s):
        """単位名 [^冪] (* | /) 単位名 ...。演算子の次が単位名（または単位名で始まる括弧）のときだけ続く。
        '10 m / 2 s' や '10 m / (2 s)' は数で始まるので 10 m と 2 s に分かれ、'J/(mol*K)' は 1 つの単位になる。"""
        u = s.unit_term()
        while s.peek()[1] in ('*', '/') and s.unit_next():
            op = s.take()[1]
            v = s.unit_term()
            u = u * v if op == '*' else u / v
        return u

    def unit_next(s):
        k, v = s.peek(1)
        if v == '(':
            k, v = s.peek(2)
        return k == 'i' and v not in FUNCS and v != 'to'

    def unit_term(s):
        k, v = s.take()
        if v == '(':
            u = s.unit_chain()
            s.want(')')
        elif k == 'i':
            u = s.reg.unit(v)
        else:
            raise ParseError('単位名が必要')
        if s.peek()[1] == '^':
            s.take()
            u = u ** s.exponent()
        return u


def evaluate(text, reg):
    """式を評価する。戻り値は (量, 目標の単位 Q か None, 目標の表記)。"""
    try:
        return Parser(text, reg).stmt()
    except DimError as e:
        raise CalcError('🧭 %s ≠ %s  (%s)' % (reg.dim_str(e.a), reg.dim_str(e.b), e.op)) from None
    except ZeroDivisionError as e:
        raise CalcError(str(e)) from None
    except RecursionError:
        raise ParseError("式の入れ子が深すぎる") from None


# ---- 出力 ------------------------------------------------------------------------------------------------
def _e10(a):
    """⌊log10 a⌋（a > 0）。ビット長で見当をつけ、±1 だけ直す。"""
    e = ((a.numerator.bit_length() - a.denominator.bit_length()) * 1233) >> 12     # log10(2) ≈ 1233/4096
    while a >= F(10) ** (e + 1):
        e += 1
    while a < F(10) ** e:
        e -= 1
    return e


def _cut(a, sig):
    """a > 0 を有効 sig 桁で切り捨てる。a = (q + frac) x 10^-s、0 ≤ frac < 1、q は sig 桁の整数。"""
    s = sig - 1 - _e10(a)
    x = a * F(10) ** s
    q = x.numerator // x.denominator
    return q, s, x - q


def _fmt(q, s, strip):
    """q x 10^-s を文字列にする。strip なら末尾の 0 を落とす（値は変わらない）。"""
    ds = str(q)
    if strip and q:
        t = len(ds) - len(ds.rstrip('0'))
        ds, s = ds[:len(ds) - t], s - t
    e = len(ds) - 1 - s
    if -5 < e < 15:
        if s <= 0:
            return ds + '0' * -s
        return ds[:-s] + '.' + ds[-s:] if len(ds) > s else '0.' + '0' * (s - len(ds)) + ds
    return ds[0] + ('.' + ds[1:] if len(ds) > 1 else '') + '×10' + sup(e)


def _integer_text(n):
    # Bounded arithmetic can still create a larger exact display remainder.
    # Convert in small chunks without changing Python's process-wide safety limit.
    sign, n = ('-', -n) if n < 0 else ('', n)
    chunks = []
    while n >= 10 ** 1000:
        n, tail = divmod(n, 10 ** 1000)
        chunks.append(str(tail).zfill(1000))
    return sign + str(n) + ''.join(reversed(chunks))


def _fs(f):
    return _integer_text(f.numerator) if f.denominator == 1 else _integer_text(f.numerator) + '/' + _integer_text(f.denominator)


def _bound(a, up):
    """a を有効 3 桁に外向きに丸めた文字列（up なら上へ、そうでなければ下へ）。δ の範囲の表示用。"""
    if a == 0:
        return '0'
    neg = a < 0
    q, s, frac = _cut(abs(a), 3)
    if frac and up != neg:
        q += 1
    return ('-' if neg else '') + _fmt(q, s, False)


def render(x, label, sig, steps):
    """目標の単位に直した無次元の量 x を行にする。戻り値は (行のリスト, 機械向けの辞書)。"""
    rec = {'unit': label, 'mid': _fs(x.m), 'rad': _fs(x.r), 'exact': not x.r, 'notes': list(x.n)}
    lines, label = [], shown_unit(label)   # 📐 the lines show the unit; rec keeps it as written
    if not x.r:
        if x.m == 0:
            shown, delta, frac, s = F(0), F(0), F(0), 0
            text = '0'
        else:
            sg = -1 if x.m < 0 else 1
            q, s, frac = _cut(abs(x.m), sig)
            shown = sg * q * F(10) ** -s
            delta = x.m - shown
            text = ('-' if sg < 0 else '') + _fmt(q, s, not frac)
        mark = '=' if not frac else '≈'
        lines.append(('%s %s %s' % (mark, text, label)).rstrip())
        rec.update(shown=text, delta=_fs(delta))
        if frac:
            lines.append('δ %s%s×10%s  (≈%s) %s' % (
                '-' if x.m < 0 else '+', _fs(frac), sup(-s), _bound(delta, delta > 0), label))
            if steps:
                lines.append('🪜 (%s)×10%s = %d + %s' % (_fs(abs(x.m)), sup(s), q, _fs(frac)))
    else:
        rho = x.r / abs(x.m) if x.m else None
        n_ok = min(sig, max(1, -_e10(rho))) if rho else sig       # 誤差半径で保証できる桁まで
        if x.m == 0:
            shown, text = F(0), '0'
        else:
            sg = -1 if x.m < 0 else 1
            q, s, _ = _cut(abs(x.m), n_ok)
            shown, text = sg * q * F(10) ** -s, ('-' if sg < 0 else '') + _fmt(q, s, False)
        lo, hi = x.m - x.r - shown, x.m + x.r - shown
        lines.append('≈ %s %s' % (text, label))
        lines.append('δ ∈ [%s, %s] %s' % (_bound(lo, False), _bound(hi, True), label))
        rec.update(shown=text, delta_lo=_fs(lo), delta_hi=_fs(hi))
    return [ln.rstrip() for ln in lines], rec


def _run_eq(e, text, reg, sig, steps):
    """左辺 = 右辺: 次元の一致（両辺とも無次元ならそれも知らせる）と、値が等しいか・どちらが大きいか。"""
    dl, dr = reg.dim_str(e.l.d), reg.dim_str(e.r.d)
    if e.l.d != e.r.d:
        raise CalcError('🧭 左辺 %s ≠ 右辺 %s' % (dl, dr))
    free = e.l.d == DIM0
    diff = e.l - e.r
    equal = (diff.m == 0) if not diff.r else (False if abs(diff.m) > diff.r else None)   # None = 範囲が重なり判定できない
    order = None if equal is None else 0 if equal else 1 if diff.m > 0 else -1             # 1: 左辺 > 右辺、-1: 左辺 < 右辺
    lines = ['🧭 左辺 %s  右辺 %s  ✅' % (dl, dr) + ('（両辺とも単位なし）' if free else '')]
    if equal:
        lines.append('✅ 左辺 = 右辺' + ('（厳密）' if not diff.r else ''))
    else:
        lines.append('❓ 誤差の範囲が重なり、等しいか判定できない' if equal is None else '≠ 左辺 %s 右辺（Δ = 左辺 − 右辺）' % '><'[order < 0])
        label = '' if free else reg.alias.get(e.l.d) or dl
        dl_ = render(Q(diff.m, diff.r, DIM0, diff.n), label, sig, steps)[0]
        mark, _, rest = dl_[0].partition(' ')
        # 差の行は符号を必ず付ける（＋ = 左辺が大きい、− = 右辺が大きい）
        dl_[0] = 'Δ ' + (mark + ' ' if mark == '≈' else '') + ('+' if diff.m > 0 else '') + rest
        lines.extend(dl_)
    if steps:
        lines.extend('🪜 ' + n for n in diff.n)
    rec = {'ok': True, 'expr': text, 'kind': 'eq', 'dim_left': dl, 'dim_right': dr, 'dimensionless': free,
           'equal': equal, 'order': order, 'diff_mid': _fs(diff.m), 'diff_rad': _fs(diff.r), 'notes': list(diff.n)}
    return lines, rec


def run(text, reg, sig=15, steps=False):
    """1 つの式を計算して (行, 辞書) を返す。入力の誤りは CalcError。"""
    x, tgt, label = evaluate(text, reg)
    if isinstance(x, Eq):
        return _run_eq(x, text, reg, sig, steps)
    if tgt is not None:
        if x.d != tgt.d:
            raise CalcError('🧭 出力の次元が合わない: 結果 %s ≠ 単位 %s' % (reg.dim_str(x.d), reg.dim_str(tgt.d)))
        v = x / tgt
        dstr = reg.dim_str(x.d)
    else:
        v, dstr = Q(x.m, x.r, DIM0, x.n), reg.dim_str(x.d)
        label = reg.alias.get(x.d) or ('' if x.d == DIM0 else dstr)
    lines, rec = render(v, label, sig, steps)
    free = x.d == DIM0
    lines.append('🧭 %s ✅' % dstr + ('（単位なし）' if free else ''))
    if steps:
        lines.extend('🪜 ' + n for n in x.n)
    rec.update(ok=True, expr=text, dim=dstr, dimensionless=free)
    if rec['exact'] and F(rec['mid']) != v.m:
        raise AssertionError('内部の不変条件: mid が値と一致しない')
    return lines, rec


# ---- 名前の単位 ------------------------------------------------------------------------------------------
# SSIS・FFSS は引数名と戻り値のキーの末尾に単位を書く（length_m, speed_mps, heat_capacity_j_per_kg_k）。
# name_unit はその並びを単位の式に読む。per の前が分子・後ろが分母。per がなければ先頭が分子・残りが分母
# （j_mol_k = J/(mol·K)）で、積など別の読みになる並びは _PRODUCT に置く。1 文字の単位（k, a, n …）は係数や個数の名前でも
# あるので、語幹に合う語があるときだけ単位として読む（spring_k は K ではない）。読めない名前は None。
_STRONG = dict(
    kg='kg', mol='mol', mm='mm', cm='cm', km='km', nm='nm', um='um', pm='pm', fm='fm', mg='mg', ug='ug', ng='ng', kt='kt',
    ms='ms', us='us', ns='ns', sec='s', mmol='mmol', umol='umol', nmol='nmol', pmol='pmol', fmol='fmol',
    hz='Hz', khz='kHz', mhz='MHz', ghz='GHz', pa='Pa', kpa='kPa', mpa='MPa', gpa='GPa', hpa='hPa', atm='atm', torr='Torr',
    mmhg='mmHg', ohm='ohm', wb='Wb', ev='eV', kev='keV', mev='MeV', gev='GeV', kj='kJ', kw='kW', mw='MW', gw='GW',
    mv='mV', kv='kV', ma='mA', ml='mL', dl='dL', ul='uL', deg='deg', rad='rad', sr='sr', angstrom='angstrom',
    cal='cal', kcal='kcal', wh='Wh', kwh='kWh', pct='pct', percent='pct', ppm='ppm', meq='mEq', amu='u',
    mps='m/s', mps2='m/s^2', bpm='1/min', yr='yr', years='yr', min='min', day='d', days='d')
_SINGLE = dict(                                   # 1 文字: (単位, 並びの先頭に立つとき語幹に要る語)
    m=('m', r'.'), s=('s', r'.'), j=('J', r'.'),
    g=('g', r'^(mass|removed|capacity|solids|glycogen|glucose|intake|nitrified|unconverted|amount|basis|in|load|biomass'
            r'|substrate|productivity|flow)$'),
    k=('K', r'^(temp\w*|t\d*|dt|cold|hot|env|environment|depression|elevation|change|wall|ambient|crit|lapse|grad|kb|kf)$'),
    a=('A', r'^(current\w*|i\d*|ext|motor|density|exchange)$'), c=('C', r'^(charge\d*|q\d*|density|coefficient|specific)$'),
    v=('V', r'^(voltage|emf|potential|overpotential|v\d*|cathode|anode|hysteresis|thevenin|source|supply|bridge|ground'
            r'|field|e|ey|amplitude|eps)$'),
    n=('N', r'^(force|load|drag|lift|tension|weight|thrust|stiffness|spring|moment|torque|motor|viscous|damping|gas|k'
            r'|coupling)$'),
    w=('W', r'^(power|delivered|loss|luminosity|dissipation|prefactor|cold|hot|work|rate|flux|solar|flow|exitance|radiance'
            r'|heat|conductance|conductivity|ua|olr|absorbed|emitted|radiogenic|specific|in|error)$'),
    f=('F', r'^(capacitance\w*|c\d*|permittivity)$'), t=('T', r'^(field|b|magneton|moment|rate)$'),
    h=('h', r'^(time|life|interval|period|duration|residence|tau|target)$'),
    l=('L', r'^(volume|vol|water|blood|plasma|output|mol|mmol|meq|mg|g|ml|conc\w*|molarity|co2|o2|ks|in|biomass|substrate'
            r'|ventilation|return|clearance|gfr|flow|aeration|gap|capacity|solubility|urea|strength|beta|c|acid|base|h|ion'
            r'|excess|slope|absorptivity)$'))
_CONC = (r'^(conc|concentration|denaturant|bicarbonate|co2|ligand|receptor|complex|inhibitor|substrate|binding|ic50|k[dim]|c0'
         r'|cl|na|plus|minus|ha|anode|cathode|synthesis|solubility)$')            # この語幹なら m は M（mol/L）
_LENGTH = r'^(pupil|length|radius|diameter|width|height|depth|thickness|distance|gap|size|step)$'
_CELSIUS = r'^(temp\w*|cold|hot|outdoor|indoor|room|evap|cond|comp|warming|metal|maximum|minimum|lapse|gas|stages)$'
_NOT_UNIT = dict(m=r'^(alpha|gamma|omega|order|magnitude|ratio|e|corr)$', s=r'^(reflectance|transmittance|mu|inn|pos|prefactor)$',
                 j=r'^(det|dt)$', ml=r'^(quantum|mu)$', deg=r'^receptor$')
_LEAD = dict.fromkeys(('yr', 'years', 'day', 'days'), r'^(age|time|tau|t|synodic|interval|life|error|per)$')
_LEAD['min'] = r'^(duration|lap|time|residence|transit)$'                          # それ以外の _min は最小値
# 1 文字だけの並びは、この表にあって語幹が合うときだけ「分子/分母」と読む（tau_m_s は τ_m [s]）
_PAIRS = {'m_s': r'^(speed|velocity|v|before|after|rate)$', 'j_k': r'.', 'j_t': r'.', 'w_k': r'.', 'v_m': r'field',
          'n_m': r'.', 'j_s': r'.', 'c_m': r'dipole', 's_m': r'conductivity', 'v_k': r'seebeck', 'k_m': r'lapse|grad',
          'a_s': r'dt', 't_s': r'rate', 'g_s': r'flow', 't_h': r'steam', 'g_l': r'biomass|substrate|ks|in', 'w_m_k': r'.',
          'n_m_a': r'.', 'n_m_s': r'.', 'n_s_m': r'.', 'g_l_h': r'.'}
_PRODUCT = {'kg_m2': 'kg*m^2', 'kg_m2_s': 'kg*m^2/s', 'kg_mps': 'kg*m/s', 'pa_s': 'Pa*s', 'j_s': 'J*s', 'ohm_m': 'ohm*m',
            'ohm_cm': 'ohm*cm', 'ohm_cm2': 'ohm*cm^2', 'c_m': 'C*m', 'n_m_a': 'N*m/A', 'n_m_s': 'N*m*s', 'n_s_m': 'N*s/m',
            'mg_h': 'mg*h', 'mmhg_s_ml': 'mmHg*s/mL', 'mmhg_min_l': 'mmHg*min/L', 'kg2_m4_s2': 'kg^2*m^4/s^2',
            'k_kg_mol': 'K*kg/mol', 's_m': 'S/m', 't_h': 't/h'}
_POW = re.compile(r'^(m|s|k|cm|mm|nm|um|km|mol|kg|rad|pa)([2-6])$')


def _name_tok(t, stem, lead, run=()):
    """名前の 1 トークンを単位に読む。読めなければ None。lead は並びの先頭、run は 2 トークン以上の並び。"""
    m = _POW.match(t)
    if m:
        if t == 'm3' and lead and stem[-1] == 'density':
            return '1/m^3'                                     # 個数密度（electron_density_m3）
        base = _name_tok(m.group(1), stem, lead)
        return base and '%s^%s' % (base, m.group(2))
    last = stem[-1]
    hit = lambda rx: any(re.search(rx, x) for x in stem)       # noqa: E731
    if t == 'mm' and not hit(_LENGTH) or t == 'nm' and hit(_CONC):
        return t[0] + 'M'                                      # 濃度（km_mm は Km [mM]、ic50_nm は nM）
    if t == 'nm' and lead and hit(r'^(moment|torque|torsion|rigidity)$'):
        return 'N*m'
    if t == 'pa' and last == 'current':
        return 'pA'
    if t in ('ms', 'ns') and hit(r'conductance|^g$'):
        return t[0] + 'S'
    if t == 'km' and lead and run or t in _LEAD and lead and not re.search(_LEAD[t], last):
        return None
    if lead and t in _NOT_UNIT and (re.search(_NOT_UNIT[t], last) or t == 's' and 'yield' in stem):
        return None
    if t in _STRONG:
        return _STRONG[t]
    if t not in _SINGLE:
        return None
    unit, noun = _SINGLE[t]
    if t == 'h' and hit(r'^(inductance\d*|mutual)$'):
        return 'H'
    if not lead:
        return unit
    if run and t == 'm':                                       # tau_m_s は τ_m [s]、g_m_s2 は g [m/s²]
        return 'm' if hit(_PAIRS['m_s']) or run[1] == 's2' else None
    if run and t == 's':
        return 'S' if hit(r'conductiv|conductance') else None
    if t == 'c' and hit(_CELSIUS) and not hit(r'^(charge\d*|q\d*|density)$'):
        return 'degC'
    if t == 'm' and (re.search(_CONC, last) or stem[0] == 'c' and len(stem) == 2):
        return 'M'
    if t == 's' and (last == 'conductance' or stem[0] == 'g' and len(stem) <= 2):
        return 'S'
    return unit if hit(noun) else None


def name_unit(name):
    """名前の末尾を単位の式に読む。戻り値は (単位の式, 語幹) か None。式は unitcalc の構文（degC と u は表にない）。"""
    t = name.lower().split('_')
    k = t.index('per') if 'per' in t[1:-1] else 0              # 名前まるごとが単位（fmol_per_ml, mmol_per_l）
    whole = k and all(x in _STRONG for x in t[:k]) and all(x in _STRONG or x in _SINGLE or _POW.match(x) for x in t[k + 1:])
    for i in range(0 if whole else 1, len(t)):                 # 語幹を 1 語以上残し、長い並びから試す
        stem, run = t[:i] or [''], t[i:]
        k = run.index('per') if 'per' in run else len(run)
        num, den, bare = run[:k], run[k + 1:], k == len(run)
        if (not stem[-1] and i) or (not bare and not den) or 'per' in den:
            continue
        key = '_'.join(run)
        if len(run) == 1 and run[0] in _SINGLE and not any(len(x) > 1 or x in 'tivqcebglxyzr' for x in stem):
            continue                                           # n_k, m_a のような 1 文字どうしは単位と読まない
        if bare and len(run) > 1 and all(x in _SINGLE for x in run) and not (
                key in _PAIRS and any(re.search(_PAIRS[key], x) for x in stem)):
            continue
        if bare and key not in _PRODUCT and (any(x in ('mps', 'mps2') for x in run[1:])
                                             or any('_'.join(run[j:]) in _PRODUCT for j in range(1, len(run)))):
            continue                                           # v_cm_mps は v_cm [m/s]、i_cm_kg_m2 は I_cm [kg·m²]
        us = [_name_tok(x, stem, j == 0 and not (bare and key in _PAIRS), run[1:] and run) for j, x in enumerate(num)]
        ds = [_name_tok(x, stem + ['per'], False) for x in den]
        if None in us or None in ds:
            continue
        if bare and key in _PRODUCT:
            return _PRODUCT[key], '_'.join(stem)
        if bare and key == 'n_m':
            us = ['N*m'] if re.search(r'moment|torque', stem[-1]) else ['N/m']
        elif bare:
            us, ds = us[:1], us[1:]
        if stem[-1] == '1' and len(run) == 1:
            us, ds = [], us                                    # wavenumber_1_m は 1/m
        expr = '*'.join(us) or '1'
        if ds:
            expr += '/' + (ds[0] if len(ds) == 1 else '(%s)' % '*'.join(ds))
        return expr, '_'.join(stem)
    return None


def unit_of(expr, reg):
    """名前から読んだ単位の式を量にする。degC は差としては K と同じなので K で読む（原点のずれは call が引く）。"""
    return evaluate(expr.replace('degC', 'K'), reg)[0]


def _names_in(path):
    """Python ソース 1 つを AST で読み（import しない）、関数ごとの (関数名, 引数名と戻り値の辞書のキー) を返す。"""
    import ast
    with open(path, encoding='utf-8') as f:
        tree = ast.parse(f.read())
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        names = {x.arg for x in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs}
        for node in ast.walk(fn):
            if isinstance(node, ast.Dict):
                names.update(k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str))
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'dict':
                names.update(kw.arg for kw in node.keywords if kw.arg)
        yield fn.name, names


def _head(root):
    """フォルダの git の HEAD（40 桁）。git の管理下でなければ None。どの時点を数えたかを残すために読む。"""
    import os
    try:
        with open(os.path.join(root, '.git', 'HEAD'), encoding='ascii') as f:
            head = f.read().strip()
        if not head.startswith('ref: '):
            return head
        ref = head[5:]
        if os.path.exists(os.path.join(root, '.git', ref)):
            with open(os.path.join(root, '.git', ref), encoding='ascii') as f:
                return f.read().strip()
        with open(os.path.join(root, '.git', 'packed-refs'), encoding='ascii') as f:
            return next((ln.split()[0] for ln in f if ln.strip().endswith(' ' + ref)), None)
    except OSError:
        return None


def survey(sources, reg):
    """使われている単位を数える。sources は {ラベル: フォルダ}。vendor・tests は読まない（他所の写しと検査のため）。

    単位ごとに、名前の数（ラベル別・重複なし）、SI 基本単位での次元、SI に対する倍率（1 なら SI 基本単位の組み合わせ
    そのもの）を返す。並びは SI 基本単位 → すべてのラベルで使われている単位 → 名前の数の多い順。"""
    import os
    seen, info = {}, {}
    for label, root in sources.items():
        files = funcs = 0
        names = set()
        for folder, dirs, fs in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in ('vendor', 'tests', 'node_modules') and not d.startswith('.'))
            for f in sorted(fs):
                if not f.endswith('.py') or f.startswith('test_'):
                    continue
                try:
                    found = list(_names_in(os.path.join(folder, f)))
                except (SyntaxError, UnicodeDecodeError, RecursionError):
                    continue
                files += 1
                funcs += len(found)
                for _fn, ns in found:
                    names |= ns
        hit = {n: name_unit(n) for n in names}
        for n, h in hit.items():
            if h:
                seen.setdefault(h[0], {}).setdefault(label, set()).add(n)
        info[label] = {'commit': _head(root), 'files': files, 'functions': funcs, 'names': len(names),
                       'with_unit': sum(1 for h in hit.values() if h)}
    rows = []
    for unit, by in seen.items():
        row = {'unit': unit, 'dim': None, 'factor': None, 'names': sum(len(v) for v in by.values())}
        try:
            q = unit_of(unit, reg)
            row['dim'], row['factor'] = reg.dim_str(q.d), _fs(q.m) if not q.r else '≈' + _bound(q.m, True)
        except CalcError:
            pass                                               # 表にない単位（u など）。dim が None のまま残る
        row.update({label: len(by.get(label, ())) for label in sources})
        row['examples'] = ' '.join(sorted(set().union(*by.values()))[:3])
        rows.append(row)
    base = {b: i for i, b in enumerate(('m', 'kg', 's', 'A', 'K', 'mol', 'cd'))}
    rows.sort(key=lambda r: (base.get(r['unit'], 9), -sum(1 for label in sources if r[label]), r['factor'] != '1',
                             -r['names'], r['unit']))
    return {'sources': info, 'units': rows}


# ---- 関数を単位つきで呼ぶ ----------------------------------------------------------------------------------
def _argument(name, text, reg, like=None):
    """引数 1 つ。名前に単位があれば、式をその単位へ厳密に換算してから float にする（次元が違えば止まる）。

    like は関数側の既定値。既定値が整数で換算後も整数なら int のまま渡す（整数で数えるモデルを float にしない）。"""
    def number(v):
        return int(v) if isinstance(like, int) and not isinstance(like, bool) and v.denominator == 1 else float(v)

    hit = name_unit(name)
    if text in ('true', 'false'):
        return text == 'true'
    try:
        x, tgt, _ = evaluate(text, reg)
    except CalcError:
        if hit:
            raise
        return text                                            # 単位のない引数の文字（mode=open など）はそのまま渡す
    if isinstance(x, Eq) or tgt is not None:
        raise CalcError('%s: 引数は量で書く（= や -> は使えない）' % name)
    if not hit:
        if x.d != DIM0:
            raise CalcError('🧭 %s は単位のない引数（%s が付いている）' % (name, reg.dim_str(x.d)))
        return int(x.m) if x.m.denominator == 1 and not x.r and re.fullmatch(r'\s*-?\d+\s*', text) else number(x.m)
    unit = unit_of(hit[0], reg)
    if re.fullmatch(r'[\d\s.eE+*/()^-]+', text):
        return number(x.m)                                     # 数だけなら、名前の単位での値として読む（angle_deg=30）
    if x.d != unit.d:
        raise CalcError('🧭 %s: %s ≠ %s（%s）' % (name, reg.dim_str(x.d), reg.dim_str(unit.d), hit[0]))
    if hit[0] == 'degC':
        x = x - reg.t['T_0'][0]                                # K で書いた温度から 0 °C の定義値を引く
    return number((x / unit).m)


def call(fn, args, reg):
    """関数を単位つきで呼ぶ。args は {引数名: 式の文字列}。戻り値は (行, 辞書)。

    引数は名前の単位（length_m なら m）へ厳密に換算して float で渡す。戻り値（辞書か数）には名前の単位を付け、
    SI 基本単位での次元と、SI での値を添える。関数の中は float の計算なので、結果は ≈ で出す（δ は出せない）。"""
    import inspect
    like = {k: p.default for k, p in inspect.signature(fn).parameters.items()}
    kw = {k: _argument(k, v, reg, like.get(k)) for k, v in args.items()}
    try:
        out = fn(**kw)
    except Exception as e:                                     # noqa: BLE001  呼んだ先の失敗は入力の誤りとして返す
        raise CalcError('%s: %s: %s' % (fn.__name__, type(e).__name__, e)) from None

    def flat(key, val):                                        # 入れ子の辞書は 親.子 の名前で 1 行ずつ
        if isinstance(val, dict) and val and all(isinstance(k, str) for k in val):
            for k, v in val.items():
                yield from flat('%s.%s' % (key, k) if key else k, v)
        else:
            yield key, val
    lines = ['▸ %s(%s)' % (fn.__name__, ', '.join('%s=%s' % (k, v) for k, v in kw.items()))]
    rows = []
    doc = re.search(r'\[([^\]\n]{1,24})\]', (fn.__doc__ or '').split('\n')[0])   # 数を返す関数は docstring の [J/mol]
    for key, val in (flat('', out) if isinstance(out, dict) and out else [(fn.__name__, out)]):
        hit = next((h for h in map(name_unit, reversed(key.split('.'))) if h), None)   # 子に単位がなければ親の名前（stages_c.out）
        hit = hit or (doc and not isinstance(out, dict) and (doc.group(1), key))
        row = {'name': key, 'value': val, 'unit': None, 'dim': None, 'si': None}
        nums = val if isinstance(val, (list, tuple)) else [val]
        real = bool(nums) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in nums)
        if hit and real:
            try:
                unit = unit_of(hit[0], reg)
                row.update(unit=hit[0], dim=reg.dim_str(unit.d))
                if hit[0] == 'degC':
                    row['si'] = [v + 273.15 for v in nums]
                elif unit.m != 1:
                    row['si'] = [v * float(unit.m) for v in nums]
            except CalcError:
                row['unit'] = hit[0]                           # 表にない単位は名前だけ添える
        shown = ', '.join('%.12g' % v for v in nums[:6]) + (' …（%d 個）' % len(nums) if len(nums) > 6 else '') if real else repr(val)[:60]
        text = '  %s %s %s' % (key, '≈' if real and any(isinstance(v, float) for v in nums) else '=', shown)
        if row['unit']:
            text += ' ' + row['unit']
        if row['si']:
            text += '  = %s SI' % ', '.join('%.12g' % v for v in row['si'][:6])
            row['si'] = row['si'] if isinstance(val, (list, tuple)) else row['si'][0]
        if row['dim']:
            text += '  🧭 %s' % row['dim']
        lines.append(text)
        rows.append(row)
    return lines, {'ok': True, 'call': fn.__name__, 'args': kw, 'results': rows}


def _load(spec, paths):
    """'モジュール:関数'（関数を省けばモジュール）を読み込む。

    指定した paths の先頭の所有元を優先する。OLNM_CHECKOUTS からの自動探索は
    一意の所有元だけを採用し、既に読み込んだモジュールの所有元も照合する。"""
    import importlib
    import os
    from pathlib import Path

    mod, _, name = spec.partition(':')
    parts = mod.split('.')
    top, home = parts[0], os.environ.get('OLNM_CHECKOUTS')
    paths = list(dict.fromkeys(os.fspath(p) for p in paths))

    def owner(path):
        root = Path(path).resolve()
        if (root / top / '__init__.py').is_file() or (root / (top + '.py')).is_file():
            return root
        return None

    selected = next((root for path in paths if (root := owner(path)) is not None), None)
    if selected is None and home and os.path.isdir(home):
        owners = list(dict.fromkeys(root for entry in sorted(os.listdir(home))
                                   if (root := owner(Path(home) / entry)) is not None))
        if len(owners) > 1:
            raise CalcError('所有checkoutが複数: %s（--path で指定: %s）' % (mod, ', '.join(map(str, owners))))
        if owners:
            selected = owners[0]
            paths.append(str(selected))

    def verify_origin(module):
        if selected is None:
            return
        source = getattr(module, '__file__', None)
        origin = Path(source).resolve() if isinstance(source, (str, os.PathLike)) else None
        if (origin is None or not origin.is_relative_to(selected)
                or not (origin == selected / (top + '.py') or origin.is_relative_to(selected / top))):
            raise CalcError('読み込んだモジュールの所有checkoutが指定と異なる: %s（%s）' % (mod, selected))

    # Check every cached parent/module before import; never evict or replace it.
    cached_names = ['.'.join(parts[:i]) for i in range(1, len(parts) + 1)]
    for key in cached_names:
        if key in sys.modules:
            verify_origin(sys.modules[key])

    # Explicit search order remains authoritative, including paths already present.
    paths = list(dict.fromkeys(paths))
    sys.path[:] = paths + [p for p in sys.path if p not in paths]
    try:
        m = importlib.import_module(mod)
        for key in cached_names:
            if key in sys.modules:
                verify_origin(sys.modules[key])
        return getattr(m, name) if name else m
    except (ImportError, AttributeError) as e:
        raise CalcError('読み込めない: %s（%s）' % (spec, e)) from None


def sweep(pkg, reg, limit=10.0):
    """パッケージの公開関数のうち、全引数に既定値があるものを総当たりで呼ぶ（工房がどこまで届くかの実測）。

    関数ごとに 2 回呼ぶ。1 回目は既定値のまま。2 回目は、名前に単位のある数の引数をすべて SI 基本単位の式
    （既定値 × 倍率の厳密な分数）に書き直し、call と同じ換算を通す。戻り値が 1 回目と違えば different に残す。
    1 回の呼び出しは limit 秒まで（時間切れと例外は failed に残し、合格には数えない）。標準入力は空にして呼ぶ
    （入力を待つ関数で止まらないように）。"""
    import importlib
    import inspect
    import os
    import pkgutil
    import signal

    def timed(f):
        if not hasattr(signal, 'setitimer'):
            return f()
        old = signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('%g 秒を超えた' % limit)))
        signal.setitimer(signal.ITIMER_REAL, limit)
        try:
            return f()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, old)

    stat = dict(modules=0, functions=0, called=0, with_unit=0, si_functions=0, si_args=0, same=0)
    failed, different, units = [], [], set()
    stdin, sys.stdin = sys.stdin, open(os.devnull, encoding='utf-8')
    try:
        _sweep(pkg, reg, timed, stat, failed, different, units)
    finally:
        sys.stdin.close()
        sys.stdin = stdin
    stat.update(units=len(units), failed=failed, different=different)
    return stat


def _sweep(pkg, reg, timed, stat, failed, different, units):
    import importlib
    import inspect
    import pkgutil
    for info in sorted(pkgutil.iter_modules(pkg.__path__), key=lambda m: m.name):
        if info.name.startswith('_'):
            continue
        try:
            mod = importlib.import_module(pkg.__name__ + '.' + info.name)
        except Exception as e:                                 # noqa: BLE001  他所のコードの失敗は記録して次へ
            failed.append([info.name, 'import: %r' % e])
            continue
        stat['modules'] += 1
        for name, fn in sorted(vars(mod).items()):
            if name.startswith('_') or name == 'main' or not inspect.isfunction(fn) or fn.__module__ != mod.__name__:
                continue
            ps = list(inspect.signature(fn).parameters.values())
            if not ps or any(p.default is p.empty or p.kind not in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY) for p in ps):
                continue
            stat['functions'] += 1
            where, args = '%s:%s' % (info.name, name), {}
            for p in ps:
                hit = name_unit(p.name)
                if not hit or isinstance(p.default, bool) or not isinstance(p.default, (int, float)) or p.default != p.default \
                        or p.default in (float('inf'), float('-inf')):
                    continue
                try:
                    unit = unit_of(hit[0], reg)
                except CalcError:
                    continue
                if unit.r or unit.d == DIM0:
                    continue                                   # deg・rad・pct は次元がないので書き直さない
                v = F(p.default) * unit.m + (reg.t['T_0'][0].m if hit[0] == 'degC' else 0)
                args[p.name] = '(%d/%d) %s' % (v.numerator, v.denominator, reg.dim_str(unit.d))
                units.add(hit[0])
            try:
                rec = timed(lambda: call(fn, {}, reg))[1]
                stat['called'] += 1
                got = [r['unit'] for r in rec['results'] if r['dim']]
                stat['with_unit'] += bool(got)
                units.update(got)
                if args:
                    base = timed(fn)
                    like = {p.name: p.default for p in ps}
                    out = timed(lambda: fn(**{k: _argument(k, v, reg, like[k]) for k, v in args.items()}))
                    stat['si_functions'] += 1
                    stat['si_args'] += len(args)
                    if repr(out) == repr(base):
                        stat['same'] += 1
                    else:
                        different.append(where)
            except (Exception, SystemExit) as e:               # noqa: BLE001
                failed.append([where, '%s: %s' % (type(e).__name__, str(e)[:80])])


# ==== 速さの目安（--benchmark）
# unitcalc の速さの目安。標準ライブラリのみ。時間の閾値は置かない（機械の負荷で変わる小規模測定）。
#
#   python research/unitcalc.py --benchmark   # 表（stderr）と生サンプル（JSON）を出す
# 各項目はウォームアップ後 7 回の中央値（1 回あたりの ns）。次元の積は、ビット詰め（d_mul）と
# 「スロットごとに取り出して足して詰め直す」素直な書き方（ref）を同じ入力で比べる。


def _bench(name, fn, n, reps=7):
    fn()
    samples = []
    for _ in range(reps):
        t = time.perf_counter_ns()
        for _ in range(n):
            fn()
        samples.append((time.perf_counter_ns() - t) / n)
    return {'name': name, 'ns_median': round(statistics.median(samples), 1), 'samples_ns': [round(x, 1) for x in samples]}


def benchmark():
    reg = Reg()
    a, b = reg.dim(kg=1, m=2, s=-2), reg.dim(s=-1, A=-1)
    m3 = Q(F(3), Z, reg.dim(m=1))
    m7 = Q(F(7, 3), Z, reg.dim(m=1))
    two = Q(F(2))
    ref = lambda x, y: d_pack([p + q for p, q in zip(d_unpack(x), d_unpack(y))])   # noqa: E731
    assert ref(a, b) == d_mul(a, b)
    rows = [
        _bench('d_mul（ビット詰め）', lambda: d_mul(a, b), 200000),
        _bench('d_mul（ref: 取り出して足して詰め直す）', lambda: ref(a, b), 20000),
        _bench('Q + Q（厳密）', lambda: m3 + m7, 100000),
        _bench('Q * Q（厳密、次元も掛ける）', lambda: m3 * m7, 100000),
        _bench('Q / Q（厳密）', lambda: m3 / m7, 100000),
        _bench('√2（64 ビットの誤差球）', lambda: _root(two, 2), 20000),
        _bench("run('3 kW * 2 h -> kWh')（構文・計算・表示）", lambda: run('3 kW * 2 h -> kWh', reg), 5000),
        _bench("run('10 J / 3 s -> W')（余りの δ つき）", lambda: run('10 J / 3 s -> W', reg), 5000),
    ]
    print(json.dumps({'python': platform.python_version(), 'machine': platform.machine(), 'system': platform.system(),
                      'rows': rows}, ensure_ascii=False))
    for r in rows:
        print('%-52s %10.0f ns/op' % (r['name'], r['ns_median']), file=sys.stderr)


def _name_line(name, reg):
    hit = name_unit(name)
    if not hit:
        raise CalcError('🏷 %s: 末尾に単位がない' % name)
    try:
        dim = reg.dim_str(unit_of(hit[0], reg).d)
    except CalcError:
        dim = None                                             # 読めたが表にない単位（u など）
    rec = {'ok': True, 'name': name, 'stem': hit[1], 'unit': hit[0], 'dim': dim}
    return ['🏷 %s → %s  🧭 %s' % (name, hit[0], dim or '表にない単位')], rec


def answer(text, digits=15, steps=False):
    """1 つの入力に答える。ブラウザ（Pyodide）や Node から、main を通さず関数名で呼ぶための入口。

    末尾に単位のある名前（length_m）なら 🏷 単位と次元、それ以外は式として計算する（R_gas のような表の名前は式）。
    例外は出さず、誤りは {'ok': False, 'error': …} で返す。戻り値は JSON にできる辞書で、'lines' が表示の行。"""
    expr = text.strip() if isinstance(text, str) else ''
    try:
        if not isinstance(text, str):
            raise CalcError('text は文字列が必要')
        if type(digits) is not int or not 1 <= digits <= 1000:
            raise CalcError('digits は 1..1000 の整数が必要')
        if type(steps) is not bool:
            raise CalcError('steps は真偽値が必要')
        text = expr
        if not text:
            raise CalcError('式がない')
        reg = Reg()
        named = re.fullmatch(r'[^\W\d]\w*', text) and name_unit(text)
        try:
            named = named and not reg.unit(text)
        except UnitError:
            pass
        lines, rec = _name_line(text, reg) if named else run(text, reg, digits, steps)
    except CalcError as e:
        lines, rec = ['❌ %s' % e], {'ok': False, 'expr': expr, 'error': str(e)}
    return {**rec, 'lines': lines}



def review_equation(value):
    """Validate a restricted, exact equation and the examples of that same equation.

    The author provides scope and symbols, never an asserted verification
    result. For symbolic laws/definitions the exact substitutions and
    dimensions are checked; finite cases are not a proof of a physical law.
    """
    required = {"title", "condition", "source", "equation", "symbols", "examples"}
    if not isinstance(value, dict) or set(value) != required:
        raise ValueError("title・condition・source・equation・symbols・examples が必要")
    for key in ("title", "condition", "source", "equation"):
        if not isinstance(value[key], str) or not value[key].strip() or len(value[key]) > 1024:
            raise ValueError(f"{key} は1〜1024文字")
    source = urllib.parse.urlsplit(value["source"])
    if source.scheme != "https" or not source.hostname or source.username or source.password:
        raise ValueError("source は HTTPS の参照先")
    symbols, examples = value["symbols"], value["examples"]
    if not isinstance(symbols, list) or len(symbols) > 6 or not isinstance(examples, list) or len(examples) > 8:
        raise ValueError("symbols は6件以内、examples は8件以内")
    specs = {}
    for row in symbols:
        if not isinstance(row, dict) or not {"symbol", "label", "unit"} <= set(row) <= {"symbol", "label", "unit", "minimum", "exclusive"}:
            raise ValueError("symbol・label・unit が必要")
        symbol, label, unit = (row[k] for k in ("symbol", "label", "unit"))
        if not isinstance(symbol, str) or not re.fullmatch(r"[A-Za-z]", symbol) or symbol in specs:
            raise ValueError("記号は重複しない英字1文字")
        if not isinstance(label, str) or not label.strip() or not isinstance(unit, str) or not unit.strip():
            raise ValueError("記号の意味と単位が必要（無次元は 1）")
        unit_tokens = tokenize(unit)
        # A unit is a provider-recognized unit expression, not a second equation.
        if not unit_tokens or any(k == "o" and t not in {"*", "/", "^", "-", "+", "(", ")"} for k,t in unit_tokens):
            raise ValueError("単位の記法が不正")
        q, target, _ = evaluate(unit, Reg())
        if not isinstance(q, Q) or target is not None or q.r or q.m <= 0:
            raise ValueError("単位は正の厳密な量")
        minimum = row.get("minimum")
        exclusive = row.get("exclusive", False)
        if type(exclusive) is not bool or (minimum is None and exclusive):
            raise ValueError("下限の排他指定が不正")
        if minimum is not None:
            if not isinstance(minimum, str) or not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", minimum) or len(minimum) > 100:
                raise ValueError("最小値は引用した有限小数")
            F(minimum)
        specs[symbol] = row
    tokens = tokenize(value["equation"])
    if sum(t == "=" for _,t in tokens) != 1 or any(k == "o" and t not in {"=", "+", "-", "*", "/", "^", "(", ")"} for k,t in tokens):
        raise ValueError("1つの等式（+ - * / ^ と括弧）を指定")
    used = {t for k,t in tokens if k == "i" and t in specs}
    if used != set(specs):
        raise ValueError("式と記号一覧の記号が一致しない")
    # Explicit * avoids the unit parser's implicit-quantity syntax differing
    # from presentation notation (each side uses the same token stream).
    if any(a[0] in ("n", "i") and b[0] in ("n", "i") for a,b in zip(tokens,tokens[1:])):
        raise ValueError("掛け算は * を明示")
    if specs and not 2 <= len(examples) <= 8:
        raise ValueError("記号がある式は異なる2件以上の前提付き検算が必要")
    if not specs and examples:
        raise ValueError("単位の恒等式は examples[0] とする")
    cases = []
    seen = set()
    for item in examples if specs else [None]:
        if item is not None:
            if not isinstance(item, dict) or set(item) != {"label", "premise", "values"}:
                raise ValueError("例には label・premise・values が必要")
            if any(not isinstance(item[k], str) or not item[k].strip() for k in ("label", "premise")) or not isinstance(item["values"], dict):
                raise ValueError("例の名称・前提・値が必要")
            vals = item["values"]
            if set(vals) != set(specs):
                raise ValueError("例で全記号の値を指定")
            exact = []
            for symbol in specs:
                v = vals[symbol]
                if not isinstance(v, str) or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", v) or len(v) > 100:
                    raise ValueError("例の値は引用した数値リテラル")
                number = F(v)
                row = specs[symbol]
                if row.get("minimum") is not None:
                    low = F(row["minimum"])
                    if number < low or (number == low and row.get("exclusive", False)):
                        raise ValueError("例の値が記号の定義域を外れる")
                exact.append(number)
            if tuple(exact) in seen:
                raise ValueError("同一の値を繰り返さない")
            seen.add(tuple(exact))
            bound = {symbol: (f"({vals[symbol]})" if row["unit"] == "1" else f"({vals[symbol]}*({row['unit']}))")
                     for symbol,row in specs.items()}
        else:
            bound = {}
        expression = " ".join(bound.get(t,t) if k == "i" else t for k,t in tokens)
        check = answer(expression)
        if not (check.get("ok") and check.get("kind") == "eq" and check.get("equal") is True
                and check.get("diff_mid") == "0" and check.get("diff_rad") == "0"):
            raise ValueError("左右の値・次元が厳密に一致しない、または判定不能")
        cases.append((item, expression, check["dim_left"]))
    if len({d for _,_,d in cases}) != 1:
        raise ValueError("検算ごとの次元が一致しない")
    return tokens, specs, cases


def review_calculation_examples(examples):
    """Check an authored calculator example as an exact result, rounded
    presentation, interval, equality, deliberate rejection or unit name.
    Never render an unchecked example as a successful calculation.
    """
    if not isinstance(examples, list) or not 1 <= len(examples) <= 32:
        raise ValueError("例は1〜32件")
    reviewed = []
    for row in examples:
        if not isinstance(row, dict) or set(row) != {"label", "premise", "expression", "expect"}:
            raise ValueError("例には label・premise・expression・expect が必要")
        if any(not isinstance(v, str) or not v.strip() or len(v) > 1024 for v in row.values()):
            raise ValueError("例の名称・前提・式・期待値が必要")
        result = answer(row["expression"])
        if result.get("ok") is False:
            kind = "rejected"
        elif result.get("kind") == "eq":
            kind = "equality" if result.get("equal") is True and result.get("diff_rad") == "0" else "unresolved"
        elif "name" in result:
            kind = "name"
        elif result.get("exact") is False:
            kind = "interval"
        elif result.get("exact") is True:
            kind = "exact" if result.get("delta") == "0" else "rounded"
        else:
            kind = "unresolved"
        if kind == "unresolved" or kind != row["expect"]:
            raise ValueError("例の期待結果と実際の判定が一致しない: " + row["label"])
        reviewed.append((row, kind, result))
    return reviewed


def _main_survey(args):
    sources = {}
    for x in args:
        label, _, root = x.rpartition('=')
        sources[label or root.rstrip('/').rsplit('/', 1)[-1]] = root
    if not sources:
        print('❌ フォルダがない')
        return 66
    res = survey(sources, Reg())
    print(json.dumps(res, ensure_ascii=False))
    labels = list(sources)
    print('%-22s %-24s %s' % ('単位', '🧭 SI 基本単位', ' '.join('%6s' % x[:6] for x in labels)), file=sys.stderr)
    for r in res['units']:
        print('%-22s %-24s %s' % (r['unit'], r['dim'] or '（表にない）', ' '.join('%6d' % r[x] for x in labels)), file=sys.stderr)
    return 0


def main(argv=None, stdin=None):
    ap = argparse.ArgumentParser(description='単位付きの厳密計算（式は引用符で囲む）')
    ap.add_argument('expr', nargs='*')
    ap.add_argument('--dim', action='append', default=[], metavar='NAME', help='基本次元を足す（個数・金額など）')
    ap.add_argument('-D', '--define', action='append', default=[], metavar='NAME=式', help="単位を足す 例: -D 'dozen=12 item'")
    ap.add_argument('--digits', type=int, default=15, help='表示の有効桁（既定 15）')
    ap.add_argument('--bits', type=int, default=64, help='根の有効ビット（既定 64）')
    ap.add_argument('--steps', action='store_true', help='近似の途中式を出す')
    ap.add_argument('--json', action='store_true', help='1 式 1 行の JSON')
    ap.add_argument('--benchmark', action='store_true', help='⏱ 速さの目安（JSON、表は stderr）')
    ap.add_argument('--names', action='store_true', help='🏷 引数を名前として読み、末尾の単位と次元を出す 例: --names length_m')
    ap.add_argument('--call', metavar='MODULE:FUNC', help="🧪 関数を単位つきで呼ぶ。引数は 名前=式 例: --call m:f 'length_m=50 cm'")
    ap.add_argument('--sweep', metavar='PACKAGE', help='🧹 パッケージの関数を総当たりで、既定値と SI 基本単位の引数で呼び比べる（JSON）')
    ap.add_argument('--path', action='append', default=[], metavar='DIR', help='--call・--sweep の import の探索先（複数可）')
    ap.add_argument('--survey', action='store_true', help='🔎 引数を [ラベル=]フォルダ として読み、使われている単位を数える（JSON、表は stderr）')
    a = ap.parse_args(argv)
    if a.benchmark:
        benchmark()
        return 0
    if a.survey:
        return _main_survey(a.expr)
    global PREC
    previous_prec = PREC
    PREC = a.bits
    try:
        reg, code = Reg(), 0
        try:
            if not 1 <= a.digits <= 1000 or not 1 <= a.bits <= 4096:
                raise CalcError("digits は 1..1000、bits は 1..4096 が必要")
            for name in a.dim:
                reg.add_dim(name)
            for d in a.define:
                name, _, text = d.partition('=')
                x, tgt, _l = evaluate(text, reg)
                if isinstance(x, Eq):
                    raise CalcError("単位定義には量が必要（等式は使用できない）")
                if tgt is not None and x.d != tgt.d:
                    raise CalcError("単位定義の出力次元が合わない")
                reg.define(name.strip(), x)
        except CalcError as e:
            print(json.dumps({'ok': False, 'error': str(e)}, ensure_ascii=False) if a.json else '❌ %s' % e)
            return 65
        if a.sweep:
            try:
                res = sweep(_load(a.sweep, a.path), reg)
            except CalcError as e:
                print('❌ %s' % e)
                return 65
            print(json.dumps(res, ensure_ascii=False))
            return 70 if res['different'] else 0
        if a.call:
            exprs = ['%s %s' % (a.call, ' '.join(a.expr))]
        elif a.names:
            exprs = list(a.expr)
        else:
            exprs = [' '.join(a.expr).strip()] if a.expr else [ln.strip() for ln in (stdin or sys.stdin) if ln.strip() and not ln.lstrip().startswith('#')]
        exprs = [e for e in exprs if e]
        if not exprs:
            print('❌ 式がない')
            return 66
        for text in exprs:
            try:
                if a.call:
                    bad = [x for x in a.expr if '=' not in x]
                    if bad:
                        raise CalcError('引数は 名前=式 で書く: %s' % bad[0])
                    lines, rec = call(_load(a.call, a.path), dict(x.split('=', 1) for x in a.expr), reg)
                elif a.names:
                    lines, rec = _name_line(text, reg)
                else:
                    lines, rec = run(text, reg, a.digits, a.steps)
            except CalcError as e:
                lines, rec, code = ['❌ %s' % e], {'ok': False, 'expr': text, 'error': str(e)}, 65
            except AssertionError as e:
                lines, rec, code = ['💥 %s' % e], {'ok': False, 'expr': text, 'error': str(e)}, 70
            if a.json:
                print(json.dumps(rec, ensure_ascii=False))
            else:
                if not a.expr and not a.call:
                    print('▸ %s' % text)
                print('\n'.join(lines))
        return code
    finally:
        PREC = previous_prec


if __name__ == '__main__':
    sys.exit(main())
