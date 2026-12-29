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
  python research/unitcalc.py --names specific_heat_capacity_joules_per_kilogram_per_kelvin         # 🏷 名前 → 単位と SI 基本単位の次元
  python research/unitcalc.py --path ../SciSeqInfSuites --call ssislib.acoustic_pipe_reference:acoustic_pipe_harmonics 'length_m=50 cm'
  python research/unitcalc.py --survey SSIS=../SciSeqInfSuites FFSS=../FluidFullSpeedSimulation   # 🔎 使われている単位
  python research/unitcalc.py --path ../SciSeqInfSuites --sweep ssislib  # 🧹 全関数を既定値と SI 基本単位で呼び比べる
  olnm aoi research.unitcalc --call ssislib.acoustic_pipe_reference:acoustic_pipe_harmonics 'length_m=50 cm'   # OLNM_CHECKOUTS から探す

終了コード（docs/propositions.md の 64 以上＝システム側の失敗に合わせる）:
  0 = 計算できた（近似の δ は出力に出る。終了コードでは区別しない）
  65 = 入力の誤り（構文・未知の単位・次元違反・0 での割り算など）  66 = 式がない  70 = 内部の不変条件が破れた
"""
import argparse
import copy
import difflib
import functools
import json
import math
import platform
import re
import statistics
import sys
import time
import unicodedata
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
    """単位として読めない名前。name は読めなかった綴り、hints は代わりに書ける形（answer が 1 つずつ確かめて返す）。"""

    def __init__(self, text, name='', hints=()):
        CalcError.__init__(self, text)
        self.name, self.hints = name, tuple(hints)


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
        if p < 0 and not x.m:
            raise ZeroDivisionError('0 で割る')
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


def _pi(sh=None):
    """π の誤差球。Machin の式 16·atan(1/5) − 4·atan(1/239) を整数の割り算だけで足し、切り捨てた分を半径に数える。"""
    sh = sh or PREC + 16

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


# ---- 指数・対数・三角関数（誤差球。float は使わない） ---------------------------------------------------------
def _trim(x, bits):
    """中心を有効 bits ビットに切り、切った分を半径に足す（続く計算で分母が膨らまないように）。半径は外向きに丸める。"""
    def cut(v, n, up):
        if not v:
            return v
        sh = n - (abs(v.numerator).bit_length() - v.denominator.bit_length())
        whole = (v * F(2) ** sh).__floor__()
        return F(whole + up) * F(2) ** -sh
    m = cut(x.m, bits, 0)
    return Q(m, cut(x.r + abs(x.m - m), 16, 1), x.d, x.n)


def _series(x, terms, bits):
    """Σ terms[k]·x^k を Horner の順に、誤差球のまま足す。"""
    total = Q(terms[-1])
    for c in reversed(terms[:-1]):
        total = _trim(total * x + c, bits)
    return total


def _bare(x, name):
    if x.d != DIM0:
        raise CalcError('🧭 %s の中は単位のない数だけ（比にするか、-> で単位をそろえて割る）' % name)
    return Q(x.m, x.r)


def _exp(x):
    """e^x。x を 2^k で割って小さくし、級数（剰余 ≤ 2|t|^N/N!）のあと k 回 2 乗する。"""
    x = _bare(x, 'exp')
    if abs(x.m) + x.r > 2000:
        raise DomainError('exp の中が大きすぎる（±2000 まで）')
    if not x.m and not x.r:
        return Q(F(1))
    k = max(0, 4 + math.ceil(abs(x.m) + x.r).bit_length())
    bits, n = PREC + 32 + k, 1
    t = _trim(x / (1 << k), bits)
    top = abs(t.m) + t.r
    while 2 * top ** n * F(2) ** bits > math.factorial(n):
        n += 1
    y = _series(t, [F(1, math.factorial(i)) for i in range(n)], bits)
    y.r += 2 * top ** n / math.factorial(n)
    for _ in range(k):
        y = _trim(y * y, bits)
    return Q(y.m, y.r, DIM0, ('exp: (x/2^%d) の級数 %d 項を足し、%d 回 2 乗した（剰余は δ に含む）' % (k, n, k),))


def _atanh2(z, bits):
    """2·atanh(z) = ln((1+z)/(1−z))（|z| < 1/2）。剰余 ≤ 4|z|^(2n+1)。"""
    top, n = abs(z.m) + z.r, 1
    while 4 * top ** (2 * n + 1) * F(2) ** bits > 1:
        n += 1
    y = z * 2 * _series(_trim(z * z, bits), [F(1, 2 * i + 1) for i in range(n)], bits)
    y.r += 4 * top ** (2 * n + 1)
    return y


def _ln(x):
    """自然対数。x = f·2^e（f は 1 の近く）に分け、ln x = 2·atanh((f−1)/(f+1)) + e·ln 2。"""
    x = _bare(x, 'ln')
    if x.m - x.r <= 0:
        raise DomainError('ln・log10・log2 の中は正の数だけ')
    if x.m == 1 and not x.r:
        return Q(F(0))
    bits = PREC + 32
    e = x.m.numerator.bit_length() - x.m.denominator.bit_length()
    f = _trim(x / F(2) ** e, bits)
    if f.m > F(4, 3):
        e, f = e + 1, f / 2
    y = _atanh2((f - 1) / (f + 1), bits) + _atanh2(Q(F(1, 3)), bits) * e
    y = _trim(y, bits)
    return Q(y.m, y.r, DIM0, ('ln: x = f·2^%d、2·atanh((f−1)/(f+1)) + %d·ln 2 の級数（剰余は δ に含む）' % (e, e),))


def _log(base):
    def log(x):
        x = _bare(x, 'log%d' % base)
        if not x.r and x.m > 0:                             # ちょうど base の整数乗なら厳密
            e = round(math.log(x.m.numerator, base) - math.log(x.m.denominator, base))
            if F(base) ** e == x.m:
                return Q(F(e))
        y = _ln(x)
        return Q(*(lambda q: (q.m, q.r))(y / _ln(Q(F(base)))), DIM0, y.n + ('log%d(x) = ln x / ln %d' % (base, base),))
    return log


def _sincos(x, name):
    """(sin x, cos x)。π/2 の整数倍を引いて |y| ≤ 0.8 にしてから級数で足す。"""
    x = _bare(x, name)
    if abs(x.m) > 10 ** 6:
        raise DomainError('%s の中が大きすぎる（±10^6 rad まで）' % name)
    bits, half = PREC + 32, _pi(PREC + 56) / 2           # 10^6 rad を引いても桁が残るように
    k = round(x.m / half.m)
    y = _trim(x - half * k, bits)
    top, n = abs(y.m) + y.r, 1
    while top ** (2 * n) * F(2) ** bits > math.factorial(2 * n):
        n += 1
    y2, rest = _trim(y * y, bits), top ** (2 * n) / math.factorial(2 * n)
    c = _series(y2, [F((-1) ** i, math.factorial(2 * i)) for i in range(n)], bits)
    s = y * _series(y2, [F((-1) ** i, math.factorial(2 * i + 1)) for i in range(n)], bits)
    note = ('%s: π/2 の %d 倍を引き、級数 %d 項を足した（剰余は δ に含む）' % (name, k, n),)
    s, c = Q(s.m, s.r + rest, DIM0, note), Q(c.m, c.r + rest, DIM0, note)
    return ((s, c), (c, -s), (-s, -c), (-c, s))[k % 4]


def _atan(x):
    """atan。x/(1+√(1+x²)) を 3 回かけて小さくし（1 回ごとに角が半分）、級数で足して 8 倍する。"""
    x, bits = _bare(x, 'atan'), PREC + 32
    if not x.m and not x.r:
        return Q(F(0))
    for _ in range(3):
        x = _trim(x / (_root(x * x + 1, 2) + 1), bits)
    top, n = abs(x.m) + x.r, 1
    while top ** (2 * n + 1) * F(2) ** bits > 1:
        n += 1
    y = _trim(x * _series(_trim(x * x, bits), [F((-1) ** i, 2 * i + 1) for i in range(n)], bits), bits)
    return Q(y.m * 8, (y.r + top ** (2 * n + 1)) * 8, DIM0, ('atan: 角を 1/8 にして級数 %d 項、8 倍した（剰余は δ に含む）' % n,))


def _asin(x):
    x = _bare(x, 'asin')
    if abs(x.m) - x.r > 1:
        raise DomainError('asin・acos の中は −1 から 1 まで')
    return _atan(x / (_root(1 - x * x, 2) + 1)) * 2


FUNCS = {'sqrt': lambda x: x ** F(1, 2), 'cbrt': lambda x: x ** F(1, 3), 'exp': _exp, 'ln': _ln, 'log10': _log(10), 'log2': _log(2),
         'sin': lambda x: _sincos(x, 'sin')[0], 'cos': lambda x: _sincos(x, 'cos')[1],
         'tan': lambda x: (lambda sc: sc[0] / sc[1])(_sincos(x, 'tan')),
         'asin': _asin, 'acos': lambda x: _pi() / 2 - _asin(x), 'atan': _atan}


class Eq:
    """左辺 = 右辺（式の形だけ。次元と値の確認は run が行う）。"""
    __slots__ = ('l', 'r')

    def __init__(s, l, r):
        s.l, s.r = l, r


# ---- 単位表 ----------------------------------------------------------------------------------------------
BASE = ['kg', 'm', 's', 'A', 'K', 'mol', 'cd']
# 接頭語は 10 の整数乗の指数で持つ（k = 10^3、m = 10^-3）。係数と混ぜないので、kg → g → mg → kg と替えても値は動かない
PREFIX = {'Q': 30, 'R': 27, 'Y': 24, 'Z': 21, 'E': 18, 'P': 15, 'T': 12, 'G': 9, 'M': 6, 'k': 3, 'h': 2, 'da': 1, 'd': -1, 'c': -2,
          'm': -3, '\u00b5': -6, '\u03bc': -6, 'u': -6, 'n': -9, 'p': -12, 'f': -15, 'a': -18, 'z': -21, 'y': -24, 'r': -27, 'q': -30}
# 2022 年の 4 つ（Q R r q）は、2 文字の記号（RT, qt, RC …）と紛れない単位にだけ付ける
_NEW_PREFIX_ON = frozenset(('m', 'g', 's', 'J', 'W', 'Hz', 'Pa', 'eV', 'mol'))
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
    ('lm', 1, dict(cd=1), 1), ('lx', 1, dict(cd=1, m=-2), 1), ('Bq', 1, dict(s=-1), 1), ('Gy', 1, dict(m=2, s=-2), 1),
    ('Sv', 1, dict(m=2, s=-2), 1), ('kat', 1, dict(mol=1, s=-1), 1),   # ここまでで SI の固有名の組立単位 22 個（°C は AFFINE）
    ('L', F(1, 1000), dict(m=3), 1), ('t', 1000, dict(kg=1), 1), ('eV', F('1.602176634e-19'), _J, 1),
    ('cal', F('4.184'), _J, 1), ('cal_IT', F('4.1868'), _J, 1), ('Wh', 3600, _J, 1), ('bar', 100000, _PA, 1), ('atm', 101325, _PA, 0),
    ('Torr', F(101325, 760), _PA, 0), ('mmHg', F('133.322387415'), _PA, 0), ('pct', F(1, 100), {}, 0),
    ('ppm', F(1, 10 ** 6), {}, 0),
    ('min', 60, dict(s=1), 0), ('h', 3600, dict(s=1), 0), ('d', 86400, dict(s=1), 0),
    ('in', F('0.0254'), dict(m=1), 0), ('ft', F('0.3048'), dict(m=1), 0), ('yd', F('0.9144'), dict(m=1), 0),
    ('mi', F('1609.344'), dict(m=1), 0), ('lb', F('0.45359237'), dict(kg=1), 0),
    # SSIS・FFSS の名前に出る単位（--survey で数えた）。yr はユリウス年（両方とも 365.25 d で計算している）
    ('angstrom', F(1, 10 ** 10), dict(m=1), 0), ('M', 1000, dict(mol=1, m=-3), 1), ('Eq', 1, dict(mol=1), 1),
    ('yr', 31557600, dict(s=1), 0),
    # よく書かれる SI 以外の単位（定義値が 1 つに決まるものだけ。gal や hp のように国で違うものは _UNSETTLED）
    ('ha', 10000, dict(m=2), 0), ('acre', F('4046.8564224'), dict(m=2), 0), ('mph', F('0.44704'), dict(m=1, s=-1), 0),
    ('au', 149597870700, dict(m=1), 0), ('ly', 9460730472580800, dict(m=1), 0), ('nmi', 1852, dict(m=1), 0),
    ('kn', F(1852, 3600), dict(m=1, s=-1), 0), ('cc', F(1, 10 ** 6), dict(m=3), 0), ('oz', F('0.45359237') / 16, dict(kg=1), 0),
    ('kgf', F('9.80665'), dict(kg=1, m=1, s=-2), 0), ('lbf', F('0.45359237') * F('9.80665'), dict(kg=1, m=1, s=-2), 0),
    ('dyn', F(1, 10 ** 5), dict(kg=1, m=1, s=-2), 0), ('psi', F('0.45359237') * F('9.80665') / F('0.0254') ** 2, _PA, 0),
    ('erg', F(1, 10 ** 7), _J, 0), ('VA', 1, dict(kg=1, m=2, s=-3), 1), ('Ah', 3600, dict(A=1, s=1), 1),
    ('cP', F(1, 1000), dict(kg=1, m=-1, s=-1), 0), ('cSt', F(1, 10 ** 6), dict(m=2, s=-1), 0), ('Ci', 37 * 10 ** 9, dict(s=-1), 1),
    ('permil', F(1, 1000), {}, 0), ('ppb', F(1, 10 ** 9), {}, 0),
]
# SI 2019 の定義値（厳密）。名前は単位と衝突しないよう添字つき。R_gas と F_Far は定義値の積で、これも厳密
CONSTS = [
    ('c_0', F(299792458), dict(m=1, s=-1)), ('h_P', F('6.62607015e-34'), dict(kg=1, m=2, s=-1)),
    ('k_B', F('1.380649e-23'), dict(kg=1, m=2, s=-2, K=-1)), ('N_A', F('6.02214076e23'), dict(mol=-1)),
    ('q_e', F('1.602176634e-19'), dict(A=1, s=1)), ('g_n', F('9.80665'), dict(m=1, s=-2)),
    ('T_0', F('273.15'), dict(K=1)),                              # 0 °C の定義（温度の値。差ではない）
]
PHYSICAL = {name for name, *_ in CONSTS} | {'R_gas', 'F_Far'}
SYN = {'\u03a9': 'ohm', '\u2126': 'ohm', 'l': 'L', '\u00c5': 'angstrom', '\u212b': 'angstrom', '\u03c0': 'pi', 'ℓ': 'L', 'cal_th': 'cal'}
AFFINE = ('degC', '°C', '℃', 'degF', '°F', '℉')
_ZERO = {'degC': (F(1), F('273.15')), 'degF': (F(5, 9), F('459.67'))}   # 目盛 1 つの K と、絶対零度までの目盛の数
# 式の中でだけ単位として読む語（文の中の語を単位と見なさないよう、is_unit では使わない）
_SPOKEN = {word: symbol for symbol, *words in map(str.split, '''m meter metre メートル|g gram グラム|s second sec 秒|A ampere amp アンペア|K kelvin ケルビン
|mol mole モル|cd candela カンデラ|N newton ニュートン|Pa pascal パスカル|J joule ジュール|W watt ワット|C coulomb クーロン|V volt ボルト|F farad ファラド
|ohm オーム|S siemens ジーメンス|T tesla テスラ|Wb weber ウェーバ|H henry ヘンリー|Hz hertz ヘルツ|L liter litre リットル|rad radian ラジアン|deg degree
|min minute 分|h hour hr 時間|d day 日|in inch インチ|ft foot feet フィート|mi mile マイル|lb pound ポンド|pct percent パーセント'''.split('|')) for word in words}
_SPOKEN_PREFIX = dict(kilo='k', キロ='k', milli='m', ミリ='m', centi='c', センチ='c', micro='u', マイクロ='u', nano='n', ナノ='n', mega='M', メガ='M',
                      giga='G', ギガ='G', hecto='h', ヘクト='h', deci='d', デシ='d', pico='p', ピコ='p')
# 量の記号（イタリックで書く側）→ 意味と、その SI 単位。単位の記号と綴りが同じもの（m, V, T …）は単位として読むので載せない
_SYMBOLS = dict(I=('電流', 'A'), R=('電気抵抗', 'ohm'), E=('エネルギー', 'J'), v=('速さ', 'm/s'),
                r=('半径', 'm'), x=('位置', 'm'), f=('振動数', 'Hz'), q=('電荷', 'C'), I_v=('光度', 'cd'), ω=('角速度', 'rad/s'))
# 定義なしでは単位すら一意に決まらない記号。数 1 の仮入力や単位への置換を提案しない。
_AMBIGUOUS_SYMBOLS = {
    'P': '仕事率 (W)・圧力 (Pa)', 'Q': '電荷 (C)・熱量 (J)', 'U': '電圧 (V)・内部エネルギー (J)',
    'η': '効率 (1)・粘度 (Pa*s)', 'λ': '波長 (m)・崩壊定数 (1/s)', 'ρ': '密度 (kg/m^3)・抵抗率 (ohm*m)',
    'c': '濃度 (mol/L)・速さ (m/s)', 'n': '物質量 (mol)・個数 (1)',
}
# 値が 1 つに決まらない単位: 理由と、書き直し方
_UNSETTLED = dict(gal=('米ガロンと英ガロンで値が違う', '3.785411784 L', '4.54609 L'), hp=('英馬力と仏馬力で値が違う', '550 ft*lbf/s', '75 kgf*m/s'),
                  BTU=('定義がいくつもある', '1055.05585262 J'), Da=('測定値で、誤差がある',), u=('測定値で、誤差がある',), amu=('測定値で、誤差がある',),
                  dB=('比の対数で、何の比かで値が変わる（10*log10(…) と書く）',), Np=('比の対数（ln(…) と書く）',), log=('底が決まらない（log10・ln・log2 と書く）',),
                  rpm=('回転数（1/min）か角速度（2*pi rad/min）か決まらない', '1/min', '2*pi rad/min'))
ALIAS_ORDER = ('J', 'N', 'Pa', 'W', 'C', 'V', 'F', 'ohm', 'S', 'Wb', 'T', 'H', 'Hz')   # 次元の呼び名（同じ次元は先勝ち）
SUP = str.maketrans('0123456789-', '⁰¹²³⁴⁵⁶⁷⁸⁹⁻')


def sup(n):
    return str(n).translate(SUP)


def shown_unit(label):
    """📐 A unit as people read it: ``kg/m^3`` → ``kg/m³``, ``s^-2`` → ``s⁻²``. Only whole-number powers change, and the
    result is still a unit this module reads back; the machine record keeps the unit as written."""
    label = {'pct': '%', 'permil': '‰', 'deg': '°', 'angstrom': 'Å'}.get(label, label).replace('*', '·').replace('℃', '°C').replace('℉', '°F')
    label = re.sub(r'\bdeg([CF])\b', r'°\1', re.sub(r'(?<![^\W\d_])([a-zA-Zµμ]?)ohm\b', r'\1Ω', label))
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
        s.t['arcmin'], s.t['arcsec'] = (s.t['deg'][0] / 60, False), (s.t['deg'][0] / 3600, False)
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
            p, rest = name[:n], SYN.get(name[n:], name[n:])    # ml, kΩ
            if p in PREFIX and rest in s.t and s.t[rest][1] and (abs(PREFIX[p]) < 27 or rest in _NEW_PREFIX_ON):
                return Q(F(10) ** PREFIX[p]) * s.t[rest][0]
        if name in AFFINE:
            raise UnitError('%s は原点がずれる単位（倍率だけでは換算できない）。差は K で書く' % name, name, ('K',))
        if name in _AMBIGUOUS_SYMBOLS:
            raise UnitError('%s は定義によって次元が異なる記号（%s）。意味・値・単位を先に決める' % (name, _AMBIGUOUS_SYMBOLS[name]), name)
        if name in _SYMBOLS:
            raise UnitError('%s は量の記号（%s）。値を先に決める: %s = 1 %s; …' % (name, _SYMBOLS[name][0], name, _SYMBOLS[name][1]), name, (_SYMBOLS[name][1],))
        if name in _UNSETTLED:
            raise UnitError('%s は%s' % (name, _UNSETTLED[name][0]), name, _UNSETTLED[name][1:])
        raise UnitError('未知の単位: %s' % name, name)

    def read(s, name):
        """式の中の名前を単位にする: 記号（unit）のほか、m2・cm3・s2 のような冪つきの綴りと、語（kilogram、ミリリットル、分）。"""
        try:
            return s.unit(name)
        except UnitError:
            powered = re.fullmatch(r'(\w*[ms])([2-4])', name)
            spoken = s.spoken(name)
            try:
                if powered and s.unit(powered[1]).d in (s.dim(m=1), s.dim(s=1)):
                    return s.unit(powered[1]) ** int(powered[2])
                if spoken:
                    return s.unit(spoken)
            except UnitError:
                pass
            raise

    def spoken(s, name):
        """語で書いた単位の記号（kilograms → kg、ミリリットル → mL）。なければ ''。"""
        word = name.lower()
        for word in (word, *(word[:-len(end)] for end in ('s', 'es') if len(word) > 3 and word.endswith(end))):   # meters, inches
            if word in _SPOKEN:
                return _SPOKEN[word]
            for head, prefix in _SPOKEN_PREFIX.items():
                rest = _SPOKEN.get(word.removeprefix(head)) if word.startswith(head) else None
                if rest and s.t[rest][1]:
                    return prefix + rest
        return ''

    def near(s, name):
        """読めなかった綴りに近い書き方（3 つまで）: 大文字小文字の違い → 続けて書いた積 → 1、2 文字の打ち間違い。"""
        known = [x for x in s.t if x not in PHYSICAL and x != 'pi']
        known += [p + x for x in known if s.t[x][1] for p in PREFIX if len(p + x) > 1 and abs(PREFIX[p]) < 27 and p not in ('\u00b5', '\u03bc')]
        known = [x for x in dict.fromkeys(known) if x != name]
        halves = [(name[:i], name[i:]) for i in range(1, len(name))]
        twice = [q + rest[len(p):] for p2, rest in halves for p in PREFIX for q in PREFIX                    # kkg → Mg（接頭語は 1 つだけ）
                 if p2 in PREFIX and rest.startswith(p) and rest[len(p):] in s.t and s.t[rest[len(p):]][1] and PREFIX[q] == PREFIX[p2] + PREFIX[p]]
        sure = twice + [x for x in known if x.lower() == name.lower()] + ['%s*%s' % h for h in halves if len(name) < 7 and h[0] in known and h[1] in known]
        close = sorted(difflib.get_close_matches(name, known, 9, 0.6), key=lambda x: (x not in s.t, abs(len(x) - len(name))))
        return tuple(dict.fromkeys(sure or close[:2]))[:3]

    def dim_str(s, d):
        parts = [s.names[i] + (sup(e) if e != 1 else '') for i, e in enumerate(d_unpack(d)) if e and i < len(s.names)]
        return '·'.join(parts) or '無次元'


# 換算の表には載せない（次元を決めない）が、数のあとに単位として書く語。病院・介護・算数の式に出る数え方と、割合・角度の記号
COUNTED = frozenset(('円', '人', '歳', '回', '錠', '滴', '日', '月', '単位', '人時', '仕事', '%', '‰', '°', 'Osm', 'mOsm'))
_WORDS = frozenset(('in', 'as', 'am', 'at', 'pm', 'pH', 'pi', 'cc', 'au', 'ha', 'kn', 'ly', 'VA', 'Ah'))   # 単位としても読めるが、文ではまず英語の語・略語・円周率


@functools.lru_cache(maxsize=None)
def is_unit(label):
    """🏷 書かれた文字が単位か（mL/kg, m², mL/min/1.73m², 回/min, ℃）。文や式の中で単位を見分けて強調する側が、語の一覧を
    持たずに尋ねるための入口。計算には使わない: 数え方（円・人）や % もここでは単位、物理定数の名前（N_A）は単位ではない。"""
    atoms = [re.fullmatch(r'(?:\d+(?:\.\d+)?)?([^\d⁰¹²³⁴-⁹⁻^]*)(?:\^[-−]?\d+|⁻?[⁰¹²³⁴-⁹]+)?', x) if x else None
             for x in re.split(r'[/·⋅*]', re.sub(r'[()]', '', label))] if isinstance(label, str) else [None]
    names = [x and x[1] for x in atoms]
    if None in names or not any(names):
        return False
    reg = Reg()

    def known(name):
        if not name or name in COUNTED or name in AFFINE:
            return True
        try:
            return name not in _WORDS | PHYSICAL and bool(reg.unit(name))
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
    affine = _ZERO.get(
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
_TOK = re.compile(r'\s*(?:(?P<n>\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|(?P<i>[^\W\d]\w*)'
                  r'|(?P<o>->|//|==|[-+*/^%(),=]))')
_SUPD = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺', '0123456789-+')
_MARKS = str.maketrans({**dict.fromkeys('−‐‑‒–—➖', '-'), **dict.fromkeys('÷➗∕⁄', '/'), **dict.fromkeys('→⇒➡➔', '->'), **dict.fromkeys('{[', '('),
                        **dict.fromkeys('}]', ')'), '➕': '+', '🟰': '=', '\ufe0e': None, '\ufe0f': None, '℃': '°C', '℉': '°F'})
_TIMES = '×✕✖⨯'
_NUM = r'\d+(?:\.\d+)?(?:[eE][+-]?\d+)?'
# ½ の 1 文字か、上付き/下付きの分数（¹²/₉₇、⅟₇）と、そのすぐ前に書いた整数（帯分数 2½、2¹/₇）。名前（T½）・小数・上付きの続きと、
# すぐ後ろに数が続くもの（½2）は 1 つに決まらないので読まない
_VULGAR = re.compile(r'(?<![\w.,)⁻⁺])(\d{1,3}(?:,\d{3})+|\d{1,999})?([¼-¾⅐-⅞↉]|(?:[⁰¹²³⁴-⁹]{1,999}/|⅟)[₀-₉]{1,999})(?!\.|,?\d|[¼-¾⅐-⅞↉₀-₉]|[eE][-+]?\d)(?:(%%(?=\s*(?:$|[-+*/),;=])))'
                     r'|(\s*[xX%s]\s*10(?:\s*(?:\^|\*\*)\s*(?:\([-+]?\d+\)|[-+]?\d+)|[⁻⁺]?[⁰¹²³⁴-⁹]+)(?![\d.⁰¹²³⁴-⁹]|\s*(?:\^|\*\*))))?' % _TIMES)


def _one_number(m):
    """2½ → 2.5、⅓ → (1/3)。割り切れない分数は括弧で 1 つの数にまとめる（⅓ m は 1 ÷ (3 m) ではなく、⅓×10³ も 1.5×10³ と同じく 1 つの数）。
    整数に続く分数は、分子が分母より小さいときだけ帯分数。10²¹/₇ は 10 + ²¹/₇ とも 10²¹ ÷ 7 とも読めるので、そのまま残して断る。"""
    above, below = map(int, unicodedata.normalize('NFKC', m[2]).replace('⁄', '/').split('/'))
    whole, ten = int((m[1] or '0').replace(',', '')), m[4] or ''
    if m[1] and above >= below > 0:
        return m[0]
    above += whole * below
    if below and not 1000 % below:
        number = ('%d.%03d' % (above // below, 1000 * above // below % 1000)).rstrip('0').rstrip('.') + ten
    else:
        number = '(%d/%d)' % (above, below) + ten
        if ten and not re.search(r'(?:\^|\*\*)[-+]?$', m.string[:m.start()]):
            number = '(%s)' % number
    return number + (' pct' if m[3] else '')


def plain(text):
    """✍️ 同じ意味の書き方を 1 つにそろえる（計算はしない）。全角と ㎏・㎡・㎖、× ✖️ ・ ∙ と ÷ ➗、− – ➖、上付きの指数、** と ^{…} と [ ]、
    1,000 の区切り、1.5×10³（1 つの数として読む。1.5*10^3 は掛け算のまま）、50% と ‰、30° と ′ ″、√2、
    ½ と ¹²/₉₇ と 2½（1 つの数。½ m は 0.5 m、2½ は 2.5、2¹/₇ は 15/7）。"""
    text = ''.join(unicodedata.normalize('NFKC', ch) if '！' <= ch <= 'ﾟ' or '㌀' <= ch <= '㏿' or ch == '\u212a' else ch for ch in text).translate(_MARKS)
    text = re.sub('(?<=[)⁰¹²³⁴-⁹])(?=[¼-¾⅐-⅞↉])', ' ', _VULGAR.sub(_one_number, text))      # 10²½ は 10^2½ ではない
    text = re.sub('[⁻⁺⁰¹²³⁴-⁹]*[⁰¹²³⁴-⁹]', lambda m: '^' + ('%s' if re.fullmatch('⁻?[^⁻⁺]+', m[0]) else '(%s)') % m[0].translate(_SUPD), text).replace('**', '^')
    text = re.sub(r'(?<![\d.,])\d{1,3}(?:,\d{3})+(?![\d,])', lambda m: m[0].replace(',', ''), text)
    text = re.sub(r'\^\s*\(\s*([-+]?\d+)\s*\)', r'^\1', re.sub(r'(?<=[^\W\d_])\.(?=[^\W\d_])', '*', text))
    text = re.sub(r'(?<![\w.^])(?<!\^[-+])(\d+(?:\.\d+)?)\s*[xX%s]\s*10\s*\^\s*(?:\(\s*([-+]?\d+)\s*\)|([-+]?\d+))(?![\d.]|\s*\^)' % _TIMES,
                  lambda m: '%se%s' % (m[1], m[2] or m[3]), text)
    if not re.search(r'(?<!\w)[xX]\s*=', text):            # x という名前の値を決めていなければ、間の x は掛け算
        text = re.sub(r'(?<=[\w)])\s+[xX]\s+(?=[\w(])|(?<=\d)[xX](?=\d)', '*', text)
    text = re.sub('[%s·⋅•∙・∗]' % _TIMES, '*', text)
    text = re.sub(r'(?<=\d)%(?=\s*(?:$|[-+*/),;=]))|%(?=\s*(?:$|[*/),;=]|->))', ' pct', text).replace('‰', ' permil')
    text = re.sub(r'°\s*([CF])(?!\w)', r' deg\1', text).replace('°', ' deg ').replace('′', ' arcmin').replace('″', ' arcsec')
    return re.sub(r'√\s*(%s)' % _NUM, r'sqrt(\1)', text).replace('√', 'sqrt')


def tokenize(text):
    if len(text) > MAX_EXPR_CHARS:
        raise ParseError("式が長すぎる")
    text = plain(text)
    depth = 0
    for ch in text:
        depth += (ch == "(") - (ch == ")")
        if depth > MAX_NESTING:
            raise ParseError("括弧が深すぎる")
    out, pos = [], 0
    while text[pos:].strip():
        m = _TOK.match(text, pos)
        if not m or m[0].lstrip()[0] in '₀₁₂₃₄₅₆₇₈₉':
            if re.match(r'\s*[₀-₉]', text[pos:]):
                raise ParseError('どこまでが分子か決まらない分数。帯分数は 2¹/₇（分子が分母より小さい）、ほかは ¹⁵/₇ か 15/7 と書く')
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
        elif s.peek()[1] in ('->', 'to') or s.peek()[1] == 'in' and s.peek(1)[0] == 'i':   # 5 kg in g（inch は前の数と一緒に読み終えている）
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
            bare = op != '*' and s.peek()[0] == 'i' and s.peek()[1] not in FUNCS
            y = s.unit_term() if bare else s.factor()       # 1/mol*K も J/mol*K と同じく左から順に (1/mol)·K
            if bare and s.touching():
                raise s.unclear()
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
            x = s.then_unit(x ** s.exponent())              # 10^3 m
            if s.peek()[1] == '^':
                raise ParseError('冪が続く式は (2^3)^2 か 2^(3^2) と括弧で書く')
        return x

    def exponent(s):
        sign = -1 if s.peek()[1] == '-' else 1
        if s.peek()[1] in ('-', '+'):
            s.take()
        k, v = s.take()
        if k == 'n':
            return sign * s.num(v)
        if k == 'i' and v not in FUNCS:                      # x^n、10^-n: 値を決めた記号
            x = s.reg.read(v)
        elif v == '(':
            x = s.expr()
            s.want(')')
        else:
            raise ParseError('^ の後に数が必要')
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
                return s.then_unit(FUNCS[v](x))
            return s.unit_chain()
        if v == '(':
            s.take()
            x = s.expr()
            s.want(')')
            return s.then_unit(x)
        raise ParseError('式が途中で終わった' if k is None else '予期しない: %s' % v)

    def then_unit(s, x):
        """無次元の値（数・括弧・関数の結果）の直後に単位名が続けば、その単位を掛ける。"""
        if x.d == DIM0 and (s.peek()[0] == 'i' and s.peek()[1] != 'to' or s.touching()):
            return x * s.unit_chain()
        return x

    def touching(s):
        """次が、記号なしで続く単位（J K⁻¹ mol⁻¹、5 (m/s)）か。SI の書き方では空白も積。"""
        k, v = s.peek()
        if v == '(':
            k, v = s.peek(1)
        return k == 'i' and v not in FUNCS and v not in ('to', 'in')

    def unclear(s):
        return ParseError('割り算のあとの空白は、どこまでが分母か決まらない。J/(mol*K) か J/mol*K と書く')

    def unit_chain(s):
        """単位名 [^冪] (* | /) 単位名 ...。演算子の次が単位名（または単位名で始まる括弧）のときだけ続く。
        空白だけで続けても積（J K^-1 mol^-1）。ただし割り算のあとの空白（J/mol K）は 2 通りに読めるので断る。
        '10 m / 2 s' や '10 m / (2 s)' は数で始まるので 10 m と 2 s に分かれ、'J/(mol*K)' は 1 つの単位になる。"""
        u, divided = s.unit_term(), False
        while True:
            if s.peek()[1] in ('*', '/') and s.unit_next():
                at, op = s.i, s.take()[1]
                try:
                    v = s.unit_term()
                except ParseError:
                    if s.t[at + 1][1] != '(':
                        raise
                    s.i = at                                 # kJ/mol / (R_gas * 298 K): 括弧の中が単位だけでなければ、式の割り算に任せる
                    return u
                u = u * v if op == '*' else u / v
                divided = divided or op == '/'
            elif not s.touching():
                return u
            elif divided:
                raise s.unclear()
            else:
                u = u * s.unit_term()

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
            if v == 'in' and s.peek()[0] == 'i' and s.peek()[1] not in ('in', 'to'):
                raise ParseError('in はインチ。換算は -> か to で書く')
            u = s.reg.read(v)
        else:
            raise ParseError('単位名が必要')
        if s.peek()[1] == '^':
            s.take()
            u = u ** s.exponent()
        return u


_LET = re.compile(r'\s*([^\W\d]\w*)\s*=(?!=)(.*)', re.S)
_TEMP = re.compile(r'(?<![\w.])(%s)\s*(deg[CF])(?!\w)' % _NUM)


def _kelvin(text):
    """🌡 25 °C を 298.15 K（絶対温度）に書き直す。原点がずれる目盛なので、式の中で使えるのは
    「T」「T ± 差」「T − T」だけ（足し合わせた °C や、係数を掛けた °C は値が決まらない）。"""
    sides = re.split(r'(->|=)', text)
    for i, side in enumerate(sides):
        found = list(_TEMP.finditer(side))
        if not found:
            continue
        lone = re.fullmatch(r'\s*[-+]?\s*', side[:found[0].start()])
        gap = side[found[0].end():]
        if not lone or not re.match(r'\s*(?:$|[-+]|to\b|in\b)', gap) or len(found) > 1 and (
                len(found) > 2 or not re.fullmatch(r'\s*-\s*', side[found[0].end():found[1].start()]) or side[found[1].end():].strip()):
            raise UnitError('°C・°F は 0 の位置がずれる目盛。式の中では K で書く', found[-1][2])
        if len(found) > 1 and re.match(r'\s*deg[CF]\s*$', ''.join(sides[i + 2:i + 3])):
            raise CalcError('温度の差は K で書く（°C にすると 273.15 ずれる）')
        minus = '-' in side[:found[0].start()]

        def absolute(m):
            size, zero = _ZERO[m[2]]
            value = (F(m[1]) * (-1 if minus and m.start() == found[0].start() else 1) + zero) * size
            if value < 0:
                raise DomainError('絶対零度より低い温度')
            return '(%s) K' % value
        sides[i] = _TEMP.sub(absolute, side)[len(lone[0]):]        # 先頭の符号は絶対温度に数えた
    return ''.join(sides)


def evaluate(text, reg):
    """式を評価する。戻り値は (量, 目標の単位 Q か None, 目標の表記)。

    I = 2 A; R = 3 ohm; I*R -> V のように ; で区切ると、前の行で決めた名前を後ろで使える。最後が「まだない名前 = 式」ならその値。
    単位や定数と同じ綴り（m, V, T, c_0 …）は値の名前にできない。reg は書き換えない。"""
    if len(text) > MAX_EXPR_CHARS:
        raise ParseError("式が長すぎる")
    try:
        *lets, last = re.split(r'[;；\n]', text.rstrip(';； \n'))
        if lets:
            reg = copy.copy(reg)
            reg.t = dict(reg.t)
        names = set()
        for line in lets:
            let = _LET.fullmatch(plain(line))
            if not let:
                raise ParseError('; の前は 名前 = 式 で書く: %s' % line.strip())
            x, tgt, _ = _one(let[2], reg)
            if isinstance(x, Eq):
                raise ParseError('; の前は 名前 = 式 で書く: %s' % line.strip())
            if tgt is not None and x.d != tgt.d:
                raise CalcError('🧭 %s: %s ≠ %s' % (let[1], reg.dim_str(x.d), reg.dim_str(tgt.d)))
            try:
                reg.unit(let[1])
            except UnitError:
                reg.t[let[1]] = (x, False)
                names.add(let[1])
                continue
            raise CalcError('%s は単位か定数の名前、または決めたばかりの名前なので、値の名前にできない（%s_1 のように書く）' % (let[1], let[1]))
        let = _LET.fullmatch(plain(last))
        if let and lets and let[1] not in names:             # V = I*R: 値を決めた式の最後では、左辺は答えの名前（電圧 V であって 1 V ではない）
            last = let[2]
        elif let:
            try:
                reg.read(let[1])
            except UnitError:
                last = let[2]
        return _one(last, reg)
    except DimError as e:
        raise CalcError('🧭 %s ≠ %s  (%s)' % (reg.dim_str(e.a), reg.dim_str(e.b), e.op)) from None
    except ZeroDivisionError as e:
        raise CalcError(str(e)) from None
    except RecursionError:
        raise ParseError("式の入れ子が深すぎる") from None


def _one(text, reg):
    """; のない式 1 つ。-> °C・°F は、K での値から 0 °C・0 °F の分を引いて返す（run が内部の値に戻す）。"""
    text = _kelvin(plain(text))
    scale = re.search(r'(?:->|\bto\b|\bin\b)\s*(deg[CF])\s*$', text)
    if not scale:
        return Parser(text, reg).stmt()
    size, zero = _ZERO[scale[1]]
    x, _, _ = Parser(text[:scale.start()], reg).stmt()
    kelvin = reg.unit('K')
    if isinstance(x, Eq) or x.d != kelvin.d:
        raise CalcError('🧭 出力の次元が合わない: 結果 %s ≠ 単位 K' % ('等式' if isinstance(x, Eq) else reg.dim_str(x.d)))
    return x - Q(zero * size, Z, kelvin.d), Q(size, Z, kelvin.d), scale[1]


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
            if len(_fs(abs(x.m))) <= min(sig, 15):             # 小数より短い分数なら、丸めない値も見せる
                lines.append('🟰 ' + ('(%s) %s' % (_fs(x.m), label) if label else _fs(x.m)))
    else:
        rho = x.r / abs(x.m) if x.m else None
        n_ok = min(sig, max(1, -_e10(rho))) if rho else sig       # 誤差半径で保証できる桁まで
        if x.m == 0:
            shown, text = F(0), '0'
        else:
            sg = -1 if x.m < 0 else 1
            q, s, frac = _cut(abs(x.m), n_ok)
            q += frac * 2 >= 1                                # 範囲の中心は四捨五入（sin 30° は 0.4999… でなく 0.5000…）
            q, s = (q // 10, s - 1) if q == 10 ** n_ok else (q, s)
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
        lines.append('左辺 = 右辺' + ('（厳密）' if not diff.r else '') + ' ✅')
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


def _written_unit(text, reg):
    """数と単位だけの入力（22.4 L×mol^-1）なら、書かれた単位の表記（L*mol^-1）。計算のある式・定数・°C なら ''。"""
    if re.search(r'[;；\n]', text):
        return ''
    toks = tokenize(text)
    toks = toks[1:] if toks and toks[0][1] in ('-', '+') else toks
    if len(toks) < 2 or toks[0][0] != 'n' or toks[1][0] != 'i' and toks[1][1] != '(':
        return ''
    label, before = '', ('o', '(')
    for i, (kind, word) in enumerate(toks[1:], 1):
        if kind == 'n' and before[1] not in ('^', '-') or word in ('-', '+') and before[1] != '^' or word in ('%', '//', '=', '==', ',', '->', 'to'):
            return ''
        if kind == 'i':
            word = reg.spoken(word) or word
            word = re.sub(r'^(.*[ms])([2-4])$', r'\1^\2', word)
            if word in FUNCS or word in PHYSICAL or word == 'pi':
                return ''
        if (kind == 'i' or word == '(') and (before[0] != 'o' or before[1] == ')'):
            label += '*'
        label, before = label + word, (kind, word)
    return re.sub(r'^\(([^()]*)\)$', r'\1', label)


def _scientific(v, most=60):
    """厳密な値を (印, 係数×10ⁿ) で書く。有限の小数で書けない値（10/3）と most 桁を超える値は ≈ で 15 桁まで（厳密な分数は si の mid）。"""
    if not v:
        return '=', '0'
    d, places = v.denominator, 0
    while d % 10 in (0, 2, 4, 5, 6, 8) and places <= 60:
        places, d = places + 1, d // math.gcd(d, 10)
    exact = d == 1
    q, s, rest = _cut(abs(v), max(1, _e10(abs(v)) + 1 + places) if exact and _e10(abs(v)) + places < most else min(most, 15))
    text, power = str(q).rstrip('0'), len(str(q)) - 1 - s
    shown = _fmt(q, s, True) if -4 <= power < 6 else text[0] + ('.' + text[1:] if len(text) > 1 else '') + '×10' + sup(power)
    return '≈' if rest else '=', ('-' if v < 0 else '') + shown


def prefix_choices(label, reg):
    """🔁 単位の表記を、そのままの文字と {name, choices} に分ける。choices は同じ単位に付けられる接頭語つきの綴り（大きい順）。
    表示の単位を替えるための一覧で、替えても値は内部の量から計算し直す（answer の unit に渡す）。"""
    label, out, pos = shown_unit(label), [], 0
    for m in re.finditer(r'(?<!°)[^\W\d⁰¹²³⁴-⁹]+', label):      # °C の C はクーロンではない
        name, root = SYN.get(m[0], m[0]), None
        if name in reg.t:                                       # ft（フィート）を f+t と読まない
            root = name if reg.t[name][1] else None
        else:
            tails = ((name[:i], SYN.get(name[i:], name[i:])) for i in (2, 1))
            root, name = next(((tail, head + tail) for head, tail in tails if head in PREFIX and tail in _prefixable(reg)), (None, name))
        choices = []
        if root:
            for p, e in [('', 0), *PREFIX.items()]:
                if p in ('u', '\u03bc'):
                    continue                                    # µ は 1 つにそろえる
                try:
                    same = reg.unit(p + root)
                except UnitError:
                    continue
                if same.d == reg.unit(root).d and same.m == F(10) ** e * reg.unit(root).m:   # f+t の綴りはフィートなので出さない
                    choices.append((e, p + root))
            name = '\u00b5' + root if name in ('u' + root, '\u03bc' + root) and name != root else name
        if m.start() > pos:
            out.append(label[pos:m.start()])
        out.append({'name': shown_unit(name), 'choices': [shown_unit(c) for _, c in sorted(choices, reverse=True)]} if len(choices) > 1 else m[0])
        pos = m.end()
    return out + ([label[pos:]] if label[pos:] else [])


def _prefixable(reg):
    return {name for name, (_, pre) in reg.t.items() if pre}


def _absolute(x, label):
    """evaluate の値を内部の値に戻す: -> °C・°F は 0 °C・0 °F の分が引かれているので、足して K に。"""
    return x + Q(_ZERO[label][1] * _ZERO[label][0], Z, x.d) if label in _ZERO else x


def run(text, reg, sig=15, steps=False, unit=None):
    """1 つの式を計算して (行, 辞書) を返す。入力の誤りは CalcError。

    内部の値（x: SI 基本単位での厳密な量）と、見せる値（x ÷ 見せる単位）を分ける。unit は見せる単位だけを替えるもので、
    式の -> より優先し、毎回 x から割り直す。だから kg → g → mg → kg と何度替えても元の値に戻る。
    見せる単位は、unit → 式の -> → 入力が数と単位だけならその単位 → 固有名の単位（J, W …）→ SI 基本単位の形、の順に決まる。"""
    x, tgt, label = evaluate(text, reg)
    if isinstance(x, Eq):
        return _run_eq(x, text, reg, sig, steps)
    if tgt is not None and x.d != tgt.d:
        raise CalcError('🧭 出力の次元が合わない: 結果 %s ≠ 単位 %s' % (reg.dim_str(x.d), reg.dim_str(tgt.d)))
    inside = _absolute(x, label)
    asked = unit if unit is not None else _written_unit(text, reg) if tgt is None else None
    if asked:
        asked = plain(asked).strip()
        size, zero = _ZERO.get(asked, (None, 0))
        tgt, label = Q(size, Z, reg.unit('K').d) if size else evaluate(asked, reg)[0], asked
        x = inside - Q(zero * size, Z, tgt.d) if size and inside.d == tgt.d else inside
        if x.d != tgt.d:
            raise CalcError('🧭 出力の次元が合わない: 結果 %s ≠ 単位 %s' % (reg.dim_str(x.d), reg.dim_str(tgt.d)))
    dstr = reg.dim_str(x.d)
    if tgt is not None:
        v = x / tgt
    else:
        v = Q(x.m, x.r, DIM0, x.n)
        label = reg.alias.get(x.d) or ('' if x.d == DIM0 else dstr)
    lines, rec = render(v, label, sig, steps)
    free = x.d == DIM0
    mark, text_ = _scientific(inside.m)
    si = {'mid': _fs(inside.m), 'rad': _fs(inside.r), 'unit': '' if free else dstr, 'text': '%s %s' % ('≈' if inside.r else mark, text_)}
    plain_si = tgt is None and label == dstr or tgt is not None and tgt.m == 1 and set(re.findall(r'[^\W\d⁰¹²³⁴-⁹]+', label)) <= set(BASE)
    if not free and not plain_si:
        lines.append('🔒 %s %s' % (si['text'], dstr))
    lines.append('🧭 %s ✅' % dstr + ('（単位なし）' if free else ''))
    if steps:
        lines.extend('🪜 ' + n for n in x.n)
    rec.update(ok=True, expr=text, dim=dstr, dimensionless=free, si=si, parts=prefix_choices(label, reg))
    if rec['exact'] and F(rec['mid']) != v.m:
        raise AssertionError('内部の不変条件: mid が値と一致しない')
    return lines, rec


_ENGLISH = {'c_0': 'speed of light', 'h_P': 'Planck constant', 'k_B': 'Boltzmann constant', 'N_A': 'Avogadro constant', 'q_e': 'elementary charge',
            'g_n': 'standard gravity', 'T_0': '273.15 K', 'R_gas': 'molar gas constant', 'F_Far': 'Faraday constant', 'pct': 'percent',
            'degC': 'degrees Celsius', 'degF': 'degrees Fahrenheit', 'Eq': 'mol', 'ohm': 'ohms', '->': 'to'}


def in_english(text):
    """🌐 同じ式を、unitcalc の記号を知らない計算サービスに渡せる英語の綴りで書いた文字（R_gas → molar gas constant、-> → to）。"""
    words = []
    for kind, word in tokenize(text.replace(';', ' , ').replace('；', ' , ')):
        words.append(_ENGLISH.get(word, word))
    text = re.sub(r'\s*\^\s*(-?)\s*', r'^\1', ' '.join(words))
    return re.sub(r'\(\s+', '(', re.sub(r'\s+([),])', r'\1', text))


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
    if t == 'mm' and not hit(_LENGTH) and not hit(r'^(speed|velocity|v)$') or t == 'nm' and hit(_CONC):
        return t[0] + 'M'                                      # 濃度（km_mm は Km [mM]、ic50_nm は nM）
    if t == 'nm' and lead and hit(r'^(moment|torque|torsion|rigidity)$'):
        return 'N*m'
    if t == 'pa' and last == 'current':
        return 'pA'
    if t in ('ms', 'ns') and hit(r'conductance|^g$'):
        return t[0] + 'S'
    if t == 'km' and lead and run and 'per' not in run or t in _LEAD and lead and not re.search(_LEAD[t], last):
        return None
    if lead and t in _NOT_UNIT and (re.search(_NOT_UNIT[t], last) or t == 's' and 'yield' in stem):
        return None
    if t in _STRONG:
        return _STRONG[t]
    if t in ('g', 'l', 'm') and lead and run[1:2] == ['per']:
        return _SINGLE[t][0]                                   # yield_g_per_l, wave_m_per_s: per の直前なら分子（落とすと 1/L になる）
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


def _spells_unit(t):
    """per の直前の語が、2 文字以上の単位の綴りか（mi, ft, km）。1 文字は係数や個数の名前でもある（k_per_s）。"""
    return len(t) > 1 and (t in _STRONG or any(t == row[0].lower() for row in TABLE))


# 新しい固定単位フィールドの語彙。値・次元・接頭語は既存 TABLE / SPOKEN から読み、ここに複製しない。
# 分子の複数形 → 分母の単数形。hertz / siemens / percent は不変。
_FULL_UNIT_WORDS = dict(meters='meter', metres='metre', grams='gram', seconds='second',
    amperes='ampere', kelvins='kelvin', moles='mole', candelas='candela',
    newtons='newton', pascals='pascal', joules='joule', watts='watt', coulombs='coulomb',
    volts='volt', farads='farad', ohms='ohm', siemens='siemens', teslas='tesla',
    webers='weber', henries='henry', hertz='hertz', liters='liter', litres='litre',
    radians='radian', degrees='degree', hours='hour', minutes='minute', percent='percent')
_NAME_WORDS = re.compile(r'[a-z][a-z0-9]*(?:_[a-z0-9]+)*')
_UNIT_OPERATORS = frozenset(('times', 'per', 'squared', 'cubed'))


def _long_words(denominator):
    """既存単位の名前だけを索引化する。固定単位名から新しい換算係数を作らない。"""
    prefixable = {sym for sym, _, _, pre in TABLE if pre}
    words = {}
    for plural, single in _FULL_UNIT_WORDS.items():
        form = single if denominator else plural
        symbol = _SPOKEN.get(single, single)  # ohm は単位自身の綴り
        words[form] = symbol
        if symbol in prefixable:
            words.update((prefix + form, mark + symbol) for prefix, mark in _SPOKEN_PREFIX.items() if prefix.isascii())
    return words


_LONG_NUM, _LONG_DEN = _long_words(False), _long_words(True)
_LONG_ATOMS = _LONG_NUM.keys() | _LONG_DEN.keys()


def _spelled_name_unit(name, *, provider=False):
    """(この規則への該当, 読んだ単位と語幹)。不正な長い単位列を短い省略名へ読み替えない。

    実量の名_joules_per_kilogram_per_kelvin。分子は複数形、分母は単数形。
    times は分子の積、per は各分母を明示。squared/cubed は直前の単位の冪。
    """
    t = name.lower().split('_')

    def parse(run):
        num, den, i, divided = [], [], 0, False
        if run[0] == 'per':
            i, divided = 1, True
        while i < len(run):
            unit = (_LONG_DEN if divided else _LONG_NUM).get(run[i])
            if unit is None:
                return None
            i += 1
            if i < len(run) and run[i] in ('squared', 'cubed'):
                unit += '^2' if run[i] == 'squared' else '^3'
                i += 1
            (den if divided else num).append(unit)
            if i == len(run):
                break
            op = run[i]
            i += 1
            if i == len(run) or op not in ('times', 'per') or (divided and op == 'times'):
                return None
            divided = divided or op == 'per'
        if not num and not den:
            return None
        expression = '*'.join(num) or '1'
        return expression + ('/' + (den[0] if len(den) == 1 else '(' + '*'.join(den) + ')') if den else '')

    # Recognize a long-word suffix or a long unit attached to an explicit operation.
    # Even a malformed mixed unit suffix must not drop the numerator and return 1/kg.
    short = lambda word: word in _STRONG or word in _SINGLE or _POW.fullmatch(word)
    distinctive = lambda word: word in _LONG_ATOMS and (not provider or not short(word))
    intent = bool(t and (distinctive(t[-1]) or
                        any((distinctive(a) and (b in _UNIT_OPERATORS or short(b))) or
                            (a in ('times', 'per') and distinctive(b)) for a, b in zip(t, t[1:]))))
    if not intent:
        return False, None
    if not _NAME_WORDS.fullmatch(name):
        return True, None
    for i in range(1, len(t)):
        if not (t[i] in _LONG_ATOMS or t[i] == 'per'):
            continue
        stem = t[:i]
        if stem[-1] in _LONG_ATOMS or short(stem[-1]) or _UNIT_OPERATORS.intersection(stem):
            continue
        unit = parse(t[i:])
        if unit is not None:
            return True, (unit, '_'.join(stem))
    return True, None


def name_unit(name):
    """人が入力する名前は完全英語単位名の明示規則だけで読む。旧略記へ推測し直さない。"""
    return _spelled_name_unit(name)[1]


def _provider_name_unit(name):
    """現時点の SSIS/FFSS 等の実際の関数引数・戻り値キーを調査・呼出する境界。
    一般入力の name_unit には使わない。提供元の完全名への移行後、この旧推論自体を撤去する。
    """
    explicit, result = _spelled_name_unit(name, provider=True)
    if explicit:
        return result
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
        if k == 0 and _spells_unit(stem[-1]):
            return None                                        # speed_mi_per_h: 読めない分子を落として 1/h とは答えない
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
        hit = {n: _provider_name_unit(n) for n in names}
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
    # 🕸️ 列の意味。単位の綴りそのものが鍵なので、ほかの原稿の表が同じ単位で指すノードと1つになる（ONTO の table_graph が読む）
    return {'sources': info, 'units': rows,
            'graph': {'nodes': [{'table': 'units', 'id': 'unit', 'type': 'Unit', 'key': True}],
                      'edges': [{'table': 'units', 'column': 'dim', 'relation': 'hasDimension', 'type': 'Dimension'}]}}


# ---- 関数を単位つきで呼ぶ ----------------------------------------------------------------------------------
def _argument(name, text, reg, like=None):
    """引数 1 つ。名前に単位があれば、式をその単位へ厳密に換算してから float にする（次元が違えば止まる）。

    like は関数側の既定値。既定値が整数で換算後も整数なら int のまま渡す（整数で数えるモデルを float にしない）。"""
    def number(v):
        return int(v) if isinstance(like, int) and not isinstance(like, bool) and v.denominator == 1 else float(v)

    hit = _provider_name_unit(name)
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
        hit = next((h for h in map(_provider_name_unit, reversed(key.split('.'))) if h), None)   # 子に単位がなければ親の名前（stages_c.out）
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
                hit = _provider_name_unit(p.name)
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
        raise CalcError('🏷 %s: 末尾に規則どおりの完全英語単位名がない' % name)
    try:
        dim = reg.dim_str(unit_of(hit[0], reg).d)
    except CalcError:
        dim = None                                             # 読めたが表にない単位（u など）
    rec = {'ok': True, 'name': name, 'stem': hit[1], 'unit': hit[0], 'dim': dim}
    return ['🏷 %s → %s  🧭 %s' % (name, hit[0], dim or '表にない単位')], rec


def answer(text, digits=15, steps=False, unit=None):
    """1 つの入力に答える。ブラウザ（Pyodide）や Node から、main を通さず関数名で呼ぶための入口。

    末尾に完全単位名のある名前（length_meters）なら 🏷 単位と次元、それ以外は式として計算する（R_gas のような表の名前は式）。
    例外は出さず、誤りは {'ok': False, 'error': …} で返す。戻り値は JSON にできる辞書で、'lines' が表示の行。
    unit は見せる単位だけを替える（'mg/mL' など。parts の綴りをつないだ文字）。内部の値は 'si'（SI 基本単位での厳密な値）。
    誤りには 'try'（書き直した式。どれも計算できることを確かめたもの）、どちらにも 'ask'（ほかの計算サービスに渡す英語の綴り）が付く。"""
    expr = text.strip() if isinstance(text, str) else ''
    try:
        if not isinstance(text, str):
            raise CalcError('text は文字列が必要')
        if type(digits) is not int or not 1 <= digits <= 1000:
            raise CalcError('digits は 1..1000 の整数が必要')
        if type(steps) is not bool:
            raise CalcError('steps は真偽値が必要')
        if unit is not None and (not isinstance(unit, str) or not unit.strip()):
            raise CalcError('unit は単位の文字列が必要')
        text = expr
        if not text:
            raise CalcError('式がない')
        reg = Reg()
        identifier = re.fullmatch(r'[^\W\d]\w*', text)
        named = identifier and name_unit(text)
        if identifier:
            try:
                reg.unit(text)
            except UnitError:
                if '_' in text and not named:
                    raise CalcError('固定単位名は小文字の単語を単一の _ で区切り、単位を完全な英語名で書く。積は _times_、各分母は _per_（略さない）')
            else:
                named = False
        lines, rec = _name_line(text, reg) if named else run(text, reg, digits, steps, unit)
    except CalcError as e:
        lines, rec = ['❌ %s' % e], {'ok': False, 'expr': expr, 'error': str(e), 'try': _rewrites(expr, e)}
    try:
        rec['ask'] = in_english(expr)
    except CalcError:
        rec['ask'] = expr
    return {**rec, 'lines': lines}


def _rewrites(text, error):
    """💡 誤りになった式の書き直し方（3 つまで）。計算して通るものだけを返し、かわりに計算はしない（読み替えは人が選ぶ）。"""
    if not text or len(text) > 1024:
        return []
    reg, tries, glued = Reg(), [], re.sub(r'(?<=[^\W\d_])[-−‐–](?=\d(?![\d.]))', '^-', text)
    if isinstance(error, UnitError) and error.name in _AMBIGUOUS_SYMBOLS:
        return []    # 文脈なしの置換・推測で違う物理量にしない
    if isinstance(error, UnitError) and error.name:
        spot = r'(?<![^\W\d])%s(?!\w)' % re.escape(error.name)
        if error.name in _SYMBOLS and not re.search(r'\d\s*' + spot, text):       # V = I*R: 記号の値を 1 ずつ置いて、次元を見られる形にする
            names = [n for n in _SYMBOLS if re.search(r'(?<!\w)%s(?!\w)' % n, text)]
            tries.append('; '.join(['%s = 1 %s' % (n, _SYMBOLS[n][1]) for n in names] + [text]))
        for hint in error.hints or reg.near(error.name):
            tries += [re.sub(spot, lambda m: ('*(%s)' if re.search(r'\d\s*$', text[:m.start()]) else '(%s)') % hint if hint[0].isdigit() else hint, base)
                      for base in dict.fromkeys((text, glued))]
        if error.name in AFFINE:
            tries.insert(0, re.sub(r'(?<=[/*(])\s*degC(?!\w)', 'K', plain(text)))                              # J/(kg·°C) = J/(kg·K)
            tries.insert(0, _TEMP.sub(lambda m: '(%s K)' % _fmt(*_cut((F(m[1]) + _ZERO[m[2]][1]) * _ZERO[m[2]][0], 15)[:2], True), plain(text)))
    tries += [glued, re.sub(r'(/[^\W\d]\w*(?:\^-?\d)?)\s+(?=[^\W\d])', r'\1/', text),   # L mol-1、J/mol K（→ J/mol/K）
              re.sub(r'(?<=\d)\s+(?=[¼-¾⅐-⅞↉⅟]|[⁰¹²³⁴-⁹]+[/⁄∕／][₀-₉])', '', text),                                 # 2 ½ は 2½ とも 2*½ とも読める
              re.sub(r'(?<=[\d)])(?=[⁰¹²³⁴-⁹]+[/⁄∕／][₀-₉])', '+', text),                                         # 10²¹/₇ は 10+²¹/₇ とも
              re.sub(r'(?<=[/⁄∕／])[₀-₉]+(?!\s*[^\W\d₀-₉])', lambda m: unicodedata.normalize('NFKC', m[0]), text)]   # 10²¹/7 とも
    good = []
    for line in dict.fromkeys(tries):
        try:
            if line != text and len(good) < 3:
                run(line, reg)
                good.append(line)
        except (CalcError, ZeroDivisionError):
            pass
    return good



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


_CALC_KEYS = ('title', 'condition', 'digits', 'counts', 'symbols', 'results')
_ROW_KEYS = ('symbol', 'label', 'premise', 'expression', 'unit', 'expect', 'id')
_SYMBOL_KEYS = ('symbol', 'label', 'value', 'unit', 'id', 'role', 'minimum', 'maximum')
_CALC_ID = _NAME_WORDS
_CALC_ROLES = {'variable': '入力変数', 'constant': '固定定数', 'result': '計算結果'}


def _outcome(result):
    """答えの種類: exact（厳密）・rounded（表示で切った）・interval（誤差の範囲つき）・equality（等しい）・unequal・rejected（計算できない）・name。"""
    if not result.get('ok'):
        return 'rejected'
    if result.get('kind') == 'eq':
        return 'equality' if result['equal'] and result['diff_rad'] == '0' else 'unequal'
    if 'name' in result:
        return 'name'
    return 'interval' if not result['exact'] else 'exact' if result['delta'] == '0' else 'rounded'


def _row(row, needed, allowed, what):
    """表の 1 行。空のセルは書かなかったのと同じ。数はそのまま、ほかは文字だけ。"""
    if not isinstance(row, dict) or set(row) - set(allowed):
        raise ValueError('%s の列は %s' % (what, '・'.join(allowed)))
    row = {k: v for k, v in row.items() if v is not None and v != ''}
    if set(needed) - set(row):
        raise ValueError('%s に %s が必要' % (what, '・'.join(needed)))
    for key, v in row.items():
        if type(v) not in ((str, int, float) if key in ('value', 'unit', 'expression', 'minimum', 'maximum') else (str,)) or not str(v).strip() or len(str(v)) > 1024 or '\n' in str(v):
            raise ValueError('%s の %s は 1 行の文字' % (what, key))
    return {k: str(v).strip() for k, v in row.items()}


def calculate(value):
    """🧮 TOON の部品 calculation を計算する。どのリポジトリの原稿でも、同じ表がそのまま使える。

        calculation:
          title: 理想気体の体積
          symbols[2]{symbol,label,value,unit}:
            n,物質量,2,mol
            T,温度,25,°C
          results[1]{symbol,label,expression,unit}:
            V,体積,n * R_gas * T / (1 atm),L

    symbols は値の決まった記号、results は上から順に計算する式（必須）。前の行の symbol は次の行で使える。表に書いた記号は、式の中では
    同じ綴りの単位（T はテスラ）より優先し、掛け算は * で書く。単位の列はいつも単位。title・condition・digits（有効桁）・counts（円・個の
    ように数えるだけの単位）は省ける。results の expect は書き手の見込み（_outcome の語）で、違えばその行の ok が偽になる。
    id・role を使う原稿では、全行に重複しない英小文字 snake_case の id と label、symbols に role (variable / constant) を書く。
    symbol は式の束縛記号（ギリシャ文字も可）、id は文書内の安定した識別名であり、式の代入や単位の推定には使わない。
    symbols の minimum・maximum はその unit での数値の包含範囲（必要な境界だけ）。定義域外を拒否する。
    戻り値は {title, condition, symbols, results, graph}。results の行は書いた列に ok・kind・shown（見せる値）・si・delta・error を足したもの。
    🕸️ 行の uses（式に出た表の記号）・constants（式に出た物理定数）・shown_unit（見せる単位）と graph（どの列が何か）で、ONTO の
    knowledgegraph.table_graph が答えをそのままグラフとして読む。原稿にグラフ用の項目は書かない。
    計算できない行は止めずに error で返し、表の形の誤りは ValueError。"""
    if not isinstance(value, dict) or set(value) - set(_CALC_KEYS):
        raise ValueError('calculation の項目は %s' % '・'.join(_CALC_KEYS))
    rows, symbols, counts, digits = value.get('results'), value.get('symbols') or [], value.get('counts') or [], value.get('digits', 15)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 32 or not isinstance(symbols, list) or len(symbols) > 32:
        raise ValueError('results は 1〜32 行、symbols は 32 行まで')
    if type(digits) is not int or not 1 <= digits <= 100:
        raise ValueError('digits は 1〜100 の整数')
    texts = {k: value.get(k) or '' for k in ('title', 'condition')}
    if any(not isinstance(v, str) or len(v) > 1024 for v in texts.values()) or not isinstance(counts, list) or len(counts) > 8 or any(not isinstance(c, str) for c in counts):
        raise ValueError('title・condition は文字、counts は単位の並び（8 つまで）')
    semantic = any(isinstance(row, dict) and bool({'id', 'role', 'minimum', 'maximum'} & row.keys()) for row in (*symbols, *rows))
    used_ids = set()

    def limits(row, number):
        if not ('minimum' in row or 'maximum' in row):
            return
        try:
            bounds = []
            for k in ('minimum', 'maximum'):
                if k not in row:
                    bounds.append(None)
                    continue
                if len(row[k]) > 128 or not re.fullmatch(r'[-+]?%s(?:/%s)?' % (_NUM, _NUM), row[k]):
                    raise ValueError
                q = evaluate('(%s)' % row[k], reg)[0]
                if q.r or q.d != DIM0:
                    raise ValueError
                bounds.append(q.m)
            if any(k in row and n is None for k, n in zip(('minimum', 'maximum'), bounds)):
                raise ValueError
            low, high = bounds
            # Read the number through the exact calculator too: input limits and the quantity use identical syntax.
            n = evaluate('(%s)' % number, reg)[0]
            if low is not None and high is not None and low > high:
                raise ValueError
        except (ValueError, ZeroDivisionError, CalcError):
            raise ValueError('id %s の定義域は有効な数値の範囲が必要' % row['id']) from None
        if n.r or (low is not None and n.m < low) or (high is not None and n.m > high):
            raise ValueError('id %s の値が定義域外' % row['id'])

    def identify(row, role):
        if not semantic:
            return
        key = row.get('id', '')
        if not _CALC_ID.fullmatch(key) or len(key) > 128 or key in used_ids:
            raise ValueError('id は重複のない英小文字 snake_case（128 字まで）: %s' % key)
        if not row.get('label'):
            raise ValueError('id %s に label が必要' % key)
        if role is None and row.get('role') not in ('variable', 'constant'):
            raise ValueError('symbols の role は variable または constant: %s' % key)
        if row.get('symbol') and SYN.get(plain(row['symbol']), plain(row['symbol'])) in PHYSICAL | {'pi'}:
            raise ValueError('物理定数の記号を再定義できない: %s' % row['symbol'])
        used_ids.add(key)
        if role is not None:
            row['role'] = role

    reg, names, said, out = Reg(), {}, {}, {**texts, 'symbols': [], 'results': []}
    out['graph'] = {'type': 'Calculation', 'name': 'title',
                    'nodes': [{'table': table, 'id': 'id' if semantic else 'symbol', 'type': 'Quantity', 'name': 'label'} for table in ('symbols', 'results')],
                    'edges': [{'table': 'results', 'column': 'uses', 'relation': 'uses', 'type': 'Quantity'},
                              {'table': 'results', 'column': 'constants', 'relation': 'uses', 'type': 'Constant'},
                              *({'table': table, 'column': 'shown_unit', 'relation': 'measuredIn', 'type': 'Unit'} for table in ('symbols', 'results'))]}

    def named(symbol, q=None, ident=None):                              # 記号は、単位とぶつからない別の綴りで表に入れる
        key = plain(symbol)
        if not re.fullmatch(r'[^\W\d]\w*', key) or key in FUNCS or key in ('pi', 'to', 'in') or re.fullmatch(r'_sym\d+', key):
            raise ValueError('記号は文字で始まる 1 語: %s' % symbol)
        if key in names:
            raise ValueError('記号が重複: %s' % symbol)
        names[key], said[key] = '_sym%d' % len(names), ident or symbol
        if q is not None:
            reg.t[names[key]] = (q, False)

    def swapped(text):
        """式の中の記号を差し替える。記号がなければ、書いたまま返す。"""
        if not names:
            return text
        if re.search('[;；]', text):
            raise ParseError('; は symbols や、前の行の記号と一緒には使えない')
        toks = tokenize(text)
        for i, (kind, word) in enumerate(toks):
            if kind == 'i' and re.fullmatch(r'_sym\d+', word):
                raise ParseError('内部の記号は式に書けない: %s' % word)
            if kind == 'i' and word in names:
                if i and (toks[i - 1][0] != 'o' or toks[i - 1][1] == ')') or i + 1 < len(toks) and (toks[i + 1][0] != 'o' or toks[i + 1][1] == '('):
                    raise ParseError('%s はこの表の記号（掛け算は * で書く。単位としては使えない）' % word)
                if names[word] not in reg.t:
                    raise CalcError('%s は計算できていない' % word)
        return ' '.join(names.get(w, w) if k == 'i' else w for k, w in toks) if any(k == 'i' and w in names for k, w in toks) else text

    def in_si(lines, got, shown):
        """🔒 SI 基本単位での値。もう SI 基本単位で見せているものには添えない。"""
        if not any(x.startswith('🔒') for x in lines):
            return ''
        mark, text = _scientific(F(got['si']['mid']), digits)
        text = '%s %s %s' % (mark if got['exact'] else '≈', text, got['si']['unit'])
        return text if text != shown else ''

    try:
        for name in counts:
            reg.add_dim(name)
    except CalcError as e:
        raise ValueError('counts: %s' % e) from None
    for row in symbols:
        row = _row(row, ('symbol', 'value'), _SYMBOL_KEYS, 'symbols')
        identify(row, None)
        number, unit = plain(row['value']).strip(), row.get('unit', '1')
        number = re.sub(r'\((\d+/\d+)\)$', r'\1', number)             # ⅓ は (1/3) にそろっている
        if not re.fullmatch('[-+]?%s(?:/%s)?' % (_NUM, _NUM), number):
            raise ValueError('symbols の value は数か分数（単位は unit の列、計算は results）: %s' % row['value'])
        limits(row, number)
        number = '(%s)' % number if '/' in number else number          # 1/3 m は 1 ÷ (3 m) なので、分数は括弧でまとめる
        try:
            text = number if unit == '1' else '%s %s' % (number, unit)
            try:
                q = evaluate(text, reg)[0]
            except CalcError:                               # 1/s のように数で始まる単位
                text = '(%s)*(%s)' % (number, unit)
                q = evaluate(text, reg)[0]
            if not isinstance(q, Q):
                raise CalcError('1 つの量を書く')
            si = in_si(*run(text, reg, digits, False, None if unit == '1' else unit), '= %s %s' % (row['value'], unit))
        except CalcError as e:
            raise ValueError('symbols の %s: %s' % (row['symbol'], e)) from None
        named(row['symbol'], q, row.get('id'))
        out['symbols'].append({**row, 'si': si, 'shown_unit': '' if unit == '1' else shown_unit(unit)})
    for row in rows:
        row = _row(row, ('expression',), _ROW_KEYS, 'results')
        identify(row, 'result')
        text, unit = row['expression'], row.get('unit')
        bare = unit == '1'
        try:
            line = swapped(text)
            if not names and not unit and not counts:
                got = answer(text, digits)                   # 変数名の単位（length_m）も読む
                if not got['ok']:
                    raise CalcError(got['error'])
            else:
                lines, got = run(line, reg, digits, False, None if bare else unit)
                got['lines'] = lines
                if bare and not got['dimensionless']:
                    raise CalcError('🧭 単位が残る: %s' % got.get('dim', ''))
            if row.get('symbol') and got.get('kind') == 'eq':
                raise CalcError('等式の結果は記号にできない')
            got = {**got, 'ok': True}
        except CalcError as e:
            got = {'ok': False, 'error': str(e)}
        kind = _outcome(got)
        words = dict.fromkeys(w for part in re.split('[;；]', text) for k, w in tokenize(part) if k == 'i') if got['ok'] else ()
        done = {**row, 'kind': kind, 'ok': kind == row['expect'] if 'expect' in row else kind not in ('rejected', 'unequal'), 'shown': '', 'si': '', 'delta': '',
                'uses': [said[w] for w in words if w in said], 'constants': list(dict.fromkeys(SYN.get(w, w) for w in words if w not in said and (w in PHYSICAL or semantic and SYN.get(w, w) == 'pi'))),
                'shown_unit': shown_unit(got.get('unit') or '')}
        if kind == 'rejected':
            done['error'] = got['error']
        elif kind == 'name':
            done['shown'] = shown_unit(got['unit'])
        elif kind in ('equality', 'unequal'):
            done['shown'] = '左辺 = 右辺' if kind == 'equality' else '等しいか判定できない' if got['equal'] is None else '左辺 %s 右辺' % '><'[got['order'] < 0]
        else:
            label = shown_unit(got['unit'])
            done['shown'] = ('%s %s %s' % ('=' if kind == 'exact' else '≈', got['shown'], label)).rstrip()
            done['si'] = in_si(got['lines'], got, done['shown'])
            if kind == 'rounded':
                done['delta'] = ('≈ %s %s' % (_bound(F(got['delta']), F(got['delta']) > 0), label)).rstrip()
            elif kind == 'interval':
                done['delta'] = ('[%s, %s] %s' % (_bound(F(got['delta_lo']), False), _bound(F(got['delta_hi']), True), label)).rstrip()
        if row.get('symbol'):
            named(row['symbol'], None if kind == 'rejected' else _absolute(*evaluate(line, reg)[::2]), row.get('id'))
        out['results'].append(done)
    return out


def calculation_markdown(value):
    """🧮 calculate の結果を Markdown の表 1 つにする。HTML もターミナルも、使う側の Markdown が描く（図や色はここで決めない）。
    書かれていない列は出さない。計算できない行は ❌ と理由、見込み（expect）と違う行は ⚠️ を付ける。"""
    done = calculate(value)

    def cell(text):
        return text.replace('\\', '\\\\').replace('|', '\\|')

    def code(text):
        return '`%s`' % text.replace('`', "'").replace('|', '\\|') if text else ''

    lines = []
    semantic = done['graph']['nodes'][0]['id'] == 'id'

    def metadata(row):
        domain = ' ≤ '.join([*([row['minimum']] if 'minimum' in row else []), row.get('symbol', '値'),
                              *([row['maximum']] if 'maximum' in row else [])]) if 'minimum' in row or 'maximum' in row else ''
        return [_CALC_ROLES[row['role']], code(row['id']), code('、'.join(row.get('constants', []))), code(domain)] if semantic else ['', '', '', '']

    for row in done['symbols']:
        unit = row.get('unit', '1')
        lines.append([code(row['symbol']), row.get('label', ''), '', '', row['value'] + ('' if unit == '1' else ' ' + shown_unit(unit)), '', row['si'], *metadata(row)])
    for row in done['results']:
        shown = '❌ ' + row['error'] if row['kind'] == 'rejected' else row['shown']
        if not row['ok'] and 'expect' in row:
            shown = '⚠️ 見込み %s と違う: %s' % (row['expect'], shown)
        elif row['kind'] == 'unequal':
            shown = '❌ ' + shown
        lines.append([code(row.get('symbol', '')), row.get('label', ''), row.get('premise', ''), code(row['expression']), shown, row['delta'], row['si'], *metadata(row)])
    heads = ('記号', '内容', '前提', '式', '値', 'δ', '🔒 SI 基本単位', '区分', '識別名', '参照定数', '定義域')
    order = (7, 0, 1, 3, 4, 10, 2, 8, 9, 5, 6) if semantic else range(len(heads))
    keep = [i for i in order if any(line[i] for line in lines)]
    table = ['| %s |' % ' | '.join(row) for row in ([heads[i] for i in keep], ['---'] * len(keep), *([cell(line[i]) if i in (1, 2, 4) else line[i] for i in keep] for line in lines))]
    return '\n\n'.join([*(['**%s**' % done['title']] if done['title'] else []), *([done['condition']] if done['condition'] else []), '\n'.join(table)]) + '\n'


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
