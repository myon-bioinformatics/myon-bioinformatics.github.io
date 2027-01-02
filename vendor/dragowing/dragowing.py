"""🐉 DRAgoWing: 記録 → 図の JSON と HTML（標準ライブラリだけの単一ファイル）。

    python dragowing.py RESULTS [--out DIR] [--svg]     # 📈 index.html・propositions.html（と svg/）
    python dragowing.py RESULTS --forms [--id P1]       # 🧾 四つの形の 2×2（文字）
    python dragowing.py --ffss RECORDS [--out DIR]      # 📊 FFSS の図（ffss.html と svg/F<NN>_*.svg）
    python dragowing.py PAGE.html [--tag div]           # 🔢 HTML の要素を数える（ブラウザなし）
    python dragowing.py --png-info IMAGE.png           # PNG/APNG の先頭画像とコマ数
    python dragowing.py --figure-svg FIGURE.json        # 図の JSON/TOON → SVG（標準出力）

判定はやり直さない。図は plotly の figure JSON で、HTML はブラウザの plotly.js、SVG は DRAgoWing の
``static_svg``（dragolib/static_svg.py、Chrome なし）が描く。ページの文章は自作の ``markdown.py``
（vendor/markdown）。PNG/APNG の読み書きは ``png()``（dragolib/png.py）へ委譲する。
図の SVG 描画を PNG に変換しない（スクショは BrowserTestKit の持ち物）。

``python -m dragowing`` もこの単一ファイルを実行する。
Python からも Node（py_launch）からも、関数の名前で呼べる（main・count_elements・load_overlap・
heatmap_figure・graph_figure・write_ffss・render_report など）。
"""
from __future__ import annotations

import argparse, base64, colorsys, hashlib, html, http.client, importlib, importlib.util, json, math, operator, re, sys, tempfile
import urllib.error, urllib.parse, urllib.request
from collections import Counter, deque
from copy import deepcopy
from fractions import Fraction
from functools import lru_cache, reduce
from html import escape
from html.parser import HTMLParser
from math import ceil
from pathlib import Path
from types import MappingProxyType


# ====================================================================================================
# 🔢 HTML の要素を数える（html.parser、ブラウザなし）
# ====================================================================================================

class _Counter(HTMLParser):
    def __init__(self, names: set[str] | None):
        super().__init__()
        self.names = names
        self.counts: dict[str, int] = {}

    def handle_starttag(self, tag: str, attrs) -> None:
        if self.names is not None and tag not in self.names:
            return
        self.counts[tag] = self.counts.get(tag, 0) + 1


def count_elements(html: str, tag_names: tuple[str, ...] | None = None) -> dict[str, int]:
    """Return a map of tag name to open-tag count. ``tag_names`` limits which tags are counted."""
    names = set(tag_names) if tag_names else None
    parser = _Counter(names)
    parser.feed(html)
    parser.close()
    return parser.counts


# ====================================================================================================
# 📒 記録（結果ディレクトリの JSONL を記録の順のまま読む）
# 結果ディレクトリの JSONL を、記録の順のまま読む。
# ====================================================================================================

def read_jsonl(path: Path) -> list[dict]:
    """単独配布の --forms でも使える標準ライブラリの読み込み。"""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"結果が読めない: {path.name}")
    with path.open(encoding="utf-8") as lines:
        return [json.loads(line) for line in lines if line.strip()]


@lru_cache(maxsize=1)
def _json_structure():
    return _dragolib().load_vendored("dragowing_json_structure", _distribution_source(
        "vendor/ironmate/ironlib/json_structure.py", "dragolib/_iron_backend/ironlib/json_structure.py"))


def read_rows(path: Path, *, context: str = "stdlib overlap") -> list[dict]:
    """重なりと FFSS の記録は Ironmate で物理行ごとに検証する。"""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"結果が読めない: {path.name}")
    with path.open("rb") as lines:
        try:
            return list(_json_structure().iter_jsonl(lines, skip_blank=True))
        except ValueError as exc:
            raise ValueError(f"{context} ({path.name}): {exc}") from exc


def select_items(items: list[dict], present: dict[str, bool], ids: list[str] | None) -> list[dict]:
    """--id の順。式 ID で sets.jsonl が無いときは、結果に無いとは書かない。"""
    if not ids:
        return list(items)
    chosen = []
    # Index only conventional string IDs, and only for batches of at least eight lookups.
    # Unusual record IDs keep the original equality-based behavior.
    index = None
    if len(ids) >= 8 and all(type(item.get("id")) in (str, type(None)) for item in items):
        index = {}
        for item in items:
            index.setdefault(item.get("id"), []).append(item)
    for ident in ids:
        needed = "sets.jsonl" if ident.startswith("E") else "propositions.jsonl" if ident.startswith("P") else None
        if needed and not present.get(needed):
            raise FileNotFoundError(f"結果が読めない: {needed}")
        hit = index.get(ident, []) if index is not None else [item for item in items if item.get("id") == ident]
        if not hit:
            raise ValueError(f"{ident} は判定済みの結果にない")
        chosen.extend(hit)
    return chosen


def read_ffss(path) -> dict[tuple[str, str], list[dict]]:
    """FFSS の ``run`` / ``verify --jsonl`` の記録を (実験 ID, run) ごとの行に（記録の順のまま）。"""
    out: dict[tuple[str, str], list[dict]] = {}
    for index, row in enumerate(read_rows(path, context="FFSS"), 1):
        if not isinstance(row, dict) or any(not isinstance(row.get(k), str) for k in ("id", "run")):
            raise ValueError(f"FFSS record {index}: id and run must be strings")
        out.setdefault((row["id"], row["run"]), []).append(row)
    return out


# ====================================================================================================
# 🌐 Plotly.js（jsDelivr の CDN、埋め込み用の取得）
# Plotly.js for DRAgoWing HTML (jsDelivr, exact version + SRI sha384).
#
# Figure JSON/initialization remains DRAgoWing-owned. The version matches
# dragolib/static_svg.PLOTLY_JS; the hash is of package/plotly.min.js in the npm
# tarball (checked against npm's sha512 integrity). Bump both together.
# ====================================================================================================

# BEGIN DRAgoWing Plotly runtime
PLOTLY_JS_URL = "https://cdn.jsdelivr.net/npm/plotly.js-dist-min@4.1.2/plotly.min.js"
PLOTLY_JS_SRI = "sha384-hHv6D3tTUUBpp4tVv6t2Dc3oGuRhphmWOTKUR8jWyN0Pnon1g3iebKCNDNmKmxo8"
PLOTLY_JS_MAX_BYTES = 8 * 1024 * 1024


def verify_plotly_js(raw: bytes) -> bytes:
    """Return CDN bytes or fail before any decoding, caching or execution."""
    if not isinstance(raw, bytes):
        raise TypeError("Plotly.js payload must be bytes")
    if not raw:
        raise RuntimeError("Plotly.js CDN returned an empty body")
    if len(raw) > PLOTLY_JS_MAX_BYTES:
        raise RuntimeError(f"Plotly.js exceeds {PLOTLY_JS_MAX_BYTES} byte limit")
    if "sha384-" + base64.b64encode(hashlib.sha384(raw).digest()).decode() != PLOTLY_JS_SRI:
        raise RuntimeError("Plotly.js bytes do not match PLOTLY_JS_SRI")
    return raw


def _fetch_plotly_bytes(*, timeout: float, user_agent: str) -> bytes:
    """Explicitly fetch the allowlisted jsDelivr bundle with a bounded read.

    Rendering helpers do not call this function. Consumers own successful-byte
    caching; cached/local bytes can be checked with verify_plotly_js().
    """
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be finite and positive")
    request = urllib.request.Request(
        PLOTLY_JS_URL, headers={"User-Agent": user_agent},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", None)
            if status is None:
                status = getattr(response, "getcode", lambda: 200)()
            if status != 200:
                raise RuntimeError(f"Plotly.js CDN returned HTTP {status} for {PLOTLY_JS_URL}")
            raw = response.read(PLOTLY_JS_MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Plotly.js CDN request failed: HTTP {exc.code} {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Plotly.js CDN request failed: {exc.reason}") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise RuntimeError(f"Plotly.js CDN request failed: {exc}") from exc
    return verify_plotly_js(raw)


def _plotly_initializer(div_id: str, spec_expression: str, config_expression: str) -> str:
    """Build the initializer from caller-serialized JS expressions."""
    identity = json.dumps(div_id, ensure_ascii=True).replace("<", "\\u003c")
    return (
        f'(function(){{var s={spec_expression};var el=document.getElementById({identity});'
        f'if(el&&window.Plotly){{window.Plotly.newPlot(el,s.data,s.layout,{config_expression});}}}})();'
    )
# END DRAgoWing Plotly runtime

_PLOTLY_JS_CACHE: bytes | None = None


def reset_plotly_js_cache() -> None:
    """Clear the in-process embed cache (tests only)."""
    global _PLOTLY_JS_CACHE
    _PLOTLY_JS_CACHE = None


def _classic_script(source: str) -> str:
    if re.search(r"</script(?=[\s/>])", source, re.IGNORECASE):
        raise ValueError("script contains HTML script end tag")
    return "<script>%s</script>" % source


def fetch_plotly_js() -> str:
    """Fetch Plotly.js bytes from jsDelivr and cache successful responses only."""
    global _PLOTLY_JS_CACHE
    if _PLOTLY_JS_CACHE is None:
        raw = _fetch_plotly_bytes(timeout=60.0, user_agent="dragowing/plotly_cdn (Plotly embed)")
        _classic_script(raw.decode("utf-8"))
        _PLOTLY_JS_CACHE = raw
    return _PLOTLY_JS_CACHE.decode("utf-8")


def plotly_script_tags(*, embed: bool) -> str:
    config = "<script>window.PlotlyConfig = {MathJaxConfig: 'local'};</script>\n"
    if embed:
        return config + _classic_script(fetch_plotly_js())
    return (
        config
        + '<script src="%s" integrity="%s" crossorigin="anonymous"></script>'
        % (escape(PLOTLY_JS_URL, quote=True), escape(PLOTLY_JS_SRI, quote=True))
    )


# ====================================================================================================
# 🧾 四つの形の 2×2 と条件の論理記号
# 四つの形の 2×2 と、条件の論理記号。
#
# 数は propositions.jsonl / sets.jsonl の forms[].n と forms[].hold だけから数える。
# 判定はやり直さない。図の文は観測で、成立の理由は書かない。
#
#   python dragowing.py <結果フォルダ> --forms --id P1
# ====================================================================================================

FORM_ORDER = ("original", "converse", "inverse", "contrapositive")


def registration_status(item: dict) -> str:
    """Render recorded provenance using QueRyu registration semantics, without importing queryulib.ask."""
    if item.get("posthoc") is True:
        return "事後構成"
    if item.get("preregistered") is True or item.get("preregistered_at") or item.get("preregistration"):
        return "事前登録"
    return "不明"

FORM_LABEL = {
    "original": "元 P→Q",
    "converse": "逆 Q→P",
    "inverse": "裏 ¬P→¬Q",
    "contrapositive": "対偶 ¬Q→¬P",
}


def _forms(item: dict) -> dict[str, dict]:
    return {f.get("form"): f for f in item.get("forms") or [] if isinstance(f, dict)}


def _counts(form: dict | None) -> tuple[int, int] | None:
    if not form:
        return None
    n, hold = form.get("n"), form.get("hold")
    if type(n) is not int or type(hold) is not int or n < 0 or hold < 0 or hold > n:
        return None
    return n, hold


def _agree(values: list[int]) -> int | str | None:
    if not values:
        return None
    if any(v != values[0] for v in values):
        return "不一致:" + "/".join(str(v) for v in values)
    return values[0]


def contingency(item: dict) -> dict[str, int | str | None]:
    """P∧Q, P∧¬Q, ¬P∧Q, ¬P∧¬Q from n and hold.

    Two forms that imply different counts stay as ``不一致`` rather than one of them being picked.
    An empty antecedent (no if and no if_any) makes the ¬P cells 0, because every unit is P.
    """
    forms = _forms(item)
    original, converse = _counts(forms.get("original")), _counts(forms.get("converse"))
    inverse, contra = _counts(forms.get("inverse")), _counts(forms.get("contrapositive"))
    pq, p_not_q, not_p_q, not_p_not_q = [], [], [], []
    if original:
        pq.append(original[1])
        p_not_q.append(original[0] - original[1])
    if converse:
        pq.append(converse[1])
        not_p_q.append(converse[0] - converse[1])
    if contra:
        not_p_not_q.append(contra[1])
        p_not_q.append(contra[0] - contra[1])
    if inverse:
        not_p_not_q.append(inverse[1])
        not_p_q.append(inverse[0] - inverse[1])
    empty_if = not item.get("if") and not item.get("if_any")
    if empty_if:
        not_p_q.append(0)
        not_p_not_q.append(0)
    return {
        "P∧Q": _agree(pq),
        "P∧¬Q": _agree(p_not_q),
        "¬P∧Q": _agree(not_p_q),
        "¬P∧¬Q": _agree(not_p_not_q),
    }


def _cell(value) -> str:
    if value is None:
        return "不明"
    return str(value)


def empty_antecedent(item: dict) -> bool:
    return not item.get("if") and not item.get("if_any")


def format_contingency_cell(item: dict, key: str) -> str:
    """2×2 のマス。空の前件で ¬P 行に置く 0 は注釈付き。"""
    value = contingency(item)[key]
    if empty_antecedent(item) and key in ("¬P∧Q", "¬P∧¬Q") and value == 0:
        return "0（前件が空）"
    return _cell(value)


COUNTEREXAMPLE_PAIR_LABELS = (
    ("original", "contrapositive"),
    ("converse", "inverse"),
)


def _form_cell(form: dict | None) -> str:
    counts = _counts(form)
    if counts is None:
        return "不明"
    n, hold = counts
    return f"{hold}/{n}（反例 {n - hold}）"


def _form_line(name: str, form: dict | None) -> str:
    text = f"{FORM_LABEL[name]}: {_form_cell(form)}"
    if isinstance(form, dict) and "rate" in form:
        text += " rate=" + json.dumps(form.get("rate"), ensure_ascii=False)
    return text


def render_forms_table(item: dict, *, heading: bool = True) -> str:
    """C1. Contingency 2×2, then the four forms as a 2×2. Both carry the registration label."""
    label = registration_status(item)
    forms = _forms(item)
    ident = item.get("id", "")
    lines = []
    if heading:
        lines.extend([f"［{label}］ {ident}", ""])
    lines.extend(
        [
            "|  | Q | ¬Q |",
            "|---|---|---|",
            f"| P | {format_contingency_cell(item, 'P∧Q')} | {format_contingency_cell(item, 'P∧¬Q')} |",
            f"| ¬P | {format_contingency_cell(item, '¬P∧Q')} | {format_contingency_cell(item, '¬P∧¬Q')} |",
            "",
            "|  |  |",
            "|---|---|",
            f"| {_form_line('original', forms.get('original'))} | {_form_line('converse', forms.get('converse'))} |",
            f"| {_form_line('inverse', forms.get('inverse'))} | {_form_line('contrapositive', forms.get('contrapositive'))} |",
        ]
    )
    return "\n".join(lines)


def counterexample_lists_equal(left, right) -> bool:
    """反例配列が同じ単位の並びか。記録の順をそのまま比べる。"""
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    a = left.get("counterexamples") or []
    b = right.get("counterexamples") or []
    if len(a) != len(b):
        return False
    return [row.get("unit") for row in a if isinstance(row, dict)] == [
        row.get("unit") for row in b if isinstance(row, dict)
    ]


def _value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _atom(cond: dict) -> str:
    return f"{cond['col']}{cond['op']}{_value(cond['value'])}"


def _and(conds: list, *, group: bool) -> str | None:
    if not conds:
        return None
    parts = [_atom(c) for c in conds]
    body = " ∧ ".join(parts)
    if group and len(parts) > 1:
        return f"({body})"
    return body


def antecedent(item: dict) -> str | None:
    parts = []
    if item.get("if"):
        text = _and(item["if"], group=False)
        if text:
            parts.append(text)
    groups = []
    for group in item.get("if_any") or []:
        text = _and(group, group=True)
        if text:
            groups.append(text)
    if len(groups) == 1:
        parts.append(groups[0])
    elif groups:
        parts.append("(" + " ∨ ".join(groups) + ")")
    if not parts:
        return None
    return " ∧ ".join(parts)


def consequent(item: dict) -> str | None:
    return _and(item.get("then") or [], group=False)


def _negate(expr: str) -> str:
    return f"¬({expr})"


def logic_lines(item: dict) -> list[str]:
    """C2. if / if_any / then as ∧ ∨ ¬ →. Empty antecedent stays 「条件なし」."""
    ant, cons = antecedent(item), consequent(item)
    if cons is None:
        return ["（then がない）"]
    if ant is None:
        return [
            f"元: ⊤（条件なし） → {cons}",
            f"逆: {cons} → ⊤（条件なし）（未評価）（if も if_any も空）",
            f"裏: ⊥（条件なしの否定） → ¬({cons})（未評価）（if も if_any も空）",
            f"対偶: ¬({cons}) → ⊥（条件なしの否定）",
        ]
    return [
        f"元: {ant} → {cons}",
        f"逆: {cons} → {ant}",
        f"裏: {_negate(ant)} → {_negate(cons)}",
        f"対偶: {_negate(cons)} → {_negate(ant)}",
    ]


def render_logic(item: dict) -> str:
    label = registration_status(item)
    body = "\n".join(logic_lines(item))
    return f"［{label}］ {item.get('id', '')}\n{body}"


def render_item(item: dict) -> str:
    return render_forms_table(item) + "\n\n" + render_logic(item)


def load_items(results: Path) -> tuple[list[dict], dict[str, bool]]:
    present, out = {}, []
    for name in ("propositions.jsonl", "sets.jsonl"):
        path = Path(results) / name
        present[name] = path.is_file()
        if present[name]:
            out.extend(read_jsonl(path))
    if not any(present.values()):
        raise FileNotFoundError(f"結果が読めない: {results}")
    return out, present


def forms_text(results: Path, ident: str | None = None) -> str:
    """🧾 四つの形の 2×2 と条件の論理記号（文字だけ）。ident は P1 / E25 など、省略すると読み込んだ順に全部。"""
    items, present = load_items(results)
    chosen = select_items(items, present, [ident] if ident else None)
    return "\n\n".join(render_item(item) for item in chosen)


# ====================================================================================================
# 🔀 重なりの行評価（標準ライブラリの経路）
# load_overlap 専用の行評価。numpy/polars の代用品や import の差し替えではない。
#
# 検証済みの同型スカラー列の契約を維持する。未対応の入力は拒否する。
# ====================================================================================================

def _kind(value):
    if value is None:
        return None
    if type(value) not in (bool, int, float, str):
        raise ValueError("stdlib overlap は bool/int/float/str/null の列だけ")
    if type(value) is str and any(0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise ValueError("stdlib overlap は Unicode surrogate を扱わない")
    if type(value) is int and not -(1 << 63) <= value < (1 << 63):
        raise ValueError("stdlib overlap の整数は Int64 の範囲だけ")
    if type(value) is float and not math.isfinite(value):
        raise ValueError("stdlib overlap は有限の数だけ")
    return type(value)


def _schema(rows):
    if not rows:
        raise ValueError("空の season.jsonl から型を推論できない")
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError("stdlib overlap は JSON オブジェクトの行だけ")
    schema = {}
    # 検証済みの先頭100行のスキーマ境界を維持する。
    for index, row in enumerate(rows):
        for col, value in row.items():
            if col not in schema:
                _kind(col)
            kind = _kind(value)
            if index < 100:
                kinds = schema.setdefault(col, set())
                if kind is not None:
                    kinds.add(kind)
            elif col not in schema or (kind is not None and kind not in schema[col]):
                raise ValueError(f"stdlib overlap の先頭100行以降で列・型が変わる: {col}")
    for col, kinds in schema.items():
        if not (len(kinds) <= 1 or kinds <= {int, float}):
            raise ValueError(f"stdlib overlap の列に異なる型がある: {col}")
    # source row identity is typed; do not coerce team or season.
    for row in rows:
        if type(row.get("team")) is not str or type(row.get("season")) is not int:
            raise ValueError("stdlib overlap は team が文字列、season が整数の行だけ")
    return schema


def condition_bits(rows: list[dict], conds: list[dict]) -> list[list[bool]]:
    """null / 欠損セルとの比較は全演算子で偽（!= null も偽）。"""
    schema = _schema(rows)
    bits = []
    for cond in conds:
        col, op, value = cond["col"], cond["op"], cond["value"]
        if col not in schema:
            raise ValueError(f"存在しない列: {col}（黙って偽にはしない）")
        if op not in OPS:
            raise ValueError(f"演算子が条件にない: {op}")
        literal = _kind(value)
        kinds = schema[col]
        if literal is not None and kinds and not (
            kinds <= {int, float} and literal in (int, float)
            or kinds == {bool} and literal is bool
            or kinds == {str} and literal is str
        ):
            raise ValueError(f"stdlib overlap は比較の型変換を扱わない: {col}")
        floating = float in kinds or literal is float
        values = [row.get(col) for row in rows]
        if floating:
            # Float64 に丸めた巨大整数の境界は限定経路では扱わない。
            if any(type(v) is int and abs(v) > 2**53 for v in [value, *values]):
                raise ValueError("stdlib overlap の浮動小数比較は整数の絶対値が 2**53 以下だけ")
            values = [float(v) if v is not None else None for v in values]
            value = float(value) if value is not None else None
        compare = OPS[op]
        bits.append([False if v is None or value is None else compare(v, value) for v in values])
    return bits


# ====================================================================================================
# 🔀 条件集合と B クラスの重なり
# 条件集合と B クラスの重なり。行の条件結果を有限分割へ渡す。
#
# 空の比較（JSON の null）は真に数えない。
# 件数は bool 行列の和で、丸めない。
# ====================================================================================================

OPS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge, "==": operator.eq, "!=": operator.ne}


B_COND = {"col": "upper_half", "op": "==", "value": False}
# 領域は 2^n 個。8 個で 256 領域（格子 16×16）。提供元の有限分割もこの範囲に制限する。
MAX_SETS = 8


def _check_count(conds: list[dict]) -> None:
    if not 2 <= len(conds) <= MAX_SETS:
        raise ValueError(f"条件集合は 2 個から {MAX_SETS} 個にする（B クラスを含む）。受け取った数: {len(conds)}")


def is_b(cond: dict) -> bool:
    return cond.get("col") == "upper_half" and cond.get("op") == "==" and cond.get("value") is False


def label_of(cond: dict) -> str:
    if is_b(cond):
        return "B (upper_half==false)"
    return _atom(cond)


def _key(cond: dict) -> tuple:
    return (cond["col"], cond["op"], json.dumps(cond["value"], ensure_ascii=False, sort_keys=True))


def parse_cond(text: str) -> dict:
    try:
        col, op, raw = text.split(",", 2)
    except ValueError:
        raise ValueError(f"条件の書き方は col,op,値（JSON）。例: rd,>,0 。受け取ったもの: {text}") from None
    if op not in OPS:
        raise ValueError(f"演算子が条件にない: {op}")
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"値は JSON: {text}") from exc
    return {"col": col, "op": op, "value": value}


def default_conditions(items: list[dict], rows: list[dict]) -> list[dict]:
    """propositions の if をファイル順に見て、列がある原子を 2 個まで。最後に B クラスを足す。"""
    have = set(rows[0]) if rows else set()
    chosen: list[dict] = []
    seen = set()
    for item in items:
        for cond in item.get("if") or []:
            if not isinstance(cond, dict) or cond.get("col") not in have or cond.get("op") not in OPS:
                continue
            if "value" not in cond:
                continue
            key = _key(cond)
            if key in seen:
                continue
            seen.add(key)
            chosen.append({"col": cond["col"], "op": cond["op"], "value": cond["value"]})
            if len(chosen) == 2:
                break
        if len(chosen) == 2:
            break
    if not any(is_b(cond) for cond in chosen):
        if "upper_half" not in have:
            raise ValueError("upper_half が season.jsonl にない")
        chosen.append(dict(B_COND))
    _check_count(chosen)
    return chosen


def finalize_conditions(user: list[dict] | None, items: list[dict], rows: list[dict]) -> list[dict]:
    if not user:
        return default_conditions(items, rows)
    chosen = [{"col": c["col"], "op": c["op"], "value": c["value"]} for c in user]
    if not any(is_b(cond) for cond in chosen):
        if not rows or "upper_half" not in rows[0]:
            raise ValueError("upper_half が season.jsonl にない")
        chosen.append(dict(B_COND))
    _check_count(chosen)
    return chosen


def _overlap_region(pattern: tuple, labeled: list[dict], indexes: list[int]) -> dict:
    name = "外" if not any(pattern) else " ∧ ".join(
        labeled[i]["label"] if on else f"¬({labeled[i]['label']})" for i, on in enumerate(pattern)
    )
    return {"name": name, "bits": list(pattern), "count": len(indexes), "unit_index": indexes}


def _overlap_regions(labeled: list[dict], bits: list[list[bool]], row_count: int) -> list[dict]:
    """Attach drawing labels to the canonical finite row-index partition."""
    provider = _dragolib().load_vendored("dragowing_finite_partition", _distribution_source(
        "vendor/pythdragoras/pythlib/finite_partition.py",
        "dragolib/_partition_backend/pythlib/finite_partition.py"))
    signatures = (tuple(column[index] for column in bits) for index in range(row_count))
    return [_overlap_region(pattern, labeled, indices) for pattern, indices in
            provider.partition_signatures(signatures, width=len(labeled))]


def _overlap_result(rows: list[dict], labeled: list[dict], bits: list[list[bool]], regions: list[dict]) -> dict:
    columns = []
    for cond in labeled:
        if cond["col"] not in columns:
            columns.append(cond["col"])
    if "upper_half" not in columns:
        columns.append("upper_half")
    units = []
    for index, row in enumerate(rows):
        units.append(
            {
                "index": index,
                "unit": f"{row['team']}-{row['season']}",
                "league": row["league"],
                "team": row["team"],
                "team_name": row["team_name"],
                "season": row["season"],
                "upper_half": row["upper_half"],
                "in_set": [bits[i][index] for i in range(len(labeled))],
                "values": {col: row.get(col) for col in columns},
            }
        )
    if sum(region["count"] for region in regions) != len(rows):
        raise ValueError("領域の件数の和が行数と合わない")
    return {"conditions": labeled, "columns": columns, "units": units, "regions": regions, "matrix": bits}


def load_overlap(path: Path, conds: list[dict]) -> dict:
    """条件行列と領域の件数。入力契約は docs/overlap-stdlib.md、分割は正規 PythDRagoras の有限分割。"""
    if len(conds) > MAX_SETS:
        raise ValueError(f"overlap supports 0 through {MAX_SETS} conditions")
    return _overlap_from_rows(read_rows(Path(path)), conds)


def _overlap_from_rows(rows: list[dict], conds: list[dict]) -> dict:
    labeled = [{**cond, "label": label_of(cond)} for cond in conds]
    bits = condition_bits(rows, labeled)
    regions = _overlap_regions(labeled, bits, len(rows))
    return _overlap_result(rows, labeled, bits, regions)


# ====================================================================================================
# 📈 図の JSON（軌跡・球団×年）、📊 FFSS の図、🖼️ SVG（static_svg）
# 記録された値の Plotly 図 JSON（data / layout）。あてはめ、平滑化、階級への丸めはしない。
# ====================================================================================================

A_COLOR = "#1f77b4"
B_COLOR = "#d62728"
LINE_COLOR = "#9aa0a6"
# 図とページで共通。メイリオが無い環境（Mac・iPhone・Linux）では OS 既定の sans-serif になる。
# メイリオは再配布できないので、フォントファイルは同梱しない。
FONT = "Meiryo, メイリオ, sans-serif"
LINE_DASHES = ("solid", "dash", "dot", "dashdot", "longdash")   # every line style a figure accepts



def class_mark(upper) -> tuple[str, str]:
    """upper_half の true/false を A/B と色にする。null は B にしない。"""
    if upper is True:
        return A_COLOR, "A"
    if upper is False:
        return B_COLOR, "B"
    return "#888888", ""


def _clear(layout):
    """🪟 Transparent by default (paper, plot area, every 3D scene): the page, light or dark, shows through.

    A background the constructor or caller already set wins; the browser (Plotly.js) and the static SVG
    (static_svg) read the same explicit values, so neither falls back to its own white.
    """
    for key in ("paper_bgcolor", "plot_bgcolor"):
        layout.setdefault(key, "rgba(0,0,0,0)")
    for key, scene in layout.items():
        if key.startswith("scene") and isinstance(scene, dict):
            scene.setdefault("bgcolor", "rgba(0,0,0,0)")
    return layout


def _ink(spec, ink):
    """🖋️ One text colour (#RRGGBB) for every word of a drawn figure: the layout font, title, axes, legend, annotations,
    3D scenes, plus the grid/zero lines and the neutral dark strokes (anchors, dials) that stood for the old ink, so the figure
    reads on a dark page too. Annotation boxes lose their white fill. ``None`` leaves the spec as built; GIFs keep their canvas."""
    if ink is None or spec["layout"].get("meta", {}).get("gif"):
        return spec
    ink = _figure_color(ink)
    neutral = {"#1a1a1a", "#182b43", "#222222", "#444", "#444444", "#555555"}

    def walk(node, key=""):
        if isinstance(node, list):
            for item in node:
                walk(item, key)
            return
        if not isinstance(node, dict):
            return
        if key in ("font", "tickfont") and "color" in node:
            node["color"] = ink
        if key in ("line", "marker") and str(node.get("color", "")).lower() in neutral:
            node["color"] = ink
        if key == "annotations":
            node.update(bgcolor="rgba(0,0,0,0)", arrowcolor=ink)
        if re.fullmatch(r"[xyz]axis\d*", key):
            node.update(gridcolor=_rgba(ink, .25), zerolinecolor=_rgba(ink, .6), linecolor=ink)
        for k, v in node.items():
            walk(v, k)

    layout = spec["layout"]
    layout["font"] = {**layout.get("font", {}), "color": ink}
    walk(layout)
    walk(spec["data"])
    if sum(int(ink[k:k + 2], 16) for k in (1, 3, 5)) > 382:
        # 🌗 a light ink means a dark page: graph_figure's edge_outline "auto" outlines turn 20 % lighter (away from
        # it); a 2D ribbon's inside keeps its alpha (the page shows through) and a line with no outline ≥ .8 of it,
        # as a thin one does, or a dark hue would vanish into the page (3D, still opaque: mixed toward black)
        for trace in spec["data"]:
            meta = trace.get("meta")
            if isinstance(meta, dict) and "hue" in meta:
                if meta.get("role") == "outline" or "fillcolor" in trace:
                    trace["line"]["color"] = _mix(meta["hue"], "#ffffff", .8)
                elif trace["type"] == "scatter":
                    if "opacity" in trace:
                        trace["opacity"] = max(meta["pale"], .8)
                else:
                    trace["line"]["color"] = _mix(meta["hue"], "#000000",
                                                  meta["pale"] if meta["framed"] else max(meta["pale"], .8))
    for trace in spec["data"]:
        if "under" in (trace.get("meta") or {}):
            # 🔤 graph text judged again for this ink on its page (a light ink: a dark page, taken as black)
            _legible(spec, trace, "#000000" if sum(int(ink[k:k + 2], 16) for k in (1, 3, 5)) > 382 else "#ffffff", ink)
    return spec


def figure_illumination(spec: dict, *, colors=(), night: str = "#0b1030", glow: float = 3, cycle_s=None) -> dict:
    """💡 Any drawn figure as an illumination at night: a display-only copy, the data and geometry as built.

    It reads no kind and no role, so a stick figure, a graph, a bar chart or a map take it alike:

    - 🌃 the paper and the plot area are ``night`` (opaque, so the figure is its own page on any theme),
    - 🔤 words, axes and the neutral strokes are one pale ink (``_ink``),
    - 🎨 every other colour is changed by one rule. With no ``colors`` it keeps its hue and becomes that hue's tube light
      (full saturation, lightness .6 to .75). With ``colors`` (#RRGGBB, 1..24) the figure's distinct colours, in the order
      they first occur, take them in turn and start over: one mark's colour everywhere stays one colour. An alpha stays.
    - ✨ ``glow`` (0..12 px) is how far each mark's own colour shines around it (0: none),
    - 🔁 ``cycle_s`` (1..600 s, or None) turns every hue once around in that time, as a colour-changing display does; a
      reader who asked for reduced motion gets the still figure.

    static_svg draws the last two from ``layout.meta.illumination``; Plotly's own host shows the colours without them.
    A GIF keeps its canvas, as for ``ink``.
    """
    if spec["layout"].get("meta", {}).get("gif"):
        return spec
    colors = [_figure_color(color) for color in ([colors] if isinstance(colors, str) else list(colors))]
    if len(colors) > 24:
        raise ValueError("illumination colors are 1..24 #RRGGBB values")
    night = _figure_color(night)
    if type(glow) not in (int, float) or not 0 <= glow <= 12:
        raise ValueError("illumination glow is 0..12 px")
    if cycle_s is not None and (type(cycle_s) not in (int, float) or not 1 <= cycle_s <= 600):
        raise ValueError("illumination cycle_s is 1..600 seconds or null")
    ink = "#f4f7ff"
    spec = _ink(deepcopy(spec), ink)
    found = re.compile(r"#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}|rgba?\(([^)]*)\)")
    seen = {}

    def lit(color):
        channels = static_svg()._rgb(color)
        solid = "#" + "".join(f"{v:02x}" for v in channels)
        if solid == ink:
            return solid
        if colors:
            return colors[seen.setdefault(solid, len(seen)) % len(colors)]
        hue, light, saturation = colorsys.rgb_to_hls(*(v / 255 for v in channels))
        if saturation < .1:   # a grey has no hue to light: the pale ink's own tube
            return ink
        return "#" + "".join(f"{round(v * 255):02x}" for v in colorsys.hls_to_rgb(hue, min(max(light, .6), .75), 1))

    def change(value):
        if not isinstance(value, str) or not found.fullmatch(value.strip()):
            return value
        parts = found.fullmatch(value.strip())[1]
        alpha = parts.split(",")[3].strip() if parts and parts.count(",") == 3 else None
        if alpha is not None and float(alpha) == 0:
            return value
        return lit(value) if alpha is None else _rgba(lit(value), float(alpha))

    def walk(node):
        for key, value in (node.items() if isinstance(node, dict) else enumerate(node)):
            if isinstance(value, (dict, list)):
                if key in ("color", "colors", "fillcolor", "colorway") and isinstance(value, list):
                    node[key] = [change(item) for item in value]
                elif key == "colorscale" and isinstance(value, list):
                    node[key] = [[stop, change(color)] for stop, color in value]
                else:
                    walk(value)
            elif isinstance(key, str) and (key == "color" or key.endswith("color")) and key not in (
                    "paper_bgcolor", "plot_bgcolor", "gridcolor", "zerolinecolor"):
                node[key] = change(value)

    layout = spec["layout"]
    layout.setdefault("colorway", list(static_svg()._theme(layout)["colorway"]))   # a trace that named no colour
    walk(spec["data"])
    walk(layout)
    layout.update(paper_bgcolor=night, plot_bgcolor=night)
    layout["meta"] = {**(layout.get("meta") or {}), "illumination": {"glow": glow, "cycle_s": cycle_s}}
    return spec


def _contrast(a, b):
    """WCAG 2 contrast ratio of two #RRGGBB colours (1..21)."""
    def lum(c):
        v = [int(c[k:k + 2], 16) / 255 for k in (1, 3, 5)]
        v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


def _legible(spec, trace, page, ink):
    """🔤 Make one kind of text read on ``page``: a graph's text trace whose meta.under lists, per item, what is drawn
    beneath it ([trace index, "line" | "fill" | node index], colours read from ``spec`` as drawn). If any item's WCAG
    contrast is under 4.5 (AA, normal text) against the page, each thing under it alone or all of them stacked, the
    whole kind (every item alike) escalates one step at a time until it passes: ① colour #1a1a1a when no ink was
    given (an ink is the document's own colour and stays), ② a halo (text outline) weak → medium → strong, the weakest
    that passes. The halo is white or black, whichever contrasts more with the text colour (figures are transparent, so
    it comes from the text, not the page). Level k (1..3) is k rings of 8 shadows .75 px apart (blur .5 px per ring:
    plotly's textfont.shadow; static_svg strokes a copy 1.5k px wide beneath) and counts as covering k / 3 of what
    lies right around the glyph: the text is judged against the halo mixed at k / 3 over each of those colours, so
    strong is the text against the halo alone, ≥ 4.58 for any colour (the mid grey's best of black or white): the steps
    end there. Bold or a larger size would not lift a 12 px text's ratio (WCAG's large text starts at 18.66 px bold)
    and would outgrow the boxes the label nudge measured. meta.halo (graph_figure's text_halo) fixes the level
    instead, applied even where the text passes. The textfont is the pass's own, redone for each page and ink (_ink)."""
    trace.pop("textfont", None)
    color = ink or static_svg()._INK

    def paint(j, part):
        t = spec["data"][j]
        if part == "fill":
            r, g, b, a = re.findall(r"[\d.]+", t["fillcolor"])
            return "#" + "".join(f"{int(v):02x}" for v in (r, g, b)), float(a) * t.get("opacity", 1)
        if part == "line":
            return t["line"]["color"], t.get("opacity", 1)
        colors = t["marker"]["color"]
        return colors[part] if isinstance(colors, list) else colors, 1

    unders = [[paint(*u) for u in under] for under in trace["meta"]["under"]]

    def halo(color):
        return max(("#ffffff", "#000000"), key=lambda c: _contrast(color, c))

    def worst(color, level=0):
        return min(_contrast(color, _mix(halo(color), c, level / 3)) for under in unders for c in [page] + [
            _mix(hue, page, alpha) for hue, alpha in under] + [
            reduce(lambda bottom, top: _mix(top[0], bottom, top[1]), under, page)])
    fixed = trace["meta"].get("halo")
    if fixed is None and worst(color) >= 4.5:
        return
    if worst(color) < 4.5 and ink is None and worst("#1a1a1a") > worst(color):
        color = "#1a1a1a"
        trace["textfont"] = {"color": color}
    level = ("none", "weak", "medium", "strong").index(fixed) if fixed else next(
        (k for k in range(3) if worst(color, k) >= 4.5), 3)
    if level:
        trace.setdefault("textfont", {})["shadow"] = ", ".join(
            f"{round(.75 * ring * x, 2):g}px {round(.75 * ring * y, 2):g}px {.5 * ring:g}px {halo(color)}"
            for ring in range(1, level + 1)
            for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1), (.7071, .7071), (-.7071, .7071), (-.7071, -.7071), (.7071, -.7071)))


def _base_layout(**extra):
    layout = dict(
        template={},
        font=dict(family=FONT, size=13, color="#1a1a1a"),
        margin=dict(l=60, r=30, t=88, b=50),
    )
    layout.update(extra)
    return _clear(layout)


def _team_label(league: str, team_name: str, team: str) -> str:
    return f"{league} {team_name} ({team})"


def _subplot_domains(ncols: int, spacing: float = 0.08) -> list[tuple[float, float]]:
    if ncols < 1:
        raise ValueError("ncols")
    width = (1.0 - spacing * (ncols - 1)) / ncols
    return [(index * (width + spacing), index * (width + spacing) + width) for index in range(ncols)]


def _axis_names(col_index: int) -> tuple[str, str]:
    """1-based column index → trace xaxis/yaxis refs and layout axis keys."""
    if col_index == 1:
        return "x", "y"
    suffix = str(col_index)
    return f"x{suffix}", f"y{suffix}"


def _layout_axis_key(axis_ref: str) -> str:
    """trace の軸の名前 → layout のキー: x → xaxis、x2 → xaxis2（plotly.js が読むのはこの形。x2axis は読まれない）。"""
    return f"{axis_ref[0]}axis{axis_ref[1:]}"


def trajectory_figure(rows: list[dict]) -> dict:
    """C3. 得点順位 × 失点順位。点の色は upper_half。線は記録の順をつなぐだけ。"""
    for key in ("league", "team", "team_name", "season", "rank_rf", "rank_ra", "upper_half"):
        if rows and key not in rows[0]:
            raise ValueError(f"列がない: {key}")
    grouped: dict[tuple, list] = {}
    for index, row in enumerate(rows):
        if row.get("rank_rf") is None or row.get("rank_ra") is None:
            continue
        grouped.setdefault((row["league"], row["team"]), []).append((row["season"], index, row))
    leagues = sorted({league for league, _ in grouped})
    if not leagues:
        raise ValueError("軌跡にする行がない")
    domains = _subplot_domains(len(leagues))
    traces: list[dict] = []
    points = []
    layout = _base_layout(
        title=dict(
            text="得点順位 rank_rf × 失点順位 rank_ra<br>点の色: A は upper_half==true、B は upper_half==false<br>線は同じ league・team の記録を season の昇順につないだもの"
        ),
        height=640,
        width=1040,
        legend=dict(font=dict(size=11)),
        meta={"kind": "trajectory", "source": "season.jsonl", "points": points},
    )
    annotations = []
    for col, league in enumerate(leagues, start=1):
        x_ref, y_ref = _axis_names(col)
        x_key = _layout_axis_key(x_ref)
        y_key = _layout_axis_key(y_ref)
        lo, hi = domains[col - 1]
        layout[x_key] = dict(
            anchor=y_ref,
            domain=[lo, hi],
            title=dict(text="得点順位 rank_rf"),
            dtick=1,
        )
        layout[y_key] = dict(
            anchor=x_ref,
            domain=[0.0, 1.0],
            title=dict(text="失点順位 rank_ra"),
            dtick=1,
            scaleanchor=x_ref,
            scaleratio=1,
        )
        annotations.append(
            dict(
                font=dict(size=16),
                showarrow=False,
                text=f"league={league}",
                x=(lo + hi) / 2,
                xanchor="center",
                xref="paper",
                y=1.0,
                yanchor="bottom",
                yref="paper",
            )
        )
        teams = sorted(team for lg, team in grouped if lg == league)
        for team in teams:
            series = sorted(grouped[(league, team)], key=lambda item: (item[0], item[1]))
            team_name = series[0][2]["team_name"]
            custom, colors, xs, ys = [], [], [], []
            for season, _index, row in series:
                color, klass = class_mark(row.get("upper_half"))
                xs.append(row["rank_rf"])
                ys.append(row["rank_ra"])
                colors.append(color)
                custom.append(
                    {
                        "season": row["season"],
                        "league": row["league"],
                        "team": row["team"],
                        "team_name": row["team_name"],
                        "rank_rf": row["rank_rf"],
                        "rank_ra": row["rank_ra"],
                        "upper_half": row["upper_half"],
                        "class": klass,
                    }
                )
                points.append(custom[-1])
            trace = dict(
                type="scatter",
                x=xs,
                y=ys,
                mode="lines+markers",
                name=_team_label(league, team_name, team),
                line=dict(color=LINE_COLOR, width=1, shape="linear"),
                marker=dict(color=colors, size=10, line=dict(width=0)),
                customdata=custom,
                connectgaps=False,
                hovertemplate=(
                    "season=%{customdata.season}<br>"
                    "league=%{customdata.league} %{customdata.team_name} (%{customdata.team})<br>"
                    "rank_rf=%{customdata.rank_rf}<br>"
                    "rank_ra=%{customdata.rank_ra}<br>"
                    "upper_half=%{customdata.upper_half}<br>"
                    "class=%{customdata.class}<extra></extra>"
                ),
                meta={"role": "trajectory", "league": league, "team": team, "team_name": team_name},
            )
            trace["xaxis"] = x_ref
            trace["yaxis"] = y_ref
            traces.append(trace)
    layout["annotations"] = annotations
    traces.extend(
        [
            dict(
                type="scatter",
                x=[],
                y=[],
                mode="markers",
                marker=dict(color=A_COLOR, size=10),
                name="A (upper_half==true)",
                meta={"role": "legend"},
            ),
            dict(
                type="scatter",
                x=[],
                y=[],
                mode="markers",
                marker=dict(color=B_COLOR, size=10),
                name="B (upper_half==false)",
                meta={"role": "legend"},
            ),
        ]
    )
    return {"data": traces, "layout": layout}


def _numeric_column(rows: list[dict], column: str) -> None:
    if not rows or column not in rows[0]:
        raise ValueError(f"列がない: {column}")
    for row in rows:
        value = row.get(column)
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"列 {column} は数値ではない")


def _exact_text(value) -> str:
    if value is None:
        return "null"
    return json.dumps(value, ensure_ascii=False)


def _heatmap_order(teams: list[tuple], team_order=()) -> list[tuple]:
    """``team_order`` の記号を上から順に。載っていない球団はその下に記号順で並べる。"""
    rank = {code: index for index, code in enumerate(team_order)}

    def key(item):
        code = item[1]
        if code in rank:
            return (0, rank[code], item[0])
        return (1, code, item[0])

    return sorted(teams, key=key)


def heatmap_figure(rows: list[dict], column: str = "wins_vs_pythag", team_order=()) -> dict:
    """C4. 球団 × 年。色は列の値。マスの文字は A/B だけ。数はホバー。

    ``team_order`` は上から並べる球団の記号（呼び出し側の設定。省略すると記号順）。
    """
    _numeric_column(rows, column)
    teams = _heatmap_order(list({(row["league"], row["team"], row["team_name"]) for row in rows}), team_order)
    seasons = sorted({row["season"] for row in rows})
    index = {(row["league"], row["team"], row["season"]): row for row in rows}
    codes = [team for _league, team, _name in teams]
    clash = len(codes) != len(set(codes))
    labels = [f"{league}:{team}" if clash else team for league, team, _name in teams]
    z, text, marks, records, custom = [], [], [], [], []
    for (league, team, name), label in zip(teams, labels):
        z_row, text_row, mark_row, custom_row = [], [], [], []
        for season in seasons:
            row = index.get((league, team, season))
            if row is None:
                value, upper, rank = None, None, None
            else:
                value, upper = row.get(column), row.get("upper_half")
                rank = row.get("rank") if "rank" in row else None
            _color, klass = class_mark(upper)
            z_row.append(value)
            text_row.append(klass)
            mark_row.append(klass)
            custom_row.append(
                {
                    "league": league,
                    "team": team,
                    "team_name": name,
                    "season": season,
                    "class": klass,
                    "rank": rank,
                    "rank_text": _exact_text(rank),
                    "value": value,
                    "value_text": _exact_text(value),
                }
            )
            records.append(custom_row[-1] | {"column": column, "upper_half": upper, "mark": klass})
        z.append(z_row)
        text.append(text_row)
        marks.append(mark_row)
        custom.append(custom_row)
    finite = [value for row in z for value in row if isinstance(value, (int, float))]
    zmin = min(finite) if finite else None
    zmax = max(finite) if finite else None
    layout = _base_layout(
        title=dict(text="球団 × 年"),
        height=640,
        width=980,
        meta={
            "kind": "heatmap",
            "source": "season.jsonl",
            "column": column,
            "x": seasons,
            "y": labels,
            "z": z,
            "marks": marks,
            "records": records,
        },
        xaxis=dict(type="category", title=dict(text="season"), automargin=True),
        yaxis=dict(
            type="category",
            categoryorder="array",
            categoryarray=list(reversed(labels)),
            title=dict(text="team"),
            automargin=True,
        ),
    )
    trace = dict(
        type="heatmap",
        x=seasons,
        y=labels,
        z=z,
        text=text,
        texttemplate="%{text}",
        textfont=dict(family=FONT, size=14, color="#1a1a1a"),
        customdata=custom,
        colorscale="Viridis",   # 🎨 Plotly・static_svg の名前付きの Viridis（10 段の写しを持たない）
        zmin=zmin,
        zmax=zmax,
        zsmooth=False,
        hoverongaps=False,
        showlegend=False,
        colorbar=dict(title=dict(text=column)),
        hovertemplate=(
            "team=%{customdata.team} %{customdata.team_name}<br>"
            "season=%{customdata.season}<br>"
            "class=%{customdata.class}<br>"
            "rank=%{customdata.rank_text}<br>"
            f"{column}=%{{customdata.value_text}}<extra></extra>"
        ),
    )
    return {"data": [trace], "layout": layout}


# FFSS experiment records: values are plotted without re-running the experiments.
# (F<NN> identifier, the FFSS (experiment, run) rows it reads). The order is the F number.
FFSS_FIGURES = (("energy-coal", (("E31", "energy:coal"),)), ("energy-gtcc", (("E31", "energy:lng"),)),
                ("losses", (("E31", "energy:coal"), ("E31", "energy:lng"))), ("pinch-tq", (("E31", "tq"),)),
                ("balance-point", (("E32", "balance"),)), ("startup", (("E31", "startup"),)),
                ("sensitivity", (("E31", "sensitivity"),)), ("rate-window", (("E31", "rate-window"),)),
                ("blood-flow", (("E30", "blood"),)))
_COLORS = {"heat": "#FFA15A", "water": "#19d3f3", "power": "#00cc96", "loss": "#9aa0a6", "heart": "#EF553B",
           "organ": "#FF6692", "vein": "#636efa", "lung": "#ab63fa"}
_PLANT = {"coal": "🪨", "lng": "🌀"}


def _rgba(color: str, alpha: float) -> str:
    h = color.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha:g})"


def _mix(color: str, toward: str, keep: float) -> str:
    """#RRGGBB keeping ``keep`` (0..1) of ``color`` and the rest of ``toward``: an opaque tint or shade."""
    return "#" + "".join(f"{round(int(color[k:k + 2], 16) * keep + int(toward[k:k + 2], 16) * (1 - keep)):02x}"
                         for k in (1, 3, 5))


def _ribbon(path, tip, head, half, barb):
    """🎀 One ribbon's closed outline in data units: the sampled centreline ``path`` widened ``half`` to each side and,
    over the ``head`` (arc length) before the sample ``tip``, a further ``barb`` narrowing to 0 at the tip, so the
    arrowhead is part of the same shape (one fill, no seam). Left side forward, right side back, first point repeated:
    every ring turns the same way, so where rings overlap a nonzero fill still covers once."""
    cum = [0.]
    for a, b in zip(path, path[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    rows = []
    for j, p in enumerate(path):
        a, b = path[max(j - 1, 0)], path[min(j + 1, len(path) - 1)]
        norm = math.dist(a, b) or 1
        n = ((a[1] - b[1]) / norm, (b[0] - a[0]) / norm)
        if tip is not None and j and cum[j - 1] < cum[tip] - head < cum[j]:
            u = (cum[tip] - head - cum[j - 1]) / (cum[j] - cum[j - 1])
            q = tuple(x + u * (y - x) for x, y in zip(path[j - 1], p))
            rows += [(q, n, half), (q, n, half + barb)]
        flare = tip is not None and cum[tip] - head <= cum[j] <= cum[tip]
        rows.append((p, n, half + (barb * (cum[tip] - cum[j]) / head if flare else 0)))
    left = [(p[0] + n[0] * w, p[1] + n[1] * w) for p, n, w in rows]
    return left + [(p[0] - n[0] * w, p[1] - n[1] * w) for p, n, w in reversed(rows)] + left[:1]


def _fig(title: str, data: list, **layout) -> dict:
    """720×448 px（8 の倍数）、余白も 8 の倍数。文字は static_svg の既定（メイリオ）。"""
    layout = {"template": {}, "title": {"text": title}, "width": 720, "height": 448,
              "margin": layout.pop("margin", {"l": 72, "r": 32, "t": 64, "b": 64}), **layout}
    return {"data": data, "layout": _clear(layout)}


def _sankey_trace(rows: list[dict], color, size_format: str = ".1f") -> dict:
    """サンキーのトレース 1 本。ノードは出てきた順、ラベルは 名前 + 入りと出の大きい方。color(名前) がノードの色。"""
    order = list(dict.fromkeys(name for r in rows for name in (r["source"], r["target"])))
    size = {n: max(sum(r["value"] for r in rows if r["source"] == n), sum(r["value"] for r in rows if r["target"] == n))
            for n in order}
    return {"type": "sankey",
            "node": {"label": [f"{n} {format(size[n], size_format)}" for n in order],
                     "color": [color(n) for n in order], "pad": 16, "thickness": 16},
            "link": {"source": [order.index(r["source"]) for r in rows],
                     "target": [order.index(r["target"]) for r in rows],
                     "value": [r["value"] for r in rows],
                     "color": [_rgba(color(r["target"]), 0.35) for r in rows]}}


def _sankey(title: str, rows: list[dict]) -> dict:
    """リンクの行（source・target・組・value・unit）からサンキー図。色は組（source_group・target_group）で決める。"""
    names: dict[str, str] = {}
    for r in rows:
        names.setdefault(r["source"], r["source_group"])
        names.setdefault(r["target"], r["target_group"])
    return _fig(title, [_sankey_trace(rows, lambda name: _COLORS[names[name]])],   # 単位（% ・L/min）は題に書く
                margin={"l": 16, "r": 16, "t": 64, "b": 24})


def _losses(coal: list[dict], lng: list[dict]) -> dict:
    data = []
    for icon, rows in (("🪨", coal), ("🌀", lng)):
        loss = [r for r in rows if r["target_group"] == "loss"]
        grid = next(r["value"] for r in rows if r["target"] == "送電端")
        steps = [100.0, *(-r["value"] for r in loss), grid]
        data.append({"type": "waterfall", "name": icon, "x": [f"{icon} {n}" for n in ("燃料", *(r["target"] for r in loss), "送電端")],
                     "y": steps, "measure": ["absolute", *["relative"] * len(loss), "total"],
                     "text": [f"{abs(v):.1f}" for v in steps]})
    return _fig("🪜 燃料 100% から送電端まで（損を順に引く）", data, showlegend=False, yaxis={"title": {"text": "燃料 100% に対する割合 [%]"}, "range": [0, 112]},
                xaxis={"tickangle": -30}, margin={"l": 72, "r": 32, "t": 64, "b": 104})


def _pinch(rows: list[dict]) -> dict:
    gas = [r for r in rows if r["stream"] == "gas"]
    water = [r for r in rows if r["stream"] == "water"]
    fig = _fig("🌡️ 🌀 排熱回収ボイラの T–Q 線図（3 圧・再熱）", [
        {"type": "scatter", "mode": "lines", "name": "ガス（GT の排気）", "x": [r["q_mw"] for r in gas],
         "y": [r["t_c"] for r in gas], "line": {"color": "#EF553B", "width": 3}},
        {"type": "scatter", "mode": "lines", "name": "水・蒸気（3 圧の合成）", "x": [r["q_mw"] for r in water],
         "y": [r["t_c"] for r in water], "line": {"color": "#636efa", "width": 3}}],
        xaxis={"title": {"text": "煙突の側から渡した熱 [MW]"}}, yaxis={"title": {"text": "温度 [°C]"}, "range": [0, 650]})
    names = {"lp": "低圧", "ip": "中圧", "hp": "高圧"}
    for r in (r for r in rows if r["stream"] == "pinch"):
        fig["layout"].setdefault("shapes", []).append({"type": "line", "x0": r["q_mw"], "x1": r["q_mw"], "y0": r["t_c"],
                                                       "y1": r["t_gas_c"], "line": {"color": "#444", "width": 1, "dash": "dot"}})
        fig["layout"].setdefault("annotations", []).append({"x": r["q_mw"], "y": r["t_gas_c"] + 28, "showarrow": False,
                                                            "text": f"{names[r['drum']]} ΔT {r['dt_k']:.1f} K"})
    return fig


def _balance(rows: list[dict]) -> dict:
    curve = [r for r in rows if r["kind"] == "curve"]
    cat = [r for r in rows if r["kind"] == "catalog"]
    bal = next(r["t_out"] for r in rows if r["kind"] == "balance" and not r["iso"])
    ts = [r["t_out"] for r in curve]
    fig = _fig("✖️ 🏠 最大暖房出力と家の暖房負荷（交点 = バランス点）", [
        {"type": "scatter", "mode": "lines", "name": "最大暖房出力（× 除霜）", "x": ts, "y": [r["max_kw"] for r in curve],
         "line": {"color": "#EF553B", "width": 3}},
        {"type": "scatter", "mode": "lines", "name": "家の負荷（JIS）", "x": ts, "y": [r["load_jis_kw"] for r in curve],
         "line": {"color": "#636efa"}},
        {"type": "scatter", "mode": "lines", "name": "家の負荷（ISO 16358-2）", "x": ts, "y": [r["load_iso_kw"] for r in curve],
         "line": {"color": "#636efa", "dash": "dash"}},
        {"type": "scatter", "mode": "markers", "name": "カタログの低温の最大能力", "x": [r["t_out"] for r in cat],
         "y": [r["max_kw"] for r in cat], "marker": {"color": "#444", "size": 10, "symbol": "diamond"}}],
        xaxis={"title": {"text": "外気 [°C]"}}, yaxis={"title": {"text": "暖房 [kW]"}, "range": [0, 10]})
    fig["layout"]["shapes"] = [{"type": "line", "x0": bal, "x1": bal, "xref": "x", "y0": 0, "y1": 1, "yref": "y domain",
                                "line": {"color": "#444", "width": 1, "dash": "dot"}}]
    fig["layout"]["annotations"] = [{"x": bal, "y": 9.3, "showarrow": False, "xanchor": "left",
                                     "text": f"バランス点 {bal:.1f} °C".replace("-", "−")}]
    return fig


def _startup(rows: list[dict]) -> dict:
    keys = [(p, s) for p in ("lng", "coal") for s in ("cold", "hot")]
    labels = [f"{_PLANT[p]} {s}" for p, s in keys]
    phase = {(r["plant"], r["start"], r["phase"]): r for r in rows}
    names = {"steps": ("手順", _COLORS["loss"]), "warmup": ("🧱 暖機", "#EF553B"), "ramp": ("負荷上げ", _COLORS["power"])}
    data = [{"type": "bar", "orientation": "h", "name": name, "y": labels, "marker": {"color": color},
             "base": [phase[(p, s, k)]["from_min"] for p, s in keys],
             "x": [phase[(p, s, k)]["to_min"] - phase[(p, s, k)]["from_min"] for p, s in keys]}
            for k, (name, color) in names.items()]
    for i, (p, s) in enumerate(keys):
        r = phase[(p, s, "steps")]
        data.append({"type": "scatter", "mode": "markers", "name": "Agora の起動時間（並列まで）", "showlegend": i == 0,
                     "x": [r["agora_lo_min"], r["agora_hi_min"]], "y": [labels[i]] * 2,
                     "marker": {"color": "#444", "size": 10, "symbol": "diamond"}})
    at = rows[0]["at"] if rows else 0.5
    return _fig(f"📅 🌅 起動の手順と時間（出典の範囲の at = {at:g}）", data, barmode="overlay",
                xaxis={"title": {"text": "止めてからの時間 [分]"}})


def _assumption(r: dict) -> str:
    icon, name = {"pinch": ("📍", "pinch"), "metal-rate": ("🧱", "温め直し"), "metal-tau": ("🧱", "τ"),
                  "compressor-eta": ("🫧", "圧縮機の効率"), "boiler": ("🪨", "ボイラ")}.get(r["assumption"], ("🎚️", r["assumption"]))
    lo, hi, unit = r["lo"], r["hi"], r["unit"]
    span = f"{lo * 100:g}〜{hi * 100:g} %" if r["assumption"] == "boiler" else f"{lo:g}〜{hi:g}" + (f" {unit}" if unit else "")
    return f"{icon} {name} {span}" + ("" if r["source_range"] else "（幅は仮）")


def _tornado(rows: list[dict]) -> dict:
    spans: dict[str, list[dict]] = {}
    for r in rows:
        spans.setdefault(r["assumption"], []).append(r)
    items = sorted(spans.values(), key=lambda v: max(r["metric"] for r in v) - min(r["metric"] for r in v))
    names = [_assumption(v[0]) for v in items]
    lo = [min(r["metric"] for r in v if not r["use"]) for v in items]
    hi = [max(r["metric"] for r in v if not r["use"]) for v in items]
    use = [next(r["metric"] for r in v if r["use"]) for v in items]
    fig = _fig("🌪️ 🎚️ 仮定を振ったときの 🔮 のずれ（1 を超えると外れる）", [
        {"type": "bar", "orientation": "h", "name": "幅の中", "y": names, "base": lo, "x": [b - a for a, b in zip(lo, hi)],
         "marker": {"color": [_COLORS["power"] if b <= 1.0 else _COLORS["heat"] for b in hi]}},
        {"type": "scatter", "mode": "markers", "name": "使った値", "x": use, "y": names,
         "marker": {"color": "#444", "size": 10, "symbol": "diamond"}}],
        xaxis={"title": {"text": "ずれ ÷ 許容"}}, showlegend=False, margin={"l": 216, "r": 32, "t": 64, "b": 64})
    fig["layout"]["shapes"] = [{"type": "line", "x0": 1.0, "x1": 1.0, "xref": "x", "y0": 0, "y1": 1, "yref": "y domain",
                                "line": {"color": "#EF553B", "width": 2, "dash": "dash"}}]
    return fig


def _window(rows: list[dict], use: tuple[float, float] | None = None) -> dict:
    rates = sorted({r["rate_k_min"] for r in rows})
    taus = sorted({r["tau_h"] for r in rows})
    z = {(r["tau_h"], r["rate_k_min"]): r["metric"] for r in rows}
    if len(z) != len(rows) or len(z) != len(rates) * len(taus):
        raise ValueError("rate-window must be a complete grid without duplicate coordinates")
    return _fig("🧱 cold の起動が Agora の範囲に入る窓（1 以下 = 中）", [
        {"type": "heatmap", "x": rates, "y": taus, "z": [[z[(t, x)] for x in rates] for t in taus], "zmin": 0.0, "zmax": 3.0,
         "colorbar": {"title": {"text": "ずれ ÷ 半幅"}},
         "colorscale": [[0.0, "#2166ac"], [1 / 3, "#f7f7f7"], [1.0, "#b2182b"]]}] + ([
        {"type": "scatter", "mode": "markers", "name": "使った値", "x": [use[0]], "y": [use[1]],
         "marker": {"color": "#444", "size": 12, "symbol": "diamond"}}] if use is not None else []),
        xaxis={"title": {"text": "温め直しの速さ [K/min]"}}, yaxis={"title": {"text": "τ [h]"}}, showlegend=False,
        margin={"l": 72, "r": 96, "t": 64, "b": 64})


def ffss_figures(records: dict[tuple[str, str], list[dict]]) -> dict[str, dict]:
    """F<NN>_<識別子> → plotly の図 JSON（data・layout）。記録の値を並べるだけで、判定はやり直さない。"""
    get = records.get
    # The grid itself does not record a chosen point. Use the sensitivity
    # records when supplied, and omit that marker when they are absent.
    used = {r["assumption"]: r["x"] for r in get(("E31", "sensitivity"), []) if r.get("use")}
    point = (used["metal-rate"], used["metal-tau"]) if {"metal-rate", "metal-tau"} <= used.keys() else None
    build = {"energy-coal": lambda: _sankey("🔀 🪨 石炭火力（USC）: 燃料 100% の行き先（1 段目の割合）", get(("E31", "energy:coal"))),
             "energy-gtcc": lambda: _sankey("🔀 🌀 LNG 複合（GTCC）: 燃料 100% の行き先（1 段目の割合）", get(("E31", "energy:lng"))),
             "losses": lambda: _losses(get(("E31", "energy:coal")), get(("E31", "energy:lng"))),
             "pinch-tq": lambda: _pinch(get(("E31", "tq"))), "balance-point": lambda: _balance(get(("E32", "balance"))),
             "startup": lambda: _startup(get(("E31", "startup"))), "sensitivity": lambda: _tornado(get(("E31", "sensitivity"))),
             "rate-window": lambda: _window(get(("E31", "rate-window")), point),
             "blood-flow": lambda: _sankey("🔀 🫀 心拍出量の行き先（L/min）", get(("E30", "blood")))}
    out = {}
    for n, (name, needs) in enumerate(FFSS_FIGURES, 1):
        if all(records.get(k) for k in needs):  # 記録に無い図は描かない（run E31 だけの記録でもよい）
            try:
                for key in needs:
                    for row in records[key]:
                        if any(isinstance(v, float) and not math.isfinite(v) for v in row.values()):
                            raise ValueError("numeric fields must be finite")
                out[f"F{n:02d}_{name}"] = build[name]()
            except (KeyError, StopIteration, TypeError, ValueError) as exc:
                raise ValueError(f"FFSS F{n:02d}_{name}: incomplete or invalid records ({exc})") from exc
    return out


# --- 🖼️ 図の JSON → SVG（static_svg、Chrome なし） -----------------------------------------------

def _dragolib(name="dragolib"):
    """dragolib (or one of its modules) beside this file, also when this file is
    loaded by path or run with -I, where its folder is not on sys.path."""
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name != "dragolib":
            raise
    folder = Path(__file__).resolve().parent / "dragolib"
    spec = importlib.util.spec_from_file_location(
        "dragolib", folder / "__init__.py", submodule_search_locations=[str(folder)])
    module = importlib.util.module_from_spec(spec)
    sys.modules["dragolib"] = module
    spec.loader.exec_module(module)
    return importlib.import_module(name)


def _distribution_source(checkout_path, installed_path):
    """Resolve the same locked source in a checkout or its wheel package-dir."""
    root = Path(__file__).resolve().parent
    source = root / checkout_path
    return source if source.is_file() else root / installed_path


def png():
    """The canonical local PNG/APNG module, including its mutable pixel limits.

    Keep normal imports and path-loaded entry points on the same module. Do not
    silently use a different checkout's dragolib (or replace its modules).
    """
    folder = (Path(__file__).resolve().parent / "dragolib").resolve()
    package = sys.modules.get("dragolib")
    spec = getattr(package, "__spec__", None) if package is not None else importlib.util.find_spec("dragolib")
    origin = getattr(package, "__file__", None) if package is not None else getattr(spec, "origin", None)
    if (package is not None or spec is not None) and (not origin or Path(origin).resolve() != folder / "__init__.py"):
        raise ImportError("dragolib does not belong to this DRAgoWing checkout")
    module = sys.modules.get("dragolib.png")
    if module is not None and Path(getattr(module, "__file__", None) or "").resolve() != folder / "png.py":
        raise ImportError("dragolib.png does not belong to this DRAgoWing checkout")
    module = _dragolib("dragolib.png")
    if Path(getattr(module, "__file__", None) or "").resolve() != folder / "png.py":
        raise ImportError("dragolib.png does not belong to this DRAgoWing checkout")
    return module


@lru_cache(maxsize=1)
def static_svg():
    """dragolib/static_svg.py（DRAgoWing が正本、Chrome なし）。名前は子どうしでぶつからないように。"""
    path = Path(__file__).resolve().parent / "dragolib" / "static_svg.py"
    if not path.is_file():
        raise FileNotFoundError(f"static_svg.py is missing: {path}")
    spec = importlib.util.spec_from_file_location("dragowing_static_svg", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _paper_annotations(annotations):
    """Display-only paper labels shared by cartesian figures and 2D graphs.

    Each note is ``{x, y, text}`` in normalized plot-area coordinates (0..1).
    Labels never invent observations, nodes, or edges.
    """
    if annotations is None:
        return None
    if not isinstance(annotations, (list, tuple)) or len(annotations) > 64:
        raise ValueError("annotations require at most 64 display labels")
    notes = []
    for note in annotations:
        if (not isinstance(note, dict) or set(note) != {"x", "y", "text"}
                or any(type(note[axis]) not in (int, float) or not 0 <= note[axis] <= 1
                       for axis in ("x", "y"))
                or not isinstance(note["text"], str) or not note["text"].strip()
                or len(note["text"]) > 256
                or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in note["text"])):
            raise ValueError("annotation needs x/y in 0..1 and a nonempty text label")
        notes.append(dict(x=note["x"], y=note["y"], text=escape(note["text"]),
                          xref="paper", yref="paper", showarrow=False))
    return notes


def _apply_annotations(spec, annotations):
    """Attach validated paper annotations without replacing caller-owned notes."""
    notes = _paper_annotations(annotations)
    if not notes:
        return
    existing = spec["layout"].get("annotations")
    if existing:
        raise ValueError("figure already has annotations")
    spec["layout"]["annotations"] = notes


def _colorbar_title(title):
    """A nonempty colour-legend label for heatmap traces (Plotly / static_svg)."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("colorbar_title must be nonempty text")
    if len(title) > 256 or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in title):
        raise ValueError("invalid colorbar_title text")
    return title.strip()


def _axis_title_text(layout, key):
    """An axis title as plain words, for a reading or a terminal: the declared unit's emphasis is the drawing's."""
    return re.sub(r"</?b>", "", layout[key + "axis"]["title"]["text"])


def _apply_axes(spec, axes):
    """Resolve declared axes once for Plotly, SVG and terminal consumers."""
    if axes is None:
        return
    if not isinstance(axes, dict) or set(axes) != {"x", "y"}:
        raise ValueError("axes requires x and y")
    layout = spec["layout"]
    matrix = spec["data"][0]["type"] == "heatmap"
    for key, axis in axes.items():
        if not isinstance(axis, dict) or set(axis) - {"label", "unit", "type", "min", "max", "step", "reverse"}:
            raise ValueError("invalid axis fields")
        if layout[key + "axis"]["title"]["text"]:
            raise ValueError("use either axes or legacy titles")
        label, unit, kind = axis.get("label"), axis.get("unit", ""), axis.get("type")
        if (not isinstance(label, str) or not label.strip() or not isinstance(unit, str)
                or type(axis.get("reverse", False)) is not bool):
            raise ValueError("invalid axis label, unit or direction")
        # 🖍️ the declared unit stands out from the label (plotly's own <b>; the static SVG draws the same run bold)
        title = label.strip() + (f" (<b>{unit.strip()}</b>)" if unit.strip() else "")
        out = {"title": {"text": title}}
        values = [v for trace in spec["data"] for v in trace[key] if v is not None]
        if matrix and len(values) != len(spec["data"][0][key]):
            raise ValueError("matrix coordinates cannot be missing")

        def numeric(v):
            return type(v) in (int, float) and math.isfinite(v)

        if kind == "category":
            if ({"min", "max", "step"} & axis.keys()
                    or not all(numeric(v) or (isinstance(v, str) and v.strip()) for v in values)):
                raise ValueError("invalid category axis")
            categories = list(dict.fromkeys(values))
            if len(set(map(str, categories))) != len(categories) or (matrix and len(categories) != len(values)):
                raise ValueError("ambiguous category coordinates")
            out.update(type="category", categoryorder="array", categoryarray=categories)
        elif kind in ("continuous", "discrete"):
            if not all(numeric(v) and (kind != "discrete" or v == int(v)) for v in values):
                raise ValueError("invalid numeric coordinates")
            if matrix and any(a >= b for a, b in zip(values, values[1:])):
                raise ValueError("numeric matrix coordinates must increase; use reverse for display")
            out["type"] = "linear"
            if matrix and len(values) >= 2:
                # Match the outer cell edges even when first and last spacings differ.
                out["range"] = [values[0] - (values[1] - values[0]) / 2,
                                values[-1] + (values[-1] - values[-2]) / 2]
            if kind == "discrete":
                out["tickformat"] = "d"
            if "min" in axis or "max" in axis or "step" in axis:
                low, high = axis.get("min"), axis.get("max")
                if not numeric(low) or not numeric(high) or not low < high:
                    raise ValueError("provide increasing min and max together")
                out["range"] = [low, high]
                if "step" in axis:
                    step = axis["step"]
                    if (not numeric(step) or step <= 0 or (high - low) / step > 500
                            or (kind == "discrete" and (step != int(step) or low != int(low)))):
                        raise ValueError("invalid or excessive tick interval")
                    out.update(tick0=low, dtick=step)
        else:
            raise ValueError("axis type must be category, discrete or continuous")
        if axis.get("reverse"):
            if "range" in out:
                out["range"].reverse()
            else:
                out["autorange"] = "reversed"
        layout[key + "axis"] = out
    layout.setdefault("meta", {})["axes"] = deepcopy(axes)


def _series_shapes(shapes, names):
    """Display-only marks on a cartesian figure, the three static_svg draws: rect, circle (ellipse) and line.

    Each is {type, x0, x1, y0, y1[, xref, yref, fillcolor, opacity, layer, line{color, width, dash}]}. xref is
    x / "x domain" / paper (yref likewise); a coordinate is a finite number, or on the data axis one of the series'
    own text values (``names``: {"x": …, "y": …}, a category). Unknown types and fields are refused.
    """
    if not isinstance(shapes, (list, tuple)) or len(shapes) > 64:
        raise ValueError("shapes require at most 64 display marks")
    out = []
    for shape in shapes:
        if (not isinstance(shape, dict) or shape.get("type") not in ("rect", "circle", "line")
                or not {"type", "x0", "x1", "y0", "y1"} <= set(shape)
                or set(shape) - {"type", "x0", "x1", "y0", "y1", "xref", "yref", "fillcolor", "opacity", "layer",
                                 "line"}):
            raise ValueError("shape needs type rect, circle or line and x0/x1/y0/y1, with optional xref, yref, "
                             "fillcolor, opacity, layer, line")
        mark = {"type": shape["type"]}
        for axis in ("x", "y"):
            ref = shape.get(axis + "ref", axis)
            if ref not in (axis, axis + " domain", "paper"):
                raise ValueError(f"shape {axis}ref must be {axis}, {axis} domain or paper")
            mark[axis + "ref"] = ref
            for key in (axis + "0", axis + "1"):
                value = shape[key]
                if not (type(value) in (int, float) and math.isfinite(value)
                        or ref == axis and isinstance(value, str) and value in names[axis]):
                    raise ValueError("shape coordinates must be finite numbers (or, on a data axis, a name the "
                                     "series has there)")
                mark[key] = value
        if "fillcolor" in shape:
            if shape["type"] == "line":
                raise ValueError("a line shape has no fillcolor")
            mark["fillcolor"] = _figure_color(shape["fillcolor"])
        if "opacity" in shape:
            if type(shape["opacity"]) not in (int, float) or not 0 <= shape["opacity"] <= 1:
                raise ValueError("opacity must be in 0..1")
            mark["opacity"] = shape["opacity"]
        if "layer" in shape:
            if shape["layer"] not in ("above", "below"):
                raise ValueError("shape layer must be above or below")
            mark["layer"] = shape["layer"]
        if "line" in shape:
            line = shape["line"]
            if not isinstance(line, dict) or set(line) - {"color", "width", "dash"}:
                raise ValueError("shape line takes color, width and dash")
            if "color" in line:
                line = {**line, "color": _figure_color(line["color"])}
            if "width" in line and (type(line["width"]) not in (int, float) or not 0 <= line["width"] <= 16):
                raise ValueError("shape line width must be 0..16 px")
            if "dash" in line and (not isinstance(line["dash"], str) or line["dash"] not in LINE_DASHES):
                raise ValueError("unsupported dash style")
            mark["line"] = dict(line)
        out.append(mark)
    return out


def _equal_series_axes(spec, equal_axes):
    """Equal coordinate units for a measured plane, not a new trajectory or clock."""
    if type(equal_axes) is not bool:
        raise ValueError("equal_axes must be boolean")
    if not equal_axes:
        return
    layout = spec["layout"]
    for key in ("x", "y"):
        axis = layout[key + "axis"]
        values = [v for trace in spec["data"] for v in trace[key] if v is not None]
        try:
            valid = bool(values) and all(type(v) in (int, float) and math.isfinite(v) for v in values)
        except OverflowError:
            valid = False
        if axis.get("type") == "category" or not valid:
            raise ValueError("equal_axes requires finite numeric coordinate axes")
        axis["type"] = "linear"
    layout["yaxis"].update(scaleanchor="x", scaleratio=1)


def _native_cartesian_layout(spec, width, height, font_size, *, spacing="normal", preserve_margin=True):
    """Opt-in native dimensions and typography, with unchanged unqualified figures."""
    layout = spec["layout"]
    for key, value, lower, upper in (("width", width, 240, 4096),
                                      ("height", height, 240, 4096),
                                      ("font_size", font_size, 8, 48)):
        if value is None:
            continue
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError(f"{key} must be an integer in {lower}..{upper}")
        if key != "font_size":
            layout[key] = value
    if font_size is not None:
        layout.setdefault("font", {"family": FONT})["size"] = font_size
        for title in (layout.get("title"), layout["xaxis"].get("title"), layout["yaxis"].get("title")):
            if title is not None:
                title.setdefault("font", {})["size"] = font_size
    sized = any(value is not None for value in (width, height, font_size))
    return (static_svg().apply_spacing(spec, spacing, preserve_margin=preserve_margin, require_plot_area=sized)
            if sized or spacing != "normal" else spec)


def series_figure(x, y, *, name="", title="", x_title="", y_title="", mode="lines+markers",
                  x_guides=None, y_guides=None, point_labels=None, axes=None,
                  annotations=None, equal_axes=False, width=None, height=None, font_size=None) -> dict:
    """📈 分野を問わない系列の図。順序と欠け（None）をそのまま残す（connectgaps=False）。

    Optional numeric axis guides are (lower, center, upper) supplied by the
    caller, not computed from the observations. The center is dashed and
    coincident guides collapse without moving the data. Point labels are
    optional; the caller can omit them in dense plots. annotations are
    optional display-only paper labels (0..1) such as step or metric callouts.
    equal_axes=True gives numeric Cartesian coordinates equal display scale;
    the series keeps the supplied observation order, not a time axis.
    """
    x, y = list(x), list(y)
    if len(x) != len(y):
        raise ValueError("aligned x and y required")
    if mode not in ("lines", "markers", "lines+markers"):
        raise ValueError("unsupported mode")
    spec = {"data": [{"type": "scatter", "x": deepcopy(x), "y": deepcopy(y),
                      "name": name, "mode": mode, "connectgaps": False}],
            "layout": _clear({"template": {}, "font": {"family": FONT}, "title": {"text": title},
                              "xaxis": {"title": {"text": x_title}},
                              "yaxis": {"title": {"text": y_title}}})}
    if point_labels is not None:
        if (not isinstance(point_labels, (list, tuple)) or len(point_labels) != len(x)
                or any(not isinstance(label, str) for label in point_labels)):
            raise ValueError("point_labels must be aligned text labels")
        spec["data"][0].update(text=[escape(label) for label in point_labels],
                               mode=mode + "+text", textposition="top center")
    shapes = []
    for axis, values, guides in (("x", x, x_guides), ("y", y, y_guides)):
        if guides is None:
            continue
        if not isinstance(guides, (list, tuple)) or len(guides) != 3:
            raise ValueError("axis guides require lower, center, upper")
        try:
            valid = all(type(v) in (int, float) and math.isfinite(v)
                        for v in (*guides, *(v for v in values if v is not None)))
        except OverflowError:
            valid = False
        if not valid or not guides[0] <= guides[1] <= guides[2]:
            raise ValueError("axis guides require finite numeric values and ordered bounds")
        # The center wins if one or both outer bounds coincide with it.
        positions = dict.fromkeys((guides[0], guides[2]), False)
        positions[guides[1]] = True
        other = "y" if axis == "x" else "x"
        spec["layout"][axis + "axis"]["type"] = "linear"
        for value, center in sorted(positions.items()):
            shapes.append({"type": "line", axis + "0": value, axis + "1": value,
                           axis + "ref": axis, other + "0": 0, other + "1": 1,
                           other + "ref": other + " domain",
                           "line": {"color": "#64748b", "width": 2 if center else 1,
                                    "dash": "dash" if center else "solid"}})
    if shapes:
        spec["layout"]["shapes"] = shapes
    _apply_axes(spec, axes)
    _equal_series_axes(spec, equal_axes)
    _apply_annotations(spec, annotations)
    spec = _native_cartesian_layout(spec, width, height, font_size)
    json.dumps(spec, allow_nan=False)
    return spec


def multi_series_figure(series, *, title="", x_title="", y_title="", shapes=None, axes=None,
                        annotations=None, equal_axes=False, width=None, height=None, font_size=None) -> dict:
    """Compose series_figure traces on one plane, preserving their order and gaps.

    Each entry is {x, y[, name, mode, color, dash, point_labels]}: mode as series_figure (default "lines"),
    color #RRGGBB, dash solid/dash/dot/dashdot/longdash. shapes are display-only rect/circle/line marks in data
    coordinates (_series_shapes). Anything else is refused, never drawn as something else.
    equal_axes=True shares one numeric scale for x and y across all traces.
    """
    traces = []
    if not isinstance(series, (list, tuple)):
        raise ValueError("series must be a list of entries with x and y")
    for entry in series:
        if (not isinstance(entry, dict) or not {"x", "y"} <= set(entry)
                or set(entry) - {"x", "y", "name", "mode", "color", "dash", "point_labels"}):
            raise ValueError("each series entry needs x and y, with optional name, mode, color, dash, point_labels")
        if not isinstance(entry.get("name", ""), str):
            raise ValueError("series name must be text")
        spec = series_figure(entry["x"], entry["y"], name=entry.get("name", ""),
                             mode=entry.get("mode", "lines"), title=title, point_labels=entry.get("point_labels"),
                             x_title=x_title, y_title=y_title)
        trace = spec["data"][0]
        line = {}
        if "color" in entry:
            line["color"] = _figure_color(entry["color"])
        if "dash" in entry:
            if not isinstance(entry["dash"], str) or entry["dash"] not in LINE_DASHES:
                raise ValueError("unsupported dash style")
            line["dash"] = entry["dash"]
        if line:
            trace["line"] = line
        traces.append(trace)
    if not traces:
        raise ValueError("at least one series is required")
    layout = spec["layout"]
    if shapes is not None:
        shapes = _series_shapes(shapes, {axis: {v for t in traces for v in t[axis] if isinstance(v, str)}
                                         for axis in ("x", "y")})
    if shapes:
        layout["shapes"] = shapes
    spec = {"data": traces, "layout": layout}
    _apply_axes(spec, axes)
    _equal_series_axes(spec, equal_axes)
    _apply_annotations(spec, annotations)
    spec = _native_cartesian_layout(spec, width, height, font_size)
    json.dumps(spec, allow_nan=False)
    return spec


def gif_series_figure(
    series,
    *,
    title="",
    x_title="",
    y_title="",
    width=360,
    height=200,
    frames=24,
    delay_cs=8,
    smear=False,
    highlights=None,
) -> dict:
    """🎞️ Animated trajectory with optional ring/box marks on source vertices.

    Each series is {x, y[, name, color]}; color is #RGB, #RRGGBB or a palette name (dragolib.gif.color_hex). The GIF
    draws solid lines with a moving dot only, so a per-series mode, dash or point_labels is refused, not ignored.
    """
    gif = _dragolib("dragolib.gif")
    if (not isinstance(series, (list, tuple))
            or any(not isinstance(entry, dict) or set(entry) - {"x", "y", "name", "color"} for entry in series)):
        raise ValueError("each GIF series takes x and y, with optional name and color (no mode, dash or point_labels)")
    series = [{**entry, "color": gif.color_hex(entry["color"])} if "color" in entry else entry for entry in series]
    parsed, *_ = gif._prepare_series(
        series, width=width, height=height, frames=frames, delay_cs=delay_cs, smear=smear,
    )
    marks = gif._prepare_highlights(highlights, parsed)
    spec = multi_series_figure(series, title=title, x_title=x_title, y_title=y_title)
    gif_meta = {"width": width, "height": height, "frames": frames, "delay_cs": delay_cs}
    if smear:
        gif_meta["smear"] = True
    if marks:
        gif_meta["highlights"] = marks
    spec["layout"]["meta"] = {"gif": gif_meta}
    return spec


def gif_chain_figure(
    frames,
    *,
    title="",
    x_title="",
    y_title="",
    width=360,
    height=200,
    delay_cs=8,
    smear=False,
    color="#38bdf8",
    axes=None,
) -> dict:
    """🎞️ Animated articulated link-chain / snake-block figure rendered as a looping GIF89a."""
    gif = _dragolib("dragolib.gif")
    if not all(isinstance(v, str) for v in (title, x_title, y_title)):
        raise ValueError("chain labels must be text")
    color = gif.color_hex(color)
    parsed_frames, steps, *_ = gif._prepare_chain(
        frames, width=width, height=height, delay_cs=delay_cs, smear=smear, color=color,
    )
    last = parsed_frames[-1]
    spec = series_figure(
        [p[0] for p in last],
        [p[1] for p in last],
        name="chain",
        mode="lines+markers",
        title=title,
        x_title=x_title,
        y_title=y_title,
        axes=axes,
    )
    if axes is not None and any(set(axis) - {"label", "unit", "type"} or axis["type"] != "continuous"
                                for axis in axes.values()):
        raise ValueError("chain axes must be continuous with automatic, equal spatial scale")
    gif_meta = {
        "mode": "chain",
        "steps": steps,
        "frames": [[list(pt) for pt in pts] for pts in parsed_frames],
        "width": width,
        "height": height,
        "delay_cs": delay_cs,
        "color": color,
    }
    if smear:
        gif_meta["smear"] = True
    spec["layout"].setdefault("meta", {})["gif"] = gif_meta
    return spec


def _chain_record(spec):
    """Use the existing fence contract for the lossless record carried by the GIF."""
    layout = spec["layout"]
    gif = layout["meta"]["gif"]
    args = {k: gif[k] for k in ("width", "height", "delay_cs", "color", "smear") if k in gif}
    args["title"] = layout["title"]["text"]
    if "axes" in layout["meta"]:
        args["axes"] = layout["meta"]["axes"]
    else:
        for axis in ("x", "y"):
            args[axis + "_title"] = layout[axis + "axis"]["title"]["text"]
    args["frames"] = [{"step": step, "nodes": points}
                      for step, points in zip(gif["steps"], gif["frames"], strict=True)]
    return {"kind": "gif-chain", "args": args}


def figure_gif(spec: dict) -> bytes:
    """Render a gif_series_figure or gif_chain_figure spec as animated GIF89a bytes (stdlib only)."""
    gif_mod = _dragolib("dragolib.gif")
    gif_opts = spec.get("layout", {}).get("meta", {}).get("gif", {})
    if gif_opts.get("mode") == "chain":
        return gif_mod.chain_gif_bytes(
            gif_opts["frames"],
            comment=json.dumps(_chain_record(spec), ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")).encode("utf-8"),
            width=gif_opts.get("width", 360),
            height=gif_opts.get("height", 200),
            delay_cs=gif_opts.get("delay_cs", 8),
            smear=gif_opts.get("smear", False),
            color=gif_opts.get("color", "#38bdf8"),
        )
    series = [
        {
            "x": t["x"],
            "y": t["y"],
            "name": t.get("name", ""),
            **({"color": t["line"]["color"]} if t.get("line", {}).get("color") else {}),
        }
        for t in spec.get("data", [])
    ]
    return gif_mod.series_gif_bytes(
        series,
        width=gif_opts.get("width", 360),
        height=gif_opts.get("height", 200),
        frames=gif_opts.get("frames", 24),
        delay_cs=gif_opts.get("delay_cs", 8),
        smear=gif_opts.get("smear", False),
        highlights=gif_opts.get("highlights"),
    )


def bar_figure(labels, values, *, title="", name="", x_title="", y_title="",
               value_prefix="", value_suffix="", value_format=None, orientation="v",
               annotations=None, width=None, height=None, font_size=None,
               spacing="normal") -> dict:
    """Generic bar chart with display-only numeric prefixes/suffixes.

    Plotly HTML and the existing stdlib SVG renderer both consume trace.text.
    The numeric axis retains the original values (not formatted strings).
    value_format is an optional Python numeric format, e.g. ",.2f".
    annotations are optional display-only paper labels (0..1).
    Native width, height and font_size opt in to a validated Cartesian layout.
    """
    labels, values = list(labels), list(values)
    if len(labels) != len(values):
        raise ValueError("aligned labels and values required")
    if orientation not in ("v", "h"):
        raise ValueError("orientation must be v or h")
    if not isinstance(value_prefix, str) or not isinstance(value_suffix, str):
        raise TypeError("value_prefix and value_suffix must be strings")
    if value_format is not None and not isinstance(value_format, str):
        raise TypeError("value_format must be a string or None")
    if any(type(v) not in (int, float) or (type(v) is float and not math.isfinite(v))
           for v in values):
        raise ValueError("bar values must be finite numbers")
    if any(not isinstance(label, str) for label in labels):
        raise TypeError("bar labels must be strings")
    if len(set(labels)) != len(labels):
        raise ValueError("bar labels must be unique")
    text = [escape(value_prefix + (str(v) if value_format is None else format(v, value_format))
                   + value_suffix) for v in values]
    horizontal = orientation == "h"
    trace = {"type": "bar", "orientation": orientation,
             "x": deepcopy(values if horizontal else labels),
             "y": deepcopy(labels if horizontal else values),
             "name": name, "text": text, "textposition": "outside",
             "cliponaxis": False, "hovertemplate": "%{text}<extra></extra>"}
    layout = _base_layout(title={"text": title},
                          margin={"l": 80, "r": 100, "t": 88, "b": 60},
                          xaxis={"title": {"text": x_title},
                                 "type": "linear" if horizontal else "category"},
                          yaxis={"title": {"text": y_title},
                                 "type": "category" if horizontal else "linear"})
    spec = {"data": [trace], "layout": layout}
    _apply_annotations(spec, annotations)
    if any(value is not None for value in (width, height, font_size)):
        layout.setdefault("meta", {})["native_bar_labels"] = True
    json.dumps(spec, allow_nan=False)
    return _native_cartesian_layout(spec, width, height, font_size, spacing=spacing, preserve_margin=False)


def _figure_color(color):
    """A finite, literal display color usable by Plotly and static_svg."""
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("figure color must be #RRGGBB")
    return color.lower()


def stacked_bar_figure(labels, series, *, title="", orientation="h", x_title="",
                       y_title="", value_suffix="", value_prefix="", value_format=None,
                       barmode="stack", annotations=None):
    """Compare explicit parts on a shared axis without normalization.

    Each series has a name, values aligned with labels and an optional literal
    color. Stack requires nonnegative values; relative stacks positive and
    negative values separately from zero. Reuse bar_figure and the existing
    Plotly/static_svg renderers without inferring totals or status.
    annotations are optional display-only paper labels (0..1).
    """
    if barmode not in ("stack", "relative", "group"):
        raise ValueError("stacked barmode must be stack, relative or group")
    labels = list(labels)
    if not 1 <= len(labels) <= 100:
        raise ValueError("stacked bar needs 1..100 categories")
    if not isinstance(series, (list, tuple)) or not 1 <= len(series) <= 16:
        raise ValueError("stacked bar needs 1..16 series")
    traces, names = [], set()
    for i, item in enumerate(series):
        if (not isinstance(item, dict) or set(item) - {"name", "values", "color"}
                or not {"name", "values"} <= set(item)):
            raise ValueError("stacked series requires name and values")
        name, values = item["name"], item["values"]
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("stacked series names must be unique nonempty strings")
        names.add(name)
        if (not isinstance(values, (list, tuple)) or any(
                type(v) not in (int, float) or (barmode == "stack" and v < 0)
                for v in values)):
            raise ValueError("stacked series needs numeric values (nonnegative for stack)")
        color = _figure_color(item.get("color", SERIES_COLORS[i % len(SERIES_COLORS)]))
        spec = bar_figure(labels, values, title=title, name=escape(name),
                          x_title=x_title, y_title=y_title, orientation=orientation,
                          value_suffix=value_suffix, value_prefix=value_prefix,
                          value_format=value_format)
        trace = spec["data"][0]
        # 🔢 the formatted value is drawn on every bar. Side by side (group) it stands past the bar's end, as
        # bar_figure's; stacked, an end label would lie on the next part, so it is centred inside its own part and
        # left out where that part is too small to hold it (layout.uniformtext below: plotly hides, never shrinks).
        if barmode != "group":
            trace.update(textposition="inside", insidetextanchor="middle", textangle=0)
        trace["hovertemplate"] = "%{text}<extra>%{fullData.name}</extra>"
        trace["marker"] = {"color": color}
        traces.append(trace)
    axis = "x" if orientation == "h" else "y"
    try:
        for row in zip(*(t[axis] for t in traces)):
            # Opposite signs never cancel when stacked from zero.
            for values in ([v for v in row if v >= 0], [v for v in row if v < 0]):
                if not math.isfinite(math.fsum(values)):
                    raise ValueError("stacked total must be finite")
    except OverflowError as exc:
        raise ValueError("stacked total must be finite") from exc
    layout = spec["layout"]
    layout.update(barmode=barmode, showlegend=True)
    if barmode != "group":
        layout["uniformtext"] = {"minsize": 12, "mode": "hide"}
    if barmode in ("relative", "group"):
        layout[axis + "axis"]["zeroline"] = True
    if orientation == "h":
        layout["yaxis"].update(categoryorder="array", categoryarray=labels,
                               autorange="reversed")
    result = {"data": traces, "layout": layout}
    _apply_annotations(result, annotations)
    json.dumps(result, allow_nan=False)
    return result


PIE_TEXTINFO = ("label+percent", "percent", "label", "value", "label+value", "label+value+percent", "none")


def pie_figure(labels, values, *, title="", colors=None, hole=0, textinfo="label+percent",
               sort=False, annotations=None) -> dict:
    """🥧 Parts of one whole as a pie (hole=0) or donut (0 < hole < 0.9), in the given order unless sort.

    The values are kept as given (Plotly and the static SVG both take the share); nothing is
    normalized, merged or inferred. colors are optional #RRGGBB per label. The background is transparent.
    """
    labels, values = list(labels), list(values)
    if not 1 <= len(labels) <= 64 or len(labels) != len(values):
        raise ValueError("pie needs 1..64 aligned labels and values")
    if any(not isinstance(label, str) or not label.strip() for label in labels) or len(set(labels)) != len(labels):
        raise ValueError("pie labels must be unique nonempty strings")
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values) or not any(values):
        raise ValueError("pie values must be finite, nonnegative and have a positive total")
    if type(hole) not in (int, float) or not 0 <= hole < .9:
        raise ValueError("pie hole must be in 0..0.9")
    if textinfo not in PIE_TEXTINFO:
        raise ValueError("pie textinfo must be one of " + ", ".join(PIE_TEXTINFO))
    if type(sort) is not bool:
        raise ValueError("pie sort must be true or false")
    trace = {"type": "pie", "labels": labels, "values": deepcopy(values), "sort": sort,
             "direction": "clockwise", "hole": hole, "textinfo": textinfo,
             "hovertemplate": "%{label}<br>%{value} (%{percent})<extra></extra>"}
    if colors is not None:
        if not isinstance(colors, (list, tuple)) or len(colors) != len(labels):
            raise ValueError("pie colors needs one color per label")
        trace["marker"] = {"colors": [_figure_color(c) for c in colors]}
    layout = _base_layout(title={"text": escape(title)}, showlegend=True)
    spec = {"data": [trace], "layout": layout}
    _apply_annotations(spec, annotations)
    json.dumps(spec, allow_nan=False)
    return spec

SANKEY_COLORS = ("#3c66ae", "#e17055", "#00b894", "#fdcb6e", "#6c5ce7", "#00cec9", "#d63031", "#636e72")
WATERFALL_MEASURES = ("relative", "absolute", "total")


def sankey_figure(flows, *, title="", colors=None, value_format=".1f") -> dict:
    """🔀 Named flows as a Sankey: each flow is {source, target, value}, drawn in the given order.

    Nodes appear in first-mention order; a node's label is its name and the larger of what enters and
    what leaves it (value_format). Values are kept as given: nothing is balanced, merged or inferred, and a
    flow back to an earlier stage (a cycle) is refused because it has no left-to-right place. colors is an
    optional {name: "#RRGGBB"}; other nodes take the palette in order. Write the unit in the title.
    """
    if not isinstance(flows, (list, tuple)) or not 1 <= len(flows) <= 256:
        raise ValueError("sankey needs 1..256 flows")
    rows = []
    for flow in flows:
        if not isinstance(flow, dict) or set(flow) != {"source", "target", "value"}:
            raise ValueError("each sankey flow is {source, target, value}")
        source, target, value = flow["source"], flow["target"], flow["value"]
        if any(not isinstance(name, str) or not name.strip() or len(name) > 80 for name in (source, target)) or source == target:
            raise ValueError("sankey source and target must be different nonempty names")
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError("sankey values must be finite and positive")
        rows.append({"source": source, "target": target, "value": value})
    order = list(dict.fromkeys(name for row in rows for name in (row["source"], row["target"])))
    after = {name: {row["target"] for row in rows if row["source"] == name} for name in order}
    reach, grew = {name: set(after[name]) for name in order}, True
    while grew:
        grew = False
        for name in order:
            more = set().union(*(reach[step] for step in reach[name])) - reach[name]
            if more:
                reach[name] |= more
                grew = True
    if any(name in reach[name] for name in order):
        raise ValueError("sankey flows must not form a cycle")
    if colors is not None and (not isinstance(colors, dict) or set(colors) - set(order)):
        raise ValueError("sankey colors maps node names to colors")
    if not isinstance(value_format, str):
        raise TypeError("value_format must be a string")
    paint = {name: _figure_color(colors[name]) if colors and name in colors else SANKEY_COLORS[index % len(SANKEY_COLORS)]
             for index, name in enumerate(order)}
    trace = _sankey_trace(rows, paint.__getitem__, value_format)
    trace["meta"] = {"names": order}
    spec = {"data": [trace], "layout": _base_layout(title={"text": escape(title)}, margin=dict(l=16, r=16, t=64, b=24))}
    json.dumps(spec, allow_nan=False)
    return spec


def waterfall_figure(labels, values, *, title="", measures=None, y_title="", value_format=None) -> dict:
    """🪜 Steps from one total to the next as a waterfall, in the given order.

    measures marks each step as "relative" (the default: added to the running total), "absolute" (a new
    starting total) or "total" (the running total so far; its value is not used). Values are kept as given;
    the label on a bar is its value, or the running total on a "total" bar (value_format, e.g. ",.1f").
    """
    labels, values = list(labels), list(values)
    if not 1 <= len(labels) <= 64 or len(labels) != len(values):
        raise ValueError("waterfall needs 1..64 aligned labels and values")
    if any(not isinstance(label, str) or not label.strip() for label in labels) or len(set(labels)) != len(labels):
        raise ValueError("waterfall labels must be unique nonempty strings")
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
        raise ValueError("waterfall values must be finite numbers")
    measures = ["relative"] * len(labels) if measures is None else list(measures)
    if len(measures) != len(labels) or any(m not in WATERFALL_MEASURES for m in measures):
        raise ValueError("waterfall measures needs one of " + ", ".join(WATERFALL_MEASURES) + " per label")
    if value_format is not None and not isinstance(value_format, str):
        raise TypeError("value_format must be a string or None")
    running, totals = 0, []
    for value, measure in zip(values, measures):
        running = value if measure == "absolute" else running if measure == "total" else running + value
        totals.append(running)
    shown = [total if measure == "total" else value for value, measure, total in zip(values, measures, totals)]
    trace = {"type": "waterfall", "x": [escape(label) for label in labels], "y": deepcopy(values), "measure": measures,
             "text": [str(v) if value_format is None else format(v, value_format) for v in shown],
             "meta": {"totals": totals}}
    layout = _base_layout(title={"text": escape(title)}, showlegend=False,
                          yaxis={"title": {"text": escape(y_title)}}, xaxis={"automargin": True})
    spec = {"data": [trace], "layout": layout}
    json.dumps(spec, allow_nan=False)
    return spec


def needle_figure(value, lo, hi, *, title="", unit="", ticks=None,
                  value_format=None, tick_format=None) -> dict:
    """🧭 静止した針メーター: 半円の目盛り・目盛りの数字・針 1 本・数値の表示。

    左端が lo、右端が hi。value は [lo, hi] の外なら ValueError（丸めず・黙って切り詰めず、
    呼び出し側に直させる。bar_figure / range_screen_figure と同じく入力を検証して拒否する）。
    lo・hi・value・ticks は有限の int / float だけ（bool・NaN・inf は拒否）、lo < hi。
    値は trace.meta に入力のまま残す。表示の文字は value_format / tick_format（Python の数値書式）が
    あればそれ、なければ str(値)。ticks を省くと lo から hi まで 5 つの等間隔
    （割り切れるときは int、そうでなければ最も近い float）。
    描くのは bar_figure と同じ plotly の figure JSON で、図形の座標だけが針の角度から計算した幾何。
    HTML の plotly.js も、固定済み static_svg の SVG（figure_svg）も同じ JSON を読む。
    動き・ホバーに頼る情報は無い（hoverinfo は skip）。
    """
    def number(name, v):
        if type(v) not in (int, float) or not math.isfinite(v):
            raise ValueError(f"needle {name} must be a finite number")
        return v

    lo, hi, value = number("min", lo), number("max", hi), number("value", value)
    if not lo < hi:
        raise ValueError("needle min must be less than max")
    if not lo <= value <= hi:
        raise ValueError("needle value must be within min..max")
    for name, text in (("title", title), ("unit", unit)):
        if not isinstance(text, str):
            raise TypeError(f"needle {name} must be a string")
    for name, fmt in (("value_format", value_format), ("tick_format", tick_format)):
        if fmt is not None and not isinstance(fmt, str):
            raise TypeError(f"needle {name} must be a string or None")
    if ticks is None:
        a, b = Fraction(lo), Fraction(hi)
        ticks = [(lambda f: int(f) if f.denominator == 1 else float(f))(a + (b - a) * i / 4)
                 for i in range(5)]
    else:
        ticks = [number("tick", t) for t in ticks]
        if not 2 <= len(ticks) <= 50:
            raise ValueError("needle ticks must have 2..50 entries")
        if any(not lo <= t <= hi for t in ticks) or any(a >= b for a, b in zip(ticks, ticks[1:])):
            raise ValueError("needle ticks must increase within min..max")

    def shown(v, fmt):
        return str(v) if fmt is None else format(v, fmt)

    def at(v, radius):
        """v の位置（左端 = 180°、右端 = 0°）を半径 radius の点にする。"""
        angle = math.pi * (1 - (v - lo) / (hi - lo))
        return radius * math.cos(angle), radius * math.sin(angle)

    ink, needle = "#1a1a1a", "#b3261e"   # 白地とのコントラストは 4.5 以上
    arc = [at(lo + (hi - lo) * i / 120, 1.0) for i in range(121)]
    tip, hub = at(value, 0.8), (0.0, 0.0)
    skip = dict(hoverinfo="skip", showlegend=False)
    data = [
        dict(type="scatter", mode="lines", x=[x for x, _ in arc], y=[y for _, y in arc],
             line=dict(color="#555555", width=3), **skip),
        dict(type="scatter", mode="lines", x=[hub[0], tip[0]], y=[hub[1], tip[1]],
             line=dict(color=needle, width=4), name="needle",
             meta=dict(value=value, min=lo, max=hi), **skip),
        dict(type="scatter", mode="markers", x=[hub[0]], y=[hub[1]],
             marker=dict(color=needle, size=14), **skip),
    ]
    shapes = [dict(type="line", xref="x", yref="y", x0=at(t, 0.9)[0], y0=at(t, 0.9)[1],
                   x1=at(t, 1.0)[0], y1=at(t, 1.0)[1], line=dict(color="#555555", width=2))
              for t in ticks]
    note = dict(xref="x", yref="y", showarrow=False, xanchor="center", yanchor="middle")
    annotations = [dict(note, x=at(t, 1.14)[0], y=at(t, 1.14)[1], text=escape(shown(t, tick_format)),
                        font=dict(size=13, color=ink)) for t in ticks]
    annotations.append(dict(note, x=0, y=-0.22, font=dict(size=24, color=ink),
                            text="<b>" + escape(shown(value, value_format) + unit) + "</b>"))
    hidden = dict(visible=False, showgrid=False, zeroline=False, tickvals=[], fixedrange=True)
    layout = _base_layout(
        title={"text": title}, width=400, height=280,
        margin=dict(l=24, r=24, t=56 if title else 16, b=16),
        xaxis=dict(hidden, range=[-1.35, 1.35]),
        yaxis=dict(hidden, range=[-0.4, 1.25], scaleanchor="x", scaleratio=1),
        shapes=shapes, annotations=annotations, showlegend=False)
    spec = {"data": data, "layout": layout}
    json.dumps(spec, allow_nan=False)
    return spec


def clock_figure(local_time, *, timezone=None, title="アナログ時計") -> dict:
    """Project an explicitly supplied offset-aware ISO observation as a clock.

    The caller (e.g. yourself.clock_facts) owns the instant and zone. No
    current-time lookup, timezone database, animation loop, or scheduler.
    """
    from datetime import datetime
    if not isinstance(local_time, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)", local_time):
        raise ValueError("clock local_time must include an ISO date, time and UTC offset")
    at = datetime.fromisoformat(local_time)
    if abs(at.utcoffset().total_seconds()) > 14 * 3600:
        raise ValueError("clock UTC offset must be within 14 hours")
    if timezone is not None and (not isinstance(timezone, str) or not timezone or
                                 len(timezone) > 120 or not timezone.isprintable()):
        raise ValueError("clock timezone must be a printable label or None")
    if not isinstance(title, str):
        raise ValueError("clock title must be text")

    def point(turn, radius):
        angle = 2 * math.pi * turn
        return radius * math.sin(angle), radius * math.cos(angle)

    skip = dict(hoverinfo="skip", showlegend=False)
    circle = [point(i / 120, 1) for i in range(121)]
    data = [dict(type="scatter", mode="lines", x=[x for x, _ in circle], y=[y for _, y in circle],
                 line=dict(color="#555555", width=3), **skip)]
    seconds = at.second + at.microsecond / 1e6
    minutes = at.minute + seconds / 60
    hours = (at.hour % 12) + minutes / 60
    for name, turn, radius, color, width in (
            ("hour", hours / 12, .53, "#222222", 6),
            ("minute", minutes / 60, .76, "#222222", 4),
            ("second", seconds / 60, .85, "#b3261e", 2)):
        x, y = point(turn, radius)
        data.append(dict(type="scatter", mode="lines", x=[0, x], y=[0, y], name=name,
                         line=dict(color=color, width=width), **skip))
    data.append(dict(type="scatter", mode="markers", x=[0], y=[0], marker=dict(color="#222222", size=9), **skip))
    ticks = []
    for i in range(60):
        a, b = point(i / 60, .90 if i % 5 == 0 else .96), point(i / 60, .99)
        ticks.append(dict(type="line", xref="x", yref="y", x0=a[0], y0=a[1], x1=b[0], y1=b[1],
                          line=dict(color="#555555", width=2 if i % 5 == 0 else 1)))
    note = dict(xref="x", yref="y", showarrow=False, xanchor="center", yanchor="middle")
    notes = [dict(note, x=point(i / 12, .79)[0], y=point(i / 12, .79)[1], text=str(i or 12),
                  font=dict(size=14)) for i in range(12)]
    notes.append(dict(note, x=0, y=-1.17, text=escape(local_time), font=dict(size=12)))
    if timezone is not None:
        notes.append(dict(note, x=0, y=-1.31, text=escape(timezone), font=dict(size=11)))
    hidden = dict(visible=False, showgrid=False, zeroline=False, tickvals=[], fixedrange=True)
    return {"data": data, "layout": _base_layout(
        title={"text": escape(title)}, width=360, height=400,
        margin=dict(l=12, r=12, t=48 if title else 10, b=8),
        xaxis=dict(hidden, range=[-1.18, 1.18]),
        yaxis=dict(hidden, range=[-1.44, 1.12], scaleanchor="x", scaleratio=1),
        shapes=ticks, annotations=notes, showlegend=False,
        meta={"clock": {"local_time": local_time, "timezone": timezone}})}


@lru_cache(maxsize=1)
def _matrix_statistics():
    return _dragolib().load_vendored("dragowing_saka_metrics", _distribution_source(
        "vendor/sakanalytics/metrics.py", "dragolib/_saka_backend/metrics.py"))


def _matrix_color_range(color_range):
    if type(color_range) not in (list, tuple) or len(color_range) != 2:
        raise ValueError("color_range needs two finite bounds")
    low, high = color_range
    try:
        valid = (all(type(v) in (int, float) and math.isfinite(v) for v in (low, high))
                 and low < high and math.isfinite(high-low))
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError("color_range requires an increasing finite interval")
    return low, high


def _matrix_color_value(value, low, high):
    # Generic finite-number validation has already been performed by SakAnalytics.
    if not low <= value <= high:
        raise ValueError("matrix value outside shared color range")


def matrix_colors(matrix, *, color_range):
    """Explicit color rows for static grids, using the existing heat_color.

    No normalization of the source matrix, domain inference or rounding.
    The caller can share one declared range across source and approximation.
    """
    low, high = _matrix_color_range(color_range)
    rows = _matrix_statistics().validate_numeric_matrix(matrix, max_rows=64, max_columns=64)
    for row in rows:
        for value in row:
            _matrix_color_value(value, low, high)
    return [[heat_color(value, low, high) for value in row] for row in rows]


def matrix_figure(x, y, z, *, title="", x_title="", y_title="", color_range=None, axes=None,
                  matrix_order="yx", colorbar_title="", annotations=None,
                  width=None, height=None, font_size=None, spacing="normal") -> dict:
    """🟦 分野を問わない行列の図（ヒートマップ）。ラベルの順と欠けを残し、呼び出し側のデータは写す。旧 Aoi の plot_specs。

    colorbar_title is the colour-legend label beside the scale (not an axis
    title). annotations are optional display-only paper labels (0..1).
    Native width, height and font_size opt in to a validated Cartesian layout.
    """
    x, y, z = list(x), list(y), [list(row) for row in z]
    if matrix_order == "xy":
        if len(z) != len(x) or any(len(column) != len(y) for column in z):
            raise ValueError("xy matrix requires one column per x")
        z = [list(row) for row in zip(*z)] if z else [[] for _ in y]
    elif matrix_order != "yx":
        raise ValueError("matrix_order must be yx or xy")
    if len(z) != len(y) or any(len(row) != len(x) for row in z):
        raise ValueError("matrix shape must match axis labels")
    # Empty axes describe an empty chart; nonempty observations use the
    # canonical finite/missing numeric matrix contract.
    if z and x:
        z = _matrix_statistics().validate_numeric_matrix(z, allow_missing=True)
    if not isinstance(colorbar_title, str):
        raise TypeError("colorbar_title must be a string")
    spec = {"data": [{"type": "heatmap", "x": deepcopy(x), "y": deepcopy(y),
                      "z": z, "zsmooth": False, "hoverongaps": False}],
            "layout": _clear({"template": {}, "font": {"family": FONT}, "title": {"text": title},
                              "xaxis": {"type": "category", "title": {"text": x_title}},
                              "yaxis": {"type": "category", "categoryorder": "array",
                                        "categoryarray": deepcopy(y), "title": {"text": y_title}}})}
    if color_range is not None:
        low, high = _matrix_color_range(color_range)
        for row in z:
            for value in row:
                if value is not None:
                    _matrix_color_value(value, low, high)
        # Existing Plotly / static_svg handle the color axis. Use the same
        # five stops as heat_color; exact raster colors may round differently.
        spec["data"][0].update(zmin=low, zmax=high, zauto=False,
                               colorscale=[[i/(len(PALETTE)-1), c] for i,c in enumerate(PALETTE)])
    if colorbar_title:
        label = _colorbar_title(colorbar_title)
        spec["data"][0]["colorbar"] = {"title": {"text": label}}
        spec["layout"].setdefault("meta", {})["colorbar_title"] = label
    _apply_axes(spec, axes)
    _apply_annotations(spec, annotations)
    json.dumps(spec, allow_nan=False)
    return _native_cartesian_layout(spec, width, height, font_size, spacing=spacing, preserve_margin=False)


def figure_spacing_options() -> tuple[str, ...]:
    """📐 Canonical native drawing spacing names, also usable by a host's preference control."""
    return static_svg().FIGURE_SPACINGS


def figure_spacing(spec: dict, spacing: str = "normal") -> dict:
    """Set native margin/axis spacing on a regular unplaced Plotly spec.

    An existing numeric margin or an already placed graph/animation stays
    untouched. Set topology spacing in graph_figure before label placement.
    This is display-only and leaves the input data/axes/explicit fonts intact.
    """
    return static_svg().apply_spacing(spec, spacing)


def figure_svg(spec: dict, *, id_prefix: str = "", spacing: str = "normal") -> bytes:
    """🖼️ 図の JSON を SVG に。野球の図（サブプロット・積み上げ・マスの文字）も FFSS の図も同じ道。"""
    return static_svg().Figure(spec if spacing == "normal" else figure_spacing(spec, spacing)).to_image("svg", id_prefix=id_prefix)


def _lift(color: str, page: str, target: float, alpha: float = 1) -> str:
    """🎚️ The same hue and saturation, its lightness moved away from ``page`` only as far as the contrast (drawn at
    ``alpha`` over it) needs to reach ``target``; a colour that already does is returned as it is."""
    hue, light, saturation = colorsys.rgb_to_hls(*(int(color[k:k + 2], 16) / 255 for k in (1, 3, 5)))
    step = -.01 if _contrast(page, "#000000") > _contrast(page, "#ffffff") else .01
    while _contrast(_mix(color, page, alpha), page) < target and 0 < light + step < 1:
        light += step
        color = "#" + "".join(f"{round(v * 255):02x}" for v in colorsys.hls_to_rgb(hue, light, saturation))
    return color


def _themed_color(color: str, target: float = 3) -> str:
    """🌗 One mark's colour as CSS that reads on a light and on a dark page: itself, or ``light-dark()`` of its two lifts."""
    solid = "#" + "".join(f"{v:02x}" for v in static_svg()._rgb(color))
    light, dark = (_lift(solid, page, target) for page in ("#eeeeee", "#1b1b1b"))
    return color if light == dark else f"light-dark({light},{dark})"


def figure_themed_svg(spec: dict, *, label: str = "", ink: str | None = None, spacing: str = "normal") -> str:
    """🌗 The figure as one inline ``<svg>`` that follows the page it stands on, with no script and no second drawing.

    A page shows through a transparent figure, so what must be read is judged against that page (WCAG contrast):

    - 🔤 words, axes, ticks and the neutral dark strokes are ``currentColor``, the page's own text colour, and the grid is
      that at a quarter: any theme, not only one light and one dark.
    - 📈 a coloured line, a small marker or a coloured word keeps its hue and moves only its lightness, only on the page
      where it is under 3:1 (a word 4.5:1), as ``light-dark(…)``: it follows the page's ``color-scheme``.
    - 🟦 an area (bar, slice, cell, node) keeps its exact colour, since that is the data. If one is under 2:1 on a page,
      all of the figure's areas get a thin edge there.
    - 🪟 a see-through area keeps its colour, except a near-white one on a dark page (or the reverse): mostly the page's.
    - 🏷️ a word on an area is black or white, whichever reads on it, and wears that area's colour around it.

    It names no id, so one page can hold the same figure twice: the plot area clips by its own corners, not by reference.
    The attributes hold the light page's colours, so a renderer without ``light-dark()`` draws those. A caller's own opaque
    background is its own page: such a figure is drawn as built. ``ink`` is the author's one colour already in ``spec``
    (a fence's ``ink``): its words and axes stay that hue, read on each page as any coloured word is.
    """
    def plain(svg):
        corners = {name: [f"{x:g}px {y:g}px" for x, y in ((l, t), (l + w, t), (l + w, t + h), (l, t + h))] for name, l, t, w, h in (
            (found[1], *map(float, found.groups()[1:])) for found in re.finditer(
                r'<clipPath id="([^"]*)"><rect x="([^"]*)" y="([^"]*)" width="([^"]*)" height="([^"]*)"/></clipPath>', svg))}
        return re.sub(r'clip-path="url\(#([^)]*)\)"', lambda found: f'style="clip-path:polygon({",".join(corners[found[1]])}) view-box"',
                      re.sub(r"<clipPath .*?</clipPath>", "", svg))

    if spacing != "normal":
        spec = figure_spacing(spec, spacing)
    layout = spec["layout"]
    head = f' role="img" aria-label="{html.escape(label, quote=True)}"' if label else ""
    if any(layout.get(key) not in ("rgba(0,0,0,0)", "transparent") for key in ("paper_bgcolor", "plot_bgcolor")):
        return plain(figure_svg(spec).decode("utf-8").strip()).replace(' xmlns="http://www.w3.org/2000/svg"', head, 1)
    inks, pages = ((ink, ink) if ink else ("#1f2328", "#d1f7c4")), ("#eeeeee", "#1b1b1b")
    heat = any(trace.get("type") == "heatmap" for trace in spec["data"])
    meta = [trace.get("meta") or {} for trace in spec["data"]]   # a graph's pale edge: its own outline carries it
    pale = {trace["line"]["color"] for trace, own, before in zip(spec["data"], meta, [{}, *meta])
            if own.get("role") != "outline" and (own.get("framed") or before.get("role") == "outline")}
    halo_of = re.compile(r'<text [^>]*fill="([^"]*)" stroke="\1" stroke-width="([^"]*)" stroke-linejoin="round"[^>]*>[^<]*</text>'
                         r'(?=<text )')
    drawings = []
    for each in inks:
        halos = {}
        raw = figure_svg(_ink(deepcopy(spec), each)).decode("utf-8").strip()
        parts = re.split(r"(<[^>]*>)", halo_of.sub(lambda m: f'<halo c="{m[1]}" w="{m[2]}">', raw))
        kept = []
        for part in parts:
            if part.startswith("<halo "):
                halos[len(kept)] = re.findall(r'"([^"]*)"', part)
            elif part:
                kept.append(part)
        drawings.append((kept, halos))
    (light, light_halos), (dark, dark_halos) = drawings
    if len(light) != len(dark):
        raise ValueError("the light and the dark drawing differ in more than colour")
    solid = lambda color: "#" + "".join(f"{v:02x}" for v in static_svg()._rgb(color))

    def veil(color, page):   # a see-through area as asked; a near-white one on a dark page (or the reverse) mostly the page
        if _contrast(solid(color), page) < 12:
            return color
        near = _mix(solid(color), page, .35)
        return _rgba(near, float(color[color.rindex(",") + 1:-1])) if color.startswith("rgba") else near

    items, areas, fades = [], [], [1.0]
    for n, (part, other) in enumerate(zip(light, dark)):
        found = re.match(r"<(\w+)", part)
        if not found or part.startswith("</"):
            if part == "</g>":
                fades.pop()
            items.append(part)
            continue
        tag, attrs, night = found[1], dict(re.findall(r'([\w:-]+)="([^"]*)"', part)), dict(re.findall(r'([\w:-]+)="([^"]*)"', other))
        if tag == "g":
            faded = "".join(light[n:light.index("</g>", n)]) if "opacity" in attrs else ""
            fades.append(0 if re.search(r'fill="[#r]', faded) else fades[-1] * float(attrs.get("opacity", 1)))   # 0: a veil
        style = {}

        def put(key, day, dusk):
            attrs[key] = day
            if day != dusk:
                style[key] = f"light-dark({day},{dusk})"

        def paint(key, target, fade=1.0):
            day, dusk = attrs[key], night[key]
            if day in ("none", "currentColor") or key == "fill" and day == "rgba(0,0,0,0)":
                return
            if not ink and (day, dusk) == inks or day == dusk and solid(day) in ("#444444", "#555555") and not day.startswith("rgba"):
                attrs[key] = "currentColor"
            elif day.startswith("rgba") and tuple(map(solid, (day, dusk))) == inks:
                attrs[key + "-opacity"] = day[day.rindex(",") + 1:-1]
                attrs[key] = "currentColor"
                if ink:
                    put(key, *(_lift(ink, page, target) for page in pages))
            elif day.startswith("rgba"):
                put(key, veil(day, pages[0]), veil(dusk, pages[1]))
            elif key == "stroke" and solid(day) == "#ffffff" and attrs.get("fill", "none") != "none":
                attrs[key] = "var(--ui-bg,Canvas)"   # a white seam between areas stands for the page
            else:
                thin = fade < 1   # a pale line is read by what its opacity leaves of it
                put(key, veil(day, pages[0]) if not fade else day if day in pale else
                    _lift(solid(day), pages[0], 2 if thin else target, fade),
                    veil(dusk, pages[1]) if not fade else _lift(solid(dusk), pages[1], 4 if thin else target, fade))

        if tag == "text":
            size, words = float(attrs["font-size"]), light[n + 1]
            wide = static_svg()._text_width(html.unescape(words), size)
            x, y = float(attrs["x"]) + {"start": wide / 2, "end": -wide / 2}.get(attrs["text-anchor"], 0), float(attrs["y"])
            under = next((area for area in reversed(areas) if area["holds"](x, y, n)), None)
            around = [halos.get(n) for halos in (light_halos, dark_halos)]
            if under and not any(around):
                own = solid(attrs["fill"])
                attrs["fill"] = own if attrs["fill"] != inks[0] and _contrast(own, under["color"]) >= 4.5 else max(
                    ("#1a1a1a", "#ffffff"), key=lambda c: _contrast(c, under["color"]))
                if wide > under["wide"]:
                    attrs.update({"stroke": under["color"], "stroke-width": "3", "stroke-linejoin": "round", "paint-order": "stroke"})
            else:
                paint("fill", 4.5)
                if any(around):
                    attrs.update({"stroke-width": max((halo[1] for halo in around if halo), key=float),
                                  "stroke-linejoin": "round", "paint-order": "stroke"})
                    put("stroke", *(halo[0] if halo else "transparent" for halo in around))
        elif tag != "svg":
            fill = attrs.get("fill", "none")
            box = {key: float(attrs[key]) for key in ("x", "y", "width", "height", "cx", "cy", "r") if key in attrs}
            sector = tag == "path" and " A" in attrs["d"] and attrs["d"].endswith("Z")
            is_area = (fill != "none" and not fill.startswith("rgba") and float(attrs.get("fill-opacity", 1)) == 1
                       and (tag == "rect" or sector or tag == "circle" and box["r"] >= 6))
            if is_area:
                step = heat and tag == "rect" and box["width"] == 14   # a colour bar's 32 steps are one strip
                area = {"color": solid(fill), "attrs": attrs, "style": style, "edge": "stroke" not in attrs and not step,
                        "wide": box.get("width", 2 * box.get("r", 0))}
                if sector:   # its own label is the next thing drawn
                    area["holds"] = lambda x, y, at, n=n: all(re.match("</?text|[^<]", part) for part in light[n + 1:at])
                elif tag == "circle":
                    area["holds"] = lambda x, y, at, b=box: math.hypot(x - b["cx"], y - b["cy"]) <= b["r"]
                else:
                    area["holds"] = lambda x, y, at, b=box: (0 <= x - b["x"] <= b["width"] and 0 <= y - b["y"] <= b["height"])
                areas.append(area)
            elif fill != "none":
                paint("fill", 3, fades[-1])
            if "stroke" in attrs:
                paint("stroke", 3, fades[-1])
        items.append((tag, attrs, style, part.endswith("/>")))
    faint = [any(_contrast(area["color"], page) < 2 for area in areas if area["edge"]) for page in pages]
    for area in areas:
        if area["edge"] and any(faint):
            area["attrs"].update({"stroke": "currentColor" if faint[0] else "none", "stroke-opacity": ".5"})
            if not all(faint):
                area["style"]["stroke"] = "light-dark({},{})".format(*("currentColor" if on else "transparent" for on in faint))
    fonts = Counter(item[1]["font-family"] for item in items if item[0] == "text" and isinstance(item, tuple))
    family = fonts.most_common(1)[0][0] if fonts else ""
    out = []
    for item in items:
        if isinstance(item, str):
            out.append(item)
            continue
        tag, attrs, style, closed = item
        if tag == "rect" and attrs.get("fill") == "rgba(0,0,0,0)" and "stroke" not in attrs:
            continue   # the transparent paper and plot area draw nothing
        if tag == "svg":
            attrs.pop("xmlns")
            attrs = {**attrs, **({"font-family": family} if family else {})}
            out.append("<svg" + head + "".join(f' {k}="{v}"' for k, v in attrs.items()) + ">")
            continue
        if attrs.get("font-family") == family:
            attrs.pop("font-family", None)
        css = f' style="{";".join(f"{k}:{v}" for k, v in style.items())}"' if style else ""
        out.append(f"<{tag}" + "".join(f' {k}="{v}"' for k, v in attrs.items()) + css + ("/>" if closed else ">"))
    return plain("".join(out))


def write_ffss(records_path, out_dir, *, svg: bool = True) -> list[Path]:
    """📊 FFSS の記録から ffss.html（plotly.js）と svg/F<NN>_<識別子>.svg（static_svg、Chrome なし）を書く。"""

    pm = static_svg()
    figs = ffss_figures(read_ffss(records_path))
    if not figs:
        raise ValueError("FFSS の図にする記録が無い（run E30・E31・E32 か verify の --jsonl）")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    blocks = "".join(f'<section><h2>{escape(name)}</h2>{pm.Figure(spec).to_html(include_plotlyjs=False, full_html=False, div_id=name)}</section>'
                     for name, spec in figs.items())
    page = (f'<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><title>📊 FFSS の図</title>'
            f'<script src="https://cdn.plot.ly/plotly-{pm.PLOTLY_JS}.min.js" charset="utf-8"></script>'
            f'<style>body{{font-family:{pm.FONT};margin:16px}}h2{{font-size:16px}}</style></head>'
            f'<body><h1>📊 FFSS の図（記録から）</h1>{blocks}</body></html>\n')
    written = [out / "ffss.html"]
    written[0].write_text(page, encoding="utf-8")
    if svg:
        (out / "svg").mkdir(exist_ok=True)
        for name, spec in figs.items():
            path = out / "svg" / f"{name}.svg"
            path.write_bytes(figure_svg(spec))
            written.append(path)
    return written


# ====================================================================================================
# ⭕ 2〜8 個の条件の重なりの格子と内訳
# 条件の重なり（load_overlap の結果）の図。マスの格子と、領域ごとの内訳の積み上げ棒。
#
# n 個の集合の 2^n 領域を 1 つずつ置く。空の領域も 0 のまま格子に置く。円は描かない。面積は件数と無関係。
# 返すのは Plotly の JSON 仕様（data / layout）だけ。plotly パッケージも numpy も使わない。
# ====================================================================================================

GAP = 8  # 枠どうし・マスどうしの間隔（px）。px の値は 8 の倍数にしている
LABEL = 24  # 集合の番号ラベルの高さ（px）
BAR_ROW = 24  # 内訳の棒 1 本の高さ（px）
MAX_SERIES = 7  # 内訳で色を付ける値の数。残りは「その他」にまとめる
BY_KEYS = ("team", "team_name", "league", "season", "upper_half")  # 内訳に使える列（unit の項目）
# 集合の枠と内訳の値の色。先頭から固定の順（値の昇順・集合の番号順）で割り当てる。
SERIES_COLORS = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948")
OTHER_COLOR = "#898781"
# 件数は一つの色相（青）の薄い→濃い。
COUNT_SCALE = [[0.0, "#cde2fb"], [0.25, "#86b6ef"], [0.5, "#3987e5"], [0.75, "#1c5cab"], [1.0, "#0d366b"]]
INK = "#1a1a1a"
TITLE_LEFT = dict(x=0, xref="container", xanchor="left", font=dict(size=14))  # 図が題より狭くても左が切れない


def _esc(text) -> str:
    """Plotly の文字は HTML の一部を解釈する。条件式の < > & をそのまま見せる。"""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _bits_text(bits) -> str:
    return "".join("1" if bit else "0" for bit in bits)


def _gray(width: int) -> list[int]:
    """0 .. 2^width-1 をグレイ符号の順に。先頭の集合（最上位ビット）が 1 の側から始める。"""
    return [k ^ (k >> 1) for k in range(1 << width)][::-1]


def _pattern(value: int, width: int) -> tuple:
    return tuple(bool(value >> (width - 1 - j) & 1) for j in range(width))


def karnaugh(n: int) -> tuple[list[tuple], list[tuple]]:
    """行と列の並び。行は前半 n//2 個の集合、列は残りの集合の入る/入らないの組。

    隣り合う行どうし・列どうしは 1 つの集合だけが違う。マス (r, c) の領域は rows[r] + cols[c]。
    """
    if n < 2:
        raise ValueError("格子にする集合は 2 個以上")
    rows = n // 2
    return (
        [_pattern(v, rows) for v in _gray(rows)],
        [_pattern(v, n - rows) for v in _gray(n - rows)],
    )


def _runs(flags: list[bool]) -> list[tuple[int, int]]:
    """True が続く区間（開始, 終了）。"""
    runs, start = [], None
    for index, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            runs.append((start, index - 1))
            start = None
    return runs


def _set_label(index: int, cond: dict) -> str:
    return f"S{index + 1}: {_esc(cond['label'])}"


def grid_figure(overlap: dict) -> dict:
    """2^n 領域を、カルノー図の並びの格子に置く。マスの数は件数、色は件数（濃いほど多い）。

    集合は枠で示す（行の集合は横長、列の集合は縦長の長方形）。
    """
    conds = overlap["conditions"]
    n = len(conds)
    rows, cols = karnaugh(n)
    row_sets = len(rows[0])
    region = {tuple(r["bits"]): r for r in overlap["regions"]}
    cell = 64 if len(cols) <= 8 else 40
    gap = GAP / cell
    z = [[region[rp + cp]["count"] for cp in cols] for rp in rows]
    custom = [
        [
            {"name": _esc(region[rp + cp]["name"]), "bits": _bits_text(rp + cp), "count": region[rp + cp]["count"]}
            for cp in cols
        ]
        for rp in rows
    ]
    # 枠は格子の外へはみ出す。軸の座標だとはみ出しが切られるので、paper 座標（格子 = 0..1）にする。
    px = lambda x: (x + 0.5) / len(cols)  # noqa: E731
    py = lambda y: 1 - (y + 0.5) / len(rows)  # noqa: E731
    shapes, notes, legend = [], [], []
    for i in range(n):
        by_row = i < row_sets
        axis, k = (rows, i) if by_row else (cols, i - row_sets)
        color = SERIES_COLORS[i % len(SERIES_COLORS)]
        out = (k + 1) * gap  # 同じ側の集合どうしで枠が重ならないよう、外へ GAP ずつずらす
        for a, b in _runs([p[k] for p in axis]):
            if by_row:
                x0, x1, y0, y1 = -0.5 - out, len(cols) - 0.5 + out, a - 0.5 + gap, b + 0.5 - gap
            else:
                x0, x1, y0, y1 = a - 0.5 + gap, b + 0.5 - gap, -0.5 - out, len(rows) - 0.5 + out
            shapes.append(
                dict(type="rect", name=f"S{i + 1}", xref="paper", yref="paper",
                     x0=px(x0), x1=px(x1), y0=py(y0), y1=py(y1),
                     line=dict(color=color, width=2), fillcolor="rgba(0,0,0,0)", layer="above")
            )
            at = dict(showarrow=False, text=f"<b>S{i + 1}</b>", font=dict(size=12, color=INK),
                      bgcolor="#ffffff", bordercolor=color, borderwidth=2, borderpad=2, xref="paper", yref="paper")
            # 入れ子の枠は中心が同じになりやすい。ラベルは集合ごとに LABEL px ずつずらして重ならないようにする
            # （枠の区間からは出さない）。
            spread = (k - (len(axis[0]) - 1) / 2) * LABEL
            room = max(0, (b - a + 1) * cell / 2 - LABEL / 2)
            spread = max(-room, min(room, spread))
            if by_row:  # 右の外側
                at.update(x=px(x1), y=py((y0 + y1) / 2), xanchor="left", yanchor="middle", xshift=4, yshift=-spread)
            else:  # 下の外側
                at.update(x=px((x0 + x1) / 2), y=py(y1), xanchor="center", yanchor="top", yshift=-4, xshift=spread)
            notes.append(at)
        # 空の配列だと Plotly はトレースを非表示にして凡例にも出さない。[None] なら線の見本だけ出る。
        legend.append(
            dict(type="scatter", x=[None], y=[None], mode="lines", name=_set_label(i, conds[i]),
                 line=dict(color=color, width=2), meta={"role": "legend", "set": i + 1})
        )
    col_sets = n - row_sets
    plot_w, plot_h = len(cols) * cell, len(rows) * cell
    longest = max(len(_set_label(i, c)) for i, c in enumerate(conds))
    legend_w = 8 * ceil((longest * 8 + 48) / 8)
    side = row_sets * GAP + 48  # 行の集合の枠とラベルが外へ出る分
    margin = dict(l=48 + 16 * row_sets, r=side + legend_w, t=136 + 16 * col_sets, b=48 + 16 * col_sets)
    heat = dict(
        type="heatmap", x=list(range(len(cols))), y=list(range(len(rows))), z=z,
        texttemplate="%{z}", textfont=dict(family=FONT, size=16 if cell == 64 else 12),
        customdata=custom, colorscale=COUNT_SCALE, zmin=0, zsmooth=False, xgap=2, ygap=2,
        showscale=False, showlegend=False,
        hovertemplate="領域 %{customdata.name}<br>桁 %{customdata.bits}<br>件数 %{customdata.count}<extra></extra>",
    )
    hidden = dict(ticks="outside", tickcolor="rgba(0,0,0,0)", showgrid=False, zeroline=False, tickfont=dict(size=12))
    span = lambda a, b: f"S{a}" if a == b else f"S{a}–S{b}"  # noqa: E731
    layout = _base_layout(
        title=dict(
            text=(f"条件の重なり: {n} 集合・{2 ** n} 領域<br>"
                  f"行は {span(1, row_sets)}、列は {span(row_sets + 1, n)} に入る(1)・入らない(0)<br>"
                  "隣のマスは 1 つの集合だけ違う。空の領域も 0 で置く"),
            **deepcopy(TITLE_LEFT),
        ),
        width=max(640, margin["l"] + plot_w + margin["r"]),  # 題が切れない最小幅
        height=margin["t"] + plot_h + margin["b"],
        margin=margin,
        xaxis=dict(tickvals=list(range(len(cols))), ticktext=[_bits_text(c) for c in cols], side="top",
                   range=[-0.5, len(cols) - 0.5], ticklen=col_sets * GAP + 8, **hidden),
        yaxis=dict(tickvals=list(range(len(rows))), ticktext=[_bits_text(r) for r in rows],
                   range=[len(rows) - 0.5, -0.5], ticklen=row_sets * GAP + 8, **hidden),
        shapes=shapes,
        annotations=notes,
        legend=dict(x=1 + side / plot_w, xanchor="left", y=1, yanchor="top", font=dict(size=12)),
        meta={
            "kind": "overlap_grid",
            "source": "season.jsonl",
            "sets": [{"index": i + 1, "label": c["label"]} for i, c in enumerate(conds)],
            "rows": [_bits_text(r) for r in rows],
            "cols": [_bits_text(c) for c in cols],
            "z": z,
        },
    )
    return {"data": [heat, *legend], "layout": layout}


def _label(value) -> str:
    return value if isinstance(value, str) else _exact_text(value)


def breakdown_figure(overlap: dict, by: str = "team", keep: tuple = ()) -> dict:
    """領域ごとの件数を、`by` の値で分けた積み上げ棒。長さが件数、色が値。

    色は値の昇順で割り当てる。MAX_SERIES を超える値は「その他」にまとめ、中身はホバーに出す。
    `keep` の値（文字列で書く）は件数にかかわらず別の色で残す。件数 0 の領域は棒にせず、数を題に書く
    （格子とページの表には出ている）。
    """
    if by not in BY_KEYS:
        raise ValueError(f"内訳の列は {', '.join(BY_KEYS)} のどれか: {by}")
    units = overlap["units"]
    if not units:
        raise ValueError("内訳にする行がない")
    totals = Counter(unit[by] for unit in units)
    order = sorted(totals, key=lambda v: (v is None, v))
    forced = [v for v in order if _label(v) in keep]
    if len(forced) > MAX_SERIES:
        raise ValueError(f"breakdown-keep で別の色に残せる値は {MAX_SERIES} 個まで")
    rest = sorted((v for v in order if v not in forced), key=lambda v: -totals[v])
    shown = set(forced + rest[: max(0, MAX_SERIES - len(forced))])
    kept = [v for v in order if v in shown]
    folded = [v for v in order if v not in shown]

    regions = sorted((r for r in overlap["regions"] if r["count"]), key=lambda r: -r["count"])
    empty = len(overlap["regions"]) - len(regions)
    labels = [f"{_bits_text(r['bits'])}  ({r['count']})" for r in regions]
    members = [Counter(units[i][by] for i in r["unit_index"]) for r in regions]
    traces = []
    for slot, value in enumerate(kept):
        traces.append(
            dict(type="bar", orientation="h", name=_esc(_label(value)), y=labels,
                 x=[m[value] for m in members],
                 marker=dict(color=SERIES_COLORS[slot % len(SERIES_COLORS)], line=dict(color="#ffffff", width=2)),
                 hovertemplate="領域 %{y}<br>" + _esc(_label(value)) + " %{x}<extra></extra>",
                 meta={"role": "series", "value": value})
        )
    if folded:
        inside = [", ".join(f"{_esc(_label(v))} {m[v]}" for v in folded if m[v]) for m in members]
        traces.append(
            dict(type="bar", orientation="h", name="その他", y=labels,
                 x=[sum(m[v] for v in folded) for m in members],
                 marker=dict(color=OTHER_COLOR, line=dict(color="#ffffff", width=2)),
                 customdata=inside,
                 hovertemplate="領域 %{y}<br>その他 %{x}<br>%{customdata}<extra></extra>",
                 meta={"role": "other", "values": folded})
        )
    biggest = max(r["count"] for r in regions) if regions else 0
    count_axis = dict(title=dict(text="件数"), rangemode="tozero", tickformat="d")
    if biggest <= 10:
        count_axis["dtick"] = 1  # 少ないときに 2.5 件の目盛りが出ない
    plot_h = max(len(regions), 1) * BAR_ROW
    longest = max([len(t["name"]) for t in traces] + [3])
    layout = _base_layout(
        title=dict(
            text=(f"領域ごとの内訳（{by}）<br>棒の長さは件数、左の括弧の数は領域の件数。"
                  f"空の領域 {empty} 個は棒にしない"
                  + (f"。{len(folded)} 個の値は「その他」" if folded else "")),
            **deepcopy(TITLE_LEFT),
        ),
        width=1040,
        height=plot_h + 160,
        margin=dict(l=168, r=8 * ceil((longest * 8 + 56) / 8), t=96, b=64),
        barmode="stack",
        bargap=0.2,
        xaxis=count_axis,
        yaxis=dict(type="category", categoryorder="array", categoryarray=labels, autorange="reversed", automargin=True),
        legend=dict(x=1.02, xanchor="left", y=1, yanchor="top", font=dict(size=12), traceorder="normal"),
        meta={
            "kind": "overlap_breakdown",
            "source": "season.jsonl",
            "by": by,
            "empty_regions": empty,
            "folded": folded,
            "regions": [
                {"bits": _bits_text(r["bits"]), "count": r["count"], "by": {_label(v): c for v, c in m.items()}}
                for r, m in zip(regions, members)
            ],
        },
    )
    return {"data": traces, "layout": layout}


def venn_figures(overlap: dict, by: str = "team", keep: tuple = ()) -> dict[str, dict]:
    """Python から呼ぶ入口。load_overlap の結果から二つの図の仕様を返す。"""
    return {"overlap_grid": grid_figure(overlap), "overlap_breakdown": breakdown_figure(overlap, by, keep)}


# ====================================================================================================
# 📄 HTML（Markdown は自作の markdown.py）
# HTML。文章と表は Markdown から作る。Plotly は index.html の図（軌跡、球団×年、条件の重なり）だけ。
# ====================================================================================================

_STYLE = """
body { margin: 1.5rem auto; max-width: 1100px; color: #1a1a1a; background: #fff;
  font-family: @@FONT@@; line-height: 1.5; }
h1, h2 { font-weight: 650; }
a { color: #0b57d0; }
pre { white-space: pre-wrap; background: #f7f7f7; padding: 0.8rem 1rem; }
table { border-collapse: collapse; margin: 0.4rem 0 1rem; }
td, th { border: 1px solid #ddd; padding: 0.15rem 0.45rem; vertical-align: top; text-align: left; }
caption { text-align: left; font-weight: 650; padding-bottom: 0.25rem; }
.figure { min-height: 480px; }
.provenance { color: #333; }
details { margin: 0.75rem 0 1.1rem; }
summary { cursor: pointer; }
""".replace("@@FONT@@", FONT)

_SAFE_ANCHOR = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
_CARD_FIELDS = ("unit", "season", "team", "team_name", "focus", "surprise", "question", "values", "context")
_COUNTEREXAMPLE_ORDER = (
    "反例の並びは記録の順である。`surprise` の絶対値の降順。同点は `season`、次に `team`。"
)
_SUMMARY_FORMS = (("original", "元"), ("converse", "逆"), ("inverse", "裏"), ("contrapositive", "対偶"))

_INDEX_MD = """\
入力ファイル: `season.jsonl`, `propositions.jsonl`。値は記録のまま。
{: .provenance}

## 得点順位 × 失点順位

@@TRAJECTORY@@

## 球団 × 年（`@@COLUMN@@`）

@@HEATMAP@@

## 条件集合の重なり

@@OVERLAP_NOTE@@

@@OVERLAP_GRID@@

@@OVERLAP_BREAKDOWN@@

@@OVERLAP@@

[命題の一覧](propositions.html)
"""

_AFTER_SUMMARY = """\
入力ファイル: `propositions.jsonl`。`hold` と反例（`n - hold`）は記録の `n` と `hold` から数える。`rate` はファイルの数のまま置く。反例の表の行数は `counterexamples` の長さで、`n - hold` とは別に置く。除外した反例は全命題で 145 行。`held_out` の再確認は 8 命題にある。
{: .provenance}

[球団年の図へ](index.html)
"""


@lru_cache(maxsize=1)
def _markdown_library():
    """📝 自作の markdown.py（myon-bioinformatics/markdown を vendor/markdown に写し、vendor.lock.json で固定）。

    名前は子どうしでぶつからないように dragowing_markdown。Python-Markdown（PyPI）は使わない。
    """
    return _dragolib().load_vendored("dragowing_markdown", _distribution_source(
        "vendor/markdown/markdown.py", "dragolib/_markdown_backend/markdown.py"))


def render_md(source: str) -> str:
    """ページは Python で組んだ Markdown。図の <div>・<details> は HTML のまま通し、{: .class} を読む。"""
    return _markdown_library().markdown_to_html(source, raw_html=True, attr_list=True)


def to_builtin(obj):
    if isinstance(obj, bool):
        return bool(obj)
    if isinstance(obj, str):
        return obj
    if isinstance(obj, int) and not isinstance(obj, bool):
        return int(obj)
    if isinstance(obj, float):
        if obj != obj or obj in (float("inf"), float("-inf")):
            raise ValueError("非有限の数は置かない")
        return float(obj)
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(key): to_builtin(value) for key, value in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_builtin(value) for value in obj]
    module = type(obj).__module__
    if module == "numpy":
        if hasattr(obj, "tolist"):
            return to_builtin(obj.tolist())
        return to_builtin(obj.item())
    raise TypeError(f"JSON にできない型: {type(obj)!r}")


def embed_json(obj) -> str:
    raw = json.dumps(to_builtin(obj), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    return raw.replace("<", "\\u003c")


def exact_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def md_inline(value) -> str:
    """Markdown に渡す前に HTML の区切りだけを逃がす。"""
    text = value if isinstance(value, str) else exact_json(value)
    return html.escape(text, quote=False)


def spec_from(page: str, div_id: str) -> dict:
    marker = f'id="{div_id}-data">'
    start = page.index(marker) + len(marker)
    end = page.index("</script>", start)
    return json.loads(page[start:end])


def _js_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def range_screen_figure(report: dict) -> dict:
    """Draw recorded PythDRagoras range-screen decisions; never rejudge them.

    Each active rule has its own row. One-sided bounds show only their actual
    finite endpoint, not a fabricated finite interval. Open endpoints use an
    open marker. Candidate status is supplied by the producer.
    """
    def label(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("range report requires nonempty labels")
        return escape(value)

    def finite(value):
        if type(value) not in (float, int) or not math.isfinite(value):
            raise ValueError("range report requires finite numeric coordinates")
        return value

    if not isinstance(report, dict) or report.get("status") not in ("ok", "conflict"):
        raise ValueError("expected range screening report")
    unit = label(report.get("unit"))
    rules, candidates, skipped = (report.get(k) for k in ("active", "candidates", "skipped"))
    if not all(isinstance(rows, list) for rows in (rules, candidates, skipped)):
        raise ValueError("range report requires active, candidates and skipped lists")
    data, rows = [], []
    colors = {"hard": "#2866a8", "typical": "#b07825"}
    for i, rule in enumerate(rules):
        key = label(rule["id"])
        kind = rule["kind"]
        if kind not in colors:
            raise ValueError("unknown range rule kind")
        if label(rule["unit"]) != unit:
            raise ValueError("active range rule unit mismatch")
        source = label(rule["source"])
        lo, hi = rule["lower"], rule["upper"]
        lc, uc = rule["lower_closed"], rule["upper_closed"]
        if type(lc) is not bool or type(uc) is not bool or lo is None and hi is None:
            raise ValueError("invalid range endpoints")
        if lo is not None:
            finite(lo)
        if hi is not None:
            finite(hi)
        if lo is not None and hi is not None and (lo > hi or lo == hi and not (lc and uc)):
            raise ValueError("empty recorded rule")
        ends = [(value, closed, side) for value, closed, side in
                ((lo, lc, "lower"), (hi, uc, "upper")) if value is not None]
        rows.append(f"{key} ({kind})" + (" →" if hi is None else " ←" if lo is None else ""))
        data.append(dict(type="scatter", mode="lines+markers" if len(ends) == 2 else "markers",
                         name=key, x=[v for v, _, _ in ends], y=[i]*len(ends),
                         marker=dict(color=colors[kind], size=10,
                                     symbol=["circle" if closed else "circle-open" for _, closed, _ in ends]),
                         line=dict(color=colors[kind], dash="solid" if kind == "hard" else "dash"),
                         text=[f"{side}; {'closed' if closed else 'open'}; {source}" for _, closed, side in ends],
                         hovertemplate="%{x}<br>%{text}<extra></extra>", showlegend=False))
    states = {"rejected": ("x", "#bc4444"), "outside_reference": ("diamond-open", "#b07825"),
              "not_excluded": ("circle-open", "#2866a8"), "undetermined": ("square-open", "#666666"),
              "conflict": ("cross-open", "#883a91")}
    groups = {key: [] for key in states}
    intervals = []
    for index, candidate in enumerate(candidates, 1):
        value = candidate["value"]
        state = candidate["status"]
        if state not in groups:
            raise ValueError("unknown candidate status")
        hard = candidate["violated_hard"]
        typical = candidate["outside_typical"]
        if not isinstance(hard, list) or not isinstance(typical, list):
            raise ValueError("range candidate requires reason lists")
        text = ("hard: " + ", ".join(map(label, hard)) + "; typical: " + ", ".join(map(label, typical)))
        if not isinstance(value, dict):
            groups[state].append((finite(value), text))
            continue
        if set(value) != {"lower", "upper", "lower_closed", "upper_closed"}:
            raise ValueError("invalid recorded candidate interval")
        lo, hi, lc, uc = (value[k] for k in ("lower", "upper", "lower_closed", "upper_closed"))
        if type(lc) is not bool or type(uc) is not bool:
            raise ValueError("invalid recorded candidate interval endpoints")
        lo = None if lo is None else finite(lo)
        hi = None if hi is None else finite(hi)
        if lo is not None and hi is not None and (lo > hi or lo == hi and not (lc and uc)):
            raise ValueError("empty recorded candidate interval")
        intervals.append((index, state, text, lo, hi, lc, uc))
    if any(groups.values()) or not intervals:
        rows.append("Candidates (recorded status)")
    for state, points in groups.items():
        if not points:
            continue
        symbol, color = states[state]
        data.append(dict(type="scatter", mode="markers", name=state,
                         x=[v for v, _ in points], y=[len(rules)]*len(points),
                         text=[t for _, t in points], marker=dict(symbol=symbol, color=color, size=12),
                         hovertemplate="%{x}<br>%{text}<extra></extra>"))
    for index, state, text, lo, hi, lc, uc in intervals:
        row = len(rows)
        caption = f"Candidate {index} ({state})"
        ends = [(v, closed, side) for v, closed, side in
                ((lo, lc, "lower"), (hi, uc, "upper")) if v is not None]
        if not ends:
            rows.append(caption + ": no bounds")
            continue
        rows.append(caption + (" →" if hi is None else " ←" if lo is None else ""))
        _, color = states[state]
        data.append(dict(type="scatter", mode="lines+markers" if len(ends) == 2 else "markers",
                         name=caption, x=[v for v, _, _ in ends], y=[row]*len(ends),
                         marker=dict(color=color, size=10,
                                     symbol=["circle" if closed else "circle-open" for _, closed, _ in ends]),
                         line=dict(color=color), text=[f"{side}; {text}" for _, _, side in ends],
                         hovertemplate="%{x}<br>%{text}<extra></extra>", showlegend=False))
    notes = [f"{label(s['id'])}: {label(s['reason'])}" for s in skipped]
    heading = "Recorded range screening" + (" — conflicting premises" if report["status"] == "conflict" else "")
    annotations = ([dict(text="Skipped: " + "; ".join(notes), x=0, y=1.03, xref="paper",
                         yref="paper", showarrow=False, xanchor="left")] if notes else [])
    return {"data": data, "layout": _base_layout(
        title={"text": heading}, height=max(320, 155+36*len(rows)),
        xaxis={"title": {"text": unit}},
        yaxis={"tickmode": "array", "tickvals": list(range(len(rows))), "ticktext": rows,
               "autorange": "reversed", "automargin": True, "fixedrange": True},
        annotations=annotations, legend={"orientation": "h", "y": -0.18},
    )}


def xyz_figure(text, columns=("x", "y", "z"), *, delimiter=",", label=None):
    """Draw arbitrary finite XYZ columns without a dataframe dependency."""
    import csv
    import io
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    required = set(columns) | ({label} if label else set())
    if len(columns) != 3 or not reader.fieldnames or not required <= set(reader.fieldnames):
        raise ValueError("missing XYZ or label columns")
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("duplicate column names")
    coords = {axis: [] for axis in "xyz"}
    labels = []
    for row in reader:
        if None in row or any(row[k] is None for k in required):
            raise ValueError("invalid row width")
        for axis, column in zip("xyz", columns):
            value = float(row[column])
            if not math.isfinite(value):
                raise ValueError("expected finite XYZ coordinates")
            coords[axis].append(value)
        labels.append(escape(row[label]) if label else str(len(labels) + 1))
    if not labels:
        raise ValueError("no points")
    trace = dict(type="scatter3d", mode="markers", text=labels, marker=dict(size=4),
                 hovertemplate="%{text}<br>(%{x}, %{y}, %{z})<extra></extra>", **coords)
    scene = {axis + "axis": {"title": {"text": escape(column)}} for axis, column in zip("xyz", columns)}
    return {"data": [trace], "layout": _clear({"scene": {**scene, "aspectmode": "data"}, "height": 570})}


def xyz_rows_figure(points, columns=("x", "y", "z"), *, label=None):
    """xyz_figure for rows already parsed (a table in a document): the same checks, the same figure.

    A fence cannot carry delimited text (no line breaks), so its rows are written back to that text here.
    """
    import csv
    import io
    if not isinstance(points, list) or not points or any(not isinstance(row, dict) for row in points):
        raise ValueError("xyz needs a list of rows")
    names = list(dict.fromkeys(str(key) for row in points for key in row))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=names)
    writer.writeheader()
    writer.writerows({str(key): value for key, value in row.items()} for row in points)
    return xyz_figure(out.getvalue(), tuple(columns), label=label)


def contact_distance_figure(geometry):
    """📏 SSIS の distance_histogram（全接触の距離分布）を棒に。名前は各ビンの下端、目盛りは約 0.5 Å ごと。

    structure-geometry/1（geometry）でも structure-graph/1（その 1 モデル）でもよい。どちらも distance_bin を渡したもの。
    """
    ssis = geometry.get("schema") in ("structure-geometry/1", "structure-graph/1")
    histogram = geometry.get("distance_histogram") if ssis else None
    if not isinstance(histogram, dict):
        raise ValueError("expected SSIS structure-geometry/1 or structure-graph/1 with distance_histogram (distance_bin)")
    width, counts = histogram.get("bin_angstrom"), histogram.get("counts")
    if (type(width) not in (int, float) or not math.isfinite(width) or width <= 0 or not isinstance(counts, list) or not counts
            or any(type(c) is not int or c < 0 for c in counts) or sum(counts) != geometry.get("contact_count")):
        raise ValueError("distance_histogram must count every contact in positive-width bins")
    bins = [f"{round(i * width, 6):g}" for i in range(len(counts))]
    figure = bar_figure(bins, counts, title="📏 原子間の距離（接触候補）", x_title=f"Å（{width:g} Å ごとの下端）", y_title="件数")
    trace = figure["data"][0]
    del trace["text"], trace["textposition"]                       # 棒に数字は載せない（ホバーで出す）
    trace["hovertemplate"] = "%{x} Å〜 · %{y} 件<extra></extra>"
    figure["layout"]["xaxis"]["tickvals"] = bins[::max(1, round(0.5 / width))]
    if max(counts) <= 6:
        figure["layout"]["yaxis"]["dtick"] = 1                      # 少ない件数で 0.5 の目盛りを出さない
    return figure


def contact_report_svgs(geometry, labels, *, bar_color="#2f81f7", width=480):
    """Render existing contact counts as distance and type charts for a light or a dark page (``figure_themed_svg``).

    labels are ordered (report key, display label, optional color) triples.
    Categories may overlap: no scientific count or contact is inferred here.
    """
    _figure_color(bar_color)
    def svg(spec, height):
        layout = spec["layout"]
        layout.update(width=width, height=height)
        for trace in spec["data"]:
            trace.setdefault("marker", {"color": bar_color})
        return figure_themed_svg(spec)

    figures = [svg(contact_distance_figure(geometry), 320)]
    counts = geometry["contact_types"]
    kinds = [(name, counts[key], _figure_color(color) if color else bar_color)
             for key, name, color in labels if counts.get(key)]
    if kinds:
        bars = bar_figure([name for name, _, _ in kinds], [count for _, count, _ in kinds],
                          title="🏷️ 候補の種類", x_title="件数", orientation="h")
        bars["data"][0]["marker"] = {"color": [color for _, _, color in kinds]}
        figures.append(svg(bars, 96 + 40 * len(kinds)))
    return figures


def structure_figure(graph, *, group_by="element", backbone_paths=None):
    """Display measured XYZ and supplied contact/guide paths; never infer bonds."""
    if graph.get("schema") != "structure-graph/1" or graph.get("unit") != "angstrom":
        raise ValueError("expected structure-graph/1 in angstrom")
    if group_by not in ("element", "chain"):
        raise ValueError("group_by must be element or chain")
    atom_nodes = [n for n in graph["nodes"] if n["type"] == "Atom"]
    atoms = {n["id"]: n for n in atom_nodes}
    if len(atoms) != len(atom_nodes):
        raise ValueError("duplicate atom ID")
    if not atoms or any(not math.isfinite(a[k]) for a in atoms.values() for k in "xyz"):
        raise ValueError("expected finite atom coordinates")
    traces = []
    contacts = [e for e in graph["edges"] if e["relation"] == "nearAtom"]
    if contacts:
        lines = {axis: [] for axis in "xyz"}
        hover = []
        for edge in contacts:
            hover.extend([escape(", ".join(edge["labels"])) + f" · {edge['distance_angstrom']:.3f} Å"] * 2 + [""])
            a, b = atoms[edge["source"]], atoms[edge["target"]]
            for axis in lines:
                lines[axis].extend((a[axis], b[axis], None))
        traces.append(dict(type="scatter3d", mode="lines", name="接触候補", **lines,
                           line=dict(color="#7794a0", width=3), text=hover, hovertemplate="%{text}<extra></extra>"))
    colors = {"C": "#626d7c", "N": "#3c66ae", "O": "#c84d52", "P": "#a0539f", "S": "#b98b16"}
    palette = ("#365eaa", "#8a4eaa", "#438366", "#ca7840", "#d03483",
               "#0998b2", "#81732a", "#825744", "#667a8e", "#a6444c")
    chain_colors = {chain: palette[i % len(palette)] for i, chain in
                    enumerate(sorted({a["chain"] for a in atom_nodes}))}

    def label(atom):
        return escape(" ".join(str(atom[k]) for k in
                               ("chain", "residue", "residue_id", "name", "altloc")).strip())

    if backbone_paths is not None:
        if not isinstance(backbone_paths, (list, tuple)):
            raise ValueError("backbone_paths must be an ordered path list")
        groups = {}
        used = set()
        for path in backbone_paths:
            if (not isinstance(path, dict) or set(path) != {"chain", "kind", "atom_ids"}
                    or not isinstance(path["chain"], str)
                    or path["kind"] not in ("protein", "dna", "rna")
                    or not isinstance(path["atom_ids"], (list, tuple)) or not path["atom_ids"]):
                raise ValueError("invalid backbone path")
            chain, kind = path["chain"], path["kind"]
            ids = path["atom_ids"]
            if any(not isinstance(i, str) or i not in atoms for i in ids):
                raise ValueError("unknown backbone atom ID")
            marker = "CA" if kind == "protein" else "C4'"
            for i in ids:
                if i in used or atoms[i]["chain"] != chain or atoms[i]["name"] != marker:
                    raise ValueError("invalid or repeated backbone atom")
                used.add(i)
            groups.setdefault((chain, kind), []).append(ids)
        for (chain, kind), paths in groups.items():
            coords = {axis: [] for axis in "xyz"}
            hover, identities = [], []
            for ids in paths:
                for i in ids:
                    for axis in "xyz":
                        coords[axis].append(atoms[i][axis])
                    hover.append(label(atoms[i]))
                    identities.append(i)
                for axis in "xyz":
                    coords[axis].append(None)
                hover.append("")
                identities.append(None)
            traces.append(dict(type="scatter3d", mode="lines+markers",
                               name=escape(f"{chain or '_'} · {kind} guide"),
                               legendgroup=escape(chain), text=hover, customdata=identities,
                               meta={"chain": chain, "kind": kind, "atom_paths": [list(p) for p in paths]},
                               hovertemplate="%{text}<br>(%{x}, %{y}, %{z}) Å<extra></extra>",
                               line=dict(color=chain_colors[chain], width=6),
                               marker=dict(color=chain_colors[chain], size=2), **coords))
    for key in sorted({a[group_by] for a in atom_nodes}):
        group = [a for a in atom_nodes if a[group_by] == key]
        trace = dict(type="scatter3d", mode="markers",
                     name=escape(key if group_by == "element" else f"{key or '_'} · atoms"),
                     text=[label(a) for a in group], ids=[a["id"] for a in group],
                     marker=dict(size=4, color=(colors.get(key, "#408878") if group_by == "element"
                                                else chain_colors[key])),
                     hovertemplate="%{text}<br>(%{x}, %{y}, %{z}) Å<extra></extra>",
                     **{axis: [a[axis] for a in group] for axis in "xyz"})
        if group_by == "chain":
            trace.update(legendgroup=escape(key), meta={"chain": key})
        traces.append(trace)
    scene = {axis + "axis": {"title": {"text": axis.upper() + " (Å)"}} for axis in "xyz"}
    title = f"モデル {escape(str(graph['model']))} · {len(atoms)} 原子 · 接触候補 {len(contacts)}/{graph['contact_count']}"
    layout = {"title": {"text": title}, "scene": {**scene, "aspectmode": "data"}, "height": 570}
    if group_by == "chain":
        layout["legend"] = {"groupclick": "toggleitem"}
    return {"data": traces, "layout": _clear(layout)}


def graph_spine_positions(nodes, edges, spine, *, dims=2):
    """Place explicit axis nodes and their branches; never infer semantic ownership.

    A multi-source breadth-first walk on undirected adjacency assigns nearby
    nodes to a spine anchor for geometry only. Equal distances use the supplied
    spine order; neighbors are sorted for repeatable positions. Original edge
    directions, cross-links, cycles and disconnected nodes remain intact in
    graph_figure. An ordered spine is not an assertion that its nodes are linked.
    """
    nodes = [str(n) for n in nodes]
    spine = [str(n) for n in spine]
    if not nodes or len(set(nodes)) != len(nodes) or dims not in (2, 3):
        raise ValueError("unique nodes and dims 2 or 3 required")
    adjacent = {n: set() for n in nodes}
    if not spine or len(set(spine)) != len(spine) or not set(spine) <= adjacent.keys():
        raise ValueError("spine must contain distinct existing nodes in axis order")
    for a, b in edges:
        a, b = str(a), str(b)
        if a not in adjacent or b not in adjacent:
            raise ValueError("edge to an unknown node")
        adjacent[a].add(b)
        adjacent[b].add(a)
    # All anchors start at distance zero; an anchor is never reassigned.
    placed = {n: (n, 0, None) for n in spine}
    queue = deque(spine)
    while queue:
        node = queue.popleft()
        anchor, depth, branch = placed[node]
        for neighbor in sorted(adjacent[node]):
            if neighbor not in placed:
                placed[neighbor] = (anchor, depth + 1, neighbor if depth == 0 else branch)
                queue.append(neighbor)
    groups = {n: [] for n in spine}
    for node, (anchor, depth, branch) in placed.items():
        if depth:
            groups[anchor].append((branch, depth, node))
    points = {}
    cursor = 0.
    golden = math.pi * (3 - math.sqrt(5))
    for anchor, group in groups.items():
        group.sort()
        branches = {b: i for i, b in enumerate(sorted({b for b, _, _ in group}))}
        mid = cursor - len(group) / 2
        points[anchor] = (0., mid) if dims == 2 else (0., mid, 0.)
        for i, (branch, depth, node) in enumerate(group):
            y = cursor - i - .5
            j = branches[branch]
            if dims == 2:
                points[node] = ((1 if j % 2 == 0 else -1) * float(depth), y)
            else:
                angle = j * golden
                points[node] = (depth * math.cos(angle), y, depth * math.sin(angle))
        cursor -= len(group) + 2
    # A disconnected component has no axis association. Reserve separate rows;
    # never invent a dependency on an anchor to make the picture look connected.
    for i, node in enumerate(sorted(adjacent.keys() - placed.keys())):
        points[node] = (2., cursor - i) if dims == 2 else (2., cursor - i, 0.)
    return {n: points[n] for n in nodes}


def graph_lane_positions(lanes, *, x_coordinates=None):
    """Place ordered groups in separate columns, without inferring any edges.

    Each lane is an ordered sequence of unique node IDs (empty lanes retain
    their x coordinate). Default columns are numbered from zero; explicit
    finite distinct x coordinates support centered or unequal spacing. Each
    lane is independently centered in the unit y interval, top to bottom.
    Returned positions are ordinary graph_figure input, not source geometry.
    """
    if not isinstance(lanes, (list, tuple)) or not lanes:
        raise ValueError("one or more ordered lanes required")
    if x_coordinates is None:
        x_coordinates = range(len(lanes))
    xs = list(x_coordinates)
    if (len(xs) != len(lanes) or any(type(x) not in (int, float) for x in xs)):
        raise ValueError("one finite x coordinate per lane")
    try:
        xs = [float(x) for x in xs]
    except OverflowError as exc:
        raise ValueError("lane coordinate must be finite") from exc
    if not all(math.isfinite(x) for x in xs) or len(set(xs)) != len(xs):
        raise ValueError("lane coordinates must be finite and distinct")
    positions = {}
    for x, lane in zip(xs, lanes):
        if not isinstance(lane, (list, tuple)):
            raise ValueError("each lane must be an ordered sequence")
        for i, node in enumerate(lane):
            if not isinstance(node, str) or not node or node in positions:
                raise ValueError("lane node IDs must be nonempty and globally unique")
            positions[node] = (x, 1. - (i + .5) / len(lane))
    if not positions:
        raise ValueError("at least one lane node required")
    return positions


def _brain_surface_point(index, total, *, dims):
    """Map a Fibonacci index onto a static two-lobe brain hull (display only)."""
    golden = math.pi * (3 - math.sqrt(5))
    z = 1 - (2 * index + 1) / total
    radius = math.sqrt(max(0., 1 - z * z))
    theta = golden * index
    x0, y0 = radius * math.cos(theta), radius * math.sin(theta)
    lobe = 1. if x0 >= 0 else -1.
    # Medial cleft + lateral bulge, slight A-P stretch, mild inferior taper.
    x = lobe * (.28 + .55 * abs(x0))
    y = 1.15 * y0
    height = .9 * z - .05 * y0 * y0
    if dims == 2:
        return (x, y)
    return (x, y, height)


def graph_brain_positions(nodes, *, dims=3):
    """Place nodes on a static brain-shaped hull without inventing edges.

    Geometry only: a deterministic two-lobe silhouette (2D) or volume (3D).
    Input order is preserved. Not a neuroanatomy atlas, voxel model, or
    animation. Returned positions are ordinary graph_figure input; ontology
    membership and relation strength stay with the caller (e.g. ONTO).
    """
    nodes = [str(n) for n in nodes]
    if not nodes or len(set(nodes)) != len(nodes) or dims not in (2, 3):
        raise ValueError("unique nodes and dims 2 or 3 required")
    total = len(nodes)
    return {node: _brain_surface_point(i, total, dims=dims)
            for i, node in enumerate(nodes)}


def graph_brain_shell(*, count=128, dims=3):
    """Return decorative hull points for a static neuron-style brain cloud.

    Points are display-only coordinates. They are not graph nodes and never
    become edges. count is a portable positive integer up to 2048.
    """
    if dims not in (2, 3) or type(count) is not int or not 1 <= count <= 2048:
        raise ValueError("shell needs dims 2 or 3 and count 1..2048")
    return [_brain_surface_point(i, count, dims=dims) for i in range(count)]


def _graph_inputs(nodes, edges, node_labels, dims):
    nodes = [str(n) for n in nodes]
    index = {n: i for i, n in enumerate(nodes)}
    if not nodes or len(index) != len(nodes) or dims not in (2, 3):
        raise ValueError("unique nodes and dims 2 or 3 required")
    if node_labels is not None:
        if (not isinstance(node_labels, dict) or set(node_labels) != set(nodes)
                or any(not isinstance(v, str) or not v.strip() for v in node_labels.values())):
            raise ValueError("node_labels needs one nonempty string per node ID")
    edges = [(str(a), str(b)) for a, b in edges]
    if any(a not in index or b not in index for a, b in edges):
        raise ValueError("edge to an unknown node")
    return nodes, edges, index


def archify_tree(nodes, edges, *, title, node_labels=None):
    """Project explicit parent→child edges into Archify IR. Never infer a spanning tree."""
    nodes, edges, index = _graph_inputs(nodes, edges, node_labels, 2)
    if not isinstance(title, str) or not title.strip():
        raise ValueError("tree title required")
    parents = {child: parent for parent, child in edges}
    roots = index.keys() - parents.keys()
    if len(roots) != 1 or len(parents) != len(edges):
        raise ValueError("one root and one parent per child required")
    children = {node: [] for node in nodes}
    for parent, child in edges:
        children[parent].append(child)
    pending = list(roots)
    for node in pending:
        pending.extend(children[node])
    if len(pending) != len(nodes):
        raise ValueError("disconnected cycle")
    if any(not node.strip() for node in nodes):
        raise ValueError("empty node ID")
    ids = {node: node for node in nodes if re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", node)}
    for node in nodes:
        if node not in ids:
            candidate = f"n{index[node]}"
            while candidate in index:
                candidate += "_"
            ids[node] = candidate
    rows = [{"id": ids[node], "label": node_labels[node] if node_labels else node,
             **({"parent": ids[parents[node]]} if node in parents else {})} for node in nodes]
    return {"schema_version": 1, "diagram_type": "tree", "meta": {"title": title}, "nodes": rows}


def _graph_style_arrays(styles, node_styles, edge_styles, node_count, edge_count):
    """Expand named display styles into the existing graph input arrays, without changing topology."""
    if (not isinstance(styles, dict) or not 1 <= len(styles) <= 64
            or node_styles is None and edge_styles is None):
        raise ValueError("graph styles needs 1..64 definitions and node_styles or edge_styles")
    for name, style in styles.items():
        if (not isinstance(name, str) or not re.fullmatch(r"[\w-]{1,64}", name)
                or not isinstance(style, dict) or "color" not in style
                or set(style) - {"color", "dash", "width"}):
            raise ValueError("graph style needs a name and color, with optional dash and width")
    used = set()

    def resolve(refs, count, field):
        if refs is None:
            return None
        if (not isinstance(refs, (list, tuple)) or len(refs) != count
                or any(not isinstance(ref, str) or ref not in styles for ref in refs)):
            raise ValueError(f"{field} needs one defined style name per input item")
        used.update(refs)
        return [styles[ref] for ref in refs]

    node_defs = resolve(node_styles, node_count, "node_styles")
    edge_defs = resolve(edge_styles, edge_count, "edge_styles")
    if used != set(styles):
        raise ValueError("unused graph style definition")
    if node_defs is not None and any(set(style) != {"color"} for style in node_defs):
        raise ValueError("node styles only support color")
    node_colors = None if node_defs is None else [style["color"] for style in node_defs]
    edge_colors = None if edge_defs is None else [style["color"] for style in edge_defs]
    dashes = ([style.get("dash", "solid") for style in edge_defs]
              if edge_defs and any("dash" in style for style in edge_defs) else None)
    widths = None
    if edge_defs and any("width" in style for style in edge_defs):
        if not all("width" in style for style in edge_defs):
            raise ValueError("edge style widths must be specified for every styled edge")
        widths = [style["width"] for style in edge_defs]
    return node_colors, edge_colors, dashes, widths


def graph_figure(nodes, edges, values=None, *, dims=2, title="", positions=None, directed=False,
                 spine=None, labels="all", node_labels=None, edge_labels=None,
                 node_colors=None, edge_colors=None, margin=None,
                 edge_dashes=None, annotations=None, center=None, steps=None,
                 layout=None, shell=None, edge_widths=None, node_size=None,
                 legend=None, legend_orientation=None, edge_opacity=None, edge_outline=None, text_halo=None,
                 width=None, height=None, font_size=None, styles=None, node_styles=None, edge_styles=None, spacing="normal"):
    """🕸️ 節点と辺の図（2D は scatter、3D は scatter3d）。分野を問わない: FFSS の槽と管、ONTO の概念と関係など。

    nodes は名前の列、edges は (名前, 名前) の列（directed=True は矢印）、values は節点ごとの量（色・ホバー）。
    positions（{名前: (x, y[, z])}）を省くと、2D は円周、3D は球面（フィボナッチ）に同じ順で並べる。
    layout="brain" は円周/球面の代わりに静止した左右半球シルエットへ置く（概念マップ用）。
    spine は明示した枢軸の順序。labels="spine" は軸以外の常時ラベルを省略するが、ホバーには全節点名を残す。
    center は2D円周配置で原点に置く既存節点ID。残りは入力順で円周上に置き、
    labels="center" で中心だけを表示する。positions/spine/layout と併用不可。辺は推論しない。
    shell はニューロン風の点群殻（整数なら自動生成、座標列なら明示）。節点IDにも辺にもならない。
    node_labels は ID から表示名への対応、edge_labels は入力辺と同順の関係名。表示だけを変え、関係・方向は推論しない。
    Optional node_colors and edge_colors are explicit #RRGGBB lists in input order;
    colored edge traces retain original indices and the existing sampled routes.
    styles defines reusable named {color} (nodes) or {color, optional dash and width} (edges);
    node_styles / edge_styles reference them in input order. Named styles expand to the same explicit arrays.
    Omitted edge dash means solid when some styles specify a dash; explicit width is required on every edge
    when any edge style specifies width. A named style must not conflict with an explicit array.
    edge_dashes is an optional solid/dash/dot/dashdot/longdash list in edge order.
    edge_widths is an optional line width (px, 0.5..16) per edge in edge order, e.g. a probability
    the caller has already scaled; arrowheads keep their edge's width. Nothing is inferred from it.
    node_size is the marker size in px (2..32, default 16) for every node, e.g. smaller atoms in a dense 3D structure.
    edge_opacity (0..1) fades every edge line with its arrowhead and loop, so edge_labels and node labels drawn above
    stay readable. It is each line trace's own ``opacity`` (composited once, so a line, its head and crossings within
    the trace do not darken); nodes and labels stay opaque. A line under 2 px keeps at least .8 so it does not vanish.
    Omitted with edge_labels (the labels are what fading is for): 0.45, and an edge without edge_widths is 3 px, so the
    lines are thick and light (2D: edge_outline "auto", below); else 1 and 2 px (structure diagrams unchanged).
    🖍️ edge_outline (#RRGGBB) frames every edge line, arrowhead and loop: one opaque underlay trace (2 px each side,
    solid even under dashes) is drawn just before its line trace, and that line is then drawn opaque in its colour
    already lightened by the fade (mixed toward white), so the outline never shows through it, no head/line joint has a
    seam, and Plotly and static_svg agree without grouping. "auto" draws each ribbon (a solid line ≥ 4 px) in 2D as
    one closed shape (fill "toself"): the centreline ± half its width + ½ px, its arrowhead a flare in the same ring,
    its border the hue 20 % darker (1 px) and its inside a real alpha of the hue (edge_opacity, default .25), so any
    page (white, grey, black, a picture) shows through. One ring per edge and every ring turning the same way, so a
    head on its line, a loop's own overlap or two ribbons of a colour are filled once (no darker joints), and no
    outline lies under a fill to muddy it. Widths are px on the static renderer's declared native canvas (default
    700×500, as the label nudge measures them); a CSS enlargement scales ribbons and heads together. A narrower line is its own contour
    (framed, it would read as two hairlines): no ring, its hue under its trace opacity (as unframed); a dashed line
    keeps its hue (the gaps pale it). 3D keeps the opaque underlay and the hue mixed toward white. The default for 2D
    edge_labels when neither edge_opacity nor edge_outline is given; an ink lighter than mid grey (a dark page) turns
    the outline 20 % toward white and keeps the alpha (an unframed line ≥ .8). Explicit node/edge colours keep their
    hue; the legend shows the hue itself.
    🔤 2D edge_labels also make the text legible: each node name and edge label records what its box covers (meta.under)
    and each kind escalates as a whole until WCAG AA 4.5:1 holds against the page and all of that: #1a1a1a (no ink
    given), then the weakest halo (text outline: weak, medium, strong) in white or black, whichever is farther from
    the text colour (textfont.shadow) — see _legible; an ink re-judges it on its own page. A kind that passes gets no
    halo. text_halo ("none" | "weak" | "medium" | "strong"; default "auto") fixes the halo of both kinds instead, as
    given, even where the text passes (needs 2D edge_labels).
    Omitted otherwise: no outline.
    🏷️ legend says what a colour means: [{color, label}] in display order, each color one of node_colors/edge_colors.
    Each entry is a legend-only trace ([None] coordinates, as grid_figure's set swatches) in Plotly's own legend: a dot
    for a node colour, a line for an edge colour, both when shared. legend_orientation "h"/"v" (needs legend) as in
    spatial_figure. Omitted: no legend, the figure unchanged.
    2D graphs have a transparent background (no plot area, grid or zero line), so the page shows through.
    annotations are optional 2D display-only {x, y, text} labels in normalized
    plot-area coordinates (0..1); they never introduce nodes or edges.
    Parallel/reciprocal edges occupy distinct sampled curves; self-edges use closed loops.
    Node IDs, input edge order and coordinates are retained; only drawing geometry changes.
    margin is an optional Plotly layout margin (l/r/t/b in nonnegative integer px).
    Omitted sides use renderer defaults; multiples of eight are recommended, not required.
    spacing selects narrow/normal/wide before placing nodes/labels, unless a numeric margin is supplied.
    For a declared 2D native rendering size, pass width/height (px, positive integers) and/or font_size
    (px, 1..128) here, before placing edge labels and ribbons. Omitted dimensions use 700×500 and
    12 px; the same dimensions and font are emitted in the layout. Rebuild for another native size;
    CSS scaling or changing the layout after construction cannot re-run label placement. The declared
    static view uses one fixed equal-unit range for its geometry, not a changed autorange after nudging.
    Plotly uses the same range and text points but its font metrics/legend positioning can differ.
    📨 steps は2Dの「手順ごとに点が辺を進む」並び（パケット、受け渡し、信号など分野を問わない）:
    {from, to, text[, color]} の列。to は節点IDか、その列（同時に複数へ＝ブロードキャスト）。
    各 from→to は入力の辺（逆向きも可）でなければならず、点はその辺と同じ曲線を通る。辺は推論しない。
    図そのものは変えず、layout.meta.steps に道筋（データ座標）と文を持つ。HTML は横スクロールで進む。"""
    if margin is not None and (
            not isinstance(margin, dict) or set(margin) - {"l", "r", "t", "b"}
            or any(type(v) is not int or not 0 <= v <= 2**53 - 1 for v in margin.values())):
        raise ValueError("margin needs l/r/t/b as nonnegative portable integer pixels")
    declared_render = any(v is not None for v in (width, height, font_size))
    if declared_render and (dims != 2
            or any(v is not None and (type(v) is not int or not 1 <= v <= 2**53 - 1) for v in (width, height))
            or font_size is not None and (type(font_size) is not int or not 1 <= font_size <= 128)):
        raise ValueError("2D graph width/height must be positive integer pixels and font_size 1..128 px")
    nodes, edges, index = _graph_inputs(nodes, edges, node_labels, dims)
    selected = static_svg().spacing_margin(spacing) if spacing != "normal" else None
    if selected is not None and margin is None:
        # Resolve topology margins before native collision geometry, leaving
        # numeric caller margins and deliberate 3D dimensions untouched.
        if dims == 2:
            size = font_size or 12
            names = (list(node_labels.values()) if isinstance(node_labels, dict) else nodes)
            if edge_labels is not None and isinstance(edge_labels, (list, tuple)):
                names = [*names, *edge_labels]
            longest = max((static_svg()._text_width(str(label), size) for label in names), default=0)
            selected["l"] = max(selected["l"], ceil(longest / 2 + 12))
            selected["r"] = max(selected["r"], ceil(longest / 2 + 12))
            selected["t"] = max(selected["t"], ceil(size * 1.4 + 16))
            selected["b"] = max(selected["b"], ceil(size + 12))
            width, height = (700 if width is None else width), (500 if height is None else height)
            declared_render = True
        margin = selected
    render_width, render_height = width or 700, height or 500
    size = font_size or 12
    if styles is not None or node_styles is not None or edge_styles is not None:
        named_nodes, named_edges, named_dashes, named_widths = _graph_style_arrays(
            styles, node_styles, edge_styles, len(nodes), len(edges))
        if any(named is not None and explicit is not None for named, explicit in (
                (named_nodes, node_colors), (named_edges, edge_colors),
                (named_dashes, edge_dashes), (named_widths, edge_widths))):
            raise ValueError("graph styles conflict with explicit color, dash or width arrays")
        node_colors = named_nodes if named_nodes is not None else node_colors
        edge_colors = named_edges if named_edges is not None else edge_colors
        edge_dashes = named_dashes if named_dashes is not None else edge_dashes
        edge_widths = named_widths if named_widths is not None else edge_widths
    if edge_labels is not None:
        if (not isinstance(edge_labels, (list, tuple)) or len(edge_labels) != len(edges)
                or any(not isinstance(v, str) or not v.strip() for v in edge_labels)):
            raise ValueError("edge_labels needs one nonempty string per edge")
    def colors_for(colors, count, name):
        if colors is None:
            return None
        if not isinstance(colors, (list, tuple)) or len(colors) != count:
            raise ValueError(f"{name} needs one color per input item")
        return [_figure_color(color) for color in colors]
    node_colors = colors_for(node_colors, len(nodes), "node_colors")
    edge_colors = colors_for(edge_colors, len(edges), "edge_colors")
    if edge_colors is not None and len(set(edge_colors)) > 16:
        raise ValueError("at most 16 distinct edge colors")
    if edge_dashes is not None and (
            not isinstance(edge_dashes, (list, tuple)) or len(edge_dashes) != len(edges)
            or any(not isinstance(dash, str) or dash not in
                   LINE_DASHES for dash in edge_dashes)):
        raise ValueError("edge_dashes needs one supported line style per input edge")
    if edge_widths is not None and (
            not isinstance(edge_widths, (list, tuple)) or len(edge_widths) != len(edges)
            or any(type(w) not in (int, float) or not .5 <= w <= 16 for w in edge_widths)):
        raise ValueError("edge_widths needs one width (0.5..16 px) per input edge")
    if node_size is not None and (type(node_size) not in (int, float) or not 2 <= node_size <= 32):
        raise ValueError("node_size must be 2..32 px")
    if edge_opacity is not None and (type(edge_opacity) not in (int, float) or not 0 <= edge_opacity <= 1):
        raise ValueError("edge_opacity must be 0..1")
    if text_halo not in (None, "auto", "none", "weak", "medium", "strong") or text_halo not in (None, "auto") and (
            edge_labels is None or dims != 2):
        raise ValueError("text_halo must be auto, none, weak, medium or strong (other than auto: with 2D edge_labels)")
    if edge_outline is None and edge_labels is not None and edge_opacity is None and dims == 2:
        edge_outline = "auto"   # 🖍️ labels to read: pale lines, their shape kept by a thin outline in their own hue
    elif edge_outline not in (None, "auto"):
        edge_outline = _figure_color(edge_outline)
    if legend is not None:
        used = set(node_colors or ()) | set(edge_colors or ())
        if (not isinstance(legend, (list, tuple)) or not 1 <= len(legend) <= 16
                or any(not isinstance(e, dict) or set(e) != {"color", "label"} or not isinstance(e["label"], str)
                       or not e["label"].strip() or _figure_color(e["color"]) not in used for e in legend)
                or len({e["color"].lower() for e in legend}) != len(legend)):
            raise ValueError("legend needs 1..16 {color, label} entries, each a distinct node or edge color")
    if legend_orientation not in (None, "h", "v") or legend_orientation is not None and legend is None:
        raise ValueError("legend_orientation must be h or v, with a legend")
    if annotations is not None and dims != 2:
        raise ValueError("annotations require a 2D graph and at most 64 labels")
    notes = _paper_annotations(annotations) or []
    values = [1.0] * len(nodes) if values is None else [float(v) for v in values]
    if len(values) != len(nodes) or not all(math.isfinite(v) for v in values):
        raise ValueError("one finite value per node")
    if layout is not None and layout != "brain":
        raise ValueError('layout must be omitted or "brain"')
    if center is not None and (
            not isinstance(center, str) or center not in index or dims != 2
            or positions is not None or spine is not None or layout is not None):
        raise ValueError("center requires an existing 2D node ID and no positions, spine or layout")
    if (labels not in ("all", "spine", "center", "none")
            or labels == "spine" and spine is None
            or labels == "center" and center is None):
        raise ValueError("labels must be all, none, spine (with a spine) or center (with a center)")
    if spine is not None:
        if positions is not None or layout is not None:
            raise ValueError("positions, spine and layout are mutually exclusive")
        spine = [str(n) for n in spine]
        positions = graph_spine_positions(nodes, edges, spine, dims=dims)
    elif layout == "brain":
        if positions is not None:
            raise ValueError("positions, spine and layout are mutually exclusive")
        positions = graph_brain_positions(nodes, dims=dims)
    shell_points = None
    if shell is not None:
        if type(shell) is int:
            shell_points = graph_brain_shell(count=shell, dims=dims)
        elif isinstance(shell, (list, tuple)) and shell:
            shell_points = []
            for point in shell:
                if (not isinstance(point, (list, tuple)) or len(point) != dims
                        or any(type(c) not in (int, float) for c in point)):
                    raise ValueError(f"shell needs {dims} finite coordinates per point")
                try:
                    coords = tuple(float(c) for c in point)
                except OverflowError as exc:
                    raise ValueError("shell coordinate must be finite") from exc
                if not all(math.isfinite(c) for c in coords):
                    raise ValueError("shell coordinate must be finite")
                shell_points.append(coords)
        else:
            raise ValueError("shell needs count 1..2048 or a nonempty coordinate list")
    if positions is None:
        n, golden = len(nodes), math.pi * (3 - math.sqrt(5))
        if dims == 2:
            ring = [node for node in nodes if node != center]
            radial = {node: (math.cos(math.tau * i / len(ring)),
                             math.sin(math.tau * i / len(ring)))
                      for i, node in enumerate(ring)}
            if center is not None:
                radial[center] = (0., 0.)
            points = [radial[node] for node in nodes]
        else:
            points = [(math.sqrt(1 - z * z) * math.cos(golden * i), math.sqrt(1 - z * z) * math.sin(golden * i), z)
                      for i, z in ((i, 1 - (2 * i + 1) / n) for i in range(n))]
    else:
        points = [tuple(float(c) for c in positions[n]) for n in nodes]
        if any(len(p) != dims or not all(math.isfinite(c) for c in p) for p in points):
            raise ValueError(f"{dims} finite coordinates per node")
    axes = "xyz"[:dims]
    styled = edge_colors is not None or edge_dashes is not None or edge_widths is not None
    line_groups = ({(None, None, None): {axis: [] for axis in axes}} if not styled or not edges else {})
    line_indices = {style: [] for style in line_groups}
    relation_points, relation_hover, slots, bands = [], [], [], []
    routes = []
    counts = Counter(edges)
    seen, coincident = Counter(), Counter()
    # A local normal follows the ordered edge. Opposite directions therefore
    # occupy opposite sides without changing node positions or edge order.
    def normal(delta):
        major = max(range(dims), key=lambda k: abs(delta[k]))
        other = (major + 1) % dims
        side = [0.] * dims
        side[major], side[other] = -delta[other], delta[major]
        return side

    def append_path(path, lines):
        for k, axis in enumerate(axes):
            lines[axis].extend(p[k] for p in path)
            lines[axis].append(None)

    span = max(max(p[k] for p in points) - min(p[k] for p in points)
               for k in range(dims)) or 1.
    for i, (a, b) in enumerate(edges):
        style = (None if edge_colors is None else edge_colors[i],
                 None if edge_dashes is None else edge_dashes[i],
                 None if edge_widths is None else edge_widths[i])
        if style not in line_groups:
            line_groups[style] = {axis: [] for axis in axes}
            line_indices[style] = []
        lines = line_groups[style]
        line_indices[style].append(i)
        key = (a, b)
        seen[key] += 1
        start, end = points[index[a]], points[index[b]]
        delta = [y - x for x, y in zip(start, end)]
        if start == end:
            # Closed sampled circles, including distinct IDs with coincident
            # explicit positions. Nested radii distinguish each occurrence.
            coincident[start] += 1
            radius = .14 * span * (1 + .6 * (coincident[start] - 1))
            direction = -1 if a > b else 1
            def point(t):
                angle = direction * math.tau * t
                return (start[0] + radius * (1 - math.cos(angle)),
                        start[1] + radius * math.sin(angle), *start[2:])
            path = [start] + [point(j / 24) for j in range(1, 24)] + [end]
            tangent = tuple(x - y for x, y in zip(point(.76), point(.74)))
            arrow_scale = 2 * radius
            # Keep loop labels away from the node-label baseline. Nested loops
            # retain their separate coordinates and paths; only text moves.
            at = .25
        else:
            reverse = counts[b, a]
            lane = seen[key] if reverse else seen[key] - (counts[key] + 1) / 2
            side = normal(delta)
            def point(t):
                return tuple(x + t * d + .22 * lane * 4 * t * (1 - t) * n
                             for x, d, n in zip(start, delta, side))
            path = ([start, end] if not lane else
                    [start] + [point(j / 16) for j in range(1, 16)] + [end])
            tangent = tuple(d + .88 * lane * (1 - 2 * .78) * n
                            for d, n in zip(delta, side))
            arrow_scale = math.hypot(*delta)
            at = .5 if lane else .25 + .2 * seen[key] / (counts[key] + 1)
        label = point(at)
        append_path(path, lines)
        routes.append(path)
        if edge_outline == "auto" and dims == 2:
            # 🎀 the curve finely sampled (its arrow tip one of the samples), for a ribbon drawn as one closed shape
            grid = sorted({j / 64 for j in range(65)} | ({.75 if start == end else .78} if directed else set()))
            bands.append(([point(t) for t in grid], grid.index(.75 if start == end else .78) if directed else None,
                          .12 * arrow_scale))
        if directed:
            # The arrow follows the curve tangent, rather than the chord.
            tip = point(.75 if start == end else .78)
            length = math.hypot(*tangent)
            vector = tuple(v * (arrow_scale / length) for v in tangent)
            side = normal(vector)
            base = tuple(x - .12 * d for x, d in zip(tip, vector))
            append_path([tuple(x + .06 * n for x, n in zip(base, side)), tip,
                         tuple(x - .06 * n for x, n in zip(base, side))], lines)
        if edge_labels is not None:
            relation_points.append(label)
            relation_hover.append(escape(f"{a} → {b}: {edge_labels[i]}"))
            # 🏷️ Other spots on this edge's own curve (with its direction there), for a label that lands on something.
            slots.append([(point(t), tuple(q - p for p, q in zip(point(t - .01), point(t + .01))))
                          for t in (at + d for d in (0, -.05, .05, -.1, .1, -.15, .15, -.2, .2)) if .08 <= t <= .72])
    kind = "scatter" if dims == 2 else "scatter3d"
    node_names = [escape(n if node_labels is None else node_labels[n]) for n in nodes]
    shown = set(nodes if labels == "all" else spine if labels == "spine"
                else (center,) if labels == "center" else ())
    display_labels = [name if node in shown else "" for node, name in zip(nodes, node_names)]
    colors = node_colors
    if colors is None:
        low, high = min(values), max(values)
        colors = [heat_color(v, low, high) for v in values]
    traces = []
    if shell_points is not None:
        # Decorative hull first so concept markers and edges stay on top.
        traces.append(dict(
            type=kind, mode="markers", name="殻", hoverinfo="skip",
            marker=dict(color="#94a3b8", size=3 if dims == 3 else 4, opacity=.45),
            **{axis: [p[k] for p in shell_points] for k, axis in enumerate(axes)}))
    if dims == 2 and (edge_labels is not None or bands or declared_render):
        # 📏 px per data unit: use the declared native size, font, exact static legend reserves and equal units.
        # No new renderer: the static renderer supplies both its legend and range mathematics.
        sv = static_svg()
        base_side = {**static_svg().spacing_margin("normal"), **(margin or {})}
        side = dict(base_side)
        items = [{"name": escape(e["label"])} for e in legend or ()]
        if items and legend_orientation == "h":
            side["b"] += sv._legend_bottom_margin(items, render_width - side["l"] - side["r"], size)
        elif items:
            side["r"] += sv._legend_right_margin(items, size)
        extent = [*(shell_points or ()), *points, *relation_points,
                  *(p for lines in line_groups.values() for p in zip(lines["x"], lines["y"]) if None not in p)]
        pw, ph = render_width - side["l"] - side["r"], render_height - side["t"] - side["b"]
        if declared_render:
            # Keep marker/ribbon stroke extents within the clipping region, including when the
            # normal 5% padding is just a few pixels. Later labels must not change its scale.
            pad = max((node_size or 16) / 2 + 1, max(edge_widths or (3,)) / 2 + 3)
            if pw <= 2 * pad or ph <= 2 * pad:
                raise ValueError("graph dimensions leave no plot area after margins, legend and strokes")
            ax = sv._Axis({}, [p[0] for p in extent], side["l"], side["l"] + pw, zero=False, pad=.05)
            ay = sv._Axis({}, [p[1] for p in extent], side["t"] + ph, side["t"], zero=False, pad=.05)
            k = min((pw - 2 * pad) / abs(ax.range[1] - ax.range[0]),
                    (ph - 2 * pad) / abs(ay.range[1] - ay.range[0]))
            ax.stretch(k)
            ay.stretch(k)
        else:
            spans = [(max(v) - min(v) or 2) * 1.1 for v in zip(*extent)]
            k = min(pw / spans[0], ph / spans[1])
    bodies = []   # 🎀 a ribbon's line as it was before its closed shape: the label nudge reads what it covers from it
    fade = (.45 if edge_labels is not None else 1) if edge_opacity is None else edge_opacity
    for (color, dash, width), lines in line_groups.items():
        indices = line_indices[color, dash, width]
        meta = {"edges": [list(edges[i]) for i in indices]}
        if styled:
            meta["edge_indices"] = indices
        if width is None:
            width = 2 if edge_labels is None else 3
        line = dict(color=color or "#7794a0", width=width)
        if dash is not None:
            line["dash"] = dash
        edge = dict(type=kind, mode="lines", name="辺", hoverinfo="skip", connectgaps=False,
                    meta=meta, line=line, **lines)
        # A line under 2 px hides little of a label but would nearly vanish faded (on a dark page above all): ≥ .8.
        opacity = fade if width >= 2 else max(fade, .8)
        if edge_outline == "auto":
            # 🖍️ A ribbon (solid, ≥ 4 px) in its own hue, alpha .25 (or edge_opacity); a narrower line is its own
            # contour (framed, it would read as two hairlines), as pale as unframed; a dashed line its hue (the gaps
            # pale it). meta.hue/pale/framed let _ink redraw them for a dark page.
            hue = line["color"]
            ribbon = dash in (None, "solid") and width >= 4
            meta.update(hue=hue, pale=(.25 if ribbon and edge_opacity is None else opacity)
                        if dash in (None, "solid") else 1, framed=ribbon)
            if dims == 2 and ribbon:
                # 🎀 2D: each ribbon one closed shape (centreline ± half its width + 1/2 px, the arrowhead in it), its
                # border the 1 px outline (20 % darker) and its inside a real alpha of the hue, so any page shows
                # through; one shape per edge, so neither its head nor a loop's own crossing doubles the alpha
                bodies += [dict(line=dict(width=width + 2), **lines), dict(line=dict(width=width), **lines)]
                ring = [p for i in indices for p in (*_ribbon(bands[i][0], bands[i][1], bands[i][2],
                                                               (width / 2 + .5) / k, bands[i][2] / 2), (None, None))]
                edge.update(fill="toself", fillcolor=_rgba(hue, meta["pale"]), x=[p[0] for p in ring],
                            y=[p[1] for p in ring], line=dict(color=_mix(hue, "#000000", .8), width=1))
            elif dims == 2:
                if meta["pale"] < 1:
                    edge["opacity"] = meta["pale"]   # 🪟 a real alpha (one layer per trace), not a tint toward white
            else:
                if ribbon:
                    traces.append(dict(type=kind, mode="lines", name="辺の縁", hoverinfo="skip", connectgaps=False,
                                       meta={"role": "outline", "hue": hue},
                                       line=dict(color=_mix(hue, "#000000", .8), width=width + 2), **lines))
                line["color"] = _mix(hue, "#ffffff", meta["pale"])
        elif edge_outline is not None:
            # 🖍️ Opaque underlay, then the line opaque and pre-lightened: nothing composites through anything.
            traces.append(dict(type=kind, mode="lines", name="辺の縁", hoverinfo="skip", connectgaps=False,
                               meta={"role": "outline"}, line=dict(color=edge_outline, width=width + 4), **lines))
            line["color"] = _mix(line["color"], "#ffffff", opacity)
        elif opacity < 1:
            edge["opacity"] = opacity
        traces.append(edge)
    marker_trace = dict(type=kind, mode="markers+text", name="節点", ids=nodes,
                        text=display_labels, textposition="top center", customdata=values,
                        hovertemplate="%{text}<br>%{customdata:.6g}<extra></extra>",
                        marker=dict(color=colors, size=16 if node_size is None else node_size, line=dict(color="#3c66ae", width=1)),
                        **{axis: [p[k] for p in points] for k, axis in enumerate(axes)})
    traces.append(marker_trace)
    if labels != "all" or node_labels is not None:
        hover = node_names if node_labels is None else [escape(f"{node_labels[n]} ({n})") for n in nodes]
        marker_trace.update(hovertext=hover, hovertemplate="%{hovertext}<br>%{customdata:.6g}<extra></extra>")
    if edge_labels is not None and dims == 2:
        # 🏷️ Nudge only a label whose text box lands on a node, a node name, a line or arrowhead (its own included) or
        # another label: to the nearest clear spot along its own edge (t ± .05….2) and/or 8…40 px to either side,
        # where its own curve stays within 16 px and every other curve is ≥ 8 px farther; no clear spot, the least
        # covered one; none better, it stays. Boxes use the declared geometry (legacy default 700×500 and 12 px);
        # the moved data point feeds both Plotly and static_svg. Font metrics are still estimates, not DOM bounds.

        halo = 0
        if declared_render:
            halo = (2.25 if text_halo in (None, "auto") else
                    .75 * ("none", "weak", "medium", "strong").index(text_halo))
        half_height = size * .65 + halo if declared_render else 5
        label_rise = sv._scatter_text_rise(0, size)

        def box(point, text, rise=label_rise):
            half = sv._text_width(text, size) / 2 + 1 + halo
            return (point[0] * k - half, -point[1] * k - rise - half_height,
                    point[0] * k + half, -point[1] * k - rise + half_height)

        def crosses(a, b, edge):
            # Liang–Barsky: px of segment a→b inside the box (already grown by the line's half width)
            lo, hi = 0., 1.
            for p, q in ((a[0] - b[0], a[0] - edge[0]), (b[0] - a[0], edge[2] - a[0]),
                         (a[1] - b[1], a[1] - edge[1]), (b[1] - a[1], edge[3] - a[1])):
                if p == 0 and q < 0:
                    return 0
                if p:
                    lo, hi = (max(lo, q / p), hi) if p < 0 else (lo, min(hi, q / p))
            return max(hi - lo, 0) * math.hypot(b[0] - a[0], b[1] - a[1])

        def reach(point, path):
            # px from a box centre to the nearest point of an edge's own curve
            x, y = point
            return min(math.hypot(x - a[0] - u * (b[0] - a[0]), y - a[1] - u * (b[1] - a[1]))
                       for a, b in zip(path, path[1:])
                       for u in [min(max(((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1]))
                                         / ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 or 1), 0), 1)])

        segments = [(t["line"]["width"] / 2, (x0 * k, -y0 * k), (x1 * k, -y1 * k))
                    for t in bodies + [t for t in traces if "lines" in t["mode"] and "fill" not in t]
                    for x0, y0, x1, y1 in zip(t["x"], t["y"], t["x"][1:], t["y"][1:]) if None not in (x0, y0, x1, y1)]
        curves = [[(p[0] * k, -p[1] * k) for p in route] for route in routes]
        dots = [(p[0] * k, -p[1] * k) for p in points]
        radius = (16 if node_size is None else node_size) / 2 + 1
        # Legacy callers had only an approximate model, so keep its extra vertical margin.
        rise = sv._scatter_text_rise(16 if node_size is None else node_size, size)
        taken = [(x0, y0 - (0 if declared_render else 8), x1, y1 + (0 if declared_render else 8))
                 for p, name in zip(points, display_labels) if name for x0, y0, x1, y1 in [box(p, name, rise)]]
        if declared_render:
            # Model coordinates are relative to data zero. Reserve the actual legend area and the SVG boundary;
            # node names may still extend into declared margins, just as cliponaxis=False allows.
            dx, dy = ax.pos(0), ay.pos(0)
            bounds = (-dx, -dy, render_width - dx, render_height - dy)
            if items and legend_orientation == "h":
                taken.append((side["l"] - dx, render_height - (side["b"] - base_side["b"]) - dy,
                              render_width - dx, render_height - dy))
            elif items:
                taken.append((render_width - side["r"] - dx, side["t"] - dy,
                              render_width - dx, side["t"] + len(items) * sv._legend_row_height(size) - dy))

        def hits(edge):
            # px of line (grown by its half width, outline underlay included) under the text, and 64 for each node or
            # label it touches (labels keep an 8 px gap from one another)
            x0, y0, x1, y1 = edge
            outside = declared_render and (x0 < bounds[0] or y0 < bounds[1] or x1 > bounds[2] or y1 > bounds[3])
            contacts = (sum((max(x0 - x, 0, x - x1) ** 2 + max(y0 - y, 0, y - y1) ** 2) < radius ** 2 for x, y in dots)
                        + sum(x0 < o[2] + 8 and o[0] < x1 + 8 and y0 < o[3] + 8 and o[1] < y1 + 8 for o in taken))
            coverage = sum(crosses(a, b, (x0 - w, y0 - w, x1 + w, y1 + w)) for w, a, b in segments)
            # On a declared view, do not exchange a faded line overlap for a text/marker collision
            # or clipping: the latter are ordered first. Keep the original scoring on legacy views.
            return (int(outside), contacts, coverage) if declared_render else (0, 0, 64 * contacts + coverage)

        def clear(score):
            return score[:2] == (0, 0) and score[2] <= 8

        texts = [escape(v) for v in edge_labels]
        fixed = [hits(box(home, text)) for home, text in zip(relation_points, texts)]
        crowded = []
        for i, home in enumerate(relation_points):
            # a graze of a few px (a curve across a box corner) is no collision; a label that clears everything stays
            if clear(hits(box(home, texts[i]))):
                taken.append(box(home, texts[i]))
            else:
                crowded.append(i)
        # The most covered label picks its spot first, so one that barely touches something cannot take it away.
        for i in sorted(crowded, key=lambda i: fixed[i], reverse=True):
            home, text = relation_points[i], texts[i]
            best, worst = home, hits(box(home, text))
            spots = []
            for (x, y), (dx, dy) in slots[i]:
                norm = math.hypot(dx, dy) or 1
                for shift in (0, 8, -8, 16, -16, 24, -24, 32, -32, 40, -40):
                    spot = (x - dy / norm * shift / k, y + dx / norm * shift / k)
                    spots.append((math.hypot(spot[0] - home[0], spot[1] - home[1]), spot))
            for _far, spot in sorted(spots, key=lambda s: s[0]):
                edge = box(spot, text)
                centre = ((edge[0] + edge[2]) / 2, (edge[1] + edge[3]) / 2)
                own = reach(centre, curves[i])
                # still read as this edge's label: its own curve within 16 px of the text, every other curve
                # at least 8 px farther from the text's centre than its own
                if (not any(crosses(a, b, (edge[0] - 16, edge[1] - 16, edge[2] + 16, edge[3] + 16))
                            for a, b in zip(curves[i], curves[i][1:]))
                        or any(reach(centre, curve) < own + 8 for j, curve in enumerate(curves) if j != i)):
                    continue
                score = hits(edge)
                if score < worst:
                    best, worst = spot, score
                if clear(score):
                    break
            relation_points[i] = best
            taken.append(box(best, text))
    if edge_labels is not None:
        traces.append(dict(type=kind, mode="text", name="関係",
                           text=[escape(v) for v in edge_labels], textposition="top center",
                           hovertext=relation_hover, hovertemplate="%{hovertext}<extra></extra>",
                           **{axis: [p[k] for p in relation_points] for k, axis in enumerate(axes)}))
    if edge_labels is not None and dims == 2:
        # 🔤 What lies under each text, in drawing order, as [trace index, "line" | "fill" | node index]: a line its
        # box (grown by half the line's width) crosses ≥ 4 px, a closed ribbon one of its sample points (every 4 px,
        # 3 rows) is inside, a node it overlaps ≥ 1 px. Kept in the text trace's meta.under, so _legible reads the
        # colours as drawn (a dark ink redraws them) and judges the text on any page.
        def inside(x, y, ring):
            return sum((a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                       for a, b in zip(ring, ring[1:] + ring[:1])) % 2

        drawn = []
        for j, t in enumerate(traces):
            if "lines" in t["mode"]:
                pairs = [((x0 * k, -y0 * k), (x1 * k, -y1 * k)) for x0, y0, x1, y1 in zip(t["x"], t["y"], t["x"][1:], t["y"][1:])
                         if None not in (x0, y0, x1, y1)]
                rings = [[]] if "fill" in t else []
                for x, y in zip(t["x"], t["y"]) if rings else ():
                    if x is None:
                        rings.append([])
                    else:
                        rings[-1].append((x * k, -y * k))
                drawn.append((j, t["line"]["width"] / 2, pairs, [r for r in rings if r]))

        def under(edge):
            x0, y0, x1, y1 = edge
            found = []
            for j, half, pairs, rings in drawn:
                if any(inside(x0 + 2 + 4 * c, y, ring) for ring in rings for y in (y0 + 2, (y0 + y1) / 2, y1 - 2)
                       for c in range(int((x1 - x0 - 4) // 4) + 1)):
                    found.append([j, "fill"])   # a ribbon's inside, beneath its own border
                if sum(crosses(a, b, (x0 - half, y0 - half, x1 + half, y1 + half)) for a, b in pairs) >= 4:
                    found.append([j, "line"])
            return found + [[traces.index(marker_trace), n] for n, (x, y) in enumerate(dots)
                            if (max(x0 - x, 0, x - x1) ** 2 + max(y0 - y, 0, y - y1) ** 2) < (radius - 1) ** 2]

        marker_trace["meta"] = {"under": [under(box(p, name, rise)) if name else []
                                          for p, name in zip(points, display_labels)]}
        traces[-1]["meta"] = {"under": [under(box(p, text)) for p, text in zip(relation_points, texts)]}
        spec = {"data": traces}
        for trace in (marker_trace, traces[-1]):
            if text_halo not in (None, "auto"):
                trace["meta"]["halo"] = text_halo   # 🔤 fixed by the caller: _legible keeps it on every page
            _legible(spec, trace, "#ffffff", None)
    hidden = {"visible": False}
    brain_layout = layout == "brain"
    figure_layout = {"title": {"text": escape(title)}, "font": {"family": FONT}, "showlegend": False}
    if legend is not None:
        for trace in traces:
            trace["showlegend"] = False
        for entry in legend:
            color = entry["color"].lower()
            mode = "+".join(m for m, colors in (("lines", edge_colors), ("markers", node_colors))
                            if color in (colors or ()))
            traces.append(dict(type=kind, mode=mode, name=escape(entry["label"]), hoverinfo="skip",
                               line=dict(color=color, width=3), marker=dict(color=color, size=12),
                               meta={"role": "legend"}, **{axis: [None] for axis in axes}))
        figure_layout["showlegend"] = True
        if legend_orientation is not None:
            figure_layout["legend"] = {"orientation": legend_orientation}
    if notes:
        figure_layout["annotations"] = notes
    meta = {}
    if steps is not None:
        meta["steps"] = _graph_steps(steps, edges, routes, dims)
    if shell_points is not None:
        meta["shell"] = len(shell_points)
    if brain_layout:
        meta["layout"] = "brain"
    if meta:
        figure_layout["meta"] = meta
    if margin is not None:
        figure_layout["margin"] = dict(margin)
    if declared_render:
        figure_layout.update(width=render_width, height=render_height,
                             margin={**static_svg().spacing_margin("normal"), **(margin or {})})
        figure_layout["font"]["size"] = size
    if dims == 2:
        # Graph labels may extend into caller-supplied margins. Axis clipping
        # remains on the edge traces; the SVG viewport still bounds the graph.
        for trace in traces:
            if "text" in trace["mode"]:
                trace["cliponaxis"] = False
        # No coordinate tick labels on a topology graph. Explicit tickvals
        # are also honored by the shared static renderer.
        # 🪟 Transparent: the page (light or dark) shows through; hidden axes draw no grid or zero line
        # in the static SVG either, which does not read ``visible``.
        clear = {**hidden, "tickvals": [], "showgrid": False, "zeroline": False}
        figure_layout.update(xaxis=clear, yaxis={**clear, "scaleanchor": "x"})
        if declared_render:
            figure_layout["xaxis"] = {**clear, "range": list(ax.range)}
            figure_layout["yaxis"]["range"] = list(ay.range)
    else:
        figure_layout["scene"] = {"xaxis": hidden, "yaxis": hidden, "zaxis": hidden, "aspectmode": "data"}
    spec = {"data": traces, "layout": _clear(figure_layout)}
    json.dumps(spec, allow_nan=False)
    return spec



def _graph_steps(steps, edges, routes, dims):
    """📨 graph_figure の steps を検査し、各手順の道筋（入力辺と同じ曲線、データ座標）にする。"""
    if dims != 2 or not isinstance(steps, (list, tuple)) or not 1 <= len(steps) <= 64:
        raise ValueError("steps require a 2D graph and 1..64 steps")
    first = {}
    for i, edge in enumerate(edges):
        first.setdefault(edge, i)
    plain = lambda text: (isinstance(text, str) and text.strip() and len(text) <= 256
                          and not any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in text))
    result = []
    for step in steps:
        if not isinstance(step, dict) or {"from", "to", "text"} - set(step) or set(step) - {"from", "to", "text", "color"}:
            raise ValueError("each step needs from, to and text (color optional)")
        targets = step["to"] if isinstance(step["to"], (list, tuple)) else [step["to"]]
        if not plain(step["text"]) or not 1 <= len(targets) <= 16:
            raise ValueError("step needs a nonempty text and 1..16 targets")
        hops = []
        for target in targets:
            a, b = str(step["from"]), str(target)
            if (a, b) in first:
                hops.append([list(p) for p in routes[first[a, b]]])
            elif (b, a) in first:
                hops.append([list(p) for p in reversed(routes[first[b, a]])])
            else:
                raise ValueError(f"step {a} → {b} is not an input edge")
        item = {"text": step["text"], "hops": hops}
        if step.get("color") is not None:
            item["color"] = _figure_color(step["color"])
        result.append(item)
    return result


def grid_height_figure(matrix, *, title="", connect=False):
    """Project row-major values as (column, row, value) in the existing 3D graph.

    No image, inferred voxel occupancy, interpolation, or approximate rounding.
    Optional edges are only the explicit rectangular grid's adjacency.
    """
    if type(connect) is not bool:
        raise ValueError("connect must be boolean")
    rows = _matrix_statistics().validate_numeric_matrix(matrix, max_rows=64, max_columns=64)
    nodes, edges, values, positions = [], [], [], {}
    for y, row in enumerate(rows):
        for x, value in enumerate(row):
            if type(value) is int and abs(value) > 2**53 - 1:
                raise ValueError("grid needs finite portable numeric values")
            node = f"{y}:{x}"
            nodes.append(node)
            values.append(value)
            positions[node] = (x, y, value)
            if connect:
                if x:
                    edges.append((f"{y}:{x-1}", node))
                if y:
                    edges.append((f"{y-1}:{x}", node))
    if not math.isfinite(max(values) - min(values)):
        raise ValueError("grid value range exceeds finite display scale")
    spec = graph_figure(nodes, edges, values, dims=3, title=title,
                        positions=positions, labels="none")
    scene = spec["layout"]["scene"]
    scene.update(xaxis={"title": {"text": "Column"}},
                 yaxis={"title": {"text": "Row"}, "autorange": "reversed"},
                 zaxis={"title": {"text": "Value"}})
    return spec


@lru_cache(maxsize=1)
def _spatial_geometry():
    return _dragolib().load_vendored("dragowing_ssis_spatial_paths", _distribution_source(
        "vendor/ssislib/spatial_paths.py", "dragolib/_ssis_backend/spatial_paths.py"))


_SPATIAL_SPACING_DEFAULT = object()


def spatial_figure(anchors=None, elements=(), *, dims=2, title="", x_title="", y_title="",
                   z_title="", show_anchors=True, anchor_labels=True, margin=None, timeline=None,
                   aspect=None, legend_orientation=None, width=None, height=None,
                   font_size=None, spacing=_SPATIAL_SPACING_DEFAULT):
    """📐 基準点（anchors）と図形要素（elements）から 2D / 3D の空間図を描く。

    基準点・制御点・半径から SSIS の spatial_paths が生成した座標を、
    Plotly の scatter / scatter3d に展開する。
    aspect（dims=3 のみ）は 3D 箱の辺の比 {"x":1,"y":1,"z":1.6}。省くとデータの実寸比（aspectmode "data"）。
    legend_orientation は凡例の並び "h"（横）/ "v"（縦）。省くと Plotly の既定。
    2D の width/height (240..4096 px), font_size (8..48 px) は既存系列図と同じ
    native 寸法。指定時は描画領域を検証し、spacing で余白を選ぶ。座標・等縮尺・
    指定済 margin は変えない。3D は従来の Plotly host に任せる。
    """
    explicit_spacing = spacing is not _SPATIAL_SPACING_DEFAULT
    if not explicit_spacing:
        spacing = "normal"
    if dims != 2 and any(v is not None for v in (width, height, font_size)):
        raise ValueError("native dimensions and typography require dims=2")
    if spacing != "normal":
        static_svg().spacing_margin(spacing)
    if type(show_anchors) is not bool or type(anchor_labels) is not bool:
        raise ValueError("show_anchors and anchor_labels must be boolean")
    if aspect is not None and (
            dims != 3 or not isinstance(aspect, dict) or set(aspect) != {"x", "y", "z"}
            or any(type(v) not in (int, float) or (type(v) is int and abs(v) > 2**53 - 1)
                   or not math.isfinite(v) or v <= 0 for v in aspect.values())):
        raise ValueError("aspect needs dims=3 and positive finite x/y/z ratios")
    if legend_orientation not in (None, "h", "v"):
        raise ValueError("legend_orientation must be h or v")
    if margin is not None and (
            not isinstance(margin, dict) or set(margin) - {"l", "r", "t", "b"}
            or any(type(v) is not int or not 0 <= v <= 2**53 - 1 for v in margin.values())):
        raise ValueError("margin needs l/r/t/b as nonnegative portable integer pixels")
    for text in (title, x_title, y_title, z_title):
        if not isinstance(text, str):
            raise ValueError("titles must be strings")

    def num(value, name="coordinate"):
        if (type(value) not in (int, float)
                or (type(value) is int and abs(value) > 2**53 - 1)
                or not math.isfinite(value)):
            raise ValueError(f"{name} must be a finite portable number")
        return float(value)

    # Keep only visual attributes here. SSIS owns point resolution, geometry
    # validation and sampling from the compact shape definitions.
    style_keys = {"name", "color", "dash", "width", "fill", "fillcolor", "opacity"}
    if not isinstance(elements, (list, tuple)) or len(elements) > 256:
        raise ValueError("elements must be a sequence of at most 256 items")
    geometry = _spatial_geometry().spatial_paths(
        anchors, [{k: v for k, v in el.items() if k not in style_keys}
                  if isinstance(el, dict) else el for el in elements], dims=dims)
    anchor_map = geometry["anchors"]

    dashes = LINE_DASHES
    palette = ("#2f81f7", "#d94f3d", "#2c9e6b", "#9b59b6", "#e08e26", "#0b8fa6")
    axes = "xy" if dims == 2 else "xyz"
    traces = []

    for idx, (el, pts) in enumerate(zip(elements, geometry["paths"], strict=True)):
        kind = el["type"]
        color = _figure_color(el["color"]) if "color" in el else palette[idx % len(palette)]
        dash = el.get("dash", "solid")
        if not isinstance(dash, str) or dash not in dashes:
            raise ValueError("unsupported dash style")
        stroke_width = num(el.get("width", 2), "width")
        if stroke_width <= 0:
            raise ValueError("width must be positive")
        fill = el.get("fill", kind == "polygon" and dims == 2)
        if type(fill) is not bool:
            raise ValueError("fill must be boolean")
        if fill and dims != 2:
            raise ValueError("fill requires dims=2")
        fillcolor = _figure_color(el["fillcolor"]) if "fillcolor" in el else color
        opacity = num(el.get("opacity", 0.35), "opacity")
        if not 0.0 <= opacity <= 1.0:
            raise ValueError("opacity must be in 0..1")
        name = el.get("name", f"{kind} {idx + 1}")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("element name must be a nonempty string")

        trace = {
            "type": "scatter" if dims == 2 else "scatter3d",
            "mode": "lines",
            "name": escape(name),
            "line": {"color": color, "width": stroke_width, "dash": dash},
            **{axis: [p[i] for p in pts] for i, axis in enumerate(axes)},
        }
        if fill:
            trace["fill"] = "toself"
            trace["fillcolor"] = fillcolor
            trace["opacity"] = opacity
        traces.append(trace)

    if show_anchors and anchor_map:
        keys = list(anchor_map.keys())
        anchor_trace = {
            "type": "scatter" if dims == 2 else "scatter3d",
            "mode": "markers+text" if anchor_labels else "markers",
            "name": "基準点",
            "ids": keys,
            "text": [escape(k) for k in keys],
            "marker": {"size": 7, "color": "#182b43"},
            "hovertemplate": ("%{text}<br>(%{x}, %{y})<extra></extra>" if dims == 2
                              else "%{text}<br>(%{x}, %{y}, %{z})<extra></extra>"),
            **{axis: [anchor_map[k][i] for k in keys] for i, axis in enumerate(axes)},
        }
        if dims == 2:
            # 🏷️ a point on the edge of the plot area keeps its whole marker and name (plotly and static_svg alike)
            anchor_trace["cliponaxis"] = False
            if anchor_labels:
                anchor_trace["textposition"] = "top center"
        traces.append(anchor_trace)

    if dims == 2:
        layout = {
            "template": {},  # Plotly.js's own (no-template) grid, as the browser draws it; the SVG then agrees
            "xaxis": {"zeroline": False, **({"title": {"text": escape(x_title)}} if x_title else {})},
            "yaxis": {"zeroline": False, "scaleanchor": "x", "scaleratio": 1,
                      **({"title": {"text": escape(y_title)}} if y_title else {})},
            "hovermode": "closest",
            "height": 460,
        }
    else:
        scene = {
            "xaxis": {"title": {"text": escape(x_title) if x_title else "X"}},
            "yaxis": {"title": {"text": escape(y_title) if y_title else "Y"}},
            "zaxis": {"title": {"text": escape(z_title) if z_title else "Z"}},
            **({"aspectmode": "manual", "aspectratio": {a: float(aspect[a]) for a in "xyz"}}
               if aspect is not None else {"aspectmode": "data"}),
        }
        layout = {"scene": scene, "height": 570}
    if legend_orientation is not None:
        layout["legend"] = {"orientation": legend_orientation}

    if timeline is not None:
        if dims != 3 or not elements or not isinstance(timeline, list) or not timeline:
            raise ValueError("timeline requires nonempty 3D observations")
        steps = []
        bounds = {a: [min(min(t[a]) for t in traces), max(max(t[a]) for t in traces)] for a in axes}
        for frame in timeline:
            if not isinstance(frame, dict) or set(frame) != {"label", "paths"}:
                raise ValueError("each observation needs label and paths")
            label, paths = frame["label"], frame["paths"]
            if not isinstance(label, str) or not label.strip() or not isinstance(paths, dict) or not paths:
                raise ValueError("expected a label and named paths")
            if not steps:
                names = [el.get("name") for el in elements]
                if any(names.count(key) != 1 or not isinstance(key, str) for key in paths):
                    raise ValueError("each moving path needs a unique element name")
                moving = list(paths)
                indices = [names.index(key) for key in moving]
                if any(elements[j]["type"] != "polyline" for j in indices):
                    raise ValueError("only polylines can move")
            if paths.keys() != set(moving):
                raise ValueError("moving paths must match across observations")
            points = _spatial_geometry().spatial_paths(
                anchors, [{"type": "polyline", "points": paths[key]} for key in moving], dims=3)["paths"]
            update = {}
            for k, axis in enumerate(axes):
                update[axis] = [[p[k] for p in path] for path in points]
                for j, values in zip(indices, update[axis], strict=True):
                    if not steps and traces[j][axis] != values:
                        raise ValueError("first observation must match the initial polylines")
                    bounds[axis][0] = min(bounds[axis][0], min(values))
                    bounds[axis][1] = max(bounds[axis][1], max(values))
            steps.append(dict(method="restyle", label=escape(label), args=[update, indices]))
        for axis, (low, high) in bounds.items():
            pad = (high - low) * 0.05 or 0.5
            scene[axis + "axis"]["range"] = [low - pad, high + pad]
        layout["sliders"] = [dict(active=0, steps=steps, transition=dict(duration=0))]

    if title:
        layout["title"] = {"text": escape(title), **deepcopy(TITLE_LEFT)}
    if margin is not None:
        layout["margin"] = dict(margin)

    spec = {"data": traces, "layout": _clear(layout)}
    if dims == 2:
        spec = _native_cartesian_layout(spec, width, height, font_size, spacing=spacing)
        # Preserve the historically authored normal fence, which measured
        # labels, while omission retains the ordinary default byte-for-byte.
        if explicit_spacing and spacing == "normal" and all(v is None for v in (width, height, font_size)):
            spec = static_svg().apply_spacing(spec, spacing)
    json.dumps(spec, allow_nan=False)
    return spec


_FIGURE_FENCE_MAX = 256 * 1024
# The figure kinds a document may name, each with the constructor that owns it.
# Hosts read the kinds from here instead of keeping their own list.
FIGURE_KINDS = MappingProxyType({
    "bar": bar_figure, "stacked-bar": stacked_bar_figure, "pie": pie_figure,
    "series": series_figure, "multi-series": multi_series_figure,
    "gif-series": gif_series_figure, "gif-chain": gif_chain_figure,
    "needle": needle_figure, "clock": clock_figure,
    "matrix": matrix_figure, "graph": graph_figure,
    "grid-height": grid_height_figure, "spatial": spatial_figure,
    "sankey": sankey_figure, "waterfall": waterfall_figure,
    # Records another repository produced (never rejudged here): XYZ rows, SSIS structures and contacts,
    # PythDRagoras regions and range screens, season ranks.
    "xyz": xyz_rows_figure, "structure": structure_figure, "contact-distance": contact_distance_figure,
    "region-grid": grid_figure, "region-breakdown": breakdown_figure,
    "rank-trajectory": trajectory_figure, "team-heatmap": heatmap_figure, "range-screen": range_screen_figure,
})


def _figure_record(source: str) -> dict:
    """The fence's ``{kind, args}`` record: JSON, or 📜 TOON when the text is not JSON (Ironmate's strict reader)."""
    if not isinstance(source, str):
        raise ValueError("figure fence must be JSON or TOON text")
    try:
        if len(source.encode("utf-8")) > _FIGURE_FENCE_MAX:
            raise ValueError("figure fence exceeds 256 KiB")
    except UnicodeError as exc:
        raise ValueError("invalid UTF-8 figure fence") from exc

    try:  # 📜 JSON or the same record written as TOON: DRAgoWing's locked copy of Ironmate's strict readers
        record = _json_structure().parse_json_or_toon(source)
    except (ValueError, OSError, RuntimeError) as exc:
        raise ValueError("invalid figure JSON or TOON") from exc
    if (not isinstance(record, dict) or set(record) != {"kind", "args"}
            or not isinstance(record["kind"], str) or record["kind"] not in FIGURE_KINDS
            or not isinstance(record["args"], dict)):
        raise ValueError("figure fence requires a supported kind and args object")
    return record


def figure_fence_spec(source: str, *, spacing: str = "normal") -> dict:
    """Decode a bounded JSON or 📜 TOON record into an existing figure constructor, never raw Plotly JSON.

    The caller registers this adapter explicitly with Markdown. It accepts only
    the constructor arguments of the kinds in FIGURE_KINDS; the normal constructors
    still own their geometry and numeric/shape checks. No files, network, code
    evaluation, or arbitrary method names are accepted from the document.
    """
    return _figure_spec(_figure_record(source), spacing)


def _figure_spec(record: dict, spacing: str) -> dict:
    builders = FIGURE_KINDS

    def check(value, depth=0):
        if depth > 7:
            raise ValueError("figure JSON nesting exceeds limit")
        if isinstance(value, dict):
            for k, v in value.items():
                check(k, depth + 1)
                check(v, depth + 1)
        elif isinstance(value, list):
            if len(value) > 10000:
                raise ValueError("figure array exceeds 10000 entries")
            for item in value:
                check(item, depth + 1)
        elif isinstance(value, str):
            if len(value) > 2048 or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
                raise ValueError("invalid figure text")
        elif type(value) in (int, float):
            try:
                finite = math.isfinite(value)
            except OverflowError:
                finite = False
            if not finite:
                raise ValueError("figure number must be finite")
        elif value is not None and type(value) is not bool:
            raise ValueError("invalid figure JSON value")

    args = dict(record["args"])
    ink = args.pop("ink", None)   # 🖋️ any kind: one text colour for the whole figure (e.g. on a dark page)
    light = args.pop("illumination", None)   # 💡 any kind: the figure as an illumination at night (true, or its options)
    if light is not None and light is not True and not (
            isinstance(light, dict) and set(light) <= {"colors", "night", "glow", "cycle_s"}):
        raise ValueError("figure fence illumination is true or an object of colors, night, glow, cycle_s")
    selected = args.pop("spacing", spacing)
    if selected != "normal":
        static_svg().spacing_margin(selected)  # validates an authored override or the host default
    check(args)
    # Display-only formatting must not let a short format string allocate
    # an arbitrarily large label (e.g. 999999999f).
    for key in ("value_format", "tick_format"):
        fmt = args.get(key)
        if fmt is not None and (not isinstance(fmt, str)
                                or not re.fullmatch(r",?(?:\.(?:[0-9]|1[0-2]))?[fFeEgGd%]?", fmt)):
            raise ValueError(f"figure fence {key} supports grouping and precision 0..12 only")
    kind = record["kind"]
    # Native Cartesian figures resolve the selected preset once, rather than
    # reserving normal margins before a deliberately narrow layout.
    sized = any(args.get(key) is not None for key in ("width", "height", "font_size"))
    owns_spacing = (kind == "graph" or (kind in {"bar", "matrix"} and sized)
                    or (kind == "spatial" and (selected != "normal" or
                        "spacing" in record["args"] or sized)))
    if owns_spacing:
        args["spacing"] = selected
    try:
        spec = builders[kind](**args)
    except (TypeError, KeyError, OverflowError, IndexError, AttributeError) as exc:
        raise ValueError("invalid figure constructor arguments") from exc
    # Constructors with fixed native space (clock, grid, spatial and graph)
    # may own geometry. For ordinary charts the preset may adjust an internal
    # builder default, but never a supplied numeric margin.
    regular = kind in {"series", "multi-series", "bar", "stacked-bar", "matrix", "pie", "sankey", "waterfall"}
    if not owns_spacing and (selected != "normal" or "spacing" in record["args"]):
        spec = static_svg().apply_spacing(spec, selected,
                    preserve_margin=("margin" in args or not regular),
                    require_plot_area=(kind in {"series", "multi-series"} and
                                       any(args.get(key) is not None for key in ("width", "height", "font_size"))))
    spec = _ink(spec, ink)
    return spec if light is None else figure_illumination(spec, **({} if light is True else light))


def figure_markdown(kind: str, *, to: str = "json", **args) -> str:
    """Portable dragowing-figure fence using the same constructor arguments, as JSON or 📜 TOON (``to="toon"``).

    A TOON fence draws exactly what the JSON one draws: one whose numbers would not read back with the same text
    (TOON writes 2.0 as 2) or that holds a line separator is refused.
    """
    source = json.dumps({"kind": kind, "args": args}, ensure_ascii=False,
                        indent=2, allow_nan=False)
    if to == "toon":   # 📜 Ironmate's dump_toon
        json_structure, record = _json_structure(), json.loads(source)
        source = json_structure.dump_toon(record).removesuffix("\n")
        if (json.dumps(json_structure.parse_toon(source)) != json.dumps(record)
                or any(char in source for char in ("\u0085", "\u2028", "\u2029"))):
            raise ValueError("this figure does not read back the same from a TOON fence; write it as JSON")
    elif to != "json":
        raise ValueError("figure fence format is json or toon")
    figure_fence_spec(source)
    for char in ("\u0085", "\u2028", "\u2029"):
        source = source.replace(char, "\\u%04x" % ord(char))
    return _markdown_library().code_block(source, "dragowing-figure")


def ffss_series_markdown(records, experiment, *, x, y, to="json") -> str:
    """Convert recorded numeric FFSS columns to existing rich Markdown fences.

    One series per selected run, in observed order. No simulation, sorting,
    interpolation, missing-value imputation, new fence type or HTML generation.
    The caller selects the experiment and the recorded axes explicitly; ``to`` is the fences' json or 📜 toon.
    """
    if any(type(name) is not str or not name.strip() for name in (experiment, x, y)):
        raise ValueError("experiment and both column names are required")
    if x == y:
        raise ValueError("choose distinct axes")
    documents = []
    for (eid, run), rows in records.items():
        if eid != experiment:
            continue
        if not rows:
            raise ValueError(f"empty FFSS run: {eid}/{run}")
        values = {}
        for column in (x, y):
            values[column] = []
            for row in rows:
                if column not in row:
                    raise ValueError(f"missing FFSS column: {eid}/{run}/{column}")
                value = row[column]
                if type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
                    raise ValueError(f"nonfinite or nonnumeric FFSS column: {eid}/{run}/{column}")
                values[column].append(value)
        documents.append(figure_markdown("series", x=values[x], y=values[y],
                                         name=run, title=f"{eid} / {run}", x_title=x, y_title=y, to=to))
    if not documents:
        raise ValueError(f"no FFSS runs for {experiment}")
    return "\n".join(documents)


def figure_fence_alt(spec: dict, *, animated: bool = False) -> str:
    """🖼️ 図の画像の alt。題があれば、図に描かれる題の文字（装飾のタグを外し、改行は空白）を使う。

    題が無い・空白だけの図は、これまでの固定文字のまま。graph と grid-height は題を
    エスケープして持つので、描画と同じく実体参照を戻してから読む。
    """
    clock = spec.get("layout", {}).get("meta", {}).get("clock")
    if clock:
        return "アナログ時計 " + clock["local_time"] + (" " + clock["timezone"] if clock["timezone"] else "")
    fallback = "DRAgoWing animated figure" if animated else "DRAgoWing figure"
    title = spec.get("layout", {}).get("title", {})
    text = title.get("text", "") if isinstance(title, dict) else title
    if not isinstance(text, str):
        return fallback
    visible = " ".join(" ".join(line for line, _bold in static_svg()._lines(text)).split())
    return visible or fallback


def _gif_highlight_notes(spec):
    """One semantic description per mark for HTML and color-free text."""
    notes = []
    for mark in spec.get("layout", {}).get("meta", {}).get("gif", {}).get("highlights", ()):
        i, j = mark["series"], mark["point"]
        trace = spec["data"][i]
        symbol = "○" if mark["style"] == "ring" else "□"
        notes.append(f"{symbol} 系列{i + 1} 点{j + 1} (x={trace['x'][j]}, y={trace['y'][j]}): {mark['label']}")
    return notes


def _chain_readings(spec):
    layout = spec["layout"]
    gif = layout["meta"]["gif"]
    axes = [_axis_title_text(layout, a) or a for a in ("x", "y")]
    interval = gif["delay_cs"] * 10
    readings = [(f"step {step} · {i * interval} ms", points) for i, (step, points)
                in enumerate(zip(gif["steps"], gif["frames"], strict=True))]
    return axes, interval, readings


_URI_UNSAFE = re.compile(rb"[%#\"<>&'\x00-\x1f\x7f]")   # what would end the attribute, the URL or the markup around it


def svg_data_uri(svg: bytes) -> str:
    """🖼️ An SVG as a ``data:`` address of readable text, not Base64: only the few bytes that could end the attribute, the
    address or the markup around it are percent-encoded, so the page compresses like the SVG it is and nothing that reads
    the page as text finds a tag, a quote or an ``id="…"`` of the drawing in it."""
    return "data:image/svg+xml," + _URI_UNSAFE.sub(lambda found: b"%%%02X" % found[0][0], svg).decode("utf-8")


def figure_fence_html(source: str, *, spacing: str = "normal") -> str:
    """Render a fence as inline SVG or an animated GIF image, without JS.

    🌗 The SVG follows the page's theme by itself (``figure_themed_svg``): it stands in the page rather than in an ``<img>``,
    because an image reads the device's light or dark setting (Safari) or a colour nobody told it, never the page's text.
    An ``ink`` in the record is the author's one colour, so that figure is drawn in it on every page.
    A 3D graph requires an explicit interactive host: use figure_fence_spec and
    its existing Plotly renderer, never silently flatten it to 2D.
    """
    record = _figure_record(source)
    args = record["args"]
    selected = args.get("spacing", spacing)
    spec = _figure_spec(record, spacing)
    rendered = _figure_fence_html(record, spec)
    # Normal retains the previous output exactly. Hosts can style the scoped
    # outer whitespace independently of the measured native drawing.
    if selected != "normal" or "spacing" in args:
        explicit = ' data-figure-spacing-explicit="true"' if "spacing" in args else ""
        rendered = rendered.replace('<figure class="dragowing-figure">',
                    f'<figure class="dragowing-figure" data-figure-spacing="{selected}"{explicit}>', 1)
    return rendered


def _figure_fence_html(record: dict, spec: dict) -> str:
    if any(trace.get("type") == "scatter3d" for trace in spec["data"]):
        raise ValueError("3D figures require an explicit Plotly host")
    animated = bool(spec.get("layout", {}).get("meta", {}).get("gif"))
    label = figure_fence_alt(spec, animated=animated)
    if animated:
        raw = figure_gif(spec)
        # 📐 the GIF's own logical screen, so the page reserves its box before decoding
        width, height = int.from_bytes(raw[6:8], "little"), int.from_bytes(raw[8:10], "little")
        image = (f'<img alt="{html.escape(label, quote=True)}" width="{width}" height="{height}" style="max-width:100%;height:auto" '
                 f'src="data:image/gif;base64,{base64.b64encode(raw).decode("ascii")}">')
    else:
        raw = figure_svg(spec)
        image = figure_themed_svg(spec, label=label, ink=record["args"].get("ink")).replace(
            "<svg ", '<svg style="max-width:100%;height:auto" ', 1)
    if (not animated and record["kind"] in ("series", "multi-series")
            and not record["args"].get("equal_axes", False)):
        scrub = _series_scrub(spec, raw, image)
        if scrub:
            return scrub
    if spec["layout"].get("meta", {}).get("steps"):
        return _graph_scrub(spec, raw, image)
    if spec["layout"].get("meta", {}).get("gif", {}).get("mode") == "chain":
        axes, interval, readings = _chain_readings(spec)
        cards = "".join(
            f'<li><b>{label}</b>' +
            "".join(f'<span>#{n}　{x}, {y}</span>' for n, (x, y) in enumerate(points)) + "</li>"
            for label, points in readings)
        return (f'<figure class="dragowing-figure">{image}<figcaption>'
                f'再生間隔 {interval} ms · x: {html.escape(axes[0])} · y: {html.escape(axes[1])}'
                f'<details class="dw-scrub"><summary>全{len(readings)}コマの座標（#0 が先頭）</summary>'
                f'<style>{_SCRUB_CSS}</style><ol class="dw-read" tabindex="0" aria-label="コマごとの座標">'
                f'{cards}</ol></details></figcaption></figure>')
    notes = _gif_highlight_notes(spec) if animated else []
    caption = ("<figcaption><ul>" + "".join(f"<li>{html.escape(note)}</li>" for note in notes)
               + "</ul></figcaption>") if notes else ""
    return f'<figure class="dragowing-figure">{image}{caption}</figure>'


# 🎚️ 横スクロール1本の帯（scroll-snap の読み値と、それに結んだ点）。線グラフと関係図の手順で共通。
# 図ごとに同じ文字列の <style> として出し、図ごとの差分（@keyframes・凡例の色）は別の <style> に分ける（figure_css_once で1回に、#262）。
_SCRUB_CSS = (".dw-scrub{timeline-scope:--dw-scrub;container-type:inline-size;min-width:0;width:100%}"
              ".dw-plot{position:relative;width:fit-content}.dw-plot svg{display:block}"
              ".dw-read{display:flex;position:sticky;left:0;min-width:0;width:100%;max-width:100%;"
              "box-sizing:border-box;margin:0;padding:0;list-style:none;"
              "overflow-x:auto;scroll-snap-type:x mandatory;scroll-timeline:--dw-scrub x}"
              ".dw-read li{flex:0 0 100%;min-width:0;box-sizing:border-box;scroll-snap-align:start;padding:8px 16px;"
              "display:grid;grid-template-columns:minmax(0,1fr);gap:4px 16px;font-variant-numeric:tabular-nums;"
              "overflow-wrap:anywhere;align-content:start}"
              ".dw-read li b{grid-column:1/-1}.dw-read li span{min-width:0}"
              "@container (min-width:28rem){.dw-read li{grid-template-columns:repeat(auto-fit,minmax(10rem,1fr))}}"
              ".dw-read i{font-style:normal;margin-right:4px}"
              ".dw-cursor,.dw-dot{position:absolute;pointer-events:none;animation:linear both;animation-timeline:--dw-scrub}"
              ".dw-cursor{width:0;border-left:1px solid currentColor;opacity:.6}"
              ".dw-dot{width:8px;height:8px;margin:-4px 0 0 -4px;border-radius:50%;background:var(--dw-c)}"
              ".dw-packet{width:12px;height:12px;margin:-6px 0 0 -6px;box-shadow:0 0 0 3px #fff}")


def _keyframes(role: str, body: str) -> tuple[str, str]:
    """🎞️ `@keyframes dw-<内容の SHA-256 先頭12桁>-<役割>` の名前と規則。

    名前は図（インスタンス）ではなくキーフレームの中身から決めるので、同じ動きは同じ名前になり、
    `figure_css_once` が 2 回目以降を落とせる（同じ名前なら中身も同じ）。役割（x・系列番号・p番号）は読み分け用。
    """
    name = f"dw-{hashlib.sha256(body.encode('utf-8')).hexdigest()[:12]}-{role}"
    return name, f"@keyframes {name}{{{body}}}"


def _series_scrub(spec: dict, svg: bytes, image: str) -> str:
    """🎚️ 線グラフの x を、ボタンではなく横スクロール1本でなめらかに動かす（HTML と CSS だけ、JS なし）。

    x ごとの読み値を横に並べ、スクロールの位置（scroll-snap）がそのまま x になる。
    同じスクロールで縦線と各系列の点が線の上を進む（CSS標準の `animation-timeline`、旧ブラウザ向けの分岐なし）。
    x が数値で 2 つ以上あり、各系列が x ごとに一意なときだけ（それ以外は空文字）。
    同一 x の複数観測は静的な図と原稿に残し、一つの点へ黙って縮約しない。
    """
    pm = static_svg()
    traces, layout = spec["data"], spec["layout"]
    numeric = lambda v: type(v) in (int, float)
    if (any(t.get("type") != "scatter" or t.get("xaxis", "x") != "x" or t.get("yaxis", "y") != "y" for t in traces)
            or not all(numeric(v) for t in traces for v in t["x"])):
        return ""
    if any(len(set(t["x"])) != len(t["x"]) for t in traces):
        return ""
    xs = list(dict.fromkeys(v for t in traces for v in t["x"]))
    if layout.get("xaxis", {}).get("type") != "category":
        xs.sort()
    if len(xs) < 2:
        return ""
    found = re.search(rb'<svg[^>]* width="([^"]+)" height="([^"]+)".*?<clipPath id="plot-area-0"><rect x="([^"]+)" '
                      rb'y="([^"]+)" width="([^"]+)" height="([^"]+)"/>', svg)
    if not found or b'id="plot-area-1"' in svg:
        return ""
    width, height, left, top, plot_w, plot_h = map(float, found.groups())
    marks = any("markers" in t.get("mode", "lines") or "text" in t.get("mode", "lines") for t in traces)
    ranges = {}
    for axis in ("x", "y"):   # the same range static_svg draws (pad, shapes and all), so the cursor sits on the lines
        values = [v for t in traces for v in t[axis]]
        values += [s.get(k) for s in layout.get("shapes", []) if s.get(axis + "ref", axis) == axis
                   for k in (axis + "0", axis + "1")]
        ranges[axis] = pm._Axis(layout.get(axis + "axis", {}), values, 0.0, 1.0, zero=False,
                                pad=0.05 if marks else 0.0)
    at_x = lambda v: round((left + ranges["x"].pos(v) * plot_w) / width * 100, 3)
    at_y = lambda v: round((top + (1 - ranges["y"].pos(v)) * plot_h) / height * 100, 3)
    stop = lambda i: round(i / (len(xs) - 1) * 100, 3)
    cursor_name, cursor_frames = _keyframes("x", "".join(f"{stop(i)}%{{left:{at_x(v)}%}}" for i, v in enumerate(xs)))
    frames = [cursor_frames]
    dots, colors, readings = [], [], []
    theme = pm._theme(layout)
    for n, trace in enumerate(traces):
        color = pm._trace_color(trace, n, theme)
        colors.append(color)
        by_x = {}
        for x, y in zip(trace["x"], trace["y"]):
            by_x.setdefault(x, y)
        readings.append(by_x)
        keys = []
        last = next((y for y in trace["y"] if y is not None), None)
        for i, v in enumerate(xs):
            y = by_x.get(v)
            last = last if y is None else y
            if last is not None:
                keys.append(f"{stop(i)}%{{left:{at_x(v)}%;top:{at_y(last)}%;opacity:{0 if y is None else 1}}}")
        if keys:
            dot_name, rule = _keyframes(str(n), "".join(keys))
            frames.append(rule)
            dots.append(f'<i class="dw-dot" style="--dw-c:{html.escape(_themed_color(color), quote=True)};'
                        f'animation-name:{dot_name}"></i>')
    label = layout.get("xaxis", {}).get("title", {}).get("text") or "x"
    label = " ".join(line for line, _bold in pm._lines(label)) if isinstance(label, str) else "x"
    num = lambda v: "—" if v is None else format(v, ".15g") if type(v) is float else str(v)
    cards = "".join(
        f'<li><b>{html.escape(label)} {num(v)}</b>' + "".join(
            f'<span><i>●</i>{html.escape(t.get("name") or "")} '
            f'{html.escape(num(r.get(v)))}</span>' for t, r in zip(traces, readings)) + "</li>"
        for v in xs)
    # 🎨 one colour per series (on the strip, as --dw-cN), not one style per reading (#262)
    hues = ";".join(f"--dw-c{n}:{html.escape(_themed_color(c), quote=True)}" for n, c in enumerate(colors))
    frames += [f".dw-read>li>span:nth-of-type({n + 1})>i{{color:var(--dw-c{n})}}" for n in range(len(colors))]
    # The next chart in a document must not overwrite this SVG's geometry.
    cursor = (f'<i class="dw-cursor" aria-hidden="true" style="animation-name:{cursor_name};'
              f'top:{round(top / height * 100, 3)}%;height:{round(plot_h / height * 100, 3)}%"></i>')
    return (f'<figure class="dragowing-figure"><div class="dw-scrub"><style>{_SCRUB_CSS}</style><style>{"".join(frames)}</style>'
            f'<div class="dw-plot">{image}{cursor}{"".join(dots)}</div>'
            f'<ol class="dw-read" tabindex="0" style="{hues}" aria-label="{html.escape(label, quote=True)}を動かす">{cards}</ol></div></figure>')


def _graph_scrub(spec: dict, svg: bytes, image: str) -> str:
    """📨 関係図の steps を、横スクロール1本で1手順ずつ進める（HTML と CSS だけ、JS なし）。

    最初のカードは出発前、以降は手順ごと。スクロールの位置で点（パケット）が辺の曲線に沿って進み、
    カードに着いたところで行き先に止まる。同時に複数へ送る手順は点を複数出す。図の画像は変えない。
    """
    pm = static_svg()
    traces, layout = spec["data"], spec["layout"]
    steps = layout["meta"]["steps"]
    found = re.search(rb'<svg[^>]* width="([^"]+)" height="([^"]+)".*?<clipPath id="plot-area-0"><rect x="([^"]+)" '
                      rb'y="([^"]+)" width="([^"]+)" height="([^"]+)"/>', svg)
    if not found:
        raise ValueError("graph steps need the 2D plot area")
    width, height, left, top, plot_w, plot_h = map(float, found.groups())
    # the same axes static_svg draws: every scatter value, marker padding, then scaleanchor
    ax = pm._Axis(layout["xaxis"], [v for t in traces for v in t["x"]], left, left + plot_w, zero=False, pad=0.05)
    ay = pm._Axis(layout["yaxis"], [v for t in traces for v in t["y"]], top + plot_h, top, zero=False, pad=0.05)
    if ay.unit() > ax.unit():
        ay.stretch(ax.unit())
    else:
        ax.stretch(ay.unit())
    at = lambda p: (round(ax.pos(p[0]) / width * 100, 3), round(ay.pos(p[1]) / height * 100, 3))
    stop = lambda i: round(i / len(steps) * 100, 3)
    theme = pm._theme(layout)
    frames, dots = [], []
    default = theme["colorway"][1]
    for k in range(max(len(step["hops"]) for step in steps)):
        keys, shown = [], False
        for i, step in enumerate(steps, 1):
            hop = step["hops"][k] if k < len(step["hops"]) else None
            start = 0 if i == 1 else round(stop(i - 1) + 0.001, 3)
            if hop is None:
                if shown:   # this step sends nothing on this point: it fades where it stopped
                    keys.append(f"{start}%{{opacity:0}}{stop(i)}%{{opacity:0}}")
                continue
            if not shown and i > 1:   # hidden until its first hop, already at that hop's start
                x, y = at(hop[0])
                keys.append(f"0%{{left:{x}%;top:{y}%;opacity:0}}{stop(i - 1)}%{{opacity:0}}")
            shown = True
            color = step.get("color") or default
            lengths = [0.0]
            for p, q in zip(hop, hop[1:]):
                lengths.append(lengths[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
            total = lengths[-1] or 1.0
            for n, (point, length) in enumerate(zip(hop, lengths)):
                x, y = at(point)
                pct = start if n == 0 else round(start + (stop(i) - start) * length / total, 3)
                keys.append(f"{pct}%{{left:{x}%;top:{y}%;opacity:1;background-color:{color}}}")
        packet_name, rule = _keyframes(f"p{k}", "".join(keys))
        frames.append(rule)
        dots.append(f'<i class="dw-dot dw-packet" style="animation-name:{packet_name}"></i>')
    marks = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    number = lambda i: marks[i - 1] if i <= len(marks) else f"{i}."
    cards = '<li><b>▶</b><span>出発前</span></li>' + "".join(
        f'<li><b>{number(i)}</b><span>{html.escape(step["text"])}</span></li>' for i, step in enumerate(steps, 1))
    return (f'<figure class="dragowing-figure"><div class="dw-scrub"><style>{_SCRUB_CSS}</style><style>{"".join(frames)}</style>'
            f'<div class="dw-plot">{image}{"".join(dots)}</div>'
            f'<ol class="dw-read" tabindex="0" aria-label="手順を動かす">{cards}</ol></div></figure>')


def figure_css_once(fragment: str) -> str:
    """🧹 DRAgoWing の <style> を1ページに1回だけ残す（#262）。

    `figure_fence_html` を何度も埋め込んだ HTML を受け取り、共通の帯の CSS と、同じ図の差分（`@keyframes dw-…`）の
    2回目以降の <style> を除く。最初の1つは置いた場所に残す（<style> は置き場所によらずページ全体に効く）。
    別の図でも同じ動きの `@keyframes` は名前が内容ハッシュで同じなので、2 回目以降は規則単位でも落とす（空になった <style> は消す）。
    DRAgoWing 以外の <style> には触れない。ホストは文書を組んだあとに1回呼ぶ。
    """
    seen, names = set(), set()

    def first(rule):
        if rule.group(1) in names:
            return ""
        names.add(rule.group(1))
        return rule.group(0)

    def once(found):
        css = found.group(1)
        if css != _SCRUB_CSS and not css.startswith("@keyframes dw-"):
            return found.group(0)
        if css in seen:
            return ""
        seen.add(css)
        if css == _SCRUB_CSS:
            return found.group(0)
        kept = re.sub(r"@keyframes (dw-[0-9a-f]{12}-\w+)\{(?:[^{}]|\{[^{}]*\})*\}", first, css)
        return f"<style>{kept}</style>" if kept else ""
    return re.sub(r"<style>(.*?)</style>", once, fragment, flags=re.S)


def figure_fence_text(source: str, *, width: int = 80, ascii_artist=None) -> str:
    """🖥️ 同じ `dragowing-figure` フェンスを端末向けの文字の図にする（色なし・JSなし）。

    入口は `figure_fence_html` と同じ `figure_fence_spec` で、構築関数が検証と書式の正本。
    棒は █、系列は ▁▂▃▄▅▆▇█ の折れ線、行列と高さは濃淡 ░▒▓█（欠測は ·）、
    メーターは目盛りの上の ●、関係図は辺の一覧。概要の下には間引かない観測値を置く。
    ホストが既存の ascii_artist を渡した場合は表と幅調整を委譲する。追加 import はしない。
    """
    import unicodedata
    if type(width) is not int or not 24 <= width <= 240:
        raise ValueError("figure text width must be an integer in 24..240")
    record = _figure_record(source)
    spec = _figure_spec(record, "normal")
    kind, args = record["kind"], record["args"]

    if args.get("axes"):
        for key in ("x", "y"):
            args[key + "_title"] = _axis_title_text(spec["layout"], key)

    def cells(text):
        if ascii_artist is not None:
            return ascii_artist.display_width(text)
        return sum(0 if unicodedata.combining(c) or unicodedata.category(c) in ("Mn", "Me", "Cf")
                   else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)

    def pad(text, size):
        return text + " " * max(0, size - cells(text))

    def num(value):
        return "欠測" if value is None else str(value)

    def literal(value):
        # Preserve authored text without admitting terminal controls or bidi overrides.
        return "".join(json.dumps(c, ensure_ascii=True)[1:-1]
                       if unicodedata.category(c) in ("Cc", "Cf", "Cs", "Zl", "Zp") and c != "\u200d"
                       else c for c in str(value))

    table_lines: set[int] = set()

    def table(headers, rows):
        headers = tuple(map(literal, headers))
        rows = [tuple(literal(num(v)) for v in row) for row in rows]
        # 📏 fit is judged by the table ascii_artist draws: its top border is one cell per character
        drawn = ascii_artist.render_table(rows, headers=headers, style="single").splitlines() if ascii_artist is not None else []
        if drawn and len(drawn[0]) <= width:
            # The table owner's emoji-aware widths differ from display_width.
            # Do not rewrap its already-fitting rows with the box metric.
            table_lines.update(range(len(lines), len(lines) + len(drawn)))
            lines.extend(drawn)
        else:
            lines.append(" | ".join(headers))
            lines.extend(" | ".join(row) for row in rows)

    shades = " ░▒▓█"

    def shade(value, lo, hi):
        if value is None:
            return "·"
        return shades[1 + round(float((Fraction(value) - Fraction(lo)) / (Fraction(hi) - Fraction(lo))) * 3)] if hi > lo else shades[2]

    title = figure_fence_alt(spec)
    lines = ["📊 " + (title if title != "DRAgoWing figure" else kind)]
    data = spec["data"]
    if kind in ("bar", "stacked-bar"):
        horizontal = data[0].get("orientation") == "h"
        labels = [str(v) for v in (data[0]["y"] if horizontal else data[0]["x"])]
        series = [t["x"] if horizontal else t["y"] for t in data]
        texts = [t.get("text") or [num(v) for v in s] for t, s in zip(data, series)]
        names = [t.get("name") or "" for t in data]
        label_w = min(max((cells(label) for label in labels), default=0), width // 3)
        scale = max((abs(v) for s in series for v in s), default=0) or 1
        top = max((sum(abs(v / scale) for v in column) for column in zip(*series)), default=0) or 1
        room = max(4, width - label_w - 4 - max((cells(", ".join(map(str, column))) for column in zip(*texts)), default=0))
        marks = "█▓▒░" if kind == "stacked-bar" else "█"
        for row, label in enumerate(labels):
            parts = [marks[i % len(marks)] * round(abs(s[row] / scale) / top * room)
                     for i, s in enumerate(series)]
            if kind == "stacked-bar" and spec["layout"].get("barmode") == "group":
                # 📊 side by side: one row per series under the category, each scaled to the largest bar
                for i, s in enumerate(series):
                    bar = ("-" if s[row] < 0 else "") + marks[i % len(marks)] * round(abs(s[row] / scale) * room)
                    lines.append(f"{pad(label if not i else '', label_w)} │{bar} {html.unescape(str(texts[i][row]))}")
                continue
            if kind == "stacked-bar" and spec["layout"].get("barmode") == "relative":
                negative = "".join(part for part, s in zip(parts, series) if s[row] < 0)
                positive = "".join(part for part, s in zip(parts, series) if s[row] >= 0)
                bar = f"{negative}│{positive}"
            else:
                bar = ("-" if kind == "bar" and series[0][row] < 0 else "") + "".join(parts)
            values = ", ".join(html.unescape(str(t[row])) for t in texts)
            lines.append(f"{pad(label, label_w)} │{bar} {values}")
        if kind == "stacked-bar":
            legend = "  ".join(f"{marks[i % len(marks)]} {html.unescape(name)}" for i, name in enumerate(names))
            lines.append(f"凡例: {legend}" if legend.strip() else legend)
        elif name := (names[0] if names else ""):
            lines.append(f"凡例: {html.unescape(name)}")
        lines.append("実数値（表示書式による丸め前）")
        category = ((args.get("y_title") if horizontal else args.get("x_title")) or "項目")
        table([category, *[html.unescape(name) or f"系列{i+1}" for i, name in enumerate(names)]],
              [(label, *(s[row] for s in series)) for row, label in enumerate(labels)])
        if args.get("value_prefix") or args.get("value_suffix"):
            lines.append(f"表示単位: {args.get('value_prefix', '')}{{値}}{args.get('value_suffix', '')}")
    elif kind == "pie":
        trace = data[0]
        total = math.fsum(trace["values"])
        order = sorted(range(len(trace["values"])), key=trace["values"].__getitem__, reverse=True) \
            if trace["sort"] else range(len(trace["values"]))
        label_w = min(max(cells(label) for label in trace["labels"]), width // 3)
        room = max(4, width - label_w - 20)
        for i in order:
            share = trace["values"][i] / total
            lines.append(f"{pad(literal(trace['labels'][i]), label_w)} │{'█' * round(share * room)} {share:.1%}")
        table(["項目", "値"], [(label, value) for label, value in zip(trace["labels"], trace["values"])])
    elif kind == "gif-chain":
        axes, interval, readings = _chain_readings(spec)
        lines.extend([f"再生間隔 {interval} ms", f"x: {axes[0]}", f"y: {axes[1]}", "#0 が先頭"])
        for label, points in readings:
            lines.append(label)
            rows = [(f"#{n}", x, y) for n, (x, y) in enumerate(points)]
            if all(cells(f"{node} | {x} | {y}") <= width for node, x, y in rows):
                table(["#", "x", "y"], rows)
            else:
                for node, x, y in rows:
                    lines.append(node)
                    for key, value in (("x", x), ("y", y)):
                        if len(str(value)) + 3 <= width:
                            lines.append(f"{key}: {value}")
                        else:
                            lines.extend([key + ":", str(value)])
    elif kind in ("series", "multi-series", "gif-series"):
        ticks = "▁▂▃▄▅▆▇█"
        traces = [t for t in data if t.get("type") == "scatter"]
        values = [v for t in traces for v in t["y"] if type(v) in (int, float)]
        lo, hi = (min(values), max(values)) if values else (0, 0)
        name_w = min(max([cells(t.get("name") or "") for t in traces] + [0]), width // 4)
        room = width - name_w - 2
        for trace in traces:
            ys = trace["y"]
            step = max(1, ceil(len(ys) / room))
            picked = [ys[i] for i in range(0, len(ys), step)]
            line = "".join("·" if v is None else "?" if type(v) not in (int, float)
                           else ticks[round(float((Fraction(v) - Fraction(lo)) / (Fraction(hi) - Fraction(lo))) * 7)
                                      if hi > lo else 3] for v in picked)
            lines.append(f"{pad(trace.get('name') or '', name_w)} {line}".rstrip() if name_w else line)
            xs = trace["x"]
            if xs:
                lines.append(f"{' ' * (name_w + 1) if name_w else ''}x: {num(xs[0])} … {num(xs[-1])}")
        for axis in ("x", "y"):
            if args.get(axis + "_title"):
                lines.append(f"{axis}軸: {args[axis + '_title']}")
        if len(traces) > 1 and any(t.get("name") for t in traces):
            lines.append("凡例: " + " / ".join(
                (t.get("name") or f"系列{i + 1}") for i, t in enumerate(traces)))
        elif len(traces) == 1 and traces[0].get("name") and traces[0]["name"] != (args.get("y_title") or ""):
            lines.append(f"凡例: {traces[0]['name']}")
        lines.append(f"y: {num(lo)} … {num(hi)}" if values else "y: 数値観測なし")
        if args.get("equal_axes", False):
            # A plane is ordered by the supplied observations, not by x.
            # Repeated or reversed x coordinates are distinct positions.
            lines.append("観測値（入力順・間引きなし）")
            for i, trace in enumerate(traces):
                entry = args["series"][i] if kind == "multi-series" else args
                labels = entry.get("point_labels")
                lines.append(trace.get("name") or f"系列{i + 1}")
                table(["#", args.get("x_title") or "x", args.get("y_title") or "y", *(
                        ["点ラベル"] if labels is not None else [])],
                      [(j, x, y, *([labels[j]] if labels is not None else []))
                       for j, (x, y) in enumerate(zip(trace["x"], trace["y"], strict=True))])
        else:
            # 🎚️ One exact table, read like the page's scroll strip: one x per row, one column per series.
            # Nothing is sampled or rounded; a series with two points at one x shows both, in input order.
            xs = list(dict.fromkeys(v for t in traces for v in t["x"]))
            if spec["layout"]["xaxis"].get("type") != "category" and all(type(v) in (int, float) for v in xs):
                xs.sort()
            series_names = ([args.get("y_title") or traces[0].get("name") or "y"] if len(traces) == 1 else
                     [t.get("name") or f"系列{i + 1}" for i, t in enumerate(traces)])
            names, columns = [], []
            for i, trace in enumerate(traces):
                names.append(series_names[i])
                entry = args["series"][i] if kind == "multi-series" else args
                fields = [trace["y"]]
                if kind != "gif-series" and entry.get("point_labels") is not None:
                    fields.append(entry["point_labels"])
                    names.append("点ラベル" if len(traces) == 1 else series_names[i] + " 点ラベル")
                for field in fields:
                    at = {}
                    for x, value in zip(trace["x"], field):
                        at.setdefault(x, []).append(num(value))
                    columns.append(at)
            x_title = args.get("x_title") or "x"
            if cells(" | ".join([x_title, *names])) > width:
                marks = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
                keys = [marks[i] if i < len(marks) else f"#{i + 1}" for i in range(len(names))]
                legend = ""
                for entry in (f"{key} {name}" for key, name in zip(keys, names)):
                    if legend and cells(legend) + 2 + cells(entry) > width:
                        lines.append(legend)
                        legend = ""
                    legend = f"{legend}  {entry}" if legend else entry
                lines.append(legend)
                names = keys
            if xs:
                lines.append("観測値（x ごと・間引きなし）")
                table([x_title, *names], [(x, *(", ".join(c.get(x, ["·"])) for c in columns)) for x in xs])
        for axis in ("x", "y"):
            if args.get(axis + "_guides") is not None:
                lines.append(f"{axis} 基準: " + ", ".join(map(num, args[axis + "_guides"])))
        if kind == "gif-series":
            gif = spec["layout"]["meta"]["gif"]
            lines.append(f"静止表示: {gif['frames']} frames / {gif['delay_cs']} cs")
            lines.extend(literal(note) for note in _gif_highlight_notes(spec))
    elif kind == "clock":
        clock = spec["layout"]["meta"]["clock"]
        date, local = clock["local_time"].split("T", 1)
        lines = ["📊 " + (args.get("title") or "アナログ時計"), date, local]
        if clock["timezone"] is not None:
            lines.append(clock["timezone"])
    elif kind == "needle":
        lo, hi, value = args["lo"], args["hi"], args["value"]
        unit = args.get("unit") or ""
        room = width - cells(num(lo)) - cells(num(hi)) - 2
        at = round(float((Fraction(value) - Fraction(lo)) / (Fraction(hi) - Fraction(lo))) * max(0, room - 1))
        if room >= 1:
            lines.append(f"{num(lo)} {'─' * at}●{'─' * (room - 1 - at)} {num(hi)}")
        annotation = spec["layout"]["annotations"]
        shown = html.unescape(annotation[-1]["text"].removeprefix("<b>").removesuffix("</b>"))
        lines.append(shown)
        lines.append("目盛り: " + ", ".join(html.unescape(t["text"]) for t in annotation[:-1]))
        lines.append(f"実数値: {num(value)}{unit} ({num(lo)} … {num(hi)})")
    elif kind in ("matrix", "grid-height"):
        if kind == "matrix":
            trace = data[0]
            rows, columns, z = [str(v) for v in trace["y"]], [str(v) for v in trace["x"]], trace["z"]
        else:
            z = args["matrix"]
            rows, columns = [str(i) for i in range(len(z))], [str(j) for j in range(len(z[0]) if z else 0)]
        values = [v for row in z for v in row if v is not None]
        lo, hi = (min(values), max(values)) if values else (0, 0)
        row_w = max([cells(r) for r in rows] + [0])
        col_w = max([cells(c) for c in columns] + [1])
        lines.append(" " * (row_w + 1) + " ".join(pad(c, col_w) for c in columns))
        for label, row in zip(rows, z):
            lines.append(pad(label, row_w) + " " + " ".join(shade(v, lo, hi) * col_w for v in row))
        lines.append(f"{shades[1]} {num(lo)} … {shades[4]} {num(hi)}  · 欠測")
        for axis in ("x", "y"):
            if args.get(axis + "_title"):
                lines.append(f"{axis}軸: {args[axis + '_title']}")
        lines.append("セル値（行・列の入力順）")
        table([args.get("y_title") or "行", args.get("x_title") or "列", "値"],
              [(label, column, v) for label, row in zip(rows, z) for column, v in zip(columns, row)])
        if args.get("colorbar_title"):
            lines.append(f"色凡例: {args['colorbar_title']}")
        if args.get("color_range") is not None:
            lines.append("色範囲: " + " … ".join(map(num, args["color_range"])))
    elif kind == "graph":
        names = args.get("node_labels") or {}
        arrow = "→" if args.get("directed") else "─"
        relation = args.get("edge_labels") or [None] * len(args["edges"])
        label = lambda node: names.get(str(node), str(node))
        if args.get("layout") == "brain":
            lines.append("配置: 脳シルエット（静止）")
        if args.get("shell") is not None:
            shell = args["shell"]
            count = shell if type(shell) is int else len(shell)
            lines.append(f"殻: {count} 点（表示のみ）")
        lines.append("節点: " + ", ".join(label(n) for n in args["nodes"]))
        for (a, b, *_), name in zip(args["edges"], relation):
            lines.append(f"{label(a)} {arrow} {label(b)}" + (f" ({name})" if name else ""))
        for entry in args.get("legend") or ():   # 🏷️ no colour in a terminal: the colour's code stands for it
            lines.append(f"凡例: {entry['color'].lower()} {entry['label']}")
        if args.get("values") is not None or names or args.get("positions") is not None:
            lines.append("節点の記録（入力順）")
            headers = ["ID", "表示名"]
            if args.get("values") is not None:
                headers.append("値")
            if args.get("positions") is not None:
                headers.append("座標")
            rows = []
            for i, node in enumerate(args["nodes"]):
                row = [str(node), label(node)]
                if args.get("values") is not None:
                    row.append(args["values"][i])
                if args.get("positions") is not None:
                    row.append(", ".join(map(num, args["positions"][str(node)])))
                rows.append(row)
            table(headers, rows)
        for note in args.get("annotations") or ():
            lines.append(f"注記: {note['text']} ({note['x']}, {note['y']})")
        if args.get("steps"):
            lines.append("手順（スクロールで1つずつ進む順）")
            for i, step in enumerate(args["steps"], 1):
                targets = step["to"] if isinstance(step["to"], list) else [step["to"]]
                lines.append(f"{i}. {label(step['from'])} → {', '.join(label(t) for t in targets)}: {step['text']}")
    elif kind == "spatial":
        anchors = args.get("anchors") or {}
        if anchors:
            lines.append("基準点（入力順）")
            table(["ID", "座標"], [(name, ", ".join(map(num, coords))) for name, coords in anchors.items()])
        elements = args.get("elements") or ()
        if elements:
            lines.append("要素（描画座標・入力順）")
            axes = "xyz"[:args.get("dims", 2)]
            headers = ["#", *(args.get(axis + "_title") or axis for axis in axes)]
            # The figure already contains the provider's resolved/sampled paths.
            # Do not recalculate the geometry for the terminal projection.
            for idx, (el, trace) in enumerate(zip(elements, data), 1):
                ename = el.get("name") or f"{el['type']} {idx}"
                lines.append(f"- {ename} ({el['type']})")
                table(headers, ((i, *point) for i, point in enumerate(
                    zip(*(trace[axis] for axis in axes), strict=True))))
        if args.get("timeline"):
            # Use the same resolved coordinates and trace indices as Plotly.
            headers = ["観測", "系列", "#", *(args.get(axis + "_title") or axis for axis in axes)]
            rows = []
            for frame, step in zip(args["timeline"], spec["layout"]["sliders"][0]["steps"], strict=True):
                update, indices = step["args"]
                for offset, trace_index in enumerate(indices):
                    name = elements[trace_index]["name"]
                    rows.extend((frame["label"], name, i, *point) for i, point in enumerate(
                        zip(*(update[axis][offset] for axis in axes), strict=True)))
            table(headers, rows)
    elif kind not in ("bar", "stacked-bar"):
        # 📋 Recorded figures (regions, ranks, ranges, structures): every trace's values as the constructor placed them,
        # in its order. Nothing is sampled, rounded or rejudged; a break in a line (None) stays a 欠測 row.
        def plain(value):
            return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", str(value))).split())

        for index, trace in enumerate(data, 1):
            if trace.get("type") == "sankey":          # 🔀 every flow, by the names it was written with
                names, link = trace["meta"]["names"], trace["link"]
                table(["から", "へ", "値"], [(plain(names[a]), plain(names[b]), value)
                                          for a, b, value in zip(link["source"], link["target"], link["value"])])
                continue
            if trace.get("type") == "waterfall":       # 🪜 every step with its measure and the running total after it
                table(["項目", "区分", "値", "累計"],
                      [(plain(label), measure, "" if measure == "total" else value, total)
                       for label, measure, value, total in zip(trace["x"], trace["measure"], trace["y"], trace["meta"]["totals"])])
                continue
            axes = [axis for axis in "xyz" if isinstance(trace.get(axis), list)]
            if not axes:
                continue
            lines.append(plain(trace.get("name") or f"系列{index}"))
            if trace.get("type") == "heatmap":
                table(["行", "列", "値"], [(plain(row), plain(column), value)
                                         for row, values in zip(trace["y"], trace["z"]) for column, value in zip(trace["x"], values)])
                continue
            notes = trace.get("text") if isinstance(trace.get("text"), list) and len(trace["text"]) == len(trace[axes[0]]) else None
            columns = [trace[axis] for axis in axes] + ([[plain(note) for note in notes]] if notes else [])
            table([*axes, *(["ラベル"] if notes else [])],
                  [tuple(plain(v) if isinstance(v, str) else v for v in row) for row in zip(*columns)])
    if kind in ("bar", "stacked-bar"):
        for axis in ("x", "y"):
            if args.get(axis + "_title"):
                lines.append(f"{axis}軸: {args[axis + '_title']}")
    for note in args.get("annotations") or ():
        if kind != "graph":
            lines.append(f"注記: {note['text']} ({note['x']}, {note['y']})")
    lines = [literal(line) for line in lines]
    if ascii_artist is not None:
        # A wide label or a wide matrix is wrapped by the existing owner, not truncated.
        lines = [ascii_artist.generate_box(line, width=width, padding=0)
                 if index not in table_lines and cells(line) > width else line
                 for index, line in enumerate(lines)]
    return "\n".join(lines) + "\n"


def figure_block(spec: dict, div_id: str, *, spacing: str = "normal") -> str:
    payload = embed_json(spec if spacing == "normal" else figure_spacing(spec, spacing))
    attr = html.escape(div_id, quote=True)
    data_id = _js_string(div_id + "-data")
    initializer = _plotly_initializer(
        div_id, f"JSON.parse(document.getElementById({data_id}).textContent)",
        "{responsive:true,displaylogo:false}",
    )
    return (
        f'<div id="{attr}" class="figure"></div>\n'
        f'<script type="application/json" id="{attr}-data">{payload}</script>\n'
        f'<script>{initializer}</script>'
    )


def standalone(title: str, body: str, *, plotly: bool = False, embed: bool = False) -> str:
    """HTML 文書。plotly は軌跡と球団×年のページだけ。"""
    script = plotly_script_tags(embed=embed) + "\n" if plotly else ""
    return (
        "<!DOCTYPE html>\n"
        '<html lang="ja">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)}</title>\n"
        f"<style>{_STYLE}</style>\n"
        f"{script}"
        "</head>\n"
        "<body>\n"
        f"<h1>{html.escape(title)}</h1>\n"
        f"{body}\n"
        "</body>\n"
        "</html>\n"
    )


def _anchors(items: list[dict]) -> list[str]:
    used = set()
    anchors = []
    for index, item in enumerate(items, start=1):
        ident = str(item.get("id") or "")
        anchor = ident if _SAFE_ANCHOR.fullmatch(ident) else f"row-{index}"
        if anchor in used:
            anchor = f"row-{index}"
        while anchor in used:
            anchor = f"row-{index}-{len(anchors)}"
        used.add(anchor)
        anchors.append(anchor)
    return anchors


def _hold_against_rate(form):
    counts = _counts(form) if isinstance(form, dict) else None
    if counts is None:
        hold, against = "不明", "不明"
    else:
        n, held = counts
        hold, against = held, n - held
    if not isinstance(form, dict) or "rate" not in form:
        rate = "不明"
    else:
        rate = form.get("rate")
    return hold, against, rate


def _summary_table(items: list[dict], anchors: list[str]) -> str:
    headers = ["ID", "statement"]
    for _name, short in _SUMMARY_FORMS:
        headers.extend((f"{short} hold", f"{short} 反例", f"{short} rate"))
    rows = []
    for item, anchor in zip(items, anchors):
        ident = str(item.get("id") or "")
        cells = [_markdown_library().make_link(ident, f"#{anchor}"),
                 item["statement"] if isinstance(item.get("statement"), str) else ""]
        forms = _forms(item)
        for name, _short in _SUMMARY_FORMS:
            cells.extend(_hold_against_rate(forms.get(name)))
        rows.append(cells)
    return _table(headers, rows)


def _table(headers, rows) -> str:
    """報告値は1行のまま渡し、表の区切りとエスケープは markdown に任せる。"""
    def cells(row):
        return [md_inline(v).replace("\r", " ").replace("\n", " ") for v in row]
    return _markdown_library().table(cells(headers), map(cells, rows)).removesuffix("\n")


def _card_columns(cards: list[dict]) -> list[str]:
    return [key for key in _CARD_FIELDS if any(key in card for card in cards)]


def _example_table(cards: list[dict]) -> str:
    columns = _card_columns(cards)
    rows = [[card.get(key, "") for key in columns] for card in cards]
    return _table(columns, rows)


def _details_block(summary: str, body: str) -> str:
    return "\n".join(['<details markdown="1">', f"<summary>{html.escape(summary, quote=False)}</summary>", "", body, "", "</details>"])


def counterexamples_md(item: dict) -> str:
    """反例。元と対偶、逆と裏が同じ単位の並びなら 1 表にまとめる。"""
    forms = _forms(item)
    shown = set()
    blocks = [f"<p>{md_inline(_COUNTEREXAMPLE_ORDER)}</p>"]
    for left, right in COUNTEREXAMPLE_PAIR_LABELS:
        lf, rf = forms.get(left), forms.get(right)
        lc = [c for c in (lf.get("counterexamples") if isinstance(lf, dict) else None) or [] if isinstance(c, dict)]
        rc = [c for c in (rf.get("counterexamples") if isinstance(rf, dict) else None) or [] if isinstance(c, dict)]
        if not lc and not rc:
            continue
        if lc and rc and counterexample_lists_equal(lf, rf):
            note = f"{FORM_LABEL[left]} と {FORM_LABEL[right]} は同じ単位の並びである。"
            blocks.append(_details_block(f"{FORM_LABEL[left]} / {FORM_LABEL[right]}（{len(lc)} 行）", f"{note}\n\n{_example_table(lc)}"))
            shown.update({left, right})
        else:
            mismatch = bool(lc and rc)
            for name, cards in ((left, lc), (right, rc)):
                if not cards or name in shown:
                    continue
                summary = f"{FORM_LABEL[name]}（{len(cards)} 行）"
                if mismatch:
                    summary = f"{FORM_LABEL[name]}（不一致、{len(cards)} 行）"
                blocks.append(_details_block(summary, _example_table(cards)))
                shown.add(name)
    for name in FORM_ORDER:
        if name in shown:
            continue
        form = forms.get(name)
        cards = [c for c in (form.get("counterexamples") if isinstance(form, dict) else None) or [] if isinstance(c, dict)]
        if not cards:
            continue
        blocks.append(_details_block(f"{FORM_LABEL[name]}（{len(cards)} 行）", _example_table(cards)))
    return "\n\n".join(blocks[1:]) if len(blocks) > 1 else ""


def excluded_counterexamples_md(item: dict) -> str:
    cards = [c for c in item.get("excluded_counterexamples") or [] if isinstance(c, dict)]
    if not cards:
        return ""
    return "\n".join(
        [
            "### 除外した反例",
            "",
            _details_block(f"除外した反例（{len(cards)} 行）", _example_table(cards)),
        ]
    )


def held_out_md(item: dict) -> str:
    held = item.get("held_out")
    if not isinstance(held, dict):
        return ""
    lines = ["### held_out の再確認", ""]
    if "excluded_units" in held:
        lines.append(f"excluded_units: {md_inline(held['excluded_units'])}")
    for key in ("n", "hold", "rate", "verdict", "fisher_p", "sigma", "sigma_band", "p_above", "p_below"):
        if key in held:
            lines.append(f"{key}: {md_inline(held[key])}")
    cards = [c for c in held.get("counterexamples") or [] if isinstance(c, dict)]
    if cards:
        lines.extend(["", _details_block(f"held_out の反例（{len(cards)} 行）", _example_table(cards))])
    return "\n".join(lines)


def section_md(item: dict, anchor: str) -> str:
    ident = str(item.get("id") or "")
    label = registration_status(item)
    shown = ident if re.fullmatch(r"[A-Za-z0-9_-]+", ident) else md_inline(ident)
    parts = [f"## ［{label}］ {shown} {{#{anchor}}}", ""]
    if isinstance(item.get("statement"), str):
        parts.append(f"statement: {md_inline(item['statement'])}")
        parts.append("")
    parts.append("```")
    parts.append(render_logic(item))
    parts.append("```")
    parts.append("")
    parts.append(render_forms_table(item, heading=False))
    listed = counterexamples_md(item)
    if listed:
        parts.extend(["", listed])
    excluded = excluded_counterexamples_md(item)
    if excluded:
        parts.extend(["", excluded])
    held = held_out_md(item)
    if held:
        parts.extend(["", held])
    return "\n".join(parts)


def proposition_section(item: dict) -> str:
    anchor = _anchors([item])[0]
    return render_md(section_md(item, anchor))


def propositions_md(items: list[dict]) -> str:
    anchors = _anchors(items)
    parts = [_summary_table(items, anchors), "", _AFTER_SUMMARY.rstrip(), ""]
    for item, anchor in zip(items, anchors):
        parts.extend(["", section_md(item, anchor)])
    return "\n".join(parts)


def propositions_body(items: list[dict]) -> str:
    return render_md(propositions_md(items))


def overlap_md(overlap: dict) -> str:
    """領域の件数と単位。円は描かない。"""
    regions = _table(
        ["領域", "count"],
        [[region["name"], region["count"]] for region in overlap["regions"]],
    )
    conds = overlap["conditions"]
    columns = overlap["columns"]
    headers = ["unit", "team_name", "league", "season", "upper_half"]
    headers += [f"in:{cond['label']}" for cond in conds]
    headers += [f"value:{col}" for col in columns]
    rows = []
    for unit in overlap["units"]:
        values = [unit["unit"], unit["team_name"], unit["league"], unit["season"], unit["upper_half"]]
        values.extend(unit["in_set"])
        values.extend(unit["values"][col] for col in columns)
        rows.append(values)
    note = "件数は領域の整数である。円は描かない。単位は `team-season`。値は記録のまま。"
    return note + "\n\n" + regions + "\n\n" + _table(headers, rows)


def heatmap_note(spec: dict, column: str) -> str:
    z = spec["layout"]["meta"]["z"]
    finite = [value for row in z for value in row if isinstance(value, (int, float))]
    zmin = min(finite) if finite else None
    zmax = max(finite) if finite else None
    return (
        f"色は `{column}` の値（`sigma_band` ではない）。"
        f"zmin={exact_json(zmin)}, zmax={exact_json(zmax)}。"
        "マスの文字は A（`upper_half==true`）と B（`upper_half==false`）。"
    )


def overlap_note(grid: dict, breakdown: dict) -> str:
    n = len(grid["layout"]["meta"]["sets"])
    meta = breakdown["layout"]["meta"]
    other = "「その他」の中身はホバーに出る。" if meta["folded"] else ""
    return (
        f"集合は {n} 個（S1–S{n}、条件は凡例）。格子のマスは領域で、数は件数（丸めない）、色は件数（濃いほど多い）。"
        "枠は集合を示す。円は描かない。面積は件数と関係しない。"
        f"内訳は領域ごとの件数を `{md_inline(meta['by'])}` の値で分けたもので、色は値の昇順で割り当てる。{other}"
    )


def index_body(
    rows: list[dict], overlap: dict, column: str, team_order=(), by: str = "team", keep: tuple = ()
) -> tuple[str, dict]:
    trajectory = trajectory_figure(rows)
    heat = heatmap_figure(rows, column, team_order)
    venn = venn_figures(overlap, by, keep)
    source = (
        _INDEX_MD.replace("@@COLUMN@@", md_inline(column))
        .replace("@@TRAJECTORY@@", figure_block(trajectory, "trajectory"))
        .replace("@@HEATMAP@@", heatmap_note(heat, column) + "\n\n" + figure_block(heat, "heatmap"))
        .replace("@@OVERLAP_NOTE@@", overlap_note(venn["overlap_grid"], venn["overlap_breakdown"]))
        .replace("@@OVERLAP_GRID@@", figure_block(venn["overlap_grid"], "overlap_grid"))
        .replace("@@OVERLAP_BREAKDOWN@@", figure_block(venn["overlap_breakdown"], "overlap_breakdown"))
        .replace("@@OVERLAP@@", overlap_md(overlap))
    )
    return render_md(source), {"trajectory": trajectory, "heatmap": heat, **venn}


# ====================================================================================================
# 📝 研究レポート（集計の Plotly の図）
# DRAgoWing: render aggregate Plotly figures, without doing research statistics.
#
# render_report。使う側: reports/research.py、Aoi の research/gpt-r001-score-allocation/render_*.py、
# research_loop/feedback.py（research.build 経由）。Plotly.js の URL（3.6.0、SRI なし）は当時のまま。
# 文字は FONT（メイリオ先頭）。テンプレートの @@FONT@@ に入れる（_STYLE と同じ）。
# ====================================================================================================

PLOTLY_URL = 'https://cdn.plot.ly/plotly-3.6.0.min.js'


def render_report(spec):
    """Return a portable HTML report. Spec contains options and keyed figure frames."""
    if not spec['frames'] or spec['default'] not in spec['frames']:
        raise ValueError('Missing default frame')
    payload = json.dumps(spec, ensure_ascii=False, allow_nan=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return TEMPLATE.replace('@@TITLE@@', html.escape(spec['title'])).replace('@@URL@@', PLOTLY_URL).replace('@@DATA@@', payload)


TEMPLATE = '''<!doctype html>
<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>@@TITLE@@</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6fa;color:#182b43;font:16px/1.65 @@FONT@@}main{max-width:1180px;margin:auto;padding:32px 20px}h1{font-size:clamp(25px,4vw,38px);line-height:1.3}h2{font-size:20px}.eyebrow{color:#1669a5;font-weight:750;letter-spacing:.12em}.controls{display:flex;gap:24px;flex-wrap:wrap;padding:18px 0}select{font:inherit;padding:8px;border:1px solid #8193a9;border-radius:6px;background:white}section{background:white;padding:20px;margin:22px 0;border:1px solid #dce4ed;border-radius:12px}.plot{height:390px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:right;border-bottom:1px solid #ddd;padding:7px}th:first-child,td:first-child{text-align:left}.scroll{overflow-x:auto}details{margin-top:14px}summary{cursor:pointer;color:#176197}footer{font-size:13px;overflow-wrap:anywhere}.notice{border-left:4px solid #c08125;padding:10px 15px;background:#fff6e6}#status{font-weight:650}@media(max-width:600px){main{padding:20px 10px}section{padding:12px}.plot{height:380px}}
</style>
<main><div class="eyebrow">AOI / DRAgoWing</div><h1>@@TITLE@@</h1><p id="intro"></p><div class="controls" id="controls"></div><p id="status" aria-live="polite"></p><div class="notice" id="notes"></div><div id="panels"></div><footer id="provenance"></footer></main>
<script id="report-data" type="application/json">@@DATA@@</script>
<script src="@@URL@@"></script>
<script>
const spec=JSON.parse(document.getElementById('report-data').textContent);
const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n};
document.getElementById('intro').textContent=spec.intro;
document.getElementById('notes').textContent=spec.notes;
document.getElementById('provenance').textContent=spec.provenance;
const choices=[];
spec.controls.forEach((c,i)=>{const label=el('label',c.label+' '),s=el('select');s.id=c.id;c.options.forEach(o=>{const opt=el('option',o.label);opt.value=o.value;s.append(opt)});s.value=spec.default.split('|')[i];s.addEventListener('change',draw);label.append(s);document.getElementById('controls').append(label);choices.push(s)});
let generation=0;
async function draw(){
 const current=++generation;
 const key=choices.map(s=>s.value).join('|'),frame=spec.frames[key];
 document.getElementById('status').textContent=frame.caption;
 const host=document.getElementById('panels');host.querySelectorAll('.plot').forEach(p=>{if(window.Plotly)Plotly.purge(p)});host.replaceChildren();
 for(const p of frame.panels){if(current!==generation)return;const sec=el('section');sec.append(el('h2',p.title),el('p',p.note));const plot=el('div');plot.className='plot';sec.append(plot);
 const details=el('details'),summary=el('summary','数値と分母を表示');details.append(summary);const sc=el('div');sc.className='scroll';const table=el('table'),head=el('thead'),hr=el('tr');p.headers.forEach(h=>hr.append(el('th',h)));head.append(hr);table.append(head);const body=el('tbody');p.rows.forEach(r=>{const tr=el('tr');r.forEach(v=>tr.append(el('td',v)));body.append(tr)});table.append(body);sc.append(table);details.append(sc);sec.append(details);host.append(sec);
 if(window.Plotly){await Plotly.newPlot(plot,p.data,{margin:{l:60,r:20,t:20,b:85},legend:{orientation:'h',y:-.20},paper_bgcolor:'white',plot_bgcolor:'white',...p.layout,font:{family:'@@FONT@@',color:'#182b43',...(p.layout||{}).font}},{responsive:true,displaylogo:false});}else{plot.textContent='グラフを読み込めません。インターネット接続を確認してください。数値表は利用できます。';plot.style.height='auto'}
 }if(current===generation)window.reportReady=key;
}
draw();
</script></html>'''.replace('@@FONT@@', FONT)


# ====================================================================================================
# 🖥️ レポートを書く（python -m dragowing RESULTS）
# python -m dragowing RESULTS
#
# HTML を --out（省略時は新しい一時ディレクトリ）に書き、書いたものをリンクで1行ずつ表示する。
# 重なりは標準ライブラリの経路を使う。SVG は --svg で、static_svg が描く（Chrome なし）。
# ====================================================================================================

def write_svg(spec: dict, path: Path) -> None:
    """🖼️ 図の JSON を SVG に。描くのは static_svg（標準ライブラリ、Chrome なし）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(figure_svg(spec))


def team_order(text: str) -> tuple[str, ...]:
    codes = tuple(code.strip() for code in text.split(",") if code.strip())
    if len(codes) != len(set(codes)):
        raise ValueError("--team-order に同じ記号が2回ある")
    return codes


PALETTE = ('#440154', '#3B528B', '#21918C', '#5EC962', '#FDE725')


def heat_color(value, low, high, levels=0):
    """Viridis-like five-stop display scale; source value is never modified."""
    if value is None:
        return None
    if not all(type(v) in (int, float) and math.isfinite(v) for v in (value, low, high)) or low > high:
        raise ValueError('finite value and ordered range required')
    if type(levels) is not int or (levels != 0 and not 2 <= levels <= 256):
        raise ValueError('levels must be 0 (continuous) or 2..256')
    t = 0.5 if high == low else max(0, min(1, (value - low) / (high - low)))
    if levels:
        t = math.floor(t * (levels - 1) + 0.5) / (levels - 1)
    p = t * (len(PALETTE) - 1)
    i = min(len(PALETTE) - 2, int(p))
    a, b = (bytes.fromhex(c[1:]) for c in PALETTE[i:i + 2])
    return '#' + ''.join(f'{math.floor(x + (y-x)*(p-i) + 0.5):02X}' for x, y in zip(a, b))


def heatmap_scene(source):
    """Import a numeric matrix or ONE Plotly heatmap trace; row zero is at top.

    This imports data, not Plotly layout/axis rendering. Keep source metadata
    unchanged and detach editable values/labels, so editing the scene cannot
    modify the source research result. Null axes use positional labels.
    """
    if isinstance(source, list):
        trace = {'z': source}
    elif isinstance(source, dict) and isinstance(source.get('data'), list):
        traces = [t for t in source['data'] if isinstance(t, dict) and t.get('type') == 'heatmap']
        if len(traces) != 1:
            raise ValueError('exactly one heatmap trace required')
        trace = traces[0]
    else:
        trace = source
    if not isinstance(trace, dict):
        raise ValueError('matrix or heatmap object required')
    z = trace.get('z')
    # Enforce the renderer's total-cell budget before copying data.
    if (not isinstance(z, list) or not z or not isinstance(z[0], list)
            or len(z) * len(z[0]) > 4096):
        raise ValueError('rectangular matrix of 1..4096 cells required')
    z = _matrix_statistics().validate_numeric_matrix(z, allow_missing=True,
                                                      max_rows=4096, max_columns=4096)
    finite = [v for row in z for v in row if v is not None]
    def safe(v):
        if type(v) is int:
            return abs(v) <= 2**53-1
        return type(v) is float and math.isfinite(v) and (not v.is_integer() or abs(v) <= 2**53-1)
    if any(not safe(v) for v in finite):
        raise ValueError('finite JavaScript-safe numbers or null required')
    low, high = trace.get('zmin'), trace.get('zmax')
    low = min(finite, default=0) if low is None else low
    high = max(finite, default=1) if high is None else high
    if not safe(low) or not safe(high):
        raise ValueError('finite JavaScript-safe color range required')
    heat_color(low, low, high)
    x, y = trace.get('x'), trace.get('y')
    x = list(range(len(z[0]))) if x is None else x
    y = list(range(len(z))) if y is None else y
    if not isinstance(x, list) or not isinstance(y, list) or len(x) != len(z[0]) or len(y) != len(z):
        raise ValueError('axis label counts do not match matrix')
    return {'schema': 'ironmate-image-studio/1', 'width': 1280, 'height': 720, 'background': '#FFFFFF',
            'layers': [{'id': 'heatmap', 'kind': 'heatmap', 'name': 'Heatmap', 'x': 80, 'y': 90,
                        'w': 1120, 'h': 520, 'rotation': 0, 'opacity': 1,
                        'z': z, 'xlabels': deepcopy(x), 'ylabels': deepcopy(y),
                        'low': low, 'high': high, 'levels': 0, 'labels': True}], 'source': source}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="📈 記録された結果を HTML（と SVG）にする。判定はやり直さない。"
                    " --csv / --heatmap / --range-screen / --structure-graph / --ffss / --forms も使える。"
                    " RESULTS がディレクトリでなければ 🔢 HTML の要素を数える（ブラウザなし）。",
    )
    image = parser.add_mutually_exclusive_group()
    image.add_argument("--png-info", metavar="PNG", help="PNG/APNG の先頭画像とコマ数を JSON で標準出力。- は標準入力")
    image.add_argument("--png-diff", nargs=2, metavar=("BEFORE", "AFTER"),
                       help="同じ大きさの PNG の先頭画像を RGB 比較し、JSON で標準出力（alpha は無視）。- は片方だけ")
    image.add_argument("--png-reencode", metavar="PNG", help="静止 PNG を RGBA 画素として PNG に再符号化、バイナリ標準出力（メタデータは保存しない）")
    image.add_argument("--figure-svg", metavar="JSON_OR_TOON", help="図の JSON/TOON を既存 static_svg で SVG にし、バイナリ標準出力。- は標準入力")
    parser.add_argument("--csv", metavar="FILE", help="任意のXYZ列を3D表示。- は標準入力")
    parser.add_argument("--x", default="x", help="--csv の X 列名（既定 x）。--markdown では横軸の記録列")
    parser.add_argument("--y", default="y", help="--csv の Y 列名（既定 y）。--markdown では縦軸の記録列")
    parser.add_argument("--z", default="z", help="--csv の Z 列名（既定 z）")
    parser.add_argument("--point-label", help="--csv の点ラベル列")
    parser.add_argument("--tsv", action="store_true", help="--csv の区切りをタブにする")
    parser.add_argument("--range-screen", metavar="JSON", help="記録済み値域・候補判定のHTML。- は標準入力")
    parser.add_argument("--structure-graph", metavar="JSON", help="SSIS原子座標の回転可能な3D HTMLを標準出力へ。- は標準入力")
    parser.add_argument("--heatmap", metavar="JSON", help="行列またはPlotly JSONを編集用シーンとして標準出力に書く。- は標準入力")
    parser.add_argument("--to", choices=("json", "toon"), default="json",
                        help="🧾 標準出力のデータ（--heatmap のシーン・🔢 要素数・--markdown の図）: json か 📜 toon。入力の JSON は 📜 TOON でもよい")
    parser.add_argument("results", nargs="?",
                        help="📂 結果ディレクトリ。HTML レポートは season.jsonl、命題と --forms は propositions.jsonl または sets.jsonl。"
                             " 🔢 .html / .htm / .xhtml か - なら要素を数える。--tag だけで省略すると標準入力")
    parser.add_argument("--out", type=Path,
                        help="出力ディレクトリ。省略時は新しい一時ディレクトリ（--ffss は build/ffss）")
    parser.add_argument("--id", action="append", dest="ids",
                        help="命題 ID、または --markdown の実験 ID。RESULTS では繰り返せる。--forms は 1 つまで。"
                             " 省略すると全部。--markdown は 1 つ必須")
    parser.add_argument("--column", default="wins_vs_pythag", help="team × season の行列に置く数値列。既定は wins_vs_pythag")
    parser.add_argument(
        "--team-order",
        default="",
        help="team × season の行列で上から並べる team の記号（カンマ区切り）。例: d,g,s 。省略すると記号順",
    )
    parser.add_argument(
        "--cond",
        action="append",
        dest="conds",
        help="重なりの条件。col,op,値（JSON）。例: rd,>,0 。繰り返せる（upper_half==false を含めて 2〜8 個）。"
             " 省略すると if の先頭2件と upper_half==false",
    )
    parser.add_argument(
        "--breakdown",
        default="team",
        help="重なりの内訳を分ける列。team、team_name、league、season、upper_half のどれか。既定は team",
    )
    parser.add_argument(
        "--breakdown-keep",
        action="append",
        default=[],
        help="内訳で「その他」にまとめず別の色で残す値。繰り返せる。例: d（件数にかかわらず残す）",
    )
    parser.add_argument("--svg", action="store_true",
                        help="🖼️ RESULTS の図の SVG も書く（static_svg、Chrome なし）。既定では HTML だけ。"
                             " --ffss は既定で SVG を書き、--no-svg で HTML だけ")
    parser.add_argument(
        "--embed",
        action="store_true",
        help="Plotly.js を HTML に埋め込む（RESULTS の index.html、--csv、--range-screen、--structure-graph）。"
             " 既定は CDN。propositions.html は Plotly を使わない",
    )
    parser.add_argument("--forms", action="store_true",
                        help="🧾 HTML の代わりに四つの形の 2×2 を文字で出す（propositions.jsonl または sets.jsonl。--id は 1 つまで）")
    parser.add_argument("--tag", action="append", default=[], help="🔢 数えるタグを絞る。繰り返せる")
    parser.add_argument("--ffss", type=Path, metavar="RECORDS",
                        help="📊 FFSS の --jsonl の記録から ffss.html と svg/F<NN>_*.svg を書く（Chrome なし）")
    parser.add_argument("--markdown", action="store_true",
                        help="📜 --ffss と単一 --id、記録列 --x と --y: 記録の系列をリッチMarkdownとして標準出力へ。"
                             " --out と --no-svg は使えない")
    parser.add_argument("--no-svg", action="store_true", help="📊 --ffss で HTML だけ")
    return parser


def read_json_or_toon(name: str):
    """📜 --heatmap / --range-screen / --structure-graph の入力は JSON でも TOON でも（Ironmate の parse_json_or_toon）。- は標準入力。"""
    return _json_structure().parse_json_or_toon(sys.stdin.read() if name == "-" else Path(name).read_bytes())


def _print_data(value, to: str) -> None:
    """🧾 標準出力のデータ: JSON（既定）か 📜 TOON（Ironmate の dump_toon、読み戻せないものは ValueError）。"""
    if to == "toon":
        sys.stdout.write(_json_structure().dump_toon(value))
    else:
        print(json.dumps(value, ensure_ascii=False, allow_nan=False))


def _write_reports(args) -> int:
    items, present = load_items(args.results)
    season_path = Path(args.results) / "season.jsonl"
    rows = read_rows(season_path)
    chosen = select_items(items, present, args.ids)
    conds = finalize_conditions([parse_cond(text) for text in args.conds] if args.conds else None, items, rows)
    overlap = _overlap_from_rows(rows, conds)
    index_html, index_figures = index_body(
        rows, overlap, args.column, team_order(args.team_order), args.breakdown, tuple(args.breakdown_keep)
    )
    prop_html = propositions_body(chosen)
    out = args.out or Path(tempfile.mkdtemp(prefix="dragowing-"))
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(
        standalone("DRAgoWing", index_html, plotly=True, embed=args.embed), encoding="utf-8"
    )
    (out / "propositions.html").write_text(standalone("命題の一覧", prop_html), encoding="utf-8")
    print("📦 markdown.py（vendor/markdown）")
    for name, note in (("index.html", f"📊 {', '.join(index_figures)}"), ("propositions.html", f"🧾 {len(chosen)}")):
        print(f"📄 {(out / name).resolve().as_uri()} {(out / name).stat().st_size} B · {note}")
    if args.svg:
        for name, fig in index_figures.items():
            write_svg(fig, out / "svg" / f"{name}.svg")
        print(f"🖼️ {(out / 'svg').resolve().as_uri()} {len(index_figures)} svg")
    return 0


def _image_cli(args, parser):
    if any((args.results is not None, args.csv is not None, args.range_screen is not None,
            args.structure_graph is not None, args.heatmap is not None, args.ffss is not None,
            args.out is not None, args.svg, args.no_svg, args.forms, args.markdown, args.embed,
            args.tag, args.ids, args.to != "json")):
        parser.error("PNG/SVG image operations cannot be combined with report options (write to stdout)")
    def read_png(name):
        return png().Image.open(sys.stdin.buffer.read() if name == "-" else Path(name))
    try:
        if args.figure_svg is not None:
            spec = read_json_or_toon(args.figure_svg)
            if not isinstance(spec, dict) or not isinstance(spec.get("data"), list):
                raise ValueError("--figure-svg expects figure data (a list of traces)")
            sys.stdout.buffer.write(figure_svg(spec))
        elif args.png_info is not None:
            image = read_png(args.png_info)
            _print_data({"width": image.width, "height": image.height, "mode": image.mode,
                         "frames": image.n_frames}, "json")
        elif args.png_diff is not None:
            if args.png_diff.count("-") > 1:
                parser.error("--png-diff reads stdin at most once")
            before, after = (read_png(name) for name in args.png_diff)
            _print_data(png().diff_metrics(before, after), "json")
        else:
            image = read_png(args.png_reencode)
            if image.n_frames != 1 or "loop" in image.info:
                raise ValueError("--png-reencode accepts a static PNG, not APNG")
            sys.stdout.buffer.write(png().encode_png(image.convert("RGBA")))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ImportError) as exc:
        parser.exit(1, f"Cannot process PNG/SVG: {exc}\n")
    return 0


def main(argv=None) -> int:
    """📈 RESULTS → HTML（--svg で SVG）、🧾 --forms、📊 --ffss RECORDS、🔢 HTML ファイル（か標準入力）の要素数。"""
    parser = build_parser()
    args = parser.parse_args(argv)
    if any(value is not None for value in (args.png_info, args.png_diff, args.png_reencode, args.figure_svg)):
        return _image_cli(args, parser)
    counting = args.results == "-" or (
        args.results is not None and Path(args.results).suffix.lower() in (".html", ".htm", ".xhtml")
    ) or (args.results is None and bool(args.tag))
    if args.to != "json" and not args.markdown and (args.heatmap is None and not counting or any((
            args.csv, args.range_screen, args.structure_graph, args.ffss))):
        parser.error("--to toon は --heatmap・🔢 要素数・--markdown だけ")
    if args.markdown:
        if args.ffss is None or not args.ids or len(args.ids) != 1 or args.out is not None or args.no_svg:
            parser.error("--markdown requires --ffss, exactly one --id, and no --out or --no-svg")
        if any((args.csv, args.range_screen, args.structure_graph, args.heatmap, args.results)):
            parser.error("--markdown accepts only FFSS records")
        try:
            sys.stdout.write(ffss_series_markdown(read_ffss(args.ffss), args.ids[0], x=args.x, y=args.y, to=args.to))
        except (OSError, ValueError, KeyError) as exc:
            parser.exit(1, f"Cannot render FFSS Markdown: {exc}\n")
        return 0
    if args.csv is not None:
        try:
            raw = sys.stdin.read() if args.csv == "-" else Path(args.csv).read_text(encoding="utf-8-sig")
            figure = xyz_figure(raw, (args.x, args.y, args.z), delimiter="\t" if args.tsv else ",", label=args.point_label)
            print(standalone("XYZ", figure_block(figure, "xyz"), plotly=True, embed=args.embed))
        except (ValueError, OSError) as exc:
            parser.exit(1, f"Cannot draw XYZ: {exc}\n")
        return 0
    if args.range_screen is not None:
        try:
            figure = range_screen_figure(read_json_or_toon(args.range_screen))
            print(standalone("値域と候補", figure_block(figure, "range-screen"), plotly=True, embed=args.embed))
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
            parser.exit(1, f"Cannot draw range screening: {exc}\n")
        return 0
    if args.structure_graph is not None:
        try:
            figure = structure_figure(read_json_or_toon(args.structure_graph))
            print(standalone("分子の原子座標", figure_block(figure, "structure"), plotly=True, embed=args.embed))
        except (ValueError, KeyError, TypeError, AttributeError, RuntimeError, OSError) as exc:
            parser.exit(1, f"Cannot draw structure graph: {exc}\n")
        return 0
    if args.heatmap is not None:
        try:
            _print_data(heatmap_scene(read_json_or_toon(args.heatmap)), args.to)
        except (ValueError, OSError) as exc:
            parser.exit(1, f"{exc}\n")
        return 0
    if args.ffss is not None:
        try:
            written = write_ffss(args.ffss, args.out or Path("build/ffss"), svg=not args.no_svg)
        except (OSError, ValueError, KeyError) as exc:
            parser.exit(1, f"Cannot draw FFSS records: {exc}\n")
        for path in written:
            print(f"{'🖼️' if path.suffix == '.svg' else '📄'} {path.resolve().as_uri()} {path.stat().st_size} B")
        return 0
    if counting:
        try:
            html_text = sys.stdin.read() if args.results in (None, "-") else Path(args.results).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            parser.exit(1, f"Cannot read HTML: {exc}\n")
        _print_data(dict(sorted(count_elements(html_text, tuple(tag.lower() for tag in args.tag)).items())), args.to)
        return 0
    if args.results is None:
        parser.error("RESULTS が必要です（🔢 HTML を数えるなら PAGE.html か -、📊 FFSS は --ffss）")
    args.results = Path(args.results)
    try:
        if args.forms:
            if args.ids and len(args.ids) > 1:
                parser.error("--forms の --id は 1 つまで")
            print(forms_text(args.results, args.ids[0] if args.ids else None))
            return 0
        return _write_reports(args)
    except (FileNotFoundError, ValueError, TypeError, ModuleNotFoundError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
