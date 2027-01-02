"""Regression tests for Rich Markdown science notes in docs/."""

import base64
import json
import random
import math
import re
import struct
from pathlib import Path

import markdown as md
import pytest

from tools import rich_markdown

ROOT = Path(__file__).resolve().parents[1]
SITE_READ = __import__('runpy').run_path(str(ROOT / 'tools/rich_markdown.py'))['read']   # 📄 a page of docs/site.md
FIGURES = ("ascii-figure", "dragowing-figure", "toon")


def unmarked(html):
    """🖍️ The same HTML without the marks a unit carries (the span or tspan around it, the SI note after it): what was drawn."""
    return re.sub(r'<small class="md-unit-si">.*?</small>', '', re.sub(r'<(span class="md-unit"|tspan font-weight="bold")>(.*?)</(?:span|tspan)>', r'\2', html))


def test_every_preset_note_draws_its_figures_without_scripts_and_its_links_resolve() -> None:
    """📚 One check over the catalog, not one test per note: each figure fence is drawn (a TOON fence is named, so a
    typo leaves a code block), the page has no <script>, and each link into this repository points at a file in it."""
    documents = dict(rich_markdown.preset_documents())
    documents.update({path: rich_markdown.read(path) for path, _ in rich_markdown.simulation_entries()})
    for path, text in documents.items():          # 🧲 the handbook as shown: its examples gathered
        html = rich_markdown.render_fragment(text, build_time={}, raw_html=True)
        assert not any(f"language-{fence}" in html for fence in FIGURES), path
        assert "<script" not in html, path
        if path in {note for note, _ in rich_markdown.simulation_entries()}:
            drawn = re.sub(r"<(style|script)\b.*?</\1>", "", html, flags=re.S)
            visible = re.sub(r"<[^>]+>", "", drawn)
            assert not re.search(r"\$[^$\n]+\$", visible), path   # 💲 文中の $...$ は Ironmate のインライン MathML になる。読めずに残ったものはここで落ちる
            assert "`" not in visible, path          # [`path`](url) はリンク文字のバッククォートが残る
        if path.endswith(".md") and path != "docs/site-pages.md":
            assert "```mathml" not in text, path          # 数式はキーなしの toon か math: の TOON。MathML フェンスは手引きの記法例だけ
        for target in re.findall(r"\]\(https://github\.com/myon-bioinformatics/myon-bioinformatics\.github\.io/blob/main/([^)\s#]+)", text):
            assert (ROOT / target).is_file(), (path, target)


def test_not_found_page_reads_the_same_manuscript_and_canonical_services(tmp_path):
    from scripts import project_pages
    from pswlib import page

    site = project_pages._site_url().rstrip('/') + '/'
    expected = page.render_document(
        title='404 · myon-bioinformatics', stylesheets=(site + 'tools/vendor/pswb/css/core.css',),
        trusted_html=f'<main class="ui-page"><h1>🧭 404</h1><p><a class="ui-button" href="{site}">🏠 Home</a> '
                     f'<a class="ui-button" href="{site}tools/">🧰 Tools</a></p></main>').encode('utf-8')
    assert project_pages.not_found_page() == expected

    (tmp_path / 'docs').mkdir()
    manuscript = (ROOT / 'docs/site.md').read_text(encoding='utf-8')
    source = tmp_path / 'docs/site.md'
    changed = manuscript.replace('🏠 Home,pages', '"戻る <Home>",pages', 1)
    source.write_text(changed, encoding='utf-8')
    (tmp_path / 'docs/front-profile-projects.toon').write_bytes((ROOT / 'docs/front-profile-projects.toon').read_bytes())
    (tmp_path / 'services.json').write_bytes((ROOT / 'services.json').read_bytes())
    output = project_pages.not_found_page(tmp_path)
    assert '戻る &lt;Home&gt;'.encode() in output
    assert f'href="{site}"'.encode() in output
    assert f'href="{site}tools/"'.encode() in output
    for bad in ('tools', 'https://example.net/', '../'):
        source.write_text(changed.replace('"戻る <Home>",pages', '"戻る <Home>",' + bad, 1), encoding='utf-8')
        with pytest.raises(ValueError, match='not_found links'):
            project_pages.not_found_page(tmp_path)



def test_site_pages_names_only_the_reviewed_native_front_pointer(monkeypatch):
    rich = rich_markdown
    front = ("# トップ\n\n"
             "```toon\nprofile_source: docs/front-profile-projects.toon\n```\n\n"
             "```toon\nprojects_source: docs/front-profile-projects.toon\nproject_labels[1]{name,label}:\n  Demo,Demo\n```\n\n"
             "```toon\nprofile_source: docs/unreviewed.toon\n```\n\n"
             "```toon\nprojects_source: docs/front-profile-projects.toon\nother: true\n```\n")
    monkeypatch.setattr(rich, "_site_written", lambda: (front, []))
    monkeypatch.setattr(rich, "read", lambda _: front)
    text = rich.site_pages([])
    for key in ("profile", "projects"):
        marker = f"> 📄 `{key}`：サイトが表や一覧に描くデータ（原本：`docs/front-profile-projects.toon`）"
        assert text.count(marker) == 1
        assert f"> 📄 `{key}_source`：サイトが表や一覧に描くデータ（原稿にそのまま）" in text
    assert "docs/unreviewed.toon" not in text


def test_site_pages_reuses_only_identical_small_fence_classifications_within_one_request(monkeypatch):
    from collections import Counter
    rich = rich_markdown
    good = "```toon\nmath:\n  frac[2]: x,2\n```\n"
    bad = "```toon\nunknown: x\n```\n"
    app = "```toon\napp: test\n```\n"
    large = "```toon\nunknown: " + "x" * 65536 + "\n```\n"
    code = "```text\nordinary code\n```\n"
    front = "# トップ\n\n" + good + bad + app
    documents = {rich.SITE: front, f"{rich.SITE}#one": "# 一\n\n" + good + bad + large + code,
                 f"{rich.SITE}#two": "# 二\n\n" + app + good + large + code}
    monkeypatch.setattr(rich, "_site_written", lambda: (front, [{"id": "one"}, {"id": "two"}]))
    monkeypatch.setattr(rich, "read", documents.__getitem__)
    calls = Counter()
    actual = rich.render_fragment

    def observe(fence, **options):
        assert options == {"build_time": {}}
        calls[fence.rstrip()] += 1
        return actual(fence, **options)

    monkeypatch.setattr(rich, "render_fragment", observe)
    from errlib.vital_monitor import WorkObservation, validate_work_receipt
    work = WorkObservation()
    with rich.observe_site_classification(work):
        result = rich.site_pages([])
    first = work.receipt()
    validate_work_receipt(first)
    row, = first['operations']
    assert (row['calls'], row['unique_inputs'], row['repeat_calls']) == (5, 4, 1)
    assert result.count(good.rstrip()) == 3
    assert result.count("> 📄 `unknown`：サイトが表や一覧に描くデータ（原稿にそのまま）") == 4
    assert result.count("> 🧰 `app: test`：ここで道具が動きます（サイトの画面）") == 2
    assert result.count(code.rstrip()) == 2
    assert calls == Counter({good.rstrip(): 1, bad.rstrip(): 1, app.rstrip(): 1, large.rstrip(): 2})
    assert result.count("原稿：") == 3
    # A second invocation revalidates every distinct fence; no stale result
    # persists across requests or a change in provider behavior.
    calls.clear()
    with rich.observe_site_classification(work):
        assert rich.site_pages([]) == result
    assert calls == Counter({good.rstrip(): 1, bad.rstrip(): 1, app.rstrip(): 1, large.rstrip(): 2})
    accumulated = work.receipt()
    validate_work_receipt(accumulated)
    row, = accumulated['operations']
    assert (row['calls'], row['unique_inputs'], row['repeat_calls']) == (10, 4, 6)
    # Editing/out-of-stage work is not observed, and no source fence is retained.
    assert rich.site_pages([]) == result and work.receipt() == accumulated
    assert 'unknown: ' not in json.dumps(accumulated) and 'frac[2]' not in json.dumps(accumulated)


def test_stage_classification_nested_boundaries_exclude_child_duration(monkeypatch):
    from errlib.vital_monitor import WorkObservation, validate_work_receipt
    rich = rich_markdown
    text = "# トップ\n\n```toon\nmath:\n  frac[2]: x,2\n```\n"
    monkeypatch.setattr(rich, '_site_written', lambda: (text, []))
    monkeypatch.setattr(rich, 'read', lambda path: text)
    ticks = iter((0, 10, 20, 40))
    monkeypatch.setattr(rich, 'perf_counter_ns', lambda: next(ticks))
    nested = False

    def render(*args, **kwargs):
        nonlocal nested
        if not nested:
            nested = True
            rich.site_pages([])
        return '<p>rendered</p>'

    monkeypatch.setattr(rich, 'render_fragment', render)
    work = WorkObservation()
    with rich.observe_site_classification(work):
        rich.site_pages([])
    receipt = work.receipt()
    validate_work_receipt(receipt)
    row, = receipt['operations']
    assert (row['calls'], row['unique_inputs'], row['repeat_calls']) == (2, 1, 1)
    assert (row['exclusive_ns'], row['repeat_exclusive_ns']) == (40, 30)


def test_preset_documents_projects_only_the_requested_catalogue_manuscript(monkeypatch):
    rich = rich_markdown
    source = rich.read(rich.SOURCE)
    expected = rich.gathered_markdown(source, rich.catalog_notes())
    actual = rich.gathered_markdown
    calls = []

    def gather(text, notes):
        calls.append(text)
        return actual(text, notes)

    monkeypatch.setattr(rich, "gathered_markdown", gather)
    assert rich.preset_documents(paths=(rich.SOURCE,)) == {rich.SOURCE: expected}
    assert calls == [source]  # neither a site-pages expansion nor another note is rendered
    with pytest.raises(ValueError, match="unknown Markdown preset"):
        rich.preset_documents(paths=("docs/not-in-catalogue.md",))
    assert calls == [source]


def test_science_rich_markdown_docs_render_with_condition_tables_and_figures() -> None:
    for name, expect_table in (
        ("heat-pump.md", False),
        ("fluidized-filter.md", True),
        ("stacked-spring.md", True),
        ("bottleneck-queue.md", True),
        ("semicircular-rail.md", True),
    ):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        html = rich_markdown.render_fragment(text, build_time={}, raw_html=True)
        assert "dragowing-figure" in html, name
        assert "```mathml" not in text, name
        if name == "heat-pump.md":
            assert html.count('data-equation-review="verified"') == 2 and html.count('data-example="true"') == 4
            assert "5°C" not in html and "65°C" not in html
        else:
            assert re.search(r"^```toon\n(?!\w[\w-]*[:\[{])[^\n]+\n```$", text, re.M), name        # ➗ a formula is one line, with no key
        assert "<math" in html, name
        assert 'class="ui-params"' not in html, name                     # 🗑 no sliders: the values are a TOON table
        if rich_markdown.toon_values(text, "calculation"):                # 🧮 results worked out at build: no value of them is written by hand
            assert "| 条件 | 値 |" not in text and "| 代表値 | 値 |" not in text and html.count("<table") == 1 and "❌" not in html and not _headline(text)[0], name
        elif expect_table:                                                # 🧮 conditions: a table; results: stat tiles, written once
            assert "| 条件 | 値 |" in text and "| 代表値 | 値 |" not in text and html.count("<table") >= 1, name
            stats, bars = _headline(text)
            assert len(stats) == 4 and html.count('class="ui-card ui-stat"') == 4 and "language-toon" not in html, name
            assert html.count("<progress ") == len(bars) and all(stats[label] == f"{value}%" for label, value in bars.items()), name
            shown = rich_markdown.render_terminal(text, color=False, width=80)
            assert all(label in shown and value in shown for label, value in stats.items()), name


def _headline(text):
    """🔢 A note's headline results, read from its one ``blocks`` fence with ``stats`` by the TOON codec: the ``stats`` tiles (name → value as
    written) and the ``progress`` bars (label → value out of 100). A bar repeats a tile's percentage, so the two are held equal."""
    fences = [blocks for body in rich_markdown.TOON_FENCE.findall(text) if body.startswith("blocks[")
              for blocks in [rich_markdown._toon().parse_toon(body)["blocks"]] if any(block["type"] == "stats" for block in blocks)]
    if not fences:
        return {}, {}
    blocks, = fences
    (tiles,) = (block["items"] for block in blocks if block["type"] == "stats")
    bars = [block for block in blocks if block["type"] == "progress"]
    assert all(type(bar["value"]) is int and bar["maximum"] == 100 for bar in bars)
    return {name: value for name, value, *_ in tiles}, {bar["label"]: bar["value"] for bar in bars}


def _switched(text):
    """🔘 A note's one ``switch`` and the rows of its list while on and while off."""
    block, = (block for body in rich_markdown.TOON_FENCE.findall(text) if "type: switch" in body
              for block in rich_markdown._toon().parse_toon(body)["blocks"])
    return block, block["blocks"][0]["items"], block["off"][0]["items"]


def _aoi(expression, **given):
    """📐 Aoi's own answer (the pinned ``vendor/unitcalc.py``), in the unit after ``->``: a wrong unit is refused there."""
    from fractions import Fraction
    answer = rich_markdown._equation_unitcalc().answer(expression.format_map(given))
    assert answer["ok"], (expression, answer)
    return float(Fraction(answer["mid"]))


def test_a_formula_is_drawn_with_the_structure_it_is_computed_with():
    """🎲 One spelling, two readers: what Ironmate draws, put back on one line, is the same quantity to Aoi's unitcalc as what was typed.
    Fractions, negative powers in every spelling, signs, ×10ⁿ and units; a spelling one of them refuses is refused by both."""
    from ironlib.mathml import formula_line, mathml_text
    unitcalc, rng = rich_markdown._equation_unitcalc(), random.Random(20261227)
    small, low = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"), str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")

    def number(units):
        a, b, n = rng.randint(1, 9), rng.randint(1, 99), rng.randint(-3, 3)
        shown = rng.choice((str(a), f"{a}.{rng.randint(0, 99):02d}", f"{a}e{n}", f"{a}×10^{n}", f"{a}.5×10{str(n).translate(small)}", f"{a},{rng.randint(0, 999):03d}",
                            *((whole + rng.choice((*"½⅓⅞", f"{str(b).translate(small)}/{str(rng.randint(b + 1, 999)).translate(low)}")) + ten) for whole, ten in (("", ""), (str(a), ""), (f"{a},024", f"×10^{n}")))))
        return shown + (rng.choice(("", ' "s"', ' "m"^2', ' "kg"/"m"^3', '"m"*"s"^-2')) if units else "")

    def expression(depth, units):
        if not depth or rng.random() < .15:
            return number(units)
        one, kind = expression(depth - 1, units), rng.random()
        if kind < .55:
            return one + rng.choice(("*", " / ", "/", "×", "·", "÷") if units else ("*", "/", " + ", "-", "×", "÷", "−")) + expression(depth - 1, units)
        if kind < .65:
            return rng.choice(("(%s)", "-%s")) % one
        power = rng.randint(-3, 3)
        return f"({one})" + rng.choice((f"^{power}", f"^({power})", f"**{power}", str(power).translate(small), f"^-({abs(power)}/1)"))

    def quantity(line):
        try:
            value = unitcalc.evaluate(line.replace('"', ""), unitcalc.Reg())[0]
        except unitcalc.CalcError as error:   # a zero below, or a value past the calculator's size
            return type(error)
        return value.m, value.d

    said = 0
    for turn in range(1200):
        source = expression(rng.randint(1, 4), turn % 2)
        drawn = mathml_text(formula_line(source, rich_markdown.is_unit))
        assert quantity(source) == quantity(drawn), (source, drawn)
        said += isinstance(quantity(source), tuple)
    assert said > 1100
    for refused in ("2^3^2", "1/", "2^", "1.2.3", "2 ½", "½2", "½½", "2.5½", "½,000", "½e3", "(2)½", "10²½", "2 ¹/₇", "10²¹/₇", "(2)¹/₇", "2.5¹/₇", "2⁻¹/₇", "¹/₇2"):
        with pytest.raises(ValueError):
            formula_line(refused)
        assert isinstance(quantity(refused), type), refused


def _as_shown(shown, value):
    """Whether ``shown`` is ``value`` to the last digit written."""
    return abs(float(shown) - value) <= .5 * 10 ** -len(str(shown).partition(".")[2]) + 1e-9


def test_simulation_notes_print_what_aoi_calculates_from_their_conditions() -> None:
    """🧮 The notes' printed values and plotted points against Aoi's unit calculation. A key that names a ``stats`` tile is read
    from that tile (``_headline``), one that names a row of the note's ``calculation`` from the table drawn, any other is the text
    before the number. ``{name}`` is the note's own 条件 cell or symbol of its ``calculation``,
    ``{x}`` a plotted point's x, ``{e}`` Napier's number (Aoi has no exponential, so e^(-t/τ) is a rational power of it)."""
    e = "2.718281828459045"
    half = "pi*sqrt(({1物体の質量})/({ばね定数}))"                                        # half a period
    ratio = "sqrt(3)*sqrt(1-4*({重力加速度})*({半径})/(%s)^2)"
    power, loss = "1000 W", "(1000 W/({v} V))^2*2 Ω"
    notes = {
        "stacked-spring": ({
            "分離後の単振動の周期": f"2*{half} -> s", "分離の初速": f"({{重力加速度}})*{half} -> m/s",
            # pressed by d, the pair passes the natural length at v_sep: ½kd² = 2mgd + ½(2m)v_sep²
            "自然長から押し縮める量": "2*({1物体の質量})*({重力加速度})/({ばね定数})*(1+sqrt(1+pi^2/2)) -> m",
        }, f"({{重力加速度}})*({half}*({{x}} s)-({{x}} s)^2/2) -> m", 5),                 # the first of the two flights
        "semicircular-rail": ({
            "下端からの飛距離": "({下端での初速})*sqrt(2*({半径})/({重力加速度})) -> m",
            "上端からの飛距離": "sqrt(({下端での初速})^2-4*({重力加速度})*({半径}))*sqrt(6*({半径})/({重力加速度})) -> m",
            "飛距離の比": ratio % "{下端での初速}", "√3 ≈ ": "sqrt(3)",
            "上端まで接触を保つ初速の下限": "sqrt(5*({重力加速度})*({半径})) -> m/s"}, ratio % "{x} m/s", None),
        "bottleneck-queue": ({"滞留台数": "({流入車両}-{ボトルネック通過上限})*14 s",
                              "通過率": "100*({ボトルネック通過上限})/({流入車両})"}, "({流入車両}-{ボトルネック通過上限})*({x} s)", None),
        "fluidized-filter": ({"硝化効率": "100*7.36/10"}, "7.36*{x}", None),
        "nephron-filtration": ({"残りは": "180 L*(1-99/100) -> L"}, None, None),
        "first-order-relaxation": ({"1/e ≈ ": f"100/{e}", "倍で、約 ": f"100 µC/{e} -> µC", "約 36.8・": f"100 µC*{e}^(-1/2) -> µC",
                                    "・60.7・": f"100 µC*{e}^(-1/4) -> µC"}, None, None),
    }
    # ⚡ the switch's two voltages: the current, the loss and what arrives
    ac = (ROOT / "docs/ac-transmission.md").read_text(encoding="utf-8")
    switch, *states = _switched(ac)
    assert switch["note"] == f"P = {power}・R = 2 Ω"
    for rows, volts in zip(states, ("1000", "100"), strict=True):
        voltage, *results = (row["value"].split(" ") for row in rows)
        assert voltage == [volts, "V"]
        for (number, unit), expression in zip(results, ("1000 W/({v} V)", loss, f"{power}-{loss}"), strict=True):
            assert _as_shown(number, _aoi(f"{expression} -> {unit}".replace("{v}", volts))), (volts, number, unit)
    for note, (printed, curve, count) in notes.items():
        text = (ROOT / "docs" / f"{note}.md").read_text(encoding="utf-8")
        cells = {name: value.replace(" 台", "") for name, value in re.findall(r"^\| ([^|]+) \| ([^|]+) \|$", text, re.M)}
        stats, _ = _headline(text)
        for value in rich_markdown.toon_values(text, "calculation"):       # 🧮 its conditions, and its answers as drawn
            cells |= {row["label"]: f"{row['value']} {row['unit']}" for row in value["symbols"]}
            stats |= {label: answer for label, answer in re.findall(r"^\|[^|]*\| ([^|]+) \| `[^|]*` \| [=≈] ([^|]+) \|", rich_markdown.calculation_markdown(value), re.M)}
        for before, expression in printed.items():
            shown = (re.match(r"(\d+(?:\.\d+)?)", stats[before]) if before in stats
                     else re.search(re.escape(before) + r"(\d+(?:\.\d+)?)", text))
            assert shown and _as_shown(shown[1], _aoi(expression, **cells)), (note, before)
        if curve:
            chart, = rich_markdown.toon_values(text, "series")
            for x, y in list(zip(chart["x"], chart["y"], strict=True))[:count]:
                digits = max(len(str(value).partition(".")[2]) for value in chart["y"])
                assert _as_shown(f"{y:.{digits}f}", _aoi(curve, x=x, **cells)), (note, x)
    # 🕰️ the pendulum's table: cos θ is √3/2 at 30° and √2/2 at 45° (θ₀ = 90°), each cell a multiple of m v₀
    text = (ROOT / "docs/pendulum-wall.md").read_text(encoding="utf-8")
    for angle, cosine in (("30", "(sqrt(3)/2)"), ("45", "(sqrt(2)/2)")):
        row, = re.findall(rf"^\| θ = {angle}° \| (.+) \|$", text, re.M)
        written = [re.sub(r"√(\d)", r"*sqrt(\1)", cell.removesuffix(" m v₀")).replace("/*", "/") for cell in row.split(" | ")]
        expected = [f"1/(2*{cosine}*{cosine})", f"2/{cosine}", f"2*sqrt(1-{cosine}^2)/{cosine}"]
        assert [_aoi(cell) for cell in written] == pytest.approx([_aoi(expression) for expression in expected], abs=1e-12), angle
    # 💧 mixing with τ = 3, and the same curve three later (all delayed) or half of each
    chart, = (fence for fence in rich_markdown.TOON_FENCE.findall((ROOT / "docs/nephron-filtration.md").read_text(encoding="utf-8"))
              if "multi-series" in fence)
    mixed, halved, delayed = (series["y"] for series in rich_markdown._toon().parse_toon(chart)["multi-series"]["series"])
    assert all(_as_shown(f"{y:.3f}", _aoi(f"100*(1-{e}^(-{t}/3))")) for t, y in enumerate(mixed))
    assert delayed == [0, 0, 0, *mixed[:-3]] and halved == pytest.approx([(a + b) / 2 for a, b in zip(mixed, delayed)], abs=1e-3)
    # 🔋 Nernst's RT/2F is a voltage (F = N_A·e), 📏 ℓθ″ and gθ - a are both accelerations
    assert _aoi("R_gas*298.15 K/(2*N_A*1.602176634e-19 C) -> mV") == pytest.approx(12.8463, abs=1e-4)
    _aoi("1 m*1 rad/s^2 - (9.8 m/s^2*1 rad - 1 m/s^2) -> m/s^2")


def _estimates():
    """🪄 推定・推移工房's topics, by id, each with its ``estimate:`` fence."""
    from scripts import pocket_lab as lab
    return lab, {topic["id"]: topic["spec"] for topic in lab.topics()}


def _drawn_conditions(spec, rng):
    """⚙️ One set of conditions a reader could give: each quantity on its own step, anywhere in its range."""
    return {row["name"]: row["min"] + row["step"] * rng.randint(0, round((row["max"] - row["min"]) / row["step"])) for row in spec["params"]}


def test_the_workshops_steps_have_the_units_and_values_aoi_calculates() -> None:
    """📐 Project arithmetic and supported functions with actual units to Aoi; compare with the existing SSIS/FFSS replay values.
    Counts (人・個・滴・世代…) are plain numbers; days and years use their canonical Aoi units.
    Unprojected rows are accounted for by reason rather than counted as numeric checks."""
    import ast
    lab, specs = _estimates()
    signs = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Pow: "^"}
    checked, required, remaining = {}, set(), {}
    functions = {"ln", "log10", "exp", "sin", "cos"}

    def measure(value, unit):
        unit = re.sub(r"^1/(.+)", r"/\1", unit or "")
        for said, plain in (("人/人", ""), ("ターン", ""), ("世代目", ""), ("世代", ""), ("回目", ""), ("滴/mL", "/mL"), ("滴/min", "/min"), ("s/滴", "s"), ("1/匹", ""), ("/匹", ""), ("年", "yr"), ("日", "d"), ("MΩ", "Mohm"),
                            *((count, "") for count in "人個匹回滴")):
            unit = unit.replace(said, plain)
        if unit == "%":
            return f"({value!r}/100)"
        if "ohm" in unit:
            return f"({value * 1e6!r} ohm)"
        return f"({value!r}{unit if unit.startswith('/') else ' ' + unit})" if unit else f"({value!r})"

    def in_unit(expression, unit):
        goal = measure(1, unit)[1:-1]
        to = "" if goal in ("1", "1/100") else f" -> {goal[2:]}^-1" if goal.startswith("1/") else " -> " + goal.split(" ", 1)[1]
        return _aoi(expression + to) * (100 if goal == "1/100" else 1e-6 if "ohm" in goal else 1)

    for topic, spec in specs.items():
        names, run = lab.worked(spec)
        lines = {ast.unparse(lab._tree(line["key"])): line["unit"] for line in spec["lines"]}
        rows = {row["name"]: row for row in [*spec["params"], *spec["values"]]}

        def degree_factors(node):
            # Count declared-degree factors only in a product of signed,
            # dimensionless numbers/names and angles. Other units/operations
            # are not rewritten by the explicit radians conversion below.
            if isinstance(node, ast.Constant):
                return 0 if type(node.value) in (int, float) and not node.kind else None
            if isinstance(node, ast.Name):
                if node.id == "pi":
                    return 0
                unit = rows.get(node.id, {}).get("unit")
                return 1 if unit == "°" else 0 if unit == "" else None
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
                return degree_factors(node.operand)
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
                a, b = degree_factors(node.left), degree_factors(node.right)
                return a + b if a is not None and b is not None else None
            return None

        def said(node):
            if isinstance(node, ast.Constant):
                return measure(node.value, node.kind)
            if isinstance(node, ast.Name):
                return "pi" if node.id == "pi" else measure(names[node.id], rows[node.id].get("unit"))
            if isinstance(node, ast.BinOp):
                # Numeric authored degrees are converted with angle*pi/180;
                # the Aoi value already carries the registered degree unit.
                if (isinstance(node.op, ast.Div) and isinstance(node.right, ast.Constant)
                        and node.right.value == 180 and not node.right.kind
                        and isinstance(node.left, ast.BinOp) and isinstance(node.left.op, ast.Mult)
                        and isinstance(node.left.right, ast.Name) and node.left.right.id == "pi"
                        and degree_factors(node.left.left) == 1):
                    return said(node.left.left)
                return f"({said(node.left)}{signs[type(node.op)]}{said(node.right)})"
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
                return f"(-{said(node.operand)})"
            if isinstance(node, ast.Call) and node.func.id in functions | {"sqrt"}:
                return f"{node.func.id}({said(node.args[0])})"
            if isinstance(node, ast.Call) and node.func.id == "log_ratio_over_diff":
                # Cross-check the existing stable SSIS divided difference at
                # these declared rates; keep the provider's limiting algorithm.
                left, right = [said(arg) for arg in node.args]
                a, b = [lab.number(ast.unparse(arg), names) for arg in node.args]
                if a == b:
                    agreement = rich_markdown._equation_unitcalc().answer(f"{left} = {right}")
                    if agreement["ok"] and agreement["equal"] is True:
                        return f"(1/{left})"
                return f"(ln({left}/{right})/({left}-{right}))"
            if isinstance(node, ast.Call) and node.func.id in {"at", "last", "first", "peak", "trough", "when_peak", "crossing"}:
                # Read the real FFSS/SSIS trajectory through Run.read; only
                # declared line/axis units can be attached to that observation.
                args = [ast.unparse(arg) for arg in node.args]
                if args[0] not in lines:
                    raise LookupError("undeclared observation unit")
                # A missing x-unit is the authored dimensionless axis, as in
                # pocket_lab.csv_text; do not drop its trajectory verification.
                x_unit, line_unit = spec["x"].get("unit", ""), lines[args[0]]
                if node.func.id in {"at", "crossing"}:
                    target_unit = x_unit if node.func.id == "at" else line_unit
                    target = in_unit(said(node.args[1]), target_unit)
                    assert target == pytest.approx(lab.number(args[1], names), rel=1e-9, abs=1e-12)
                observed = run.read(node.func.id, args, names)
                assert math.isfinite(observed), (topic, node.func.id, args)
                return measure(observed, x_unit if node.func.id in {"when_peak", "crossing"} else line_unit)
            raise LookupError(node.func.id if isinstance(node, ast.Call) else type(node).__name__)
        for row in spec["values"]:
            unit, tree = row.get("unit", ""), lab._tree(row["formula"])
            units = [unit, *(rows[node.id].get("unit", "") for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id in rows)]
            if any(isinstance(node, ast.Call) and node.func.id in functions for node in ast.walk(tree)):
                required.add((topic, row["name"]))
            reason = ("empirical medical model" if topic == "creatinine-clearance"
                      else "affine temperature" if "℃" in units
                      else "financial convention" if topic == "interest"
                      else "literal definition" if isinstance(tree, ast.Constant)
                      else None)
            if reason:
                remaining[(topic, row["name"])] = reason
                continue
            try:
                expression = said(tree)
            except LookupError as error:
                remaining[(topic, row["name"])] = str(error)
                continue
            got = in_unit(expression, unit)
            assert got == pytest.approx(names[row["name"]], rel=1e-9, abs=1e-12), (topic, row["name"], expression)
            checked.setdefault(topic, []).append(row["name"])
    finished = {(topic, name) for topic, names in checked.items() for name in names}
    # Keep the established cohort, the later three physical models, and
    # the separate symbolic frame/queue example independently accounted for.
    new_topics = {"magsafe", "central-force", "brunelleschi-dome"}
    frame_topics = {"frame-queue-overflow"}
    original_topics = set(specs) - new_topics - frame_topics
    old_finished = {row for row in finished if row[0] in original_topics}
    old_required = {row for row in required if row[0] in original_topics}
    old_remaining = {row for row in remaining if row[0] in original_topics}
    assert len(original_topics) == 35 and sum(len(specs[k]["values"]) for k in original_topics) == 138
    assert len(old_finished) == 118 and len(old_required) == 17 and old_required <= old_finished
    assert len({k for k, _ in old_finished}) == 33 and len(old_remaining) == 20
    assert new_topics <= set(specs) and sum(len(specs[k]["values"]) for k in new_topics) == 15
    new_finished = {row for row in finished if row[0] in new_topics}
    new_remaining = {row: reason for row, reason in remaining.items() if row[0] in new_topics}
    assert len(new_finished) == 5, (new_finished, new_remaining)
    # The overlay readings (gap/result) belong to the FFS simulators,
    # not to Aoi arithmetic; central-force is now wholly simulator-read.
    assert new_remaining == {("magsafe", "θ_w"): "literal definition",
                             ("central-force", "誤差"): "gap",
                             ("central-force", "収束比"): "result",
                             ("central-force", "エネルギー誤差"): "result",
                             ("central-force", "角運動量誤差"): "result",
                             ("brunelleschi-dome", "反転角"): "literal definition",
                             ("brunelleschi-dome", "推力"): "abs",
                             ("brunelleschi-dome", "T"): "dome_ring_tension",
                             ("brunelleschi-dome", "誤差"): "gap",
                             ("brunelleschi-dome", "収束比"): "result"}
    assert frame_topics <= set(specs) and len(specs["frame-queue-overflow"]["values"]) == 3
    assert {row for row in finished if row[0] in frame_topics} == {
        ("frame-queue-overflow", "margin"), ("frame-queue-overflow", "t")}
    assert {row: reason for row, reason in remaining.items() if row[0] in frame_topics} == {
        ("frame-queue-overflow", "spill"): "max"}
    # The new thrust combines sin and abs; its independent check below handles abs.
    assert required - finished == {("brunelleschi-dome", "推力")}
    assert len(finished) + len(remaining) == sum(len(spec["values"]) for spec in specs.values())
    # These rows are not claimed to be Aoi-validated: the result fields belong
    # to the simulator; the other three calls are not Aoi calculator functions.
    assert set(remaining.values()) <= {"empirical medical model", "affine temperature", "financial convention",
                                      "literal definition", "result", "gap", "abs", "max", "floor", "dome_ring_tension"}, remaining


def test_error_overlays_match_closed_form_and_provider_observations() -> None:
    """Use the pinned FFSS samples, independently evaluated closed forms and the existing UI projection."""
    import csv
    from io import StringIO
    from fluidlib.central_force_error_sim import simulate_central_force_error
    from fluidlib.dome_membrane_error_sim import simulate_dome_membrane_error

    lab, specs = _estimates()
    central = specs["central-force"]
    for n in (2, 3):
        for speed in range(7, 19):
            v = speed / 20
            names, run = lab.worked(central, {"n": n, "v": v})
            provider = simulate_central_force_error(duration_s=1, steps=1000,
                                                    exponent=n, v_perp0_mps=v, sample_count=41)
            assert run.rows == provider["samples"]
            assert run.results["outcome"] == "completed" and run.results["exact_undefined_sample_count"] == 0
            assert run.rows[0]["numeric_radius_m"] == run.rows[0]["exact_radius_m"] == 1
            previous = -1
            for row in run.rows:
                theta = math.radians(row["theta_deg"])
                assert theta > previous
                previous = theta
                u = (1/v**2 + (1 - 1/v**2)*math.cos(theta) if n == 2
                     else math.cosh(math.sqrt(1/v**2 - 1)*theta))
                assert row["exact_radius_m"] == pytest.approx(1/u, rel=1e-12)
            assert names["誤差"] == provider["max_radius_error_m"] < 1e-5
            assert 3.9 < names["収束比"] == provider["convergence_ratio"] < 4.1
            assert names["エネルギー誤差"] == provider["max_energy_error_j_per_kg"] < 2e-4
            assert names["角運動量誤差"] == provider["max_angular_momentum_error_m2_s"] < 1e-12

    dome = specs["brunelleschi-dome"]
    for radius in (5, 21, 40):
        for angle in (0, 51.8, 90):
            names, run = lab.worked(dome, {"R": radius, "φ": angle, "w": 8})
            provider = simulate_dome_membrane_error(rings=24, radius_m=radius, springing_angle_deg=90)
            assert run.rows == provider["samples"]
            assert len(run.rows) == 25 and provider["hoop_bracket_contains_exact"] is True
            for row in run.rows:
                phi = math.radians(row["angle_deg"])
                assert row["exact_cap_weight_normalised"] == pytest.approx(radius*(1-math.cos(phi)), abs=1e-12)
            assert names["誤差"] == provider["max_cap_weight_error"] < .011
            assert 3.9 < names["収束比"] == provider["convergence_ratio"] < 4.1
            phi = math.radians(angle)
            assert names["推力"] == pytest.approx(radius*8*math.cos(phi)/(1+math.cos(phi)))
            if angle == 90:
                assert abs(names["推力"]) < 1e-12

    for spec, given, before, expected_traces in (
        (central, {"n": 2}, {"n": 3}, (4, 2, 4, 6)),
        (dome, {"φ": 90}, {"φ": 51.8}, (4, 4)),
    ):
        names, run = lab.worked(spec, given)
        result = lab.evaluate(spec, given, before)
        assert "—" not in result["html"]
        json.dumps(result, allow_nan=False)
        assert tuple(len(item["figure"]["data"]) for item in result["figures"]) == expected_traces
        for item in result["figures"]:
            traces = item["figure"]["data"]
            assert sum(trace["line"]["dash"] == "dot" for trace in traces) == len(traces)//2
            for trace in traces:
                assert len(trace["x"]) == len(trace["y"]) and all(x is not None for x in trace["y"])
        if spec is central:
            gap_figure, orbit_figure = (item["figure"] for item in result["figures"][1:3])
            assert gap_figure["data"][-1]["y"] == lab._short(run.column("radius_error_m*1000000", names))
            assert _aoi("1 m -> µm") == pytest.approx(1_000_000)
            assert orbit_figure["layout"]["yaxis"]["scaleanchor"] == "x"
            assert orbit_figure["layout"]["yaxis"]["scaleratio"] == 1
            assert orbit_figure["layout"]["xaxis"]["constrain"] == "domain"
            previous_names, previous_run = lab.worked(spec, before)
            for traces, had, one in ((orbit_figure["data"][:2], previous_names, previous_run),
                                      (orbit_figure["data"][2:], names, run)):
                for trace, prefix in zip(traces, ("numeric", "exact"), strict=True):
                    assert trace["x"] == lab._short(one.column(prefix + "_x_m", had))
                    assert trace["y"] == lab._short(one.column(prefix + "_y_m", had))
        rows = list(csv.reader(StringIO(lab.csv_text(spec, given))))
        assert len(rows) == len(run.rows) + 1
        assert [[float(cell) for cell in row] for row in rows[1:]] == [
            list(row) for row in zip(*(run.column(column["key"], names) for column in [spec["x"], *spec["lines"]]), strict=True)]


def test_central_force_auxiliary_uses_canonical_energy_and_turning_points() -> None:
    """A second sample grid feeds one existing figure, not the primary orbit CSV."""
    from ssislib.central_force_effective_potential_reference import (
        central_force_effective_potential, central_force_effective_potential_curve,
    )
    lab, specs = _estimates()
    spec = specs["central-force"]
    aux = spec["auxiliary"]
    original = {key: value for key, value in spec.items() if key != "auxiliary"}
    for n in (2, 3):
        for speed in range(7, 19):
            given = {"n": n, "v": speed / 20}
            names, run = lab.worked(spec, given)
            result = lab.evaluate(spec, given)
            legacy = lab.evaluate(original, given)
            assert result["figures"][:3] == legacy["figures"]
            assert result["html"] == legacy["html"]
            assert lab.csv_text(spec, given) == lab.csv_text(original, given)
            assert len(result["figures"]) == 4
            args = {key: lab.number(value[1:], names, run) if isinstance(value, str) and value.startswith("=") else value
                    for key, value in aux["args"].items()}
            expected = central_force_effective_potential_curve(**args)
            potential, energy, markers = result["figures"][-1]["figure"]["data"]
            assert potential["x"] == energy["x"] == lab._short([row["r_m"] for row in expected["samples"]])
            assert potential["y"] == lab._short([row["effective_potential_j_per_kg"] for row in expected["samples"]])
            assert energy["y"] == lab._short([row["energy_j_per_kg"] for row in expected["samples"]])
            assert markers["mode"] == "markers" and markers["x"] == expected["turning_radii_m"]
            assert len(markers["x"]) == (2 if n == 2 else 1)
            assert markers["y"] == [run.results["initial_energy_j_per_kg"]] * len(markers["x"])
            assert all(args["r_min_m"] <= r <= args["r_max_m"] for r in markers["x"])
            for r, e in zip(markers["x"], markers["y"], strict=True):
                assert central_force_effective_potential(r, exponent=n, h_m2_s=names["v"])["effective_potential_j_per_kg"] == pytest.approx(e, abs=1e-12)
    given, before = {"n": 2, "v": .35}, {"n": 3, "v": .9}
    traces = lab.evaluate(spec, given, before)["figures"][-1]["figure"]["data"]
    previous = lab.evaluate(spec, before)["figures"][-1]["figure"]["data"]
    current = lab.evaluate(spec, given)["figures"][-1]["figure"]["data"]
    assert [row["line"]["dash"] for row in traces] == ["dot"] * 3 + ["solid"] * 3
    for actual, expected in zip(traces, previous + current, strict=True):
        assert (actual["x"], actual["y"], actual["mode"]) == (expected["x"], expected["y"], expected["mode"])
    names, run = lab.worked(spec)
    for bad in ({**aux, "provider": "not_registered"}, {**aux, "series": []}):
        with pytest.raises(ValueError, match="auxiliary needs"):
            lab.line_figures({**spec, "auxiliary": bad}, names, run)


def test_grouped_phase_axes_keep_coordinates_and_reject_incompatible_scale() -> None:
    lab, specs = _estimates()
    spec = specs["central-force"]
    names, run = lab.worked(spec)
    for phase in ({**spec["phase"], "series": []},
                  {**spec["phase"], "y": {"label": "時間", "unit": "s"}}):
        with pytest.raises(ValueError, match="phase needs a series"):
            lab.line_figures({**spec, "phase": phase}, names, run)
    # The same generic grouping accepts different units when not asked to force equal spacing.
    phase = {**spec["phase"], "equal": False, "y": {"label": "時間", "unit": "s"}}
    phase["series"] = [{"across": "numeric_x_m", "up": "time_s", "label": "位置と時刻"}]
    figure = lab.line_figures({**spec, "phase": phase}, names, run)[2]["figure"]
    assert "scaleanchor" not in figure["layout"]["yaxis"]
    assert figure["data"][0]["x"] == lab._short(run.column("numeric_x_m", names))
    assert figure["data"][0]["y"] == lab._short(run.column("time_s", names))


def test_new_angle_topics_assumptions_and_remaining_values() -> None:
    """Separate the new three models' defaults and literals; no hardware or historic validation."""
    from fluidlib.magsafe_sim import simulate_magsafe_snap

    lab, specs = _estimates()
    names, run = lab.worked(specs["magsafe"])
    # The manuscript's 25° is a model assumption, not a measured capture width.
    assert _aoi(f"{names['θ_w']} ° -> rad") == pytest.approx(math.radians(25))
    # FFSS uses degrees in its public input/output and radians internally. Its
    # cosine angular potential differs from the manuscript's Gaussian model.
    observed = simulate_magsafe_snap(duration_s=0, steps=1, x0_mm=0, y0_mm=0,
                                    theta0_deg=20, angular_strength=4, sample_count=2)["observations"][0]
    assert observed["theta_deg"] == pytest.approx(20)
    assert observed["torque"] == pytest.approx(-4 * math.sin(math.radians(20)))
    # For the authored Gaussian U, -dU/dθ is energy per dimensionless radian,
    # hence mJ = mN·m. Evaluate one angle conversion, then compare with its result.
    torque = _aoi(f"-2*{names['B']} mJ*({names['θ']} °)/({names['θ_w']} °)^2*"
                  f"exp(-({names['θ']} °/({names['θ_w']} °))^2) -> mN*m")
    assert names["τ"] == pytest.approx(torque, rel=1e-9)
    names, run = lab.worked(specs["brunelleschi-dome"])
    # cos φ solves c²+c-1=0. The manuscript states the rounded angle.
    reversal = math.degrees(math.acos((math.sqrt(5) - 1) / 2))
    assert names["反転角"] == pytest.approx(reversal, abs=.01)
    thrust = _aoi(f"sqrt(({names['Nφ']} kN/m)^2)*cos({names['φ']} °) -> kN/m")
    assert names["推力"] == pytest.approx(thrust, rel=1e-9)
    for topic, tolerance in (("magsafe", 1e-12), ("central-force", 1e-5), ("brunelleschi-dome", .011)):
        spec = specs[topic]
        names, run = lab.worked(spec)
        assert abs(lab.number(spec["check"]["formula"], names, run)) <= tolerance


def test_dome_continuous_ring_tension_uses_ssis_and_preserves_cap_overlays() -> None:
    """The continuous ring's force is neither a fitted discrete H nor measured chain capacity."""
    from ssislib.spherical_dome_membrane_reference import spherical_dome_membrane_from_surface_load

    lab, specs = _estimates()
    spec = specs["brunelleschi-dome"]
    prior = {**spec, "values": [row for row in spec["values"] if row["name"] != "T"]}
    assert next(row["unit"] for row in spec["values"] if row["name"] == "T") == "kN"
    for radius in (5, 21, 40):
        for load in (1, 8, 20):
            for angle in (0, 30, 51.8, 60, 80, 90):
                given = {"R": radius, "w": load, "φ": angle}
                names, run = lab.worked(spec, given)
                old_names, old_run = lab.worked(prior, given)
                canonical = spherical_dome_membrane_from_surface_load(
                    math.radians(angle), radius_m=radius,
                    surface_load_newtons_per_square_meter=load*1000)
                expected = _aoi(f"-({names['Nφ']} kN/m)*cos({angle} °)*{radius} m*sin({angle} °) -> kN")
                assert names["T"] == pytest.approx(canonical["ring_tension_n"]/1000, rel=1e-12, abs=1e-10)
                assert names["T"] == pytest.approx(expected, rel=1e-9, abs=1e-10)
                if angle in (0, 90):
                    assert abs(names["T"]) < 1e-10
                assert {key: val for key, val in names.items() if key != "T"} == old_names
                assert run.rows == old_run.rows
                assert lab.csv_text(spec, given) == lab.csv_text(prior, given)
                assert lab.evaluate(spec, given)["figures"] == lab.evaluate(prior, given)["figures"]
    assert "連続リング張力（膜理論）" in lab.evaluate(spec)["html"]
    source = lab.python_sources()["ssislib/spherical_dome_membrane_reference.py"]
    assert source == (ROOT / "vendor/ssislib/spherical_dome_membrane_reference.py").read_text(encoding="utf-8")


def test_frame_queue_arithmetic_keeps_every_authored_observation() -> None:
    """The fourth added topic is symbolic arithmetic, not a hardware/video reproduction."""
    from fractions import Fraction

    lab, specs = _estimates()
    spec = specs["frame-queue-overflow"]
    names, run = lab.worked(spec)
    assert (names["L"], names["C"], names["F"], names["fps"]) == (86, 63, 3416, 60.0988)
    assert (names["spill"], names["margin"]) == (23, -23)
    assert names["t"] == pytest.approx(float(Fraction(3416) / Fraction("60.0988")), rel=1e-12)
    assert names["t"] == pytest.approx(_aoi("3416/(60.0988 Hz) -> s"), rel=1e-12)
    assert len(run.rows) == 161
    for row, load in zip(run.rows, range(161), strict=True):
        difference = load - 63
        assert (row["L"], row["spill"], row["margin"]) == (
            load, difference if difference > 0 else 0, -difference)
    for capacity in (1, 63, 160):
        for load in {0, capacity - 1, capacity, min(160, capacity + 1), 160}:
            values, sweep = lab.worked(spec, {"C": capacity, "L": load})
            difference = load - capacity
            assert values["spill"] == (difference if difference > 0 else 0)
            assert values["margin"] == -difference
            assert lab.number(spec["check"]["formula"], values, sweep) == 0
    # Scope stays limited to the written toy model and its arithmetic.
    topic = next(topic for topic in lab.topics() if topic["id"] == spec["id"])
    assert "実機での再現も未照合" in topic["prose"]


def test_remaining_estimate_rows_have_separate_numeric_evidence() -> None:
    """Default-only arithmetic/observations: this is not clinical, financial or empirical validation."""
    from fractions import Fraction
    from fluidlib.brusselator_sim import simulate_brusselator

    lab, specs = _estimates()
    defaults = {key: lab.worked(specs[key]) for key in (
        "heat", "double-pendulum", "beat", "brusselator", "neuron", "creatinine-clearance",
        "forest", "planet-temperature", "altitude", "queue", "brown", "nursery-staff", "interest"
    )}

    def agrees(topic, row, expression):
        assert defaults[topic][0][row] == pytest.approx(_aoi(expression), rel=1e-9, abs=1e-12)

    # Literal constants are only checked as declared units, not as measured physical quantities.
    agrees("heat", "L", "32 cm -> cm")
    agrees("double-pendulum", "g", "9.8 m/s^2 -> m/s^2")
    agrees("beat", "fb", "sqrt((440 Hz - 444 Hz)^2) -> Hz")

    # Cockcroft–Gault: arithmetic for the manuscript's own empirical coefficients only.
    # Numerical inputs in the specified units, relative to explicit reference quantities.
    agrees("creatinine-clearance", "年齢項", "140-65")
    clinical = "(140-65)*(60 kg/1 kg)/(72*(1 mg/dL)/(1 mg/dL))"
    agrees("creatinine-clearance", "男性", clinical)
    agrees("creatinine-clearance", "Ccr", clinical + "*1")
    assert _aoi(clinical + "*0.85") == 53.125
    assert _aoi("(140-65)*(60000 g/1 kg)/(72*(10 mg/L)/(1 mg/dL))") == 62.5

    # Absolute temperatures and differences are distinct; the pressure power uses a positive
    # dimensionless ratio and a dimensionless exponent, not Celsius values.
    planet = defaults["planet-temperature"][0]
    agrees("planet-temperature", "t_s", f"{planet['T_s']} K -> degC")
    altitude = defaults["altitude"][0]
    agrees("altitude", "t_h", "15 degC - 6.5 K/km*3776 m -> degC")
    agrees("altitude", "P_h", f"1013 hPa*exp({altitude['指数']}*ln(263.606 K/288.15 K)) -> hPa")
    uc = rich_markdown._equation_unitcalc()
    for invalid in ("15 degC + 5 degC", "2*1 degC", "-274 degC -> K"):
        assert not uc.answer(invalid)["ok"], invalid

    # Annual rate and compounding period are normalized separately. Currency is a
    # counted dimension for this arithmetic only; no contract/tax/rounding assumptions.
    agrees("interest", "r", "3/100/1 yr -> yr^-1")
    reg = uc.Reg()
    reg.add_dim("円")
    rate = "(3/100/1 yr)"
    simple = f"100000 円*(1+{rate}*(10 yr))"
    compound = f"100000 円*(1+{rate}*(1 yr))^(10 yr/1 yr)"
    for name, expr in (("単利", simple), ("複利", compound), ("差", f"({compound})-({simple})")):
        _, result = uc.run(expr + " -> 円", reg)
        assert result["ok"]
        assert defaults["interest"][0][name] == pytest.approx(float(Fraction(result["mid"])), rel=1e-9)

    # FFSS owns these outputs; reconstruct them from its actual observations, not
    # from the declared outcome. The Brusselator range includes every integration step.
    names, run = defaults["brusselator"]
    spec = specs["brusselator"]
    args = {key: lab.number(value[1:], names) if isinstance(value, str) and value.startswith("=") else value
            for key, value in spec["args"].items()}
    full = simulate_brusselator(**(args | {"sample_count": args["steps"] + 1}))
    xs = [row["x"] for row in full["samples"]]
    assert len(xs) == args["steps"] + 1
    assert names["振れ幅"] == pytest.approx(max(xs) - min(xs), abs=1e-12)
    assert names["振れ幅"] == pytest.approx(run.results["max_x"] - run.results["min_x"], abs=1e-12)
    assert "全観測時間" in next(row["label"] for row in spec["values"] if row["name"] == "振れ幅")
    names, run = defaults["neuron"]
    assert names["回数_図"] == run.rows[-1]["spike_count"]
    names, run = defaults["forest"]
    assert names["燃えた"] == sum(row.count(2) for frame in run.results["frames"] for row in frame)
    names, run = defaults["brown"]
    estimated = sum(row["time_s"] * row["msd_um2"] for row in run.rows) / sum(
        row["time_s"] ** 2 for row in run.rows
    ) / 4
    assert names["D_推定"] == pytest.approx(estimated, abs=1e-12)
    assert names["ずれ"] == pytest.approx((estimated - names["D"]) / names["D"] * 100, abs=1e-12)

    # The ordinary floor and absolute-value expressions use existing Aoi primitives.
    agrees("nursery-staff", "人数", "(6/3 + 12/6 + 15/15 + 40/25 + 1/2)//1")
    agrees("queue", "いつ", "(18-6)//2+2")
    names, run = defaults["queue"]
    assert names["いつ"] == next(row["step"] for row in run.rows if row["dropped"] > 0)
    # A nonpositive net surplus is outside this closed-form prediction's domain.
    for arrivals in (4, 2):
        names, run = lab.worked(specs["queue"], {"届く": arrivals, "処理": 4})
        assert math.isnan(names["いつ"])
        assert not any(row["dropped"] for row in run.rows)
    names, run = lab.worked(specs["queue"], {"届く": 6, "処理": 4, "置き場": 5})
    assert names["いつ"] == next(row["step"] for row in run.rows if row["dropped"] > 0) == 1


def test_the_workshops_figures_agree_with_their_exact_solutions_and_laws() -> None:
    """🔎 At conditions drawn from the whole of each range, what a topic says of itself on the screen holds: the figure stays on the exact solution
    where there is one, what is conserved is conserved, and the number read off the figure is the number the formula gives."""
    import random
    lab, specs = _estimates()
    rng = random.Random(944)
    # 📏 how far each topic's own ``check`` may be from 0, for any conditions its sliders reach
    exact = {"decay-chain": 1e-6, "two-rooms": 1e-9, "reversible": 1e-6, "oral-dose": 1e-5, "enzyme": 1e-9, "epidemic": 1e-6, "carbon": 1e-9,
             "planet-temperature": .5, "altitude": 1e-6, "titration": 1e-9, "queue": 1e-9, "resonance": 1e-3, "rocket": 6}
    for topic, limit in exact.items():
        for _ in range(4):
            given = _drawn_conditions(specs[topic], rng)
            names, run = lab.worked(specs[topic], given)
            off = lab.number(specs[topic]["check"]["formula"], names, run)
            # A missing/non-finite error bound is never a successful check.
            assert math.isfinite(off) and 0 <= off <= limit, (topic, given, off)
    # 📈 read off the figure, and from the formula: a sample step apart at most
    pairs = {"decay-chain": ("t_図", "t_山", lambda n: n["t_end"] / 240), "enzyme": ("t_図", "t_半", lambda n: n["t_end"] / 100),
             "oral-dose": ("C_図", "C_max", lambda n: .02 * n["C_max"]), "altitude": ("P_図", "P_h", lambda n: .1), "selection": ("p1_図", "p1", lambda n: 1e-9),
             "neuron": ("回数_図", "回数", lambda n: 1 + .02 * n["回数"])}
    for topic, (read, formula, step) in pairs.items():
        for _ in range(6):
            given = _drawn_conditions(specs[topic], rng)
            names, _ = lab.worked(specs[topic], given)
            if topic == "neuron" and names["押し上げ"] <= 15:
                # The threshold is never reached; no finite inter-spike period exists.
                assert math.isnan(names[formula]) and names[read] == 0, (topic, given, names)
                continue
            assert math.isfinite(names[formula]), (topic, given, names)
            if topic == "enzyme" and names["t_半"] > names["t_end"]:
                # No crossing exists in the recorded interval; only this reading may be absent.
                assert math.isnan(names[read]), (topic, given, names)
            elif topic == "decay-chain" and names["t_山"] > names["t_end"]:
                # A sampled maximum still exists, at the right endpoint.
                assert names[read] == pytest.approx(names["t_end"])
            else:
                assert math.isfinite(names[read]), (topic, given, names)
                assert abs(names[read] - names[formula]) <= step(names) + 1e-9, (topic, given, names[read], names[formula])
    # 📦 the first dropped parcel comes at the step the formula names
    for _ in range(20):
        given = _drawn_conditions(specs["queue"], rng) | {"回数": 100}
        names, run = lab.worked(specs["queue"], given)
        first = next((row["step"] for row in run.rows if row["dropped"]), None)
        if names["余り"] > 0 and names["いつ"] <= 100:
            assert first == names["いつ"], given
        elif given["届く"] <= min(given["処理"], given["置き場"]):
            assert first is None, given
    # 🌡️ the plate cools at the formula's rate once it has been watched longer than τ, 🔊 the beats counted are the difference heard
    names, _ = lab.worked(specs["heat"], {"D": 1.5, "t": 300})
    assert names["τ_図"] == pytest.approx(names["τ"], rel=.01)
    for _ in range(4):
        given = {"f1": rng.randint(200, 480)}
        given["f2"] = given["f1"] + rng.randint(3, 20)
        names, run = lab.worked(specs["beat"], given)
        assert run.results["counted_hz"] == pytest.approx(names["fb"], abs=1.1), given


# Historical Aoi #798 actual post-merge evidence; no network dependency.
# https://github.com/myon-bioinformatics/Aoi/actions/runs/53238423416
# Both named canonical unittest jobs passed on the actual merged commit, not
# merely the PR. Hashes of decoded job logs identify the recorded evidence
# (the numerical unittest step does not emit JUnit). If any consumed module or
# authored specification changes, run the original full matrix, never skip it.
SERIAL_TRANSFER_UPSTREAM_RECEIPT = {
    "matrix_cases": 146, "matrix_samples": 35186,
    "aoi_test": "test_serial_transfer_provider_precision_matrix",
    "aoi_commit": "91ba714ec0af8b3e93bde9758dbc335f80c0ddb0",
    "test_blob": "b1e5bb80168b2910848f0610648e2b3f5baf99c6",
    "test_sha256": "a86635b1a3886d74f7d6687cd73f72e63403a40452278dbf1694c8d359d29cf8",
    "canonical_run": 53238423416, "canonical_attempt": 1,
    "canonical_jobs": {
        "3.12": {"id": 164867772388, "log_sha256": "175db4d5059b32bb0ecdc4311ef9c5e56ccb1c0710270c26bf16b8467b39a071"},
        "3.15": {"id": 164867772646, "log_sha256": "48287afd2644f6cacd6a885b69f3f7742a63794deb08e1d11699b6da17dc8f24"},
    },
}
_SERIAL_TRANSFER_SPEC_SHA = "2bfcf581da2406d594a2d6808aaac7c92253132e23e8064a083e4a74e8c00f41"
_SERIAL_TRANSFER_PROVIDER_SHA = {
    "fluidlib/three_box_sim.py": "cfe1ffa16d9f81520bbae4f8341799b556c7b4e87441c0889bbe9c5a57aa82cb",
    "fluidlib/rk4.py": "0484a3b8d9d1b8440f936ce10c1ad9876188ea209323c5cc5e1733ec7845748d",
    "fluidlib/observation_axis.py": "18367c6595e12b756aa0c246aa6f83e6b84e313913ef161a672438172de23d7b",
    "fluidlib/simulation_inputs.py": "be51c93732423d64250fdfdb39df05539c0fb672a979c83242af8704e405c690",
    "fluidlib/__init__.py": "7fdbe9de6a9706ba5aad6bf5d19664d1e7d62e90808d0fa85fbfceea12f10a1e",
    "ssislib/math_primitives.py": "253a5eaa519f7881c9805b29dd6cef4b5794c3808ef4c152350b345c8bc9744e",
    "ssislib/vacuum_validation.py": "a73f8471538f55ce219314da5f9da549027211a2ac9014867d8cf1ae4a81340a",
    "ssislib/__init__.py": "b0305d1e8e0f522d586975e1f7bb9e53d26ac146518a14f31c06cb36c1195125",
}


def _decay_grid_source_identity(spec):
    import hashlib
    from fluidlib import three_box_sim
    from ssislib import math_primitives
    roots = {"fluidlib": Path(three_box_sim.__file__).resolve().parent,
             "ssislib": Path(math_primitives.__file__).resolve().parent}
    try:
        providers = {path: hashlib.sha256((roots[path.split('/')[0]] / path.split('/')[1]).read_bytes()).hexdigest()
                     for path in _SERIAL_TRANSFER_PROVIDER_SHA}
    except OSError:
        return False
    manuscript = hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False,
                                          separators=(',', ':')).encode()).hexdigest()
    return providers == _SERIAL_TRANSFER_PROVIDER_SHA and manuscript == _SERIAL_TRANSFER_SPEC_SHA


def _reviewed_decay_grid(spec):
    receipt = SERIAL_TRANSFER_UPSTREAM_RECEIPT
    if not isinstance(receipt, dict):
        return False
    jobs = receipt.get("canonical_jobs")
    hex_id = lambda value, length: isinstance(value, str) and bool(re.fullmatch(rf"[0-9a-f]{{{length}}}", value))
    positive_int = lambda value: type(value) is int and value > 0
    return bool(receipt.get("matrix_cases") == 146 and receipt.get("matrix_samples") == 35186
                and receipt.get("aoi_test") == "test_serial_transfer_provider_precision_matrix"
                and hex_id(receipt.get("aoi_commit"), 40) and hex_id(receipt.get("test_blob"), 40)
                and hex_id(receipt.get("test_sha256"), 64)
                and isinstance(jobs, dict) and set(jobs) == {"3.12", "3.15"}
                and all(isinstance(job, dict) and positive_int(job.get("id"))
                        and hex_id(job.get("log_sha256"), 64) for job in jobs.values())
                and jobs["3.12"]["id"] != jobs["3.15"]["id"]
                and positive_int(receipt.get("canonical_run")) and positive_int(receipt.get("canonical_attempt"))
                and _decay_grid_source_identity(spec))


def test_decay_grid_delegation_requires_exact_reviewed_source(monkeypatch):
    _, specs = _estimates()
    spec = specs["decay-chain"]
    monkeypatch.setitem(globals(), "SERIAL_TRANSFER_UPSTREAM_RECEIPT", None)
    assert not _reviewed_decay_grid(spec)
    # A purely synthetic receipt for branch validation; never a public CI claim.
    receipt = {"matrix_cases":146,"matrix_samples":35186,"aoi_test":"test_serial_transfer_provider_precision_matrix",
               "aoi_commit":"a"*40,"test_blob":"b"*40,"test_sha256":"c"*64,
               "canonical_jobs":{"3.12":{"id":1,"log_sha256":"d"*64},"3.15":{"id":2,"log_sha256":"e"*64}},
               "canonical_run":3,"canonical_attempt":1}
    monkeypatch.setitem(globals(), "SERIAL_TRANSFER_UPSTREAM_RECEIPT", receipt)
    assert _reviewed_decay_grid(spec) == _decay_grid_source_identity(spec)
    assert not _reviewed_decay_grid({**spec, "args": {**spec["args"], "steps": 2400}})
    monkeypatch.setitem(receipt, "matrix_samples", 35185)
    assert not _reviewed_decay_grid(spec)
    monkeypatch.setitem(receipt, "matrix_samples", 35186)
    jobs = receipt["canonical_jobs"]
    monkeypatch.setitem(receipt, "canonical_jobs", {"3.12":jobs["3.12"]})
    assert not _reviewed_decay_grid(spec)
    monkeypatch.setitem(receipt, "canonical_jobs", [1,2])
    assert not _reviewed_decay_grid(spec)
    monkeypatch.setitem(receipt, "canonical_jobs", jobs)
    monkeypatch.setitem(receipt, "canonical_attempt", 0)
    assert not _reviewed_decay_grid(spec)
    monkeypatch.setitem(receipt, "canonical_attempt", 1)
    monkeypatch.setitem(jobs["3.12"], "log_sha256", "unknown")
    assert not _reviewed_decay_grid(spec)
    monkeypatch.setitem(jobs["3.12"], "log_sha256", "d"*64)
    monkeypatch.setitem(_SERIAL_TRANSFER_PROVIDER_SHA, "fluidlib/rk4.py", "0"*64)
    assert not _reviewed_decay_grid(spec)


def test_decay_chain_retains_precision_at_slider_boundaries_and_equal_rates(monkeypatch) -> None:
    """The actual pinned FFSS model agrees with the independent closed form at every displayed sample."""
    import math
    from itertools import product

    lab, specs = _estimates()
    spec = specs["decay-chain"]
    assert spec["args"]["sample_count"] == 241
    # Include the previously failing conditions, fast/slow corners, the equal-rate limit, and interior values.
    cases = set(product((1, 2, 6, 48, 66, 100), (.5, 1, 3, 6, 47.5, 48), (12, 96, 180, 240)))
    cases.update((half, half, 240) for half in (1, 2, 6, 24, 48))
    cases.add((1, 3, 180))
    assert len(cases) == 146
    if _reviewed_decay_grid(spec):
        # The producer's 146 x 241 numeric cases remain in Aoi. Still exercise
        # every authored UI-condition -> exact FFSS parameter mapping here,
        # without repeating an already independently verified integration.
        from fluidlib import three_box_sim
        class ReachedProvider(Exception):
            pass
        seen = []
        def capture(**args):
            seen.append(args)
            raise ReachedProvider
        with monkeypatch.context() as mapping:
            mapping.setattr(three_box_sim, "simulate_three_box", capture)
            for ta, tb, end in sorted(cases):
                with pytest.raises(ReachedProvider):
                    lab.worked(spec, {"T_A": ta, "T_B": tb, "t_end": end})
                assert seen[-1] == {"duration":end,"a0":100,"k_ab":math.log(2)/ta,
                                    "k_bc":math.log(2)/tb,"steps":9600,"sample_count":241}
        assert len(seen) == 146
        for invalid in (float("nan"), float("inf"), "not a number"):
            with pytest.raises(ValueError):
                lab.worked(spec, {"T_A": invalid})
        # Actual consumer integration, with independent values at every
        # sample, all distinct limits, equal and unequal cases, figure + CSV.
        cases = {(1,.5,12), (1,3,180), (1,48,240), (100,.5,240), (100,48,12),
                 (2,6,96), (6,6,240), (24,24,240), (48,48,240), (66,47.5,96)}
    for ta, tb, end in sorted(cases):
        names, run = lab.worked(spec, {"T_A": ta, "T_B": tb, "t_end": end})
        ka, kb = math.log(2) / ta, math.log(2) / tb
        assert len(run.rows) == 241 and run.rows[0]["t"] == 0
        for i, row in enumerate(run.rows):
            t = row["t"]
            assert t == pytest.approx(i * end / 240, abs=1e-10)
            a = 100 * math.exp(-ka * t)
            if ka == kb:
                b = 100 * ka * t * math.exp(-ka * t)
            else:
                # Use a stable form anchored at the slower decay; expm1 avoids near-equal cancellation.
                b = 100 * ka * math.exp(-min(ka, kb) * t) * (-math.expm1(-abs(kb-ka)*t)) / abs(kb-ka)
            c = 100 - a - b
            assert all(abs(row[key] - expected) <= 1e-6 for key, expected in zip(("a", "b", "c"), (a, b, c))), (ta, tb, end, i, row)
            assert sum(row[key] for key in ("a", "b", "c")) == pytest.approx(100, rel=0, abs=1e-8)
        off = lab.number(spec["check"]["formula"], names, run)
        assert math.isfinite(off) and 0 <= off <= 1e-6, (ta, tb, end)
        assert math.isfinite(names["t_山"]) and math.isfinite(names["B_max"])

    # A figure and CSV actually use the same 241 observations, not all integration steps.
    given = {"T_A": 1, "T_B": .5, "t_end": 240}
    answer = lab.evaluate(spec, given)
    figure, = answer["figures"]
    traces = figure["figure"]["data"]
    assert len(traces) == 3 and all(len(trace["x"]) == len(trace["y"]) == 241 for trace in traces)
    assert len(lab.csv_text(spec, given).splitlines()) == 242



def test_simulation_draw_accepts_only_the_latest_result_and_recovers_after_failure():
    import shutil
    import subprocess
    from scripts import pocket_lab as lab

    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to exercise the existing Plotly render arbitration")
    source = lab.SCRIPT[lab.SCRIPT.index("function draw(card, answer, turn)"):lab.SCRIPT.index("const earlier = card")]
    script = r'''
import assert from "node:assert/strict";
const renderLog=[],accepted=[];
let resolve,firstStart;
const wait=new Promise(r=>firstStart=r);
const views=[{id:"a",querySelectorAll:()=>[]},{id:"b",querySelectorAll:()=>[]}];
const card={pocket:{turn:1},dataset:{sim:"fixture"},querySelector:()=>({replaceChildren:()=>{}}),querySelectorAll:()=>views};
class Parser{parseFromString(){return {body:{childNodes:[]}}}}
const plotly={renderFigure:async(v,figure)=>{
 renderLog.push([v.id,figure.data[0]]);
 if(figure.data[0]==="old"){firstStart();await new Promise(r=>resolve=r)}
 if(figure.data[0]==="failure")throw Error("fixture");
 v.shown=figure.data[0];
},default:{addFrames:async()=>{}}};
const lib=async()=>plotly;
const acceptFigureNavigation=async(_card,answer,turn)=>accepted.push([answer.figures[0].figure.data[0],turn]);
const blockFigureNavigation=()=>{};
const draw=new Function("lib","DOMParser","acceptFigureNavigation","blockFigureNavigation",SOURCE+";return draw")(lib,Parser,acceptFigureNavigation,blockFigureNavigation);
const answer=name=>({html:"",figures:[{figure:{data:[name],layout:{}}},{figure:{data:[name],layout:{}}}]});
const old=draw(card,answer("old"),1);await wait;
card.pocket.turn=2;const latest=draw(card,answer("new"),2);
assert.deepEqual(renderLog,[["a","old"]]);
resolve();assert.equal(await old,false);assert.equal(await latest,true);
assert.deepEqual(renderLog,[["a","old"],["a","new"],["b","new"]]);
assert.deepEqual(accepted,[["new",2]]);assert.deepEqual(views.map(x=>x.shown),["new","new"]);
card.pocket.turn=3;await assert.rejects(draw(card,answer("failure"),3));
card.pocket.turn=4;assert.equal(await draw(card,answer("recovered"),4),true);
assert.deepEqual(accepted,[["new",2],["recovered",4]]);
assert.deepEqual(renderLog,[["a","old"],["a","new"],["b","new"],["a","failure"],["a","recovered"],["b","recovered"]]);
'''
    subprocess.run([node, "--input-type=module", "-e", "const SOURCE=" + json.dumps(source) + ";\n" + script],
                   check=True, timeout=20)


def test_simulation_csv_uses_standard_escaping_without_changing_numeric_output(monkeypatch):
    from csv import reader
    from io import StringIO

    lab, _ = _estimates()
    spec = {"x": {"key": "t", "label": '時刻,"観測"', "unit": "s"},
            "lines": [{"key": "y", "label": "値\r\n続き", "unit": ""}]}
    rows = [{"t": 0, "y": -0.0}, {"t": 1.5, "y": math.nan}, {"t": 2, "y": math.inf}]
    run = lab.Run("t", rows, {})
    monkeypatch.setattr(lab, "worked", lambda *_: ({}, run))
    text = lab.csv_text(spec)
    assert text == '"時刻,""観測"" (s)","値\r\n続き"\r\n0,-0.0\r\n1.5,nan\r\n2,inf\r\n'
    assert list(reader(StringIO(text, newline=""))) == [
        ['時刻,"観測" (s)', "値\r\n続き"], ["0", "-0.0"], ["1.5", "nan"], ["2", "inf"]]



def test_serial_transfer_analytic_peaks_and_curves_are_continuous_at_equal_rates() -> None:
    """SSIS divided differences, FFSS RK4 and the manuscript agree with an independent 80-digit reference."""
    from decimal import Decimal, localcontext
    from itertools import product
    from io import StringIO
    from xml.etree import ElementTree
    import csv

    lab, specs = _estimates()
    cases = (
        ("decay-chain", {"T_A": 6, "T_B": half, "t_end": 96})
        for half in (6, math.nextafter(6., 0.), math.nextafter(6., math.inf), 6*(1-1e-10), 6*(1+1e-10),
                     6*(1-1e-6), 6*(1+1e-6), 1, 48)
    )
    cases = list(cases) + [("decay-chain", {"T_A": 48, "T_B": 48, "t_end": 12})]
    k = math.log(2)
    cases += [("oral-dose", {"T": 1, "k_a": rate, "t_end": 96})
              for rate in (k, math.nextafter(k, 0.), math.nextafter(k, math.inf), k*(1-1e-10), k*(1+1e-10),
                           k*(1-1e-6), k*(1+1e-6), .3, 5)]
    # Previously the fast-absorption, high-concentration corner exceeded the stated 1e-5 bound.
    cases += [("oral-dose", {"D": 500, "V": 5, "k_a": rate, "T": half, "t_end": end})
              for rate, half, end in product((.3, 5), (1, 24), (12, 96))]

    with localcontext() as context:
        context.prec = 80
        for topic, given in cases:
            spec = specs[topic]
            names, run = lab.worked(spec, given)
            decay = topic == "decay-chain"
            ka, kb = (names["k_A"], names["k_B"]) if decay else (names["k_a"], names["k_e"])
            initial, volume = (100, 1) if decay else (names["D"], names["V"])
            a, b = map(Decimal.from_float, (ka, kb))
            # Decimal evaluates the textbook difference directly; it does not share SSIS's Taylor/expm1 method.
            peak_t = 1/a if a == b else (b/a).ln()/(b-a)
            peak_y = Decimal(initial)/Decimal(volume)*(-b*peak_t).exp()
            t_key, y_key = ("t_山", "B_max") if decay else ("t_max", "C_max")
            assert names[t_key] == pytest.approx(float(peak_t), rel=2e-13, abs=0)
            assert names[y_key] == pytest.approx(float(peak_y), rel=2e-13, abs=0)
            assert math.isfinite(names[t_key]) and math.isfinite(names[y_key])
            limit = 1e-6 if decay else 1e-5
            exact = []
            for row in run.rows:
                t = Decimal.from_float(row["t"])
                parent = Decimal(initial)*(-a*t).exp()
                daughter = Decimal(initial)*a*(t*(-a*t).exp() if a == b else ((-a*t).exp()-(-b*t).exp())/(b-a))
                exact.append(float(daughter/Decimal(volume)))
                assert row["a"] + row["b"] + row["c"] == pytest.approx(initial, abs=1e-8, rel=0)
                assert row["a"] == pytest.approx(float(parent), abs=limit*volume, rel=0)
                assert row["b"]/volume == pytest.approx(exact[-1], abs=limit, rel=0)
                assert row["c"] == pytest.approx(float(Decimal(initial)-parent-daughter), abs=2*limit*volume, rel=0)
            assert len(run.rows) == 241
            off = lab.number(spec["check"]["formula"], names, run)
            assert math.isfinite(off) and 0 <= off <= limit, (topic, given, off)
            sampled = names["B_図" if decay else "C_図"]
            assert sampled == pytest.approx(max(exact), abs=limit, rel=0)
            assert sampled <= names[y_key] + limit
            if decay:
                if names[t_key] > names["t_end"]:
                    assert names["t_図"] == pytest.approx(names["t_end"])
                else:
                    assert abs(names["t_図"]-names[t_key]) <= names["t_end"]/240
            if decay and given == {"T_A": 6, "T_B": 6, "t_end": 96}:
                assert names[t_key] == pytest.approx(8.65617024533378)
                assert names[y_key] == pytest.approx(36.78794411714423)
                assert _aoi(f"1/({ka!r}/h) -> h") == pytest.approx(names[t_key])
                assert _aoi("100/2.718281828459045") == pytest.approx(names[y_key])
            if not decay:
                assert _aoi(f"{initial} mg/({volume} L*({kb!r}/h)) -> mg*h/L") == pytest.approx(names["AUC"])

            # DRAW receives identical RK4 samples; its five-significant-digit projection is explicit.
            answer = lab.evaluate(spec, given)
            assert "—" not in answer["html"] and "対数差商（連続）" in answer["html"]
            json.dumps(answer, allow_nan=False)
            # The same DRAW figure must also serialize into a valid scriptless SVG.
            for item in answer["figures"]:
                svg = lab._drawing().figure_themed_svg(item["figure"], label=item["title"])
                root = ElementTree.fromstring(svg)
                assert root.tag.rsplit("}", 1)[-1] == "svg" and root.get("viewBox")
                assert root.get("aria-label") == item["title"] and "NaN" not in svg
            traces = [trace for item in answer["figures"] for trace in item["figure"]["data"]]
            assert len(traces) == 3 and all(len(trace["x"]) == len(trace["y"]) == 241 for trace in traces)
            label = spec["lines"][1 if decay else 0]["label"]
            trace, = [trace for trace in traces if trace["name"] == label]
            assert trace["y"] == lab._short([row["b"]/volume for row in run.rows])
            assert trace["x"] == lab._short([row["t"] for row in run.rows])
            table = list(csv.reader(StringIO(lab.csv_text(spec, given))))
            assert len(table) == 242
            assert [float(row[2 if decay else 1]) for row in table[1:]] == [row["b"]/volume for row in run.rows]


def test_workshop_gap_never_hides_nonfinite_samples_and_only_missing_readings_are_nan() -> None:
    lab, specs = _estimates()
    for topic, parameter in (("decay-chain", "T_A"), ("oral-dose", "k_a")):
        for invalid in (math.nan, math.inf, -math.inf, True, "6"):
            with pytest.raises(ValueError):
                lab.worked(specs[topic], {parameter: invalid})
    for bad in (math.nan, math.inf, -math.inf):
        for at in range(3):
            rows = [{"t": i, "b": 1.0, "expected": 1.0} for i in range(3)]
            rows[at]["expected"] = bad
            run = lab.Run("t", rows, {})
            assert math.isnan(lab.number("gap(b, expected)", {}, run))
    run = lab.Run("t", [{"t": 0, "b": 0}, {"t": 1, "b": 1}], {"missing": None})
    assert lab.number("gap(b, t)", {}, run) == 0
    assert math.isnan(lab.number("crossing(b, 2)", {}, run))
    assert math.isnan(lab.number("at(b, 2)", {}, run))
    assert math.isnan(lab.number("result(missing)", {}, run))
    assert lab.figures_of(math.nan) == "—"
    assert lab._short([math.nan]) == [None]
    for expression in ("log_ratio_over_diff(0, 1)", "log_ratio_over_diff(-1, 1)", "exp_diff_ratio(1, 1, -1)"):
        assert math.isnan(lab.number(expression, {}))


def test_workshop_room_ships_the_exact_locked_ssis_primitives(tmp_path) -> None:
    import subprocess
    import sys

    lab, specs = _estimates()
    sources = lab.python_sources()
    for name in ("__init__.py", "math_primitives.py", "vacuum_validation.py"):
        assert sources[f"ssislib/{name}"] == (ROOT / "vendor/ssislib" / name).read_text(encoding="utf-8")
    for name, source in sources.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8")
    # Fresh interpreter with only the shipped room sources, not the checkout or installed FFSS/SSIS.
    for topic, given in (("decay-chain", {"T_A": 6, "T_B": 6}), ("oral-dose", {"T": 1, "k_a": math.log(2)}),
                         ("resonance", {"m": 2, "c": .7, "k": 25, "ω": 3.5, "F": 3}),
                         ("central-force", {"n": 2, "v": .35}),
                         ("brunelleschi-dome", {"R": 40, "φ": 90})):
        spec = specs[topic]
        code = ("import sys; sys.path.insert(0, sys.argv[1]); "
                "from makimono_pyodide import invoke_json; "
                "print(invoke_json('pocket_lab', 'evaluate', sys.stdin.read()))")
        result = subprocess.check_output([sys.executable, "-I", "-S", "-c", code, str(tmp_path)],
                                         input=json.dumps({"args": [spec, given]}), text=True, encoding="utf-8")
        assert json.loads(result) == lab.evaluate(spec, given)


def test_the_workshops_models_no_longer_change_when_their_steps_are_halved() -> None:
    """⏱️ Twice the steps give the same line: what a reader sees is the equation's, not the step's. (🪐 and 🤸 are chaotic: their
    energy is held instead; 🌲 🎲 📦 🧬 count whole steps.)"""
    lab, specs = _estimates()
    for topic, limit in {"resonance": 1e-6, "decay-chain": 1e-8, "two-rooms": 1e-8, "rocket": 5e-3, "reversible": 1e-8, "brusselator": 1e-5, "oral-dose": 1e-7, "enzyme": 1e-7,
                         "epidemic": 1e-6, "predator-prey": 1e-6, "carbon": 1e-8, "planet-temperature": 1e-6, "altitude": 1e-9}.items():
        spec = specs[topic]
        finer = {**spec, "args": {**spec["args"], "steps": 2 * spec["args"].get("steps", 1000)}}
        coarse = {**spec, "args": {**spec["args"], "steps": spec["args"].get("steps", 1000)}}
        (names, one), (_, two) = lab.worked(coarse), lab.worked(finer)
        for line in spec["lines"]:
            a, b = one.column(line["key"], names), two.column(line["key"], names)
            assert max(abs(p - q) for p, q in zip(a, b, strict=True)) <= limit * max(map(abs, b)), (topic, line["key"])
    for topic, name, limit in (("orbit", "relative_energy_error_percent", 1), ("double-pendulum", "max_energy_error_j", .01)):
        assert lab.worked(specs[topic])[1].results[name] < limit, topic


def test_the_theory_charts_are_their_formulas_at_every_written_point() -> None:
    """📈 The handbook's five theory charts against the formula each names (independent Python ``math`` reference)."""
    from math import expm1, pi, sin
    h, c, k = 6.62607015e-34, 299792458, 1.380649e-23                                    # 📏 SI 2019, exact
    airy = lambda r: lambda x: 1 / (1 + 4 * r / (1 - r) ** 2 * sin(pi * x) ** 2)
    planck = lambda t: lambda um: 2 * pi * h * c ** 2 / (um * 1e-6) ** 5 / expm1(h * c / (um * 1e-6 * k * t)) * 1e-12
    grating = lambda n: lambda angle: (sin(n * 4 * pi * sin(angle)) / (n * sin(4 * pi * sin(angle)))) ** 2 if angle else 1
    formulas = {"R=0.1": airy(.1), "R=0.2": airy(.2), "R=0.9": airy(.9), "3000 K": planck(3000), "5778 K": planck(5778),
                "8本": grating(8), "16本": grating(16),                                    # d/λ = 2 µm / 0.5 µm = 4
                "片側閉鎖 k=2": lambda x: abs(sin(3 * pi * x / 2)), "両側開口 k=2": lambda x: abs(sin(2 * pi * x)),
                "電力比": lambda w: 1 / (1 + ((w * .05 - 1 / (w * 20e-6)) / 10) ** 2)} | dict.fromkeys(("半値", "半電力"), lambda x: .5)
    section = SITE_READ("docs/site.md#handbook").split("\n### 分光・共振を観測位置で読む\n", 1)[1].split("\n### ", 1)[0]
    lines = [line for chart in rich_markdown.toon_values(section, "multi-series") for line in chart["series"]]
    assert {line["name"] for line in lines} == set(formulas)
    for line in lines:
        assert line["y"] == pytest.approx([formulas[line["name"]](x) for x in line["x"]], rel=1e-8, abs=1e-9), line["name"]


def test_the_log_and_exponential_rows_agree_with_the_laws_they_come_from() -> None:
    """🧮 Independent Python reference: pH from mass action and what is left after the note's own half-life, at A×10^-N."""
    import random
    from math import exp, log10

    text = (ROOT / "docs/pharmacist-exam-formulas.md").read_text(encoding="utf-8").replace("~~", "")
    rows = dict(re.findall(r"^(.+?) = (.+)\n```$", text, re.M))
    value = lambda row, **given: eval(re.sub(r'"[^"]*"', "1", row.replace("^(", "**(")),   # a unit left in quotes is 1
                                      {"log10": log10, "e": exp(1), **given})
    acid, = re.findall(r'^"pH" = "pK"_a \+ (.+"HA".+)$', text, re.M)
    blood, = re.findall(r'^"pH" = (6\.1 .+)$', text, re.M)
    rng = random.Random(710)
    for _ in range(20):
        ka, ha, salt, ke = (rng.uniform(1, 10) * 10 ** -rng.randint(0, 6) for _ in range(4))
        assert value(acid.replace('"A"^-', "A").replace('"HA"', "HA"), A=salt, HA=ha) - log10(ka) == pytest.approx(-log10(ka * ha / salt))
        half = value(rows['t_(1/2)*"h"'], k_e=ke)
        assert value(rows['C*"mg/L"'], C_0=1, k_e=ke, t=half) == pytest.approx(.5, rel=2e-4)          # 0.693 for ln 2
    assert value(blood.replace('"HCO"_3^-', "24").replace('"PCO"_2', "40")) == pytest.approx(7.40, abs=.005)   # 24 mmol/L, 40 mmHg


def test_time_is_moved_by_scrolling_not_by_buttons_on_the_page_and_in_the_terminal() -> None:
    """🎚️ The nephron note's time: one scroll strip per line chart and per stepped window, no radios; the
    terminal reads the chart as one exact table, a row per time."""
    text = (ROOT / "docs/nephron-filtration.md").read_text(encoding="utf-8")
    html = rich_markdown.render_fragment(text, build_time={}, raw_html=True)
    assert html.count('class="dw-read"') >= 1 and 'class="aa-term-frames"' in html
    assert 'type="radio"' not in html and "@supports" not in html
    terminal = rich_markdown.render_terminal(text, color=False, width=80)
    assert "系列1:" not in terminal                                     # one table per chart, not a second copy
    assert re.search(r"(?m)^[ │]*3\s*[|│]\s*63\.212\s*[|│]\s*31\.606\s*[|│]\s*0[ │]*$", terminal)


def test_nephron_chart_keeps_every_observation_across_html_and_terminal() -> None:
    # Read the existing published manuscript, not a duplicated or sampled fixture.
    text = (ROOT / "docs/nephron-filtration.md").read_text(encoding="utf-8")
    match = re.search(r'^```toon\n("?multi-series"?:\n.*?)^```$', text, re.M | re.S)
    assert match
    chart = match[0]
    args = rich_markdown._toon().parse_toon(match[1])["multi-series"]
    series = args["series"]
    names = [item["name"] for item in series]
    times = series[0]["x"]
    assert len(times) == 11 and all(item["x"] == times for item in series)
    expected = [tuple([float(x), *(float(item["y"][i]) for item in series)])
                for i, x in enumerate(times)]
    for color in (False, True):
        for width in (80, 100):
            output = rich_markdown.render_terminal(chart, color=color, width=width)
            if not color:
                assert "\x1b" not in output
            assert "┌─ toon" not in output
            visible = re.sub(r"\x1b\[[0-9;]*m", "", output)
            rows = []
            for line in visible.splitlines():
                cells = [cell.strip() for cell in re.split(r"[|│]", line.strip(" │"))]
                if len(cells) == 4 and cells[0].isdigit():
                    rows.append(tuple(float(cell) for cell in cells))
            assert rows == expected
            # Header order must match the manuscript, independent of table border style.
            header = next(line for line in visible.splitlines() if all(name in line for name in names))
            assert [header.index(name) for name in names] == sorted(header.index(name) for name in names)
    html = rich_markdown.render_fragment(chart, build_time={}, raw_html=True)
    cards = re.findall(r"<li><b>モデル時刻 ([^<]+)</b>(.*?)</li>", html)
    assert len(cards) == len(expected)
    for (time, card), row in zip(cards, expected, strict=True):
        assert float(time) == row[0]
        labels = re.findall(r"</i>([^<]+)</span>", card)
        assert [label.rsplit(" ", 1)[0] for label in labels] == names
        assert [float(label.rsplit(" ", 1)[1]) for label in labels] == list(row[1:])


def test_the_publish_checklist_repeats_the_board_in_order() -> None:
    """☑️ Each tick box is one card's own bold conclusion, with that card's number and title as its note."""
    text = (ROOT / "docs/pre-publish-landmines.md").read_text(encoding="utf-8")
    ticks, board = (rich_markdown._toon().parse_toon(body) for body in rich_markdown.TOON_FENCE.findall(text))
    cards = board["card-board"]["cards"]
    assert ticks["blocks"][0]["type"] == "checklist" and len(cards) == 12
    assert ticks["blocks"][0]["items"] == [
        {"text": next(line["text"] for line in card["lines"] if line["tone"] == "warn").strip("*"), "note": f"{number}. {card['title']}"}
        for number, card in enumerate(cards, 1)]
    assert rich_markdown.render_fragment(text, build_time={}).count('<input type="checkbox">') == 12


def test_the_pattern_sheet_filters_its_twelve_cards_by_cost_and_risk() -> None:
    """🧭 The chooser has the board's twelve patterns in its order; what a row says of cost and risk is what its chips find."""
    text = (ROOT / "docs/agent-pattern-sheet.md").read_text(encoding="utf-8")
    board, chooser, _pager = (rich_markdown._toon().parse_toon(body) for body in rich_markdown.TOON_FENCE.findall(text))
    cards, (block,) = board["card-board"]["cards"], chooser["blocks"]
    assert block["type"] == "filter" and block["one"] is True and len(cards) == 12
    assert [row["text"] for row in block["items"]] == [f"{card['title']}（{card['badge']}）" for card in cards]
    for row in block["items"]:
        said, when = row["note"].split("。", 1)
        assert row["tags"].split("|") == said.split("・") and re.fullmatch(r"コスト[低中高]\|リスク[低中]", row["tags"]), row
        assert re.fullmatch(r"\S.* ⚠️ \S.*", when), row
    assert {tag for row in block["items"] for tag in row["tags"].split("|")} == set(block["tags"])
    html = rich_markdown.render_fragment(text, build_time={})
    assert html.count('class="ui-filter"') == 1 and html.count('type="radio"') == 1 + len(block["tags"])     # すべて, then each tag
    assert "出典はなく、測った値でもありません" in text


SERIES = (   # 📖 each series in its fixed order, and where its links lead
    ("https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/{}.md",
     ["stacked-spring", "semicircular-rail", "inverted-pendulum", "pendulum-wall", "heat-pump", "ac-transmission",
      "thin-lens-imaging", "bernoulli-streamline", "daniell-cell", "arrhenius-ramp", "nephron-filtration", "fluidized-filter",
      "bottleneck-queue", "first-order-relaxation"]),
    ("https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/{}.md",
     [f"{name}-exam-formulas" for name in ("pharmacist", "nursing", "care-worker", "nursery-teacher", "civil-service")]),
    ("https://myon-bioinformatics.github.io/tools/#better-than-word?edit={}",
     ["ai-agent-design-patterns", "agent-terms-glossary", "agent-pattern-sheet"]),
)


@pytest.mark.parametrize("address, series", SERIES)
def test_each_note_of_a_series_ends_in_a_pager_to_its_neighbours(address, series) -> None:
    """📖 One pager, at the foot: 前へ and 次へ are the neighbours in the series under the names the catalogue gives them, so a walk
    from the first note reaches each of the others once; a 🪄 series runs in the order of the workshop's own list."""
    names = {Path(path).stem: label for path, label in (*rich_markdown.preset_entries(), *rich_markdown.simulation_entries())}
    for at, note in enumerate(series):
        text = (ROOT / "docs" / f"{note}.md").read_text(encoding="utf-8")
        pagers = [block for body in rich_markdown.TOON_FENCE.findall(text) if "type: pager" in body
                  for block in rich_markdown._toon().parse_toon(body)["blocks"]]
        expected = {"type": "pager"}
        for way, neighbour in (("prev", at - 1), ("next", at + 1)):
            if 0 <= neighbour < len(series):
                expected |= {way: names[series[neighbour]], f"{way}_href": address.format(series[neighbour])}
        assert pagers == [expected] and text.rstrip().endswith("```"), note
        nav, = re.findall(r'<nav class="ui-series".*?</nav>', rich_markdown.render_fragment(text, build_time={}), re.S)
        assert re.findall(r'href="([^"]+)"', nav) == [expected[key] for key in ("prev_href", "next_href") if key in expected], note
    if series[0] in {Path(path).stem for path, _ in rich_markdown.simulation_entries()}:
        listed = [row["case"] for row in rich_markdown.app_data(SITE_READ("docs/site.md#simulation"), "simulation")["library"]]
        assert [case for case in listed if case in series] == series
        # 🎢 a file of the repository, in neither catalogue: it leads into the series, and no note of it leads out of 🪄
        text = (ROOT / "docs/moving-pendulum.md").read_text(encoding="utf-8")
        body, = [body for body in rich_markdown.TOON_FENCE.findall(text) if "type: pager" in body]
        assert rich_markdown._toon().parse_toon(body)["blocks"] == [
            {"type": "pager", "prev": names["pendulum-wall"], "prev_href": address.format("pendulum-wall"),
             "next": names["heat-pump"], "next_href": address.format("heat-pump")}]


def test_the_two_condition_notes_switch_between_their_conditions() -> None:
    """🔘 One switch each: its label is the condition, and both states name the same quantities in the same order."""
    states = {"ac-transmission": (False, ["1000 V", "1 A", "2 W", "998 W"], ["100 V", "10 A", "200 W", "800 W"]),
              "inverted-pendulum": (True, ["0 rad", "0 m/s", ""], ["0 rad", "< 0 m/s", ""])}
    for note, (on, when_on, when_off) in states.items():
        text = (ROOT / "docs" / f"{note}.md").read_text(encoding="utf-8")
        block, on_rows, off_rows = _switched(text)
        assert block.get("on", False) is on, note
        assert [row.get("value", "") for row in on_rows] == when_on and [row.get("value", "") for row in off_rows] == when_off, note
        named = [[row["text"] for row in rows if row.get("value")] for rows in (on_rows, off_rows)]
        assert named[0] == named[1], note
        html = rich_markdown.render_fragment(text, build_time={})
        assert html.count('role="switch"') == 1 and html.count("data-ui-state=") == 2, note
        shown = rich_markdown.render_terminal(text, color=False, width=80)
        assert all(value in shown for value in when_on + when_off), note
    assert "加速度面積の正負が相殺し同時停止" in on_rows[2]["text"] and "棒は立つが台車が左へ動き続ける" in off_rows[2]["text"]


def test_git_merge_strategies_note_is_a_gallery_with_static_diagrams() -> None:
    text = (ROOT / "docs/git-merge-strategies.md").read_text(encoding="utf-8")
    block, = rich_markdown._toon().parse_toon(rich_markdown.TOON_FENCE.findall(text)[0])["blocks"]
    shown = md.markdown_to_html(text, raw_html=True)
    # One card for every term, each with its effect, in one sideways row.
    drawn = rich_markdown.render_fragment(text, build_time={})
    assert drawn.count('<section class="ui-gallery"') == 1 and "rich-fence-error" not in drawn
    terms = re.findall(r'<div class="ui-gallery-card">.*?<b>(.*?)</b><small>[^<]+</small></div>', drawn)
    assert terms == [row["title"] for row in block["items"]] == [
        "merge commit", "squash", "rebase", "reset", "worktree", "first-parent", "pin", "match-head-commit"]
    # Diagrams are static: plain code blocks (no Mermaid, script or animation), one per strategy plus the pin rule.
    assert shown.count('<pre><code class="language-text">') == 6
    assert "language-mermaid" not in shown and "<script" not in shown and "animation" not in shown
    assert "squash の SHA は pin にできない" in shown
    # The cheat sheet blocks keep each documented command.
    for command in ("git merge --no-ff", "git merge --squash", "git rebase origin/main", "git reset --hard origin/main",
                    "git worktree add", "git merge-base --is-ancestor", "--match-head-commit $HEAD"):
        assert command in shown, command

def test_spectral_examples_preserve_all_authored_samples_in_html_and_terminal() -> None:
    """The document owns samples; providers own rendering, not scientific results."""
    text = SITE_READ("docs/site.md#handbook")
    section = text.split("\n### 分光・共振を観測位置で読む\n", 1)[1].split("\n### ", 1)[0]
    assert "表示用の理論標本" in section and "CIの実測出力ではありません" in section
    charts = [fence for fence in re.finditer(r'^```toon\n(.*?)^```$', section, re.M | re.S)
              if "multi-series" in rich_markdown._toon().parse_toon(fence[1])]          # the decoded key: quotes around it are optional
    assert len(charts) == 5
    for chart in charts:
        args = rich_markdown._toon().parse_toon(chart[1])["multi-series"]
        series = args["series"]
        names = [item["name"] for item in series]
        xs = series[0]["x"]
        assert len(xs) >= 2 and all(a < b for a, b in zip(xs, xs[1:]))
        assert all(s["x"] == xs and len(s["y"]) == len(xs) for s in series)
        expected = [tuple(float(v) for v in (x, *(s["y"][i] for s in series)))
                    for i, x in enumerate(xs)]
        shown = unmarked(rich_markdown.render_fragment(chart[0], build_time={}, raw_html=True))
        assert "<script" not in shown and 'class="dw-read"' in shown
        cards = re.findall(r"<li><b>([^<]+)</b>(.*?)</li>", shown)
        assert len(cards) == len(expected), args["title"]
        for (label, card), row in zip(cards, expected, strict=True):
            labels = [s.rsplit(" ", 1) for s in re.findall(r"</i>([^<]+)</span>", card)]
            assert label.rsplit(" ", 1)[0] == args["x_title"]
            assert [name for name, value in labels] == names
            assert tuple([float(label.rsplit(" ", 1)[1]), *(float(v) for _, v in labels)]) == row
        for color in (False, True):
            for width in (80, 100):
                output = rich_markdown.render_terminal(chart[0], color=color, width=width)
                if not color:
                    assert "\x1b" not in output
                plain = re.sub(r"\x1b\[[0-9;]*m", "", output)
                assert args["x_title"] in plain and args["y_title"] in plain
                assert all(name in plain for name in names)
                rows = []
                for line in plain.splitlines():
                    cells = [cell.strip() for cell in re.split(r"[|│]", line.strip(" │"))]
                    if len(cells) == len(names) + 1:
                        try:
                            rows.append(tuple(float(cell) for cell in cells))
                        except ValueError:
                            continue
                assert rows == expected, (args["title"], width, color)


def test_gif_series_with_smear_renders_animated_gif_via_vendored_dragowing() -> None:
    """🎞️ Vendored DRAgoWing dragolib/gif.py renders gif-series (including smear: true) in Rich Markdown."""
    plain_src = (
        '```dragowing-figure\n'
        '{"kind": "gif-series", "args": {"series": [{"name": "step", "x": [0, 0.25, 0.5, 0.75, 1], "y": [0, 0.1, 1, 1, 1]}], "width": 200, "height": 120, "frames": 6, "delay_cs": 8}}\n'
        '```\n'
    )
    smear_src = (
        '```dragowing-figure\n'
        '{"kind": "gif-series", "args": {"series": [{"name": "step", "x": [0, 0.25, 0.5, 0.75, 1], "y": [0, 0.1, 1, 1, 1]}], "width": 200, "height": 120, "frames": 6, "delay_cs": 8, "smear": true}}\n'
        '```\n'
    )
    plain_html = rich_markdown.render_fragment(plain_src, build_time={}, raw_html=True)
    smear_html = rich_markdown.render_fragment(smear_src, build_time={}, raw_html=True)
    # Compare the delivered GIF payload, not the surrounding HTML (labels or
    # metadata alone could change while the renderer ignores smear).
    payloads = []
    for html in (plain_html, smear_html):
        encoded, = re.findall(r'src="data:image/gif;base64,([^"]+)"', html)
        gif = base64.b64decode(encoded, validate=True)
        assert gif[:6] == b"GIF89a" and gif[-1:] == b"\x3b"
        assert struct.unpack_from("<HH", gif, 6) == (200, 120)
        payloads.append(gif)
    assert payloads[0] != payloads[1]




def test_a_dragowing_figure_fence_written_as_toon_draws_what_its_json_draws() -> None:
    """📜 The vendored DRAgoWing reads a TOON fence through its locked Ironmate copy (vendor/dragowing/vendor/ironmate), and it
    draws the same figure as the JSON fence; the site's codec loader still admits the codec whichever reads first."""
    import json
    import random
    import subprocess
    import sys

    rng = random.Random()
    ys = [round(rng.randint(1, 9) * 10 ** -rng.randint(1, 6), 9) for _ in range(5)]    # A×10^-N
    record = {"kind": "series", "args": {"x": [1, 2, 3, 4, 5], "y": ys, "name": "toon", "title": "📜", "x_title": "step"}}
    toon = rich_markdown._toon().dump_toon(record).removesuffix("\n")
    assert not toon.lstrip().startswith("{")
    fence = lambda body: f"```dragowing-figure\n{body.rstrip()}\n```\n"
    drawn = rich_markdown.render_fragment(fence(toon), build_time={}, raw_html=True)
    assert "language-dragowing-figure" not in drawn and 'class="dragowing-figure"' in drawn
    assert drawn == rich_markdown.render_fragment(fence(json.dumps(record)), build_time={}, raw_html=True)
    for name in ("ironlib/json_structure.py", "toon_format/__init__.py", "toon_format/_decoder.py"):
        assert (ROOT / "vendor/dragowing/vendor/ironmate" / name).is_file(), name
    order = (f"import sys; sys.path.insert(0, {str(ROOT)!r}); from tools import rich_markdown as rm; "
             f"rm._dragowing()._figure_record({toon!r}); rm._toon_codec(); print(sys.modules['toon_format'].__file__)")
    done = subprocess.run([sys.executable, "-c", order], capture_output=True, text=True, timeout=60, cwd=ROOT)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == str(ROOT / "vendor/toon_format/__init__.py")


def test_published_and_live_native_figures_share_narrow_default_and_authored_spacing(monkeypatch) -> None:
    """The host chooses spacing only for drawings without an authored override."""
    monkeypatch.setattr(rich_markdown, "_drawn", lambda: {})
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    dw = rich_markdown._dragowing()
    args = dict(x=[0, 1], y=[2, 3], title="観測", x_title="時間", y_title="量")
    canonical = dw.figure_fence_spec(json.dumps({"kind": "series", "args": args}))
    for explicit in (None, *dw.figure_spacing_options()):
        given = {**args, **({"spacing": explicit} if explicit else {})}
        record = {"kind": "series", "args": given}
        native = dw.figure_fence_spec(json.dumps(record), spacing="narrow")
        assert native["data"] == canonical["data"]
        for source in (dw.figure_markdown("series", to="toon", **given),
                       md.code_block(json.dumps(record, ensure_ascii=False), "dragowing-figure")):
            published = rich_markdown.render_fragment(source, build_time={}, raw_html=False, blocks=False)
            shown = rich_markdown.preview(source)
            assert rich_markdown.figure_css_once(published) == shown
            assert f'data-figure-spacing="{explicit or "narrow"}"' in shown
            assert ('data-figure-spacing-explicit="true"' in shown) == bool(explicit)
            assert "観測" in shown and "rich-fence-error" not in shown
    bad = dw.figure_markdown("series", to="toon", **args).replace("  title:", "  spacing: invalid\n  title:")
    assert "rich-fence-error" in rich_markdown.preview(bad)


def test_named_graph_styles_in_catalogue_render_same_as_the_explicit_fields(monkeypatch) -> None:
    monkeypatch.setattr(rich_markdown, "_drawn", lambda: {})
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    codec = rich_markdown._toon()
    named, = [codec.parse_toon(body)["graph"] for body in rich_markdown.TOON_FENCE.findall(rich_markdown.catalogue())
              if body.startswith("graph:") and "  node_styles" in body]
    assert named["title"] == "原稿から公開へ（名前付きスタイル）"
    explicit = dict(named)
    for key in ("styles", "node_styles", "edge_styles"):
        explicit.pop(key)
    explicit.update(node_colors=["#2563eb", "#2563eb", "#16a34a"],
                    edge_colors=["#16a34a", "#16a34a", "#b87c2d"],
                    edge_dashes=["solid", "solid", "dash"], edge_widths=[3, 3, 2])
    fence = lambda data: md.code_block(codec.dump_toon({"graph": data}).rstrip(), "toon")
    authored, plain = fence(named), fence(explicit)
    shown = rich_markdown.preview(authored)
    assert 'class="dragowing-figure"' in shown and "language-toon" not in shown
    assert shown == rich_markdown.preview(plain)
    assert rich_markdown.render_terminal(authored, color=False, width=120) == rich_markdown.render_terminal(
        plain, color=False, width=120)
    assert "language-toon" in rich_markdown.preview(fence(dict(named, node_styles=["unknown"] * 3)))


def test_exam_formula_notes_distinguish_units_from_volume_and_label_scope() -> None:
    for name in (
        "nursing-exam-formulas.md",
        "pharmacist-exam-formulas.md",
        "care-worker-exam-formulas.md",
        "nursery-teacher-exam-formulas.md",
        "civil-service-exam-formulas.md",
    ):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        html = rich_markdown.render_fragment(text, build_time={}, raw_html=True)
        assert text.count("\n```toon\n") == 47 + 1                                   # 47 formulas, and the pager at the foot
        assert len(re.findall(r"^```toon\n(?!blocks)[^\n]+\n```$", text, re.M)) == 47
        assert "<math" in html and "line-through" in html
        if name != "civil-service-exam-formulas.md":
            assert "臨床的な妥当性は未検証" in html
        if name in ("nursing-exam-formulas.md", "pharmacist-exam-formulas.md"):
            assert "実際の小児投与量を決める式としては使いません" in html
        if name == "nursing-exam-formulas.md":
            assert '"液量"*"mL" = "指示量"*~~"単位"~~/("濃度"*~~"単位"~~/"mL")' in text
            assert "インスリンの単位は、指示量を" not in text
            assert 'https://www.pmda.go.jp/files/000235749.pdf' in html
            assert "実際のボンベの使用可能時間はこの式だけでは判定できません" in html
        if name == "care-worker-exam-formulas.md":
            assert "実際の介護・食事・服薬の判断には使わないでください" in html
        if name == "nursery-teacher-exam-formulas.md":
            assert "実際の職員配置や保育の判断には使わないでください" in html


EXAM_NOTES = tuple(f"{name}-exam-formulas.md" for name in ("nursing", "pharmacist", "care-worker", "nursery-teacher", "civil-service"))
# 📐 Formulas whose units do not balance by nature (a regression, or an index read without a unit), each by a piece only it has.
EMPIRICAL = {
    '/3600)': "Mosteller: cm·kg の平方根を m² と読む回帰式",
    '/(72*"Scr"': "Cockcroft–Gault: 年齢・体重・血清値からの回帰式",
    '"Scr"^(-1.094)': "日本人の推算 GFR: べき乗の回帰式",
    '"ショック指数"': "回/min と mmHg の比を単位なしで読む指数",
    '"カウプ指数"': "g/cm² を 10 倍し単位なしで読む指数",
    '"ローレル指数"': "kg/cm³ を 10⁷ 倍し単位なしで読む指数",
}


def test_every_exam_formula_balances_in_aoi_s_unit_calculation() -> None:
    """📐 Each formula of the five exam notes, read from its fence and handed to Aoi's unitcalc (no copy of a formula, no second
    calculator). Numbers only: exact equality. Named expressions: deterministic samples check dimensional and scale consistency,
    not independent equality or correctness of coefficients. Explicit-base logarithms and normalized positive-base powers use Aoi itself.
    The separate bound-value checks below establish exact speed conversion and concentration round trips."""
    import random

    uc, rng = rich_markdown._equation_unitcalc(), random.Random(0)
    reg = uc.Reg()
    for counted in ("錠", "滴", "回", "人", "歳", "円", "単位", "月"):
        reg.add_dim(counted)
    for unit, meaning in (("日", "1 d"), ("人時", "1 人 * 1 h"), ("Osm", "1 mol")):
        reg.define(unit, uc.evaluate(meaning, reg)[0], prefixable=unit == "Osm")
    atom = r"(?:[mμk]?g|[md]?L|[ck]?m|h|min|s|日|月|m?mol|m?Eq|mOsm|mmHg|kcal|Bq|℃|%|仕事|人時|[錠滴回人歳円]|単位)"
    unit = re.compile(rf"\(?[\d.]*{atom}\)?(?:²|⁻¹)?(?:[/·]\(?[\d.]*{atom}\)?²?)*\)?")
    # a name with its index and charge: "HCO"_3^-, "Na"^+, V_d, t_(1/2)
    name = re.compile(r'(?:"[^"]*"|(?<![A-Za-z])[A-Za-zελ](?![A-Za-z]))(?:_(?:"[^"]*"|\([^()]*\)|\w))?(?:\^[+-](?!\())?')

    def written(text, values, *, units):
        def one(match):
            token = match[0].strip('"')
            if match[0][0] == '"' and unit.fullmatch(token):
                shown = re.sub(r"([\d.]+)([^\d./]+²?)", r"(\1*\2)", token).replace("℃", "K")   # a difference of temperatures
                return f"(1*{re.sub('%|仕事', '1', shown)})" if units else "1"                # % and 仕事 only mark a number
            return f"({values.setdefault(match[0], f'{rng.randint(1, 999)}e-{rng.randint(0, 6)}')})"
        return name.sub(one, text)

    seen, unbalanced, transcendental = {"numbers": 0, "names": 0, "chemistry": 0}, set(), {"log": 0, "power": 0}

    def normalized(formula):
        # The manuscript keeps recognizable powers. Aoi bounds general rational
        # powers (denominator <= 64); for these positive normalized inputs use
        # the exact identity x^a = exp(a*ln(x)), not a replacement coefficient.
        formula = re.sub(r'("Scr"|"age")\^\((-?\d+\.\d+)\)',
                         r'exp(\2*ln(\1))', formula)
        formula = formula.replace("e^(-k_e*t)", "exp(-k_e*t)")
        return re.sub(r'\(1/2\)\^\((.*)\)$', r'exp(ln(1/2)*(\1))', formula)
    for note in EXAM_NOTES:
        for line in re.findall(r"^```toon\n(.+)\n```$", (ROOT / "docs" / note).read_text(encoding="utf-8"), re.M):
            formula = line.replace("~~", "")
            if " = " not in formula:
                seen["chemistry"] += 1                                       # H₂O, Na⁺: a formula of a substance, no equation
                continue
            values, empirical = {}, {piece for piece in EMPIRICAL if piece in formula}
            transcendental["log"] += formula.count("log10(")
            transcendental["power"] += formula.count("^(")
            formula = normalized(formula)
            assert '"log"(' not in formula and "^(" not in formula, (note, line)
            left, right = formula.split(" = ")
            for _ in range(3):
                values.clear()
                (left_u, right_u), (left_n, right_n) = ([written(side, values, units=units) for side in (left, right)] for units in (True, False))
                if not values:
                    assert uc.run(f"{left_u} = {right_u}", reg)[1]["equal"] is True, (note, line)
                    break
                try:
                    balanced = uc.run(f"({right_u})*({left_n}) = ({left_u})*({right_n})", reg)[1]["equal"] is not False
                except uc.CalcError as error:
                    assert "🧭" in str(error) or "次元" in str(error), (note, line, str(error))   # units that differ, not a line unread
                    balanced = False
                assert balanced is not bool(empirical), (note, line)
            seen["names" if values else "numbers"] += 1
            unbalanced |= empirical
    assert unbalanced == set(EMPIRICAL)                                      # an exception no note uses any more goes
    assert seen == {"numbers": 22, "names": 202, "chemistry": 11} and transcendental == {"log": 5, "power": 6}, (seen, transcendental)

    # Bind real source equations to independent educational sample values.
    # Approximate transcendental values are compared to math without accepting
    # an ambiguous calculator equality result as numerical proof.
    from fractions import Fraction

    pharmacy = (ROOT / "docs/pharmacist-exam-formulas.md").read_text(encoding="utf-8")
    equations = [line.replace("~~", "") for line in re.findall(r"^```toon\n(.+)\n```$", pharmacy, re.M)]

    def evaluate_rhs(prefix, bound, expected, unit=None):
        line, = ([line for line in equations if line == prefix] or
                 [line for line in equations if line.startswith(prefix)])
        provided = dict(bound)
        expression = written(normalized(line.split(" = ", 1)[1]), provided, units=True)
        assert provided == bound, (line, provided)
        if unit:
            expression += " -> " + unit
        result = uc.run(expression, reg)[1]
        assert float(Fraction(result["mid"])) == pytest.approx(expected, rel=1e-10, abs=1e-10), (line, result)

    evaluate_rhs('"pH" = -log10', {'"H"^+': '1e-7'}, 7)
    evaluate_rhs('"pOH" = -log10', {'"OH"^-': '1e-7'}, 7)
    evaluate_rhs('"pH" = "pK"_a + log10("A"^-', {'"pK"_a': '4.75', '"A"^-': '0.1', '"HA"': '0.01'}, 5.75)
    evaluate_rhs('"pH" = "pK"_a + log10("B"', {'"pK"_a': '9.25', '"B"': '0.01', '"BH"^+': '0.1'}, 8.25)
    evaluate_rhs('"pH" = 6.1', {'"HCO"_3^-': '24', '"PCO"_2': '40'}, 6.1 + math.log10(20))
    evaluate_rhs('C*"mg/L" = C_0', {'C_0': '8', 'k_e': '0.25', 't': '4'}, 8 * math.exp(-1), "mg/L")
    evaluate_rhs('A*"Bq" = A_0', {'A_0': '64', 't': '6', 't_(1/2)': '2'}, 8, "Bq")
    # Matsuo Eq. 4: authored empirical powers are applied to dimensionless
    # normalized inputs.  The index result retains its standardized clinical
    # label; this arithmetic test does not validate applicability or dosing.
    egfr = '"eGFR"*"mL/min/1.73m²" = 194*"Scr"^(-1.094)*"age"^(-0.287)'
    for creatinine in ("1 mg/dL", "10 mg/L"):
        bound = {'"Scr"': f"({creatinine})/(1 mg/dL)", '"age"': "(50 yr)/(1 yr)"}
        evaluate_rhs(egfr, bound, 194 * 50 ** -0.287)
        evaluate_rhs(egfr + "*0.739", bound, 194 * 50 ** -0.287 * .739)
    for creatinine, age in (("0 mg/dL", "50 yr"), ("-1 mg/dL", "50 yr"),
                            ("1 mg/dL", "0 yr"), ("1 mg/dL", "-50 yr"),
                            ("1 mg", "50 yr"), ("1 mg/dL", "50 m")):
        with pytest.raises(uc.CalcError):
            evaluate_rhs(egfr, {'"Scr"': f"({creatinine})/(1 mg/dL)",
                                '"age"': f"({age})/(1 yr)"}, 0)
    # The current pinned Aoi handles these functions directly; do not
    # mistake the old dimension-only adapter for a provider limitation.
    for expression, expected in (("ln(2)", math.log(2)), ("log10(1000)", 3), ("log2(8)", 3),
                                 ("exp(1)", math.e), ("sin(pi/6)", .5), ("cos(pi/3)", .5), ("tan(pi/4)", 1)):
        assert _aoi(expression) == pytest.approx(expected, rel=1e-10, abs=1e-10), expression
    # Keep the domain and dimensional gates intact.
    for invalid in ("log(10)", "log10(0)", "log10(-1)", "log10(1 mol/L)", "exp(1 s)", "log10((1 mol/L)/(0 mol/L))", "exp(NaN)"):
        with pytest.raises(uc.CalcError):
            uc.run(invalid, reg)

    # Exact named equality is checked with independent values, not the cross-product test above.
    source = (ROOT / "docs/civil-service-exam-formulas.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\x60\x60\x60toon\n([^\n]+)\n\x60\x60\x60$", source, re.M)

    def row(prefix):
        matches = [line for line in rows if line.startswith(prefix)]
        assert len(matches) == 1, (prefix, matches)
        return matches[0].replace("~~", "")

    def exact(line, values):
        bound = {f'"{key}"': str(value) for key, value in values.items()}
        left, right = line.split(" = ")
        left, right = (written(side, bound, units=True) for side in (left, right))
        assert set(bound) == {f'"{key}"' for key in values}, (line, bound)
        return uc.run(f"{left} = {right}", reg)[1]["equal"]

    speed = row('"時速"*')
    left, right = speed.split(" = ")
    for value in ("0", "1", "10", "25/9"):
        expected = uc.run(f"({value}) m/s -> km/h", reg)[1]
        assert expected["exact"]
        values = {"時速": expected["mid"], "秒速": value}
        assert exact(speed, values) is True
        if value != "0":
            assert exact(f"{left} = ({right})*2", values) is False
            if "*3.6*" in speed:
                assert exact(speed.replace("*3.6*", "*4.6*"), values) is False

    forward = row('"濃度の百分率値" =')
    inverse = row('"食塩"*"g" = "食塩水"')
    total = row('"食塩水"*"g" = "食塩"')
    for salt, mass, percent in ((5, 100, "5"), (3, 40, "15/2"), (0, 10, "0")):
        values = {"食塩": salt, "食塩水": mass, "濃度の百分率値": percent}
        assert exact(forward, values) is True
        assert exact(inverse, values) is True
        if salt:
            assert exact(total, values) is True
            assert exact(forward.replace("*100", "*100*100"), values) is False
            assert exact(forward.replace("*100", ""), values) is False
            assert exact(inverse.replace("/100", "/100/100"), values) is False
            assert exact(inverse.replace("/100", ""), values) is False
    for formula, values in (
        (forward, {"食塩": 0, "食塩水": 0, "濃度の百分率値": 0}),
        (total, {"食塩": 0, "食塩水": 10, "濃度の百分率値": 0}),
    ):
        with pytest.raises(uc.CalcError, match="0 で割る"):
            exact(formula, values)
    assert exact(row('"混ぜた濃度の百分率値" ='),
                 {"混ぜた濃度の百分率値": "40/7", "食塩の和": 8, "全体の和": 140}) is True
    assert exact(row('"前の食塩水"*'),
                 {"前の食塩水": 100, "前の濃度の百分率値": 5,
                  "あとの食塩水": 200, "あとの濃度の百分率値": "5/2"}) is True


@pytest.mark.parametrize("tool, part, links", [
    ("maps", '<ul class="ui-list"', ["map-place", "map-lat", "map-name", "map-share"]),
    ("worlds", '<section class="ui-gallery"', ["world", "school", "nagoya", "tokyo", "osaka", "london", "paris"]),
    ("better-than-word", '<div class="ui-checklist"', []),
])
def test_workshop_manuals_use_real_parts_where_a_mock_stood(tool, part, links):
    """The part works in the help sheet (links to the live fields and areas, boxes to tick); the app itself stays single and untouched."""
    import pysaiyanweboo as ui

    source = rich_markdown.read(f"docs/site.md#{tool}")
    body, (manual, _hint) = rich_markdown.help_parts(ui, source, tool)
    sheet = manual["html"]
    assert rich_markdown.app_named(body) == rich_markdown.app_named(source) == [tool]
    assert "（モック）" not in source and "aa-mock" not in sheet and "blocks[" not in sheet
    assert sheet.count(part) == 1 and re.findall(r'<a [^>]*href="#([^"]+)"', sheet) == [*links, f"examples-{tool}"]   # 🗃️ the last one is the tool's examples
    assert sheet.count('<input type="checkbox">') == (3 if tool == "better-than-word" else 0)


def test_workshop_manuals_hold_real_parts_instead_of_drawn_controls():
    """Use the existing help sheet: its operation guides are real parts, and they do not replace the live app."""
    import pysaiyanweboo as ui

    for tool in ("maps", "worlds", "pdf-studio", "slide-studio", "simplex-cells", "model-studio", "chat", "motion", "listen-compose", "molecule", "judgment"):
        source = rich_markdown.read(f"docs/site.md#{tool}")
        before = rich_markdown.app_named(source)
        body, (manual, _hint) = rich_markdown.help_parts(ui, source, tool)
        sheet = manual["html"]
        assert rich_markdown.app_named(body) == before == [tool], tool
        assert "（モック）" not in body + sheet and 'class="aa-mock ' not in body + sheet, tool
        assert re.search(r'class="ui-(?:list|gallery|accordion)"', sheet) and "language-toon" not in sheet and "rich-fence-error" not in sheet, tool
        if tool in ("listen-compose", "molecule", "judgment"):   # rows or cards that lead to a field of the tool
            assert re.search(r'<a class="ui-(?:gallery-card|list-row)" href="#[a-z-]+">', sheet), tool


def test_document_workshop_manuals_hold_real_parts_that_lead_to_their_fields():
    """❓ The 帳票・スライド・表・3D manuals: no drawn control is left, each part is drawn, and the rows name the fields they open."""
    import pysaiyanweboo as ui

    cases = {
        "pdf-studio": ("ui-gallery", ["pdf-studio-mode", "pdf-studio-mode", "pdf-studio-preview"]),
        "slide-studio": ("ui-accordion", []),                  # a framed editor: its manual explains, it does not move the frame
        "simplex-cells": ("ui-gallery", ["data-table", "paint-cell", "palette"]),
        "model-studio": ("ui-list", ["model-source", "model-apply", "model-view"]),
    }
    for tool, (part, targets) in cases.items():
        source = rich_markdown.read(f"docs/site.md#{tool}")
        before = rich_markdown.app_named(source)
        body, (manual, _hint) = rich_markdown.help_parts(ui, source, tool)
        assert rich_markdown.app_named(body) == before == [tool], tool
        sheet = manual["html"]
        assert "（モック）" not in source and "aa-mock" not in sheet and f'class="{part}"' in sheet, tool
        assert "language-toon" not in sheet and "rich-fence-error" not in sheet, tool
        assert re.findall(r'<a class="ui-(?:gallery-card|list-row)" href="#([^"]+)"', sheet) == targets, tool
        if tool == "slide-studio":
            # The framed editor allows stylesheet hashes, not style attributes.
            assert not re.search(r'<[^>]+\sstyle=', sheet) and "<style>" not in sheet
            assert re.findall(r"<details[^>]*>", sheet)[0].endswith(" open>") and sheet.count("<details") == 2
        if tool == "model-studio":                             # 🔺 the triangle to paste is the one its table lists
            source = rich_markdown.read("docs/site.md#examples").split("details 🔢 頂点と面の関係\n")[1].split("\n::::")[0]   # 🗃️ beside the other examples
            mesh = rich_markdown._toon().parse_toon(re.search(r"```text\n(type: mesh3d\n.*?)```", source, re.S)[1])
            rows = [tuple(map(int, row)) for row in re.findall(r"^\| (\d) \| (\d) \| (\d) \| (\d) \|$", source, re.M)]
            assert rows == [(n, *point) for n, point in enumerate(zip(mesh["x"], mesh["y"], mesh["z"], strict=True))]
            assert (mesh["i"], mesh["j"], mesh["k"]) == ([0], [1], [2])



def test_chat_and_motion_manuals_use_real_parts_and_real_targets():
    """The former sketches are PSWB parts: the order of steps, the rows, and links to controls the app really has."""
    import pysaiyanweboo as ui
    from scripts import motion_lab

    controls = set(re.findall(r'\bid="([^"]+)"', motion_lab.motion_document(ui)))
    for tool, steps, rows, links in (("chat", ["機能・オプション", "例を選ぶ", "入力欄へ", "送る"], 8, 0),
                                     ("motion", ["原稿", "コマにする", "プレビュー", "書き出す"], 15, 8)):
        _body, (manual, _hint) = rich_markdown.help_parts(ui, rich_markdown.read(f"docs/site.md#{tool}"), tool)
        sheet = manual["html"]
        stepper = re.search(r'<ol class="ui-stepper".*?</ol>', sheet, re.S)[0]
        labels = re.findall(r"<li[^>]*>(.*?)</li>", stepper, re.S)
        assert len(labels) == len(steps) and all(word in label for word, label in zip(steps, labels)), tool
        assert len(re.findall(r'class="ui-list-row"', sheet)) == rows, tool
        targets = re.findall(r'<a class="ui-list-row" href="#([^"]+)"', sheet)
        assert len(targets) == links and set(targets) <= controls, (tool, set(targets) - controls)
        assert "rich-fence-error" not in sheet and "language-toon" not in sheet, tool


def test_avatar_candidates_preserve_the_ball_and_use_only_inert_design_parts():
    source = rich_markdown.catalogue()
    section = source.split("### 会話状態とアバター選択のUI設計候補", 1)[1].split("### スマホの会話・添付・動画のコメント欄", 1)[0]
    specs = [rich_markdown._toon().parse_toon(fence) for fence in rich_markdown.TOON_FENCE.findall(section)]
    layout, morph = [item["frames"]["frames"] for item in specs if "frames" in item]
    assert len(layout) == 3 and len(morph) == 4
    for i, frame in enumerate(layout):
        parts = frame["ui-mock"]["parts"]
        by_kind = {part["kind"]: part for part in parts}
        assert by_kind["input"]["text"] == "未送信の下書き"
        assert [part["text"] for part in parts if part["kind"] == "bubble"] == ["図の要点を確認して", "資料を見ています。"]
        assert ("nav" in by_kind) == ("fab" in by_kind) == (i < 2)
        assert ("buttons" in by_kind) == (i == 2)
    shapes = [next(part for part in frame["ui-mock"]["parts"] if part["kind"] == "image") for frame in morph]
    assert [shape["dots"] for shape in shapes] == [[[0, 0, 1]]] * 4
    assert [len(shape.get("lines", [])) for shape in shapes] == [0, 1, 2, 1]
    # Every foreground point is inside the unchanged sphere: the provider's
    # automatic viewBox is therefore stable, without generated dimensions.
    for shape in shapes:
        for line in shape.get("lines", []):
            assert all(x*x + y*y < 1 for x, y in zip(line[::2], line[1::2], strict=True))
    # 🧱 the chooser is real parts: one tab of outlines, one of colours, each card the face itself
    chooser, = next(spec["blocks"] for spec in specs if "blocks" in spec)
    assert chooser["type"] == "tabs" and [tab["label"] for tab in chooser["tabs"]] == ["輪郭", "配色"]
    outlines, palette = [tab["blocks"][0]["items"] for tab in chooser["tabs"]]
    assert {item["title"] for item in outlines} == {"丸", "雲", "花", "四角", "三角", "ひし形", "ハート", "しずく", "もこもこ"}
    faces = [face for item in outlines + palette for face in item["blocks"]]
    assert len(faces) == 15 and {face["shape"] for face in faces[:9]} == {
        "round", "cloud", "flower", "square", "triangle", "diamond", "heart", "drop", "blob"}
    assert [item["title"] for item in palette] == ["青", "紫", "緑", "橙", "黄", "銀"]
    assert [face["colors"]["head"] for face in faces[9:]] == ["#93c5fd", "#c4b5fd", "#86efac", "#fdba74", "#fde68a", "#cbd5e1"]
    # one thing varies at a time: the outline at one colour, then the colour at one outline, the same eyes and mouth throughout
    assert {face["colors"]["head"] for face in faces[:9]} == {"#93c5fd"} and {face["shape"] for face in faces[9:]} == {"round"}
    assert {(face["type"], face["style"], face["eyes"], face["mouth"], face["cheeks"]) for face in faces} == {("face", "solid", "dots", "none", "none")}
    scene = next(spec["scene"] for spec in specs if "scene" in spec)
    body = [layer for layer in scene["layers"] if layer["id"] in ("plain-body", "ringed-body")]
    assert all(layer["kind"] == "ellipse" and layer["w"] == layer["h"] == 56 and layer["fill"] == faces[0]["colors"]["head"] for layer in body)
    ring = next(layer for layer in scene["layers"] if layer["id"] == "ring")
    assert ring["kind"] == "ellipse" and ring["strokeWidth"] > 0 and ring["w"] > body[1]["w"]

    html = rich_markdown.render_fragment(section, build_time={})
    assert "language-toon" not in html and "rich-fence-error" not in html
    figures = re.findall(r'<figure class="aa-mock [^>]*>.*?</figure>', html, re.S)
    assert len(figures) == 7 and html.count('class="aa-guide"') == 2
    assert html.count('class="ui-gallery-card"') == html.count('<svg class="ui-face"') == 15 and html.count('type="radio"') == 2 + 3 + 4
    for figure in figures:
        assert 'role="img"' in figure and 'aria-label=' in figure
        assert not re.search(r'<(?:button|input|select|textarea|form|script|a|img|video|audio)\b', figure)
    drawn = figures[3:7]
    assert len({re.search(r'<svg viewBox="([^"]+)"', figure)[1] for figure in drawn}) == 1
    assert len({re.search(r'<circle [^>]+/>', figure)[0] for figure in drawn}) == 1
    assert [figure.count("<polyline ") for figure in drawn] == [0, 1, 2, 1]
    assert html.count('class="rich-studio-image"') == 1
    assert '顔のない球体' in html and '輪つき球' in html
    terminal = rich_markdown.render_terminal(section, color=False, width=70)
    for label in ("中央アバター型", "左寄せチップ型", "かな入力中", "未送信の下書き",
                  "待機・球", "思考・前景の紐", "検索・前景の虫眼鏡", "完了・前景の印",
                  "もこもこ", "配色", "輪つき球"):
        assert label in terminal and label in unmarked(html)


def test_phone_mock_examples_preserve_attachment_state_and_reply_parent_in_both_projections():
    source = rich_markdown.catalogue()
    section = source.split("### スマホの会話・添付・動画のコメント欄（UI設計の見本）", 1)[1].split("### 科学・編集工房の設計例", 1)[0]
    html = rich_markdown.render_fragment(section, build_time={})
    figures = re.findall(r'<figure class="aa-mock aa-mock-phone"[^>]*>.*?</figure>', html, re.S)
    assert len(figures) == 4 and html.count('class="aa-guide"') == 2
    for figure in figures:
        assert 'role="img"' in figure and 'aria-label=' in figure
        assert not re.search(r'<(?:button|input|select|textarea|form|script|a|img|video|audio)\b', figure)
    assert "data-mock-right" in figures[0] and "未送信の下書き" in figures[1]
    assert "aa-mock-reaction" in figures[0] and "❤️" in figures[0]
    for figure in figures[:4]:
        assert "aa-mock-statusbar" in figure and "aa-mock-appbar" in figure and "aa-mock-avatar" in figure
    for figure in figures[2:4]:
        assert all(label in figure for label in ("資料を確認中", "参照資料を整理して", "…", "■ 停止"))
    assert "ABC" in figures[2] and "タスク" not in figures[2]
    assert "タスク" in figures[3] and "ABC" not in figures[3]
    # 🎬 the video and its comments are real parts in one phone frame: a tab each, the reply in its own bubble after its parent
    screen = re.search(r'<section class="ui-screen"[^>]*data-ui-frame="phone".*', html, re.S)[0]
    assert screen.count('class="ui-bubbles"') == 1 and screen.count('type="radio"') == 2 and 'max="300" value="195"' in screen
    parent, reply = re.findall(r"<li[ >].*?</li>", screen[screen.index('class="ui-bubbles"'):], re.S)
    assert "03:10" in parent and "data-ui-mine" not in parent and "上のコメントへの返信" in reply and "data-ui-mine" in reply
    terminal = rich_markdown.render_terminal(section, color=False, width=70)
    for label in ("添付候補・架空の観測図", "未送信の下書き", "資料を確認中", "キーボード表示", "下部ナビ表示", "■ 停止", "上のコメントへの返信", "03:10"):
        assert label in terminal and label in unmarked(html)


def test_science_editor_mock_designs_preserve_topology_and_synthetic_observations():
    source = rich_markdown.catalogue()
    section = source.split("### 科学・編集工房の設計例", 1)[1].split("### `text-art`", 1)[0]
    specs = [rich_markdown._toon().parse_toon(fence) for fence in rich_markdown.TOON_FENCE.findall(section)]
    before, after = [frame["diagram"] for part in specs if "frames" in part for frame in part["frames"]["frames"]]
    queue, = [part["diagram"] for part in specs if "diagram" in part]
    outputs = {"scan", "region", "angles"}
    assert {edge["target"] for edge in before["edges"] if edge["source"] != "rgb"} == outputs
    assert {edge["target"] for edge in after["edges"] if edge["source"] == "luma"} == outputs
    desire = [node["label"] for node in before["nodes"]]
    assert desire.count("輝度計算") == 3
    assert [node["label"] for node in after["nodes"]].count("共通輝度波形") == 1
    amounts = {node["id"]: int(node["note"].removesuffix("台")) for node in queue["nodes"]}
    assert amounts == {"in": 6 * 14, "queue": (6 - 4) * 14, "out": 4 * 14}
    assert amounts["in"] == amounts["queue"] + amounts["out"]
    assert round(100 * amounts["out"] / amounts["in"]) == 67
    scene = next(spec["scene"] for spec in specs if "scene" in spec)
    assert [layer["h"] for layer in scene["layers"] if layer["id"].startswith("water")] == [78, 43, 20]
    html = rich_markdown.render_fragment(section, build_time={})
    assert "language-toon" not in html and "rich-fence-error" not in html
    assert html.count('class="ascii-artist-card-diagram"') == 3
    assert html.count('class="rich-studio-image"') == 1
    # 🧱 no drawn control is left: the queue's numbers are real gauges and tiles, the category chooser a real filter
    assert "aa-mock" not in html
    chooser, *panel = [block for spec in specs for block in spec.get("blocks", ())]
    assert [(block["type"], block.get("value"), block.get("maximum")) for block in panel] == [
        ("progress", 6, 10), ("progress", 4, 10), ("stats", None, None), ("badges", None, None)]
    tiles = {name: value for name, value, _ in panel[2]["items"]}
    assert tiles == {"滞留": f"{amounts['queue']}台", "通過率": "約67%", "台数保存": f"{amounts['in']}台"}
    assert chooser["type"] == "filter" and chooser["one"] is True and html.count('type="radio"') == 2 + len(chooser["tags"]) + 1
    documents = {rich_markdown.page_key(path): label for path, label in rich_markdown.preset_entries()}
    assert len(chooser["items"]) == 9
    for row in chooser["items"]:                                   # each row opens a document the editor holds, by its own name
        view, _, key = row["href"].partition("?edit=")
        if row["href"] == "#pdf-studio":
            assert row["text"] in documents["document-library"]
        else:
            assert view == "#better-than-word" and row["text"] in documents[key], row
    terminal = rich_markdown.render_terminal(section, color=False, width=80)
    for label in ("共通輝度波形", "供給槽", "観測槽", "回収槽", "流入 6台/秒", "28台", "約67%", "🔬 科学"):
        assert label in terminal and label in unmarked(html)


def test_the_catalogue_names_every_part_its_providers_draw_and_a_part_shown_as_written_stays_inert() -> None:
    """🗃️ 📝's section of 例の工房 is the whole list: every figure ascii_artist and DRAgoWing name, every PySaiyanWeBoo page block and
    tool-screen pattern, and every fence language the build draws is written in it (as a fence's key or in backticks), so a part
    a provider adds fails here until it is shown there. A part it shows inside a four-backtick fence is notation only: it is
    not gathered, computed or read as the page's own."""
    from pswlib import page as psw_page, tool_screens as psw_tool_screens
    import ascii_artist as aa
    import pysaiyanweboo as ui

    dragowing = rich_markdown._dragowing()
    source, handbook = rich_markdown.catalogue(), rich_markdown.preset_documents()[rich_markdown.SOURCE]
    languages = rich_markdown._fence_renderers(md, ascii_artist=aa, dragowing=dragowing)
    written = set(re.findall(r"`([a-z][a-z0-9-]*)`", source)) | set(re.findall(r'^\s*(?:- )?"?([a-z][a-z0-9-]*)"?(?:\[\d+\])?:', source, re.M))
    written |= set(re.findall(r"^\s*(?:- )?(?:type|pattern): ([a-z][a-z0-9-]*)$", source, re.M))
    for owner, names in (("ascii_artist", aa.FIGURE_KINDS), ("DRAgoWing", dragowing.FIGURE_KINDS), ("PSWB blocks", psw_page.PAGE_BLOCKS),
                         ("PSWB tool-screen", psw_tool_screens.TOOL_SCREEN_PATTERNS), ("fence languages", languages)):
        assert not set(names) - written, (owner, sorted(set(names) - written))
    shown = "````markdown\n```toon\n{}\n```\n````\n"
    assert "```toon\ngather:\n  kind: ffss\n```" in handbook                                    # 🧲 the gather it shows is still there
    page = (ROOT / "docs" / "site.md").read_text(encoding="utf-8").split("\n# 🪄 推定・推移工房", 1)[1].split("\n# ", 1)[0]
    assert rich_markdown.toon_values(handbook + source, "ffss") == []                                           # 📗 the handbook does not run a circuit
    assert "## 🚿 水をためる" not in page and "```toon\nestimate:\n" in rich_markdown.read("docs/site.md#examples").split("✍️ 題材の書き方", 1)[1]  # 🪄 how a topic is written is on 🗃️ 例の工房, a sample there
    assert rich_markdown.motion_look(shown.format("video:\n  appearance:\n    color: red")) == {"appearance": {}, "tracks": []}
    assert rich_markdown.app_named(shown.format("app: maps")) == []


def test_the_catalogue_lists_every_face_and_its_words_as_taxontoy_classifies_them() -> None:
    """💭 The mood table is TaxOntOy's vocabulary (``taxolib/emoji-moods.toon``): a face or word added there must be written here,
    under the half that says whether the round face (PySaiyanWeBoo ``round_face_emoji``) draws it."""
    from pswlib import round_face
    moods, table = rich_markdown._emoji_moods()
    assert moods.validate(table) == []
    handbook = rich_markdown.catalogue()
    section = handbook[handbook.index('気持ちや場面の言葉から顔を選ぶこともできます'):handbook.index('`ui-mock` で絵として試した形のうち、')]
    rows = re.findall(r'^\| (\S+) \| ([^|]+?) \| ([^|]+?) \|$', section, re.M)
    words = lambda cell: () if cell == '—' else tuple(cell.split('・'))   # noqa: E731
    written = {face: (words(feelings), words(scenes)) for face, feelings, scenes in rows if face not in ('顔', '---')}
    assert written == {face['emoji']: tuple(tuple(entry['word'] for entry in face[kind]) for kind in moods.KINDS) for face in table['faces']}
    drawn = section[:section.index('ここまでが丸顔で描ける顔です')]
    assert set(round_face.round_face_emoji()) == {face for face in written if f'| {face} |' in drawn}
    assert set(round_face.round_face_emoji()) <= set(written)                     # every face the round face draws has words
    for name in list(round_face.round_face_expressions()) + [look for part in round_face.round_face_looks().values() for look in part] \
            + [item['id'] for item in round_face.round_face_wear()]:
        assert f'`{name}`' in handbook, name
    assert rich_markdown._emoji_for('かなしい') == rich_markdown._emoji_for('悲しみ') == '🙁'
    html = rich_markdown.render_fragment('```toon\nblocks[1]:\n  - type: face\n    mood: ごうきゅう\n```', build_time={})
    assert round_face.round_face_html(expression='cry') in html
    assert rich_markdown.render_terminal('```toon\nblocks[1]:\n  - type: face\n    mood: ふぁんさ\n```', color=False).strip() == '😘'
    with pytest.raises(ValueError):
        rich_markdown._emoji_for('ぬるぽ')


def test_the_catalogue_shows_each_sketch_part_as_a_real_block_or_says_it_stays_a_picture() -> None:
    """🧱 絵と本物の表: every ui-mock part and frame has one place, a named real part is a block PySaiyanWeBoo draws, and every
    block a sketch became is drawn for real in the examples (controls that work, no picture), in HTML and in the terminal."""
    from pswlib import page as psw_page
    import ascii_artist as aa
    import pysaiyanweboo as ui
    source = rich_markdown.catalogue()
    table = source[source.index("`ui-mock` で絵として試した形のうち、"):source.index("### `onto`")]
    section = source[source.index("タブを押すと、種類ごとの実物が出ます。"):source.index("`media-timeline` は、トラック")]
    ticked = lambda text: re.findall(r"`([a-z][a-z-]*)`", text)  # noqa: E731
    rows = [line.strip("| ").split(" | ") for line in re.findall(r"^\| `.*$", table, re.M)]
    sketched = [name for row in rows for name in ticked(row[0]) if name != "chrome"]
    chromes = {"window", "phone", "browser", "dialog", "handheld", "note", "plain", "watch", "tv", "paper", "panel"}
    assert sorted(sketched) == sorted(set(sketched)) and set(sketched) == set(aa._MOCK_PART_FIELDS) | chromes
    real = {name for row in rows for name in (ticked(row[0]) if row[1] == "同じ名前" else ticked(row[1]))} - {"action", "href"}
    assert real <= set(psw_page.PAGE_BLOCKS) and any(row[1] == "絵のまま" for row in rows)
    html = rich_markdown.render_fragment(section, build_time={})
    assert "language-toon" not in html and "rich-fence-error" not in html and "aa-mock" not in html
    for mark in ("ui-accordion", "ui-bubbles", "ui-checklist", "ui-breadcrumb", "ui-dialog", "ui-gallery", "ui-list", "ui-callout", "ui-rating",
                 "ui-rule", "ui-screen", "ui-stepper", "ui-tabs", "ui-switch", "ui-filter", "ui-navbar", "ui-menu", "ui-series", "ui-search"):
        assert re.search(rf'class="{mark}[" ]', html), mark
    # 3 ☑️ rows, 3 filter chips and the switch; 4 look cards and 6 workshops; the dialog and the menu
    assert html.count('type="checkbox"') == 3 + 3 + 1 and html.count('role="switch"') == 1
    assert html.count('class="ui-gallery-card"') == 4 + 6 and len(re.findall(r" popover[ >]", html)) == 2
    assert set(re.findall(r'data-ui-look="([^"]+)"', html)) == {
        "segments", "select", "wide", "buttons", "clear", "strong", "shadow", "clear strong shadow"}
    assert '<form class="ui-search" role="search" method="get" action="https://github.com/search" target="_blank" rel="noopener' in html
    shelf, = [body for body in rich_markdown.TOON_FENCE.findall(rich_markdown.read("docs/site.md")) if body.startswith("tools[")]
    tools = rich_markdown._toon().parse_toon(shelf)["tools"]
    linked = {href.partition("?")[0] for href in re.findall(r'href="#([^"]+)"', html)}
    # 🧭 a link goes to a tool's page or to a heading of the catalogue, by the id it is drawn with
    whole = rich_markdown.render_fragment(source, build_time={}, heading_ids=True)
    headings = set(re.findall(r'<h[1-6] id="([^"]+)">', whole))
    pages = {tool["id"] for tool in tools}
    assert linked & pages and linked & headings and linked <= pages | headings
    everywhere = {href.partition("?")[0] for href in re.findall(r'href="#([^"]+)"', whole)}
    assert everywhere <= pages | headings, everywhere - pages - headings
    # 🔎 the finder names every kind the catalogue shows, each row leading to that kind's own heading
    finder = whole[whole.index("何を見せる？</b>"):whole.index("Markdown の記法</h3>")]
    named = {ident: kind for ident, kind in re.findall(r'<li[^>]*><a class="ui-list-row" href="#([^"]+)">.*?<span>([^<]+)</span>', finder)}
    shown = {ident: re.sub("<[^>]+>", "", text) for ident, text in re.findall(r'<h3 id="([^"]+)">(.*?)</h3>', whole) if not re.match(r"[^\w<]", text)}
    assert named.keys() == shown.keys() and all(shown[ident].startswith(kind + "：") for ident, kind in named.items() if re.fullmatch("[a-z-]+", kind))
    # 📗 and the handbook's own strip leads to each of its sections, its links to a heading of its own, a tool's page or a tool's examples
    guide = rich_markdown.render_fragment(rich_markdown.preset_documents()[rich_markdown.SOURCE], build_time={}, heading_ids=True)
    bar, = re.findall(r'<nav class="ui-navbar"[^>]* data-ui-look="sticky sections">.*?</nav>', guide, re.S)
    assert len(re.findall(r'href="#', bar)) == guide.count('<details class="ui-nav-section"') > 30 and guide.index(bar) < guide.index("<h2 ")
    headings = set(re.findall(r'<h[1-6] id="([^"]+)">', guide))
    assert {href.partition("?")[0] for href in re.findall(r'href="#([^"]+)"', guide)} <= pages | headings | {f"examples-{page}" for page in pages}
    terminal = rich_markdown.render_terminal(section, color=False)
    assert "```" not in terminal and all(word in terminal for word in (
        "原稿を直す 1 / 3", "★★★★☆", "[開く] <#pdf-studio>", "🔘 🖥️ 端末での見え方", "▶ 🧱 部品", "https://github.com/search?type=repositories&q="))


def test_handbook_text_art_cell_font_keeps_literal_text() -> None:
    """Mixed boxes default to fixed cells; tables keep explicit font selection, without changing copied text."""
    from html import unescape

    source = rich_markdown.catalogue()
    assert "`font`（`mono`・`cell-mono`、非ASCIIの箱は省略時も固定セル）" in source
    fixed, = [body for body in rich_markdown.TOON_FENCE.findall(source)
              if body.startswith("text-art:\n  art: table\n") and "font: cell-mono" in body]
    baseline = fixed.replace("  font: cell-mono\n", "")
    explicit = fixed.replace("font: cell-mono", "font: mono")
    variants = [rich_markdown.render_fragment(f"```toon\n{body}\n```\n", build_time={})
                for body in (baseline, explicit, fixed)]
    assert variants[0] == variants[1]
    pre = [re.search(r"<pre\b[^>]*>(.*?)</pre>", rendered, re.S)[1] for rendered in variants]
    literal = lambda body: unescape(re.sub(r"<[^>]+>", "", body))
    assert literal(pre[0]) == literal(pre[2])
    assert "長い見出し：本数" in literal(pre[2]) and "12" in literal(pre[2])
    assert "display:inline-block;width:" not in pre[0]
    assert "display:inline-block;width:" in pre[2]
    assert all("rich-fence-error" not in rendered for rendered in variants)

    for text in ("本日は休館です", "左に寄せる\\nleft"):
        body = 'text-art:\n  art: box\n  text: "' + text + '"\n'
        boxes = [rich_markdown.render_fragment(f"```toon\n{body}{font}```\n", build_time={})
                 for font in ("", "  font: cell-mono\n", "  font: mono\n")]
        box_pre = [re.search(r"<pre\b[^>]*>(.*?)</pre>", rendered, re.S)[1] for rendered in boxes]
        assert literal(box_pre[0]) == literal(box_pre[1]) == literal(box_pre[2])
        assert "display:inline-block;width:" in box_pre[0] and "display:inline-block;width:" in box_pre[1]
        assert "display:inline-block;width:" not in box_pre[2]
        assert all("rich-fence-error" not in rendered for rendered in boxes)


def test_examples_json_tree_uses_direct_toon_in_html_and_terminal():
    import ascii_artist as aa
    from html import unescape

    source = rich_markdown.read("docs/site.md#examples")
    bodies = [body for body in rich_markdown.TOON_FENCE.findall(source)
              if body.startswith("text-art:\n  art: json-tree\n")]
    expected = [
        {"名前": "りんご", "色": ["赤", "緑"]},
        {"本": {"題": "星の地図", "ページ": 240, "貸出中": False, "返却日": None},
         "棚": ["A-3", "B-1"]},
    ]
    assert len(bodies) == len(expected)
    for body, value in zip(bodies, expected, strict=True):
        data = rich_markdown._toon().parse_toon(body)["text-art"]
        assert "source" not in data and json.dumps(data["data"], ensure_ascii=False) == json.dumps(value, ensure_ascii=False)
        shown = aa.json_tree(json.dumps(value, ensure_ascii=False), charset=data.get("charset", "unicode"))
        fence = f"```toon\n{body}\n```\n"
        rendered = rich_markdown.render_fragment(fence, build_time={})
        pre = re.search(r"<pre\b[^>]*>(.*?)</pre>", rendered, re.S)
        assert pre and unescape(re.sub(r"<[^>]+>", "", pre[1])) == shown
        assert "rich-fence-error" not in rendered
        terminal = rich_markdown.render_terminal(fence, color=False, width=160)
        assert shown in terminal



def test_the_catalogue_lists_every_field_a_figure_takes() -> None:
    """📖 The catalogue's 項目の一覧 is the whole list of what a ``toon`` figure can carry: every field name ascii_artist's
    validators accept is in its table, and each DRAgoWing constructor's row names all of its arguments, the ones without a
    default under 必ず書く. A field a provider adds fails here until the catalogue lists it."""
    from pswlib import page as psw_page
    import ast
    import inspect

    import ascii_artist as aa

    dragowing = rich_markdown._dragowing()
    source = rich_markdown.catalogue()
    listed = source[source.index("### 📖 項目の一覧"):source.index("### 🏷️ フェンスの言語")]
    tables = dict(re.findall(r"^#### ([^\n]+)\n(.*?)(?=^#### |\Z)", listed, re.M | re.S))
    ticked = lambda text: set(re.findall(r"`([^`]+)`", text))  # noqa: E731

    fields = {"title", "sources_label", "sources", "steps", "connector", "align", *aa._FLOW_FIELDS, *aa._FRAME_BODIES}
    for call in ast.walk(ast.parse(inspect.getsource(aa))):
        if isinstance(call, ast.Call) and getattr(call.func, "id", "") in ("_figure_fields", "_axis_fields"):
            fields |= {node.value for arg in call.args[1:] for node in ast.walk(arg)
                       if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    for kind, (required, optional) in aa._MOCK_PART_FIELDS.items():
        fields |= {kind, *required, *optional}
    assert len(fields) > 100 and not fields - {"schema", "data"} - ticked(tables["✏️ 文字の図"])
    # A global union would miss a field documented under the wrong part.
    mock_table = tables["✏️ 文字の図"].split("`ui-mock` の `parts` は", 1)[1].split("`grid` は", 1)[0]
    mock_rows = {}
    for line in mock_table.splitlines():
        if not line.startswith("| `") or line.startswith("| `kind` |"):
            continue
        _, kind, required, optional, _ = line.split("|")
        for name in ticked(kind):
            mock_rows[name] = (ticked(required), ticked(optional))
    assert set(mock_rows) == set(aa._MOCK_PART_FIELDS)
    for kind, (required, optional) in aa._MOCK_PART_FIELDS.items():
        documented_required, documented_optional = mock_rows[kind]
        top_level = set(required) | set(optional)
        assert documented_required & top_level == set(required), kind
        assert documented_optional & top_level == set(optional), kind
    # 🧱 a page block: its row names every field it takes (a tool-screen's fields go by its pattern), under the halves that hold
    import pysaiyanweboo as ui
    block_table = tables["🧱 そのほかの部品"].split("`blocks` の1件は", 1)[1].split("クイズの選択番号", 1)[0]
    block_rows = {}
    for line in re.findall(r"^\| `.*$", block_table, re.M):
        _, kinds, required, optional, _ = line.split("|")
        for name in ticked(kinds) - {"type"}:
            assert name not in block_rows, name
            block_rows[name] = ticked(required) | ticked(optional)
    assert set(block_rows) == set(psw_page._STATIC_PAGE_BLOCKS) | {"quiz"}
    for kind in psw_page._STATIC_PAGE_BLOCKS - {"tool-screen"}:
        assert not {name for name in psw_page._PAGE_BLOCK_FIELDS[kind] if name[0] != "_"} - {"type"} - block_rows[kind], kind
    assert {"clear", "strong", "shadow"} == psw_page._BLOCK_LOOKS <= ticked(block_table)

    rows = {row[1]: row[0].split("|") for row in re.finditer(r"^\| `([a-z-]+)` \|.*$", tables["📈 グラフの部品"], re.M)}
    assert set(rows) == set(dragowing.FIGURE_KINDS)
    for kind, build in dragowing.FIGURE_KINDS.items():
        takes = inspect.signature(build).parameters
        assert not set(takes) - ticked("|".join(rows[kind])), kind
        assert ticked(rows[kind][2]) & set(takes) == {name for name, one in takes.items() if one.default is one.empty}, kind


def test_an_onto_fence_is_checked_by_onto_and_drawn_as_a_card_diagram() -> None:
    """🕸️ ``onto`` is ONTO's typed graph in TOON: ONTO's ``build_graph`` refuses a repeated id or a dangling edge, ``focus``
    keeps ONTO's ``slice_graph`` neighbourhood, and what is left is ascii_artist's card diagram in HTML and in the terminal.
    The catalogue shows both forms drawn."""
    graph = ("```toon\nonto:\n  title: 果物\n{focus}  nodes[3]{{id,type,name}}:\n    apple,Food,りんご\n    orange,Food,みかん\n"
             "    fruit,Class,果物\n  edges[2]{{source,relation,target}}:\n    apple,is_a,fruit\n    {last}\n```\n")
    whole = rich_markdown.render_fragment(graph.format(focus="", last="orange,is_a,fruit"), build_time={})
    assert "ascii-artist-card-diagram" in whole and all(word in whole for word in ("りんご", "みかん", "Food", "is_a"))
    near = rich_markdown.render_fragment(graph.format(focus="  focus: apple\n", last="orange,is_a,fruit"), build_time={})
    assert "りんご" in near and "果物" in near and "みかん" not in near
    text = rich_markdown.render_terminal(graph.format(focus="", last="orange,is_a,fruit"), color=False, width=60)
    assert "りんご · is_a" in text and "Class" in text and "\x1b" not in text
    for refused in (graph.format(focus="", last="orange,is_a,ghost"),
                    graph.format(focus="", last="orange,is_a,fruit").replace("orange,Food", "apple,Food"),
                    graph.format(focus="  depth: 2\n", last="orange,is_a,fruit"),
                    graph.format(focus="  focus: nobody\n", last="orange,is_a,fruit")):
        with pytest.raises(ValueError):
            rich_markdown.render_fragment(refused, build_time={})
    catalogue = rich_markdown.catalogue()
    assert catalogue.count("```toon\nonto:") == 9 and "| `onto` |" in catalogue


def test_the_catalogue_s_panel_example_and_grid_constraints_follow_the_provider() -> None:
    import pytest

    source = rich_markdown.catalogue()
    example = re.search(r'^\x60\x60\x60toon\npanel:\n  title: グリッドと個数の合成\n.*?^\x60\x60\x60$', source, re.M | re.S)
    assert example
    html = rich_markdown.render_fragment(example[0], build_time={}, raw_html=True)
    for kind in ("ascii-artist-panel", "ascii-artist-grid", "aa-icons"):
        assert f'class="{kind}"' in html
    assert "language-toon" not in html
    toon = rich_markdown._toon()
    cases = (
        ({"panel": {"title": "x", "figures": [{"matrix": [[1]]}]}}, "invalid figure kind"),
        ({"grid": {"matrix": [[1]], "show_labels": True}}, "show_labels requires"),
        ({"grid": {"matrix": [[1]], "items": [{"value": 1, "char": "A", "color": "#123456"}],
                   "colors": [["#123456"]]}}, "mutually exclusive"),
    )
    for record, error in cases:
        with pytest.raises(ValueError, match=error):
            rich_markdown.render_fragment("\x60\x60\x60toon\n" + toon.dump_toon(record) + "\x60\x60\x60",
                                          build_time={}, raw_html=True)


def test_formulas_inside_sentences_and_cells_are_drawn_and_read_in_the_terminal() -> None:
    """∑ ``$...$`` in a sentence or a table cell: inline MathML on the page (no block), the same formula as text in the
    terminal, and a price stays a price."""
    text = "分離初速 $v_sep = gT/2$ と密度 $kg/m^3$。値段は $5 と $10。\n\n| 量 | 値 |\n| --- | --- |\n| $x_T / x_B$ | 1.351 |\n"
    html = rich_markdown.render_fragment(text, build_time={}, raw_html=True)
    drawn = re.sub(r"<math\b.*?</math>", "", html, flags=re.S)
    assert html.count("<math") == 3 and 'display="block"' not in html and "<msub>" in html and "<msup>" in html
    assert "v_sep" not in drawn and "x_T" not in drawn and "値段は $5 と $10" in drawn
    shown = rich_markdown.render_terminal(text, color=False)
    assert "$v_sep" not in shown and "kg/m³" in shown and "$5 と $10" in shown
    for name in ("moving-pendulum.md",):                             # 🎢 the note's own table cells
        page = rich_markdown.render_fragment((ROOT / "docs" / name).read_text(encoding="utf-8"), build_time={}, raw_html=True)
        cells = re.sub(r"<math\b.*?</math>", "", "".join(re.findall(r"<td>.*?</td>", page, flags=re.S)), flags=re.S)
        assert not re.search(r"[A-Za-z]_[A-Za-z]", cells), name



def test_checked_equation_preset_hides_examples_and_reviews_the_same_math():
    from html.parser import HTMLParser
    from copy import deepcopy
    from pathlib import Path

    original = (ROOT / "docs/chemistry-physics-formulas.md").read_text(encoding="utf-8")
    records = [rich_markdown._toon_codec().decode(body)["checked-equation"]
               for body in re.findall(r"^```toon\n(.*?)^```$", original, re.M | re.S)]
    assert len(records) == 21
    for record in records:
        tokens, symbols, cases = rich_markdown._equation_review(record)
        assert tokens and cases
        if symbols:
            assert len(cases) >= 2
    html = rich_markdown.render_fragment(original, build_time={})
    assert html.count('data-equation-review="verified"') == 21
    assert html.count('data-example="true"') == 31
    assert 'data-equation-review="rejected"' not in html
    assert 'line-through' in html

    class Visible(HTMLParser):
        def __init__(self):
            super().__init__()
            self.closed = 0
            self.text = []
        def handle_starttag(self, tag, attributes):
            if tag == "details":
                attrs = dict(attributes)
                assert attrs.get("data-example") == "true"
                assert "open" not in attrs
                self.closed += 1
        def handle_endtag(self, tag):
            if tag == "details":
                self.closed -= 1
        def handle_data(self, text):
            if not self.closed:
                self.text.append(text)
    visible = Visible()
    visible.feed(html)
    shown = "".join(visible.text)
    assert "273.15" in shown
    assert "25 ℃" not in shown and "298.15" not in shown and "7200" not in shown
    assert "室温を25 ℃と仮定する。" in unmarked(html)
    assert '<mi class="eq-symbol eq-symbol-0">T</mi>' in html
    assert '<span class="eq-symbol eq-symbol-0">T</span>' in html
    assert '一般証明ではない' in html and 'data-equation-scope="substitution"' in html

    temperature = next(r for r in records if r["title"] == "セルシウス温度から熱力学温度へ")
    delta = next(r for r in records if r["title"] == "温度差の換算")
    assert [x["values"] for x in temperature["examples"]] == [
        {"T":"298.15","t":"25"}, {"T":"273.15","t":"0"}, {"T":"0","t":"-273.15"}]
    assert delta["examples"][0]["values"] == {"D":"1","d":"1"}
    assert "25 ℃" in rich_markdown.render_terminal(original, color=False)

    def bad(change, template=temperature):
        value = deepcopy(template)
        change(value)
        manuscript = rich_markdown.toon_fence("checked-equation", value)
        output = rich_markdown.render_fragment(manuscript, build_time={})
        assert 'data-equation-review="rejected"' in output
        assert "<math" not in output and 'data-example="true"' not in output
        assert "非表示" in rich_markdown.render_terminal(manuscript, color=False)
    for change in (
        lambda r:r.update(equation="T/K=t+273.14"),
        lambda r:r.update(equation="T/K=t+273.15=298.15"),
        lambda r:r["examples"][0]["values"].update(T="298.14"),
        lambda r:r["examples"][0]["values"].update(T="-1",t="-274.15"),  # equality holds but below absolute zero
        lambda r:r["examples"][0].update(premise=""),
        lambda r:r["examples"][0]["values"].pop("t"),
        lambda r:r["examples"].__setitem__(1,deepcopy(r["examples"][0])),
        lambda r:r["symbols"][0].update(unit="s"),
        lambda r:r.update(source="javascript:alert(1)"),
        lambda r:r.update(equation="T/K=q+273.15"),
        lambda r:r.update(equation="T/K=t+273.15", examples=[]),
    ):
        bad(change)
    fixed = next(r for r in records if not r["symbols"])
    for expr in ("1*m=1*s", "1=2"):
        bad(lambda r,e=expr:r.update(equation=e),fixed)
    # Every digit is drawn as written, and 1e-5 as the number it is.
    for expr, drawn in (("0.10000000000000000001=0.10000000000000000001", "<mn>0.10000000000000000001</mn>"), ("1e-5=0.00001", "<msup><mn>10</mn><mrow><mo>−</mo><mn>5</mn></mrow></msup>")):
        output = rich_markdown.render_fragment(rich_markdown.toon_fence("checked-equation", fixed | {"equation": expr}), build_time={})
        assert 'data-equation-review="verified"' in output and drawn in output


def test_a_calculation_is_one_toon_part_for_any_manuscript_in_html_and_in_a_terminal():
    """🧮 ``calculation`` belongs to no tool: a note, the handbook and 📐's own examples write the same tables, Aoi works them out,
    and every row the site publishes is what its writer expected."""
    from scripts.cli_support import rich_markdown as rich
    unitcalc = rich._equation_unitcalc()
    documents = rich.preset_documents() | {key: source for key, _, source in rich.simulation_cases()}      # 📝 the notes of the editor and of 🪄
    placed = {name: rich.toon_values(text, "calculation") for name, text in documents.items()}
    placed = {name: values for name, values in placed.items() if values}
    assert {"docs/site.md#handbook", "ac-transmission"} <= set(placed)
    studio = rich.app_data(rich.read("docs/site.md#unit-studio"), "unit-studio")["calculation"]
    for value in [studio, *(value for values in placed.values() for value in values)]:
        assert all(row["ok"] for row in unitcalc.calculate(rich._calculation(value))["results"]), value.get("title")
    # ⚡ the note's hand-written switch says the numbers its table works out (P, R, V are the note's symbols here, not units)
    note, = placed["ac-transmission"]
    got = [row["shown"] for row in unitcalc.calculate(rich._calculation(note))["results"]]
    assert got == ["= 10 A", "= 200 W", "= 800 W", "= 1 A", "= 2 W", "= 998 W", "= 100"]
    assert all(answer.removeprefix("= ") in documents["ac-transmission"].split("calculation:")[0] for answer in got[:6])
    fence = rich.toon_fence("calculation", note)
    page, terminal = rich.render_fragment(fence, build_time={}), rich.render_terminal(fence, color=False, width=80)
    for answer in got:
        number, _, unit = answer.partition(" ")[2].partition(" ")
        assert (f'<td>= {number} <span class="md-unit">{unit}</span></td>' if unit else f"<td>= {number}</td>") in page and f"│ {answer} " in terminal
    assert "md-unit-si" not in page and "= 200 <span class=\"md-unit\">kg·m²·s⁻³</span>" in page      # 🔒 its own column says the SI value, once
    wrong = rich.render_fragment(rich.toon_fence("calculation", {"results": [{"expression": "6 kWh", "unit": "W"}]}), build_time={})
    assert "❌" in wrong and "次元が合わない" in wrong and "rich-fence-error" not in wrong
    # ➗ fractions and negative powers come out as the calculator answers them, on the page and in a terminal
    powers = {"(1/2)^-2": "= 4", "4^(-1/2)": "= 0.5", "5 mmol^-1 -> mol^-1": "= 5000 mol⁻¹", "1.5×10⁻³ m": "= 0.0015 m", "d^-2": "= 9 m⁻²", "0^-1": "❌ 0 で割る"}
    fence = rich.toon_fence("calculation", {"symbols": [{"symbol": "d", "value": "1/3", "unit": "m"}], "results": [{"expression": text} for text in powers]})
    page, terminal = re.sub(r"</?span[^>]*>", "", rich.render_fragment(fence, build_time={})), rich.render_terminal(fence, color=False, width=80)
    for text, answer in powers.items():
        assert f"<td><code>{text.replace('>', '&gt;')}</code></td><td>{answer}</td>" in page and re.search(rf"│ {re.escape(text)} +│ {re.escape(answer)} ", terminal), text
    with pytest.raises(ValueError, match="results は 1〜32 行"):      # a table of the wrong shape stops the build with its reason
        rich.render_fragment(rich.toon_fence("calculation", {"results": []}), build_time={})


def test_the_tables_the_site_draws_are_its_knowledge_graph_with_nothing_registered_twice():
    """🕸️ The published graph is read from the ``calculation`` tables and 🪄's topics themselves: each quantity, value, unit and use in it is
    the manuscript's, the Turtle says the same as the TOON, and a letter two manuscripts share stays two quantities."""
    from collections import Counter, defaultdict
    from ontautology_shared._onto import ontology
    from rdflib import Graph
    from scripts import pocket_lab, project_pages
    from scripts.cli_support import rich_markdown as rich, toon
    published = {path.rpartition(".")[2]: data.decode("utf-8") for path, data in project_pages.knowledge_documents().items()}
    graph = toon.parse_toon(published["toon"])
    nodes, edges = {node["id"]: node for node in graph["nodes"]}, defaultdict(set)
    for edge in graph["edges"]:
        edges[edge["source"], edge["relation"]].add(edge["target"])
    # ⚡ the note's rows come back from the graph as they are written (no row of them says it is in a graph)
    note, = rich.toon_values({key: text for key, _, text in rich.simulation_cases()}["ac-transmission"], "calculation")
    own = {node["symbol"]: ident for ident, node in nodes.items() if ident.startswith("ac-transmission/") and node.get("symbol")}
    for row in [*note["symbols"], *(row for row in note["results"] if row["symbol"])]:
        node = nodes[own[row["symbol"]]]
        assert (node["name"], node.get("expression")) == (row["label"], row.get("expression")) and edges[node["id"], "measuredIn"] == {"Unit:" + row["unit"]}
        assert edges[node["id"], "uses"] == {own[name] for name in own if re.search(rf"\b{name}\b", row.get("expression", ""))}
    # 🪄 each topic with its field, its model and every condition and value in the manuscript's order
    topics = pocket_lab.topics(rich.read("docs/site.md#simulation"))
    for topic in topics:
        spec, ident = topic["spec"], f'simulation/{topic["id"]}'
        assert nodes[ident]["name"] == topic["title"] and edges[ident, "model"] == ({f'Model:{spec["model"]}'} if "model" in spec else set())
        for row in (*spec["params"], *spec["values"]):
            node = nodes[f'{ident}/{row["name"]}']
            assert node["name"] == row["label"] and node.get("formula") == row.get("formula") and edges[node["id"], "partOf"] == {ident}
        assert all(edges[f'{ident}/{row["name"]}', "uses"] for row in spec["values"] if re.search(r"[a-z]", re.sub(r"\b(pi|sqrt|exp|ln|log10)\b", "", row["formula"])))
    assert Counter(node["type"] for node in graph["nodes"])["Topic"] == len(topics)
    assert all(edges[f'simulation/{topic["id"]}', "partOf"] == {"Tool:simulation"} for topic in topics)
    # 🔑 the key comes last: a symbol alone names several quantities, with its manuscript it names one
    letters = [{"symbol": node.get("symbol") or ident.rpartition("/")[2], "place": ident.rpartition("/")[0]} for ident, node in nodes.items() if node["type"] == "Quantity"]
    assert ontology.identity(letters, [["symbol"], ["symbol", "place"]])["key"] == ["symbol", "place"]
    # 🐢 the same statements, read by an RDF library
    said = ontology.typed_graph(Graph().parse(data=published["ttl"], format="turtle"))
    order = lambda rows: sorted(json.dumps({key: value for key, value in row.items() if value is not None}, sort_keys=True) for row in rows)
    assert order(said["nodes"]) == order(graph["nodes"]) and order(said["edges"]) == order(graph["edges"])


def test_the_catalogue_s_tables_meet_in_the_graph_only_on_a_declared_key():
    """🗝️ The tools, the repositories, the notes, the units and the faces are read from their own tables; a name written in one table is the
    row of another because a column says it is the key, the node says which, and a name no table has stops the build."""
    from collections import defaultdict
    from scripts import project_pages
    from scripts.cli_support import rich_markdown as rich, toon
    graph = toon.parse_toon(project_pages.knowledge_documents()["docs/knowledge-graph.toon"].decode("utf-8"))
    nodes, edges = {node["id"]: node for node in graph["nodes"]}, defaultdict(list)
    for edge in graph["edges"]:
        edges[edge["source"], edge["relation"]].append(edge["target"])
    site, repos = rich._toon_tables(rich.read(rich.SITE)), json.loads((ROOT / "api/repos.json").read_text(encoding="utf-8"))["repos"]
    for row in site["tools"]:   # 🧰 each row comes back
        node = nodes[f'Tool:{row["id"]}']
        assert (node["name"], node.get("text", ""), node.get("text_en", ""), node["key"]) == (row["title"], row["text"], row["text_en"], ["tools.id"])
        assert edges[node["id"], "madeFrom"] == [f"Repository:{name}" for name in row["from"].split()]
    # Independently read the authored canonical native rows, not the graph's
    # projection or the temporary generated JSON mirrors.
    assert site["profile_source"] == site["projects_source"] == "docs/front-profile-projects.toon"
    native = toon.parse_toon((ROOT / site["projects_source"]).read_text(encoding="utf-8"))
    assert native["schema"] == "portfolio-front/1"
    curated, short = {row["name"]: row for row in native["projects"]}, {row["name"]: row["label"] for row in site["project_labels"]}
    assert {node["name"] for node in nodes.values() if node["type"] == "Repository"} == {repo["name"] for repo in repos} | set(curated) | set(short)
    for repo in repos:   # 📦 three tables, one repository, and the columns that made it one
        node, own = nodes[f'Repository:{repo["name"]}'], curated.get(repo["name"], {})
        assert (node.get("description"), node.get("desc"), node.get("label")) == (repo["description"] or None, own.get("desc"), short.get(repo["name"]))
        assert set(edges[node["id"], "about"]) == {f"Keyword:{topic}" for topic in {*(repo["topics"] or ()), *own.get("topics", [])}}
        assert node["key"] == [*["projects.name"] * bool(own), *["project_labels.name"] * (repo["name"] in short), "repos.name"]
    described = {"Tool", "Repository", "Document"}   # nothing points at a tool, repository or note that no table describes
    # Required documents are scoped rows of the procedure, not links to a named site manuscript.
    # Allow exactly the authored Aoi rows, proving their scope, label and evidence, not arbitrary unkeyed documents.
    from scripts.application_assistance_ui import definition
    procedure, _, _ = definition()
    scope = "pdf-studio/" + procedure["procedure"]
    required = {f"{scope}/{row['id']}": row for row in procedure["forms"]}
    assert {node["id"] for node in nodes.values() if node["type"] in described and "key" not in node} == set(required)
    for ident, row in required.items():
        assert nodes[ident]["type"] == "Document" and nodes[ident]["name"] == row["label"]
        assert edges[ident, "partOf"] == [scope] and edges[ident, "derivedFrom"] == [f"{scope}/{row['source']}"]
    assert edges[scope, "partOf"] == ["Tool:pdf-studio"]
    assert nodes["Unit:mg/min"]["names"] and edges["Unit:mg/min", "hasDimension"] == ["Dimension:kg·s⁻¹"]
    assert edges["agent-terms-glossary/Callback", "tagged"] == ["Tag:呼ぶ", "Tag:出来事"] and edges["Feeling:笑顔", "shownBy"]
    signs, vocabulary = rich._emoji_signs()   # 🪧 every sign, and the emoji it shares with a repository, a tool or a face
    for name in (f"{area}.{key}" for area, keys in vocabulary["signs"].items() for key in keys):
        sign = signs.sign(name, vocabulary)
        shown = [f'Emoji:{sign["emoji"]}'.replace("\ufe0f", "")]   # ⚙ and ⚙️ are one key, the one QueRyu keeps names under
        assert (nodes[f"Sign:{name}"]["name"], edges[f"Sign:{name}", "shownAs"]) == (sign["word"], shown)
    assert not [ident for ident in nodes if "\ufe0f" in ident] and nodes["Emoji:⚙"]["name"] == "gear"
    names = toon.parse_toon((ROOT / "vendor/emoji_names.toon").read_text(encoding="utf-8"))["names"]   # 🔤 QueRyu's, on the emoji the site shows and no others
    emoji = {ident.partition(":")[2]: node["name"] for ident, node in nodes.items() if node["type"] == "Emoji"}
    assert emoji == {key: names.get(key, key) for key in emoji} and set(emoji) - set(names) == {"⋮", "⁝", "⋯", "═"}   # registered menu/other symbols, not emoji
    for role, icon, glyph in (("screen", "menu", "⋮"), ("places", "places", "═")):
        assert edges[f"Sign:header.{role}", "shownAs"] == edges[f"icons/site.{icon}", "shownAs"] == [f"Emoji:{glyph}"]
    assert edges["SignKind:kind.more", "shownAs"] == ["Emoji:⋯"]
    assert edges["icons/world.more", "shownAs"] == ["Emoji:⁝"]
    assert {edge["source"].partition(":")[0] for edge in graph["edges"] if edge["target"] == "Emoji:🎨"} >= {"Sign", "Repository", "Tool"}
    assert {ident.partition("/")[0] for ident in nodes if nodes[ident]["type"] == "Task"} == {"osaka-guide", "world-guide"}
    assert {node["type"] for node in nodes.values()} >= {"Place", "Sample", "Equation", "Card", "Check", "Command", "Icon", "Puzzle", "Skill"}


def test_a_song_is_one_toon_part_for_any_manuscript_in_html_and_in_a_terminal():
    """🎼 ``song`` belongs to no tool: the handbook and 🎵's own opening song write the same tables, both the page and a terminal draw
    them, and the numbers they show are the pitches and times 🎵 plays (against Aoi's unit calculation, not a second reading)."""
    from fractions import Fraction
    from scripts.cli_support import rich_markdown as rich
    model, unitcalc = rich._song_toon(), rich._equation_unitcalc()
    note, = rich.toon_values(rich.read("docs/site.md#handbook"), "song")
    fence = rich.toon_fence("song", note)
    page, terminal = rich.render_fragment(fence, build_time={}), rich.render_terminal(fence, color=False, width=90)
    plan, = [model.track_plan(track, note["key"], note["bpm"])["notes"] for track in model.read_song(note)["tracks"]]
    assert [row["note"] for row in plan] == ["C4", "E4", "G4", None, "C5"]
    rows = re.findall(r"<tr>(<td>.*?)</tr>", re.sub(r"</?span[^>]*>", "", page))
    for row, cells in zip(plan, (re.findall(r"<td>(.*?)</td>", line) for line in rows), strict=True):
        assert cells[4] == f'{row["start_us"] / 1e6:g} s' and cells[5] == f'{row["duration_us"] / 1e6:g} s' and cells[1] == (row["note"] or "")
        if row["midi"] is not None:
            shown = unitcalc.answer(f'440 Hz * 2^(({row["midi"]} - 69)/12) -> Hz')
            assert abs(float(cells[2].removesuffix(" Hz")) - float(Fraction(shown["mid"]))) <= 0.005 and f"│ {cells[2]} " in terminal
    assert "md-unit-si" not in page and "rich-fence-error" not in page
    opened = rich.app_data(rich.read("docs/site.md#listen-compose"), "listen-compose")["song"]     # 🎵 the studio's own song, placed in a manuscript
    page, terminal = rich.render_fragment(rich.toon_fence("song", opened), build_time={}), rich.render_terminal(rich.toon_fence("song", opened), color=False, width=120)
    assert "<td>vi</td><td>A4 C5 E5</td>" in page and "│ closed_hat │" in terminal
    with pytest.raises(ValueError, match="note_value must be"):      # the first tables' column is read where a song is opened, not taken for a note without a length
        rich.render_fragment(rich.toon_fence("song", {"key": "C", "bpm": 120, "notes": [{"degree": "I", "octave": 4}]}), build_time={})


def test_a_calculation_and_an_onto_table_draw_their_own_graph_on_the_page_and_in_a_terminal():
    """🕸️ ``graph: true`` draws what leads to what under the table, and ``onto`` reads any table once ``graph`` says what its columns are."""
    from scripts.cli_support import rich_markdown as rich
    note, = rich.toon_values({key: text for key, _, text in rich.simulation_cases()}["ac-transmission"], "calculation")
    assert note["graph"] is True
    fence, plain = rich.toon_fence("calculation", note), rich.toon_fence("calculation", {key: value for key, value in note.items() if key != "graph"})
    page, terminal = rich.render_fragment(fence, build_time={}), rich.render_terminal(fence, color=False, width=80)
    table = rich.render_fragment(plain, build_time={})
    assert "data-diagram-node" not in table and page.startswith(table.rstrip()[:200]) and terminal.startswith(rich.render_terminal(plain, color=False, width=80).rstrip())
    assert re.findall(r'data-diagram-node="([^"]+)"', page)[:4] == ["P", "R", "V_1", "V_2"] and "rich-fence-error" not in page
    assert "送る電力 ↓\nそのままの電圧 ↓\n100 V のときの電流\n   I_1 = 10 A" in terminal
    with pytest.raises(ValueError, match="graph is true or false"):
        rich.render_fragment(rich.toon_fence("calculation", {**note, "graph": "yes"}), build_time={})
    shop = next(value for value in rich.toon_values(rich.catalogue(), "onto") if "graph" in value)
    page = rich.render_fragment(rich.toon_fence("onto", shop), build_time={})
    assert set(re.findall(r'data-diagram-node="([^"]+)"', page)) == {"s1", "s2", "f1", "f2", "f3", "Nutrient:ビタミンC", "Nutrient:カルシウム"}
    with pytest.raises(ValueError, match="graph names no table called extra"):
        rich.render_fragment(rich.toon_fence("onto", {**shop, "extra": []}), build_time={})


def test_science_scroll_candidates_use_reviewed_cards_and_existing_calculator():
    from copy import deepcopy
    from scripts import unit_studio
    import pysaiyanweboo as ui

    def checked(source):
        """Every checked-equation the manuscript writes, by its decoded key: the quotes around the key are optional."""
        fences = [body for body in rich_markdown.TOON_FENCE.findall(source) if re.match(r'"?checked-equation"?:', body)]
        return [rich_markdown._toon_codec().decode(body)["checked-equation"] for body in fences]

    library = rich_markdown.simulation_library_html()
    calculated = [key for key, _, source in rich_markdown.simulation_cases() if rich_markdown.toon_values(source, "calculation")]
    assert len(calculated) == 3 == library.count('data-ui-scroll="table" data-scroll-label="🧮 計算（横送り）"><table>')     # ↔️ sideways, not squeezed
    cases = {key: source for key, _, source in rich_markdown.simulation_cases()}
    for key, equations, count in (("thin-lens-imaging", 2, 6), ("arrhenius-ramp", 2, 4),
                                 ("bernoulli-streamline", 1, 3)):
        assert f'data-library-case="{key}" hidden' in library
        source = cases[key]
        cards = rich_markdown.render_fragment(source, build_time={})
        assert cards.count('data-equation-review="verified"') == equations
        assert cards.count('data-example="true"') == count
        assert 'data-equation-review="rejected"' not in cards
        assert cards.count('<details class="equation-example" data-example="true">') == count
        terminal = rich_markdown.render_terminal(source, color=False)
        assert "一般証明ではない" in terminal
        records = checked(source)
        assert len(records) == equations
        for record in records:
            invalid = deepcopy(record)
            # Change only a claimed result, while retaining dimensions and premise.
            values = invalid["examples"][0]["values"]
            symbol = next(iter(values))
            values[symbol] = str(float(values[symbol]) * 2 + 1)
            invalid_html = rich_markdown.render_fragment(
                rich_markdown.toon_fence("checked-equation", invalid), build_time={})
            assert 'data-equation-review="rejected"' in invalid_html
            assert "<math" not in invalid_html

    # A wrong but dimensionally valid kinetic coefficient or a density at
    # the excluded boundary must not be presented as a verified equation.
    bernoulli, = checked(cases["bernoulli-streamline"])
    coefficient = deepcopy(bernoulli)
    coefficient["equation"] = coefficient["equation"].replace("/2", "")
    density = deepcopy(bernoulli)
    density["examples"][-1]["values"]["r"] = "0"
    for bad in (coefficient, density):
        rejected = rich_markdown.render_fragment(
            rich_markdown.toon_fence("checked-equation", bad), build_time={})
        assert 'data-equation-review="rejected"' in rejected and "<math" not in rejected

    studio = unit_studio.unit_panel(ui)["tools/#unit-studio"]
    for label, expr, result in (
        ("薄レンズの像距離", "1/(1/(0.1 m)-1/(0.3 m)) -> m", "3/20"),
        ("一次反応の外部温度", "290 K+0.8 K/s*10 s -> K", "298"),
        ("流線の静圧差", "(1000 kg/m^3)*((2 m/s)^2-(1 m/s)^2)/2 -> Pa", "1500"),
    ):
        from html import escape
        assert re.search(rf'<option value="{re.escape(escape(expr, quote=True))}" title="[^"]+">{label}</option>', studio)   # 📚 a sample of the page
        answer = rich_markdown._equation_unitcalc().answer(expr)
        assert answer["ok"] and answer["exact"] and answer["mid"] == result
    assert not rich_markdown._equation_unitcalc().answer("1/(1/(0.1 m)-1/(0.1 m)) -> m")["ok"]


def test_estimate_transition_scrolls_use_same_verified_examples_and_six_source_figures():
    import math
    read = rich_markdown._toon_codec().decode
    raw = (ROOT / "vendor/estimate-transition-scrolls.md").read_text(encoding="utf-8")
    record = read(rich_markdown.TOON_FENCE.findall(raw)[0])
    assert record["schema"] == "aoi-estimate-transition-scrolls/1"
    source = rich_markdown.estimate_transition_scroll_projections()
    actual = {key: body for key, _, body in rich_markdown.simulation_cases() if key in source}
    assert actual.keys() == source.keys()
    import pysaiyanweboo as ui
    for key, count in (("thin-lens-imaging", 2), ("bernoulli-streamline", 1), ("arrhenius-ramp", 3)):
        assert actual[key].count(source[key]) == 1
        assert actual[key].index(source[key]) < actual[key].rfind("type: pager")
        html = rich_markdown.render_fragment(source[key], build_time={})
        assert html.count('class="dragowing-figure') == count
        assert "<table" in html and "有効数字6桁" in html
        wrapped = rich_markdown.estimate_transition_html(source[key], ui)
        assert wrapped.count('data-ui-scroll="row"') == 1
        assert wrapped.count('data-ui-scroll="table"') == 1
        assert wrapped.count('class="dragowing-figure') == count
        assert re.findall(r'data-figure-spacing="[^"]+"', wrapped) == re.findall(r'data-figure-spacing="[^"]+"', html)

    lens = [read(f)["checked-equation"] for f in rich_markdown.TOON_FENCE.findall(actual["thin-lens-imaging"])
            if re.match(r'"?checked-equation"?:', f)]
    for row, first, second in zip(record["thin_lens"], lens[0]["examples"], lens[1]["examples"], strict=True):
        for value, symbol, example in ((row["f"],"f",first),(row["a"],"a",first),
                                       (row["image_dist_m"],"b",first),(row["magnification"],"M",second)):
            assert math.isclose(value,float(example["values"][symbol]),abs_tol=1e-12)
    flow, = [read(f)["checked-equation"] for f in rich_markdown.TOON_FENCE.findall(actual["bernoulli-streamline"])
             if re.match(r'"?checked-equation"?:', f)]
    for row, example in zip(record["bernoulli"], flow["examples"], strict=True):
        for field,symbol in (("rho","r"),("p","p"),("q","q"),("u","u"),("v","v")):
            assert row[field]==float(example["values"][symbol])
    rate = record["arrhenius"]
    assert [row["ramp"] for row in rate["cases"]] == [0,.8]
    assert [row["rows"][1]["temperature_k"] for row in rate["cases"]] == [290,298]


def test_simulation_prose_keeps_a_wide_formula_inside_its_own_box() -> None:
    """📱 #801: on a phone (320–390 px) the 🔊 うなり formula widened .pocket-prose past the card and the page scrolled sideways."""
    from scripts import pocket_lab
    css = pocket_lab.CSS
    assert ".pocket-prose{min-width:0;max-width:100%}" in css
    assert ".pocket-prose .ui-math-scroll{max-width:100%}" in css

def test_contextual_unit_formulas_use_the_provider_for_values_roles_and_graph():
    from copy import deepcopy
    from scripts import unit_studio
    from scripts.cli_support import rich_markdown as rich
    import pysaiyanweboo as ui
    calc = rich._equation_unitcalc()
    data = rich.app_data(rich.read("docs/site.md#unit-studio"), "unit-studio")
    cases = unit_studio.formula_cases(data, calc)
    assert list(cases) == ["electrical_energy", "heat_energy", "power_level", "wavelength_energy"]
    for name, unit in (("estimated_energy_joules", "J"), ("measured_energy_joules", "J"), ("average_power_watts", "W"), ("duration_seconds", "s"), ("specific_heat_capacity_joules_per_kilogram_per_kelvin", "J/(kg*K)")):
        assert calc.name_unit(name)[0] == unit
    assert not calc.name_unit("energy_j") and not calc.answer("energy_j")["ok"]
    assert [[r["shown"] for r in checked["results"]] for _, checked in cases.values()] == [
        ["= 5400000 J", "= 4320000 J", "= 1080000 J", "= 1.5 kWh"],
        ["= 41840 J"], ["= 50"], ["= 599584916000000 Hz", "≈ 2.47968396866400 eV"]]
    value = deepcopy(cases["electrical_energy"][0])
    value["symbols"][0]["value"], value["symbols"][1]["value"], value["symbols"][2]["value"] = "100", "2", "80"
    got = calc.calculate(value)
    assert [r["shown"] for r in got["results"]] == ["= 720000 J", "= 576000 J", "= 144000 J", "= 0.2 kWh"]
    graph = rich.calculation_graph(value, "unit-studio/electrical_energy")
    assert {e["target"] for e in graph["edges"] if e["source"] == "unit-studio/electrical_energy/useful_energy" and e["relation"] == "uses"} == {
        "unit-studio/electrical_energy/efficiency", "unit-studio/electrical_energy/input_energy"}
    bad = deepcopy(value)
    bad["symbols"][2]["value"] = 101
    with pytest.raises(ValueError, match="定義域"):
        calc.calculate(bad)
    html = unit_studio.unit_panel(ui)["tools/#unit-studio"]
    assert 'data-unit-formula="electrical_energy"' in html
    assert 'data-formula-variable="efficiency"' in html and 'data-formula-variable="specific_heat"' not in html
    assert 'data-formula-result="energy_loss"' in html and "固定定数" in html and "入力変数" in html
    assert 'data-formula-result="photon_energy"' in html
    fence = rich.toon_fence("calculation", cases["heat_energy"][0])
    rendered, terminal = rich.render_fragment(fence, build_time={}), rich.render_terminal(fence, color=False, width=160)
    for label in ("入力変数", "固定定数", "計算結果", "識別名", "ΔT", "specific_heat", "41840"):
        assert label in rendered and label in terminal
    handbook = (ROOT / "docs/site.md").read_text(encoding="utf-8")
    symbol_row, = [line for line in handbook.splitlines() if line.startswith("| └ `symbols` の1行 |")]
    result_row, = [line for line in handbook.splitlines() if line.startswith("| └ `results` の1行 |")]
    # The handbook covers the current canonical calculator's row fields, not a second schema.
    assert all(f"`{key}`" in symbol_row for key in calc._SYMBOL_KEYS)
    assert all(f"`{key}`" in result_row for key in calc._ROW_KEYS)

def test_unit_studio_exact_arithmetic_uses_pinned_provider_and_native_toon():
    from scripts import unit_studio
    from scripts.cli_support import load_module, rich_markdown as rich

    codec = rich._toon()
    provider = load_module("pythdragoras", "vendor/pythdragoras.py")
    data = rich.app_data(rich.read("docs/site.md#unit-studio"), "unit-studio")
    run = lambda spec: codec.parse_toon(unit_studio.exact_arithmetic(
        codec.dump_toon(spec), provider=provider, codec=codec))
    expected = [run(case["source"]) for case in data["exact_arithmetic"]]
    assert [row["rank"] for row in expected[:2]] == [2, 1]
    assert (expected[2]["valuation"], expected[2]["absolute"]) == (2, "1/9")
    assert expected[3]["valuation"] is None and expected[3]["valuation_text"] == "+infinity"
    assert expected[3]["absolute"] == "0"
    assert run({"operation": "rank", "prime": 2,
                "matrix": [["9007199254740993","0"],["0","2"]]})["rank"] == 1
    for bad in (
        {"operation":"rank","prime":4,"matrix":[["1"]]},
        {"operation":"rank","prime":3,"matrix":[["1/3"]]},
        {"operation":"rank","prime":None,"matrix":[[1]]},
        {"operation":"rank","prime":None,"matrix":[["1/0"]]},
        {"operation":"rank","prime":None,"matrix":[["1"],["1","2"]]},
        {"operation":"valuation","prime":True,"value":"1"},
        {"operation":"valuation","prime":2,"value":"1/2","extra":True},
        {"operation":"valuation","prime":2,"value":"1.2"},
        {"operation":"rank","prime":None,"matrix":[["1"]]*17},
    ):
        with pytest.raises(ValueError):
            run(bad)
    ordinary = unit_studio.python_sources()
    exact = unit_studio.exact_python_sources()
    assert "pythdragoras.py" not in ordinary and "unit_studio.py" not in ordinary
    assert exact["pythdragoras.py"] == (ROOT / "vendor/pythdragoras.py").read_text()
    assert "ironlib/json_structure.py" in exact
