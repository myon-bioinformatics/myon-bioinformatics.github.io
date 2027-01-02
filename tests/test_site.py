"""🌐 The published site: portal links, the tools screen and the lab publication."""

import base64
import csv
import hashlib
import html
import io
import importlib.util
import json
import math
from collections import Counter
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
from fnmatch import fnmatch
from html.parser import HTMLParser
from os import walk
from pathlib import Path
from urllib.parse import quote, urlparse

import pytest
from pswlib.doors import emoji_path
from pswlib.shared import UI_FONT

ROOT = Path(__file__).resolve().parents[1]
SITE_READ = __import__('runpy').run_path(str(ROOT / 'tools/rich_markdown.py'))['read']   # 📄 a page of docs/site.md


# The front page, the demos and the project pages are generated, not committed, so pages are read from the staged site:
# the public static and generated files (scripts/project_pages.py --stage).
def _staged_site() -> tuple:
    import atexit, shutil
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    pages = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pages)
    site = Path(tempfile.mkdtemp(prefix='portfolio-site-'))
    atexit.register(shutil.rmtree, site, ignore_errors=True)
    return pages.stage_once(site), pages     # 🧵 in CI generated once per job; each worker (and the chat beside the rounds) gets a copy


SITE, PAGES = _staged_site()


def room_of(addresses, base: str = 'tools') -> dict[str, str]:
    """🐍 What a Python room holds once booted: its bundles (addresses from ``base``) written in order, as MAKIMONO's pythonRoom does."""
    room = {}
    for address in addresses:
        bundle = json.loads((SITE / base / address).read_text(encoding='utf-8'))
        assert not set(bundle) & set(room), address                             # 📦 each file is in one bundle only
        room.update(bundle)
    assert all(isinstance(room[held['same']], str) for held in room.values() if not isinstance(held, str))
    return {file: held if isinstance(held, str) else room[held['same']] for file, held in room.items()}   # ♻️ the same bytes, shipped once
# 🧰 the tools stage() built from checkouts (.test-deps/) of the repositories the cards build from (each card's build), if any
_RECEIPT = SITE / PAGES.TOOLS
MADE = json.loads(_RECEIPT.read_text(encoding='utf-8'))['made'] if _RECEIPT.is_file() else []


def test_stage_serves_published_static_files_verbatim():
    for name in ('api/repos.json', 'api/honesty.json',
                 'docs/evidence/browser.gif', 'docs/evidence/browser.json',
                 'docs/evidence/chat.gif', 'docs/evidence/home-screen.gif',
                 'tools/vendor/pswb/LICENSE', 'vendor/xprobe-LICENSE'):
        assert (SITE / name).read_bytes() == (ROOT / name).read_bytes(), name
    assert not (SITE / 'site.xml').exists() and not (SITE / 'site.config.json').exists()


def test_shared_site_controls_preserve_the_exact_inline_script():
    from pswlib.shared import module_script
    from pswlib import sources as psw_sources

    controls_source = PAGES._SKIP_JS + PAGES._NOTIFICATION_JS + PAGES.LIBRARY_CHROME_JS + PAGES.HOME_IDENTITY_JS
    door_source = psw_sources.js_source('door.js')
    shared = (
        (PAGES.SITE_CONTROLS_FILE, controls_source, module_script(controls_source), 'const skipContent=', 'one identical site controls script'),
        (PAGES.SITE_DOOR_FILE, door_source, module_script(door_source), 'addEventListener("pageshow",fill)', 'one identical door script'),
    )
    for target, source, tag, marker, _ in shared:
        assert (SITE / target).read_bytes() == source.encode('utf-8')
        for name, prefix in (('index.html', './'), (PAGES.SHELL_PAGE, '../')):
            page = (SITE / name).read_text(encoding='utf-8')
            external = f'<script type="module" src="{prefix}{target}"></script>'
            assert page.count(external) == 1 and tag not in page and marker not in page
            if target in (PAGES.SITE_CONTROLS_FILE, PAGES.SITE_DOOR_FILE):
                assert page.index(external) < page.index('id="chat-config"')

    assert not (SITE / "assets/site-face.js").exists()
    # Neither page may omit, alter or repeat any shared module.
    chrome = module_script('/* 💬 PSWB chat */')
    chat = lambda prefix: module_script(f"const config='#chat-config';import '{prefix}vendor/pswb/js/ui.js';")
    all_tags = ''.join(tag for _, _, tag, _, _ in shared)
    front = chrome + all_tags + chat('./tools/')
    host = module_script('/* PSWB views: */')
    room = module_script('const cfg = document.querySelector("#save-config"); target.addEventListener("ui-toon", toon);')
    tools = host + chrome + all_tags + room + chat('./')
    first, second, assets = PAGES.share_site_scripts(front, tools)
    chrome_tag = f'<script type="module" src="../{PAGES.CHAT_CHROME_FILE}"></script>'
    assert second.startswith(chrome_tag + room + host) and second.count(chrome_tag) == second.count(room) == 1
    actual = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')
    modules = PAGES._module_scripts(actual)
    actual_host, = [m for m in modules if '/* PSWB views:' in m.group(1)]
    actual_room, = [m for m in modules if '#save-config' in m.group(1) and 'target.addEventListener("ui-toon", toon)' in m.group(1)]
    assert actual.index(chrome_tag) < actual_room.start() < actual_host.start()
    assert first.startswith(f'<script type="module" src="./{PAGES.CHAT_CHROME_FILE}"></script>')
    for altered in (tools.replace(host, ''), tools.replace(host, host + host)):
        with pytest.raises(ValueError, match='one PSWB views module'):
            PAGES.share_site_scripts(front, altered)
    for altered in (tools.replace(room, ''), tools.replace(room, room + room)):
        with pytest.raises(ValueError, match='one save/TOON event host'):
            PAGES.share_site_scripts(front, altered)
    for target, source, tag, _, match in shared:
        assert assets[target] == source.encode('utf-8')
        for rendered, original, prefix in ((first, front, './'), (second, tools, '../')):
            assert rendered.index(f'<script type="module" src="{prefix}{target}"></script>') > 0
            assert original.count(tag) == 1
        for changed in ('', tag + tag, tag.replace('<script type="module">', '<script type="module"> ', 1)):
            with pytest.raises(ValueError, match=match):
                PAGES.share_site_scripts(front.replace(tag, changed), tools)


def test_share_site_styles_extracts_identical_head_blocks_and_fails_closed():
    """🧺 #853: contiguous identical <head> <style> blocks shared by / and /tools/ become one external CSS asset."""
    front_html = (SITE / 'index.html').read_text(encoding='utf-8')
    tools_html = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')
    shared_css = (SITE / PAGES.SITE_CHROME_CSS_FILE).read_bytes()
    assert len(shared_css) > 25_000
    for marker in ('.ui-visually-hidden', '.ui-pager', '.ui-world-home-glyph', '.ui-world[data-motion-paused]', '.ui-door', '.ui-skip-content', '[data-menu=chat]'):
        assert marker.encode('utf-8') in shared_css
    for page, prefix in ((front_html, './'), (tools_html, '../')):
        link = f'<link rel="stylesheet" href="{prefix}{PAGES.SITE_CHROME_CSS_FILE}">'
        assert page.count(link) == 1
        head = page[:page.index('</head>')]
        assert link in head
        assert '.ui-world[data-motion-paused]' not in head
        assert '.ui-world-tools .ui-world-panel{display:flex' not in head
        assert '.ui-skip-content:not(:focus)' not in head

    # Verify exact bytes, position preservation, and fail-closed handling.
    a = '<style>.shared-a{color:red}</style>'
    b = '<style>.shared-b{color:blue}</style>'
    only_f = '<style>.only-f{margin:0}</style>'
    only_t = '<style>.only-t{padding:0}</style>'
    front = f'<html><head>{only_f}{a}{b}</head><body></body></html>'
    tools = f'<html><head>{only_t}{a}{b}<style>.after{{top:0}}</style></head><body></body></html>'
    out_f, out_t, assets = PAGES.share_site_styles(front, tools)
    assert assets == {PAGES.SITE_CHROME_CSS_FILE: ('.shared-a{color:red}\n.shared-b{color:blue}\n' + PAGES.CHROME_PRINT_CSS).encode()}
    assert out_f == f'<html><head>{only_f}<link rel="stylesheet" href="./{PAGES.SITE_CHROME_CSS_FILE}"></head><body></body></html>'
    assert out_t == f'<html><head>{only_t}<link rel="stylesheet" href="../{PAGES.SITE_CHROME_CSS_FILE}"><style>.after{{top:0}}</style></head><body></body></html>'
    with pytest.raises(ValueError, match='no identical'):
        PAGES.share_site_styles(f'<html><head>{only_f}</head></html>', f'<html><head>{only_t}</head></html>')
    with pytest.raises(ValueError, match='count or order'):
        PAGES.share_site_styles(front, f'<html><head>{only_t}{b}{a}</head></html>')
    with pytest.raises(ValueError, match='count or order'):
        PAGES.share_site_styles(f'<html><head>{a}{a}{b}</head></html>', tools)
    with pytest.raises(ValueError, match='not contiguous'):
        PAGES.share_site_styles(f'<html><head>{a}{only_f}{b}</head></html>', tools)
    with pytest.raises(ValueError, match='exactly once'):
        PAGES.share_site_styles(f'<html><head>{only_f}{a}{b}</head><body>{a}</body></html>', tools)



def test_common_startup_keeps_the_shared_styles_contiguous_and_the_canonical_bootstrap_in_head():
    from pswlib import chrome, page
    from pswlib.shared import classic_script
    tag = classic_script(chrome.CHROME_STARTUP_JS)
    def built(title):
        document = page.render_document(title=title, theme="modern", trusted_html='<main>Content</main>')
        document = chrome.add_site_chrome(document, [{"label": "🏠 Home", "href": "./index.html"}],
                                          site={"face_preference": "startup-test", "favicon": "./favicon.svg"}, svg_icons=True)
        return page.add_part(document, {"css": ".ui-door-foot{clear:both}"})
    front, tools = built("Front"), built("Tools")
    with pytest.raises(ValueError, match="not contiguous"):
        PAGES.share_site_styles(front, tools)
    f, t, assets = PAGES.share_site_styles(PAGES._chrome_startup_at_head_end(front), PAGES._chrome_startup_at_head_end(tools))
    for document in (f, t):
        assert document.count(tag) == 1
        assert document.index(PAGES.SITE_CHROME_CSS_FILE) < document.index(tag) < document.index("</head>") < document.index("<body")
        assert 'data-ui-chrome-startup data-ui-chrome' in document
    assert b'[data-ui-chrome-placeholder]' in assets[PAGES.SITE_CHROME_CSS_FILE]
    for invalid in (front.replace(tag, ''), front.replace(tag, tag + tag), front.replace(tag, '').replace("</body>", tag + "</body>")):
        with pytest.raises(ValueError, match="one PSWB startup bootstrap in head"):
            PAGES._chrome_startup_at_head_end(invalid)


def test_every_button_this_site_writes_says_its_type():
    # 🔘 type="button" outside a form, type="submit" for a form's send; PySaiyanWeBoo's buttons are checked in PySaiyanWeBoo.
    untyped = re.compile(r'<button(?![^>]*\btype=)[^>]*>')
    found = [f'{path.relative_to(ROOT)}:{text.count(chr(10), 0, hit.start()) + 1}: {hit[0]}'
             for path in sorted((*(ROOT / 'scripts').glob('*.py'), *(ROOT / 'tools').glob('*.py')))
             for text in (path.read_text(encoding='utf-8'),) for hit in untyped.finditer(text)]
    assert not found, found


def test_tools_screen_keeps_judgment_hash_footer_clearance_and_chat_heading_order():
    """⚖️ Canonical judgment/sort routes; main clears the sticky foot; the closed chat title is not the first h1/h2."""
    shared_css = (SITE / PAGES.SITE_CHROME_CSS_FILE).read_text(encoding='utf-8')
    assert 'padding-bottom:calc(57px + 1.5rem)' in shared_css and 'scroll-padding-bottom:calc(57px + 1.5rem)' in shared_css
    for name, prefix in (('index.html', './'), (PAGES.SHELL_PAGE, '../')):
        page = (SITE / name).read_text(encoding='utf-8')
        assert f'<link rel="stylesheet" href="{prefix}{PAGES.SITE_CHROME_CSS_FILE}">' in page, name
        title = re.search(r'<(h2|p) class="ui-sheet-title" id="tools-chat-sheet-title"[^>]*>', page)
        assert title and title[1] == 'p' and 'role="heading"' in title[0] and 'aria-level="2"' in title[0], name
        heads = re.findall(r'<h[12]\b[^>]*>', page)
        assert heads and 'tools-chat-sheet-title' not in heads[0], name
        main = page.index('<main')
        assert page.index('id="tools-chat-sheet"') < main, name   # 💬 PSWB still binds the sheet inside the chrome menu
    shell = (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8')
    assert 'canonicalToolRoute' not in shell
    for route in ("judgment", "pyramid-sort-wave"):
        assert f'id="{route}"' in shell
        assert f'href="#{route}"' in shell or f'href="../tools/#{route}"' in shell


def test_every_view_of_the_screen_has_one_h1():
    """🔢 #620: a view this site makes is one page to its reader, so it holds one h1 (its title, or the document it shows): 🔺 the
    sort's algorithm name and 🪄 the simulations sit under the view's title. 🪐 The worlds' own head names the area instead. A view
    another repository builds (a card's ``build``) is checked there."""
    page = PAGES.whole_screen(SITE)
    made = {tool['id'] for tool in PAGES._front_module().portal_tools() if 'make' in tool}
    views = [view for view in re.finditer(r'<section id="([\w-]+)" data-ui-view\b', page)]
    assert {'simulation', 'pyramid-sort-wave', 'tetris-board', 'etch-sketch', 'rotation-studio', 'chat', 'motion'} <= made <= {view[1] for view in views}
    for view, after in zip(views, [*views[1:], None]):
        if view[1] not in made:
            continue
        body = page[view.start():after.start() if after else len(page)]
        body = re.sub(r'<(script|style|textarea)\b.*?</\1>', '', body, flags=re.S)   # 📝 what a page writes, not what it says of HTML
        expected = 0 if view[1] == 'worlds' else 1
        assert len(re.findall(r'<h1\b', body)) == expected, view[1]


def test_every_view_keeps_the_shared_figure_css_once():
    """🧹 #620: ascii_artist's ``.aa-term{`` and DRAgoWing's ``.dw-scrub{`` sit in a view's <style> at most once (``figure_css_once``
    on each view's document); 🪄 #simulation drew 18 and 13. Each view is its own inert <template>, so it keeps its own copy."""
    page = PAGES.whole_screen(SITE)
    views = list(re.finditer(r'<section id="([\w-]+)" data-ui-view\b', page))
    counts = {}
    for view, after in zip(views, [*views[1:], None]):
        styles = ''.join(re.findall(r'<style>(.*?)</style>', page[view.start():after.start() if after else len(page)], flags=re.S))
        counts[view[1]] = styles.count('.aa-term{'), styles.count('.dw-scrub{')
    assert counts['simulation'] == (1, 1)
    assert all(max(count) <= 1 for count in counts.values()), counts


def test_front_page_has_the_tabs_rules_once_and_no_page_repeats_an_id():
    """🗂️ #620: / carries PySaiyanWeBoo's tabs rules once (``market.fragment_css`` brings them with the tabs it finds), and 🆔 no id
    is written twice on / or on the screen, whose views all join one page as they open (🪄 #simulation's 3D plot drops Plotly's
    ``id="scene"`` as it draws: tests/studio_routes_browser.py checks the drawn page)."""
    from pswlib import page as psw_page
    from collections import Counter
    import pysaiyanweboo as ui
    front = (SITE / 'index.html').read_text(encoding='utf-8')
    styles = ''.join(re.findall(r'<style>(.*?)</style>', front, flags=re.S))
    assert 'data-ui-tabs' in front and styles.count(psw_page.tabs_css().strip()) == 1
    for name in ('index.html', PAGES.SHELL_PAGE):
        written = re.sub(r'<(script|style|textarea)\b.*?</\1>', '', (SITE / name).read_text(encoding='utf-8'), flags=re.S)
        ids = Counter(re.findall(r'\sid="([^"]+)"', written))
        assert ids and not [key for key, count in ids.items() if count > 1], name



def test_rotation_result_and_metric_order_is_authored_without_changing_provider_records(monkeypatch):
    import pysaiyanweboo as ui
    from scripts.cli_support import rich_markdown as rich
    from scripts.rotation_lab import comparison_metrics, read_record, rotation_panel, CYCLIC_ASSET

    source = rich.read("docs/site.md#rotation-studio")
    read = rich.read
    _, words, _ = rich.app_words(source, "rotation-studio")
    data = rich.app_data(source, "rotation-studio")
    assert comparison_metrics(data["metrics"]) == (("kinetic_energy_j", "energy_axis"), ("energy_lost_j", "loss_axis"))
    initial_record = read_record()

    def render(text):
        monkeypatch.setattr(rich, "read", lambda path, *a, **kw: text if path == "docs/site.md#rotation-studio" else read(path, *a, **kw))
        return rotation_panel(ui)

    initial = render(source)
    edited = source.replace("results[2]: comparisons,cyclotomic", "results[2]: cyclotomic,comparisons").replace(
        "  kinetic_energy_j,energy_axis\n  energy_lost_j,loss_axis",
        "  energy_lost_j,loss_axis\n  kinetic_energy_j,energy_axis")
    changed = render(edited)
    a, b = initial["tools/#rotation-studio"], changed["tools/#rotation-studio"]
    assert a.index('id="rotation-comparisons"') < a.index('id="rotation-cyclotomic"')
    assert b.index('id="rotation-cyclotomic"') < b.index('id="rotation-comparisons"')
    initial_charts, changed_charts = a.split('id="rotation-comparisons"', 1)[1], b.split('id="rotation-comparisons"', 1)[1]
    assert initial_charts.index(words["energy_axis"]) < initial_charts.index(words["loss_axis"])
    assert changed_charts.index(words["loss_axis"]) < changed_charts.index(words["energy_axis"])
    assert initial[CYCLIC_ASSET] == changed[CYCLIC_ASSET]
    assert read_record() == initial_record
    for invalid in ([{"field": "kinetic_energy_j", "axis": "loss_axis"}, data["metrics"][1]],
                    [data["metrics"][0], data["metrics"][0]], [data["metrics"][0]],
                    [{"field": "unreviewed", "axis": "energy_axis"}, data["metrics"][1]]):
        with pytest.raises(ValueError, match="each provider field"):
            comparison_metrics(invalid)
    with pytest.raises(ValueError, match="each region once"):
        render(source.replace("results[2]: comparisons,cyclotomic", "results[2]: comparisons,comparisons"))


def test_rotation_replay_uses_same_locked_aoi_records_and_draw():
    from scripts.rotation_lab import read_record
    record = read_record()
    panel = shell_panel("rotation-studio")
    assert panel.count('id="rotation-studio-demo"') == 1
    assert 'id="rotation-comparisons"' in panel and '端末内の画像' in panel
    projected = json.loads(re.search(r'<script type="application/json" data-rotor-record>(.*?)</script>', panel, re.S)[1])["data"]
    for model in record["models"]:
        for case in model["cases"]:
            shown = projected[model["assumptions"]["id"]][case["id"]]
            assert shown["rows"] == case["rows"]
            assert shown["drag_b"] == case["drag_b"]
    assert sum(len(c["rows"]) for m in record["models"] for c in m["cases"]) == 732
    # The displayed metal appearance is not an iron-density measurement.
    import math
    ball = next(m["assumptions"] for m in record["models"] if m["assumptions"]["id"] == "ball")
    volume = 4 * math.pi * ball["radius_m"] ** 3 / 3
    manuscript = SITE_READ("docs/site.md#rotation-studio")
    assert f'{ball["mass_kg"] / volume / 1000:.3f} g/cm³' in manuscript
    assert f'{7874 * volume:.3f} kg' in manuscript  # NIST's reference density, not the recorded preset
    assert "鉄の密度に基づく値ではない" in manuscript and "抵抗係数 b そのものではない" in manuscript
    # DRAW renders all six views from the very same samples.
    charts = panel.split('id="rotation-comparisons"', 1)[1]
    assert charts.count('class="dragowing-figure') >= 6
    assert not (SITE / "tools/rotation-studio/index.html").exists()


def test_rotation_cyclotomic_projects_verified_record_without_recalculating():
    from copy import deepcopy
    from scripts.cli_support import rich_markdown as rich
    from scripts.rotation_lab import (read_cyclotomic_record, cyclic_case_source,
                                      cyclotomic_source, CYCLIC_ASSET, CYCLIC_DEFAULT)
    record, digest, href = read_cyclotomic_record()
    _, words, _ = rich.app_words(rich.read("docs/site.md#rotation-studio"), "rotation-studio")
    assert [a["order"] for a in record["angles"]] == list(range(1,17))
    assert [a["order"] for a in record["angles"] if "integer_points" in a] == [1,2,3,4,6]
    for angle in record["angles"]:
        source = cyclic_case_source(angle, words)
        body, = rich.TOON_FENCE.findall(source)
        args = rich._toon().parse_toon(body)["multi-series"]
        assert args["equal_axes"] and (args["width"],args["height"],args["font_size"]) == (384,420,22)
        actual = args["series"][0]
        assert list(map(list,zip(actual["x"],actual["y"]))) == angle["points"]
        assert angle["phase_indices"] == [*range(angle["order"]),0]
        assert angle["points"][0] == angle["points"][-1]
        assert "単位元" in source and "一周後" in source
        if "integer_points" in angle:
            assert angle["integer_points"][0] == angle["integer_points"][-1]
        spec = rich._dragowing().figure_fence_spec(json.dumps({"kind":"multi-series","args":args}),spacing="narrow")
        assert spec["layout"]["yaxis"]["scaleanchor"] == "x"
        assert spec["layout"]["yaxis"]["scaleratio"] == 1
    source = cyclotomic_source(record, words, href)
    body, = rich.TOON_FENCE.findall(source)
    monomial = record["monomial"]
    assert monomial["operator_order"] == 4
    assert [c["id"] for c in monomial["cases"]] == ["generic","fixed","mixed_scale"]
    assert [c["return_step"] for c in monomial["cases"]] == [4,1,4]
    for index, actual in enumerate(rich._toon().parse_toon(body)["multi-series"]["series"]):
        assert list(map(list,zip(actual["x"],actual["y"]))) == [r["z"][index] for r in monomial["cases"][0]["observations"]]
    for b in record["bloch"]:
        for values in (b["reference"]["levels_by_k"],b["walk"]["bloch_energies"]):
            assert ", ".join(f"{v:.12g}" for v in values) in source
    assert "1e-12" in source and "作用素の位数" in source and href in source
    panel = shell_panel("rotation-studio")
    assert panel.count('id="rotation-cyclotomic"') == 1
    section = panel.split('id="rotation-cyclotomic"',1)[1]
    assert section.count('class="dragowing-figure') == 2   # one selected Cn and separate monomial observation
    assert f'data-record-sha="{digest}"' in section
    asset = json.loads((SITE / CYCLIC_ASSET).read_text(encoding="utf-8"))
    assert asset["record_sha256"] == digest
    assert set(asset["cases"]) == {str(n) for n in range(1,17)} - {str(CYCLIC_DEFAULT)}
    for n, markup in asset["cases"].items():
        assert markup.count('class="dragowing-figure') == 1
        assert f'aria-label="C{n}"' in markup
        assert "単位元" in markup
    assert not (SITE / "tools/rotation-studio/index.html").exists()
    malformed = deepcopy(record["angles"][0])
    malformed["points"].pop()
    import pytest
    with pytest.raises(ValueError,match="invalid canonical cyclic orbit"):
        cyclic_case_source(malformed,words)


def test_rich_markdown_publishes_composed_figures_and_the_original_in_one_view():
    panel = PAGES.view_markup(SITE, 'better-than-word')
    article = re.search(r'<article[^>]*id="rich-markdown-document"[^>]*>(.*)</article>', panel, re.S)[1]
    for rendered in ('<table', 'ascii-artist-checklist', 'dragowing-figure', 'ui-card', '<math',
                     'ascii-artist-grid', 'ascii-artist-card-diagram', 'data-grid-cell-label', 'data-diagram-route-label'):
        assert rendered in article, rendered
    for fence in ('ascii-figure', 'dragowing-figure', 'mathml', 'toon'):
        assert f'language-{fence}' not in article, fence
    assert 'markdown="1"' not in article
    assert 'class="ui-grid rich-markdown-math-grid"' in article
    assert 'figure.dragowing-figure :is(img,svg){display:block;max-width:none!important}' in panel + PAGES.whole_screen(SITE)
    # 🎨🧮 with MAKIMONO's Shiki and Temml built (.test-deps/makimono/modules), code is colored and TeX is MathML; else code blocks
    summoned = (ROOT / '.test-deps/makimono/modules/shiki.mjs').is_file()
    assert article.count("<math ") == 10 + summoned                                  # 🌳 one-tag examples, the TOON fraction, three formula lines and one in a sentence (the `math` trees are 🗃️'s)
    assert article.count("<math>") == 0 and article.count('<math xmlns="http://www.w3.org/1998/Math/MathML">') == 1   # the one in a sentence; the rest stand as blocks
    assert ('<pre class="shiki' in article) == summoned and article.count('<msqrt>') == summoned
    assert ('language-python' in article, 'language-latex' in article) == (not summoned, not summoned)
    assert '&#x3C;/script>' in article if summoned else '&lt;/script&gt;' in article     # the sample's tag is text either way
    assert all(f'<h4 id="{title}">{title}</h4>' in article for title in ("分数", "上下添字", "長い数式", "行列"))
    # ✍️ the Markdown is typed here (the build's drawing shows until it is), 💾 its own rows, 📂 a Word file back; no file of the sample
    import html
    source = _front()._rich_markdown().preset_documents()['docs/site.md#handbook']   # 📗 the handbook, gathered, opens first
    assert re.search(r'<textarea id="rich-markdown-source"[^>]*data-chrome-copy="Markdown 原稿"[^>]*>(.*?)</textarea>', panel, re.S)[1] == html.escape(source)
    assert 'id="rich-markdown-copy"' not in panel
    nested = re.search(r'<iframe id="rich-markdown-live" title="プレビュー" sandbox="allow-same-origin" data-ui-reloads hidden srcdoc="([^"]+)"></iframe>', panel)   # ♻️ builds again on load: its view leaves the document (#763)
    assert nested is not None
    policy_document = html.unescape(nested[1])
    assert policy_document == _front()._rich_markdown().PREVIEW_DOCUMENT
    assert '<meta http-equiv="Content-Security-Policy"' in policy_document
    assert "default-src 'none'; img-src 'self' data: blob:" in policy_document
    assert "form-action 'none'" in policy_document
    assert not (SITE / 'tools/rich-markdown/source.md').exists() and not (SITE / 'tools/rich-markdown/index.html').exists()
    shell = PAGES.whole_screen(SITE)
    own = re.search(r'<template data-chrome-view="better-than-word"[^>]*>(.*?)</template>', shell, re.S)[1]
    rich = _front()._rich_markdown()
    open_slot, save_slot = (re.search(rf'<div data-chrome-slot="{slot}">(.*?)</div>', own, re.S)[1] for slot in ("open", "save"))
    assert re.findall(r'data-chrome-action="([a-z0-9-]+)">([^<]+)<', save_slot) == list(rich.SAVES.items())   # 💾 the same order as 📂
    # 📚 the page's own pull-down at its top (as 📄 PDF工房) opens every document on 📗 the handbook; 🗂️ the whole site is also a row of 📂
    notes = [(rich.page_key(path), label) for path, label in rich.editable_preset_entries()]
    picker = re.search(r'<p class="library-picker"><label for="rich-markdown-case">📚 ライブラリから選択</label> <select class="ui-input" '
                       r'id="rich-markdown-case" name="rich-markdown-case">(.*?)</select></p>', panel)[1]
    assert re.findall(r'<option value="([a-z0-9-]+)"(?: selected)?(?: title="[^"]*")?>([^<]+)</option>', picker) == notes
    assert '<option value="handbook" selected title="' in picker and panel.index('class="library-picker"') < panel.index('id="rich-markdown-workspace"')
    assert '<option' not in open_slot
    assert not re.findall(r'data-chrome-action="([a-z0-9-]+)">([^<]+)<', open_slot)  # 📂 only opens files; 📚 has the presets
    config = json.loads(re.search(r'<script type="application/json" id="rich-markdown-config">(.*?)</script>', panel)[1])
    # Offline builds advertise no optional renderers; a wired build advertises
    # the registered grammars, not just the languages in the sample document.
    module_root = ROOT / '.test-deps/makimono/modules'
    languages = ['latex', *json.loads((module_root / 'shiki.build.json').read_text(encoding='utf-8'))['languages']] if summoned else []
    presets = {path:text for path,text in rich.preset_documents().items() if path in dict(rich.editable_preset_entries())} # only editable notes
    assert len(presets) >= 2 and presets['docs/site.md#handbook'] == source
    assert 'id="rich-markdown-preset"' not in panel                          # 📂 in the header opens them
    paged_css = config.pop('paged_css')
    assert 'break-before:page' in paged_css
    assert 'font-family:Meiryo,メイリオ,sans-serif' in paged_css
    assert 'document_library' not in config
    assert 'id="rich-markdown-fields"' not in panel and 'const fillDocumentFields' not in panel
    assert 'document-library' not in config['note_paths'] and rich.DOCUMENT_LIBRARY not in config['presets']
    fragments = config.pop('preset_fragments')
    far = config.pop('far')                                                # 🧺 heavier than the opened handbook: fetched when chosen
    assert far == {'docs/ui-mock-screens.md': 'rich-markdown/ui-mock-screens.json'}
    local = {path: text for path, text in rich.site_edits().items()
             if rich.page_key(path) not in {"pdf-studio", "better-than-word"}}
    assert len(local) == 21 and local == rich.local_manuscript_edits()
    for path, local_source in local.items():
        key = rich.page_key(path)
        assert json.loads((SITE / 'tools/rich-markdown' / f'{key}.json').read_text()) == {'text': local_source}
        assert path not in config['presets'] and path not in far
        assert f'data-local-manuscript="{key}"' in rich.edit_link(path)
        assert f'href="#{key}?edit=manuscript"' in rich.edit_link(path)
    assert 'data-local-manuscript=' not in rich.edit_link('docs/site.md#pdf-studio')
    assert 'data-local-manuscript=' not in rich.edit_link('docs/site.md#better-than-word')
    local_editor = (SITE / 'tools/rich-markdown/local-manuscript.mjs').read_text()
    local_config = json.JSONDecoder().raw_decode(local_editor.removeprefix('const CONFIG='))[0]
    assert local_config['sources'] == rich.room_addresses()
    assert local_config['files'] == {rich.page_key(path): f'rich-markdown/{rich.page_key(path)}.json' for path in local}
    for path, address in far.items():
        taken = json.loads((SITE / 'tools' / address).read_text(encoding='utf-8'))
        if path in rich.site_edits():                                      # ✏️ a page's own manuscript, drawn when it is opened
            assert taken == {'text': rich.site_edits()[path]}
            continue
        assert set(taken) == {'text', 'fragment'} and taken['text'] == presets[path]
        assert len(taken['fragment']) > len(re.search(r'id="rich-markdown-document"[^>]*>(.*?)</article>', panel, re.S)[1]) > 0
    assert set(fragments) == set(presets) - {'docs/site.md#handbook', 'docs/site-pages.md'} - set(far)   # 🗂️ the room draws the whole site
    assert config['sources'] == ['python/toon.json', 'python/words.json', 'python/cli.json', 'python/figure.json', 'python/xml.json', 'python/ooxml.json',
                                 'python/room.json', 'python/look.json', 'python/cache.json', 'python/unit.json', 'python/song.json', 'python/onto.json', 'rich-markdown/python.json'] == rich.room_addresses()   # 📦 the shared bundles first, its own last
    assert config == {'pyodide': CHAT.RUNTIME['pyodide'], 'sources': rich.room_addresses(),
                      'saves': list(rich.SAVES), 'languages': languages, 'manuscript_mib': 16,
                      'identity_suffixes': sorted(suffix for suffix, kind in rich.TEXT_FORMATS.items() if kind == 'markdown'),
                      'site_toon_sha256': hashlib.sha256((SITE / 'docs/site.toon').read_bytes()).hexdigest(),
                      'site_archive_paths': [list(row) for row in rich.site_archive_paths()],
                      # 📗 the opened manuscript ships once, as the textarea's text (checked above); the script puts it back
                      'presets': {path: text for path, text in {**rich.site_edits(), **presets}.items()
                                  if path != 'docs/site.md#handbook' and path != 'docs/site.md#pdf-studio'
                                  and path not in local and path not in far},
                      'source': 'docs/site.md#handbook',
                      'note_paths': {rich.page_key(path): path for path in presets}}
    assert 'id="rich-markdown-workspace"' in panel and 'id="rich-markdown-conversion"' in panel
    declared = re.findall(r'id="rich-markdown-(file(?:-[a-z0-9]+)?)"[^>]*accept="([^"]+)"', panel)
    assert declared == [(key, ",".join(formats)) for key, (_, formats) in rich.INPUT_FORMATS.items()]
    suffixes = [suffix for _, accept in declared for suffix in accept.split(",")]
    assert len(suffixes) == len(set(suffixes)) and set(suffixes) == set(rich.TEXT_FORMATS) | {".docx", ".b64", ".base64"}
    for name in ('shiki.mjs', 'temml.mjs', 'temml-bridge.mjs',
                 'shiki.LICENSE.txt', 'temml.LICENSE.txt', 'shiki.build.json', 'temml.build.json'):
        assert (SITE / 'tools/rich-markdown' / name).is_file() == summoned, name
    room = room_of(rich.room_addresses())                                  # 🐍 the room: this tool's module and its owners' files
    # The drawing provider's room layout derives from the locked placements.
    # Continue checking exact membership and exact bytes, without a second
    # hard-coded list of its nested source names.
    drawing_root = ROOT / 'vendor/dragowing'
    drawing_paths = {path.relative_to(drawing_root).as_posix(): path
                     for entry in json.loads((ROOT / 'vendor.lock.json').read_text())['files']
                     if (path := ROOT / entry['destination']).is_relative_to(drawing_root)}
    assert {'dragowing.py', 'dragolib/__init__.py', 'dragolib/static_svg.py'} <= drawing_paths.keys()
    assert set(room) == set(drawing_paths) | {
        'ascii_artist.py', 'cli_args.py', 'fluidlib/__init__.py', 'fluidlib/exam_science_common.py', 'fluidlib/fixedq.py', 'fluidlib/fluids.py', 'fluidlib/moniac_engine.py', 'fluidlib/rk4.py', 'ontolib/knowledgegraph.py',
        'taxolib/emoji_moods.py', 'taxolib/emoji-moods.toon',
        'ironlib/json_structure.py', 'ironlib/page_ooxml.py', 'ironlib/pptx_mapping.py', 'ironlib/slide_shell.json',
        'ironlib/xlsx_ooxml.py', 'ironlib/xlsx_spec.py', 'ironlib/xml_structure.py',
        'makimono_pyodide.py', 'markdown.py', 'pswlib/element_appearance.py', 'ironlib/html_structure.py', 'pswlib/interactive_preview.py', 'ironlib/mathml.py', 'ironlib/math-notation.toon',
        'pswlib/render_market.py', 'pswlib/studio.py', 'pswlib/slide_deck.py', 'pswlib/shared.py', 'pswlib/assets.py', 'pswlib/assets/words.toon', 'pswlib/cacherecycle.py',
        'rich_markdown.py', 'rich_markdown_drawn.json', 'unitcalc.py', 'song_toon.py', 'ssislib/signal.py', 'queryu.py',
        'toon_format/LICENSE', 'toon_format/__init__.py', 'toon_format/_api.py',
        'toon_format/_decoder.py', 'toon_format/_encoder.py', 'toon_format/_errors.py',
        'toon_format/_text.py',
    }
    cached = json.loads((SITE / 'tools/python/cache.json').read_text(encoding='utf-8'))
    from importlib.resources import files as provider_files
    assert cached == {"pswlib/cacherecycle.py": (provider_files("pswlib") / "cacherecycle.py").read_text(encoding='utf-8')}
    assert "pswlib/cacherecycle.py" not in json.loads((SITE / 'tools/rich-markdown/python.json').read_text(encoding='utf-8'))
    assert room['rich_markdown.py'] == (ROOT / 'tools/rich_markdown.py').read_text(encoding='utf-8')
    assert room['unitcalc.py'] == (ROOT / 'vendor/unitcalc.py').read_text(encoding='utf-8')
    for name, path in drawing_paths.items():
        assert room[name].encode('utf-8') == path.read_bytes()
    from importlib.resources import files
    for name in ('element_appearance.py', 'render_market.py', 'studio.py'):
        assert room[f'pswlib/{name}'].encode('utf-8') == (files('pswlib') / name).read_bytes()
    for name in ('html_structure.py', 'mathml.py', 'math-notation.toon'):                            # 🏷 Ironmate's, as PSWB holds them: installed beside pswlib
        assert room[f'ironlib/{name}'].encode('utf-8') == (Path(str(files('pswlib'))).parent / 'ironlib' / name).read_bytes()
    # 🌳 mathml reads one-tag-per-line through xml_structure: the one copy in the room is this site's own pin
    assert room['ironlib/xml_structure.py'] == (ROOT / 'vendor/ironlib/xml_structure.py').read_text(encoding='utf-8')
    assert all(room[f'ironlib/{name}'] == (ROOT / 'vendor/ironlib' / name).read_text(encoding='utf-8') for name in ('page_ooxml.py', 'pptx_mapping.py', 'slide_shell.json'))
    drawn = json.loads(room['rich_markdown_drawn.json'])                         # 🎨 every shipped preset (no page blocks: values are tables)
    assert {key.partition('\n')[0] for key in drawn} == {
        'dragowing-figure', 'mathml', 'toon',
        *(('latex', 'markdown', 'python') if summoned else ())}
    for name in ('LICENSE', '__init__.py', '_api.py', '_decoder.py', '_encoder.py', '_errors.py', '_text.py'):
        assert room[f'toon_format/{name}'] == (ROOT / 'vendor/toon_format' / name).read_text(encoding='utf-8')
    # 🔑 the cache names a fence by its language and a digest of what was typed, so it does not carry the manuscripts again:
    # what was typed is read here by drawing the shipped documents once more
    assert all(re.fullmatch(r'[a-z-]+\n[0-9a-f]{24}', key) for key in drawn)
    texts, key_of = {}, rich.fence_key
    def remembered(language, body):
        texts[key_of(language, body)] = body
        return key_of(language, body)
    rich.fence_key = remembered
    try:
        for text in rich.preset_documents().values():
            rich.render_fragment(text, drawn={}, heading_ids=True)
    finally:
        rich.fence_key = key_of
    typed = {f"{key.partition(chr(10))[0]}\n{texts[key]}": value for key, value in drawn.items() if key in texts}
    toon_drawn = {key.split('\n', 1)[1]: value for key, value in typed.items() if key.startswith('toon\n')}
    assert any('<mfrac>' in value for value in toon_drawn.values())
    assert any('dragowing-figure' in value for value in toon_drawn.values())
    assert any('ascii-artist-card-diagram' in value for value in toon_drawn.values())
    initial = {}
    rich.render_fragment(source, drawn=initial, heading_ids=True)
    import ascii_artist as aa
    mock_style = f"<style>{aa.figure_css('ui-mock')}</style>"   # 🧹 each ui-mock's own sheet, which the room's cache names instead of repeating
    assert mock_style not in room['rich_markdown_drawn.json'] and any(rich.MOCK_STYLE in value for value in drawn.values())
    assert {fence: markup.replace(mock_style, rich.MOCK_STYLE) for fence, markup in initial.items()}.items() <= drawn.items()
    # 🧹 #620: figure_css_once keeps a figure's shared <style> once per view, so the markup matches without <style> and
    # every rule of every figure's <style> is still in the view's.
    # 🆔 The view adds its name to the ids PSWB made for blocks without one (ui-tabs-…, ui-dialog-…).
    # 🖍️ The document marks the units in what a renderer drew (Markdown's mark_units_in_html), so the drawing is compared without the marks.
    bare = lambda text: re.sub(r' aria-description="[^"]*"', '', re.sub(r'\b(ui-(?:tabs|dialog|progress|fold|filter|switch|menu)-[0-9a-f]{8})-better-than-word\b', r'\1',
                               re.sub(r'<(span class="md-unit"|tspan font-weight="bold")>(.*?)</(?:span|tspan)>', r'\2',
                                      re.sub(r'<style>.*?</style>', '', text, flags=re.S))))
    kept = ''.join(re.findall(r'<style>(.*?)</style>', panel, flags=re.S))
    # 🧺 #853: a sheet most views repeat (ascii_artist's ui-mock, the manuscript panel's) is the screen's, said once for all of them
    screen = re.sub(r'<template\b.*?</template>', '', (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8'), flags=re.S)
    kept += ''.join(re.findall(r'<style>(.*?)</style>', screen, flags=re.S))
    assert screen.count(rich.MANUSCRIPT_CSS) == 1 and rich.MANUSCRIPT_CSS not in panel
    # 🧾 Native tables are projected by the screen host, never by the portable
    # renderer. Compare the entire projected fragment, including its exact
    # table body and canonical scroll wrapper, not a wrapper-stripped article.
    from pswlib import render_market as market
    assert market.scroll_markdown_tables(article) == article
    assert not re.search(r'(<div class="ui-shell-scroll" data-ui-scroll="table"[^>]*>\s*){2}', article)
    for value in initial.values():
        value = market.scroll_markdown_tables(value)
        # PSWB's outer view removes nested title tags, including a grid's
        # hover-only SVG titles. All the remaining rendered markup must match.
        published = re.sub(r'<title>[^<]*</title>', '', value)
        # ♿ #866: the Japanese tools view says aria-label="done" as 完了, including the deferred file.
        said = PAGES.japanese_tools_labels(value)
        said_published = PAGES.japanese_tools_labels(published)
        assert bare(value) in bare(article) or bare(published) in bare(article) or bare(said) in bare(article) or bare(said_published) in bare(article)
        assert all(rule.strip() in kept for css in re.findall(r'<style>(.*?)</style>', value, flags=re.S) for rule in css.split('}'))
    # The two added examples must be real provider output, not escaped source
    # or manually drawn HTML. Check the exact stair geometry and shaded spans.
    import base64
    from xml.etree import ElementTree as ET

    toon = rich._toon()
    graphs = []
    for body in toon_drawn:
        try:
            document = toon.parse_toon(body)
        except ValueError:
            continue                               # a keyless formula line is not a TOON document
        if isinstance(document, dict):
            graphs.extend(data for kind, data in document.items() if kind == 'graph')
    hub, = [data for data in graphs if data.get('title') == '1つの窓口からそれぞれの道具へ（模式）']
    assert hub['center'] == '窓口' and len(hub['nodes']) == 9
    surrounding = set(hub['nodes']) - {'窓口'}
    assert len(surrounding) == 8
    assert sorted(map(tuple, hub['edges'])) == sorted(('窓口', node) for node in surrounding)
    correspondence, = [data for data in graphs if 'before-a' in data['nodes']]
    assert correspondence['edges'] == [['before-a', 'after-a'], ['before-b', 'after-b']]
    wave_key, = [key for key in typed if key.startswith('toon\n') and '復元の完全性（模式）' in key]
    wave = toon.parse_toon(wave_key.split('\n', 1)[1])['multi-series']
    assert wave['series'][0]['x'] == [-0.5, 0.5, None, 2.5, 4.5]
    assert wave['series'][1]['x'] == [0.5, 0.5, 2.5, 2.5, None, 4.5, 4.5, 5.5]
    assert wave['series'][1]['y'] == [0, 1, 1, 0, None, 0, 1, 1]
    assert [(s['x0'], s['x1']) for s in wave['shapes']] == [(0.5, 2.5), (4.5, 5.5)]
    svg = ET.fromstring(re.search(r'<svg\b.*?</svg>', typed[wave_key], re.S)[0].replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ', 1))
    ns = '{http://www.w3.org/2000/svg}'
    # 🌗 one drawing for every theme: words and axes take the page's text colour, a line that dark paper hides is lighter there
    assert {t.get('fill') for t in svg.iter(ns + 'text')} == {'currentColor'}
    assert {line.get('stroke') for line in svg.iter(ns + 'line') if line.get('stroke-opacity')} == {'currentColor'}
    red_paths = [p for p in svg.iter(ns + 'path') if p.get('stroke') == '#b91c1c']
    assert all(p.get('style').startswith('stroke:light-dark(#b91c1c,#') for p in red_paths)
    assert len(red_paths) == 2
    for path in red_paths:
        points = [tuple(map(float, p.split())) for p in re.split(r'[ML]', path.attrib['d']) if p.strip()]
        assert all(a[0] == b[0] or a[1] == b[1] for a, b in zip(points, points[1:]))
        assert any(a[0] == b[0] and a[1] != b[1] for a, b in zip(points, points[1:]))
    bands = [r for r in svg.iter(ns + 'rect') if r.get('fill') == '#dc2626']
    assert len(bands) == 2 and all(float(r.get('fill-opacity')) == 0.12 for r in bands)
    assert float(bands[0].get('width')) == pytest.approx(2 * float(bands[1].get('width')), abs=0.1)

    flow_key, = [key for key in typed if key.startswith('toon\n') and 'ワークフローの部分再実行（模式）' in key]
    diagram = toon.parse_toon(flow_key.split('\n', 1)[1])['diagram']
    assert diagram['rows'] == [['input'], ['py', 'js'], ['rerun', 'restore'], ['join']]
    assert {(e['source'], e['target']) for e in diagram['edges']} == {
        ('input', 'py'), ('input', 'js'), ('py', 'rerun'), ('js', 'restore'),
        ('rerun', 'join'), ('restore', 'join')}
    assert all(label in typed[flow_key] for label in ('入力・変更確認', '関連テスト再実行', '検証済み結果復元', '検証結果の統合'))
    assert 'ascii-artist-card-diagram' in typed[flow_key]
    taxonomy = {}
    for key, value in toon_drawn.items():
        try:
            document = toon.parse_toon(key)
        except ValueError:
            continue
        if isinstance(document, dict):
            taxonomy.update({data['title']: (data, value) for kind, data in document.items()
                             if kind in ('checklist', 'diagram', 'panel')})
    sets, shown = taxonomy['RCC-5の集合関係（模式）']
    relations = ['equal', 'proper_subset', 'proper_superset', 'overlap', 'disjoint']
    assert [child['set-relation']['relation'] for child in sets['figures']] == relations
    assert all(f'data-set-relation="{relation}"' in shown for relation in relations)
    assert shown.count('data-set-formula=""') == 5
    for title, expected in (
        ('概念束（模式）', {('all','string'), ('all','electronic'), ('string','both'), ('electronic','both')}),
        ('分類体系の変遷（模式）', {('a','a1'), ('a','a2'), ('b','bc'), ('c','bc')}),
        ('3つの専門体系（模式）', {('onto','tol'), ('onto','too')}),
    ):
        spec, shown = taxonomy[title]
        assert {(edge['source'], edge['target']) for edge in spec['edges']} == expected
        assert 'ascii-artist-card-diagram' in shown
        assert all(node['label'] in shown for node in spec['nodes'])
    assert all(name in article for name in ('アコースティックギター', 'エレキギター', 'シンセサイザー'))
    for provider in ('markdown', 'ascii_artist', 'DRAgoWing', 'Ironmate', 'PySaiyanWeBoo'):
        assert f'https://github.com/myon-bioinformatics/{provider}' in panel, provider


def _contents_of(article):
    """☰ The headings of an article that carry an id (id, text without tags), and every id the article carries."""
    heads = [(ident, re.sub(r'<[^>]+>', '', inner)) for _, ident, inner in re.findall(r'<h([1-6]) id="([^"]+)">(.*?)</h\1>', article, re.S)]
    return heads, re.findall(r'\sid="([^"]*)"', article)


def test_rich_markdown_published_contents_link_only_to_ids_inside_the_document():
    panel = PAGES.view_markup(SITE, 'better-than-word')
    article = re.search(r'<article[^>]*id="rich-markdown-document"[^>]*>(.*)</article>', panel, re.S)[1]
    assert 'rich-markdown-contents' not in article and article.startswith('<h1 ')                  # no 目次 in the document: ☰ lists its headings
    links, ids = _contents_of(article)
    import markdown as md
    rich = _front()._rich_markdown()
    source = SITE_READ(rich.SOURCE)
    toc = md.table_of_contents(source, raw_html=True, reserved_ids=rich.RESERVED_IDS)   # every heading the provider names has its id here
    assert links and re.findall(r'\]\(#([^)]+)\)', toc) == [ident for ident, _ in links]
    assert all(ident and ident in ids for ident, _ in links) and 'id=""' not in article
    assert ('手順と状態を並べる', '手順と状態を並べる') in links and ('tex-で書く', 'TeX で書く') in links
    levels = {re.sub(r'<[^>]+>', '', inner): int(level) for level, _, inner in re.findall(r'<h([1-6]) id="([^"]+)">(.*?)</h\1>', article, re.S)}
    assert [levels[title] for title in ('📗 書き方の手引き', '🧩 図・表・数式の書き方', 'Markdown と TOON で書く', '中心と周辺',
                                        '数式を添える', 'TeX で書く', '分数', '🗃️ 図・グラフ・部品・記法の見本', '動く道具の原稿')] == [
        1, 2, 3, 4, 3, 4, 4, 2, 3]                                                 # 🧩's ways of writing nest under it in ☰
    every = re.findall(r'\sid="([^"]*)"', PAGES.whole_screen(SITE))
    assert [ident for ident, _ in links if every.count(ident) != 1] == []                  # no heading id is shared with the rest of the screen
    assert (links[0][1], links[-1][1]) == ('📗 書き方の手引き', '💡 ヒント')   # 📗 the handbook opens first


def test_rich_markdown_contents_use_the_provider_across_raw_html():
    import markdown as md
    rich = _front()._rich_markdown()
    text = ('# 見出し\n\n# !!!\n\n# !!!\n\n## 😀\n\n'
            '<article markdown="1">\n\n### [リンク](https://example.com/) `c` & x\n\n#### 深い\n\n</article>\n\n'
            '## 浅い\n\n# 見出し\n\n<div id="見出し-1">raw</div>\n')
    made = rich.document_html(text)
    links, ids = _contents_of(made)
    assert links == [('見出し', '見出し'), ('リンク-c--x', 'リンク c &amp; x'), ('深い', '深い'),
                     ('浅い', '浅い'), ('見出し-2', '見出し')]
    assert len(ids) == len(set(ids)) and all(ident in ids for ident, _ in links)
    assert 'id=""' not in made and 'href="#"' not in made
    assert '<h1>!!!</h1>' in made and '<h2>😀</h2>' in made
    assert '<h1 id="見出し-2">見出し</h1>' in made and '<div id="見出し-1">raw</div>' in made
    assert made == md.markdown_to_html(text, raw_html=True, heading_ids=True, reserved_ids=rich.RESERVED_IDS)
    # Raw HTML headings keep what they were given, and raw block text is no heading.
    for odd, heads in (('# a\n\n<h2>raw</h2>\n', [('a', 'a')]), ('# a\n\n<h2 id="x">raw</h2>\n', [('a', 'a'), ('x', 'raw')]),
                       ('# a\n\n<div>\n# inside\n</div>\n', [('a', 'a')])):
        assert _contents_of(rich.document_html(odd))[0] == heads, odd
    # Entity text keeps its heading's id.
    links, ids = _contents_of(rich.document_html('# a &amp; b\n'))
    assert len(links) == 1 and links[0][0] in ids
    for none in ('', 'no heading\n', '# !!!\n\n## 😀\n', '<div>\n# inside\n</div>\n'):
        assert rich.document_html(none) == md.markdown_to_html(none, raw_html=True), none
    fenced = '# a\n\n```\n# b\n```\n'
    assert _contents_of(rich.document_html(fenced))[0] == [('a', 'a')]


def test_rich_markdown_typed_text_is_shown_with_its_contents_by_the_room(monkeypatch, tmp_path):
    """✍️ What the Pyodide room draws for typed text (``preview``) gives its headings ids as the build's drawing does, with no 目次."""
    rich = _front()._rich_markdown()
    room = json.loads((SITE / 'tools/rich-markdown/python.json').read_text(encoding='utf-8'))
    (tmp_path / 'rich_markdown_drawn.json').write_text(room['rich_markdown_drawn.json'], encoding='utf-8')
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    monkeypatch.setattr(rich, '__file__', str(tmp_path / 'rich_markdown.py'))
    rich._drawn.cache_clear()
    try:
        typed = '# 試す\n\n## 二つ目\n\n# !!!\n\n<div class="ui-card">raw</div>\n\n```mathml\n<math><mi>z</mi></math>\n```\n'
        made = rich.preview(typed)
        links, ids = _contents_of(made)
        assert links == [('試す', '試す'), ('二つ目', '二つ目')] and all(ident in ids for ident, _ in links)
        assert made.startswith('<h1 id="試す">') and '<h1>!!!</h1>' in made and '<math' in made
        assert 'rich-markdown-contents' not in made + rich.preview('本文だけ\n')
    finally:
        rich._drawn.cache_clear()


def test_rich_markdown_room_draws_a_toon_ascii_figure_with_its_one_codec(monkeypatch, tmp_path):
    """📜 The room ships ``ascii_artist.py`` alone, with no codec beside it: a TOON ``ascii-figure`` typed there is read by the
    room's one pinned codec, and draws what its JSON spelling draws."""
    rich = _front()._rich_markdown()
    _room_of(rich, monkeypatch)
    shutil.copy(importlib.util.find_spec('ascii_artist').origin, tmp_path / 'ascii_artist.py')
    monkeypatch.syspath_prepend(str(tmp_path))
    for name in ('ascii_artist', '_ascii_artist_toon_format'):
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.setitem(sys.modules, '_ascii_artist_toon', None)   # as in the room: no installed codec either
    figure = {'schema': 'ascii-artist-figure/1', 'kind': 'checklist',
              'data': {'title': 't', 'sections': [{'heading': 'h', 'items': [{'label': 'a, b', 'state': 'done'}]}]}}
    toon = rich._toon().dump_toon(figure).removesuffix("\n")
    made = rich.preview(f'```ascii-figure\n{toon}\n```\n')
    assert 'ascii-artist-checklist' in made and 'rich-fence-error' not in made
    assert made == rich.preview(f'```ascii-figure\n{json.dumps(figure)}\n```\n')
    assert sys.modules['_ascii_artist_toon_format'] is rich._toon_codec()


NOTATION_SAMPLE = (
    "# 記法\n\n"
    "| 項目 | 数値 | 備考 |\n|:--|--:|:-:|\n| 長い項目名 | 1234567890 | 中央 |\nTable: 整列した表\n\n"
    "[とても長いバッジの名前]{札 青} [低]{紫 太字} 5 kg\n\n"
    "{漢字|かんじ}と x^2^ と H~2~O と ++Ctrl+S++ と ==強調==\n\n"
    "*[HTML]: HyperText Markup Language\n\nHTML を書く。\n\n"
    "![図の代替文](figure.png)\nFigure: 図の説明\n"
)
NOTATION_MARKERS = (
    'style="text-align:right"', 'style="text-align:center"', "<caption>", 'class="md-badge md-tone-info"', 'class="md-tone-accent md-bold"', '5 <span class="md-unit">kg</span>',
    "<ruby>", "<sup>", "<sub>", "<kbd>", "<mark>", '<abbr title="HyperText Markup Language">HTML</abbr>',
    '<figure><img src="figure.png"', "<figcaption>",
)


def _room_of(rich, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    monkeypatch.setattr(rich, '_drawn', lambda: {})


def test_rich_markdown_notation_options_are_one_set_passed_to_every_place_that_renders(monkeypatch):
    """📝 The build, the editing room and its paged HTML draw the opt-in notations alike: one set, every notation present."""
    rich = _front()._rich_markdown()
    _room_of(rich, monkeypatch)
    options = rich.notation_options()
    assert set(options) == {'table_alignment', 'bracketed_spans', 'inline_marks', 'abbreviations',
                            'image_figures', 'ruby', 'captions', 'inline_math', 'units', 'unit_si'}   # no caption_labels: the provider's 表／図 are Japanese
    assert all(value is True for name, value in options.items() if name not in ('inline_math', 'units', 'unit_si'))
    # 🧭 on unless a caller turns it off: what a unit is in SI base units is Aoi's conversion, written after the unit by Markdown
    assert options['unit_si'] is rich.unit_si and rich.unit_si('km/h', '60') == '≈ 16.667 m·s⁻¹' and rich.unit_si('kg', '50') is None
    assert rich.is_unit('pt') and rich.unit_si('pt', '12') is None and rich.unit_si('mol/L', '0.1') == '100 m⁻³·mol'   # one spelling, several meanings: bold, no SI value
    assert rich.unit_si('pt', '12', '長さ') == '≈ 0.0042333 m' and rich.unit_si('a', '3', 'm²') == '300 m²'   # the writer says the quantity: [12 pt]{単位=長さ}
    assert 'unit_si' not in rich.notation_options(si=False)
    assert 'md-unit' not in rich.render_fragment('テクネチウム99m', build_time={}) and rich.render_fragment('長さ99m', build_time={}).count('md-unit"') == 1   # ☢️
    assert rich.render_fragment('時速 60 km/h', build_time={}).count('<small class="md-unit-si">（≈ 16.667 m·s⁻¹）</small>') == 1
    assert options['units'] is rich.is_unit and '<math' in options['inline_math']('v = 2')   # 📐 Aoi's words, ∑ Ironmate's inline MathML
    drawn = {
        'build page': rich.render_fragment(NOTATION_SAMPLE, build_time={}, heading_ids=True, blocks=False),
        'build plain': rich.render_fragment(NOTATION_SAMPLE, build_time={}, blocks=False),
        'room': rich.preview(NOTATION_SAMPLE),
        'room paged': rich.preview(NOTATION_SAMPLE, paged=True),
    }
    for place, shown in drawn.items():
        for marker in NOTATION_MARKERS:
            assert marker in shown, (place, marker)
        assert '表1　整列した表' in shown and '図1　図の説明' in shown, place
    # The editing room and the site produce the same document, with or without its contents.
    assert drawn['build page'] == drawn['room']
    assert rich.render_fragment(NOTATION_SAMPLE, build_time={}, blocks=False) == drawn['build plain']
    assert 'ruby' not in rich.preview('漢字\n', paged=True)  # the notation needs its syntax; plain text is untouched


def test_a_reading_registered_once_is_drawn_everywhere_the_word_stands(monkeypatch):
    """🈁 One ``readings`` table: prose, headings, table cells and a figure's own text, in the build, the editor, its paged HTML and the terminal."""
    rich = _front()._rich_markdown()
    _room_of(rich, monkeypatch)
    text = ('# 東雲の章\n\n| 名前 |\n|---|\n| quinoa |\n\n```toon\ndocument-block:\n  id: a\n  text: 東雲の枠\n```\n\n{東雲|とううん}\n\n'
            '```toon\nreadings[2]{text,reading}:\n  東雲,しののめ\n  quinoa,/ˈkiːnwɑː/\n```\n')
    for place, shown in {'build': rich.render_fragment(text, build_time={}), 'room': rich.preview(text), 'paged': rich.preview(text, paged=True)}.items():
        assert shown.count('<ruby>東雲<rt>しののめ</rt></ruby>') == 2, (place, shown)
        assert '<ruby>quinoa<rt>/ˈkiːnwɑː/</rt></ruby>' in shown and '<rt>とううん</rt>' in shown and 'readings' not in shown, place
    said = rich.render_terminal(text, color=False)
    assert said.count('東雲(しののめ)') == 2 and 'quinoa(/ˈkiːnwɑː/)' in said and 'readings' not in said
    half = text.replace('  quinoa,/ˈkiːnwɑː/\n', '')     # still being typed: the page draws, and its fence says what to fix
    assert 'rich-fence-error' in rich.preview(half) and '<rt>とううん</rt>' in rich.preview(half)


def test_rich_markdown_nested_code_delimiters_preserve_units(monkeypatch):
    """Actual handbook regression from BTK #464: code spans must not gain unit annotations."""
    rich = _front()._rich_markdown()
    _room_of(rich, monkeypatch)
    source = "付けたくない所は `` `60 km/h` `` とコードで書きます。図の札の `5 kg` はそのまま。 60 km/h"
    expected = "付けたくない所は <code>`60 km/h`</code> とコードで書きます。図の札の <code>5 kg</code> はそのまま。 "
    for shown in (rich.render_fragment(source, build_time={}, blocks=False),
                  rich.preview(source), rich.preview(source, paged=True)):
        assert expected in shown
        assert shown.count('class="md-unit"') == 1
        assert shown.count('class="md-unit-si"') == 1
        assert '（≈ 16.667 m·s⁻¹）' in shown



def test_rich_markdown_notation_output_is_static_and_escaped(monkeypatch):
    import markdown as md

    rich = _front()._rich_markdown()
    _room_of(rich, monkeypatch)
    hostile = ('[<img src=x onerror=alert(1)>]{札}\n\n![a](f.png)\nFigure: <img src=x onerror=alert(2)>\n\n'
               '*[X]: <img src=x onerror=alert(3)>\n\nX\n\n{<b>|<i>}\n\n<div onclick=alert(4)>raw</div>\n')
    for place, shown in {'plain': rich.render_fragment(hostile, build_time={}, blocks=False),
                         'room paged': rich.preview(hostile, paged=True)}.items():
        assert '<img src=x' not in shown and 'onerror=alert' not in shown.replace('&lt;img src=x onerror=alert', ''), place
        assert '&lt;img src=x onerror=alert(1)&gt;' in shown, place
        assert '<div onclick' not in shown and '&lt;div onclick=alert(4)&gt;' in shown, place
    # The site's own documents keep their definition lists with the notations on, in the build and in the room.
    definitions = '用語\n: 説明\n'
    for shown in (rich.render_fragment(definitions, build_time={}, blocks=False), rich.render_fragment(definitions, build_time={}, heading_ids=True, blocks=False), rich.preview(definitions)):
        assert '<dl>' in shown and '<dt>用語</dt>' in shown
    everything = rich.preview(NOTATION_SAMPLE) + rich.notation_css(rich.preview(NOTATION_SAMPLE), md)
    assert not re.search(r'@keyframes|animation|transition|<script|image/gif', everything)


@pytest.mark.parametrize("raw, heading", [
    ("<p id='foo'>RAW-P</p>", "Foo"),                       # single quotes
    ("<p id=foo>RAW-P</p>", "Foo"),                         # no quotes
    ('<p id = "foo">RAW-P</p>', "Foo"),                     # spaces around =
    ('<p id="fo&#111;">RAW-P</p>', "Foo"),                  # an entity in the value
    ("<p id='f&#x6f;o'>RAW-P</p>", "Foo"),
    ("<hr id='rule'/>", "Rule"),                            # a self-closing element
    ('<div ID="up">x</div>', "Up"),                         # attribute names are case-insensitive
])
def test_rich_markdown_contents_see_every_form_of_a_raw_html_id(raw, heading):
    import markdown as md
    rich = _front()._rich_markdown()
    text = f"{raw}\n\n# {heading}\n\n## 残る\n"
    made = rich.document_html(text)
    links, _ = _contents_of(made)
    assert links == [(md.slugify(heading) + '-1', heading), ('残る', '残る')]
    assert f'<h1 id="{md.slugify(heading)}-1">{heading}</h1>' in made
    assert raw in made


def test_rich_markdown_contents_never_take_an_id_that_stands_before_the_document():
    import markdown as md
    from html.parser import HTMLParser
    rich = _front()._rich_markdown()
    shell = PAGES.whole_screen(SITE)

    class Order(HTMLParser):                       # every id of the published page in document order, templates included
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.ids = []
        def handle_starttag(self, tag, attrs):
            self.ids.extend(value for name, value in attrs if name == "id" and value)
        handle_startendtag = handle_starttag
    order = Order()
    order.feed(shell)
    before = order.ids[:order.ids.index('rich-markdown-document') + 1]      # up to and including the article itself
    config = json.loads(re.search(r'<script type="application/json" id="rich-markdown-config">(.*?)</script>', shell, re.S)[1])
    required = rich.RESERVED_IDS - rich.EXCHANGE_IDS
    expected_exchange = rich.EXCHANGE_IDS if 'latex' in config['languages'] else set()
    # 🗃️ the tool that stands first is another view: what it holds is named after that view (``examples-…``) or is a
    # part's own id with its digest (``ui-nav-7ce8f204-…``), which no heading's words become
    ahead = {one for one in before if not re.fullmatch(rf'{rich.EXAMPLES}-.+|ui-[a-z]+-[0-9a-f]{{8}}(?:-[a-z-]+)?', one)}
    assert ahead <= rich.RESERVED_IDS and required <= set(order.ids)
    assert set(order.ids) & rich.EXCHANGE_IDS == expected_exchange
    assert len(before) == len(set(before))
    for ident in sorted(rich.RESERVED_IDS):
        text = f"# {ident.replace('-', ' ')}\n\n本文\n\n## 残る\n"
        made = rich.document_html(text)
        first = next(f"{ident}-{n}" for n in range(1, 99) if f"{ident}-{n}" not in rich.RESERVED_IDS)   # 💡 home-hint-1 is taken too
        assert _contents_of(made)[0] == [(first, ident.replace('-', ' ')), ('残る', '残る')], ident
    assert _contents_of(rich.document_html("# rich markdown document\n"))[0] == [
        ('rich-markdown-document-1', 'rich markdown document')]
    assert _contents_of(rich.document_html("# rich markdown live\n"))[0] == [
        ('rich-markdown-live-1', 'rich markdown live')]
    assert 'live.id = article.id' in rich.SCRIPT


@pytest.fixture(scope='module')
def blueprobe():
    """🔭 BlueProbe's static DOM observer (CI stages its pinned blueprobe.py): a staged page is read as HTML, without a browser."""
    source = ROOT / '.test-deps/blueprobe/blueprobe.py'
    if not source.is_file():
        reason = 'BlueProbe standalone source is required for static DOM observation'
        if os.environ.get('PORTFOLIO_REQUIRE_BLUEPROBE') == '1':
            pytest.fail(reason, pytrace=False)
        pytest.skip(reason + ' (CI stages its fixed SHA)')
    from scripts.cli_support import cli_args
    return cli_args.load_vendored('portfolio_site_blueprobe', source)


def test_rich_markdown_blueprobe_static_and_editor_id_observations(monkeypatch, blueprobe):
    """Use BlueProbe's existing DOM observations, not a second ID validator."""
    rich = _front()._rich_markdown()
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    monkeypatch.setattr(rich, '_drawn', lambda: {})
    typed = ('# Foo\n\n<div id="foo-1" markdown="1">\n\n## Foo\n\n</div>\n\n'
             '<p id="foo">raw</p>\n\n## Foo\n\n# rich markdown document\n\n# rich markdown live\n')
    static = rich.render_fragment(typed, build_time={}, heading_ids=True)
    edited = rich.preview(typed)
    assert static == edited
    panel = PAGES.view_markup(SITE, 'better-than-word')
    published = re.search(r'<article[^>]*id="rich-markdown-document"[^>]*>(.*)</article>', panel, re.S)[1]
    expected = ['foo-2', 'foo-3', 'foo-4', 'rich-markdown-document-1', 'rich-markdown-live-1']
    # The published-source contract above covers completeness.
    # For each fragment BlueProbe must see every heading id once, in source order.
    for fragment, exact in ((published, None), (static, expected), (edited, expected)):
        report = blueprobe.references.observe(fragment)
        assert report['complete'] and not report['counts'].get('duplicate_id', 0), report
        assert not report['counts'].get('invalid_id', 0), report
        dom = blueprobe.HtmlTree(fragment)
        targets = [node.attributes['id'] for node in dom.css('[id]') if node.tag in {'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}]
        assert targets and len(set(targets)) == len(targets) and not dom.css('.rich-markdown-contents')
        if exact is not None:
            assert targets == exact
    # Negative control: a duplicate is detected by BlueProbe, not hidden.
    negative = blueprobe.references.observe(edited + '<p id="foo-2">duplicate</p>')
    assert negative['counts'].get('duplicate_id') == 1


def test_the_front_page_writes_its_shelf_details_and_chat_console(blueprobe):
    """🎮 Read from the staged index.html (BlueProbe, no browser): one console per repository named as the catalogue labels it (NVD
    opens its Pages), no console text, 🐙 the details list every repository by its canonical name, and 🧰 the chat console opens the
    screen's #chat view."""
    front = _front()
    written = front.manuscript(ROOT)
    catalog = front.project_catalog(json.loads((ROOT / 'api/repos.json').read_text(encoding='utf-8')), written['projects'])
    consoles = front.project_consoles(catalog, labels=front.project_card_labels(written, catalog))
    assert all('text' not in console for console in consoles)
    wanted = next(console for console in consoles if console['title'] == 'NVD')
    tree = blueprobe.HtmlTree((SITE / 'index.html').read_text(encoding='utf-8'))
    named = [node for node in tree.css('#projects-shelf li a.ui-console .ui-console-name') if node.text() == 'NVD']
    assert [node.parent.attributes['href'] for node in named] == [wanted['href']]
    assert not tree.css('#projects-shelf .ui-console-text')
    links = tree.css('#repository-details ul > li > a')
    assert sorted([a.text(), a.attributes['href']] for a in links) == sorted([p['name'], p['url']] for p in catalog)
    assert len(tree.css('#tools a.ui-console[href="./tools/#chat"]')) == 1
    assert len(blueprobe.HtmlTree(PAGES.whole_screen(SITE)).css('section#chat[data-ui-view]')) == 1


def test_the_music_workshop_writes_its_shared_hints_and_examples(blueprobe):
    """🎹 The view's markup in the staged screen (BlueProbe, no browser): the lyrics note's hint, the last track's example, the song
    order's default and the recordings' credit."""
    tree = blueprobe.HtmlTree(PAGES.whole_screen(SITE))
    view = 'section#listen-compose '
    [lyrics] = tree.css(view + '#song-lyrics')
    assert (lyrics.attributes['placeholder'], lyrics.text()) == ('歌詞をメモ（任意・再生には使いません）', '')
    assert tree.css(view + '[data-track-notes]')[-1].attributes['data-empty'] == '✍️ 入力で音を足す'
    assert [node.attributes['value'] for node in tree.css(view + '#song-order')] == ['Aメロ サビ サビ']
    assert 'tonejs-instruments' in tree.css(view + '[data-music-editor] a')[0].attributes['title']


def test_rich_markdown_toon_uses_pinned_codec_and_live_providers(monkeypatch):
    import ascii_artist as aa
    import markdown as md

    rich = _front()._rich_markdown()
    toon = rich._toon()
    assert Path(rich._toon_codec().__file__).resolve() == ROOT / 'vendor/toon_format/__init__.py'
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    import dragowing as dw
    monkeypatch.setattr(rich, '_drawn', lambda: {})
    source = rich.preset_documents()['docs/site.md#handbook']
    source = source[:source.index('## 🗺️ どこを直すと何が変わるか')] + source[source.index('## 📏 決まりごと'):]
    bodies = [body for body in rich.TOON_FENCE.findall(source)
              if not body.startswith(('app:', 'hints[', 'gather:\n  kind:'))]   # 🧰 how a tool page names its app, 💡 hints and 🧲 a gather is shown, not drawn
    bar, = [body for body in bodies if body.startswith('blocks[')]   # 🧭 the page's own nav, a page block: drawn where the host takes them
    assert 'class="ui-navbar"' in rich._fence_renderers(md, ascii_artist=aa, dragowing=dw, blocks=True)['toon'](bar)
    bodies.remove(bar)
    assert len(bodies) == 33
    assert sum(body.startswith("checked-equation:") for body in bodies) == 1
    render = rich._fence_renderers(md, ascii_artist=aa, dragowing=dw)['toon']
    assert 'pswb-blocks' not in rich._fence_renderers(md, ascii_artist=aa, dragowing=dw)
    for body in bodies:
        try:
            document = toon.parse_toon(body)
        except ValueError:
            document = None
        if not isinstance(document, dict) or len(document) != 1:
            assert '<math' in render(body)                 # a keyless fence is one formula line
            continue
        assert len(document) == 1
        assert not re.search(r'^\s*(?:renderer|schema|kind|data|args):', body, re.M)
        rendered = render(body)
        name = next(iter(document))
        marker = ('<mfrac>' if name == 'math' else 'class="ui-montage"' if name == 'montage'
                  else 'class="rich-studio-image"' if name == 'scene'
                  else 'data-equation-review="verified"' if name == 'checked-equation'
                  else '<th>🔒 SI 基本単位</th>' if name == 'calculation'
                  else '<th>高さ</th>' if name == 'song'
                  else 'class="ui-frame"' if name == 'frame'
                  else 'dragowing-figure' if name in ('graph', 'multi-series')
                  else {'terminal': 'class="aa-term"', 'tree': 'class="aa-tree aa-tree-branches"'}.get(name)  # 🖥️🌳 newer kinds
                  or 'ascii-artist-' + ('card-diagram' if name == 'diagram' else name))
        assert marker in rendered
        if name == 'graph' and 'steps' in document[name]:   # 📨 a point per target rides the edges
            assert rendered.count('class="dw-dot dw-packet"') == max(
                len(step['to']) if isinstance(step['to'], list) else 1 for step in document[name]['steps'])
        if name == 'montage':   # 🗂 one card per item, a corner tag where written, every block by its owner
            items = document[name]['items']
            assert rendered.count('<article class="ui-card">') == len(items)
            assert rendered.count('class="ui-tag"') == sum('tag' in item for item in items)
            assert rendered.count('class="dw-dot dw-packet"') == sum('steps' in item.get('graph', {}) for item in items)
        assert render(toon.dump_toon(document).removesuffix("\n")) == rendered
        edited = md.code_block(toon.dump_toon(document).removesuffix("\n").replace('TOON', '編集'), 'toon')
        assert rich.figure_css_once(rich.render_fragment(edited, build_time={}, heading_ids=True, blocks=False)) == rich.preview(edited)
        # A Shiki language of the same name must not steal a rich fence.
        assert rich.preview(edited, languages=("toon",)) == rich.preview(edited)
    for body in ('math:\n  frac[3]: x,2', 'arbitrary: x', 'math:\n  unknown: x',
                 'renderer: math\nvalue:\n  frac[2]: x,2', 'math: x\ndiagram: y',
                 'blocks[1]{type,text}:\n  paragraph,unavailable'):
        with pytest.raises(ValueError):
            render(body)
        # A refused fence in the editor remains visible, escaped source.
        assert 'language-toon' in rich.preview(md.code_block(body, 'toon'))


def test_the_catalogue_draws_every_figure_kind_its_owners_offer(monkeypatch):
    """🗃️ 📝's section of 例の工房 holds an example of every figure ascii_artist and DRAgoWing offer (but the 3D ones, which need a Plotly
    host, and the moving GIFs, which the pages' own rule keeps out), and every example is drawn, none left as code."""
    import ascii_artist as aa

    rich = _front()._rich_markdown()
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    import dragowing as dw
    part = rich.catalogue()
    drawn = re.sub(r'^(`{4,})markdown\n.*?^\1$', '', part, flags=re.M | re.S)       # the sources shown as text are not drawn
    kinds = {re.match(r'"?([\w-]+)', body)[1] for body in rich.TOON_FENCE.findall(drawn)}
    offered = set(aa.FIGURE_KINDS) | set(dw.FIGURE_KINDS)
    # as written only: the 3D ones (grid-height, xyz, structure) and the moving GIFs
    assert offered - kinds == {'grid-height', 'gif-chain', 'gif-series', 'xyz', 'structure'}, offered - kinds
    shown = rich.render_fragment(part, build_time={}, heading_ids=True)
    assert 'language-toon' not in shown and 'rich-fence-error' not in shown
    for mark in ('<dl>', '<ruby>', '<kbd>', '<abbr', 'class="md-badge', 'markdown-alert', '<details', '<caption>'):
        assert mark in shown, mark


def test_rich_markdown_studio_preserves_the_manuscript_and_isolates_refused_toon(monkeypatch, tmp_path):
    from pswlib import page as psw_page
    import base64
    import pysaiyanweboo as ui
    rich = _front()._rich_markdown()
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(rich, "_drawn", lambda: {})
    manual = SITE_READ("docs/site.md#examples")
    source = manual.split("### 📽️ 画像とスライド\n")[1].split("````markdown\n")[1].split("\n````")[0]
    from xml.etree import ElementTree
    output = rich.render_fragment(source, build_time={})
    assert "<pre" not in output and "<script" not in output
    pictures = re.compile(r'<img [^>]*class="rich-studio-image"[^>]*>')
    for paged in (False, True):                                    # 📽️ what is typed shows the very pictures the site publishes
        shown = rich.preview(source, paged=paged)
        assert pictures.findall(shown) == pictures.findall(output) and len(pictures.findall(shown)) == 3
        assert shown.count('class="markdown-page"') == (2 if paged else 0)
    scenes = rich.motion("# 記録|1500\n\n" + source)               # 🎬 and 動画・GIF工房 takes each one as a frame
    assert [len(scene["frames"]) for scene in scenes] == [1, 2]
    assert [frame for scene in scenes for frame in scene["frames"]] == re.findall(r'src="(data:image[^"]+)"', output)
    manuscript = tmp_path / "studio.md"
    manuscript.write_text(source, encoding="utf-8")
    assert _front().markdown_fragment(tmp_path, manuscript.name) == output
    manuscript.write_text("# 工房\n\n" + source + "\n\n```toon\napp: slide-studio\n```\n", encoding="utf-8")
    workshop = rich.around_app(ui, psw_page.render_document(title="工房", trusted_html="<main></main>"),
                               str(manuscript), "slide-studio")
    assert output.strip() in workshop and ".rich-studio-image" in workshop
    images = re.findall(r'<img decoding="async" class="rich-studio-image" alt="([^"]+)" src="data:image/svg\+xml;base64,([^"]+)">', output)
    assert [label for label, _ in images] == ["1 / 1 · 観測記録", "1 / 2 · 変更前", "2 / 2 · 変更後"]
    for label, encoded in images:
        svg = ElementTree.fromstring(base64.b64decode(encoded, validate=True))
        assert svg.get("viewBox") == "0 0 320 180" and label.split(" · ")[1] in "".join(svg.itertext())
    refused = source.replace("観測記録", "<script>bad</script>").replace("width: 320", "width: 1", 1)
    local = rich.render_fragment(refused, build_time={})
    assert local.count("rich-fence-error") == 1 and local.count("rich-studio-image") == 2
    assert "<script>" not in local and "&lt;script&gt;" in local
    terminal = rich.render_terminal(source, color=False)
    assert "1 / 1 · 観測記録" in terminal and "2 / 2 · 変更後" in terminal
    for bad in ('slides: "<script>bad</script>"', 'scene: true', 'slides[2]:\n  - width: 1',
                'scene:\n  width: 320\n    height: 180',
                'unknown: "<script>bad</script>"', 'math:\n  title: ' + '大' * 22000):
        edited = source + "\n\n```toon\n" + bad + "\n```\n\n```toon\nmath:\n  frac[2]: x,2\n```\n"
        if bad.startswith(("scene:", "slides")):
            published = rich.render_fragment(edited, build_time={})
            assert published.count("rich-fence-error") == 1 and published.count("rich-studio-image") == 3
            assert html.escape(bad, quote=False) in published and "<mfrac>" in published
        shown = rich.preview(edited, paged=True)
        assert shown.count("rich-fence-error") == 1 and "<script>" not in shown
        if "height" in bad:
            assert "ブロック内の3行目" in shown
        if "title" in bad:
            assert "65,536" in shown
        assert shown.count("rich-studio-image") == 3 and "<mfrac>" in shown
        assert base64.b64decode(rich.saved("markdown", edited, "")["base64"]).decode() == edited


def test_large_studio_blocks_round_trip_with_a_table(monkeypatch):
    import base64
    rich = _front()._rich_markdown()
    monkeypatch.syspath_prepend(str(ROOT / "vendor/dragowing"))
    monkeypatch.setattr(rich, "_drawn", lambda: {})
    # Here verify lossless source transport.
    asset = "data:image/png;base64," + "AQID" * 70000
    scene = {"width": 320, "height": 180, "layers": [
        {"id": "photo", "kind": "image", "x": 0, "y": 0, "w": 320, "h": 180, "src": asset}]}
    draft = "# 測定🖼️\n\n" + rich.opened_text("data.csv", "場所,値\n名古屋,0\n")
    for block in ({"scene": scene}, {"slides": [scene]}):
        draft += "\n\n```toon\n" + rich._toon().dump_toon(block) + "```\n"
    for kind, reopen in (("markdown", rich.opened_text), ("base64", rich.opened_base64)):
        saved = rich.saved(kind, draft, "")
        restored = reopen(saved["name"], base64.b64decode(saved["base64"], validate=True).decode())
        assert restored == draft
        draft = restored.replace("名古屋", "東京")
    shown = rich.preview(draft, paged=True)
    assert "東京" in shown and "<table" in shown and shown.count("画像・スライド　画像を読み込めません。") == 2   # not a PNG
    from pswlib import studio
    assert rich.render_fragment(draft, build_time={}).count("rich-fence-error") == 2  # not a PNG
    png = studio.studio_png_encode(1, 1, bytes([0, 64, 128, 255]))
    ready = draft.replace(asset, "data:image/png;base64," + base64.b64encode(png).decode())
    assert rich.render_fragment(ready, build_time={}).count("rich-studio-image") == rich.preview(ready).count("rich-studio-image") == 2
    # 🪶 A picture kept as it is goes to the browser unread: any size and depth it can show, with only the file's chunks checked.
    import struct, zlib
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    deep = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4000, 3000, 16, 2, 0, 0, 1)) + chunk(b"IDAT", b"unread") + chunk(b"IEND", b"")
    for data, drawn in ((deep, 2), (deep[:-1], 0)):
        assert rich.preview(draft.replace(asset, "data:image/png;base64," + base64.b64encode(data).decode())).count("rich-studio-image") == drawn
    # Scale down the document budget, keeping the real UTF-8, wrapping and padding rules.
    monkeypatch.setattr(rich, "MANUSCRIPT_MIB", 1)
    raw = draft.encode().ljust(2 ** 20)
    encoded = rich._wrapped(base64.b64encode(raw).decode()).replace("\n", "\r\n")
    assert rich.opened_base64("test.md.b64", encoded).encode() == raw
    with pytest.raises(ValueError, match="1 MiB"):
        rich.opened_base64("test.md.b64", base64.b64encode(raw + b"x").decode())
    with pytest.raises(ValueError, match="Base64"):
        rich.opened_base64("test.md.b64", encoded + "!")


def test_editor_workshops_use_their_authored_real_regions(monkeypatch):
    """A layout is an ordered, closed list of real controls; missing and injected slots are refused."""
    import pysaiyanweboo as ui
    rich = _front()._rich_markdown()
    markers = {
        "better-than-word": ('id="rich-markdown-case"', 'id="rich-markdown-source"', 'id="rich-markdown-preview"',
                             '<details data-studio-inspector="rich-markdown-inspector">', 'id="rich-markdown-conversion"'),
        "pdf-studio": ('id="pdf-studio-case"', 'id="pdf-studio-field-form"', 'id="pdf-studio-preview"', 'id="pdf-studio-source"'),
        "model-studio": ('id="model-case"', 'id="model-view"', 'id="model-source"'),
    }
    for tool, ordered in markers.items():
        panel = shell_panel(tool)
        assert all(panel.count(marker) == 1 for marker in ordered), tool
        assert [panel.index(marker) for marker in ordered] == sorted(panel.index(marker) for marker in ordered), tool
    assert rich.region_html(["preview", "editor"], {"editor": "E", "preview": "P"}) == "PE"
    for order in (["editor"], ["editor", "editor"], ["editor", "<script>"], ["editor", {}], "editor,preview"):
        with pytest.raises(ValueError, match="each region once"):
            rich.region_html(order, {"editor": "E", "preview": "P"})
    for bad in ('# t\n```toon\napp: x\n```\n',
                '# t\n```toon\napp: x\nlayout:\n  extra[1]: preview\n```\n'):
        with pytest.raises(ValueError, match="layout must name"):
            rich.app_layout(bad, "x", "workspace")
    # A changed build-time workspace order changes the generated markup, not runtime live-node movement;
    # the print data, native controller and confidential field handling remain unchanged.
    original = rich.pdf_panel(ui)
    read = rich.read
    def reversed_pdf(source, *args, **kwargs):
        text = read(source, *args, **kwargs)
        if source != "docs/site.md#pdf-studio":
            return text
        # All design descriptions must follow the newly authored fixed DOM order.
        return text.replace("workspace[2]: form,preview", "workspace[2]: preview,form")
    monkeypatch.setattr(rich, "read", reversed_pdf)
    reordered = rich.pdf_panel(ui)
    assert original.index('id="pdf-studio-field-form"') < original.index('id="pdf-studio-preview"')
    assert reordered.index('id="pdf-studio-preview"') < reordered.index('id="pdf-studio-field-form"')
    config = r'<script type="application/json" id="pdf-studio-config">(.*?)</script>'
    assert re.search(config, original, re.S)[1] == re.search(config, reordered, re.S)[1]
    assert 'id="pdf-studio-field-form" data-chrome-private' in reordered
    assert 'id="pdf-studio-text-value" class="ui-input" maxlength="200" autocomplete="off" data-chrome-private' in reordered
    assert 'sandbox="allow-same-origin"' in reordered and rich.PDF_STUDIO_JS in reordered


def test_pdf_native_preview_and_review_choices_keep_existing_controls(monkeypatch):
    import copy
    import pysaiyanweboo as ui
    rich = _front()._rich_markdown()
    source = rich.read("docs/site.md#pdf-studio")
    data = rich.app_data(source, "pdf-studio")
    modes, kinds = rich.pdf_review_choices(data)
    assert modes == ('<label><input type="radio" name="pdf-studio-view" id="pdf-studio-view-frames" value="frames"> 枠線のみ</label> '
                     '<label><input type="radio" name="pdf-studio-view" id="pdf-studio-text-visible" value="form" checked> 枠＋様式</label>')
    assert kinds == ('<option value="other">その他・未分類</option><option value="heading">見出し</option>'
                     '<option value="field-label">項目名</option><option value="instruction">注意書き</option>')
    original = rich.pdf_panel(ui)
    assert modes in original and kinds in original
    read = rich.read
    def altered(source, *args, **kwargs):
        text = read(source, *args, **kwargs)
        if source != "docs/site.md#pdf-studio":
            return text
        return (text.replace("previewDefault: form", "previewDefault: frames")
                .replace("  frames,枠線のみ\n  form,枠＋様式", "  form,枠＋様式\n  frames,枠だけ")
                .replace("  other,その他・未分類\n  heading,見出し", "  heading,見出し\n  other,未分類"))
    monkeypatch.setattr(rich, "read", altered)
    changed = rich.pdf_panel(ui)
    altered_modes, altered_kinds = rich.pdf_review_choices(rich.app_data(altered("docs/site.md#pdf-studio"), "pdf-studio"))
    assert altered_modes in changed and altered_kinds in changed
    assert 'id="pdf-studio-view-frames" value="frames" checked> 枠だけ' in altered_modes
    assert altered_modes.index('value="form"') < altered_modes.index('value="frames"')
    assert '<option value="other" selected>未分類</option>' in altered_kinds
    assert altered_kinds.index('value="heading"') < altered_kinds.index('value="other"')
    assert changed == original.replace(modes, altered_modes).replace(kinds, altered_kinds)
    for key, val in (
        ("previewDefault", "unknown"), ("previewDefault", True), ("previewModes", []),
        ("previewModes", [data["previewModes"][0]] * 2),
        ("reviewKinds", [data["reviewKinds"][0]] * 4),
        ("reviewKinds", [{**data["reviewKinds"][0], "id": "unknown"}, *data["reviewKinds"][1:]]),
        ("reviewKinds", [{**data["reviewKinds"][0], "label": " "}, *data["reviewKinds"][1:]]),
        ("reviewKinds", [{**data["reviewKinds"][0], "extra": True}, *data["reviewKinds"][1:]]),
    ):
        bad = copy.deepcopy(data); bad[key] = val
        with pytest.raises(ValueError, match="invalid PDF"):
            rich.pdf_review_choices(bad)
    escaped = copy.deepcopy(data)
    escaped["reviewKinds"][0]["label"] = "<script>test</script>"
    assert "&lt;script&gt;test&lt;/script&gt;" in rich.pdf_review_choices(escaped)[1]


def test_document_native_intermediate_layers_are_exact_and_keep_preview_default():
    import copy
    rich = _front()._rich_markdown()
    data = rich.app_data(rich.read("docs/site.md#better-than-word"), "better-than-word")
    options = rich.document_layer_choices(data)
    expected = ('<option value="">📄 仕上がり</option><option value="paged">📑 改ページプレビュー</option>'
                '<option value="blocks">🧱 ブロック</option><option value="html">🌐 HTML</option>'
                '<option value="outline">🔗 見出し・リンク</option><option value="base64">🧬 Base64・SHA-256</option>')
    assert options == expected
    assert f'<select class="ui-input" id="rich-markdown-layer">{expected}</select>' in shell_panel("better-than-word")
    changed = copy.deepcopy(data)
    changed["layers"].reverse()
    changed["layers"][0]["label"] = "別の見出し"
    revised = rich.document_layer_choices(changed)
    assert revised.startswith('<option value="base64">別の見出し</option>')
    assert revised.endswith('<option value="" selected>📄 仕上がり</option>')
    for rows in ([], [data["layers"][0]]*6,
                 [{**data["layers"][0], "id": "<script>"}, *data["layers"][1:]],
                 [{**data["layers"][0], "label": False}, *data["layers"][1:]]):
        with pytest.raises(ValueError, match="invalid document layers"):
            rich.document_layer_choices({**data, "layers": rows})


def test_search_and_chat_designs_leave_operative_regions_fixed():
    from pswlib import theme as psw_theme
    import copy
    import pysaiyanweboo as ui
    rich = _front()._rich_markdown()
    for tool, variables, regions in (
        ("judgment", ("--ui-search-gap", "--ui-search-cards"), ["question", "evidence", "materials", "result"]),
        ("chat", ("--ui-chat-gap", "--ui-chat-log-extra", "--ui-chat-card-min", "--ui-chat-card-gap"), ["log", "chips", "commands", "composer", "status"]),
    ):
        text = SITE_READ(f"docs/site.md#{tool}")
        layout = rich.app_layout(text, tool, "workspace")
        spec = rich.app_designs(ui, text, tool)
        design = rich.app_design(ui, text, tool, layout["workspace"], movable=(), variables=variables)
        assert layout["workspace"] == regions and design["data"]["movable"] == []
        assert all(row["regions"] == regions for row in design["data"]["presets"])
        bad = copy.deepcopy(spec)
        bad["presets"][1]["regions"] = list(reversed(regions))
        with pytest.raises(ValueError):
            psw_theme.validate_design_presets(bad, regions=regions, movable=(), variables=variables)
    search = shell_panel("judgment")
    assert search.count('id="judgment-design-choice"') == 1
    assert re.findall(r'data-ui-design-region="([^"]+)"', search) == ["question", "evidence", "materials", "result"]
    for marker in ('search-text', 'search-concepts', 'search-file', 'search-image', 'search-evidence-list', 'search-toon'):
        assert search.count(f'id="{marker}"') == 1
    for page in (PAGES.whole_screen(SITE), (SITE / "index.html").read_text()):
        assert page.count('id="chat-design-choice"') == 1
        match = re.search(r'<section class="ui-chat" id="tools-chat".*?</section>', page, re.S)
        assert match
        chat = match[0]
        assert re.findall(r'data-ui-design-region="([^"]+)"', chat) == ["log", "chips", "commands", "composer", "status"]
        assert 'data-ui-design-movable' not in chat and 'data-chat-keep' not in chat and 'data-chat-export' not in chat
        assert re.search(r'data-ui-design-region="status" data-ui-design-live><p[^>]+data-chat-status', chat)
        for marker in ('data-chat-log', 'data-chat-input', 'data-chat-send', 'data-chat-status'):
            assert chat.count(marker) == 1


def test_document_design_presets_are_fixed_and_keep_print_and_private_payloads():
    from pswlib import theme as psw_theme
    import copy
    import pysaiyanweboo as ui
    rich = _front()._rich_markdown()
    for tool, region, field, frame in (
        ("better-than-word", "editor", "rich-markdown-source", "rich-markdown-live"),
        ("pdf-studio", "form", "pdf-studio-field-form", "pdf-studio-preview"),
    ):
        manuscript = SITE_READ(f"docs/site.md#{tool}")
        layout = rich.app_layout(manuscript, tool, "page", "workspace")
        vocabulary = {"regions": (region, "preview"), "movable": (), "variables": ("--ui-document-gap","--ui-document-preview")}
        spec = rich.app_designs(ui, manuscript, tool)
        design = rich.app_design(ui, manuscript, tool, layout["workspace"], movable=(), variables=vocabulary["variables"])
        assert [p["id"] for p in design["data"]["presets"]] == ["standard","review","cards"]
        assert all(p["regions"] == [region,"preview"] for p in design["data"]["presets"])
        cards = design["data"]["presets"][-1]
        assert cards["labels"] == "words" and cards["vars"] == {"--ui-document-gap": "16px", "--ui-document-preview": "1.5fr"}
        assert design["data"]["movable"] == []
        for mutate in (lambda row: row.update(regions=["preview", region]),
                       lambda row: row.update(vars={"--ui-document-gap":"url(x)","--ui-document-preview":"2fr"})):
            for index in (1,2):
                invalid = copy.deepcopy(spec)
                mutate(invalid["presets"][index])
                with pytest.raises(ValueError):
                    psw_theme.validate_design_presets(invalid, **vocabulary)
        page = shell_panel(tool)
        assert page.count(f'data-ui-design-region="{region}" data-ui-design-live') == 1
        assert page.count('data-ui-design-region="preview" data-ui-design-live') == 1
        assert 'data-ui-design-movable' not in page
        assert page.count(f'data-ui-draft="{tool}-design"') == 1
        assert page.count(f'id="{field}"') == 1 and page.count(f'id="{frame}"') == 1
        assert 'bindDesignPresets(root,spec' in page
        assert '[data-ui-design=cards]' in page
        assert ':is(form,fieldset)>label{border:1px solid var(--ui-border)' in page
        assert '.object-element-appearance{\n  display:grid' in page
        if tool == "pdf-studio":
            payload = json.loads(re.search(r'<script type="application/json" id="pdf-studio-config">(.*?)</script>', page, re.S)[1])
            assert "data-ui-design" not in payload["paged"] and "data-ui-design" not in payload["css"]
            # 🗂️ one card per heading of the casebook, holding the fields whose cells stand under it, each field once
            field_form = re.search(r'id="pdf-studio-field-form".*?</form>', page, re.S)[0]
            groups = re.findall(r"<fieldset><legend>(.*?)</legend>(.*?)</fieldset>", field_form, re.S)
            assert [title for title, _ in groups] == ["申請する免許状", "申請者の連絡先", "受付側の記録欄", "文化財資料：登録台帳のレイアウト見本"]
            assert [name for _, inputs in groups for name in re.findall(r' name="(\w+)"', inputs)] == [row["name"] for row in rich.document_fields()]
            assert 'id="pdf-studio-field-form" data-chrome-private' in page
            assert 'id="pdf-studio-text-value" class="ui-input" maxlength="200" autocomplete="off" data-chrome-private' in page


def test_document_library_keeps_paged_cases_in_one_editable_original(monkeypatch):
    rich = _front()._rich_markdown()
    source = rich.preset_documents()['docs/site.md#document-library']
    _room_of(rich, monkeypatch)
    rendered = rich.preview(source, paged=True)
    assert rendered.count('class="markdown-page"') == 2
    for title in ('教員免許：授与申請書のレイアウト見本', '文化財資料：登録台帳のレイアウト見本'):
        assert title in rendered
    assert 'class="rich-fence-error"' not in rendered
    assert 'class="language-toon"' not in rendered
    assert rich.saved('markdown', source, None)['base64'] == __import__('base64').b64encode(source.encode()).decode()
    # The PDF workshop's raw editor uses the same preview renderer with its exact 17 declared cells.
    fields = rich.document_fields()
    edited = source.replace("文化財資料：登録台帳のレイアウト見本", "文化財資料：編集後の台帳")
    marked = rich.prepare_application_manuscript(edited, fields)
    assert marked.count('data-document-field=') == len(fields) and '文化財資料：編集後の台帳' in marked
    for invalid in (edited.replace('［licenseType］','［missing］'), edited.replace('［licenseType］','［applicantName］'), "x"*262145):
        with pytest.raises(ValueError):
            rich.prepare_application_manuscript(invalid, fields)


def test_a_saved_page_shows_a_search_as_the_link_its_form_would_open(monkeypatch):
    """🔍 The saved file's policy says form-action 'none': a form there would be dead, so 💾 HTML and 印刷 carry its address as a link."""
    rich = _front()._rich_markdown()
    _room_of(rich, monkeypatch)
    fence = ('blocks[1]:\n  - type: search\n    label: 部品 & 道具\n    action: https://github.com/search\n%s'
             '    hidden[1]{name,value}:\n      type,repositories\n')
    for value, address in (('    value: "user:a b&c"\n', 'https://github.com/search?q=user%3Aa+b%26c&amp;type=repositories'),
                           ('', 'https://github.com/search')):
        source = f'前\n\n```toon\n{fence % value}```\n\n後\n'
        form = rich.render_fragment(source, build_time={})
        assert form.count('<form class="ui-search"') == 1
        monkeypatch.setattr(rich, '_drawn', lambda: {rich.fence_key('toon', (fence % value).rstrip('\n')): re.search(r'<form.*?</form>', form, re.S)[0]})
        assert '<form class="ui-search"' in rich.preview(source)             # the room's own frame keeps it: its button opens the address
        saved = rich.preview(source, paged=True)
        assert not re.search(r'<(?:form|input|button)\b', saved) and '前' in saved and '後' in saved
        assert f'<a href="{address}" target="_blank" rel="noopener noreferrer">🔍 部品 &amp; 道具</a>' in saved


def test_document_library_fields_are_unique_and_match_exact_cells():
    rich = _front()._rich_markdown()
    source = rich.read(rich.DOCUMENT_LIBRARY)
    fields = rich.document_fields()
    render = lambda page: rich.render_fragment(page, build_time={})
    made = rich.document_library_template(source, fields, render)
    assert len(fields) == 17
    assert made.count('class="markdown-page"') == 2
    assert made.count('data-document-field=') == 17
    for field in fields:
        assert f'data-document-field="{field["name"]}"' in made
        assert field['ontology'] == 'urn:portfolio:document-field:' + field['name']
    # A missing, duplicate or undeclared cell is an authoring error, not an
    # opportunity to bind a value to the next free cell.
    for bad_source, bad_fields in (
        (source, fields[:-1]),
        (source, fields + fields[:1]),
        (source.replace('［licenseType］', '［unknown］'), fields),
        (source.replace('［licenseType］', '［applicantName］'), fields),
    ):
        with pytest.raises(ValueError, match="document field"):
            rich.document_library_template(bad_source, bad_fields, render)


def test_pdf_geometry_preserves_coordinate_dictionary_and_native_svg():
    from copy import deepcopy
    from xml.etree import ElementTree as ET

    rich = _front()._rich_markdown()
    forms = rich.pdf_form_cases()
    assert [case["id"] for case in forms] == ["geometry", "kantei", "toroku", "saikofu", "jusho", "naiyo", "shoyusha"]
    assert all("東京都版の複製で、他県では書式が異なります。" in case["source"] for case in forms)
    ns = "{http://www.w3.org/2000/svg}"
    docs = [rich._toon().parse_toon(case["toon"]) for case in forms]
    assert docs == rich.pdf_form_documents()   # 💾 the saved coordinates are the whole document, not the short authored form
    assert list(docs[1]) == ["id", "label", "href", "source_sha256", "pages", "fields"]
    assert docs[1]["pages"][0]["geometry"]["strokes"][0] == {"x1": 24875, "y1": 21140, "x2": 46756, "y2": 21140, "width": 14, "dash": []}
    assert docs[0]["pages"][0]["geometry"]["strokes"][0]["dash"] == [144, 48]
    assert [len(doc["pages"]) for doc in docs] == [2, 2, 2, 2, 1, 1, 2]
    assert sum(len(doc["pages"]) for doc in docs) == 12
    # Original 1st-page coordinate dictionary remains unchanged.
    geometry = docs[0]["pages"][0]["geometry"]
    assert len(rich._toon().dump_toon({k:v for k,v in geometry.items() if k != "texts"}).encode()) == 2217
    assert len(geometry["texts"]) == 66
    assert {row["size"] for row in geometry["texts"]} == {900, 996}
    assert {row["source"] for row in geometry["texts"]} == {"pdf-text"}
    assert len(geometry["rects"]) == 113 and len(geometry["strokes"]) == 1
    for case, doc in zip(forms, docs, strict=True):
        pages = ET.fromstring("<root>" + case["paged"] + "</root>").findall("section")
        assert len(pages) == len(doc["pages"])
        for section, authored in zip(pages, doc["pages"], strict=True):
            shape = authored["geometry"]
            assert section.attrib["id"] == f'page-{authored["number"]}'
            svg = section.find(ns + "svg")
            size = shape["page"]
            assert svg.attrib["viewBox"] == f'0 0 {size["width"]} {size["height"]}'
            rects = svg.findall(ns + "rect")
            assert len(rects) == len(shape["rects"])
            for node, row in zip(rects, shape["rects"], strict=True):
                x, y = shape["x"], shape["y"]
                assert [int(node.attrib[k]) for k in ("x", "y", "width", "height")] == [
                    x[row["l"]], y[row["t"]], x[row["r"]] - x[row["l"]], y[row["b"]] - y[row["t"]]
                ]
            assert len(svg.findall(ns + "line")) == len(shape["strokes"])
            text_nodes = svg.findall(".//" + ns + "text[@data-pdf-text-id]")
            assert [node.text for node in text_nodes] == [row["text"] for row in shape.get("texts", [])]
            for node, row in zip(text_nodes, shape.get("texts", []), strict=True):
                assert node.attrib["data-pdf-text-id"] == row["id"]
                assert node.attrib["font-size"] == str(row["size"])
            values = svg.findall(".//" + ns + "text[@data-pdf-field-name]")
            expected = [(f["name"], f["value"], pos) for f in doc["fields"] for pos in f["placements"] if pos["page"] == authored["number"]]
            assert [(node.attrib["data-pdf-field-name"], node.text or "") for node in values] == [(name, value) for name, value, _ in expected]
            for node, (_, _, pos) in zip(values, expected, strict=True):
                assert int(node.attrib["data-pdf-field-width"]) == pos["width"]
                assert node.attrib.get("writing-mode") == ("vertical-rl" if pos.get("direction") == "vertical" else None)
            assert not svg.findall(".//" + ns + "script")
            note = section.find("p").text
            assert ("省略" in note) == bool(authored["omitted_drawings"] or authored["omitted_images"])
    assert all(case["texts"] and len(case["fields"]) == 2 for case in forms)
    populated = deepcopy(docs[0])
    populated["fields"][0]["value"] = "<b>値</b>"
    tree = ET.fromstring("<root>" + rich.pdf_geometry_case(populated)["paged"] + "</root>")
    assert [n.text for n in tree.findall(".//" + ns + "text[@data-pdf-field-name='applicantName']")] == ["<b>値</b>"] * 2
    assert not tree.findall(".//" + ns + "b")
    for change in ("unknown", "duplicate", "bounds", "value", "direction", "page"):
        invalid = deepcopy(docs[0])
        field = invalid["fields"][0]
        if change == "unknown": field["name"] = "unknown"
        elif change == "duplicate": invalid["fields"].append(deepcopy(field))
        elif change == "bounds": field["placements"][0]["width"] = 200001
        elif change == "value": field["value"] = "a"*101
        elif change == "direction": field["placements"][0]["direction"] = "arbitrary"
        else: field["placements"][0]["page"] = 99
        with pytest.raises(ValueError, match="PDF form field"):
            rich.pdf_geometry_case(invalid)
    edited = deepcopy(geometry)
    edited["texts"][0]["text"] = "<script>修正</script>"
    edited["texts"][0]["source"] = "edited"
    svg = ET.fromstring(rich.pdf_geometry_svg(edited))
    assert svg.findall(".//" + ns + "text")[0].text == "<script>修正</script>"
    assert not svg.findall(".//" + ns + "script")
    for key, value in (("id", "x"), ("x", -1), ("size", 0), ("source", "guess"), ("text", "a"*201)):
        bad = deepcopy(geometry)
        bad["texts"][0][key] = value
        with pytest.raises(ValueError, match="PDF geometry text"):
            rich.pdf_geometry_svg(bad)
    # The teacher-license example's callouts follow the compressed base rectangles/lines in source order.
    page2 = docs[0]["pages"][1]
    assert page2["omitted_drawings"] == 0
    overlay = page2["geometry"]["overlays"]
    assert [row["kind"] for row in overlay] == ["white-rect", "white-rect", "cubic", "cubic"]
    svg = ET.fromstring(rich.pdf_geometry_svg(page2["geometry"]))
    group = svg[-1]
    assert group.tag == ns + "g" and group.attrib["data-pdf-overlay"] == "true"
    assert [node.tag for node in group] == [ns + "rect", ns + "rect", ns + "path", ns + "path"]
    assert [node.attrib["fill"] for node in group] == ["#FFFFFF", "#FFFFFF", "none", "none"]
    for node, authored in zip(list(group)[2:], overlay[2:], strict=True):
        assert node.attrib["d"].count(" C ") == len(authored["segments"]) == 4
        assert node.attrib["stroke-width"] == "225"
    for edit in ("kind", "coordinate", "empty", "stroke", "raw"):
        bad = deepcopy(page2["geometry"])
        target = bad["overlays"][2]
        if edit == "kind": target["kind"] = "script"
        elif edit == "coordinate": target["segments"][0][0] = -1
        elif edit == "empty": target["segments"] = []
        elif edit == "stroke": target["width"] = 1001
        else: target["d"] = "M 1 1"
        with pytest.raises(ValueError, match="PDF geometry overlay"):
            rich.pdf_geometry_svg(bad)
    assert docs[2]["pages"][1]["omitted_images"] == 11
    assert docs[-1]["pages"][1]["omitted_images"] == 18
    for edit in ("axis", "index", "stroke"):
        bad = deepcopy(geometry)
        if edit == "axis":
            bad["x"][1] = bad["x"][0]
        elif edit == "index":
            bad["rects"][0]["r"] = len(bad["x"])
        else:
            bad["strokes"][0]["dash"] = [-1]
        with pytest.raises(ValueError, match="PDF geometry"):
            rich.pdf_geometry_svg(bad)
    for edit in ("order", "duplicate", "omitted", "size", "source"):
        invalid = deepcopy(docs[0])
        if edit == "order":
            invalid["pages"].reverse()
        elif edit == "duplicate":
            invalid["pages"][1]["number"] = 1
        elif edit == "omitted":
            invalid["pages"][1]["omitted_images"] = -1
        elif edit == "size":
            invalid["pages"][1]["geometry"]["page"]["width"] += 1
        else:
            invalid["source_sha256"] = "missing"
        with pytest.raises(ValueError, match="PDF form"):
            rich.pdf_geometry_case(invalid)


def test_rich_markdown_catalogue_rejects_an_invalid_document_reference(monkeypatch, tmp_path):
    rich = _front()._rich_markdown()
    real_entries = rich.preset_entries()
    for path in ("docs/missing.md", "../README.md", real_entries[0][0]):
        rows = [{"path": item, "label": label} for item, label in real_entries]
        rows.append({"path": path, "label": "not a new valid document"})
        manifest = tmp_path / "presets.toon"
        manifest.write_text(rich._toon().dump_toon({"presets": rows}).removesuffix("\n"), encoding="utf-8")
        monkeypatch.setattr(rich, "PRESET_MANIFEST", str(manifest))
        with pytest.raises(ValueError, match="Markdown preset"):
            rich.preset_entries()


def test_rich_markdown_presets_match_the_build_in_the_isolated_room(tmp_path):
    """The shipped bundle must render every preset without the full PSWB host."""
    from pswlib import parts as psw_parts
    rich = _front()._rich_markdown()
    shell = PAGES.whole_screen(SITE)
    config = json.loads(re.search(r'<script type="application/json" id="rich-markdown-config">(.*?)</script>', shell)[1])
    catalogue = [path for path, _ in rich.editable_preset_entries()]
    # 📗 the opened manuscript is the textarea's own text (the script puts it first among the presets), so it ships once
    opened = html.unescape(re.search(r'<textarea id="rich-markdown-source"[^>]*>(.*?)</textarea>', shell, re.S)[1])
    assert catalogue[0] == rich.SOURCE == config['source'] and rich.SOURCE not in config['presets']
    assert opened == rich.preset_documents()[rich.SOURCE] and not opened.startswith('\n') and '\r' not in opened
    far = {path: json.loads((SITE / 'tools' / address).read_text(encoding='utf-8')) for path, address in config['far'].items()}
    assert far and not set(far) & set(config['presets'])                  # 🧺 a heavy document ships as its own file
    config['presets'] = {rich.SOURCE: opened, **config['presets']}
    assert list(config['presets']) == [path for path in catalogue if path not in far] + [path for path in rich.site_edits() if rich.page_key(path) == "better-than-word" and path not in {*catalogue, *far}]   # ✏️ its own explanation
    config['presets'] |= {path: taken['text'] for path, taken in far.items()}
    expected = []
    for path in catalogue:
        source = config['presets'][path]
        shown = rich.figure_css_once(rich.render_fragment(source, heading_ids=True))   # 🧹 one stylesheet, however many figures
        assert 'class="ui-params"' not in shown, path                          # 🧮 conditions are Markdown tables, not sliders
        for language in ('pswb-blocks', 'ascii-figure', 'dragowing-figure', 'mathml'):
            assert f'language-{language}' not in shown, (path, language)
        # Every TOON fence draws, the FFSS circuits included (FFSS computes, DRAgoWing draws).
        assert 'class="language-toon"' not in shown, path
        expected.append((path, source, shown))
    whole_site = {path for path, _, _ in expected if re.search(r'^\s*pages: site\s*$', SITE_READ(path), re.M)}
    assert whole_site == {'docs/site-pages.md'}                           # 🗂️ the room draws the whole site when it is opened
    # 🆔 PSWB's views put the view's name after a part's id (a filter, tabs, a switch, a dialog …), so two views' controls stay apart:
    # only that differs from the bare drawing (a tally's one-choice radio group keeps its bare name: PSWB's view leaves it)
    named = lambda shown: re.sub(r'\bui-(?!tally-)[a-z]+-[0-9a-f]{8}\b', r'\g<0>-better-than-word', shown)
    taken = {path: got['fragment'] for path, got in far.items() if 'fragment' in got}
    assert not set(taken) & set(config['preset_fragments'])               # 🧺 drawn the same way as the documents shipped inside
    # (a document in its own file is outside the view, so its ids stay bare: it is shown alone, inside the preview's own frame)
    assert config['preset_fragments'] | taken == {path: shown if path in far else named(shown) for path, _, shown in expected
                                                  if path != rich.SOURCE and path not in whole_site}
    # A newly typed matrix must use SakAnalytics in both projections,
    # not a cached preset or a copied validation implementation.
    matrix = {'matrix': {'x': ['A', 'B'], 'y': ['甲', '乙'], 'z': [[1, None], [-2, 0]]}}
    typed = '\x60\x60\x60toon\n' + rich._toon().dump_toon(matrix) + '\x60\x60\x60'
    expected.append(('live matrix', typed, rich.render_fragment(typed, heading_ids=True)))
    # 📽️ and a newly typed scene is drawn there too, by PSWB's studio alone, as the site publishes it.
    scene = 'scene:\n  width: 320\n  height: 180\n  layers[1]{id,kind,x,y,w,h,text,fontSize,fill,wrap}:\n    a,text,10,10,120,160,打ったばかりの長い見出しを折り返す,24,"#123456",true'
    drawn = '\x60\x60\x60toon\n' + scene + '\n\x60\x60\x60'
    expected.append(('live scene', drawn, rich.render_fragment(drawn, heading_ids=True)))
    assert 'rich-studio-image' in expected[-1][2]
    plain = rich.render_terminal(typed, color=False)
    assert all(value in plain for value in ('甲 │ A  │ 1', '甲 │ B  │ 欠測', '乙 │ A  │ -2', '乙 │ B  │ 0'))
    import pysaiyanweboo as ui
    assert psw_parts.parameter_controls_css() not in shell                       # 🗑 no note draws sliders, so their CSS is not shipped
    room = room_of(rich.room_addresses())
    bundle = tmp_path / 'bundle'
    for name, content in room.items():
        target = bundle / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
    code = r'''
import importlib.util, json, sys
from pathlib import Path
assert sys.flags.isolated and sys.flags.no_site
bundle = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(bundle))
assert importlib.util.find_spec('pysaiyanweboo') is None
from makimono_pyodide import invoke_json

def preview(source):
    return json.loads(invoke_json('rich_markdown', 'preview', json.dumps({'args': [source]})))

documents, samples = json.load(sys.stdin)
for sample in samples:   # 🗃️ ▶ puts one alone in the editor: the room draws it, or shows it as the build drew it
    shown = preview(sample)
    assert 'rich-fence-error' not in shown and 'class="language-toon"' not in shown, sample[:200]
for path, source, expected in documents:
    assert preview(source) == expected, path
    # Editing surrounding prose must keep the original, still-valid blocks.
    # A document shown one section at a time (nav look: sections) takes the new prose into its last section, before that closes.
    kept = expected.rstrip().removesuffix('</details></div>') if 'class="ui-nav-sections"' in expected else expected
    assert kept in preview(source + '\n\nExtra prose.\n'), path
shown = preview('\x60\x60\x60toon\nmath:\n  frac[2]: room_probe,73\n\x60\x60\x60')
assert '<mfrac><mi>room_probe</mi><mn>73</mn></mfrac>' in shown
import toon_format
# Fresh typed reviewed equations must use the installed canonical notation
# table, not a cached preset. Check the actual isolated editor projection.
record = {"title":"検算", "condition":"厳密な無次元等式", "source":"https://www.bipm.org/en/publications/si-brochure", "symbols":[], "examples":[]}
for expression, markup in (("2^-3=0.125", "<msup><mn>2</mn><mrow><mo>−</mo><mn>3</mn></mrow></msup>"),
                           ("2*(3+4)=14", "<mo>(</mo><mrow><mn>3</mn><mo>+</mo><mn>4</mn></mrow><mo>)</mo>")):
    authored = '\x60\x60\x60toon\n' + toon_format.dumps({"checked-equation":dict(record, equation=expression)}) + '\n\x60\x60\x60'
    fresh = preview(authored)
    assert 'data-equation-review="verified"' in fresh and markup in fresh, expression
assert Path(toon_format.__file__).resolve() == bundle / 'toon_format/__init__.py'
matrix = {'matrix': {'x': ['A', 'B'], 'y': ['甲', '乙'], 'z': [[1, None], [-2, 0]]}}
def fence(value):
    return '\x60\x60\x60toon\n' + toon_format.dumps(value) + '\n\x60\x60\x60'
valid = fence(matrix)
matrix['matrix']['z'][0][1] = 'not a number'
invalid = fence(matrix)
source = valid + '\n\n---\n\n' + invalid + '\n\n## 次の節'
shown = json.loads(invoke_json('rich_markdown', 'preview', json.dumps({'args': [source], 'kwargs': {'paged': True}})))
assert shown.count('class="markdown-page"') == 2 and shown.count('class="dragowing-figure"') == 1
assert shown.count('rich-fence-error') == 1 and 'not a number' in shown and '次の節' in shown
assert Path(sys.modules['dragowing_saka_metrics'].__file__).resolve() == bundle / 'vendor/sakanalytics/metrics.py'
assert Path(sys.modules['dragowing_cli_args'].__file__).resolve() == bundle / 'vendor/cli_args/cli_args.py'
for language, body in (
    ('unknown-room', '<script>parent.injected=1</script>'),
    ('pswb-blocks', '['),
    ('pswb-blocks', '[{"type":"params","title":"Edited <script>","metrics":[{"id":"edited-value","label":"value","value":"73"}]}]'),
    ('toon', 'math:\n  frac[3]: x,2'),
):
    shown = preview(f'\x60\x60\x60{language}\n{body}\n\x60\x60\x60')
    assert f'language-{language}' in shown
    assert '<script>' not in shown and 'class="ui-params"' not in shown
assert 'pysaiyanweboo' not in sys.modules
print('every preset; live TOON; escaped fallback; no PSWB host')
'''
    command = CHAT.cli_args.Command((sys.executable, '-I', '-S', '-c', code, str(bundle)))
    samples = [f'\x60\x60\x60toon\n{body}\x60\x60\x60\n' for body in rich.TOON_FENCE.findall(rich._outside_examples(rich.catalogue()))
               if not body.startswith('examples:')]
    assert len(samples) > 350
    circuit = re.search(r'^```toon\nffss:\n.*?^```$', (ROOT / 'docs/first-order-relaxation.md').read_text(encoding='utf-8'), re.M | re.S)[0]
    samples.append(circuit.replace('t_end: 10', 't_end: 12'))      # 🌊 not drawn before: FFSS computes it from the room's own files
    assert samples[-1] != circuit
    result = CHAT.cli_args.run_command(command, cwd=tmp_path, stdin=json.dumps([expected, samples]),
                                       timeout=60, max_output_bytes=16_384)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'every preset; live TOON; escaped fallback; no PSWB host'


def test_rich_markdown_preset_cache_reuses_toon_blocks(monkeypatch, tmp_path):
    from pswlib import parts as psw_parts
    from pswlib import page as psw_page
    import markdown as md
    import pysaiyanweboo as ui

    rich = _front()._rich_markdown()
    block = {'type': 'params', 'title': 'TOON <script>',
             'metrics': [{'id': 'toon-value', 'label': 'value', 'value': '73'}]}
    source = md.code_block(rich._toon().dump_toon({'blocks': [block]}).removesuffix("\n"), 'toon')
    preset = tmp_path / 'params.md'
    preset.write_text(source, encoding='utf-8')
    monkeypatch.setattr(rich, 'SOURCE', str(preset))
    monkeypatch.setattr(rich, 'preset_entries', lambda: ((str(preset), 'TOON params'),))
    made = rich.panel(ui)
    room = json.loads(made[rich.ROOM])
    monkeypatch.setattr(rich, '_drawn', lambda: json.loads(room['rich_markdown_drawn.json']))
    monkeypatch.syspath_prepend(str(ROOT / 'vendor/dragowing'))
    shown = rich.preview(source)
    assert psw_page.page_fence_html(json.dumps([block])) in shown
    assert 'language-toon' not in shown and '<script>' not in shown
    assert psw_parts.parameter_controls_css() in made['tools/#better-than-word']
    edited = source.replace('73', '74')
    assert 'language-toon' in rich.preview(edited)
    assert 'class="ui-params"' not in rich.preview(edited)


def test_rich_markdown_contents_do_not_change_what_is_kept(monkeypatch):
    """💾 The kept files are made from the typed Markdown alone: the 目次 and the heading ids are only on the screen."""
    import base64, hashlib, io, zipfile
    monkeypatch.syspath_prepend(str(ROOT / 'vendor'))
    rich = _front()._rich_markdown()
    typed = ('# 目次の確認\n\n## 手順\n\n本文 **太字**\n\n| 項目 | 値 |\n| --- | --- |\n| a | 1 |\n| b | 2 |\n\n# !!!\n\n## 😀\n\n'
             '<div class="ui-card">raw</div>\n\n```json\n{"a": 1}\n```\n')
    # taken from the same call before the 目次 existed (and again after markdown moved to 30f0724f): the Office files by what they contain
    kept = {'markdown': ('目次の確認.md', 'text/markdown;charset=utf-8', '6be5cb45965bf182cb091cfd194bfb41886cac255ab7114f9c35520c47c81f92'),
            'txt': ('目次の確認.txt', 'text/plain;charset=utf-8', '6be5cb45965bf182cb091cfd194bfb41886cac255ab7114f9c35520c47c81f92'),
            'csv': ('目次の確認.csv', 'text/csv;charset=utf-8', '97d862141ab0a70b4a4128b995fe1b03dd3f035e3006dafe8d7f2c0542771d25'),
            'json': ('目次の確認.json', 'application/json;charset=utf-8', '5e36b6560513586ced65eca0e8b025fe88edbcab82ba2cb67a5fcb2d7b202383'),
            'docx': ('目次の確認.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                     '2499f2c31f5e531e3a2a4c10b019878cff6127e17b70aef3011e2f96786741f5'),
            'pptx': ('目次の確認.pptx', 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
                     'd9ae4af6ff4f3da150e2cbae4c77946768832f9af3b92c3adafd67cd179196e5'),
            'xlsx': ('目次の確認.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                     'dd7ef95678a810cd44b8c8d140caa1bea6bbc50e9ab3e39be09bceace57ae7d4')}
    for kind, (name, mime, digest) in kept.items():
        made = rich.saved(kind, typed, '2026-01-02T03:04:05Z')
        data = base64.b64decode(made['base64'])
        if kind in ('docx', 'pptx', 'xlsx'):
            with zipfile.ZipFile(io.BytesIO(data)) as package:
                digest_of = hashlib.sha256()
                for part in sorted(package.namelist()):
                    digest_of.update(part.encode() + b'\0' + hashlib.sha256(package.read(part)).digest())
                assert not any(b'rich-markdown-contents' in package.read(part) for part in package.namelist())
            actual = digest_of.hexdigest()
        else:
            actual = hashlib.sha256(data).hexdigest()
        assert (made['name'], made['type'], actual) == (name, mime, digest), kind
    assert base64.b64decode(rich.saved('markdown', typed, '')['base64']).decode('utf-8') == typed


# ═══ 🔗 portal links ══════════════════════════════════════════════════════════════════════════════════════

EXPECTED_PAGES = {
    "https://myon-bioinformatics.github.io/PySaiyanWeBoo/",
    # Other repositories' Pages (each checked to load on 2026-11-13): usage guides.
    "https://myon-bioinformatics.github.io/markdown/",
    *(f"https://myon-bioinformatics.github.io/{name}/" for name in
      ("Aoi", "NagoyAction", "FluidFullSpeedSimulation", "xprobe", "gh_identity", "yourself", "cli_args", "ascii_artist")),
}

class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])

def test_the_restore_spell_of_both_pages_carries_all_this_site_keeps_and_nothing_else():
    """📜 ⚙️'s 復活の呪文 is the same on the front page and the 🧰 screen (one scope, one list), so a spell from either is cast on the
    other, and it carries everything the built pages keep in this browser: each area of the world and its adventure, the pins, every
    ``data-ui-draft`` field, the song, the slides and the settings. What the site's own scripts name and it leaves out is said here."""
    found = {}
    for name, module in (("index.html", "./tools/spell.mjs"), ("tools/index.html", "../tools/spell.mjs")):
        config = re.findall(r'data-spell-config="([^"]+)"', (SITE / name).read_text(encoding="utf-8"))
        assert len(config) == 1, name
        found[name] = json.loads(html.unescape(config[0]))
        assert found[name].pop("module") == module
    spell, screen = found["index.html"], PAGES.whole_screen(SITE)
    keys = [key for group in spell["keys"].values() for key in group]
    carried = lambda key: any(key.startswith(k[:-1]) if k.endswith("*") else key == k for k in keys)   # noqa: E731
    assert found["tools/index.html"] == spell and spell["scope"] == "myon-portfolio" and len(set(keys)) == len(keys)
    assert spell["private"] == ["📝 原稿・入力", "📋 コピー履歴"] and spell["keys"]["📋 コピー履歴"] == ["pswb-clip"]
    assert set(spell["keys"]["📝 原稿・入力"]) == {"pswb-drafts:myon-portable-" + name
                                                for name in ("unit-expression", "markdown", "model", "model-desk", "model-dial", "motion-script")}          # what was copied travels only when ticked
    areas = re.findall(r'<section class="ui-world ui-world-map" id="([a-z-]+)" data-ui-world="map"', screen)
    adventures = re.findall(r'<section class="ui-world ui-world-map" id="([a-z-]+)" data-ui-world="map"[^>]*\sdata-rpg[\s>]', screen)
    pins = re.findall(r'data-pins="([^"]+)"', screen)
    drafts = set()
    for part in ((SITE / "tools/index.html"), *(SITE / "tools/views").glob("*.html")):             # a tool built elsewhere names its own scope
        text = html.unescape(part.read_text(encoding="utf-8"))
        scope = (re.findall(r'bindDrafts\(document, ?\{ ?scope: ?"([^"]+)"', text) or ["pswb-drafts"])
        assert len(scope) == 1, part.name
        drafts |= {f"{scope[0]}:{html.unescape(name)}" for name in re.findall(r'data-ui-draft="([^"]+)"', text) if name != "key"}
    from pswlib import workbench                                                                    # 🎞️ built at deploy time only: read from its part
    studio = Path(workbench.__file__).read_text(encoding="utf-8")
    slides = [*re.findall(r'STORE = "([^"]+)"', studio), *(f"pswb-drafts:{name}" for name in re.findall(r'data-ui-draft="([^"]+)"', studio))]
    assert areas and adventures and pins and len(drafts) > 20 and len(slides) == 2
    kept = [*(f"ui-world:{area}" for area in areas), *(f"ui-world-rpg:{area}" for area in adventures), *pins, *slides, *sorted(drafts)]
    assert [key for key in kept if not carried(key)] == []
    # 🔎 the names the site's own scripts pass to the browser's storage, wherever they are written
    source = "\n".join(path.read_text(encoding="utf-8") for path in (*(ROOT / "scripts").glob("*.py"), *(ROOT / "tools").glob("*.py")))
    named = set(re.findall(r"""(?:keeper|stored)\(["']([\w:/-]+)["']\)""", source)) | set(re.findall(r"""(?:STORAGE|_KEY) = ["']([\w:/-]+)["'];""", source))
    assert {"portfolio-song", "portfolio-song-pc-keys", "site:view-mode"} <= named and [key for key in sorted(named) if not carried(key)] == []
    assert not any(carried(key) for key in ("portfolio-warm-v1:chat", "ui-chat:tools", "another-project"))   # 🔥 each device's own yes, no chat, no other site


def test_a_spell_written_before_stays_readable():
    """🔳 The words spells are deflated with never change: with other ones a spell already printed or kept could not be read."""
    from pswlib.parts import save_state, save_text
    import base64
    import zlib
    packed = (ROOT / "assets/spell-dictionary.zlib").read_bytes()
    words = zlib.decompress(packed)
    assert len(packed) < len(words) / 2 and not (ROOT / "assets/spell-dictionary.txt").exists()
    assert hashlib.sha256(words).hexdigest() == "d0198fab807519a4a509851fb970a7f642448ae8123f1b8741fe99cba24fe5a9"
    kept = {"scope": "myon-portfolio", "📜": {"pswb-theme": "green"}}
    assert save_state("0154038929827578848350634130777602127681281805233463073025185979310653737", 10, dictionary=words) == kept
    assert len(save_text(kept, 10, dictionary=words)) < len(save_text(kept, 10))
    module = (SITE / "tools/spell.mjs").read_text(encoding="utf-8")
    encoded = re.search(r'atob\("([A-Za-z0-9+/=]+)"\)', module)[1]
    assert base64.b64decode(encoded) == packed and zlib.decompress(base64.b64decode(encoded)) == words
    assert len(encoded) < len(words) and 'unzlibSync(Uint8Array.from(atob(' in module
    assert PAGES._rich()._dragowing().static_svg().QR_SVG_JS in module and "qrMatrix" in module      # 🐉 DRAgoWing draws what MAKIMONO's part gives


def test_model_design_presets_use_provider_on_real_fixed_plotly_region():
    from pswlib import theme as psw_theme
    import copy
    import pysaiyanweboo as ui
    from scripts import model_studio as model

    rich = PAGES._rich()
    spec = rich.app_designs(ui, SITE_READ(model.SOURCE), "model-studio")
    vocabulary = {"regions": ("preview", "source"), "movable": (), "variables": ("--ui-model-gap","--ui-model-source")}
    design = psw_theme.validate_design_presets(spec, **vocabulary)
    assert [(p["id"], p["regions"], p["labels"], p["vars"]) for p in design["presets"]] == [
        ("standard", ["preview", "source"], "iconic", {"--ui-model-gap": "16px","--ui-model-source":"0.75fr"}),
        ("editing", ["preview", "source"], "words", {"--ui-model-gap": "24px","--ui-model-source":"1.5fr"}),
        ("inspection", ["preview", "source"], "words", {"--ui-model-gap": "16px","--ui-model-source":"0.65fr"}),
    ]
    assert design["movable"] == []
    for mutate in (lambda p: p.update(regions=["preview", "preview"]),
                   lambda p: p.update(regions=["source", "<iframe>"]),
                   lambda p: p.update(vars={"--ui-model-gap": "url(x)"})):
        for index in (1, 2):
            broken = copy.deepcopy(spec)
            mutate(broken["presets"][index])
            with pytest.raises(ValueError):
                psw_theme.validate_design_presets(broken, **vocabulary)
    page = model.model_panel(ui)["tools/#model-studio"]
    assert rich.app_layout(SITE_READ(model.SOURCE), "model-studio", "page", "workspace")["page"] == [
        "library", "workspace", "board", "interaction"]
    ordered = ["model-view", "model-stage", "model-actions", "model-source", "model-board", "model-interaction-title",
               "model-voice", "model-air", "model-room"]
    assert all(page.count(f'id="{name}"') == 1 for name in ordered)
    assert [page.index(f'id="{name}"') for name in ordered] == sorted(page.index(f'id="{name}"') for name in ordered)
    assert page.count('data-ui-design-region="preview" data-ui-design-live') == 1
    assert page.count('data-ui-design-region="source" data-ui-design-live') == 1
    assert page.index('data-ui-design-region="preview"') < page.index('data-ui-design-region="source"')
    assert 'data-ui-design-scope="model-studio" data-ui-design="standard"' in page
    assert page.count('data-ui-draft="model-design"') == 1
    assert 'data-ui-design-words="プレビュー更新"' in page
    assert 'bindDesignPresets(root,spec,{chromeKey:key,view:spec.scope})' in page and '<main class="ui-page" id="model-design-panel"' in page
    assert 'id="model-view"' in page and 'id="model-apply"' in page and 'id="model-save"' in page
    assert 'id="model-file"' in page and 'data-chrome-io=' in page
    assert '[data-ui-design-scope=model-studio][data-ui-design=inspection] [data-ui-design-region=source]' in page
    assert 'padding:.75rem;border:1px solid var(--ui-border)' in page


def test_hair_specimen_retains_roots_faces_and_unaffected_bundles():
    import math
    from scripts.hair_mesh import hair_mesh

    rich = PAGES._rich()
    spec = rich.app_data(SITE_READ("docs/site.md#model-studio"), "model-studio")["hair"]
    original = hair_mesh(spec)
    trimmed = hair_mesh(spec, cut=True)
    assert original == hair_mesh(spec) and trimmed == hair_mesh(spec, cut=True)
    scalp = 2 + (len(spec["angles"]) + 1) * spec["around"]
    bundles = len(spec["angles"]) * spec["around"]
    vertices, faces = scalp + 6 * bundles, 2 * spec["around"] + 10 * bundles
    assert (vertices, faces) == (178, 256) and vertices <= 1000 and faces <= 2000
    for model in (original, trimmed):
        assert all(len(model[key]) == vertices for key in "xyz")
        assert all(math.isfinite(x) for key in "xyz" for x in model[key])
        assert all(len(model[key]) == faces for key in "ijk")
        points = list(zip(*(model[key] for key in "xyz"), strict=True))
        for i, j, k in zip(*(model[key] for key in "ijk"), strict=True):
            assert len({i, j, k}) == 3 and all(0 <= n < vertices for n in (i, j, k))
            u = [points[j][d] - points[i][d] for d in range(3)]
            v = [points[k][d] - points[i][d] for d in range(3)]
            assert math.hypot(*(u[a] * v[b] - u[b] * v[a] for a, b in ((0, 1), (1, 2), (2, 0)))) > 0
        assert rich._toon().parse_toon(rich._toon().dump_toon(model)) == model
    assert all(original[key] == trimmed[key] for key in "ijk")
    assert all(original[key][:scalp] == trimmed[key][:scalp] for key in "xyz")
    assert max(trimmed["z"]) == spec["cut_z"] < max(original["z"])
    changed = 0
    for base in range(scalp, vertices, 6):
        assert all(original[key][base:base + 3] == trimmed[key][base:base + 3] for key in "xyz")
        old_tip, new_tip = original["z"][base + 3], trimmed["z"][base + 3]
        if old_tip <= spec["cut_z"]:
            assert all(original[key][base:base + 6] == trimmed[key][base:base + 6] for key in "xyz")
        else:
            changed += 1
            assert new_tip == spec["cut_z"] < old_tip
            fraction = (new_tip - original["z"][base]) / (old_tip - original["z"][base])
            for corner in range(3):
                for key in "xyz":
                    start, end = original[key][base + corner], original[key][base + 3 + corner]
                    assert trimmed[key][base + 3 + corner] == pytest.approx(start + fraction * (end - start))
    assert 0 < changed < bundles
    for bad in ({**spec, "around": True}, {**spec, "radii": [0, 1, 1]},
                {**spec, "angles": [30, 20]}, {**spec, "angles": [25, 25]},
                {**spec, "length": float("inf")}, {**spec, "cut_z": 0.5},
                {**spec, "around": 24, "angles": list(range(10, 90, 10))},
                {**spec, "unknown": 1}):
        with pytest.raises(ValueError):
            hair_mesh(bad)


def test_header_csv_save_never_writes_a_formula():
    """🧮 The 💾 CSV row (SAVE_JS sheet): a cell led by = + - @ gets a leading ', a plain number stays (#1049)."""
    import shutil
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    start = PAGES.SAVE_JS.index("const inert = ")
    js = PAGES.SAVE_JS[start:PAGES.SAVE_JS.index("const rowsOf = ")] + (
        'console.log(JSON.stringify(sheet([["=1+1", "-5", "@x"], ["+cmd", "a,\\"b", "-2+3"], [".5", "plain", "\\t=x"]])));')
    run = subprocess.run(["node", "-e", js], text=True, capture_output=True, check=True)
    assert json.loads(run.stdout) == "'=1+1,-5,'@x\r\n'+cmd,\"a,\"\"b\",'-2+3\r\n.5,plain,'\t=x\r\n"


def model_sample():
    return PAGES._rich().app_data(SITE_READ("docs/site.md#model-studio"), "model-studio")["sample"]


def test_model_studio_validates_the_native_mesh_subset_and_preserves_json():
    import shutil
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    from scripts import model_studio as model
    from scripts.hair_mesh import hair_mesh
    data = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")
    spec = data["hair"]
    hair = [hair_mesh(spec), hair_mesh(spec, cut=True)]
    good = data["sample"]
    # 📜 The one TOON manuscript is the canonical mesh; both generated representations round-trip exactly.
    from scripts.cli_support import toon
    assert toon.parse_toon(toon.dump_toon(good)) == good
    bad = [
        {**good, "x": [1]}, {**good, "x": ["1"] * len(good["x"])},
        {**good, "k": good["i"]}, {**good, "i": [99] * len(good["i"])},
        {**good, "type": "surface"}, {**good, "name": "extra"},
        {**good, "i": [], "j": [], "k": []}, {**good, "z": [None]*len(good["z"])},
    ]
    values = [json.dumps(good), *(json.dumps(case) for case in hair + bad), "{", " " * (256 * 1024 + 1)]
    _, words, _ = PAGES._rich().app_words(SITE_READ(model.SOURCE), "model-studio")
    js = ('const words = ' + json.dumps(words) + '; const limit=256*1024;'
          'const keys=["type","x","y","z","i","j","k"];' + model.VALIDATE +
          'const cases=JSON.parse(require("node:fs").readFileSync(0,"utf8"));'
          'Promise.all(cases.map(async s=>{try{return await mesh(s)}catch(e){return e.message}}))'
          '.then(results=>console.log(JSON.stringify(results)));')
    run = subprocess.run(["node", "-e", js], input=json.dumps(values), text=True, capture_output=True, check=True)
    assert json.loads(run.stdout) == [good, *hair, *([words["invalid"]] * (len(bad)+1)), words["too_large"]]
    # 📜 the screen's ui-toon room: TOON it cannot read is a mistake to correct; a room that did not start, or no host, is said as that
    asking = model.SCRIPT[model.SCRIPT.index("const askToon"):model.SCRIPT.index("const keys = ")]
    js = ('const words=' + json.dumps(words) + ',limit=256*1024,keys=["type","x","y","z","i","j","k"];let host;'
          'globalThis.document={dispatchEvent:event=>!host?.(event.detail)};' + asking + model.VALIDATE +
          'const good=' + json.dumps(good) + ',room=read=>({op,resolve,reject})=>{op==="dump"?resolve(""):read(resolve,reject);return true};'
          '(async()=>{const said=[];for(host of [room(resolve=>resolve(good)),room((_,reject)=>reject(Error("Traceback\\nValueError: line 2"))),'
          '({reject})=>{reject(Error("no runtime"));return true},null])said.push(await mesh("type: mesh3d").catch(error=>error.message));'
          'console.log(JSON.stringify(said))})();')
    run = subprocess.run(["node", "-e", js], text=True, capture_output=True, check=True)
    assert json.loads(run.stdout) == [good, words["invalid"], *(f'{words["toon_unavailable"]} ⚠️ {why}' for why in ("no runtime", "no TOON host"))]
    panel = shell_panel("model-studio")
    initial = re.search(r'<textarea[^>]*\bid="model-source"[^>]*>(.*?)</textarea>', panel, re.S)[1]
    assert json.loads(html.unescape(initial)) == good
    # Both library projections come from that same sample, without a second authored mesh.
    modules = [json.loads(json.loads(raw)) for raw in re.findall(r'^const input = JSON.parse\((.+)\);$', panel, re.M)]
    sample_inputs = [item["samples"] for item in modules if isinstance(item, dict) and "samples" in item]
    assert len(sample_inputs) == 1 and json.loads(sample_inputs[0]["json"]) == good
    assert toon.parse_toon(sample_inputs[0]["toon"]) == good
    assert 'plotly.js' in panel and 'type="file" id="model-file"' in panel
    # 📚 the existing pyramid and generated hair pair share the existing library picker.
    picker = panel.index('<p class="library-picker"><label for="model-case">📚 ライブラリから選択</label>')
    assert panel.index('<h1>') < picker < panel.index('id="model-source"') and 'id="model-sample"' not in panel
    assert re.findall(r'<option value="(json|toon|hair-original|hair-cut)"[^>]*>', panel[picker:]) == ['json', 'toon', 'hair-original', 'hair-cut']
    assert not (SITE / "tools/model-studio/index.html").is_file()


def test_model_studio_workspace_feedback_stays_by_the_view():
    """Seasoning and zipper feedback must not move the live status to the editor during a hold."""
    from scripts import model_studio as model
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    routing = model.SCRIPT[model.SCRIPT.index("const say ="):model.SCRIPT.index("let inRoom =")]
    js = """const status={},editor={},view={},words={},home={querySelector:()=>editor};let inRoom=null,moved=0;
      for(const target of [view,editor])target.after=node=>{moved++;view.nextElementSibling=editor.nextElementSibling=null;target.nextElementSibling=node};
      view.nextElementSibling=status;""" + routing + """
      const keys=["ws_moved","cook_oil_1","cook_shake","cook_salted","cook_flame_1","cook_flame_2","cook_flame_3","cook_oil_full",
        "cook_salt_none","cook_salt_full","cook_salt_where","zip_closed","zip_opened","zip_part","zip_shut"];
      for(const key of [...keys,"ready"])words[key]=key;
      const owning=keys.map(key=>{say(key);return view.nextElementSibling===status&&status.textContent===key});
      const stayed=moved===0;say("ready");const edit=editor.nextElementSibling===status&&moved===1;
      inRoom={};say("cook_salted");const room=editor.nextElementSibling===status&&moved===1&&status.textContent==="cook_salted";
      console.log(JSON.stringify([owning,stayed,edit,room]));"""
    result = subprocess.check_output(["node", "-e", js], text=True)
    assert json.loads(result) == [[True] * 15, True, True, True]


def test_model_studio_pad_screen_origin_and_release():
    """Fractional CSS coordinates and the captured release ray, independent of browser rounding."""
    from scripts import model_studio as model
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    # Execute the production functions and callbacks, not a reimplementation.
    pad = model.SCRIPT[model.SCRIPT.index("let padStood ="):model.SCRIPT.index("// The marker and the hand on the pad")]
    adapter = model.SCRIPT[model.SCRIPT.index("const padHand = holding("):model.SCRIPT.index("bindHand(stage, padHand);")]
    js = """const assert=require("node:assert/strict");
      const box={top:100.375,left:10.125,width:200,height:200};
      let scrollY=400;
      const stage={dataset:{},getBoundingClientRect:()=>({...box})}, zoom=()=>2;
      const holding=options=>options;
      const point=()=>({x:110.125-box.left,y:180.875-box.top});
      const same=(got,want)=>{assert.equal(got.length,want.length);got.forEach((v,i)=>assert.ok(Math.abs(v-want[i])<1e-12,JSON.stringify({got,want})))};
      """ + pad + adapter + """
      const ray=padHand.look();
      padHand.taken(true);
      assert.equal(stage.dataset.dragging,"true");
      // Fixed client point: unchanged, fully/partly/uncompensated growth, scroll, shrink.
      for(const [doc,scroll] of [[0,0],[25.59375,25.59375],[25.59375,25],[25.59375,0],[0,20.25],[-17.3125,-7]]){
        box.top=100.375+doc-scroll;scrollY=400+scroll;
        assert.equal(padDown(),box.top);
        same(padAt(point()),[0,.975]);
        same(ray(point()).from,[0,.975,1000]);
        const moved=point();moved.x+=2.5;moved.y-=1.25;
        same(ray(moved).from,[.125,1.0375,1000]);
      }
      // taken(false) runs BEFORE the release ray in holding.drop.
      // Idle conversion must immediately use the new rect; the captured
      // release ray (including a ring offset) must still use the old top.
      box.top=126.125;scrollY=400;
      padHand.taken(false);
      assert.equal(stage.dataset.dragging,undefined);
      same(padAt(point()),[0,2.2625]);
      same(ray(point(),0,2.5).from,[0,.85,1000]);
      same(ray(point()).from,[0,.975,1000]);
      // A new hold after a viewport/size change uses its own screen origin.
      // Current (not old) dimensions define the pad scale.
      box.top=75.625;box.width=250;box.height=250;
      const second=padHand.look();padHand.taken(true);
      same(second({x:125,y:100}).from,[0,1,1000]);
      box.top=85.875;
      same(second({x:125,y:89.75}).from,[0,1,1000]);
      padHand.taken(false);
      same(padAt({x:125,y:89.75}),[0,1.41]);
      assert.equal(stage.dataset.dragging,undefined);
      """
    subprocess.check_call(["node", "-e", js])


def test_model_studio_ar_controls_bridge_and_invoke_json():
    import base64
    import runpy
    import shutil
    import sys
    import tempfile
    import pysaiyanweboo as ui
    from scripts import model_studio as model

    page = model.model_panel(ui)["tools/#model-studio"]
    for dom_id in ("model-unit", "model-ground", "model-inspect", "model-save-glb", "model-save-stl", "model-metrics"):
        assert f'id="{dom_id}"' in page

    if shutil.which("node"):
        handler = PAGES.SAVE_JS.split("const toon = event => {", 1)[1].split("const heard = new WeakSet()", 1)[0]
        code = r"""
const calls=[];const doc={};const panel={matches:s=>s==="#model-design-panel",ownerDocument:doc};
const ironmate=(...args)=>{calls.push(args);return Promise.resolve({ok:true});};
const assert=(b,m)=>{if(!b)throw Error(m);};
const make=(op,input,target=panel,currentTarget=doc)=>({target,currentTarget,detail:{op,input,resolve(){},reject(){throw Error("unexpected reject");}},preventDefault(){this.claimed=true;}});
""" + "const toon = event => {" + handler + r"""
const badPanel=make("mesh-inspect",{mesh:{},unit:"mm"},{matches:()=>false,ownerDocument:doc});toon(badPanel);assert(!badPanel.claimed&&!calls.length,"outside model scope");
const wrongDoc=make("mesh-export",{mesh:{},format:"glb",unit:"mm",ground:true},panel,{});toon(wrongDoc);assert(!wrongDoc.claimed&&!calls.length,"wrong document");
const inspect=make("mesh-inspect",{mesh:{type:"mesh3d"},unit:"cm"});toon(inspect);assert(inspect.claimed,"inspect not routed");
const exp=make("mesh-export",{mesh:{type:"mesh3d"},format:"glb",unit:"cm",ground:false});toon(exp);assert(exp.claimed,"export not routed");
assert(JSON.stringify(calls[0])===JSON.stringify(["aoi_mesh3d","inspect_mesh3d",[{type:"mesh3d"},"cm"],false]),"bad inspect call: "+JSON.stringify(calls[0]));
assert(JSON.stringify(calls[1])===JSON.stringify(["aoi_mesh3d","mesh3d_export_payload",[{type:"mesh3d"},"glb","cm",false,"mesh3d",null],true]),"bad export call: "+JSON.stringify(calls[1]));
"""
        subprocess.run(["node", "-e", code], check=True)

    sources = PAGES.save_sources()
    with tempfile.TemporaryDirectory() as room:
        for name, text in sources.items():
            target = Path(room) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        sys.path.insert(0, room)
        saved_mod = sys.modules.pop("aoi_mesh3d", None)
        try:
            invoke_json = runpy.run_path(str(Path(room) / "makimono_pyodide.py"))["invoke_json"]
            sample = model_sample()
            info = json.loads(invoke_json("aoi_mesh3d", "inspect_mesh3d", json.dumps({"args": [sample, "mm"]})))
            assert info["bounds"]["size"] == [2.0, 2.0, 1.5]
            assert info["printable_watertight"] is True and info["ar_ready"] is True
            glb = json.loads(invoke_json("aoi_mesh3d", "mesh3d_export_payload", json.dumps({"args": [sample, "glb", "mm", True]})))
            assert glb["filename"] == "mesh3d.glb" and base64.b64decode(glb["base64"]).startswith(b"glTF")
            stl = json.loads(invoke_json("aoi_mesh3d", "mesh3d_export_payload", json.dumps({"args": [sample, "stl", "mm", True]})))
            away = {**sample, "x": [x + 6 for x in sample["x"]]}   # 🕶️ two objects as they stand, for the AR viewer
            room_file = json.loads(invoke_json("aoi_mesh3d", "mesh3d_export_payload", json.dumps({"args": [
                [{"mesh": sample, "color_rgba": [0, 0.5, 1, 1]}, {"mesh": away}], "usdz", "cm", True, "workspace", 0.4]})))
            assert (room_file["filename"], room_file["type"]) == ("workspace.usdz", "model/vnd.usdz+zip")
            assert base64.b64decode(room_file["base64"]).count(b'def Mesh "object_') == 2
            assert room_file["inspection"]["bounds"]["size"] == [8.0, 2.0, 1.5]
            assert stl["filename"] == "mesh3d.stl" and len(base64.b64decode(stl["base64"])) == 84 + 50 * len(sample["i"])
        finally:
            sys.path.remove(room)
            sys.modules.pop("aoi_mesh3d", None)
            if saved_mod is not None:
                sys.modules["aoi_mesh3d"] = saved_mod


def workspace_answers(script, value=None):
    """🧰 The workspace's rules (scripts/model_workspace.py) in Node, with the manuscript's words."""
    if not shutil.which("node"):
        pytest.skip("workspace JS check needs Node")
    from scripts import model_studio as model
    from scripts import model_workspace as ws
    data = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")
    head = ("const say=" + json.dumps(data["say"]) + ",sample=" + json.dumps(data["sample"]) + ";" + ws.WORKSPACE_JS +
            "const value=JSON.parse(require('node:fs').readFileSync(0,'utf8')),start=()=>createWorkspace(sample),"
            "tell=(state,text,right)=>{const got=parseWorkspaceCommand(text,state,say,right);return got.ok?applyWorkspaceOp(state,got.op):got},"
            "at=(state,n=0)=>{const {pose,stowed}=state.objects[n];return [pose.position,pose.rotation,pose.scale,stowed]};")
    run = subprocess.run(["node", "-e", head + script], input=json.dumps(value), text=True, capture_output=True)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_model_studio_audit_1145_a11y_bell_and_dial_persistence():
    import pysaiyanweboo as ui
    from scripts import model_studio as model

    page = model.model_panel(ui)["tools/#model-studio"]
    board_input = re.search(r'<input[^>]*id="model-board-file"[^>]*>', page)
    assert board_input and 'aria-label="' in board_input.group(0)
    room_link = re.search(r'<a([^>]*id="model-room-link"[^>]*)>(.*?)</a>', page, re.S)
    assert room_link and 'aria-label="' in room_link.group(1)
    assert len(re.findall(r'<img\b', room_link.group(2))) == 1
    assert '<' not in re.sub(r'<img\b[^>]*>', '', room_link.group(2)).strip()

    _, words, _ = PAGES._rich().app_words(SITE_READ(model.SOURCE), "model-studio")
    assert "バーチャル鈴を置くと鳴らせます" in words["bell_need"]
    assert 'keeper("pswb-drafts:myon-portable-model-dial")' in model.SCRIPT
    assert "words.bell_need" in model.SCRIPT


def test_model_studio_domain_history_steps_and_ram_snapshot():
    got=workspace_answers("""
let s=start(), before=JSON.stringify(snapshotWorkspace(s));
let one=applyWorkspaceOp(s,{type:"move",position:[1,2,0]}).state;
let absent=stepWorkspaceHistory(one,"undo",2);
let two=applyWorkspaceOp(one,{type:"rotate",rotation:[0,0,30]}).state;
let checkpoint=snapshotWorkspace(two);
let three=applyWorkspaceOp(two,{type:"scale",scale:2}).state;
let undo=stepWorkspaceHistory(three,"undo",2), redo=stepWorkspaceHistory(undo.state,"redo",2);
let restored=restoreWorkspaceSnapshot(redo.state,checkpoint);
let undoRestore=stepWorkspaceHistory(restored.state,"undo");
let redoRestore=stepWorkspaceHistory(undoRestore.state,"redo");
let same=restoreWorkspaceSnapshot(redoRestore.state,checkpoint);
let copy=restoreWorkspaceSnapshot(three,checkpoint);
copy.state.objects[0].pose.position[0]=99;
console.log(JSON.stringify({
 absent:!absent.ok&&absent.state===one, invalid:!stepWorkspaceHistory(one,"undo",3).ok,
 undo:JSON.stringify(snapshotWorkspace(undo.state))===JSON.stringify(snapshotWorkspace(one)),
 redo:JSON.stringify(snapshotWorkspace(redo.state))===JSON.stringify(snapshotWorkspace(three)),
 restored:JSON.stringify(snapshotWorkspace(restored.state))===JSON.stringify(checkpoint),
 undoRestore:JSON.stringify(snapshotWorkspace(undoRestore.state))===JSON.stringify(snapshotWorkspace(three)),
 redoRestore:JSON.stringify(snapshotWorkspace(redoRestore.state))===JSON.stringify(checkpoint),
 noExtra:same.state===redoRestore.state, independent:checkpoint.objects[0].pose.position[0]===1,
 serialOnly:!Object.hasOwn(serializeWorkspace(restored.state),"history")&&!Object.hasOwn(serializeWorkspace(restored.state),"future"),
 unchanged:JSON.stringify(snapshotWorkspace(s))===before
}));""")
    assert got and all(got.values()), got


def test_a_ray_in_the_room_holds_the_same_workspace():
    """🕶️ Standing anywhere in a room, turned and sized by chance: a point goes out and comes back, the matrix says the same, and a ray that meets an object in the
    room takes it and carries it as far as the finger goes, in the workspace's own units."""
    import random
    seed = random.Random(20270101)
    worlds = [{"at": [seed.uniform(-3, 3) for _ in range(3)], "heading": seed.uniform(-math.pi, math.pi), "metres": seed.uniform(1, 9) * 10 ** -seed.randint(0, 3),
               "spot": [seed.uniform(-9, 9) for _ in range(3)], "slide": [seed.uniform(-1, 1), seed.uniform(-1, 1)], "side": seed.uniform(-1, 1)} for _ in range(200)]
    away, turned, drift, points, front = workspace_answers("""
      let away=0,turned=0,drift=0,points=0,front=0;const size=v=>Math.hypot(...v),less=(a,b)=>a.map((n,i)=>n-b[i]);
      for(const {at,heading,metres,spot,slide,side} of value){
        const state=start(),room=roomFrame(state,{at,heading,metres}),m=room.matrix,out=room.point(spot);
        const by=[0,1,2].map(r=>m[r]*spot[0]+m[4+r]*spot[1]+m[8+r]*spot[2]+m[12+r]);
        away=Math.max(away,size(less(out,by)),size(less(room.ray({from:out,way:[0,1,0]}).from,spot))*metres);
        turned=Math.max(turned,size(less(room.spin([0,1,0]),[0,0,1])));
        front=Math.max(front,size(less(room.spin([Math.sin(heading),0,Math.cos(heading)]),[0,-1,0])));   // its front looks at the viewer
        const eye=room.point([side*4,-9,8]),aim=p=>{const way=less(room.point(p),eye);return way.map(n=>n/size(way))};
        const sight=roomSight(aim([0,0,.7]),[Math.cos(heading),0,-Math.sin(heading)]),look=p=>room.ray({from:eye,way:sight.way(sight.point(aim(p)))});
        const first=look([0,0,.7]),got=pickObject(state,[first]);if(!got)throw Error("missed");
        const to=got.at.map((n,a)=>n+[...slide,0][a]),{position,leaving}=followRay(state,got,look(to),first);
        drift=Math.max(drift,size(less(position,[...slide,0])));if(leaving)throw Error("left the floor");
        const back=sight.point(sight.way({x:120*slide[0],y:90*slide[1]}));points=Math.max(points,Math.hypot(back.x-120*slide[0],back.y-90*slide[1]));
      }
      process.stdout.write(JSON.stringify([away,turned,drift,points,front]));""", worlds)
    assert max(away, turned, drift, points, front) < 1e-6


def test_every_shape_and_every_step_survives_what_is_said():
    """🧊 200 seeded walks of everyday words: no shape ever changes, ↩️ goes back through the same states, ↪️ forward again, and a saved workspace opens as it was."""
    import random
    seed = random.Random(20261231)
    phrases = ["右に{n}", "左に{n}", "奥に{n}", "手前に{n}", "上に{n}", "下に{n}", "{n}度回して", "左に{n}度回して", "x軸に{n}度", "向き{n}度", "{n}倍", "倍率{n}", "大きく", "小さく",
               "しまって", "全部しまって", "戻ってきて", "もう1つ", "等間隔に並べて", "縦に間隔{n}で並べて", "x={n} y=-{n}", "床に置いて", "元の形に"]
    walks = [[seed.choice(phrases).format(n=round(seed.uniform(1, 9) * 10 ** -seed.randint(0, 3), 6)) for _ in range(12)] for _ in range(200)]
    same, back, again, kinds = workspace_answers("""let same=true,back=true,again=true;const kinds=new Set(),show=state=>JSON.stringify(serializeWorkspace(state));
      for(const walk of value){let state=start();const seen=[show(state)];
        for(const text of walk){const parsed=parseWorkspaceCommand(text,state,say);if(!parsed.ok)throw Error(text);kinds.add(parsed.op.type);
          const got=applyWorkspaceOp(state,parsed.op);if(!got.ok)continue;state=got.state;seen.push(show(state));
          if(state.objects.some(({pose})=>![...pose.position,...pose.rotation,pose.scale].every(Number.isFinite)))throw Error(text);}
        same&&=state.objects.every(({shape})=>JSON.stringify(shape)===JSON.stringify(sample));
        const last=show(state);again&&=show(hydrateWorkspace(JSON.parse(last)))===last;
        for(let n=seen.length-2;n>=0;n--){state=applyWorkspaceOp(state,{type:"undo"}).state;back&&=show(state)===seen[n]}
        for(let n=1;n<seen.length;n++){state=applyWorkspaceOp(state,{type:"redo"}).state;back&&=show(state)===seen[n]}
        back&&=!applyWorkspaceOp(state,{type:"redo"}).ok;}
      console.log(JSON.stringify([same,back,again,[...kinds].sort()]));""", walks)
    assert same and back and again and kinds == sorted({"move", "rotate", "scale", "stow", "stow_all", "recall_all", "add_copy", "align", "reset_pose"})


def test_everyday_words_do_what_they_say():
    """💬 One phrase, one operation, on the object named or selected; words it does not know change nothing."""
    rest = [[0, 0, 0], [0, 0, 0], 1, False]
    want = {"右に1.5": {0: [1.5, 0, 0]}, "左へ2": {0: [-2, 0, 0]}, "奥に１": {0: [0, 1, 0]}, "手前に1": {0: [0, -1, 0]}, "上に3": {0: [0, 0, 3]}, "45度回して": {1: [0, 0, -45]},
            "左に30度回して": {1: [0, 0, 30]}, "x軸に90度": {1: [90, 0, 0]}, "2倍": {2: 2}, "半分に": {2: .5}, "大きくして": {2: 1.25}, "しまって": {3: True},
            "ｘ＝３　ｙ＝－１": {0: [3, -1, 0]}, "倍率0.5": {2: .5}, "位置 2 -1": {0: [2, -1, 0]}}
    got = workspace_answers("""let two=tell(start(),"もう1つ").state,away=tell(two,"物体 2をしまって").state;
      console.log(JSON.stringify({single:value.map(text=>[text,at(tell(start(),text).state)]),named:away.objects.map(o=>o.stowed),
        back:tell(away,"物体2、戻ってきて").state.objects.map(o=>o.stowed),none:tell(two,"戻ってきて").errorKey,unknown:tell(two,"こんにちは"),
        redo:parseWorkspaceCommand("やり直して",two,say).op,undo:parseWorkspaceCommand("元に戻して",two,say).op,column:tell(two,"縦に間隔5で並べて").state.objects.map(o=>o.pose.position),
        turned:[[0,1],[0,-1],[1,1],[1,-1]].map(right=>["右","奥"].map(way=>at(tell(start(),way+"に1",right).state)[0]))}));""", list(want))
    assert dict(got["single"]) == {text: [change.get(n, value) for n, value in enumerate(rest)] for text, change in want.items()}
    assert got["named"] == [False, True] and got["back"] == [False, False] and got["none"] == "none_stowed"
    assert got["unknown"] == {"ok": False, "reason": "unknown"} and got["redo"] == {"type": "redo"} and got["undo"] == {"type": "undo"}
    assert got["column"] == [[0, -2.5, 0], [0, 2.5, 0]]
    assert got["turned"] == [[[1, 0, 0], [0, 1, 0]], [[-1, 0, 0], [0, -1, 0]], [[0, 1, 0], [-1, 0, 0]], [[0, -1, 0], [1, 0, 0]]]


def test_what_a_recogniser_writes_means_what_was_said():
    """🎙️ Numbers in kanji, a full stop, a degree sign and the usual wrong characters lead to the same operation as the typed words; ordinary talk leads to none."""
    pairs = {"右に一": "右に1", "左に二点五動かして。": "左に2.5", "四十五度回して。": "45度回して", "45°回して": "45度回して", "x軸に三十°": "x軸に30度", "百二十度回して": "120度回して",
             "二倍": "2倍", "三つ右": "右に3", "閉まって": "しまって", "もう一つ。": "もう1つ", "物体一をしまって": "物体 1をしまって", "x=マイナス2": "x=-2", "違う。": "元に戻して",
             "間違えた": "元に戻して", "もう一度": "やり直して", "戻ってきて。": "戻ってきて"}
    same, talk, hush = workspace_answers("""const op=text=>parseWorkspaceCommand(text,start(),say).op??null,plain=text=>JSON.stringify(op(text));
      console.log(JSON.stringify([value.pairs.map(([heard,typed])=>[heard,plain(heard)===plain(typed)||plain(heard)+plain(typed)]),value.talk.map(op),value.hush.map(op)]));""",
        {"pairs": list(pairs.items()), "talk": ["今日はいい天気", "一緒に行こう", "そうですね"], "hush": ["マイクを止めて", "聞くのをやめて", "音声オフ"]})
    assert dict(same) == dict.fromkeys(pairs, True) and talk == [None] * 3 and hush == [{"type": "hush"}] * 3


def test_the_voice_mode_is_off_until_pressed_and_names_where_the_sound_goes():
    """🎙️ Both buttons start unpressed and hidden (shown when the browser has them), the places are named on them, and the words for every state are written."""
    import pysaiyanweboo as ui
    from scripts import model_studio as model
    page = model.model_panel(ui)["tools/#model-studio"]
    assert re.findall(r'data-voice="(\w+)" aria-pressed="(\w+)" (hidden)>([^<]+)<', page) == [
        ("device", "false", "hidden", "🔒 声で動かす（端末内だけで聞く）"), ("outside", "false", "hidden", "🌐 声で動かす（提供元へ送って聞く）")]
    assert page.count("voice.start(") == 1 and "button.dataset.voice" in page and "getUserMedia" not in page
    _, words, _ = PAGES._rich().app_words(SITE_READ(model.SOURCE), "model-studio")
    from pswlib.sources import js_source
    source = js_source("voice.js")
    ends = set(re.findall(r'"(denied|silent|network|missing|unavailable|quiet)"', source))
    assert len(ends) == 6 and all(words["voice_" + key] for key in {*ends, "preparing", "fetching", "live", "heard", "lost", *("note_" + place for place in ("device", "outside", "none"))})
    assert all("提供元" in words["voice_note_" + place] for place in ("device", "outside"))
    lead = SITE_READ(model.SOURCE).split("入力は端末の外へ出ません", 1)[1].split("。", 1)[0]
    assert "🌐" in lead   # what may leave the device is not denied above the button


def test_a_virtual_tool_is_a_solid_that_remembers_what_was_dialled():
    """☎️ The manuscript's tools: a closed solid wound outward, put down beside the rest; what is entered stays with the object through a step back, a throw and a file."""
    from scripts import model_studio as model
    tools = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")["tools"]
    assert len({tool["dial"] for tool in tools}) == len(tools) >= 2
    meshes = [model.tool_mesh([tool[axis] for axis in "xyz"], tool["face"]) for tool in tools]
    for tool, mesh in zip(tools, meshes):
        faces, points = list(zip(mesh["i"], mesh["j"], mesh["k"])), list(zip(mesh["x"], mesh["y"], mesh["z"]))
        edges = [(face[n], face[(n + 1) % 3]) for face in faces for n in range(3)]
        assert len(set(edges)) == len(edges) and {(b, a) for a, b in edges} == set(edges)
        volume = sum(a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]) for a, b, c in (tuple(points[n] for n in face) for face in faces)) / 6
        assert volume == pytest.approx(tool["x"] * tool["y"] * tool["z"] * .75 + 8 * math.sin(math.pi / 8) * tool["face"] ** 3 / 5, rel=1e-3)
    got = workspace_answers("""const [tool]=value,bring=state=>applyWorkspaceOp(state,{type:"add_tool",label:tool.name,dial:tool.dial,shape:tool.mesh}).state;
      const fresh=bring(start()),enter=(state,text)=>applyWorkspaceOp(state,{type:"enter",value:text}),dialled=enter(fresh,"119").state,copy=tell(dialled,"もう1つ").state,mesh=()=>true;
      const file=JSON.parse(JSON.stringify(serializeWorkspace(dialled))),refused=change=>{const data=structuredClone(file);Object.assign(data.objects[1],change);return !validateWorkspaceData(data,mesh)};
      const edge=o=>boxOf(applyPoseToMesh(o.shape,o.pose))[0];
      console.log(JSON.stringify({apart:[edge(fresh.objects[0])[1],edge(fresh.objects[1])[0]],before:fresh.objects[1].value,value:dialled.objects[1].value,back:applyWorkspaceOp(dialled,{type:"undo"}).state.objects[1].value,
        plain:[enter(start(),"1").ok,Object.hasOwn(serializeWorkspace(start()).objects[0],"dial")],copies:copy.objects.map(o=>[o.label,o.dial??null,o.value??null]),
        opened:validateWorkspaceData(file,mesh)&&JSON.stringify(serializeWorkspace(hydrateWorkspace(file)))===JSON.stringify(file),
        thrown:tell(tell(dialled,"黒電話をしまって").state,"戻ってきて").state.objects[1].value,refused:[{value:"A"},{value:119},{dial:"x".repeat(13)},{value:"1".repeat(41)}].map(refused),takes:[enter(fresh,"0120").ok,enter(fresh,"1a").ok]}));""",
        [{**tool, "mesh": mesh} for tool, mesh in zip(tools, meshes)])
    assert got["apart"][0] < got["apart"][1] and got["before"] == got["back"] == "" and got["value"] == got["thrown"] == "119" and got["opened"]
    assert got["plain"] == [False, False] and got["refused"] == [True] * 4 and got["takes"] == [True, False]
    assert got["copies"] == [["物体 1", None, None], ["☎️ 黒電話", "1234567890", "119"], ["☎️ 黒電話 3", "1234567890", ""]]


def test_a_furnished_room_keeps_everything_inside_its_walls():
    """🏠 The manuscript's room: nothing stands in anything else; flicked by chance a piece stops at a wall or its neighbour and never goes further than its speed; two change places;
    squares, copies and tools find free floor; ↩️ brings back the desk that was there, and a file opens as it was."""
    import random
    from scripts import model_studio as model
    rooms = model.furnished_rooms(PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio"))
    made = rooms["home"]
    for piece in [piece for room in rooms.values() for piece in room["pieces"]]:
        mesh = piece["mesh"]
        edges = [(face[n], face[(n + 1) % 3]) for face in zip(mesh["i"], mesh["j"], mesh["k"]) for n in range(3)]
        assert len(set(edges)) == len(edges) and {(b, a) for a, b in edges} == set(edges), piece["name"]
    seed = random.Random(20270102)
    flicks = [[seed.randrange(len(made["pieces"])), *(seed.choice((-1, 1)) * seed.uniform(1, 9) * 10 ** -seed.randint(-1, 2) for _ in range(2)), seed.uniform(-180, 180)] for _ in range(600)]
    got = workspace_answers("""
      const room=applyWorkspaceOp(start(),{type:"furnish",...value.made}).state,half=room.room.half,mesh=()=>true,show=state=>JSON.stringify(serializeWorkspace(state));
      const inside=state=>state.objects.every(o=>o.stowed||boxOf(applyPoseToMesh(o.shape,o.pose)).every(([a,b],n)=>n<2?a>=-half-TOUCH&&b<=half+TOUCH:a>=-TOUCH));
      const pairs=state=>{const all=standing(state);return all.reduce((sum,a,n)=>sum+all.slice(n+1).filter(b=>overlap(a,b)).length,0)};
      let walls=true,clear=true,far=0,squares=true,stopped=0,whole=0,settled=0,safeSnap=true,snaps=0,unsnapped=0,state=room;
      for(const [n,vx,vy,turn] of value.flicks){
        const id=state.objects[n].id,before=state.objects[n].pose.position,end=slideTo(state,id,[vx,vy]),went=[0,1].map(a=>end[a]-before[a]),may=[vx,vy].map(v=>v*GLIDE_S);
        far=Math.max(far,...went.map((d,a)=>Math.max(Math.abs(d)-Math.abs(may[a]),-d*Math.sign(may[a]))));
        if(Math.hypot(went[0]-may[0],went[1]-may[1])>.01)stopped++;else whole++;
        state=applyWorkspaceOp(state,{type:"move",id,position:end}).state;walls&&=inside(state);clear&&=pairs(state)===0;
        for(let k=1;k<10;k++) {const frame={...state,objects:state.objects.map((o,i)=>i===n?{...o,pose:{...o.pose,position:before.map((v,a)=>v+(end[a]-v)*k/10)}}:o)};clear&&=validRoomLayout(frame);}
        const grid=applyWorkspaceOp(state,{type:"grid",on:true}).state,put=applyWorkspaceOp(grid,{type:"move",id,position:end,rest:true}).state,at=put.objects[n].pose.position,step=gridStep(put);
        const fitted=settleFlick(grid,id,before,[vx,vy]),land=fitted.objects[n].pose.position;
        const reach=slideTo(grid,id,[0,1].map(a=>(land[a]-end[a])/GLIDE_S));
        safeSnap&&=validRoomLayout(fitted)&&reach.every((v,a)=>Math.abs(v-land[a])<=TOUCH)&&[0,1].every(a=>Math.abs(land[a]-before[a])<=Math.abs(may[a])+TOUCH&&(land[a]-before[a])*Math.sign(may[a])>=-TOUCH);
        if(land.some((v,a)=>v!==end[a]))snaps++;else unsnapped++;
const square=at.slice(0,2).every(v=>Math.abs(v/step-Math.round(v/step))<.01);if(square)settled++;
        squares&&=pairs(put)===0&&inside(put)&&(square||at.every((v,a)=>v===end[a]));
        const rotated=applyWorkspaceOp(state,{type:"rotate",id,rotation:[0,0,turn]}).state;walls&&=inside(rotated);clear&&=pairs(rotated)===0;
      }
      const [a,b]=room.objects,swapped=tell(room,"机と椅子を入れ替えて").state,one=tell(room,"椅子と入れ替えて").state,many=[..."12345678"].reduce(s=>{const next=tell(s,"もう1つ");return next.ok?next.state:s},room);
      const tool=applyWorkspaceOp(room,{type:"add_tool",label:"☎️ 黒電話",dial:"12",shape:sample}).state,file=JSON.parse(show(room)),refused=change=>!validateWorkspaceData({...file,...change},mesh);
      const shifted=followRay(room,{id:a.id,at:[.9,2.4,.7]},{from:[5,2.4,9],way:[0,0,-1]},{way:[0,0,-1]});
      console.log(JSON.stringify({start:[inside(room),pairs(room)],walls,clear,far,squares,stopped,whole,settled,safeSnap,snaps,unsnapped,
        swapped:[swapped,one].map(s=>s.objects.slice(0,2).map(o=>o.pose.position)),was:[a,b].map(o=>o.pose.position),alone:[tell(room,"入れ替えて"),tell(room,"机を入れ替えて")].map(got=>got.errorKey),
        many:[many.objects.length,inside(many),pairs(many),applyWorkspaceOp(many,{type:"add_copy"}).errorKey],tool:[tool.objects.at(-1).pose.scale,inside(tool),pairs(tool)],
        back:show(applyWorkspaceOp(room,{type:"undo"}).state)===show(start()),again:show(applyWorkspaceOp(applyWorkspaceOp(room,{type:"undo"}).state,{type:"redo"}).state)===show(room),
        opened:validateWorkspaceData(file,mesh)&&show(hydrateWorkspace(file))===show(room),refused:[{room:null},{room:{half:0,unit:"m"}},{room:{half:3,unit:"km"}},{grid:"yes"},{objects:[{...file.objects[0],paint:"red"}]}].map(refused),
        pushed:[shifted.leaving,followRay(room,{id:a.id,at:[.9,2.4,.7]},{from:[15,2.4,9],way:[0,0,-1]},{way:[0,0,-1]}).leaving],
        words:["家具を出して","模様替えして","マス目に合わせて","マス目をやめて"].map(text=>parseWorkspaceCommand(text,room,say).op)}));""", {"made": made, "flicks": flicks})
    assert [got[key] for key in ("start", "walls", "clear", "squares")] == [[True, 0], True, True, True] and got["far"] < .002
    assert min(got["stopped"], got["whole"]) > 50 and got["settled"] > 400   # both kinds of ending were met
    assert got["safeSnap"] and got["snaps"] > 0 and got["unsnapped"] > 0
    desk, chair = got["was"]
    assert got["swapped"] == [[[*chair[:2], 0], [*desk[:2], 0]]] * 2 and got["alone"] == ["swap_two"] * 2
    assert got["many"] == [16, True, 0, "too_many_objects"] and got["tool"] == [.1, True, 0]
    assert got["back"] and got["again"] and got["opened"] and got["refused"] == [True] * 5 and got["pushed"] == [False, True]
    assert got["words"] == [{"type": "furnish", "on": True}] * 2 + [{"type": "grid", "on": True}, {"type": "grid", "on": False}]


def test_room_cooking_contact_does_not_exempt_other_objects():
    """Only objects actually at the active pan can use cooking contact."""
    got = workspace_answers("""
const shape=(r,h)=>({type:"mesh3d",x:[-r,r,r,-r],y:[-r,-r,r,r],z:[0,0,h,h],i:[0],j:[1],k:[2]});
const piece=(id,kind,x,y,z,r,h,stowed=false)=>({id,label:id,...kind?{kind}: {},...(kind==="food"?{heat:0}:{}),shape:shape(r,h),pose:{position:[x,y,z],rotation:[0,0,0],scale:1},stowed,paint:"#ffffff"});
const create=objects=>({...createWorkspace(shape(.025,.02)),selected:objects[0].id,nextId:objects.length+1,room:{half:2.8,unit:"m"},objects});
const assert=(b,m)=>{if(!b)throw Error(m)},reject=(s,op)=>{const before=JSON.stringify(s),got=applyWorkspaceOp(s,op);return !got.ok&&got.errorKey==="room_space"&&got.state===s&&JSON.stringify(s)===before};
const valid=s=>validateWorkspaceData(serializeWorkspace(s),()=>true);
let tests=[];
let s=create([piece("table",null,-1,0,0,.5,1),piece("food","food",1,0,0,.025,.02),piece("spoon","spoon",1,1,0,.02,.02)]);
assert(valid(s),"base pure valid");
assert(reject(s,{type:"move",id:"food",position:[-1,0,0]}),"food onto table rejected");
assert(reject(s,{type:"move",id:"spoon",position:[-1,0,0]}),"spoon onto table rejected");
assert(reject(s,{type:"move",id:"food",position:[1,1,0]}),"food onto spoon outside pan");
let stow=applyWorkspaceOp(s,{type:"stow",id:"food"}).state;
let off=applyWorkspaceOp(stow,{type:"move",id:"spoon",position:[1,0,0]}).state;
assert(reject(off,{type:"recall",id:"food"}),"recall collision rejects atomically");
let bad=structuredClone(s);bad.objects[1].pose.position=[-1,0,0];assert(!valid(bad),"invalid mixed file");
tests.push("no-pan, invalid file, recall");
let kitchen=create([piece("table",null,-1,0,0,.3,.4),piece("pan","pan",0,0,0,.12,.015),piece("food","food",1,0,0,.025,.02),piece("spoon","spoon",1,1,0,.015,.02),piece("food2","food",1,-1,0,.025,.02)]);
assert(valid(kitchen),"kitchen valid");
let got=applyWorkspaceOp(kitchen,{type:"move",id:"food",position:[0,0,.015],rest:true});assert(got.ok,"food placement");let inside=got.state;assert(inPan(inside).length===1&&valid(inside),"contained food valid");
got=applyWorkspaceOp(inside,{type:"move",id:"spoon",position:[0,0,.015]});assert(got.ok&&valid(got.state),"spoon contact allowed");inside=got.state;
assert(reject(inside,{type:"move",id:"pan",position:[-1,0,0]}),"pan into table rejected");
assert(reject(inside,{type:"move",id:"food2",position:[-1,0,0]}),"mixed ordinary reject even with pan");
assert(applyWorkspaceOp(inside,{type:"move",id:"food2",position:[1,1,0],rest:true}).ok,"former spoon place clear");
let undo=applyWorkspaceOp(inside,{type:"undo"}).state;assert(valid(undo)&&valid(applyWorkspaceOp(undo,{type:"redo"}).state),"undo redo valid");
assert(JSON.stringify(serializeWorkspace(hydrateWorkspace(serializeWorkspace(inside))))===JSON.stringify(serializeWorkspace(inside)),"hydrate exact");
tests.push("intended pan contact, mixed rejection, undo/redo/roundtrip");
let swirlRoom=create([piece("pan","pan",0,0,0,.12,.015),piece("food","food",.09,0,.06,.02,.02),piece("other",null,0,.09,.06,.02,.02)]);assert(valid(swirlRoom),"swirl initial");assert(swirl(swirlRoom,90)===swirlRoom,"unsafe swirl atomic refusal");
tests.push("unsafe swirl no mutation");
console.log(JSON.stringify(tests));""")
    assert got == ["no-pan, invalid file, recall", "intended pan contact, mixed rejection, undo/redo/roundtrip", "unsafe swirl no mutation"]


def test_room_pouch_contact_is_only_for_food_and_obeys_slide_and_fit():
    """The authored tilted kitchen pouch cannot overlap a shaker; ordinary items glide and snap against it."""
    from scripts import model_studio as model
    data = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")
    got = workspace_answers("""
      const box=o=>boxOf(applyPoseToMesh(o.shape,o.pose)),show=state=>JSON.stringify(serializeWorkspace(state));
      const room=applyWorkspaceOp(start(),{type:"furnish",...value}).state,of=(state,kind)=>state.objects.find(o=>o.kind===kind);
      const pouch=of(room,"pouch"),salt=of(room,"salt"),tilted=applyWorkspaceOp(room,{type:"rotate",id:pouch.id,rotation:[30,0,0]});
      const collide=(state,one,other)=>overlap(box(findObj(state,one)),box(findObj(state,other)));
      const denied=(state,moving,other)=>{
        const position=findObj(state,other).pose.position,got=applyWorkspaceOp(state,{type:"move",id:moving,position});
        const file=serializeWorkspace(state);findObj(file,moving).pose.position=position.slice();
        return [got.ok,got.errorKey,got.state===state,show(got.state)===show(state),!validateWorkspaceData(file,()=>true)];
      };
      const reject=[denied(tilted.state,salt.id,pouch.id),denied(tilted.state,pouch.id,salt.id)];
      // A simple thick pouch makes the swept collision and alternate grid square independently observable.
      const shape=(r,h)=>({type:"mesh3d",x:[-r,r,r,-r],y:[-r,-r,r,r],z:[0,0,h,h],i:[0],j:[1],k:[2]});
      const plain=applyWorkspaceOp(start(),{type:"furnish",room:{half:.5,unit:"m"},pieces:[
        {name:"pouch",kind:"pouch",mesh:shape(.1,.1),x:0,y:0,turn:0},
        {name:"furniture",mesh:shape(.025,.05),x:.125,y:0,turn:0}]}).state;
      const [bag,desk]=plain.objects,end=slideTo(plain,desk.id,[-3,0]),slide=applyWorkspaceOp(plain,{type:"move",id:desk.id,position:end,rest:true}),fit=applyWorkspaceOp(plain,{type:"fit",id:desk.id});
      const food=of(room,"food"),inserted=applyWorkspaceOp(room,{type:"move",id:food.id,position:[-.3,.2,0],rest:true});
      const closed=applyWorkspaceOp(inserted.state,{type:"zip",to:1}),refuse=applyWorkspaceOp(closed.state,{type:"move",id:food.id,position:[.3,-.3,0],rest:true});
      const undo=applyWorkspaceOp(closed.state,{type:"undo"}),again=applyWorkspaceOp(undo.state,{type:"redo"});
      console.log(JSON.stringify({tilted:tilted.ok,reject,slide:[slide.ok,end[0],collide(slide.state,bag.id,desk.id),validRoomLayout(slide.state)],
        fit:[fit.ok,findObj(fit.state,desk.id).pose.position[0],collide(fit.state,bag.id,desk.id),validRoomLayout(fit.state)],
        food:[inserted.ok,inPouch(inserted.state,findObj(inserted.state,pouch.id)).some(o=>o.id===food.id),closed.ok,refuse.errorKey,refuse.state===closed.state,show(undo.state)===show(inserted.state),show(again.state)===show(closed.state)]}));
    """, model.furnished_rooms(data)["kitchen"])
    assert got["tilted"] and got["reject"] == [[False, "room_space", True, True, True]] * 2
    assert got["slide"] == [True, .125, False, True] and got["fit"] == [True, .144, False, True]
    assert got["food"] == [True, True, True, "zip_shut", True, True, True]


def test_what_is_in_the_pan_is_cooked_and_nothing_else_is():
    """🍳 The manuscript's kitchen: food thrown over the pan lands in it and never in other food, a carried pan takes it along, the fire reaches only what is inside, stirring
    is quicker and does not burn; each written dish comes of its own food, done, and of no other; ↩️ and a file keep how far it is, and no food is ever lost."""
    import itertools
    import random
    from scripts import model_studio as model
    data = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")
    kitchen, recipes = model.furnished_rooms(data)["kitchen"], data["recipes"]
    foods = [piece["name"].split(" ", 1)[1] for piece in kitchen["pieces"] if piece.get("kind") == "food"]
    assert all(set(recipe["foods"].split(" ")) <= set(foods) for recipe in recipes)
    seed = random.Random(20270104)
    fires = [[round(seed.uniform(1, 9) * 10 ** -seed.randint(0, 2), 4), seed.random() < .5] for _ in range(300)]
    sets = [list(one) for size in range(1, len(foods) + 1) for one in itertools.combinations(foods, size)]
    got = workspace_answers("""
      const {kitchen,recipes,fires,sets}=value,mesh=()=>true,show=state=>JSON.stringify(serializeWorkspace(state)),room=applyWorkspaceOp(start(),{type:"furnish",...kitchen}).state;
      const byName=(state,name)=>state.objects.find(o=>o.label.endsWith(name)),heats=state=>state.objects.filter(o=>o.kind==="food").map(o=>o.heat);
      const aim=(state,name,over=1.4)=>{const o=byName(state,name),pan=panOf(state);return [o.id,[0,1].map(a=>(pan.at[a]-o.pose.position[a])*over/GLIDE_S)]};
      const toss=(state,name)=>{const [id,speed]=aim(state,name);return applyWorkspaceOp(state,{type:"move",id,position:slideTo(state,id,speed),rest:true}).state};
      const full=value.foods.reduce(toss,room),within=inPan(full).length,apart=inPan(full).map(o=>boxOf(applyPoseToMesh(o.shape,o.pose))),ring=([[a,b],[c,d]])=>[(a+b)/2,(c+d)/2,Math.max(b-a,d-c)/2],clash=apart.map(ring).some(([x,y,r],n,all)=>all.slice(n+1).some(([a,b,q])=>Math.hypot(a-x,b-y)<r+q-.002));
      const pan=panOf(full).id,moved=applyWorkspaceOp(full,{type:"move",id:pan,position:[-9,-9]}).state,taken=inPan(moved).length,far=moved.objects.find(o=>o.id===pan).pose.position;
      let state=toss(room,value.foods[0]),seconds=0,fair=true;const other=heats(state).slice(1);
      for(const [dt,stirred] of fires){const was=state;state=cookStep(state,dt,stirred);const [a]=heats(was),[b]=heats(state);fair&&=b>=a&&b-a<=dt*(stirred?2:1)+.001&&(!stirred||a>=FIRE.burnt||b<FIRE.burnt)&&JSON.stringify(heats(state).slice(1))===JSON.stringify(other)}
      const done=state=>cookStep(state,FIRE.done),shaken=state=>[1,2,3].reduce(state=>applyWorkspaceOp(state,{type:"toss"}).state,state),dishes=sets.map(names=>dishOf(done(shaken(names.reduce(toss,room))),recipes)),unshaken=sets.map(names=>dishOf(done(names.reduce(toss,room)),recipes)),raw=sets.map(names=>dishOf(names.reduce(toss,room),recipes)).filter(Boolean).length;
      const whirled=swirl(full,90),kept=value.foods.every(name=>byName(whirled,name)),burnt=cookStep(full,40),out=applyWorkspaceOp(full,{type:"move",id:byName(full,value.foods[0]).id,position:[-.3,-.3],rest:true}).state;
      const file=JSON.parse(show(burnt)),refused=change=>{const data=structuredClone(file);Object.assign(data.objects.find(o=>o.kind==="food"),change);return !validateWorkspaceData(data,mesh)};
      console.log(JSON.stringify({start:inPan(room).length,within,clash,taken,far,fair,same:cookStep(room,5)===room,dishes,unshaken,raw,round:inPan(whirled).length,kept,
        stages:[0,4,10,25].map(fireStage),paints:[0,5,10,40].map(heat=>cookedPaint({kind:"food",paint:"#d8432f",heat})),plain:cookedPaint({paint:"#123456"}),
        burnt:[...new Set(heats(burnt))],opened:validateWorkspaceData(file,mesh)&&show(hydrateWorkspace(file))===show(burnt),refused:[{heat:-1},{heat:"1"},{kind:"knife"},{heat:61}].map(refused),
        out:[byName(out,value.foods[0]).pose.position,inPan(out).length],back:heats(applyWorkspaceOp(applyWorkspaceOp(done(full),{type:"stow_all"}).state,{type:"undo"}).state),
        missed:inPan(applyWorkspaceOp(room,{type:"move",id:aim(room,value.foods[0])[0],position:slideTo(room,aim(room,value.foods[0])[0],[-9,0]),rest:true}).state).length,
        words:["料理をする","火をつけて","火を消して","火を止めて","まぜて"].map(text=>parseWorkspaceCommand(text,room,say).op)}));""",
        {"kitchen": kitchen, "recipes": recipes, "fires": fires, "sets": sets, "foods": foods})
    assert (got["start"], got["within"], got["clash"], got["taken"], got["round"], got["kept"], got["missed"]) == (0, len(foods), False, len(foods), len(foods), True, 0)
    assert max(got["far"][:2]) < 0 and max(map(abs, got["far"][:2])) < .5 and got["fair"] and got["same"]
    assert dict(zip(map(tuple, sets), got["dishes"])) == {tuple(one): next((recipe["name"] for recipe in recipes if set(recipe["foods"].split(" ")) == set(one)), None) for one in sets} and got["raw"] == 0
    assert {dish for dish in got["dishes"] if dish} - {dish for dish in got["unshaken"] if dish} == {recipe["name"] for recipe in recipes if recipe["toss"]}
    assert got["stages"] == ["raw", "warm", "done", "burnt"] and len(set(got["paints"])) == 4 and got["paints"][0] == "#d8432f" and got["plain"] == "#123456"
    assert got["burnt"] == [40] and got["opened"] and got["refused"] == [True] * 4 and got["out"] == [[-.3, -.3, 0], len(foods) - 1] and got["back"] == [10] * len(foods)
    assert got["words"] == [{"type": "cook", "on": True}, {"type": "fire", "on": True}, {"type": "fire", "on": False}, {"type": "fire", "on": False}, {"type": "stir", "on": True}]


def test_salt_oil_flame_and_a_closed_pouch_keep_their_own_rules():
    """🧂 Salt falls on what is in the pan and nowhere else, one pinch a shake, to a most; the flame's level sets the pace and oil slows only the burning; what is in a closed 🤐 pouch
    stays in it and goes wherever it goes, and nothing gets in; each is one step for ↩️, is said in words, and comes back from a file."""
    import random
    from scripts import model_studio as model
    data = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")
    seed = random.Random(20270102)
    ways = [[seed.uniform(-.06, .06), seed.uniform(-.06, .06), seed.uniform(-170, 170), seed.uniform(.8, 1.05)] for _ in range(60)]
    got = workspace_answers("""
      const {kitchen,ways}=value,mesh=()=>true,room=applyWorkspaceOp(start(),{type:"furnish",...kitchen}).state,of=(state,name)=>state.objects.find(o=>o.label.endsWith(name)),show=state=>JSON.stringify(serializeWorkspace(state));
      const run=(state,...ops)=>ops.reduce((state,op)=>{const got=applyWorkspaceOp(state,op);if(!got.ok)throw Error(op.type+" "+got.errorKey);return got.state},state),pan=panOf(room),bag=of(room,"保存袋"),into=(state,name,at)=>run(state,{type:"move",id:of(state,name).id,position:[...at,0],rest:true});
      const cooking=into(into(room,"トマト",pan.at),"卵",pan.at),salts=state=>state.objects.filter(o=>o.kind==="food").map(o=>o.salt??0),salted=run(cooking,{type:"salt"},{type:"salt"}),most=run(cooking,...Array(9).fill({type:"salt"}));
      const heat=(state,level,seconds,stirred)=>of(cookStep(level?run(state,{type:"flame",level}):state,seconds,stirred),"トマト").heat,oiled=run(cooking,{type:"oil",to:2});
      // 🤐
      const kept=into(into(room,"トマト",[-.3,.2]),"きのこ",[-.3,.2]),names=state=>inPouch(state,of(state,"保存袋")).map(o=>o.label.split(" ")[1]).sort(),closed=run(kept,{type:"zip",to:1}),key=(state,op)=>applyWorkspaceOp(state,op).errorKey;
      const inside=state=>inPouch(state,of(state,"保存袋")).map(o=>ontoSheet(of(state,"保存袋").pose,o.pose.position)),far=(a,b)=>Math.max(...a.map((at,n)=>Math.hypot(at[0]-b[n][0],at[1]-b[n][1])));
      const clear={...closed,objects:closed.objects.filter(o=>o.kind==="pouch"||inPouch(closed,bag).some(k=>k.id===o.id))};let loose=0,gone=0;
      for(const [x,y,turn,scale] of ways){const got=applyWorkspaceOp(applyWorkspaceOp(applyWorkspaceOp(clear,{type:"move",id:bag.id,position:[x,y,0]}).state,{type:"rotate",id:bag.id,rotation:[0,0,turn]}).state,{type:"scale",id:bag.id,scale});if(!got.ok)throw Error(got.errorKey);loose=Math.max(loose,far(inside(got.state),inside(clear)));gone+=inside(got.state).length!==2}
      const tomato=of(closed,"トマト").id,egg=of(closed,"卵").id,away=run(closed,{type:"stow",id:bag.id}),back=run(away,{type:"recall",id:bag.id}),track=zipTrack(bag),file=JSON.parse(show(run(most,{type:"oil"},{type:"flame",level:3},{type:"zip",to:.25})));
      const refused=(kind,change)=>{const data=structuredClone(file);Object.assign(data.objects.find(o=>o.kind===kind),change);return !validateWorkspaceData(data,mesh)};
      const passing=applyWorkspaceOp(closed,{type:"move",id:egg,position:[-.3,.2,0],passing:true}),trims=state=>trimmings(state).map(one=>one.name+(one.flat?"":"-")).join("");
      console.log(JSON.stringify({salts:salts(salted),taste:[cooking,run(cooking,{type:"salt"}),salted,run(salted,{type:"salt"},{type:"salt"})].map(tasteOf),full:key(most,{type:"salt"}),none:key(room,{type:"salt"}),noPan:[{type:"salt"},{type:"oil"},{type:"flame",level:1},{type:"zip",to:1}].map(op=>key(start(),op)),
        unsalted:salts(run(salted,{type:"undo"})),heats:[heat(cooking,0,3),heat(cooking,1,3),heat(cooking,2,3),heat(cooking,3,3),heat(cooking,1,3,true)],oil:[heat(oiled,0,10),heat(oiled,0,20),heat(cooking,0,20),heat(oiled,0,40)],again:[key(run(oiled,{type:"oil"}),{type:"oil"}),key(cooking,{type:"oil",by:-1}),key(cooking,{type:"oil",to:1.5})],rich:[1,3].map(to=>heat(run(cooking,{type:"oil",to}),0,20)),wiped:of(run(oiled,{type:"oil",to:0}),"フライパン").oil??null,once:(data=>{data.objects.find(o=>o.kind==="pan").oil=true;return validateWorkspaceData(data,mesh)&&of(hydrateWorkspace(data),"フライパン").oil})(structuredClone(file)),level:key(cooking,{type:"flame",level:4}),
        names:names(closed),apart:(([a,b])=>Math.hypot(a[0]-b[0],a[1]-b[1]))(inside(closed)),loose,gone,out:[{type:"move",id:tomato,position:[.25,-.12,0]},{type:"stow",id:tomato},{type:"move",id:egg,position:[-.3,.2,0],rest:true}].map(op=>key(closed,op)),
        passing:[passing.ok,applyWorkspaceOp(passing.state,{type:"move",id:egg,position:[-.3,.2,0],rest:true},{since:closed}).errorKey,applyWorkspaceOp(passing.state,{type:"move",id:egg,position:[-.15,-.25,0],rest:true},{since:closed}).ok],
        opened:names(run(closed,{type:"zip",to:0},{type:"move",id:tomato,position:[.25,-.12,0],rest:true})),together:away.objects.filter(o=>o.stowed).map(o=>o.label.split(" ")[1]).sort(),back:show(run(back,{type:"select",id:closed.selected}))===show(closed),
        pull:[track[0],track[1],[(track[0][0]+track[1][0])/2,track[0][1]+.02]].map(at=>{const {part,off}=alongTrack(track,at);return [part,off].map(n=>+n.toFixed(4))}),trims:[room,run(cooking,{type:"salt"},{type:"oil"}),closed].map(trims),
        file:validateWorkspaceData(file,mesh)&&show(hydrateWorkspace(file))===JSON.stringify(file)&&[of(file,"フライパン").flame,of(file,"フライパン").oil,of(file,"保存袋").zip],
        refused:[["food",{salt:10}],["food",{salt:1.5}],["pan",{flame:0}],["pan",{oil:4}],["pouch",{zip:1.1}],["food",{zip:1}],["pan",{salt:1}]].map(one=>refused(...one)),copy:salts(run(salted,{type:"add_copy",id:tomato})).at(-1),
        words:["塩をふって","塩を振って","油をひいて","弱火にして","中火","強火で","火を強くして","火を止めて","強火を止めて","チャックを閉めて","保存袋を閉じて","チャックを開けて","塩入れを右に0.1"].map(text=>parseWorkspaceCommand(text,room,say).op)}));""",
        {"kitchen": model.furnished_rooms(data)["kitchen"], "ways": ways})
    assert got["salts"] == [2, 2, 0, 0, 0] and got["unsalted"] == [1, 1, 0, 0, 0] and got["taste"] == ["none", "good", "good", "much"]
    assert (got["full"], got["none"], got["again"], got["level"]) == ("salt_full", "salt_none", ["oil_full", "oil_none", "bad_op"], "bad_op") and got["noPan"] == ["no_pan"] * 3 + ["no_pouch"]
    assert got["heats"] == [3, 1.5, 3, 6, 3] and got["oil"] == [10, 15, 20, 25] and got["rich"] == [pytest.approx(10 + 10 / 1.5, abs=.001), 14] and (got["wiped"], got["once"]) == (None, 2)
    assert got["names"] == ["きのこ", "トマト"] and got["apart"] > .05 and got["loose"] < .003 and got["gone"] == 0 and got["out"] == ["zip_shut"] * 3
    assert got["passing"] == [True, "zip_shut", True] and got["opened"] == ["きのこ"] and got["together"] == ["きのこ", "トマト", "保存袋"] and got["back"]
    assert got["pull"] == [[0, 0], [1, 0], [.5, .02]] and got["file"] == [3, 1, .25] and got["refused"] == [True] * 7 and got["copy"] == 0
    assert got["trims"] == ["🤐🤐", "🫗🤐🤐🧂-🧂-🟡", "🤐🤐🤐🤐-"]
    assert got["words"][:9] == [{"type": "salt"}, {"type": "salt"}, {"type": "oil"}, {"type": "flame", "level": 1}, {"type": "flame", "level": 2}, {"type": "flame", "level": 3}, {"type": "flame", "level": 3},
                                {"type": "fire", "on": False}, {"type": "fire", "on": False}]
    pouch = got["words"][10]["id"]
    assert got["words"][9:12] == [{"type": "zip", "to": 1}, {"type": "zip", "to": 1, "id": pouch}, {"type": "zip", "to": 0}] and got["words"][12]["type"] == "move" and got["words"][12]["id"] != pouch


def test_an_egg_is_beaten_the_pan_is_tossed_and_each_step_leads_to_the_next():
    """🥢 An egg is out of its shell once it lands in the bowl or the pan, is beaten only in the bowl, and goes with the bowl until it is poured; its own shape never changes. Tossing
    reaches what is in the pan and loses nothing. Whatever is done first, following 👉 ends in the written dish, each step of it one step for ↩️, and a file keeps every stage."""
    import random
    from scripts import model_studio as model
    data = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")
    seed = random.Random(20270106)
    firsts = [seed.sample(["油を少なめに", "油を多めに", "卵を割って", "卵を溶いて", "ご飯を入れて", "卵を入れて", "玉ねぎを入れて", "きのこを入れて", "塩をふって", "フライパンを振って"], seed.randint(0, 4)) for _ in range(60)]
    got = workspace_answers("""
      const {kitchen,recipes,firsts}=value,mesh=()=>true,show=state=>JSON.stringify(serializeWorkspace(state)),room=applyWorkspaceOp(start(),{type:"furnish",...kitchen}).state,of=(state,name)=>state.objects.find(o=>nameOf(o)===name);
      const run=(state,...ops)=>ops.reduce((state,op)=>{const got=applyWorkspaceOp(state,op);if(!got.ok)throw Error(op.type+" "+got.errorKey);return got.state},state),key=(state,op)=>applyWorkspaceOp(state,op).errorKey,say_=(state,text)=>parseWorkspaceCommand(text,state,say).op;
      const egg=of(room,"卵").id,bowl=of(room,"ボウル").id,pan=of(room,"フライパン").id,spot=(state,id)=>findObj(state,id).pose.position,held=state=>inBowl(state).map(nameOf),beat=state=>of(state,"卵").beat;
      const dropped=run(room,{type:"move",id:egg,position:[spot(room,bowl)[0]+.03,spot(room,bowl)[1]-.02,0],rest:true}),thrown=slideTo(room,egg,[0,1].map(a=>(spot(room,bowl)[a]-spot(room,egg)[a])/GLIDE_S)),part=run(dropped,{type:"beat",by:.3}),whole=run(part,{type:"beat",by:.9});
      const over=run(whole,{type:"move",id:bowl,position:[...spot(room,pan).slice(0,2),LIFT]}),tipped=run(over,{type:"rotate",id:bowl,rotation:[0,70,0]}),poured=run(tipped,{type:"put"}),away=run(whole,{type:"stow",id:bowl}),back=run(away,{type:"recall",id:bowl});
      const all=run(poured,...["トマト","玉ねぎ","きのこ","ご飯"].map(name=>({type:"put",id:of(room,name).id}))),tossed=run(all,...Array(12).fill({type:"toss"}));
      // 👉 from any start
      const ends=firsts.map(texts=>{let state=room,burning=false,steps=[],whole=true;
        for(const text of texts){const got=applyWorkspaceOp(state,say_(state,text));if(got.ok)state=got.state}
        for(let n=0;n<40;n++){const next=onward(state,recipes,burning);if(!next||next.step==="serve")break;steps.push(next.step);if(!validRoomLayout(state))whole=false;
          if(next.step==="fire")burning=true;else if(next.step==="wait")state=cookStep(state,1,false);
          else{const was=show(state);state=run(state,{type:next.step,...next.id?{id:next.id}:{},...next.step==="oil"?{to:2}:{}});if(show(run(state,{type:"undo"}))!==was)whole=false}}
        const file=serializeWorkspace(state);return {texts,steps,whole:whole&&validateWorkspaceData(file,mesh)&&show(hydrateWorkspace(file))===JSON.stringify(file),dish:dishOf(state,recipes),in:inPan(state).map(nameOf).sort(),salted:inPan(state).every(o=>o.salt),late:nextStep({...state,objects:state.objects.map(({salt,...o})=>o)},recipes,false)?.step,shells:state.objects.every((o,n)=>JSON.stringify(o.shape)===JSON.stringify(room.objects[n].shape))}});
      const sealed=run(room,{type:"put",id:egg,into:"pouch"},{type:"zip",to:1}),closed=mesh=>{const edges=new Map();for(let n=0;n<mesh.i.length;n++){const t=[mesh.i[n],mesh.j[n],mesh.k[n]];for(const e of [0,1,2].map(a=>t[a]+","+t[(a+1)%3]))edges.set(e,(edges.get(e)??0)+1)}return [...edges].every(([e,n])=>n===1&&edges.get(e.split(",").reverse().join())===1)};
      const volume=({x,y,z,i,j,k})=>i.reduce((sum,_,n)=>{const [a,b,c]=[i[n],j[n],k[n]].map(p=>[x[p],y[p],z[p]]);return sum+(a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6},0);
      console.log(JSON.stringify({beats:[room,dropped,part,whole].map(beat),held:[held(dropped),held(over),held(tipped),held(poured),held(back)],high:inPan(over).length,pan:inPan(poured).map(nameOf),thrown:Math.hypot(...[0,1].map(a=>thrown[a]-spot(room,bowl)[a])),stowed:away.objects.filter(o=>o.stowed).map(nameOf).sort(),same:show(run(back,{type:"select",id:whole.selected}))===show(whole),
        errors:[key(whole,{type:"beat"}),key(room,{type:"beat",by:.1}),key(poured,{type:"beat"}),key(start(),{type:"beat"}),key(room,{type:"toss"}),key(room,{type:"put"}),key(room,{type:"put",id:pan}),key(poured,{type:"put",id:egg}),key(start(),{type:"put",id:"obj-1"}),key(sealed,{type:"beat"}),key(dropped,{type:"beat",by:NaN})],
        tosses:[...new Set(inPan(tossed).map(o=>o.toss))],many:inPan(tossed).length,calm:of(tossed,"保存袋").toss??null,
        looks:[.1,1].map(beat=>dressed({beat,paint:"#ffffff",shape:{}}).paint),solid:[coin(.05,.006),dressed({beat:1,toss:1}).shape].map(shape=>closed(shape)&&volume(shape)>0),plain:dressed(room.objects[0])===room.objects[0],yolk:[dropped,whole].map(state=>trimmings(state).filter(o=>o.name==="🟡").length),ends,
        words:["卵を溶いて","たまごをといて","卵を混ぜて","卵を割って","ごはんを入れて","卵を流して","トマトを保存袋に入れて","玉ねぎをボウルに入れて","フライパンを振って","チャーハンをあおって","塩を振って","油を多めに","油を減らして","油を少し","油をふき取って","チャーハンを作って","次","机と椅子を入れ替えて"].map(text=>say_(room,text)),ids:Object.fromEntries(room.objects.map(o=>[nameOf(o),o.id]))}));""",
        {"kitchen": model.furnished_rooms(data)["kitchen"], "recipes": data["recipes"], "firsts": firsts})
    assert got["beats"] == [0, .1, .4, 1] and got["held"] == [["卵"], ["卵"], ["卵"], [], ["卵"]] and got["high"] == 0 and got["pan"] == ["卵"] and got["thrown"] < .001
    assert got["stowed"] == ["ボウル", "卵"] and got["same"]
    assert got["errors"] == ["beat_done", "beat_none", "beat_none", "no_bowl", "toss_none", "put_which", "put_which", "put_done", "put_which", "zip_shut", "bad_op"]
    assert got["tosses"] == [9] and got["many"] == 5 and got["calm"] is None
    assert len(set(got["looks"])) == 2 and got["solid"] == [True, True] and got["plain"] and got["yolk"] == [1, 0]
    dishes = {frozenset(recipe["foods"].split(" ")): recipe["name"] for recipe in data["recipes"]}
    for end in got["ends"]:
        assert end["salted"] and end["late"] == "salt"   # also when it was done first
        assert end["whole"] and end["shells"] and len(end["steps"]) < 40 and end["dish"] == dishes[frozenset(end["in"])], end
    assert got["ends"] and next(end["steps"] for end in got["ends"] if not end["texts"])[:10] == ["oil", "beat", "fire", "put", "put", "toss", "toss", "toss", "salt", "wait"]
    ids, words = got["ids"], got["words"]
    assert words[:3] == [{"type": "beat", "id": ids["卵"]}] * 3 and words[3] == {"type": "put", "id": ids["卵"], "into": "bowl"}
    assert words[4:8] == [{"type": "put", "id": ids["ご飯"]}, {"type": "put", "id": ids["卵"]}, {"type": "put", "id": ids["トマト"], "into": "pouch"}, {"type": "put", "id": ids["玉ねぎ"], "into": "bowl"}]
    assert words[8:] == [{"type": "toss"}, {"type": "toss"}, {"type": "salt"}, {"type": "oil", "to": 3}, {"type": "oil", "by": -1}, {"type": "oil", "to": 1}, {"type": "oil", "to": 0}, {"type": "cook", "on": True}, {"type": "next"}, words[-1]] and words[-1]["type"] == "swap"


def test_the_places_lead_to_each_other_and_keep_what_was_done_there():
    """🚪 Following 👉 alone goes the whole way round, from the bench's own solid through the room, the kitchen, the plate, the table and the gym and on to the next dish. A place is as it was
    left, each step is one step for ↩️, a file holds all of the places, and nothing stands in anything else. Small things stand on furniture, go with it, and not on a chair's back."""
    import random
    import runpy
    from scripts import model_studio as model
    data = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")
    seed = random.Random(20270107)
    spots = [[seed.uniform(-2.7, 2.7), seed.uniform(-2.7, 2.7)] for _ in range(300)]
    got = workspace_answers("""
      const {rooms,recipes,spots}=value,mesh=()=>true,show=state=>JSON.stringify(serializeWorkspace(state)),of=(state,name)=>state.objects.find(o=>nameOf(o)===name),key=(state,op)=>applyWorkspaceOp(state,op).errorKey??null;
      const run=(state,...ops)=>ops.reduce((state,op)=>{const got=applyWorkspaceOp(state,op);if(!got.ok)throw Error(op.type+" "+got.errorKey);return got.state},state),go=(to,id)=>({type:"go",to,id,...rooms[to]}),box=o=>boxOf(applyPoseToMesh(o.shape,o.pose));
      let state=start(),burning=false,whole=true;const own=show(state),steps=[],seen={};
      for(let n=0;n<60;n++){const next=onward(state,recipes,burning);steps.push(placeOf(state)+" "+next.step);if(next.step==="fire"){burning=true;continue}if(next.step==="wait"){state=cookStep(state,1,false);continue}
        const was=show(state),meal=state.objects.find(o=>o.meal)?.id,op={show:go("home",state.selected),cook:go("kitchen"),gym:go("gym"),home:go("home"),clear:go("kitchen",next.id),carry:go("home",meal),serve:{type:"serve",recipes,pieces:rooms.kitchen.pieces}}[next.step]??{type:next.step,...next.id?{id:next.id}:{},...next.step==="oil"?{to:2}:{}};
        state=run(state,op);seen[next.step]??=state;if(next.step==="serve")burning=false;
        const file=serializeWorkspace(state);whole&&=show(run(state,{type:"undo"}))===was&&(!state.room||validRoomLayout(state))&&validateWorkspaceData(file,mesh)&&show(hydrateWorkspace(JSON.parse(JSON.stringify(file))))===JSON.stringify(file);
        if(next.step==="clear")break}
      const home=seen.show,guest=home.objects.at(-1),table=of(home,"座卓"),plate=seen.carry.objects.find(o=>o.meal),desk=of(home,"机"),phone=run(home,{type:"add_tool",label:"☎️ 黒電話",dial:"12",shape:rooms.phone}),call=of(phone,"黒電話").id,on=run(phone,{type:"on",id:call,under:desk.id});
      const moved=run(on,{type:"move",id:desk.id,relative:true,position:[-.9,-.1,0]},{type:"rotate",id:desk.id,rotation:[0,0,20],relative:true}),gone=run(on,{type:"stow",id:desk.id}),spot=(state,id)=>findObj(state,id).pose.position;
      // wherever a hand passes with a small thing nothing is cut through, and it can be let go only where something bears it
      let clear=true,let_go=0,refused=0;for(const [x,y] of spots){const got=applyWorkspaceOp(on,{type:"move",id:call,position:[x,y,spot(on,call)[2]],passing:true});if(!got.ok){clear=false;continue}
        const down=applyWorkspaceOp(got.state,{type:"move",id:call,position:spot(got.state,call),rest:true});if(down.ok){let_go++;const z=box(findObj(down.state,call))[2][0];clear&&=validRoomLayout(down.state)&&(z===0||down.state.objects.some(o=>!o.kind&&o.id!==call&&Math.abs(box(o)[2][1]-z)<.002&&bears(o,findObj(down.state,call))))}else{refused++;clear&&=down.errorKey==="no_perch"}}
      const kitchen=run(home,go("kitchen")),spoon=of(kitchen,"木べら").id,left=run(kitchen,{type:"move",id:spoon,relative:true,position:[0,.05,0]}),there=run(left,go("home"),go("kitchen")),file=JSON.parse(show(left));
      const bad=change=>{const data=structuredClone(file);change(data);return !validateWorkspaceData(data,mesh)};
      console.log(JSON.stringify({steps:steps.filter((s,n)=>s!==steps[n-1]),whole,own:own===JSON.stringify({schema:WORKSPACE_SCHEMA,...state.away.bench?{selected:state.away.bench.selected,objects:state.away.bench.objects}:{}}),
        guest:{size:Math.max(...box(guest).map(([a,b])=>b-a)),low:box(guest)[2][0],under:box(table)[2][1],label:guest.label},plate:[box(plate)[2][0],plate.meal,plate.left,plate.label],
        emptied:seen.clear.objects.filter(o=>o.kind==="dish").map(o=>[o.label,o.meal??null]),fresh:inPan(seen.serve).length===0&&["卵","ご飯"].every(name=>{const o=of(seen.serve,name);return o.heat===0&&!o.salt&&!o.toss&&!o.beat}),oil:of(seen.serve,"フライパン").oil??null,
        rides:[box(findObj(on,call))[2][0],spot(moved,call).map((n,a)=>n-spot(on,call)[a]),box(findObj(moved,call))[2][0],bears(findObj(moved,desk.id),findObj(moved,call)),gone.objects.filter(o=>o.stowed).length,show(run(gone,{type:"recall",id:desk.id},{type:"select",id:on.selected}))===show(on)],
        hand:[clear,let_go>0,refused>0],kept:spot(there,spoon)[1]-spot(kitchen,spoon)[1],again:findObj(run(there,{type:"furnish",...rooms.kitchen}),spoon)===undefined,
        errors:[key(home,go("home")),key(hydrateWorkspace({...file,away:{}}),{type:"go",to:"bench"}),key(home,go("kitchen",desk.id)),key(kitchen,go("home",of(kitchen,"フライパン").id)),key(home,go("bench",guest.id)),key(home,{type:"on",id:desk.id,under:table.id}),key(home,{type:"on",id:guest.id,under:of(home,"椅子").id}),key(home,{type:"eat"}),key(kitchen,{type:"serve",recipes}),key(home,go("cellar"))],
        bad:[d=>{d.away.home.objects[0].paint="red"},d=>{d.away.kitchen=structuredClone(d.away.home)},d=>{d.away.home.away={}},d=>{d.away=[]},d=>{d.away.gym=structuredClone(d.away.home)},d=>{d.away.home.objects[0].pose.position[0]=9},d=>{d.objects.find(o=>o.kind==="dish").meal="x"},d=>{d.objects.find(o=>o.kind==="food").left=1}].map(bad),
        words:["台所へ","部屋に戻って","ジムへ","作業台へ","チャーハンを食卓へ運んで","お皿を部屋へ","運動する","料理を食べる","皿に盛って","卵を盛り付けて"].map(text=>parseWorkspaceCommand(text,kitchen,say).op),
        put:["黒電話を机に置いて","机に黒電話を載せて"].map(text=>{const {type,id,under}=parseWorkspaceCommand(text,phone,say).op;return [type,id===call,under===desk.id]}),plateId:of(kitchen,"お皿").id,trims:[seen.carry,seen.salt].map(state=>trimmings(state).map(({name,shape,paint,opacity})=>({name,shape,paint,opacity}))),size:JSON.stringify(serializeWorkspace(seen.clear),null,2).length}));""",
        {"rooms": {**model.furnished_rooms(data), "phone": model.tool_mesh([2, 1.6, 1.2], .6)}, "recipes": data["recipes"], "spots": spots})
    assert got["steps"] == ["bench show", "home cook", "kitchen oil", "kitchen beat", "kitchen fire", "kitchen put", "kitchen toss", "kitchen salt", "kitchen wait", "kitchen serve", "kitchen carry",
                            "home eat", "home gym", "gym home", "home clear"]
    assert got["whole"] and got["own"]
    assert got["guest"]["size"] == pytest.approx(.3, abs=1e-4) and got["guest"]["low"] == pytest.approx(got["guest"]["under"]) == pytest.approx(.38) and got["guest"]["label"] == "物体 1"
    assert got["plate"] == [pytest.approx(.38), "🍚 チャーハン", 3, "🍽️ お皿"] and got["emptied"] == [["🍽️ お皿", None]] and got["fresh"] and got["oil"] is None
    height, went, still, borne, hidden, same = got["rides"]
    assert height == still == pytest.approx(.72) and math.hypot(*went) > .1 and borne and hidden == 2 and same
    assert got["hand"] == [True] * 3 and got["kept"] == pytest.approx(.05) and got["again"]
    assert got["errors"] == ["here", "no_place", "carry_not", "carry_not", "carry_not", "no_perch", "no_perch", "eat_none", "serve_none", "bad_op"]
    assert got["bad"] == [True] * 8
    to = lambda place, along=False, **more: {"type": "go", "to": place, "along": along, **more}
    assert got["words"] == [to("kitchen"), to("home"), to("gym"), to("bench"), to("home", True), to("home", id=got["plateId"]), {"type": "gym", "on": True}, {"type": "eat"}, {"type": "serve"}, {"type": "serve"}]
    assert got["put"] == [["on", True, True]] * 2
    # 🕶️ what is seen on the things goes to the AR viewer too, each part a solid with its own colour
    assert ["".join(part["name"] for part in trims) for trims in got["trims"]] == ["🍽️🍽️🍽️", "🫗🤐🤐🧂🧂"]
    usdz = runpy.run_path(str(ROOT / "vendor/aoi_mesh3d.py"))["mesh3d_export_payload"]
    for trims in got["trims"]:
        file = usdz([{"mesh": part["shape"], "color_rgba": [*(int(part["paint"][n:n + 2], 16) / 255 for n in (1, 3, 5)), part["opacity"]]} for part in trims], "usdz", "m", True, "workspace", .4)
        assert base64.b64decode(file["base64"]).count(b'def Mesh "object_') == len(trims)
    assert got["size"] < 256 * 1024   # 📂 opens what 💾 keeps, with every place in it


def test_a_struck_bag_swings_by_its_closed_form_and_comes_to_rest():
    """🥊 The swing solves the damped pendulum (checked against finite differences), hands over its own state at any moment, and is stronger for a stronger blow; a light touch
    is none, no series of blows leans it past its limit, and the point it hangs from never moves."""
    import random
    seed = random.Random(20270105)
    cases = [{"angle": [seed.uniform(-50, 50), seed.uniform(-50, 50)], "speed": [seed.choice((-1, 1)) * seed.uniform(1, 9) * 10 ** -seed.randint(-1, 2) for _ in range(2)],
              "t": seed.uniform(0, 8), "u": seed.uniform(0, 4), "blows": [[seed.uniform(-1, 1), seed.uniform(-1, 1), seed.uniform(0, 1.5), seed.uniform(.15, 1)] for _ in range(30)]} for _ in range(200)]
    law, same, lean, top, light, grows, rest = workspace_answers("""let law=0,same=0,lean=0,top=0,light=true;const still={angle:[0,0],speed:[0,0]},far=(a,b)=>Math.max(...a.map((n,i)=>Math.abs(n-b[i])));
      for(const {angle,speed,t,u,blows} of value){
        const at=s=>swingAt({angle,speed},s),h=1e-3,[a,b,c]=[at(t-h),at(t),at(t+h)];
        for(const n of [0,1]){const v=(c.angle[n]-a.angle[n])/(2*h),w=(c.angle[n]-2*b.angle[n]+a.angle[n])/h**2;
          law=Math.max(law,Math.abs(v-b.speed[n]),Math.abs(w+2*SWING.fade*b.speed[n]+(SWING.turn**2+SWING.fade**2)*b.angle[n]))}
        const two=swingAt(at(t),u),one=at(t+u);same=Math.max(same,far(two.angle,one.angle),far(two.speed,one.speed));
        let swing=still;for(const [x,y,power,wait] of blows){const got=strike(swing,[x,y],power);if(power<SWING.light)light&&=got.points===0&&got.swing===swing;
          for(let s=0;s<3;s+=.05)lean=Math.max(lean,Math.hypot(...swingAt(got.swing,s).angle));swing=swingAt(got.swing,wait)}
        const pose={position:[1,-2,0],rotation:[0,0,0],scale:1.3},hung=hangPose(pose,at(t).angle),m=rotationMatrixXYZ(...hung.rotation);
        top=Math.max(top,far([0,1,2].map(r=>hung.position[r]+m[r][2]*HANG*1.3),[1,-2,HANG*1.3]));
      }
      const peak=power=>{const {swing}=strike(still,[1,0],power);let most=0;for(let s=0;s<3;s+=.01)most=Math.max(most,swingAt(swing,s).angle[0]);return most},peaks=[.05,.1,.3,.6,1].map(peak);
      const after=swingAt(strike(still,[0,1],1).swing,8);
      console.log(JSON.stringify([law,same,lean,top,light,peaks.every((p,n)=>!n||p>peaks[n-1])&&peaks[4]>30,Math.hypot(...after.angle)]));""", cases)
    assert law < .02 and same < 1e-9 and lean <= 50.001 and top < 1e-9 and light and grows and rest < 1


def test_a_trembling_hand_is_calmed_and_a_moving_one_is_not_held_back():
    """🎚️ Trembling of a chance size shrinks as ``steady`` grows, a movement of a twentieth of the picture or more arrives at once, and nothing ever passes the hand."""
    import random
    seed = random.Random(20270103)
    cases = [{"steady": seed.uniform(0, .9), "size": seed.uniform(1, 9) * 10 ** -seed.randint(3, 5), "noise": [[seed.uniform(-1, 1), seed.uniform(-1, 1)] for _ in range(200)],
              "far": [seed.uniform(.04, .5), seed.uniform(.04, .5)]} for _ in range(100)]
    shrunk, late, passed = workspace_answers("""let shrunk=true,late=0,passed=0;
      for(const {steady,size,noise,far} of value){
        const spread=steady=>{let at=null,sum=0;for(const [x,y] of noise){const now={x:.5+x*size,y:.5+y*size};const next=calmPlace(at,now,steady);
          if(at)passed=Math.max(passed,Math.hypot(next.x-at.x,next.y-at.y)-Math.hypot(now.x-at.x,now.y-at.y));at=next;sum+=(at.x-.5)**2+(at.y-.5)**2}return Math.sqrt(sum/noise.length)};
        const plain=spread(0),calm=spread(steady);shrunk&&=calm<=plain*(1+1e-9)&&(steady<.3||size>.005||calm<plain*.95);
        const to={x:.5+far[0],y:.5+far[1]},got=calmPlace({x:.5,y:.5},to,steady);late=Math.max(late,Math.hypot(got.x-to.x,got.y-to.y));
      }
      console.log(JSON.stringify([shrunk,late,passed]));""", cases)
    assert shrunk and late < 1e-12 and passed < 1e-12


def test_room_operations_reject_impossible_geometry_without_changing_the_last_pose():
    """Room occupancy, dimensions, restore and normal workspace cap stay distinct."""
    from scripts import model_studio as model
    made = model.furnished_rooms(PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio"))["home"]
    got = workspace_answers("""
      const normal=start(),room=applyWorkspaceOp(normal,{type:"furnish",...value}).state;
      const [desk,chair,bed,shelf,sofa]=room.objects,show=s=>JSON.stringify(s);
      const reject=(state,op)=>{const before=show(state),got=applyWorkspaceOp(state,op);return !got.ok&&got.errorKey==="room_space"&&got.state===state&&show(state)===before;};
      const grid=applyWorkspaceOp(room,{type:"grid",on:true}).state;
      const stowed=applyWorkspaceOp(room,{type:"stow",id:desk.id}).state;
      const occupied=applyWorkspaceOp(stowed,{type:"move",id:chair.id,position:desk.pose.position}).state;
      const file=serializeWorkspace(room),{room:omitted,...normalImport}=file,bad=change=>!validateWorkspaceData({...file,...change},()=>true);
      const outside=(stowed=false)=>file.objects.map((o,n)=>n?o:{...o,stowed,pose:{...o.pose,position:[99,99,0]}});
      const overlapFile=file.objects.map((o,n)=>n?o:{...o,pose:{...o.pose,position:chair.pose.position}});
      let many=normal;for(let n=0;n<15;n++){const added=applyWorkspaceOp(many,{type:"add_copy"});if(added.ok)many=added.state;}
      const swap=applyWorkspaceOp(room,{type:"swap",id:desk.id,other:chair.id});
      console.log(JSON.stringify({rejects:[reject(room,{type:"scale",id:desk.id,scale:10}),
        reject(room,{type:"move",id:desk.id,position:chair.pose.position}),reject(grid,{type:"move",id:desk.id,position:chair.pose.position,rest:true}),
        reject(room,{type:"swap",id:bed.id,other:sofa.id}),reject(occupied,{type:"recall",id:desk.id}),
        reject(room,{type:"update_shape",id:desk.id,shape:{...desk.shape,x:desk.shape.x.map(n=>n*100)}})],
        files:[bad({room:{half:"2.8",unit:"m"}}),bad({room:{half:2.8,unit:"m",extra:1}}),bad({objects:outside()}),bad({objects:outside(true)}),bad({objects:overlapFile}),bad({objects:file.objects.map((o,n)=>n?o:{...o,paint:["#abcdef"]})})],
        normal:[many.objects.length,applyWorkspaceOp(many,{type:"add_copy"}).errorKey,!validateWorkspaceData(normalImport,()=>true)],
        swap:[swap.ok,swap.state.objects[0].pose.position,swap.state.objects[1].pose.position],was:[chair.pose.position,desk.pose.position],
        room:validateWorkspaceData(file,()=>true)&&JSON.stringify(serializeWorkspace(hydrateWorkspace(file)))===JSON.stringify(file)&&JSON.stringify(occupied.objects[1].pose.position)===JSON.stringify(desk.pose.position)}));""", made)
    assert got["rejects"] == [True] * 6 and got["files"] == [True] * 6
    assert got["normal"] == [6, "too_many_objects", True]
    assert got["swap"] == [True, *got["was"]] and got["room"]


def test_every_word_the_studio_offers_is_understood():
    """📨 The box's suggestions and the examples say things the workspace knows."""
    from scripts import model_studio as model
    from tests.test_examples import example_entries
    data = PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio")
    tools = {tool["name"].split(" ", 1)[1] for tool in data["tools"]}   # ☎️ a tool comes when it is named
    assert tools & set(data["phrases"])
    said = [phrase for phrase in data["phrases"] if phrase not in tools] + [entry["write"].strip() for entry in example_entries("model-studio", "言葉で動かす")]
    known = workspace_answers("console.log(JSON.stringify(value.map(text=>parseWorkspaceCommand(text,start(),say).ok)));", said)
    assert len(said) >= 16 and all(known), dict(zip(said, known))


def test_a_ray_takes_the_nearest_object_and_carries_it():
    """✋ A ray (from a finger today, a tracked hand later) takes the front object; followed from above it slides on its height, from the side it rises;
    past the edge or above the horizon it is leaving; a near miss is taken by the ring."""
    got = workspace_answers("""const down=(x,y)=>({from:[x,y,9],way:[0,0,-1]});const two=tell(start(),"もう1つ").state;
      const above=applyWorkspaceOp(two,{type:"move",id:"obj-2",position:[0,0,5]}).state,held=pickObject(two,[down(.2,.1)]),slid=followRay(two,held,down(1.2,.6),down(.2,.1));
      const side=x=>({from:[0,-9,.5],way:[0,Math.sqrt(1-x*x),x]}),grip=pickObject(two,[side(0)]),rose=followRay(two,grip,side(.1),side(0)),sunk=followRay(two,grip,side(-.2),side(0));
      // the matrix of a plain perspective view from z=10 looking down: what a ray through a point meets is that point
      const f=1/Math.tan(Math.PI/8),matrix=[f,0,0,0, 0,f,0,0, 0,0,-1.002,-1, 0,0,9.82,10],seen=viewRay(matrix,.3*f/10,-.2*f/10),t=-seen.from[2]/seen.way[2];
      const near=v=>v.map(n=>+n.toFixed(6)||0);
      console.log(JSON.stringify({front:pickObject(above,[down(0,0)]).id,behind:held.id,miss:pickObject(two,[down(0,4)]),ring:pickObject(two,[down(0,1.1),down(0,.9)])?.id,
        slid:[near(slid.position),slid.leaving],off:followRay(two,held,down(40,0),down(.2,.1)).leaving,sky:followRay(two,held,{from:[0,0,9],way:[0,0,1]},down(.2,.1)),
        rose:near(rose.position),sunk:near(sunk.position),hit:near(seen.from.map((v,a)=>v+seen.way[a]*t)),away:pickObject(tell(two,"全部しまって").state,[down(0,0)]),
        room:[viewRoom(start()),viewRoom(tell(start(),"右に30").state)].map(({mid,side,low})=>[mid,side,low])}));""")
    assert got["front"] == "obj-2" and got["behind"] == "obj-1" and got["miss"] is None and got["ring"] == "obj-1" and got["away"] is None
    assert got["slid"] == [[1, .5, 0], False] and got["off"] is True and got["sky"] == {"position": None, "leaving": True}
    assert got["rose"][0] == 0 and got["rose"][2] > .5 and got["sunk"][2] == 0 and got["hit"] == [.3, -.2, 0]
    assert got["room"][0] == [[0, 0, 0], 6, 0] and got["room"][1][0] == [0, 0, 0] and got["room"][1][1] > 60


def test_dropping_a_room_piece_on_another_swaps_only_their_places():
    """🔀 A pinched or flicked piece let go over another names that partner; empty floor, the bag and the pan do not."""
    from scripts import model_studio as model

    made = model.furnished_rooms(PAGES._rich().app_data(SITE_READ(model.SOURCE), "model-studio"))
    got = workspace_answers("""
      const room=applyWorkspaceOp(start(),{type:"furnish",...value.home}).state,down=(x,y)=>({from:[x,y,9],way:[0,0,-1]});
      const [desk,chair,bed]=room.objects,atPiece=o=>down(o.pose.position[0],o.pose.position[1]);
      const partner=dropSwapTarget(room,desk.id,atPiece(chair)),empty=dropSwapTarget(room,desk.id,down(0,0));
      const swapped=applyWorkspaceOp(room,{type:"swap",id:desk.id,other:partner}).state;
      const kept=o=>JSON.stringify([o.shape,o.pose.rotation,o.pose.scale,o.pose.position[2]]);
      const gym=applyWorkspaceOp(room,{type:"furnish",...value.gym}).state,bag=gym.objects.find(o=>o.kind==="bag");
      const kitchen=applyWorkspaceOp(room,{type:"furnish",...value.kitchen}).state,pan=kitchen.objects.find(o=>o.kind==="pan"),food=kitchen.objects.find(o=>o.kind==="food");
      console.log(JSON.stringify({partner,chair:chair.id,empty,places:[swapped.objects[0].pose.position,swapped.objects[1].pose.position],
        was:[desk.pose.position,chair.pose.position],kept:[kept(swapped.objects[0])===kept(desk),kept(swapped.objects[1])===kept(chair)],
        noRoom:dropSwapTarget(start(),"obj-1",down(0,0)),bag:dropSwapTarget(gym,bag.id,atPiece(bag)),pan:dropSwapTarget(kitchen,food.id,atPiece(pan)),
        bedSofa:applyWorkspaceOp(room,{type:"swap",id:bed.id,other:room.objects.find(o=>o.label.includes("ソファ")).id}).ok}));""", made)
    assert got["partner"] == got["chair"] and got["empty"] is None and got["noRoom"] is None
    assert got["places"] == [got["was"][1], got["was"][0]] and got["kept"] == [True, True]
    assert got["bag"] is None and got["pan"] is None and got["bedSofa"] is False


def test_drop_swap_does_not_see_through_nonparticipating_objects():
    """A cooking item or bag still occludes furniture behind its visible surface."""
    got = workspace_answers("""
      const cube={type:"mesh3d",x:[-.25,.25,.25,-.25,-.25,.25,.25,-.25],y:[-.25,-.25,.25,.25,-.25,-.25,.25,.25],z:[0,0,0,0,1,1,1,1],
        i:[0,0,4,4,0,0,1,1,2,2,3,3],j:[1,2,5,6,1,5,2,6,3,7,0,4],k:[2,3,6,7,5,4,6,5,7,6,4,7]};
      const piece=(n,x,y,kind)=>({id:"obj-"+n,label:"Piece "+n,shape:cube,pose:{position:[x,y,0],rotation:[0,0,0],scale:1},stowed:false,...kind?{kind}:{}});
      const ray={from:[-2,0,.5],way:[1,0,0]};
      const room=kind=>({schema:WORKSPACE_SCHEMA,room:{half:3,unit:"m"},selected:"obj-1",nextId:4,
         objects:[piece(1,-1,1),piece(2,0,0,kind),piece(3,1,0)],history:[]});
      const blocked=["bag","pan","food","spoon"].map(kind=>{const s=room(kind);return [validRoomLayout(s),pickObject(s,[ray])?.id,dropSwapTarget(s,"obj-1",ray)];});
      const s=room(undefined),partner=dropSwapTarget(s,"obj-1",ray),after=applyWorkspaceOp(s,{type:"swap",id:"obj-1",other:partner});
      const back=applyWorkspaceOp(after.state,{type:"undo"}),data=serializeWorkspace(after.state);
      console.log(JSON.stringify({blocked,partner,swap:after.ok,undo:JSON.stringify(serializeWorkspace(back.state))===JSON.stringify(serializeWorkspace(s)),hydrate:JSON.stringify(serializeWorkspace(hydrateWorkspace(data)))===JSON.stringify(data)}));""")
    assert got == dict(blocked=[[True,"obj-2",None]]*4, partner="obj-2", swap=True, undo=True, hydrate=True)


def test_model_studio_workspace_state_and_commands():
    import runpy
    import shutil
    import pysaiyanweboo as ui
    from scripts import model_studio as model
    from scripts import model_workspace as ws

    page = model.model_panel(ui)["tools/#model-studio"]
    for token in (
        'id="model-stage"', 'id="model-stowed"', 'id="model-cmd-form"', 'id="model-cmd"',
        'id="model-yaw"', 'id="model-scale"', 'id="model-rotary-panel"',
        'id="model-save-workspace"', 'data-rotary-rotor', 'data-ui-dial',
        'id="model-marker"', 'id="model-marker-start"', 'id="model-marker-point"', 'data-chrome-private',
    ):
        assert token in page
    assert page.count('class="ui-rotary-dial"') == 2
    assert page.count('.ui-rotary-dial{') == 1

    if not shutil.which("node"):
        pytest.skip("workspace JS check needs Node")

    aoi = runpy.run_path(str(ROOT / "vendor/aoi_mesh3d.py"))
    sample = model_sample()
    sample_json = json.dumps(sample)
    js = ws.WORKSPACE_JS + f"""
const assert = (ok, msg) => {{ if (!ok) throw Error(msg); }};
const sample = {sample_json};
let s = createWorkspace(sample);
assert(JSON.stringify(applyPoseToMesh(sample, s.objects[0].pose)) === JSON.stringify(sample), "identity drift");
const orig = JSON.stringify(sample);

// Local shape stays immutable across move, rotate, scale, stow, recall_all, align, reset, undo.
s = applyWorkspaceOp(s, {{type: "move", position: [2, -1, 0.5]}}).state;
s = applyWorkspaceOp(s, {{type: "rotate", rotation: [15, -20, 45]}}).state;
s = applyWorkspaceOp(s, {{type: "scale", scale: 1.5}}).state;
const transformed = applyPoseToMesh(s.objects[0].shape, s.objects[0].pose);
assert(JSON.stringify(s.objects[0].shape) === orig, "shape mutated after pose ops");

s = applyWorkspaceOp(s, {{type: "stow"}}).state;
assert(s.objects.length === 1 && s.objects[0].stowed === true, "stow must preserve object");
assert(JSON.stringify(s.objects[0].shape) === orig, "shape lost while stowed");

const recalled = applyWorkspaceOp(s, {{type: "recall_all"}});
assert(recalled.ok && recalled.detail.recalledCount === 1 && recalled.state.objects[0].stowed === false, "recall_all failed");
assert(JSON.stringify(recalled.state.objects[0].pose) === JSON.stringify(s.objects[0].pose), "pose lost across stow/recall");
s = recalled.state;

s = applyWorkspaceOp(s, {{type: "add_copy"}}).state;
assert(s.objects.length === 2, "add_copy failed");
s = applyWorkspaceOp(s, {{type: "align", spacing: 4}}).state;
assert(s.objects[0].pose.position[0] === -2 && s.objects[1].pose.position[0] === 2, "align spacing wrong");
s = applyWorkspaceOp(s, {{type: "undo"}}).state;
assert(s.objects[0].pose.position[0] === 2, "undo failed");
s = applyWorkspaceOp(s, {{type: "reset_pose"}}).state;
assert(isIdentityPose(s.objects[1].pose), "reset_pose failed");

// Stow-then-serialize round-trip payload.
s = applyWorkspaceOp(s, {{type: "stow"}}).state;
const serialized = serializeWorkspace(s);
const isValid = d => d && d.type === "mesh3d" && Array.isArray(d.x) && d.x.length >= 3;
assert(validateWorkspaceData(serialized, isValid), "serialized workspace invalid");
assert(!validateWorkspaceData({{...serialized, schema: "bad/1"}}, isValid), "bad schema accepted");

// Command parser (including full-width digits/spaces and Japanese phrases).
const cmds = [
  ["戻ってきて", "recall_all"],
  ["退避", "stow"],
  ["位置 ２ −１ 0.5", "move"],
  ["移動 1 -2", "move"],
  ["回転 45", "rotate"],
  ["倍率 1.5", "scale"],
  ["並べて 3", "align"],
  ["元に戻す", "undo"],
  ["原点", "reset_pose"],
  ["複製", "add_copy"],
];
for (const [text, expected] of cmds) {{
  const res = parseWorkspaceCommand(text);
  assert(res.ok && res.op.type === expected, `cmd failed: ${{text}} -> ${{JSON.stringify(res)}}`);
}}
assert(parseWorkspaceCommand("位置 ２ −１ 0.5").op.position.join(",") === "2,-1,0.5", "full-width pos failed");
assert(parseWorkspaceCommand("移動 1 -2").op.relative === true, "relative move flag missing");
assert(!parseWorkspaceCommand("これは無効").ok && !parseWorkspaceCommand("   ").ok, "bad commands accepted");

console.log(JSON.stringify({{transformed, serialized}}));
"""
    out = json.loads(subprocess.check_output(["node", "-e", js], text=True))
    expected_mesh = aoi["transform_mesh3d"](
        sample,
        scale=1.5,
        translate=(2.0, -1.0, 0.5),
        rotate_xyz_deg=(15.0, -20.0, 45.0),
        up_axis="z",
        target_up_axis="z",
        ground_to_floor=False,
    )
    for axis in ("x", "y", "z"):
        for a, b in zip(out["transformed"][axis], expected_mesh[axis]):
            assert a == pytest.approx(b, abs=1e-12)
    toon_api = PAGES._rich()._toon()
    roundtrip = toon_api.parse_toon(toon_api.dump_toon(out["serialized"]))
    assert roundtrip == out["serialized"]



def vendored_from(destination):
    """📦 The repository vendor.lock.json pins a vendored file to: a tool's owners are recorded there and in its card, not in its prose."""
    entry, = [row for row in json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))["files"]
              if row["destination"] == destination]
    return entry["repository"]


def made_from(tool):
    """🧰 The repositories a tool's card names (docs/site.md ``tools``, ``from``)."""
    return {name for card in _front().portal_tools() if card["id"] == tool for name in card["from"]}


def test_pyramid_sort_wave_panel_is_pswb_module_with_recorded_owners():
    """🔺 Standard sort replay: PSWB's pyramid_sort_wave_html() in the one screen, replaying the 18 sort traces
    FFSS's vendored pyramid_sort_wave_ffss.run_experiment() records at build time (#684), one h1 (the manuscript's title),
    the lock recording whose sorts they are and the same visualization for all methods."""
    panel = shell_panel("pyramid-sort-wave")
    title, _, _ = PAGES._rich().app_words(SITE_READ("docs/site.md#pyramid-sort-wave"), "pyramid-sort-wave")
    assert re.findall(r"<h1\b[^>]*>(.*?)</h1>", re.sub(r"<(script|style)\b.*?</\1>", "", panel, flags=re.S)) == [title]
    assert 'id="pyramid-sort-wave-demo"' in panel and 'data-psw-canvas' in panel
    assert 'data-pyramid-config="{&quot;bars&quot;:48}"' in panel
    traces = json.loads(re.search(r"<script type=\"application/json\" data-psw-traces>(.*?)</script>", panel, re.S)[1])
    assert len(traces) == 18 and [t["status"] for t in traces].count("capped") == 1   # 🌊 Bogo Sort alone stops at its cap
    assert f"font-family:{UI_FONT}}}" in panel and "system-ui" not in panel   # 🔤 PSWB's own default, Meiryo first
    _, words, _ = PAGES._rich().app_words(SITE_READ("docs/site.md#pyramid-sort-wave"), "pyramid-sort-wave")
    from pswlib.theme import design_label_attrs
    for name in ("play", "next"):                       # 🔤 Japanese, emoji first (#808)
        assert f'{design_label_attrs(words[name])}>{words[name]}</button>' in panel, name
    for english in ("Play / Restart", ">Next<", "Wave Sweep</button>", "Speed ", " operations", "Shape: Pyramid", "Capped cleanly",
                    '"Complete"', "running white wave", "Completion wave", 'aria-label="Algorithm"', 'aria-label="Controls"'):
        assert english not in panel, english
    live = json.loads(re.search(r'<script type="application/json" data-psw-words>(.*?)</script>', panel, re.S)[1])
    assert live == {name: words[name] for name in ("ops", "status", "done", "capped")}   # 🔤 what the replay writes
    # 🎛️ the controls come right under the algorithm's name, before the tall pyramid, so 1280×937 shows them (#810)
    assert re.findall(r'data-ui-design-region="(\w+)"', panel) == ["head", "controls", "stage"]
    assert vendored_from("vendor/pyramid_sort_wave_ffss.py") == "myon-bioinformatics/FluidFullSpeedSimulation"
    assert {"PySaiyanWeBoo", "FluidFullSpeedSimulation", "DRAgoWing"} <= made_from("pyramid-sort-wave")
    assert "data-psw-wave" not in panel and "width=\"420\" height=\"240\"" in panel
    initial = sorted(traces[0]["checkpoints"][0][1])
    for trace in traces:
        assert trace["checkpoints"][0][1] == traces[0]["checkpoints"][0][1]
        assert all(sorted(order) == initial for _, order in trace["checkpoints"])
        assert trace["checkpoints"][-1][0] == trace["operations"]
        assert (trace["checkpoints"][-1][1] == initial) == (trace["status"] == "sorted")
    assert not (SITE / "tools/pyramid-sort-wave/index.html").is_file()


def test_graph_replay_uses_onto_events_and_existing_cards():
    panel = shell_panel("pyramid-sort-wave")
    fragment = panel.split('<details id="pyramid-graph-replay"', 1)[1].split("</details>", 1)[0]
    raw = re.search(r'<script type="application/json" data-onto-trace="graph">(.*?)</script>', fragment, re.S)[1]
    trace = json.loads(raw)
    assert len(trace["events"]) == 10
    assert [e["node"] for e in trace["events"] if e["kind"] == "settle"] == ["S", "B", "A", "G"]
    assert [e["node"] for e in trace["events"] if e["kind"] == "stale"] == ["A"]
    assert trace["result"]["distance"] == {"S": 0, "A": 2, "B": 1, "G": 4, "Z": None}
    assert trace["result"]["predecessor"] == {"S": None, "A": "B", "B": "S", "G": "B", "Z": None}
    assert len(trace["edges"]) == 5
    assert trace["edges"][0] == {"source": "S", "target": "A", "weight": 4}
    cards = re.findall(r'<section class="markdown-card"[^>]*>(.*?)</section>', fragment, re.S)
    assert len(cards) == 11 and all('class="dragowing-figure"' in card for card in cards)
    assert all("Z: —" in card for card in cards)
    assert "S: 0" in cards[0] and "A: —" in cards[0]
    assert "A: 4" in cards[2] and "A: 2" in cards[5]
    assert "改善なし" in cards[8] and "G: 4" in cards[8]
    assert "古いキュー項目" in cards[9] and "A: 2" in cards[9]
    assert "終点 G の最短距離：4.0" in fragment
    assert "S: 0" in cards[-1] and "G: 4" in cards[-1] and "先行ノード" in cards[-1]


def test_a_graph_replay_names_what_it_cannot_draw():
    """🕸️ Two arrows of one name kept only the later weight, and a graph without arrows failed far from its row."""
    from scripts import sort_wave_lab
    manuscript = "# 🔺\n\n```toon\napp: pyramid-sort-wave\ngraph_replay:\n  start: S\n  goal: G\n  nodes[2]: S,G\n  edges[%s\n```\n"
    rows = "%s]{source,relation,target,weight}:\n    S,道,G,2\n    S,%s,G,5"
    with pytest.raises(ValueError, match="S から G への「道」が2回"):
        sort_wave_lab._replay_graph(manuscript % (rows % (2, "道")))
    assert sorted(sort_wave_lab._replay_graph(manuscript % (rows % (2, "高速")))[3].values()) == [2, 5]
    with pytest.raises(ValueError, match="矢印を1本以上"):
        sort_wave_lab._replay_graph(manuscript % "0]:")


@pytest.mark.parametrize("app, module, maker, name", [
    ("tetris-board", "sort_wave_lab", "tetris_panel", "speed"), ("etch-sketch", "sort_wave_lab", "etch_panel", "horizontal"),
    ("rotation-studio", "rotation_lab", "rotation_panel", "play")])
def test_a_demo_takes_the_english_of_its_words(monkeypatch, app, module, maker, name):
    """🌐 ``en:`` in 🧱 ✏️ 🌀's manuscript stopped the build; it is now what the page's language switch shows."""
    import importlib
    import pysaiyanweboo
    rich, make = PAGES._rich(), getattr(importlib.import_module("scripts." + module), maker)
    read, said = rich.app_words, {}

    def with_english(text, tool):
        title, words, abbr = read(text, tool)
        said.update(ja=words[name], en="Say it <here>")
        return title, {**words, name + "_en": said["en"]}, abbr
    before = make(pysaiyanweboo)
    monkeypatch.setattr(rich, "app_words", with_english)
    page = make(pysaiyanweboo)
    if isinstance(page, dict):
        panel_key = f"tools/#{app}"
        assert {k:v for k,v in page.items() if k!=panel_key} == {k:v for k,v in before.items() if k!=panel_key}
        before, page = before[panel_key], page[panel_key]
    found = [json.loads(html.unescape(text)) for text in re.findall(r' data-(?:texts|labels)="([^"]*)"', page)]
    assert found and all(row == said for row in found)
    assert re.sub(r' data-(?:texts|labels)="[^"]*"|<span data-texts="[^"]*">([^<]*)</span>', r"\1", page) == before


def test_math_replay_and_ising_share_the_verified_aoi_original():
    from scripts.math_replay import read_record
    original, sha, href = read_record()
    assert original["schema"] == "aoi-math-replay/1"
    assert re.fullmatch(r"https://github\.com/myon-bioinformatics/Aoi/blob/[0-9a-f]{40}/research/math_replay\.md", href)
    math_panel = shell_panel("pyramid-sort-wave")
    physical_panel = shell_panel("simulation")
    def section(page, tag, identifier):
        return page.split(f'<{tag} id="{identifier}"',1)[1].split(f"</{tag}>",1)[0]
    math = math_panel.split('<details id="pyramid-math-replay"', 1)[1].split("</details></div>", 1)[0]     # 🏷️ its seven topics are folds in it
    phys = section(physical_panel, "article", "simulation-ising-replay")       # 🧲 one of the topics, not a fold under each of them
    assert f'data-math-source-sha="{sha}"' in math and f'data-math-source-sha="{sha}"' in phys
    assert 'data-library-case="ising-chain" hidden><h2>🧲 1次元イジング鎖</h2>' in phys and "前もって計算した値" in phys
    assert href in math and href in phys
    assert 'href="#simulation-ising-replay"' in math and 'href="#pyramid-math-replay"' in phys
    expected_cards = (sum(len(c["rows"]) for c in original["cumulative"])
                      + len(original["matrix"]["rows"]) + 1
                      + len(original["limit"]["rows"]) + len(original["ising"]["finite_partition"]["rows"])
                      + len(original["ising"]["finite_partition"]["bond_product_example"]["rows"])
                      + len(original["ising"]["metropolis"]["rows"]))
    assert math.count('class="markdown-card"') == expected_cards == 77
    assert phys.count('class="markdown-card"') == len(original["ising"]["metropolis"]["rows"]) == 32
    assert math.count('data-rank-native=""') == math.count('data-rank-compact=""') == 4
    assert math.count('data-rank-topic=""') == 1 and math.count('viewBox="0 0 280 360"') == 4
    assert math.count("<svg") - math.count('<svg data-rank-compact=""') == 8 and phys.count("<svg") == 4
    assert "許容値を超過" in math and "元の行列" in math and "極限の証明ではありません" in math
    limit = original["limit"]
    assert limit["natural_log_reference"] == 1 and len(limit["rows"]) == 10
    assert "自然対数の収束" in math and "e への収束" in math and "ln n" in math
    assert "n/(n+1) ≤ n ln(1+1/n) ≤ 1" in math
    assert "1,048,576" in math and f'{limit["rows"][-1]["scaled_natural_log"]:.12g}' in math
    assert "#pyramid-math-replay .dw-plot{min-width:0;max-width:100%}" in math
    assert math.count('class="dragowing-figure compact-math-series"') == 2
    assert math.count('viewBox="0 0 300 260"') == 2
    assert "#pyramid-math-replay .dw-plot>svg{width:100%!important;min-width:0!important;max-width:100%!important;height:auto!important}" in math
    assert "#pyramid-math-replay .compact-math-series .dw-plot{width:min(100%,560px)}" in math
    assert f'{original["ising"]["finite_partition"]["partition"]:.12g}' in math
    assert "300" in phys and "K" in phys
    assert "10^-21 J" in re.sub(r"<[^>]+>", "", phys)
    assert '10^-21 <tspan font-weight="bold">J)' in phys
    assert "平衡値や物理時間ではありません" in phys
    for token in ("受理", "棄却", "ΔE", "J"):
        assert token in math
    assert 'id="pyramid-sort-wave-demo"' in math_panel and 'id="simulation-case"' in physical_panel


def test_rank_matrix_native_preview_keeps_exact_original_and_authored_sizes():
    from scripts.math_replay import _rank_matrix_html, read_record
    from scripts.cli_support import rich_markdown as rich
    from pswlib import render_market
    data, _, _ = read_record()
    recorded = data["matrix"]
    values = recorded["source"]
    axes = dict(x=[str(i+1) for i in range(len(values[0]))],
                y=[str(i+1) for i in range(len(values))])
    scale = [min(v for row in values for v in row), max(v for row in values for v in row)]
    draw = rich._dragowing()
    render = render_market.fence_renderers(dragowing=draw, blocks=False, figure_spacing="narrow",
                                           figure_display="fit")["dragowing-figure"]
    for title, rows in [("元の行列", values)] + [
            (f"ランク {row['requested_rank']}", row["approximation"]) for row in recorded["rows"]]:
        args = dict(title=title, **axes, z=rows, color_range=scale)
        body = rich._toon().dump_toon({"matrix": args})
        original = render(json.dumps(dict(kind="matrix", args=args), ensure_ascii=False))
        shown = _rank_matrix_html(body)
        # Only one additional compact SVG, and the shared control and exact
        # original SVG remain in the markup for native detail and printing.
        restored = re.sub(r'<svg data-rank-compact="" .*?</svg>', "", shown, flags=re.S)
        assert restored.replace(' data-rank-native=""', "") == original
        assert shown.count('data-rank-compact=""') == shown.count('class="ui-figure-size"') == 1
        plain = draw.figure_fence_spec(json.dumps(dict(kind="matrix", args=args), ensure_ascii=False), spacing="narrow")
        compact = draw.figure_fence_spec(json.dumps(dict(kind="matrix", args={**args,
            "width": 280, "height": 360, "font_size": 14}), ensure_ascii=False), spacing="narrow")
        assert plain["data"] == compact["data"]
        for display in (dict(width=500, height=420, font_size=16), dict(spacing="wide")):
            authored = {**args, **display}
            assert _rank_matrix_html(rich._toon().dump_toon({"matrix": authored})) == render(
                json.dumps(dict(kind="matrix", args=authored), ensure_ascii=False))
    long_title = {**args, "title": "長い日本語のタイトル"*4}
    assert _rank_matrix_html(rich._toon().dump_toon({"matrix": long_title})) == render(
        json.dumps(dict(kind="matrix", args=long_title), ensure_ascii=False))


def test_tetris_board_panel_replays_the_vendored_ffss_trace():
    """🧱 The Tetris-style board: PSWB's tetris_board_html() in the one screen, replaying the frames
    FFSS recorded in vendor/tetris-board-trace.json, one h1, and the lock and the card naming both owners."""
    panel = shell_panel("tetris-board")
    title, _, _ = PAGES._rich().app_words(SITE_READ("docs/site.md#tetris-board"), "tetris-board")
    assert re.findall(r"<h1\b[^>]*>(.*?)</h1>", re.sub(r"<(script|style)\b.*?</\1>", "", panel, flags=re.S)) == [title]
    assert 'id="tetris-board-demo"' in panel and "data-tb-canvas" in panel and "data-tb-play" in panel
    assert "data-tb-title" not in panel                     # 🔢 the view's h1 alone names it, no second title in the board (#807)
    _, words, _ = PAGES._rich().app_words(SITE_READ("docs/site.md#tetris-board"), "tetris-board")
    from pswlib.theme import design_label_attrs
    for name in ("play", "restart"):
        assert f'{design_label_attrs(words[name])}>{words[name]}</button>' in panel, name
    assert "Play / Pause" not in panel and ">Restart<" not in panel and "Speed " not in panel
    assert "max-height:max(256px,100dvh - 464px)" in panel  # 🧱 the board and its controls above the 🚪 footer (#810)
    trace = json.loads(re.search(r'<script type="application/json" data-tb-trace>(.*?)</script>', panel, re.S)[1])
    saved = json.loads((ROOT / "vendor/tetris-board-trace.json").read_text(encoding="utf-8"))
    from pswlib.tetris_board import tetris_board_html
    canonical = tetris_board_html(title=title, element_id="tetris-board-demo", trace=saved, design=True,
                                  show_title=False, words={name: words[name] for name in
                                         ("play", "restart", "speed", "controls")})
    assert canonical in panel  # all hosted labels and the heading come from the provider, unmodified
    assert trace["width"] == saved["width"] and len(trace["frames"]) == len(saved["frames"])
    assert saved["schema"] == "tetris-board/v1" and saved["lines_cleared"] >= 1 and saved["conservation_ok"]
    assert vendored_from("vendor/tetris-board-trace.json") == "myon-bioinformatics/FluidFullSpeedSimulation"
    assert {"PySaiyanWeBoo", "FluidFullSpeedSimulation"} <= made_from("tetris-board")
    assert not (SITE / "tools/tetris-board/index.html").is_file()


def test_etch_sketch_panel_is_pswb_module_with_two_dials_and_recorded_owners():
    """✏️ The Virtual Etch A Sketch (#685): PSWB's etch_sketch_html() in the one screen at tools/#etch-sketch, one h1 (the
    manuscript's title), its canvas, ↔️ ↕️ dials, 🫨 shake and 📳 sensor buttons in the manuscript's words, Meiryo first, and the
    card naming FFSS (the model), SSIS, DRAgoWing and PSWB."""
    panel = shell_panel("etch-sketch")
    title, words, _ = PAGES._rich().app_words(SITE_READ("docs/site.md#etch-sketch"), "etch-sketch")
    assert re.findall(r"<h1\b[^>]*>(.*?)</h1>", re.sub(r"<(script|style)\b.*?</\1>", "", panel, flags=re.S)) == [title]
    assert panel.count('id="etch-sketch-demo"') == 1 and 'class="es-canvas" width="480" height="320"' in panel
    from pswlib.etch_sketch_ui import etch_sketch_html
    canonical = etch_sketch_html(title=title, element_id="etch-sketch-demo", width=480, height=320,
                                 design=True, show_title=False, words={name: words[name] for name in
                                       ("shake", "sensor", "dial_x", "dial_y", "horizontal", "vertical", "sensor_hint")})
    assert canonical in panel  # provider supplies title visibility, tooltip and CSS, no HTML replacement
    for axis, name, label in (("x", "dial_x", "horizontal"), ("y", "dial_y", "vertical")):
        assert f'data-axis="{axis}" role="slider" aria-label="{words[label]}">{words[name]}</div>' in panel, axis
    assert "Horizontal dial" not in panel and "Vertical dial" not in panel   # 🌐 no English dial name is left to be spoken
    from pswlib.theme import design_label_attrs
    for button, name, extra in (("es-shake", "shake", ""), ("es-motion", "sensor", f' title="{words["sensor_hint"]}"')):
        assert panel.count(f'<button type="button" class="es-btn {button}"{extra}{design_label_attrs(words[name])}>{words[name]}</button>') == 1, button
    assert f"<strong>{title}</strong>" not in panel        # 🔢 the view's h1 alone names it (#807)
    assert "0rad))}}" not in panel and "#etch-sketch-demo .es-btn{padding:.45rem .8rem;" in panel   # 🎨 PSWB's .es-btn look applies (#810)
    assert "DeviceMotionEvent.requestPermission" in panel and f"font-family:{UI_FONT};" in panel   # 🔤 PSWB's own default, Meiryo first
    assert "system-ui" not in panel
    assert {"PySaiyanWeBoo", "FluidFullSpeedSimulation", "SciSeqInfSuites", "DRAgoWing"} <= made_from("etch-sketch")
    assert "https://youtube.com/shorts/cXhgeMa2aBg" in panel       # 🎬 the video it was inspired by stays credited
    assert not (SITE / "tools/etch-sketch/index.html").is_file()


def test_etch_native_canvas_size_changes_the_existing_provider_not_its_controls(monkeypatch):
    import pysaiyanweboo as ui
    from scripts import sort_wave_lab as lab
    rich = PAGES._rich()
    manuscript = rich.read("docs/site.md#etch-sketch")
    config = rich.app_data(manuscript, "etch-sketch")
    assert lab.etch_canvas_options(config) == {"width": 480, "height": 320}
    original = lab.etch_panel(ui)
    read = rich.read
    def altered(source, *args, **kwargs):
        text = read(source, *args, **kwargs)
        if source == "docs/site.md#etch-sketch":
            return text.replace("  width: 480\n  height: 320", "  width: 400\n  height: 256")
        return text
    monkeypatch.setattr(rich, "read", altered)
    assert lab.etch_canvas_options(rich.app_data(altered("docs/site.md#etch-sketch"), "etch-sketch")) == {"width": 400, "height": 256}
    changed = lab.etch_panel(ui)
    title, words, _ = rich.app_words(manuscript, "etch-sketch")
    from pswlib.etch_sketch_ui import etch_sketch_html
    canonical = lambda width, height: lab._in_english(etch_sketch_html(title=title, element_id="etch-sketch-demo",
        width=width, height=height, design=True, show_title=False, words=lab._own_words(words)), words)
    before, after = canonical(480, 320), canonical(400, 256)
    assert before in original and after in changed
    assert changed == original.replace(before, after, 1)
    for bad in (None, {}, {"width": True, "height": 320}, {"width": 480.0, "height": 320},
                {"width": 479, "height": 320}, {"width": 0, "height": 320},
                {"width": 1032, "height": 320}, {"width": 480, "height": 320, "shake": 0}):
        with pytest.raises(ValueError, match="etch canvas dimensions"):
            lab.etch_canvas_options({"canvas": bad})


def test_guide_demo_stored_labels_are_non_empty_and_unique():
    """#852: stored GIF demo captions in docs/guide-demos.jsonl are non-empty and unique."""
    labels = []
    for line in (ROOT / "docs/guide-demos.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        for item in row.get("stored") or ():
            label = str(item.get("label", "")).strip()
            assert label, (row["repository"], item.get("source"))
            labels.append(label)
    assert len(labels) == len(set(labels)), labels


def test_pixel_toy_regions_follow_the_authored_layout(monkeypatch):
    from scripts.cli_support import rich_markdown as rich
    from scripts.pixel_toy import pixel_toy_panel

    source = rich.read("docs/site.md#pixel-toy")
    read = rich.read
    assert rich.app_layout(source, "pixel-toy", "shelf", "random", "fixed") == {
        "shelf": ["random", "fixed"],
        "random": ["heading", "new", "status", "target", "quiz", "noscript"],
        "fixed": ["target", "quiz"],
    }

    def render(text):
        monkeypatch.setattr(rich, "read", lambda path, *a, **kw: text if path == "docs/site.md#pixel-toy" else read(path, *a, **kw))
        return pixel_toy_panel(None)

    default = render(source)
    edited = source.replace("shelf[2]: random,fixed", "shelf[2]: fixed,random").replace(
        "random[6]: heading,new,status,target,quiz,noscript", "random[6]: heading,status,new,target,quiz,noscript").replace(
        "fixed[2]: target,quiz", "fixed[2]: quiz,target")
    changed = render(edited)
    assert default.index('id="pixel-toy-random"') < default.index('id="pixel-toy-shape"')
    assert changed.index('id="pixel-toy-shape"') < changed.index('id="pixel-toy-random"')
    random = changed.split('id="pixel-toy-random"', 1)[1].split("</section>", 1)[0]
    assert random.index('data-random-status') < random.index('data-random-new')
    first = changed.split('id="pixel-toy-shape"', 1)[1].split('id="pixel-toy-palette"', 1)[0]
    assert first.index('data-ui-quiz') < first.index('class="pixel-toy-target"')
    for text in (source.replace("shelf[2]: random,fixed", "shelf[2]: fixed,fixed"),
                 source.replace("random[6]: heading,new,status,target,quiz,noscript", "random[6]: heading,evil,status,target,quiz,noscript"),
                 source.replace("fixed[2]: target,quiz", "fixed[1]: target")):
        with pytest.raises(ValueError, match="each region once"):
            render(text)
    with pytest.raises(ValueError, match="layout must name"):
        render(source.replace("fixed[2]: target,quiz", "extra[2]: target,quiz"))


def test_virtual_toys_match_real_provider_pixels_and_keep_the_existing_views():
    """A new toy uses canonical SVG and quiz; the group changes only the shelf."""
    import copy
    from scripts.pixel_toy import puzzle_records
    rich = PAGES._rich()
    pixel_grid_svg = rich._dragowing().static_svg().pixel_grid_svg
    data = rich.app_data(SITE_READ("docs/site.md#pixel-toy"), "pixel-toy")
    records = puzzle_records(data)
    assert [(r["id"], r["answer"]) for r in records] == [
        ("shape", 1), ("palette", 2), ("pattern", 0), ("picture", 2)]
    panel = shell_panel("pixel-toy")
    assert '<template data-random-template>' in panel
    fixed = re.sub(r"<template data-random-template>.*?</template>", "", panel, flags=re.S)
    assert fixed.count('data-quiz-kind="choice"') == len(records)
    assert panel.count('data-pixel-toy-choice=') == 3 * len(records)
    for record in records:
        assert f'id="pixel-toy-{record["id"]}"' in panel
        assert f'data-quiz-answer="{record["answer"]}"' in panel
        assert pixel_grid_svg(record["target"], 6) in panel
        for i, grid in enumerate(record["choices"]):
            assert pixel_grid_svg(grid, 6).replace("<svg ", f'<svg aria-hidden="true" data-pixel-toy-choice="{chr(65 + i)}" ', 1) in panel
    # ↔️ The made-up puzzle, then the fixed ones in the manuscript's order, are one sideways row under its named heading: nothing is stacked beside it.
    row = re.search(r'<ul class="ui-shelf-row" tabindex="0" aria-labelledby="pixel-toy-fixed">(.*?)</ul>', panel, re.S)[1]
    assert re.findall(r'<li><section class="ui-card" id="pixel-toy-([a-z]+)">', row) == ["random", *(r["id"] for r in records)]
    assert panel.count('class="ui-card" id="pixel-toy-') == len(records) + 1
    # The exact rendered choices, not handwritten answer numbers, must yield one answer.
    bad = copy.deepcopy(data)
    bad["choices"][0].update(mask="triangle", palette="C09")
    with pytest.raises(ValueError, match="exactly one"):
        puzzle_records(bad)
    bad = copy.deepcopy(data)
    bad["choices"].pop()
    with pytest.raises(ValueError, match="three choices"):
        puzzle_records(bad)
    bad = copy.deepcopy(data)
    bad["puzzles"][0]["criterion"] = "unknown"
    with pytest.raises(ValueError, match="unknown matching criterion"):
        puzzle_records(bad)
    shell = PAGES.whole_screen(SITE)
    group = re.search(r'<nav[^>]*data-ui-view-group="etch-sketch".*?</nav>', shell, re.S)
    assert group and [*re.findall(r'data-ui-nav="([\w-]+)"', group[0])] == ["etch-sketch", "tetris-board", "pixel-toy"]
    for name in ("etch-sketch", "tetris-board", "pixel-toy"):
        assert f'id="{name}" data-ui-view' in shell and shell_panel(name)
        assert not (SITE / f"tools/{name}/index.html").exists()


def test_stick_scene_projects_the_locked_aoi_record():
    import hashlib
    from scripts.stick_studio import stick_scene
    fragment, css = stick_scene("🖼️ 姿勢と五感の模式図")
    raw = (ROOT / "vendor/stick-scene-replay.md").read_bytes()
    assert f'data-stick-source-sha="{hashlib.sha256(raw).hexdigest()}"' in fragment
    assert "🖼️ 姿勢と五感の模式図</h2>" in fragment and "棒人間工房" not in fragment and fragment.count("data-frame=") == 5
    assert "視覚：眼" in fragment and "触覚：皮膚（手の例）" in fragment
    assert ".ui-preview-screen" in css and 'id="stick-fit"' in fragment
    assert fragment.count('id="stick-fit"') == 1 and 'ui-figure-size' not in fragment
    assert fragment.count('class="dragowing-figure"') == 5 and 'data-figure-display="fit"' not in fragment
    # Existing scene-level size control remains the sole owner.
    panel, toy = shell_panel("stick-studio"), shell_panel("pixel-toy")          # 🧍 the workshop holds its scenes; 🧩 holds only its puzzles
    assert panel.count('id="stick-scene"') == 1 and panel.count('class="ui-preview"') == 1
    assert 'id="pixel-toy-random"' in toy and "stick-scene" not in toy and 'class="ui-preview"' not in toy


def test_stick_plan_lights_are_draws_generic_illumination():
    """💡 The select only names DRAW's figure_illumination arguments: the state, words and numbers stay as they were."""
    from scripts import stick_studio as studio
    from scripts.cli_support import rich_markdown as rich
    manuscript = SITE_READ("docs/site.md#stick-studio")
    data = rich.app_data(manuscript, "stick-studio")
    words = rich.app_words(manuscript, "stick-studio")[1]
    presets, notes = studio.light_settings(data, words)
    assert presets == {"off": None, "hue": {}, "palette": {"colors": ["#ffffff", "#4d7cff", "#ff9d2e", "#39e58c"]}, "cycle": {"cycle_s": 12}}
    plain = studio.initial_result()
    panel = shell_panel("stick-studio")
    assert [re.search(rf'<option value="{name}"( selected)?>', panel.split('id="stick-studio-light"', 1)[1]) is not None
            for name in presets] == [True] * 4
    sys.path.insert(0, str(ROOT / "vendor"))
    import stick_layout
    draw = rich._dragowing()
    for light, marks in (("hue", ('<filter id="glow-3-',)), ("palette", ('<filter id="glow-3-', "#ff9d2e")),
                         ("cycle", ("hue-rotate(360deg)", "prefers-reduced-motion:reduce"))):
        lit = studio._drawn(stick_layout.project_experience(plain["state"]), draw, light, presets)
        assert lit["state"] == plain["state"] and lit["view"] == plain["view"] and lit["sound"] == plain["sound"]
        assert lit["svg"].count("<svg ") == 2 and 'fill="#0b1030"' in lit["svg"] and all(mark in lit["svg"] for mark in marks)
        assert {key: value for key, value in studio.shown(lit, words).items() if key != "scene"} == {
            key: value for key, value in studio.shown(plain, words).items() if key != "scene"}
    assert studio._drawn(stick_layout.project_experience(plain["state"]), draw, "off", presets)["svg"] == plain["svg"]
    # The select stands above both tabs, and the built posture scenes go through DRAW's illumination for any SVG.
    assert panel.index('id="stick-studio-light"') < panel.index('id="stick-scene"')
    scenes = re.findall(r"<svg\b.*?</svg>", studio.stick_scene("t")[0], re.S)
    lit = studio.lit(scenes, "hue", draw, presets)
    assert len(lit) == len(scenes) == 5 and studio.lit(scenes, "off", presets=presets) == scenes
    assert all('fill="#0b1030"' in svg and f'<filter id="scene-{at}-glow-3-' in svg and "currentColor" not in svg
               for at, svg in enumerate(lit))
    with pytest.raises(ValueError, match="light is one of"):
        studio._drawn(stick_layout.project_experience(plain["state"]), draw, "neon", presets)
    with pytest.raises(ValueError, match="light is one of"):
        studio.lit([], "neon", presets=presets)


def test_stick_native_light_period_changes_both_surfaces_and_example(monkeypatch):
    import copy
    import pysaiyanweboo as ui
    from scripts import stick_studio as studio
    from scripts.cli_support import rich_markdown as rich
    manuscript = SITE_READ("docs/site.md#stick-studio")
    words = rich.app_words(manuscript, "stick-studio")[1]
    data = rich.app_data(manuscript, "stick-studio")
    presets, notes = studio.light_settings(data, words)
    plain = studio.initial_result()
    sys.path.insert(0, str(ROOT / "vendor"))
    import stick_layout
    draw = rich._dragowing()
    poses = re.findall(r"<svg\b.*?</svg>", studio.stick_scene("t")[0], re.S)
    assert len(poses) == 5
    for period in (12, 13):
        # A real manuscript change drives picker, map, all posture scenes and gathered examples.
        modified = manuscript.replace("cycle_s: 12", f"cycle_s: {period}", 1)
        current, descriptions = studio.light_settings(rich.app_data(modified, "stick-studio"), words)
        expected = f"{period}秒で色相が1周。動きを減らす設定では止まる"
        assert descriptions["cycle"] == expected
        lit_map = studio._drawn(stick_layout.project_experience(plain["state"]), draw, "cycle", current)
        lit_poses = studio.lit(poses, "cycle", draw, current)
        svg = re.findall(r"<svg\b.*?</svg>", lit_map["svg"], re.S) + lit_poses
        assert len(svg) == 7 and all(f" {period}s linear infinite" in item and "prefers-reduced-motion:reduce" in item
                                     and "animation:none!important" in item for item in svg)
        assert all(lit_map[name] == plain[name] for name in ("state", "attention", "view", "sound"))
        assert studio.shown(lit_map, words) | {"scene": plain["svg"]} == studio.shown(plain, words)
        assert studio._drawn(stick_layout.project_experience(plain["state"]), draw, "off", current)["svg"] == plain["svg"]
        assert studio.lit(poses, "off", presets=current) == poses
        original_read = rich.read
        with monkeypatch.context() as patch:
            patch.setattr(rich, "read", lambda path, *a, **kw: modified if path == "docs/site.md#stick-studio" else original_read(path, *a, **kw))
            gathered = rich.gathered_markdown("```toon\ngather:\n  examples: stick-lights\n```\n", [])
            examples = rich._toon().parse_toon(gathered.split("\n", 1)[1].rsplit("```", 1)[0])["examples"]
            rows = examples["groups"][0]["rows"]
            assert [row["write"] for row in rows] == list(current)
            assert rows[-1]["note"] == expected and rows[-1]["shows"] == words["light_cycle"]
            panel = studio.stick_panel(ui)["tools/#stick-studio"]
            config = json.loads(re.search(r'id="stick-studio-config">(.*?)</script>', panel, re.S)[1])
            assert config["light_presets"] == current and config["light_notes"]["cycle"] == expected
            assert 'aria-describedby="stick-studio-light-note"' in panel
            assert '<option value="off" selected>' in panel
    assert notes["palette"] == "白・青・橙・緑を、色が出た順に使う"
    for change in ({"cycle_s": 0}, {"cycle_s": 601}, {"cycle_s": True}, {"cycle_s": None}):
        invalid = copy.deepcopy(data)
        invalid["light_presets"][-1].update(change)
        with pytest.raises(ValueError, match="light_presets"):
            studio.light_settings(invalid, words)
    for colors in ([], [{"hex": "invalid", "label": "色"}]):
        invalid = copy.deepcopy(data)
        invalid["light_presets"][2]["colors"] = colors
        with pytest.raises(ValueError, match="light_presets"):
            studio.light_settings(invalid, words)
    invalid = copy.deepcopy(data)
    invalid["light_presets"][-1] = invalid["light_presets"][0]
    with pytest.raises(ValueError, match="light_presets"):
        studio.light_settings(invalid, words)


def test_stick_movement_controls_are_authored_native_action_records():
    from scripts import stick_studio as studio
    from scripts.cli_support import rich_markdown as rich
    manuscript = SITE_READ("docs/site.md#stick-studio")
    data = rich.app_data(manuscript, "stick-studio")
    words = rich.app_words(manuscript, "stick-studio")[1]
    rows = data["movement_controls"]
    expected = [
        ("left", {"kind": "move", "dx_m": -.5, "dy_m": 0, "turn_deg": 0}),
        ("right", {"kind": "move", "dx_m": .5, "dy_m": 0, "turn_deg": 0}),
        ("forward", {"kind": "move", "dx_m": 0, "dy_m": .5, "turn_deg": 0}),
        ("back", {"kind": "move", "dx_m": 0, "dy_m": -.5, "turn_deg": 0}),
        ("turn_left", {"kind": "move", "dx_m": 0, "dy_m": 0, "turn_deg": 45}),
        ("turn_right", {"kind": "move", "dx_m": 0, "dy_m": 0, "turn_deg": -45}),
        ("focus", {"kind": "focus"}), ("reset", "reset"),
    ]
    def actions(panel):
        found = re.findall(r'id="stick-studio-([a-z_]+)" data-stick-control data-stick-action="([^"]+)"', panel)
        return [(key, raw if (raw := html.unescape(encoded)) == "reset" else json.loads(raw)) for key, encoded in found]
    assert actions(shell_panel("stick-studio")) == expected
    assert actions(studio.movement_buttons(data, words, True)) == expected
    assert 'id="stick-studio-focus" data-stick-control data-stick-action="{&quot;kind&quot;:&quot;focus&quot;}" disabled' in studio.movement_buttons(data, words, False)
    # Actual native source order and numeric values, not a second hardcoded button catalogue.
    changed = [dict(rows[1], dx_m=.75), rows[0], *rows[2:]]
    assert actions(studio.movement_buttons({"movement_controls": changed}, words, True)) == [
        ("right", {"kind": "move", "dx_m": .75, "dy_m": 0, "turn_deg": 0}), expected[0], *expected[2:]]
    for invalid in ([rows[0], rows[0], *rows[2:]], [dict(rows[0], dx_m=True), *rows[1:]],
                    [dict(rows[0], dx_m=float("nan")), *rows[1:]], [*rows[:-1], dict(rows[-1], dx_m=1)],
                    [dict(rows[0], kind="focus"), *rows[1:]]):
        with pytest.raises(ValueError, match="movement_controls"):
            studio.movement_buttons({"movement_controls": invalid}, words, True)

def test_stick_experience_is_a_separate_hash_with_canonical_sources(tmp_path):
    from scripts.stick_studio import initial_result, python_sources
    initial = initial_result()
    assert initial["state"]["selected"] == "audience"
    assert len(initial["state"]["steps"]) == 6
    assert initial["sound"]["status"] == "estimated"
    assert initial["sound"]["level_db"] == pytest.approx(56.8825, abs=0.0001)
    assert "<svg" in initial["svg"]
    sources = python_sources()
    for path in ("stick_layout.py", "ssislib/sound_intensity_reference.py", "ssislib/vacuum_validation.py"):
        assert sources[path] == (ROOT / "vendor" / path).read_text(encoding="utf-8")
    panel = shell_panel("stick-studio")
    assert 'id="stick-studio-panel"' in panel and 'id="stick-studio-scene"' in panel
    assert 'id="stick-studio-focus"' in panel and 'id="stick-studio-role"' in panel
    # 🌗 The scene stands in the page (no <img>, no paper of its own) and takes the page's ink, light or dark.
    scene = panel.split('id="stick-studio-scene">', 1)[1]
    variants = re.findall(r'<div data-stick-drawing="(fit|detail)"[^>]*>(<svg .*?</svg>)</div>', scene, re.S)
    assert [kind for kind, _ in variants] == ["fit", "detail"]
    assert all(svg.startswith('<svg role="img" aria-label="観客 / 開始前の合図を出す"') and 'fill="currentColor"' in svg and 'light-dark(' in svg
               for _, svg in variants)
    assert 'background:white' not in panel and 'data:image/svg+xml;base64,' not in panel
    assert not (SITE / "tools/stick-studio/index.html").exists()
    # Materialize the exact room manifests like MAKIMONO, then call the actual
    # provider via the same invoke_json boundary as the browser.
    from scripts.cli_support import rich_markdown as rich
    from scripts.stick_studio import ROOM, shown
    words = rich.app_words(SITE_READ("docs/site.md#stick-studio"), "stick-studio")[1]      # 🧍 ↩️ in the room says what the page was built with
    for bundle in rich.room_bundles(sources, ROOM).values():
        for name, value in bundle.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value if isinstance(value, str) else (tmp_path / value["same"]).read_text(encoding="utf-8"), encoding="utf-8")
    code = """import json,re,sys,makimono_pyodide
first,words,shown=json.load(sys.stdin)
state=first
for action in (dict(kind='move',dx_m=-1,dy_m=.5,turn_deg=90),dict(kind='step',index=1),dict(kind='focus')):
    got=json.loads(makimono_pyodide.invoke_json('stick_studio','act',json.dumps(dict(args=[state,action,words]))))
    state=got['state']
    drawn=got['shown']['scene']
    variants=re.findall(r'<div data-stick-drawing="(fit|detail)"[^>]*>(<svg .*?</svg>)</div>',drawn,re.S)
    assert [kind for kind,_ in variants]==["fit","detail"]
    assert all(svg.startswith('<svg role="img" aria-label="観客 / ') and 'currentColor' in svg and 'light-dark(' in svg for _,svg in variants)
    print(json.dumps([re.search('data-visible="(.*?)"',got['shown']['rows'])[1],got['sound']]))
assert json.loads(makimono_pyodide.invoke_json('stick_studio','act',json.dumps(dict(args=[first,None,words]))))['shown']==shown
"""
    result = subprocess.run([sys.executable, "-S", "-c", code], cwd=tmp_path,
                            input=json.dumps([initial["state"], words, shown(initial, words)]), text=True, capture_output=True, check=True)
    assert [json.loads(line) for line in result.stdout.splitlines()] == [
        ["false", "estimated"], ["false", "no_source"], ["true", "no_source"]]


def test_stick_experience_initial_html_supports_each_valid_sound_status(monkeypatch):
    import copy
    import pysaiyanweboo as ui
    from scripts import stick_studio as studio
    initial = studio.initial_result()
    base = initial["state"]
    project = studio.initial_result
    for status in ("no_source", "self", "too_near"):
        state = copy.deepcopy(base)
        if status == "no_source":
            state["step"] = 1
        elif status == "self":
            state["selected"] = "staff"
        else:
            listener = next(a for a in state["actors"] if a["id"] == state["selected"])
            speaker = next(a for a in state["actors"] if a["id"] == state["steps"][0]["speaker"])
            listener.update(x_m=speaker["x_m"], y_m=speaker["y_m"])
        got = project(state)
        assert got["sound"]["status"] == status
        assert got["sound"]["level_db"] is None
        monkeypatch.setattr(studio, "initial_result", lambda: got)
        page = studio.stick_panel(ui)["tools/#stick-studio"]
        assert f'data-step="{state["step"]}"' in page
        assert f'id="stick-studio-sound" data-status="{status}"' in page
        assert "未算出" in page if status != "no_source" else "音源なし" in page
        if status == "too_near":
            assert 'data-visible="null"' in page
            assert re.search(r'id="stick-studio-focus"[^>]*disabled', page)


def test_virtual_toys_random_shapes_are_connected_unique_and_bounded():
    """Exercise the actual browser generator with controlled draws and the real PSWB codec."""
    from pswlib import sources as psw_sources
    from pswlib.pixel_grid import pixel_grid_validate, PIXEL_GRID_PALETTES
    import pysaiyanweboo as ui
    from scripts.pixel_toy import RANDOM_SCRIPT
    runner = r"""
import fs from "node:fs";
const data=JSON.parse(fs.readFileSync(0,"utf8"));
const pixel=await import("data:text/javascript,"+encodeURIComponent(data.pixel));
const {makeRandomShapePuzzle}=await import("data:text/javascript,"+encodeURIComponent(data.source));
function lcg(seed){let x=seed;return ()=>((x=(Math.imul(x,1664525)+1013904223)>>>0)/2**32)}
const out=[];
for(const factory of [()=>()=>0,()=>()=>0.999999,...Array.from({length:32},(_,i)=>()=>lcg(i+1))]){
 const first=makeRandomShapePuzzle({pixel,palettes:data.palettes,random:factory()});
 const next=makeRandomShapePuzzle({pixel,palettes:data.palettes,random:factory(),previous:first.key});
 out.push([first,next]);
}
for(const bad of [-1,1,NaN]){
 let refused=false;
 try{makeRandomShapePuzzle({pixel,palettes:data.palettes,random:()=>bad})}
 catch{refused=true}
 if(!refused)throw Error("bad random draw accepted");
}
console.log(JSON.stringify(out));
"""
    result = subprocess.run(["node", "--input-type=module", "-e", runner], text=True, capture_output=True,
                            input=json.dumps(dict(pixel=psw_sources.js_source("pixel-grid.js"), source=RANDOM_SCRIPT,
                                                  palettes=[PIXEL_GRID_PALETTES[k][1] for k in ("C01", "C02", "C09", "C10")])),
                            check=True, timeout=30)

    def shape(grid):
        actual = pixel_grid_validate(grid)
        points = {(x, y) for y, row in enumerate(actual["pixels"]) for x, value in enumerate(row) if value}
        assert 8 <= len(points) <= 14
        visited, pending = set(), [next(iter(points))]
        while pending:
            cell = pending.pop()
            if cell in visited:
                continue
            visited.add(cell)
            x, y = cell
            pending += [(a, b) for a, b in ((x-1, y), (x+1, y), (x, y-1), (x, y+1)) if (a, b) in points - visited]
        assert visited == points
        lo_x, lo_y = min(x for x, _ in points), min(y for _, y in points)
        return frozenset((x-lo_x, y-lo_y) for x, y in points)

    pairs = json.loads(result.stdout)
    assert len(pairs) == 34
    seen_targets = set()
    for first, new in pairs:
        for record in (first, new):
            target = shape(record["target"])
            options = [shape(choice) for choice in record["choices"]]
            assert len(options) == len(set(options)) == 3
            assert [i for i, option in enumerate(options) if option == target] == [record["answer"]]
            assert all(len(option) == len(target) for option in options)
            side = record["target"]["width"]
            assert 4 <= side <= 10 and all(grid["width"] == grid["height"] == side for grid in (record["target"], *record["choices"]))
            seen_targets.add(target)
        assert shape(first["target"]) != shape(new["target"])  # even exactly repeated random draws
    assert len(seen_targets) > 20

def test_simplex_cells_names_the_provider_and_adds_only_the_screens_own_parts():
    from pswlib import chrome as psw_chrome
    source = next(tool for tool in PAGES._front_module().portal_tools() if tool["id"] == "simplex-cells")["source"]
    # 🧮 the build tells the provider's page(): the manuscript's words, its palette, 数式の例 to open on, no theme picker of its own (#808)
    assert json.loads(PAGES.simplex_cells_app(source)) == {
        "title": "🧮 表作成工房", "cells": "🧮 セル（数値・= で始まる式を直接書ける）", "data": "🌈 データ入力と配色", "preview": "🌡️ ヒートマップ・統計",
        "palette": "cividis", "first": "formulas", "alone": False}
    assert ("myon-bioinformatics/DRAgoWing", ("scripts/build_heatmap_page.py", "{app}")) in PAGES.tool_builds()
    fragment = ('<html><head></head><body><main class="ui-page"><header><select id="table-library"><option value="empty">🧮 空の表（2×3）</option>'
                '<option value="formulas">🧮 数式の例</option></select></header>\n'
                '<div class="ui-grid" data-simplex-workspace data-ui-design-workspace><table id="data-table"></table></div>'
                '</main><script type="module">const literal="上の入力欄";</script></body></html>')
    actual = PAGES.simplex_cells_document(fragment, source)
    # 🔰 the app fence's library: 数式の例 opens (the provider here has no 九九: its note waits unused)
    assert '<option value="formulas" selected title="数式がその場で計算され、ヒートマップに出る">' in actual
    assert '<option value="empty" title="空の2×3から自分の表を作る">' in actual
    assert '<main id="simplex-design-panel" class="ui-page" data-ui-design-scope="simplex-cells"' in actual
    assert actual.index('id="simplex-cells-design-choice"') < actual.index('data-simplex-workspace data-ui-design-workspace>')
    assert '<script type="module">const literal="上の入力欄";</script>' in actual
    assert actual.count('id="simplex-cells-design-choice"') == 1
    assert 'bindDesignPresets(root,spec,{chromeKey:key,view:spec.scope})' in actual
    assert psw_chrome.chrome_rows_of(actual)["settings"][0]["key"] == "simplex-cells-design"
    with_own = fragment.replace('</main>', psw_chrome.chrome_rows_script({"save":[{"key":"csv","label":"既存CSV"}]}) + '</main>')
    declared = PAGES.simplex_cells_document(with_own, source)
    assert declared.count('id="ui-chrome-rows"') == 1
    assert psw_chrome.chrome_rows_of(declared)["save"] == [{"key":"csv","label":"既存CSV"}]
    assert psw_chrome.chrome_rows_of(declared)["settings"][0]["key"] == "simplex-cells-design"
    for changed in ("<main></main>", fragment.replace("data-simplex-workspace", "")):
        with pytest.raises(ValueError, match="layout changed"):
            PAGES.simplex_cells_document(changed, source)
    if "simplex-cells" in MADE:
        panel = shell_panel("simplex-cells")
        # 🧮 | 🌡️ the table and the figure share one row; the settings fold (closed) under them, then the downloads
        assert panel.index('id="data-table"') < panel.index('id="view"') < panel.index('id="heatmap-form"') < panel.index('id="downloads"')
        assert '<details id="heatmap-settings"><summary><h2 id="input-heading">🌈 データ入力と配色</h2></summary>' in panel
        assert '<option value="cividis" selected>' in panel and 'id="palette" data-table-field="colours"' in panel
        assert panel.count('id="table-tabs"') == panel.count('id="table-page-view"') == 1
        assert panel.count('tablesDraft.dataset.uiDraft = "tables"') == 1 and 'data-ui-draft="source"' not in panel
        assert 'id="table-pages-storage" hidden><input type="hidden" id="table-pages-draft"' in panel
        assert 'role="status" aria-live="polite"' in panel and 'id="table-pages-warning"' in panel
        assert 'テーマ <select' not in panel and '&quot;=A1*3&quot;' in panel   # 🎨 ⚙️ has the one colour picker; opened on 数式の例
        assert '{"B1": 6.0, "C2": 17.0}' in panel                                      # 🐍 worked out at build time: no wait on opening
        assert 'main:has(#export-axes:checked) #legend{display:none!important}' in panel   # 🏷️ one legend, not two
        assert 'const scope = "dragowing-heatmap/2"' in panel and 'ui.bindDrafts(storeRoot, { scope })' in panel
        assert 'data-chrome-io="📊 Excel"' in panel
        body = panel[:panel.index('id="simplex-cells-manual"')] if 'id="simplex-cells-manual"' in panel else panel
        assert 'Tab で右へ、Enter で下へ移動' not in body and '例: <code>' not in body   # ❓ the manual says it, the table keeps its controls
        assert 'Tab で右、Enter で下' in panel
        assert all(f'id="{name}"' not in panel for name in ('export-heading', 'raster', 'b64panel', 'copy-scene', 'copy-svg'))
        assert 'Image Studio 連携' not in panel and 'href="#slide-studio"' not in panel
    assert not (SITE / "tools/simplex-cells/index.html").exists()


def test_portal_exposes_expected_pages():
    parser = LinkParser()
    parser.feed((SITE / "index.html").read_text(encoding="utf-8"))
    assert "tools" in parser.ids
    assert EXPECTED_PAGES <= set(parser.links)
    assert {"./tools/#listen-compose", "./tools/#slide-studio", "./tools/#chat", "./tools/#simulation"} <= set(parser.links)
    assert "./tools/#flow" not in parser.links
    shell = PAGES.whole_screen(SITE)
    assert re.search(r'<section\b[^>]*\bid="chat"[^>]*\bdata-ui-view\b', shell) or re.search(r'<section\b[^>]*\bdata-ui-view\b[^>]*\bid="chat"', shell)
    for gone in ("repo-map", "operations"):                             # 🗑 retired cards leave no panel or link
        assert f"./tools/#{gone}" not in parser.links and f'id="{gone}"' not in shell
    assert not re.search(r'<section\b[^>]*\bid="flow"(?:\s|>)', shell)   # 🧰 #panels of the one screen, from the site
    assert "./tools/#browser-tools" not in parser.links                          # 🎵 the music studio took that page's place


def test_readme_lists_every_card_as_the_cards_say():
    """🧰 README's table of the tools is the cards' (``tools_readme``, written by --refresh-content between its marks): a new card is a new
    row, with what it does, who makes it and its links."""
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    start, end = (readme.index(mark) for mark in PAGES.README_TOOLS)
    assert readme[start + len(PAGES.README_TOOLS[0]):end].strip() == PAGES.tools_readme(), 'run: python scripts/project_pages.py --refresh-content'
    assert PAGES.tools_readme().count('\n| ') == len(PAGES._front_module().PORTAL) + 1



def test_every_tool_page_is_its_manuscript_and_the_handbook_lists_each_one():
    """📗 Each 🧰 tool is written as a docs/*.md manuscript (its ``tools`` row): a working app sits where its one ``app: <id>``
    fence is, the prose above and below it on the page; a fence on the wrong page, or none, stops the build. 📗 書き方の手引き
    gathers which manuscript makes each page and every notation of the guide beside its result."""
    front, rich = _front(), _front()._rich_markdown()
    written = front.manuscript(ROOT)
    apps = {tool for tool, wired in front.WIRING.items() if 'make' in wired or 'build' in wired}
    pages = [row['id'] for row in written['tools'] if row['from']]
    for tool in pages:                                               # 🧲 the app named once, on its own page only
        assert rich.app_named(SITE_READ(f'docs/site.md#{tool}')) == ([tool] if tool in apps else []), tool
    # 📍 an app's fence may carry its words below ``app:``: the map's are its manuscript's, and the page shows none of the fence
    words = rich.app_data(SITE_READ('docs/site.md#maps'), 'maps')
    assert set(words['words']) >= {'title', 'pins', 'share_text'}
    judgment = PAGES.load_module('search_tool', 'scripts/search_tool.py')   # ⚖️ its script says only what its manuscript words
    assert set(re.findall(r'cfg\.words\.(\w+)', judgment.SEARCH_JS)) | {'keep', 'strike', 'drop'} <= set(judgment.WORDS)
    assert rich.app_words('# t\n\n```toon\napp: x\nwords:\n  a: b\n```\n', 'x')[1] == {'noscript': 'この工房には JavaScript が必要です。', 'a': 'b'}
    # 🗂️ words may be grouped, and the page asks for the same flat names: a group joins with _, _: is the group's own word, a
    # _topic: heading adds nothing; en: follows; a name said twice, an empty group and a _ with no group are refused
    fence = lambda body: '# t\n\n```toon\napp: x\n' + body + '```\n'
    flat = fence('words:\n  song_key: キー\n  song_pad: パッド\n  song_pad_family: 種類\n  open: 開く\nen:\n  song_pad_family: Kind\n')
    grouped = fence('words:\n  _basics:\n    song:\n      key: キー\n  _pads:\n    song_pad:\n      _: パッド\n      family: 種類\n'
                    '  open: 開く\nen:\n  _pads:\n    song_pad:\n      family: Kind\n')
    assert rich.app_words(grouped, 'x') == rich.app_words(flat, 'x')
    assert rich.app_words(flat, 'x')[1] == {'noscript': 'この工房には JavaScript が必要です。', 'song_key': 'キー', 'song_pad': 'パッド',
                                           'song_pad_family': '種類', 'open': '開く', 'song_pad_family_en': 'Kind'}
    assert rich._toon().parse_toon(rich._toon().dump_toon(rich.app_data(grouped, 'x'))) == rich.app_data(grouped, 'x')   # 📜 TOON keeps the groups
    for refused in ('words:\n  a: b\n  _t:\n    a: c\n', 'words:\n  a_b: c\n  a:\n    b: d\n', 'words:\n  _: b\n', 'words:\n  _t: b\n',
                    'words:\n  a:\n    _:\n      b: c\n', 'words:\n  a: b\n  g:\n', 'words:\n  a: ""\n', 'words:\n  a[2]: b,c\n',
                    'words:\n  a: b\nen:\n  _t:\n    c: d\n'):
        with pytest.raises(ValueError, match='🧰 app: x'):
            rich.app_words(fence(refused), 'x')
    music = rich.app_data(SITE_READ('docs/site.md#listen-compose'), 'listen-compose')['words']   # 🎵 by what the reader touches
    assert list(music)[:3] == ['_basics', '_play', '_files'] and all(name.startswith('_') for name in music)
    assert set(music['_cochlea']) == {'song_cochlea', 'song_mic', 'song_no_mic', 'song_peak', 'song_silent', 'song_cannot_analyse'}   # 👂 one group to lift out
    maps = (SITE / 'tools/index.html').read_text(encoding='utf-8')
    place = re.search(r'<select class="ui-input" id="map-place"[^>]*>.*?</select>', maps)
    assert place and '<option value="tokyo-station" selected>' in place.group(0)   # 📍 #832: static markup names the start place
    assert place.group(0).count(' selected') == 1
    from pswlib import coordinates
    maps_tool = PAGES.load_module('map_tool_selected', 'scripts/map_tool.py')
    twin = [{'id': 'first-twin', 'label': '先', 'lat': 35.681236, 'lon': 139.767125},
            {'id': 'second-twin', 'label': '後', 'lat': 35.681236, 'lon': 139.767125}]
    marked = coordinates.coordinates_html(maps_tool.map_spec(twin))
    assert '<option value="first-twin" selected>' in marked and marked.count(' selected') == 1
    unmatched = coordinates.coordinates_html({**maps_tool.map_spec(), 'point': {'lat': 0, 'lon': 0, 'label': 'なし'}})
    assert ' selected' not in re.search(r'<select class="ui-input" id="map-place"[^>]*>.*?</select>', unmatched).group(0)
    canonical = re.search(r'<select class="ui-input" id="map-place"[^>]*>.*?</select>', coordinates.coordinates_html(maps_tool.map_spec()))
    assert canonical and place.group(0) == canonical.group(0)  # exact canonical selector; no Portfolio repair
    assert rich.app_data('# t\n\n```toon\napp: x\n```\n', 'x') == {} and rich.app_named('```toon\napp: x\nk: 1\n```\n') == ['x']
    for bad in ('```toon\napp: x\n```\n' * 2, '````md\n```toon\napp: x\n```\n````\n'):
        with pytest.raises(ValueError, match='app: x'):
            rich.app_data(bad, 'x')
    handbook = rich.preset_documents()['docs/site.md#handbook']
    assert not rich.GATHER.search(rich._outside_examples(handbook))   # 📗 the guide's table is gathered at build (a gather shown as written stays)
    for tool in pages:
        assert f'`docs/site.md#{tool}`' in handbook, tool



def test_map_opening_defaults_are_authored_native_coordinates(monkeypatch):
    from scripts.cli_support import rich_markdown as rich
    from scripts import map_tool, world
    from pswlib import coordinates
    text = SITE_READ("docs/site.md#maps")
    data = rich.app_data(text, "maps")
    defaults = map_tool.map_defaults(data)
    assert defaults == {"point": "tokyo-station", "radius_m": 100,
                        "route_start": "tokyo-station", "route_end": "tokyo-shimbashi", "route_radius_m": 350}
    cities = world.example_data("cities")
    point, route = map_tool.map_spec(), map_tool.route_spec(cities)
    assert point["point"]["label"] == "東京駅" and point["radius"] == 100
    assert route["point"] == point["point"] and route["end"]["label"] == "新橋駅" and route["radius"] == 350
    # Real native settings change the existing provider config, not its privacy or calculation.
    changed = dict(defaults, point="nagoya-station", route_start="nagoya-station", route_radius_m=1000, radius_m=25)
    manuscript = text.replace("point: tokyo-station", "point: nagoya-station", 1).replace(
        "route_start: tokyo-station", "route_start: nagoya-station", 1).replace(
        "route_radius_m: 350", "route_radius_m: 1000", 1).replace("radius_m: 100", "radius_m: 25", 1)
    assert map_tool.map_defaults(rich.app_data(manuscript, "maps")) == changed
    monkeypatch.setattr(map_tool, "DEFAULTS", changed)
    other = map_tool.map_spec()
    assert other["point"]["label"] == "名古屋駅" and other["radius"] == 25
    assert other["pins"] == point["pins"] and other["share"] == point["share"]
    routed = map_tool.route_spec(cities)
    assert routed["point"] == other["point"] and routed["radius"] == 1000
    assert routed["end"] == route["end"] and routed["landmarks"] == route["landmarks"]
    assert coordinates.coordinates_html(other) and coordinates.coordinate_route_html(routed)
    custom = [{"id": "first", "label": "先", "lat": 1, "lon": 2},
              {"id": "second", "label": "後", "lat": 3, "lon": 4}]
    assert map_tool.map_spec(custom)["point"]["label"] == "先"
    for invalid in (dict(defaults, radius_m=True), dict(defaults, route_radius_m=0),
                    dict(defaults, radius_m=float("nan")), dict(defaults, point="")):
        with pytest.raises(ValueError, match="maps defaults"):
            map_tool.map_defaults({"defaults": invalid})
    monkeypatch.setattr(map_tool, "DEFAULTS", dict(defaults, route_end="absent"))
    with pytest.raises(ValueError, match="maps defaults"):
        map_tool.route_spec(cities)

def test_one_card_places_a_tool_everywhere(monkeypatch):
    """🧰 One card is all a tool needs: the function it names (``make``) makes its #panel and the files it brings, and the screen's
    view, 🚪, 🏠, the board and README's row follow from the card; what it records (``record``) runs with every card's at deploy
    time (``--record``), each best effort; a maker that takes ``output`` is made from that recording when the site is built."""
    import pysaiyanweboo as ui
    page = lambda text: f'<!doctype html><html><head><title>T</title></head><body><main><p>{text}</p></main></body></html>'
    monkeypatch.setitem(vars(PAGES), 'trial_panel', lambda ui: {'tools/#trial': page('🧪'), 'tools/trial/data.json': '{}'})
    monkeypatch.setitem(vars(PAGES), 'trial_record', lambda output: ['🧪 recorded'])
    monkeypatch.setitem(vars(PAGES), 'trial_late', lambda ui, output: page(f'📼 {output}'))
    monkeypatch.setitem(vars(PAGES), 'broken_record', lambda output: 1 / 0)
    monkeypatch.setattr(PAGES, 'record_guide_demos', lambda output: ['🎞 demos'])
    monkeypatch.setattr(PAGES, 'record_tools', lambda output: ['🧰 built'])
    cards = [{'title': '🧪 試し', 'id': 'trial', 'text': '一枚で置かれる。', 'links': [('開く →', './tools/#trial')], 'make': 'trial_panel', 'record': 'trial_record'},
             {'title': '📼 記録から', 'id': 'late', 'text': '記録から作る。', 'links': [('開く →', './tools/#late')], 'make': 'trial_late', 'record': 'broken_record'}]
    monkeypatch.setattr(PAGES._front_module(), 'PORTAL', cards)
    assert PAGES.card_parts(ui) == {'tools/#trial': page('🧪').encode(), 'tools/trial/data.json': b'{}'}       # 🔒 hash-locked
    assert PAGES.card_parts(ui, Path('out'), recorded=True) == {'tools/#late': page('📼 out').encode()}      # 📼 made at build
    assert PAGES.record(Path('out')) == ['🎞 demos', '🧪 recorded', '⏸ broken_record: ZeroDivisionError', '🧰 built']
    assert [place['href'] for place in PAGES.tools_places()] == ['../tools/#trial', '../tools/#late']       # 🚪
    assert '| 🧪 試し | 一枚で置かれる。 | このサイト | — | [開く](https://myon-bioinformatics.github.io/tools/#trial) |' in PAGES.tools_readme()
    cards[0]['from'] = ['CanonicalCore', 'DomainTool']
    assert '| 🧪 試し | 一枚で置かれる。 | このサイト | CanonicalCore · DomainTool | [開く](https://myon-bioinformatics.github.io/tools/#trial) |' in PAGES.tools_readme()
    site = PAGES._site()
    about = 'A "quoted" <note> & text'
    monkeypatch.setattr(PAGES, '_site', lambda: {**site, 'about': about})
    shell = PAGES.render_shell(ui, {'tools/#trial': (page('🧪').encode(), None)}).decode()
    assert PageParser.of(shell).metas['description'] == about                        # authored punctuation stays in the attribute
    assert '<section id="trial" data-ui-view data-title="🧪 試し"' in shell and 'href="#trial"' in shell        # 🏠 and its view
    monkeypatch.setitem(vars(PAGES), 'trial_panel', lambda ui: {'tools/#other': page('🧪')})
    with pytest.raises(ValueError, match='one #panel, named as the card'):
        PAGES.card_parts(ui)


def test_the_service_catalog_names_where_the_cards_place_their_tools():
    """🧰 A card is where its tool is (tools/#<id>, a #panel of the screen); services.json, which other repositories read, names the
    same places."""
    services = json.loads((ROOT / 'services.json').read_text(encoding='utf-8'))['services']['projects']
    assert 'browserTools' not in services['Ironmate']                           # 🎵 no card of its own any more
    registry = json.loads((ROOT / 'services.json').read_text(encoding='utf-8'))['services']
    tools = registry['portfolio']['tools']
    assert set(tools) == {'kind', 'url', 'label', 'description'}
    assert {key: tools[key] for key in ('kind', 'url')} == {'kind': 'pages', 'url': 'https://myon-bioinformatics.github.io/tools/'}   # 🧰 #871
    assert set(services['Ironmate']) == {'slides'}
    for project, endpoint, card in (('Ironmate', 'slides', 'slide-studio'),):
        assert services[project][endpoint]['url'] == f'https://myon-bioinformatics.github.io/tools/#{card}', (project, endpoint)
        assert any(c['id'] == card and c['links'][0][1] == f'./tools/#{card}' for c in PAGES._front_module().PORTAL), card
    doors = [place['href'] for place in PAGES.tools_places('../../')]
    assert doors.count('../../tools/#slide-studio') == 1


def test_every_active_repository_with_pages_is_one_tap_away():
    """🌐 api/repos.json (has_pages) owns the Pages roots: each project card links its repository's own Pages (🧰 Tools has no
    list of them, and no portfolio copy of a repository's page)."""
    catalog = json.loads((ROOT / "api/repos.json").read_text())
    pages = {repo["name"]: repo["pages"] for repo in catalog["repos"] if repo.get("pages") and not repo.get("archived")}
    assert len(pages) >= 20 and all(url.startswith("https://myon-bioinformatics.github.io/") and url.endswith("/") for url in pages.values())
    page = (SITE / "index.html").read_text(encoding="utf-8")
    assert all(page.count(f'<a class="ui-console" href="{url}">') == 1 for url in pages.values())   # one 🎮 console opens each Pages
    assert 'id="guides"' not in page and "tools/projects/" not in page and not (SITE / "tools/projects").exists()
    archived = [repo["name"] for repo in catalog["repos"] if repo.get("archived")]
    assert not any(f"github.io/{name}/" in page for name in archived)                          # archived repositories leave the portal


def test_public_guide_demos_reuse_original_bytes_and_tabs(tmp_path):
    import hashlib
    import pysaiyanweboo as ui
    source = tmp_path / "source"
    (source / "docs").mkdir(parents=True)
    (source / "api").mkdir()
    name, revision = "Example", "a" * 40
    pages = "https://myon-bioinformatics.github.io/Example/"
    (source / "api/repos.json").write_text(json.dumps({"repos": [{"name": name, "pages": pages}]}))
    (source / PAGES.GUIDE_DEMO_SOURCES).write_text(json.dumps(
        {"repository": name, "revision": revision, "published_prefix": "demos/",
         "source_prefix": "docs/evidence/", "count": 2}) + "\n")
    gif = b"GIF89a" + b"\x01\x00\x01\x00\x00\x00\x00"
    spec = {"blocks": [{"type": "tabs", "id": "guide", "tabs": [
        {"label": "🎞 GIF デモ", "blocks": [{"type": "card", "blocks": [
            {"type": "image", "src": "./demos/first.gif", "alt": "First <demo>"},
            {"type": "image", "src": "./demos/second.gif", "alt": "Second"}]}]},
        {"label": "🔬 検証ガイド", "blocks": [{"type": "image", "src": "./demos/ignored.gif"}]}]}]}
    fetched = []
    def fetch(url, limit, mime):
        fetched.append(url)
        assert url.startswith(f"https://raw.githubusercontent.com/myon-bioinformatics/{name}/{revision}/")
        return CHAT.toon.dump_toon(spec).encode() if mime == "text/plain" else gif
    output = tmp_path / "site"
    assert PAGES.record_guide_demos(output, source, fetch=fetch) == ["🎞 Example: 2 original GIFs @ aaaaaaa"]
    rows = PAGES.recorded_guide_demos(output)
    assert len(rows) == 2 and len(fetched) == 3
    assert all(row["sha256"] == hashlib.sha256(gif).hexdigest() for row in rows)
    assert fetched[1].endswith("/docs/evidence/first.gif")
    assert (output / rows[0]["file"]).read_bytes() == gif
    project = {"name": name, "pages": pages, "url": f"https://github.com/myon-bioinformatics/{name}", "topics": ["a", "b", "c"]}
    assert _front().project_consoles([project], rows) == [                                   # 🎮 its first original GIF is its console's screen
        {"title": name, "href": pages, "src": f"./{rows[0]['file']}"}]
    assert "src" not in _front().project_consoles([project], [])[0]
    # A bad or escaped source is not published, even if one earlier asset was valid.
    spec["blocks"][0]["tabs"][0]["blocks"][0]["blocks"][1]["src"] = "./demos/../bad.gif"
    assert PAGES.record_guide_demos(output, source, fetch=fetch)[0].startswith("⏸")
    assert PAGES.recorded_guide_demos(output) == []
    spec["blocks"][0]["tabs"][0]["blocks"][0]["blocks"][1]["src"] = "./demos/second.gif"
    PAGES.record_guide_demos(output, source, fetch=fetch)
    (output / rows[0]["file"]).write_bytes(gif[:-1] + b"\x01")
    with pytest.raises(ValueError, match="changed guide demo"):
        PAGES.recorded_guide_demos(output)


def test_transferred_guide_demos_publish_without_network_and_reject_changed_bytes(tmp_path):
    import hashlib
    source, output = tmp_path / "source", tmp_path / "site"
    (source / "docs").mkdir(parents=True)
    (source / "api").mkdir()
    name, revision = "Example", "a" * 40
    (source / "api/repos.json").write_text(json.dumps({"repos": [{"name": name, "pages": "https://example.test/"}]}))
    gif = b"GIF89a" + b"\x01\x00\x01\x00\x00\x00\x00"
    file = source / PAGES.GUIDE_DEMO_DIR / "example/01.gif"
    file.parent.mkdir(parents=True)
    file.write_bytes(gif)
    blob_sha = hashlib.sha1(f'blob {len(gif)}\0'.encode() + gif, usedforsecurity=False).hexdigest()
    entry = {"source": "docs/demo.gif", "label": "Demo", "bytes": len(gif), "blob_sha": blob_sha}
    (source / PAGES.GUIDE_DEMO_SOURCES).write_text(json.dumps(
        {"repository": name, "revision": revision, "count": 1, "stored": [entry]}) + "\n")
    stale = output / PAGES.GUIDE_DEMO_DIR / "example/02.gif"
    stale.parent.mkdir(parents=True)
    stale.write_bytes(gif)
    evidence = output / "docs/evidence/browser.gif"
    evidence.parent.mkdir(parents=True)
    evidence.write_bytes(gif)
    def no_network(*args):
        pytest.fail("transferred original must not be fetched")
    PAGES.record_guide_demos(output, source, fetch=no_network, local_only=True)
    rows = PAGES.recorded_guide_demos(output)
    assert len(rows) == 1 and rows[0]["blob_sha"] == blob_sha
    assert (output / rows[0]["file"]).read_bytes() == gif
    assert not stale.exists() and evidence.read_bytes() == gif
    assert file.read_bytes() == gif
    file.write_bytes(gif[:-1] + b"\x01")
    with pytest.raises(ValueError, match="local guide demo integrity failed"):
        PAGES.record_guide_demos(output, source, fetch=no_network, local_only=True)


def test_public_guide_demo_source_inventory():
    rows = [json.loads(line) for line in (ROOT / PAGES.GUIDE_DEMO_SOURCES).read_text().splitlines()]
    assert len(rows) == 10 and sum(row["count"] for row in rows) == 59
    assert len({row["repository"] for row in rows}) == len(rows)
    assert all(re.fullmatch(r"[0-9a-f]{40}", row["revision"]) for row in rows)
    stored = {f'{row["repository"].lower()}/{i:02d}.gif'
              for row in rows for i, _ in enumerate(row.get("stored", []), 1)}
    assert len(stored) == 8
    assert stored == {p.relative_to(ROOT / PAGES.GUIDE_DEMO_DIR).as_posix()
                      for p in (ROOT / PAGES.GUIDE_DEMO_DIR).rglob("*.gif")}
    published = PAGES.recorded_guide_demos(SITE)
    assert {row["file"].removeprefix(PAGES.GUIDE_DEMO_DIR + "/") for row in published} == stored


def test_every_image_a_staged_page_loads_is_a_staged_file():
    """🖼️ #627: every relative ``<img src>`` of the staged pages names a file the stage holds (lazy images load late, never broken)."""
    from urllib.parse import unquote
    checked, broken = 0, []
    for page in sorted(path for path in SITE.rglob('*.html') if path.parent != SITE / 'tools/views'):   # 🪶 a view's file is a piece of the screen, read there
        if 'vendor' in page.relative_to(SITE).parts:      # 📦 a provider's own pages and samples
            continue
        text = PAGES.whole_screen(SITE) if page == SITE / PAGES.SHELL_PAGE else page.read_text(encoding='utf-8')
        for tag in re.findall(r'<img\b[^>]*>', text):
            src = html.unescape(m[1]) if (m := re.search(r'\ssrc="([^"]*)"', tag)) else ''
            url = urlparse(src)
            if not url.path or url.scheme or url.netloc or '{' in src:
                continue
            checked += 1
            target = SITE / unquote(url.path).lstrip('/') if url.path.startswith('/') else page.parent / unquote(url.path)
            if not target.resolve().is_file():
                broken.append(f'{page.relative_to(SITE)}: {src}')
    assert checked and not broken, broken


def test_front_page_shows_only_the_moving_samples_this_build_recorded(tmp_path):
    """🎥 A card carries its repository's sample only when the deploy recorded it (media/pages/<name>.gif), linked to its Pages."""
    front = _front()
    catalog = json.loads((ROOT / "api/repos.json").read_text())
    with_pages = [repo["name"] for repo in catalog["repos"] if repo.get("pages") and not repo.get("archived")]
    assert "media/pages/" not in (SITE / "index.html").read_text(encoding="utf-8")             # nothing recorded, nothing shown
    page = front.document(ROOT, samples=frozenset({with_pages[0].lower(), "no-such-repository"}))
    assert page.count('<img src="./media/pages/') == 1
    assert (f'<a class="ui-console" href="https://myon-bioinformatics.github.io/{with_pages[0]}/"><span class="ui-console-pad" aria-hidden="true">✚</span>'
            f'<span class="ui-console-screen"><img src="./media/pages/{with_pages[0].lower()}.gif"') in page
    (tmp_path / "media/pages").mkdir(parents=True)
    (tmp_path / "media/pages" / f"{with_pages[1].lower()}.gif").write_bytes(b"GIF89a")
    assert PAGES.recorded_samples(tmp_path) == {with_pages[1].lower()}
    # 🧭 this portfolio's own card too (--record-samples records every Pages of api/repos.json, this one included)
    assert PAGES.pages_urls(ROOT)["myon-bioinformatics.github.io"] == "https://myon-bioinformatics.github.io/"
    own = front.document(ROOT, samples=frozenset({"myon-bioinformatics.github.io"}))
    assert ('<a class="ui-console" href="https://myon-bioinformatics.github.io/"><span class="ui-console-pad" aria-hidden="true">✚</span>'
            '<span class="ui-console-screen"><img src="./media/pages/myon-bioinformatics.github.io.gif"') in own
    (tmp_path / "media/pages/myon-bioinformatics.github.io.gif").write_bytes(b"GIF89a")           # the dots stay in the name
    assert "myon-bioinformatics.github.io" in PAGES.recorded_samples(tmp_path)


def test_a_tools_card_shows_its_moving_sample_and_the_picture_opens_the_tool(tmp_path):
    """🎥 A 🧰 Tools console shows its tool's sample on its screen only when the deploy recorded it (media/pages/tools/<id>.gif), and
    the console opens the tool. Every card has an id, so every card can have one (🧭 the dashboard on another repository's Pages too).
    Internal areas of 🪐 are reachable from the single world console, not separate tools."""
    front = _front()
    ids = [card["id"] for card in front.PORTAL]
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"[a-z][a-z0-9-]*", key) for key in ids)
    assert not any("src" in console for console in front.tool_consoles()) and "media/pages/tools/" not in (SITE / "index.html").read_text(encoding="utf-8")
    hrefs = [console["href"] for console in front.tool_consoles()]
    assert len(hrefs) == len(set(hrefs)) and hrefs == [card["links"][0][1] for card in front.PORTAL]
    cards = front.tool_consoles(frozenset({"tools/motion", "tools/molecule", "tools/maps", "motion", "tools/no-such-tool"}))
    assert sum("src" in console for console in cards) == 3
    assert {"title": "地図・座標生成工房", "href": "./tools/#maps", "emoji": "📍", "src": "./media/pages/tools/maps.gif"} in cards   # 📍 real coordinates
    consoles = front.tool_consoles(frozenset({"tools/worlds"}))                                            # 🪐 one console, including the world sample
    spaces = PAGES.load_module('world_shell', 'scripts/world_shell.py').SPACES                             # every space of the world, as it names them
    assert {'world', 'school', 'tokyo', 'london', 'paris', 'osaka', 'nagoya'} == set(spaces) and next(iter(spaces)) == 'world'
    places = {name: label for name, (_, label) in spaces.items()} | {'overworld-spot-real-gate': '📷 実空間×仮想'}   # 📷 the camera floor, by its first spot
    at = next(i for i, console in enumerate(consoles) if console["href"] == "./tools/#worlds")
    assert consoles[at] == {"title": "仮想・拡張エリア", "href": "./tools/#worlds", "emoji": "🪐", "src": "./media/pages/tools/worlds.gif"}
    assert not {f"./tools/#{name}" for name in places} & {c["href"] for c in consoles}
    area = next(card for card in front.PORTAL if card['id'] == 'worlds')                                    # nothing of it is written by hand:
    assert area['links'] == [('開く →', './tools/#worlds')]
    assert area['text'] == next(row['text'] for row in front.manuscript(ROOT)['tools'] if row['id'] == 'worlds')
    names = PAGES._world().WORLD_TEXT.values()                                                              # 🌐 and their names world.py's
    assert all(area['words'][ja] == list(row) for ja, *row in names if ja in {'パラレル東京', '実空間×仮想'})
    assert all(area['words'][name] == [english] * 10 for name, english in (
        ('Quiz School', 'Quiz School'), ('せやかて大阪', 'Seyakate Osaka'), ('世界の尾張', 'World of Owari')))   # proper names: the world's label_en
    said, written = PAGES.tools_words(), re.compile(r'[\u3040-\u30ff\u4e00-\u9fff]')                       # 🚪 no row or heading is left in Japanese
    assert not {name for door in PAGES.front_doors() for name in (*(h.partition(' ')[2] for h in door.get('path', [])), door['label'])
                if written.search(name) and name not in said and not re.match(r'#\d+ ', name)}    # a merged PR: its title as GitHub has it
    world_said = said.keys() | {row[0] for row in names}                                                    # 🛗 nor an area or a floor of the lift
    lift_names = {re.sub(r'^\W+ ', '', label) for place in front._tree for label in (place['label'], *(floor['label'] for floor in place['floors']))}
    assert not {name for name in lift_names if written.search(name) and name not in world_said}
    doors = {place['id']: place['label'] for place in PAGES.tools_places()}                                # 🚪 only the parent world
    assert doors['worlds'] == '🪐 仮想・拡張エリア' and not set(places) & doors.keys()
    assert all(door['href'] not in {f'./tools/#{name}' for name in places} for door in PAGES.front_doors())
    assert 'camera' not in doors and './tools/#camera' not in hrefs
    assert all(len(card["text"]) <= 70 for card in front.PORTAL)                # 📝 short
    assert all(len(tool["text"]) <= 70 for tool in front.portal_tools())
    assert all(card.get("text_en") for card in front.PORTAL if card["text"])
    assert all(tool.get("text_en") for tool in front.portal_tools() if tool["text"])
    holders = [card for card in front.PORTAL if "with" in card]                 # 🗂 a card may hold tools: one card on the shelf, a #panel each
    assert [(card["id"], [tool["id"] for tool in card["with"]]) for card in holders] == [
        ("documents", ["better-than-word"]),
        ("virtual-toys", ["etch-sketch", "tetris-board", "pixel-toy"])]
    for card in front.PORTAL:                                                   # 🔗 開く → its own #panel first, then each tool it holds, by name
        own = [("開く →", f"./tools/#{card['id']}")] if "make" in card or "build" in card else []
        held = card.get('with', ())
        entry = [(f"{tool['title']} →", f"./tools/#{tool['id']}") for tool in held]      # a held tool, by its own title (🚪 names it so)
        assert card['links'][:len(own or entry)] == (own or entry) and (own or entry), card['id']
    tools = front.portal_tools()                                                # 🧰 every tool once, whoever shows it; no card is a tool twice
    declared = front.manuscript(ROOT)["tools"]
    assert [tool["id"] for tool in tools] == [row["id"] for row in declared if row["from"]]
    assert len({tool["id"] for tool in tools}) == len(tools)
    assert [card["id"] for card in front.PORTAL] == [row["id"] for row in declared if not row["in"]]
    assert "rotation-studio" in {tool["id"] for tool in tools}
    assert {"simplex-cells", "model-studio"} <= {tool["id"] for tool in tools} and "heatmap" not in {tool["id"] for tool in tools}
    assert not {"documents", "virtual-toys"} & {tool["id"] for tool in tools} and not any("with" in tool for card in holders for tool in card["with"])
    assert "文書生成工房" in holders[0]["words"] and "Better than Word" not in holders[0]["words"] and "テスト結果" not in next(card for card in front.PORTAL if card["id"] == "chat")["words"]
    assert holders[0]["from"] == ("markdown", "ascii_artist", "DRAgoWing", "Ironmate", "PySaiyanWeBoo", "myon-bioinformatics",
                                 "SciSeqInfSuites", "FluidFullSpeedSimulation", "ONTO")
    rows = {place["id"]: place for place in PAGES.tools_places()}               # 🚪 the first held route has the parent name
    assert rows["better-than-word"]["label"] == "📝 文書生成工房" and not {"handbook", "html-import", "format-lab", "documents", "test-report"} & rows.keys()
    assert rows["etch-sketch"]["label"] == "🧸 バーチャル玩具"
    assert not {"virtual-toys", "tetris-board", "pixel-toy"} & rows.keys()
    assert [place["href"] for place in rows.values()] == [href.replace("./", "../", 1) for href in hrefs]
    assert not any(door["href"] == "./tools/#handbook" for door in PAGES.front_doors())
    assert "テスト結果" not in rows["chat"]["text"] and "MCP" in rows["chat"]["text"]
    assert hrefs[0] == "./tools/#examples" and "./tools/#better-than-word" in hrefs and not {"./tools/#handbook", "./tools/#html-import", "./tools/#format-lab"} & set(hrefs)
    assert front.tool_consoles(frozenset({"tools/documents"}))[1] == {"title": "文書生成工房", "emoji": "📝", "href": "./tools/#better-than-word", "src": "./media/pages/tools/documents.gif"}   # 🗃️ 例の工房 stands first
    titles = [card["title"] for card in front.PORTAL]                          # 🏷️ one name each: an emoji, then its words
    assert len(set(titles)) == len(titles) and all(re.fullmatch(r"\S+ \S.*", title) and not title[0].isalnum() for title in titles)
    everything = front.tool_consoles(frozenset(f"tools/{key}" for key in ids))
    assert sum("src" in console for console in everything) == len(ids)
    assert {"title": "動画・GIF工房", "href": "./tools/#motion", "emoji": "🎬", "src": "./media/pages/tools/motion.gif"} in cards
    assert {"title": "分子ビューア", "href": "./tools/#molecule", "emoji": "⚛️", "src": "./media/pages/tools/molecule.gif"} in cards
    samples = PAGES.tools_samples()                                              # what --record-samples opens: every page of the card, on the site
    assert list(samples) == [f"tools/{key}" for key in ids] and samples["tools/motion"] == (["https://myon-bioinformatics.github.io/tools/#motion"], "🎬 動画・GIF工房")
    assert all(url.startswith("https://myon-bioinformatics.github.io/") for urls, _ in samples.values() for url in urls)
    assert [url.rpartition("#")[2] for url in samples["tools/worlds"][0]] == ["worlds", *list(places)[1:]]   # 🪐 a frame per place
    assert [len(urls) for urls, _ in samples.values()] == [len(card["links"]) + len(card.get("sample_routes", ())) for card in front.PORTAL]
    assert [url.rpartition("#")[2] for url in samples["tools/documents"][0]] == ["better-than-word"]
    shell = PAGES.whole_screen(SITE)
    home = shell.split('class="ui-view-index">', 1)[1].split('</ul>', 1)[0]
    assert re.findall(r'<a href="#([^"]+)">', home) == list(rows)
    view_files = {path.relative_to(SITE).as_posix(): path.read_bytes() for path in (SITE / 'tools/views').glob('*.html')}
    scores = PAGES.measure_page_centrality((SITE / 'index.html').read_text(encoding='utf-8'), PAGES.published_tools_html(shell, view_files))
    assert scores['better-than-word']['degree'] > min(row['degree'] for row in scores.values())
    assert '<a href="#better-than-word">📝 文書生成工房</a>' in home
    assert 'ページランク' not in home
    page_html = (SITE / 'index.html').read_text(encoding='utf-8')
    for card in front.PORTAL:
        assert f'<a class="ui-console" href="{card["links"][0][1]}">' in page_html
    assert '<small class="ui-console-text">' not in page_html
    panel = shell_panel('honesty')
    table = panel.split('id="honesty-centrality"', 1)[1].split('</table>', 1)[0]
    assert all(label in table for label in ('次数', '近接', '調和', '媒介', 'ページランク', '固有'))
    assert re.findall(r'data-ui-row="([^"]+)"', table) == sorted(scores, key=lambda page: (-scores[page]['degree'], page))
    assert '利用頻度・人気ではありません' in panel
    assert 'id="handbook" data-ui-view' not in shell
    assert 'data-ui-nav="handbook"' not in shell
    assert re.search(r'<option value="handbook" selected title="[^"]+">📗 書き方の手引き</option>', shell)   # 📚 the pull-down at the top of 📝, opened on it
    (tmp_path / "media/pages/tools").mkdir(parents=True)
    (tmp_path / "media/pages/tools/motion.gif").write_bytes(b"GIF89a")
    (tmp_path / "media/pages/aoi.gif").write_bytes(b"GIF89a")
    assert PAGES.recorded_samples(tmp_path) == {"tools/motion", "aoi"}
    page = PAGES.render_front(ROOT, PAGES.recorded_samples(tmp_path))["index.html"].decode("utf-8")
    assert page.count('<img src="./media/pages/tools/') == 1 and '<img src="./media/pages/tools/motion.gif"' in page


def test_tool_route_emoji_are_unique_and_round_trip_without_browser():
    from pswlib import shared as psw_shared
    from pswlib import chrome as psw_chrome
    import pysaiyanweboo as ui

    front = _front()
    places = PAGES.tools_places('./')
    doors = {door['href']: door for door in PAGES.front_doors()}
    pages = [{'emoji': '🏠', 'href': './index.html#tools'}]
    for place in places:
        emoji = place['label'].partition(' ')[0]
        assert psw_shared.emoji_key(doors[place['href']]['emoji']) == psw_shared.emoji_key(emoji), place
        pages.append({'emoji': emoji, 'href': place['href']})

    # A route is named by one normalized emoji, not a generic external-link icon.
    # Repeated decoration or the same destination elsewhere is not a new route.
    settings = psw_chrome.chrome_rows_of(front.rows(ui))['settings']
    marks = [page['emoji'] for page in pages]
    about = front.about()                                   # 🐦 the foot's card: who made the site, and where else they are
    marks.append(about['emoji'])
    labels = [row['label'] for row in about['links']]
    assert len(labels) == len(set(labels)) and all(row['href'].startswith('https://') for row in about['links'])
    marks += [row['label'].partition(' ')[0] for row in settings]
    keys = [psw_shared.emoji_key(mark) for mark in marks]
    assert len(keys) == len(set(keys)), {key: [mark for mark in marks if psw_shared.emoji_key(mark) == key]
                                        for key in keys if keys.count(key) > 1}
    for target in pages[1:]:
        emoji = psw_shared.emoji_key(target['emoji'])
        assert emoji_path(f'🏠 ↔ {emoji}', pages) == [pages[0]['href'], target['href'], pages[0]['href']]
    # Distinct public world areas have distinct normalized marks. The village's
    # panel entry is the 🪐 card; repeated decoration is not another route.
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')
    world = PAGES._world()
    assert shell._space_index(shell.SPACE_GROUPS) == shell.SPACES
    assert list(shell.SPACES) == ['world', 'school', 'nagoya', 'tokyo', 'osaka', 'london', 'paris']
    labels_by_href = {place['href']: place['label'] for place in places}
    for route, (spec, label) in shell.SPACES.items():
        assert f'./tools/#{route}' not in labels_by_href
        assert front._places[route] == label
        if spec == 'cities':
            assert [psw_shared.emoji_key(mark) for mark, tool in world.EXAMPLES[spec]['tools'].items()
                    if tool.get('floor') == route] == [psw_shared.emoji_key(label.partition(' ')[0])]


def test_gif_workshop_page_keeps_images_in_the_browser():
    tool = shell_panel("motion")                                                                     # 🧰 the #motion panel of the one screen
    assert 'id="gif-files"' in tool and 'accept="image/*"' in tool and "function bindMaker" in tool   # PySaiyanWeBoo's gif_maker_document
    import pysaiyanweboo as ui
    page = PAGES.whole_screen(SITE)
    chrome = (SITE / PAGES.CHAT_CHROME_FILE).read_text(encoding='utf-8')    # 🧺 #853: the chrome's module (💬 its chat's first) is the shared file
    assert '<script type="module" src="../assets/site-chat-chrome.js"></script>' in page
    door = (SITE / PAGES.SITE_DOOR_FILE).read_text(encoding='utf-8')        # 🧺 #853: door.js is now shared too
    assert '<script type="module" src="../assets/site-door.js"></script>' in page
    assert "bindChrome();" in chrome and "bindDoor()" in door and "fetch(" not in tool and "XMLHttpRequest" not in tool
    for label in ("📐 サイズ", "⏱ 間隔", "🔁 再生順", "👆 ポインタ", "X 横位置", "Y 縦位置", "💬 吹き出し"):
        assert label in tool
    assert "localStorage" not in tool                                                             # the tool keeps nothing: no image, no setting
    assert sorted(set(re.findall(r"save\(\{(\w+)", chrome))) == ["fav", "lang", "switches"]         # shared chrome keeps only favorites, language, and declared switches


def test_catalog_pages_come_from_has_pages():
    spec = importlib.util.spec_from_file_location("repos_catalog_pages", ROOT / "scripts" / "repos_catalog.py")
    catalog = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(catalog)
    owner = "myon-bioinformatics"
    assert catalog.pages_url(owner, {"name": "Aoi", "has_pages": True}) == "https://myon-bioinformatics.github.io/Aoi/"
    assert catalog.pages_url(owner, {"name": "myon-bioinformatics.github.io", "has_pages": True}) == "https://myon-bioinformatics.github.io/"
    assert catalog.pages_url(owner, {"name": "Aoi", "has_pages": False}) is None


def test_portal_pages_stay_under_owned_pages_host():
    for url in EXPECTED_PAGES:
        parsed = urlparse(url)
        assert parsed.scheme == "https"
        assert parsed.netloc == "myon-bioinformatics.github.io"
        assert parsed.path.startswith("/")


def test_ironmate_metadata_lives_with_the_portfolio():
    metadata = CHAT.toon.parse_toon((ROOT / "project-ironmate.toon").read_text(encoding="utf-8"))
    assert metadata["schema"] == "project-metadata/1"
    assert metadata["repository"] == "https://github.com/myon-bioinformatics/Ironmate"
    parser = LinkParser()
    page = (SITE / "index.html").read_text()
    tools = page[page.index('<section id="tools"'):]
    parser.feed(tools[:tools.index("</section>")])          # the 🧰 Tools cards; the project list links every repository
    assert parser.links and metadata["repository"] not in parser.links
    # The former repository fallback is removed; metadata remains machine-readable.
    assert "./project-ironmate.toon" not in parser.links
    assert (ROOT / "project-ironmate.toon").is_file()
    assert not any("/Ironmate/mcp-stub.html" in url for url in parser.links)


def test_ironmate_pptx_status_is_prototype_not_product_ready():
    metadata = CHAT.toon.parse_toon((ROOT / "project-ironmate.toon").read_text(encoding="utf-8"))
    assert metadata["status"] == "prototype_implemented"
    assert metadata["pptx"]["status"] == "prototype"
    conversion = metadata["pptx"]["markdown_to_pptx"]
    editing = metadata["pptx"]["existing_pptx_editing"]
    assert conversion["cli"] == "ironmate.py"
    assert conversion["args"] == ["pipeline"]
    assert conversion["input_modes"] == ["Markdown file", "inline --text", "stdin -"]
    assert "preinstalled Marp CLI" in conversion["requires"]
    assert "Marp-generated slides may not have editable text" in conversion["limitations"]
    assert editing["cli"] == "ironmate.py"
    assert editing["args"] == ["replace"]
    assert "text replacement within each text run" in editing["supported"]
    assert "explicit solid RGB slide background" in editing["supported"]
    assert "theme/inherited text colors and slide backgrounds" in editing["unsupported"]
    assert "adding arrows and advanced formatting" in editing["unsupported"]
    assert not any("TOML" in line for line in editing["supported"])

    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert '<a class="ui-console" href="./tools/#slide-studio">' in html and "Open Repository" not in html   # 🎮 the console opens the tool
    card = next(card["text"] for card in _front().PORTAL if card["id"] == "slide-studio")                    # its words: the screen's board
    assert "PPTX対応は計画段階" not in card
    assert "ヒートマップのシーン JSON" not in card and "PPTX" in card


def test_tool_cards_are_named_for_what_they_do_not_for_a_repository():
    """Every source names a real repository; grouped cards keep provenance off the shelf."""
    front = _front()
    names = {repo['name'].lower() for repo in json.loads((ROOT / 'api/repos.json').read_text(encoding='utf-8'))['repos']}
    page = (SITE / "index.html").read_text(encoding="utf-8")
    for card in front.PORTAL:
        assert card['title'].lower() not in names and card['id'].lower() not in names, card['title']
        providers = tuple(dict.fromkeys(
            name for item in (card, *card.get('with', ())) for name in item.get('from', ())
        ))
        for name in providers:
            assert name.lower() in names, name
        assert f'<a class="ui-console" href="{card["links"][0][1]}">' in page, card['title']   # 🎮 one console per subproject
        assert not any(f'<a class="ui-console" href="{href}">' in page for _, href in card['links'][1:]), card['title']
        links = card['links'] if isinstance(card['links'], list) else []
        assert not any(f'/tools/{name}/' in href.lower() for _, href in links for name in names), card['title']


def test_every_example_goes_to_a_field_and_a_button_its_tool_s_view_has():
    """🗃️ 例の工房: where ▶ puts an example (``into``) and what it presses then (``run``) stand in the published view of that tool."""
    config = json.loads(re.search(r'id="examples-config">(.*?)</script>', PAGES.view_markup(SITE, 'examples'), re.S)[1])
    whole = PAGES.whole_screen(SITE)
    aims = {(one['tool'], one[key]) for one in config['sets'] for key in ('into', 'run') if one.get(key)}
    assert {tool for tool, _ in aims} >= {'better-than-word', 'unit-studio', 'model-studio', 'motion', 'chat', 'slide-studio'}
    for tool, selector in sorted(aims):
        view = whole if tool == 'chat' else shell_frame(tool) or PAGES.view_markup(SITE, tool)   # 💬 the chat's field is in the side panel
        if '⏸ この道具は、このビルドでは作っていない' in view:   # built from another repository's checkout, which this lane has not taken
            continue
        for mark, name, held in re.findall(r'([#.\[])([\w-]+)(?:=([^\]]*))?', selector):   # #id, .class, [name] or [name=value]
            written = {'#': rf'\bid="{name}"', '.': rf'\bclass="[^"]*(?<![\w-]){name}(?![\w-])', '[': rf'(?<![\w-]){name}' + (f'="?{held}\\b' if held else r'(?![\w-])')}[mark]
            assert re.search(written, view), (tool, selector, written)


# 🧰 This site's own panels (render_pages: PySaiyanWeBoo's tool documents, 🌍 the world, …) and the other repositories' tools are panels of the screen.
def shell_frame(name: str) -> str:
    """🖼️ The document the one screen's framed ``#name`` panel runs (its ``<iframe srcdoc>``), None for a joined one."""
    from html import unescape
    found = re.match(r'<iframe[^>]*\bsrcdoc="([^"]*)"', PAGES.view_markup(SITE, name) or '')
    return unescape(found[1]) if found else None                         # None: a joined panel


def shell_panel(name: str) -> str:
    """🧰 The markup of the one screen's ``#name`` panel (inert in its <template> until it is opened)."""
    return PAGES.view_markup(SITE, name)


@pytest.mark.parametrize("tool, select", [("better-than-word", "rich-markdown-case"), ("pdf-studio", "pdf-studio-case"),
                                          ("simulation", "simulation-case"), ("model-studio", "model-case"), ("motion", "motion-case"),
                                          ("molecule", "molecule-case"), ("simplex-cells", "table-library")])
def test_each_studio_shelf_opens_its_default_and_notes_every_sample(tool, select):
    """🔰 📚 as a shop shelf: the app fence's ``library[n]{case,note}`` (the manuscript, not code) opens its first row, and every
    sample on the page carries its one line of what it shows or lets you do, as the option's own title the 📚 list shows."""
    if tool == "simplex-cells" and tool not in MADE:
        pytest.skip("🧮 assembled from a DRAgoWing checkout this build did not have")
    library = PAGES._rich().app_data(SITE_READ(f"docs/site.md#{tool}"), tool)["library"]
    options = re.search(rf'<select\b[^>]*\bid="{select}"[^>]*>(.*?)</select>', shell_panel(tool), re.S)[1]
    rows = re.findall(r'<option value="([^"]*)"( selected)?(?: title="([^"]*)")?>', options)
    notes = {str(row["case"]): row["note"] for row in library}
    assert [value for value, chosen, _ in rows if chosen] == [str(library[0]["case"])]
    assert {value: html.unescape(note) for value, _, note in rows if value} == {value: notes[value] for value, _, _ in rows if value}
    assert all(0 < len(note) <= 32 for note in notes.values()), notes   # 💬 a light word, one line on a phone


def test_the_honesty_page_says_what_this_build_measured():
    """🪞 セルフ正直工房 is a manuscript-only page whose one line is replaced, when the site is assembled, by what scripts/honesty.py
    measured of this very build: the checks, the weight (the screen's own, stamped 📦 after), what TOON saves and does not reach."""
    panel = shell_panel('honesty')
    assert PAGES.HONESTY_SLOT not in panel and 'ビルドのたびに測った結果が入ります' in SITE_READ('docs/site.md#honesty')
    for heading in ('⚖️ 重さ', '🪞 サブページ', '📐 縦の長さ', '📏 TOON で短く書けた分', '🚧 TOON がまだ届いていないところ',
                    '🩹 既知の不具合', '📉 客観指標'):
        assert panel.count(f'{heading}</h2>') == 1, heading
    honesty_json = json.loads((ROOT / 'api/honesty.json').read_text(encoding='utf-8'))
    assert honesty_json['owner'] == 'myon-bioinformatics' and honesty_json['totals']['openIssues'] >= 0
    assert 'wllama' in SITE_READ('docs/site.md#honesty') and 'vendor.lock.json' in SITE_READ('docs/site.md#honesty')
    rows = honesty_json["repos"]
    seen_ci = sum(row["ci"]["observed"] is True for row in rows)
    assert f'CI を取得できたのは {seen_ci} / {len(rows)} 件' in panel
    assert honesty_json["generatedAt"] in panel and '観測原本' in panel
    assert '対象外・取得不能・未観測を正常やゼロ件とはみなしません' in panel
    assert '今回の Portfolio ビルド内にある公開ファイルだけを、自己計測の報告を挿入する前に数えています。' in panel
    assert '姉妹 Pages の容量は下の別観測です。' in panel and 'このビルドでいちばん重いページ' in panel
    assert '静的 HTML・メタ情報だけの点検です。' in panel and '実描画や操作後の可視性はこの点検では未計測です。' in panel
    assert '📦 移管中' not in panel and '✅ 移管完了' in panel
    for label in ('markdown#271', 'Err-o-RoadRunner#262', 'Ironmate#451', 'MAKIMONO#400', 'CaChereCyCle#94'):
        assert f'<span>{label}</span>' in panel
    honesty = PAGES.load_module('honesty', 'scripts/honesty.py')
    score = re.search(r'🔎 点検 (\d+)/(\d+)</h2>', panel)
    pages = sorted(path.relative_to(SITE).as_posix() for path in SITE.rglob('*.html')
                   if path.parent != SITE / 'tools/views' and path.name != '404.html')   # 🧭 the error page is weighed, not checked
    assert int(score[2]) == len(pages) * len(honesty.PAGE_CHECKS) + len(honesty.SITE_CHECKS) and 0 < int(score[1]) <= int(score[2])
    for path in pages:                                                     # every published page is weighed and checked
        assert f'<code>{path}</code>' in panel, path
    # 🗺️ what the checks ask of the site is there: the crawler's two files name both pages, each page says what it is
    site = PAGES._site_url().rstrip('/') + '/'
    assert (SITE / 'robots.txt').read_text(encoding='utf-8') == f'User-agent: *\nAllow: /\nSitemap: {site}sitemap.xml\n'
    assert re.findall(r'<loc>(.*?)</loc>', (SITE / 'sitemap.xml').read_text(encoding='utf-8')) == [site, site + 'tools/']
    # 🌐 #869 / #868: the endpoints file AGENTS.md calls canonical is published, and a missing address gets a way back at any depth
    assert json.loads((SITE / 'services.json').read_text(encoding='utf-8')) == json.loads((ROOT / 'services.json').read_text(encoding='utf-8'))
    lost = (SITE / '404.html').read_text(encoding='utf-8')
    assert f'href="{site}"' in lost and f'href="{site}tools/"' in lost and lost.count('<h1>') == 1
    assert not re.search(r'(?:href|src)="(?!https://)', lost)                                  # no address that depends on where it was served
    report = honesty.measure({path.relative_to(SITE).as_posix(): path.read_bytes() for path in SITE.rglob('*') if path.is_file()})
    failing = {(page['path'], check['id']) for page in report['pages'] for check in page['checks'] if not check['ok']}
    assert not failing and all(check['ok'] for check in report['site']) and report['passed'] == report['checked']
    assert [page['path'] for page in report['pages']] == pages             # 🪶 a deferred view's file is weighed, not checked as a page
    # 🪞 each tool view is written up: length counts, what to own up to, and the ones that crossed the 縦長 line
    views = panel[panel.index('🪞 サブページ</h2>'):panel.index('📐 縦の長さ</h2>')]
    long = panel[panel.index('📐 縦の長さ</h2>'):panel.index('📏 TOON で短く書けた分</h2>')]
    titles = {tool['id']: tool['title'] for tool in PAGES._front_module().portal_tools()}
    for name, title in titles.items():
        if PAGES.view_markup(SITE, name) is None:
            continue
        assert html.escape(title) in views, name
    # 📐 counted as each view opens, and once more with everything opened: a view that reaches the line is named in its own list
    now, _, opened = long.partition('📖 測った HTML 内の折りたたみ等を全部開くと')
    for name in titles:
        if (body := PAGES.view_markup(SITE, name)) is None:
            continue
        counted = PAGES._honesty_stretch(honesty, body)
        assert (html.escape(titles[name]) in now) == bool(honesty.tall(counted)), name
        assert (html.escape(titles[name]) in opened) == bool(honesty.tall(counted['whole'])), name
        assert counted['text'] + counted['folded'] == counted['whole']['text'] and counted['whole']['folded'] == 0, name
    assert honesty.tall(PAGES._honesty_stretch(honesty, PAGES.view_markup(SITE, 'worlds'))['whole'])
    assert '測った結果を入れる前の画面' not in views
    assert '画素の高さはブラウザで測っていません' in views
    assert '同じ HTML 内を全部開いていちばん長いのは' in opened
    assert 'HTML 内の隠れた本文（字）' in views
    assert '別途読み込むファイルや実行時に生成する本文は、この表の集計には含めません。' in views
    # 🧭 one section at a time, as 📗 the handbook: a link for each h2 (the manuscript's own 🧱 too), the first one open
    bar = re.search(r'<nav class="ui-navbar"[^>]* data-ui-look="sticky sections">.*?</nav>', panel, re.S)[0]
    assert re.findall(r'href="#([^"]+)"', bar) == re.findall(r'<h2 id="([^"]+)"', panel) and len(re.findall(r'<li>', bar)) == 10
    assert panel.count('<details class="ui-nav-section"') == 10 and re.findall(r'data-ui-nav-at="(\d+)" open>', panel) == ['1']
    assert {'honesty-点検', 'honesty-縦の長さ', 'honesty-制約と負債'} <= set(re.findall(r'<h2 id="([^"]+)"', panel))
    home = PAGES.view_markup(SITE, 'home')
    if home is None:
        found = re.search(r'<section id="home"[^>]*\bdata-ui-view\b[^>]*>(.*?)</section>',
                          (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8'), re.S)
        home = found[1] if found else ''
    assert '🧰 Tools' in views and home
    # ✍️ a kind that saves little says where it is really written: 💡 hints on every tool page, the others in the samples only
    low_gain = panel.split('ほとんど増えない種類', 1)[1].split('🚧 TOON がまだ届いていないところ', 1)[0]
    rows = re.findall(r'<tr><td[^>]*><code>([\w-]+)</code></td>(?:<td[^>]*>[^<]*</td>){4}<td[^>]*>(\d+)</td></tr>', low_gain)
    # The eight lowest-gain kinds, lowest first. The order among near-equal ratios moves whenever a handbook sample grows, so
    # neither the order nor the membership is held: the last column of each is every fence of that kind written outside the
    # handbook and 🗃️'s catalogue, counted here from the files.
    written = re.sub(r'\n# 📗 書き方の手引き\n.*?(?=\n---\n\n# )', '', (ROOT / 'docs/site.md').read_text(encoding='utf-8'), flags=re.S)
    written = written.replace(PAGES._rich().catalogue(), '')
    written += ''.join(path.read_text(encoding='utf-8') for path in (ROOT / 'docs').rglob('*.md') if path.name != 'site.md')
    written = re.sub(r'^(`{4,})\w*\n.*?^\1$', '', written, flags=re.M | re.S)
    hints = ('hints', str(sum(bool(row['from']) for row in PAGES._front_module().manuscript(ROOT)['tools']) + 1))
    # 🗃️ the catalogue's pattern cards are many short samples, so which kinds sit at the bottom moves with them: what is held is
    # that 💡 hints (written on every tool page) is there, and that every kind there has its real count
    assert len(rows) == 8 and hints in rows, rows
    for kind, count in set(rows) - {hints}:
        assert int(count) == len(re.findall(rf'^(?:```|~~~)toon\n"?{kind}"?[:\[]', written, re.M)), (kind, count)
    tools = PAGES._front_module().portal_tools()
    alone = sum(card.get('make') == 'tools/rich_markdown.py:manuscript_panel' for card in tools)
    assert alone >= 1 and f'道具 {len(tools)} 個のうち、原稿（Markdown＋TOON）だけで出来ているのは {alone} 個。' in panel
    # 🚧 the samples of the handbook and the catalogue, classified: eight kinds shown as written need what is around them (each with its reason), and
    # no other sample fails alone. A new failing sample shows up here as 単体では描けなかった種類.
    reach = panel[panel.index('🚧 TOON がまだ届いていないところ</h2>'):]
    assert re.findall(r'<li>((?:<code>[\w-]+</code>・?)+): ', reach) == [
        '<code>grid-height</code>・<code>xyz</code>・<code>structure</code>・<code>graph</code>・<code>spatial</code>', '<code>app</code>', '<code>gather</code>', '<code>blocks</code>']
    assert '<li>それ以外の見本は、どれも単体で描けました。</li>' in reach and '単体では描けなかった種類' not in panel
    assert 'クイズを含むページ部品。対話用のページホストで描く' in reach
    err = ValueError('quiz requires a page host; not a static fragment block')
    assert PAGES._honesty_needs_context('blocks', True, err)
    assert not PAGES._honesty_needs_context('blocks', False, err)
    assert not PAGES._honesty_needs_context('blocks', True, ValueError('invalid question'))


def test_tools_built_from_other_repositories_never_404():
    """🧰 Every tool a card builds from another repository is a #panel of the one screen, never a page of its own: framed when it
    carries its own CSP (an app that owns its document), else joined; without a recording (tests, a failed clone) a ⏸ joined panel.
    A failed rebuild keeps what was there."""
    for card in (card for card in PAGES._front_module().portal_tools() if 'build' in card):   # 🧰 a tool that says how another repository builds it
        name, repository = card['id'], card['build']['repository']
        assert not (SITE / f'tools/{name}/index.html').exists(), name
        if name in MADE:                                      # built from a pinned checkout: no ⏸
            html = shell_frame(name) or shell_panel(name)     # 🖼️ framed when it carries its own CSP
            assert '⏸' not in html and 'data-testid="portfolio-back"' not in html and 'class="ui-door-foot"' not in html, name   # the screen's chrome only
            assert (shell_frame(name) is not None) == ('Content-Security-Policy' in html), name
            continue
        html = shell_panel(name)
        assert '⏸' in html and f'https://github.com/{repository}' in html, name
    front = LinkParser()
    front.feed((SITE / "index.html").read_text(encoding="utf-8"))
    assert "./tools/#simplex-cells" in front.links                                         # 🌡️ the 🧰 Tools card opens it (a #panel)
    with tempfile.TemporaryDirectory() as tmp:
        kept = Path(tmp) / 'tools/slide-studio/index.html'
        kept.parent.mkdir(parents=True)
        kept.write_text('kept', encoding='utf-8')
        receipt = PAGES.collect_tools(Path(tmp), {'myon-bioinformatics/Ironmate': Path(tmp) / 'no-checkout'}, {'myon-bioinformatics/Ironmate': '0' * 40})
        assert receipt['made'] == [] and 'slide-studio' in receipt['failed'] and kept.read_text(encoding='utf-8') == 'kept'


def test_ironmate_publication_places_the_editor_and_leaves_what_was_there_without_a_page(tmp_path, monkeypatch):
    assert PAGES.tool_builds()[("myon-bioinformatics/Ironmate", ("portfolio:slide-studio",))] == "slide-studio"
    out = tmp_path / "site"                                              # 🧩 a build with the editor alone is the whole card
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    office = checkout / "ironlib"
    office.mkdir()
    (office / "slide_shell.json").write_text('{"ppt/presentation.xml":"office shell"}', encoding="utf-8")
    (office / "studio_model.cjs").write_text("/* current Office model */", encoding="utf-8")
    receipt = PAGES.collect_tools(out, {"myon-bioinformatics/Ironmate": checkout}, {"myon-bioinformatics/Ironmate": "0" * 40})
    assert receipt["made"] == ["slide-studio"] and receipt["failed"] == {}
    package = out / "tools/slide-studio"
    document = (package / "index.html").read_text(encoding="utf-8")
    assert '<title>画像・スライド工房</title>' in document and 'office shell' in document
    assert 'id="workbench-presets"' in document and 'id="pixel-editor"' in document
    assert 'brand/' not in document
    assert {p.name for p in package.iterdir()} == {"index.html", "model.js", "studio.js", "style.css"}
    assert (package / "model.js").read_bytes() == (office / "studio_model.cjs").read_bytes()
    script = (package / "studio.js").read_text(encoding="utf-8")
    assert script.count("function pixelGridRGBA(") == 1
    assert "const C = WorkbenchPixelGrid;" in script
    assert "const C = IronmateTools;" not in script
    assert "data.data.set(C.rgba(grid));" in script
    from types import SimpleNamespace
    monkeypatch.setattr(PAGES, "load_module", lambda *_: SimpleNamespace(publish=lambda _, built: built.mkdir()))   # ⏸ a build with no index.html
    receipt = PAGES.collect_tools(out, {"myon-bioinformatics/Ironmate": checkout}, {})
    assert receipt["made"] == [] and receipt["failed"] == {"slide-studio": "FileNotFoundError"}
    assert (package / "index.html").read_text(encoding="utf-8") == document


def test_the_screen_carries_the_site_chrome_once_and_every_door_is_a_panel():
    """🧰 PySaiyanWeBoo's add_site_chrome told what the site is (tools_site) on the screen: the board with the clock, 🏠, ⭐ ⚙️ and 🗒️ ⋯
    for its own (☰ lists nothing of other pages); and 🚪 PySaiyanWeBoo's Door-to-Door with 🏠 and every 🧰 Tools link, each a #panel of it.
    Its panels' own headers (🌍) are theirs: the site's parts come once."""
    from pswlib import components as _psw_components, shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import page as psw_page
    import html
    import re
    import pysaiyanweboo as ui
    chrome = _psw_components.component_parts('chrome', {'tools': PAGES.chat_tool()})['js']   # 💬 the chat's script first; 🌐 a page keeps, of the body's words, only those it holds
    screen = PAGES.whole_screen(SITE)
    own = screen.rindex('<script type="module">', 0, screen.index('/* PSWB views:'))
    chrome = psw_page._js_once(chrome, screen[own:screen.index('</script>', own) + 9])   # 🧹 less what the screen's own script already runs (sheet.js, PSWB #566)
    module = (f'<script type="module" src="../{PAGES.CHAT_CHROME_FILE}"></script>',
              f'</a></li></ul></div></footer><script type="module" src="../{PAGES.SITE_DOOR_FILE}"></script>' + f'<script type="module" src="../{PAGES.SITE_CONTROLS_FILE}"></script>' + '<script type="application/json" id="chat-config">')   # 🐦 the foot ends on its card; ⌨️ the site's skip link follows it, then 💬 what answers in the header's chat
    assert 'addEventListener("pageshow",fill)' in psw_sources.js_source('door.js')            # PySaiyanWeBoo's door.js alone
    cards = [html.escape(card['title']) for card in PAGES.load_module('front_page', 'scripts/front_page.py').PORTAL]
    published_html = []
    for directory, subdirs, files in walk(SITE):
        subdirs[:] = [name for name in subdirs if name != 'media']
        published_html.extend((Path(directory) / name).relative_to(SITE).as_posix()
                              for name in subdirs + files if fnmatch(name, '*.html'))
    pieces = sorted(name for name in published_html if name.startswith('tools/views/'))   # 🪶 the heavy views, fetched when opened
    assert sorted(set(published_html) - set(pieces)) == ['404.html', 'index.html', PAGES.SHELL_PAGE]   # 🧰 two pages and 🧭 the error page
    for name in ('index.html', PAGES.SHELL_PAGE):                                             # 🆔 #869: no id is said twice, a view's header declaration included
        said = Counter(re.findall(r'\sid="([^"]+)"', re.sub(r'<script\b(?![^>]*application/json).*?</script>', '', (SITE / name).read_text(encoding='utf-8'), flags=re.S)))
        assert not {name: count for name, count in said.items() if count > 1}, name
    far = re.findall(r'<section id="([\w-]+)"[^>]*><template data-src="([^"]*)"></template></section>', (SITE / PAGES.SHELL_PAGE).read_text(encoding='utf-8'))
    kinds = re.findall(r'<template data-src="([^"]*)"></template>', PAGES.view_markup(SITE, 'examples'))   # 🗃️ and the kinds of 📝's examples, each fetched when it is opened
    assert len(kinds) > 60 and pieces == sorted(f'tools/{address}' for address in [*(kind.removeprefix('./') for kind in kinds), *(address for _, address in far)]) and all(address == f'views/{view}.html' for view, address in far)
    assert {'better-than-word', 'worlds', 'simulation'} <= {view for view, _ in far} and not {'chat', 'honesty', 'home'} & {view for view, _ in far}
    assert {'unit-studio', 'motion', 'tetris-board', 'molecule'} <= {view for view, _ in far}
    assert not {'listen-compose', 'maps'} & {view for view, _ in far}   # 🧺 #853: keep music and maps inline
    for view, address in far:                                             # each is that view whole and heavy; none is a page of its own
        piece = (SITE / 'tools' / address).read_text(encoding='utf-8')
        assert piece == PAGES.view_markup(SITE, view) and '<html' not in piece[:200] and len(piece.encode('utf-8')) > PAGES.DEFERRED_SCREEN_BYTES, view
    for name in (PAGES.SHELL_PAGE,):
        page = full = (SITE / name).read_text(encoding='utf-8')
        first = page.index('data-ui-view', page.index('<section id="home"') + 32)   # 🧰 the screen's own chrome, not what its panels hold
        own = page.rindex('<script type="module">', 0, page.index('/* PSWB views:'))   # the screen's own script (PSWB's sheets once ahead of views.js)
        assert page.count(module[0]) == 1 and page.index(module[0]) < own, name  # stored locale before the first view's bootstrap
        page = page[:page.rindex('<section id="', 0, first)] + page[page.index(module[0]):]   # include the chrome just before the screen's script
        prefix = '../' * name.count('/')
        body = re.search(r'<body[^>]*>', page)
        assert '<div class="ui-board"' in page and page.count('class="ui-door-foot">') == 1, name   # 📟 🚪
        lang = 'ja' if '<html lang="ja"' in page else 'en'                          # 🌐 the chrome starts in the page's own language
        assert page[body.end():].startswith(f'<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome-startup data-ui-chrome lang="{lang}" data-words="'), name
        from pswlib.chrome import CHROME_STARTUP_JS
        from pswlib.shared import classic_script
        startup = classic_script(CHROME_STARTUP_JS)
        assert full.count(startup) == 1 and full.index('site-chrome.css') < full.index(startup) < full.index('</head>') < full.index('<body'), name
        assert full.count('data-ui-chrome-placeholder translate="no"') == 1, name
        assert all(card['words'].keys() <= set(json.loads(html.unescape(re.search(r'data-words="([^"]*)"', page)[1]))) for card in PAGES._front_module().PORTAL if 'words' in card), name
        assert page.count('<div class="ui-chrome ') == 1 and '<span class="ui-board-clock" data-clock>--:--:--</span>' in page, name
        assert page.count(module[0]) == 1 and page.count(module[1]) == 1 and page.count('class="ui-door-foot">') == 1, name
        foot = re.search(r'<p class="ui-door-extras"><button type="button" class="ui-door-card-open" popovertarget="ui-door-card-0" title="自己紹介" '
                         r'aria-label="自己紹介"(?: aria-description="[^"]*")?>🐦</button><span class="ui-door-size"[^>]*>📦 (\d+) KB</span></p>'
                         r'<div class="ui-door-card" id="ui-door-card-0" popover aria-label="自己紹介"(?: aria-description="[^"]*")?>(.*?)</div></(?:div|footer)>', page)
        assert foot and abs(int(foot[1]) - len(full.encode('utf-8')) / 1024) <= 1, name                     # 🐦 who made it and 📦 this page's own size
        assert all(f'href="{row["href"]}"' in foot[2] for row in PAGES._front_module().about()['links']), name
        assert f'<a class="ui-world-home" href="{prefix}index.html#tools"' in page, name
        chrome = page[body.end():page.index('<div class="ui-world-side">', body.end())]          # the board and the header's tools; ☰ follows
        assert chrome.count('<img') == 1 and 'lab-execution-link' not in chrome, name  # only the common home favicon; lab logos stay in their own header
        assert f'<img class="ui-world-favicon" src="{prefix}assets/brand/favicon-32x32.png" width="24" height="24" alt="">' in chrome, name
        assert 'data-face-preference="myon-portfolio"' in chrome and 'data-header-face' in chrome, name
        assert '<button type="button" class="ui-gaze"' not in page and chrome.index('<a class="ui-world-home"') < chrome.index('<nav class="ui-world-tools">'), name
        items = re.findall(r'<span class="ui-board-item"[^>]*>(.*?)</span>', chrome)
        half = len(items) // 2
        assert 1 <= half <= 12 and items[:half] == items[half:], name         # the board says its items (up to 12) twice (the loop)
        about = [item for item in items[:half] if item not in cards]          # 📝 what this page is: its description, a sentence per item
        assert 1 <= len(about) <= 3 and items[:half] == about + cards[:12 - len(about)], name
        # ☰ The provider owns the hidden favorites menu and its empty-state marker.
        # No favorite row is pre-populated: look for the exact attribute rather
        # than rejecting the unrelated official data-fav-empty placeholder.
        assert '<ul class="ui-world-rows ui-world-spots"></ul>' in page, name
        assert '<ul class="ui-world-rows ui-world-favs"></ul>' in page, name
        assert re.search(r'<p\b[^>]*\sdata-fav-empty(?:\s|>)', page), name
        assert not re.search(r'\sdata-fav(?=[\s=>])', page), name
        assert page.count('data-scroll="top"') == page.count('data-scroll="bottom"') == 1, name            # ⋯ 🔝 🔚
        rows = [(place['href'], place['id']) for place in PAGES.tools_places(prefix)]                      # 🚪 every tool
        assert len(rows) == len({fav for _, fav in rows}) >= len(cards), name
        for href, fav in rows:
            path = urlparse(href).path
            target = (SITE / name).parent / path
            assert (target / 'index.html' if path.endswith('/') else target).resolve().is_file(), (name, href)
        doors = re.findall(r'<option value="([^"]+)"( selected disabled)?>([^<]+)</option>', page[page.index('class="ui-door-foot">'):page.index(module[1])])
        # Navigation is derived from the same recorded GIF inventory as the published front.
        # A source-only render omits the restored GIF disclosure links.
        _, staged_doors = PAGES._front_snapshot(ROOT, PAGES.recorded_samples(SITE), PAGES.recorded_guide_demos(SITE))
        front = [prefix + door['href'][2:] if door['href'].startswith('./') else door['href'] for door in staged_doors]
        assert doors[0] == (f'{prefix}index.html#tools', '', '🏠 Tools') and [href for href, _, _ in doors[1:]] == front, name   # 🚪 = 🏠 + every page one step from the front page
        assert {href for href, _ in rows} <= set(front) and not any(mark for _, mark, _ in doors), name   # 🧰 each #panel is a door; the screen marks the open one
        foot = page[page.index('class="ui-door-foot">'):page.index(module[1])]                  # 🧭 named by the headings above its link
        assert '<optgroup label="🧰 Tools">' in foot and f'<option value="{prefix}tools/#worlds">🪐 仮想・拡張エリア</option>' in foot, name
        assert not any(f'<option value="{prefix}tools/#{route}">' in foot for route in PAGES._front_module()._places), name
        assert '<optgroup label="🚀 Repositories">' in foot, name
        assert '<option value="https://myon-bioinformatics.github.io/Aoi/">⚾ Aoi · Pages</option>' in foot, name   # 🎮 guide
        assert '<option value="https://github.com/myon-bioinformatics/Aoi">🚀 Aoi · GitHub</option>' in foot, name   # repository
        assert {urlparse(href).fragment for href, _ in rows if href.startswith('../tools/#')} <= {*re.findall(r'<section id="([^"]+)"[^>]*\bdata-ui-view', full),
                                                                                                *' '.join(re.findall(r'\bdata-routes="([^"]*)"', full)).split(), *PageParser.of(full).ids}, name
        assert len({place['label'].split(' ')[0] for place in PAGES.tools_places(prefix)}) == len(rows), name   # one emoji, one panel (a project's links share theirs)
    screen = PAGES.whole_screen(SITE)                  # 🔗 no page adds a menu of its own: the front page's links are 🐦's
    assert all(not re.search(r'<details\b[^>]*\bdata-menu="links"[^>]*>', text) for text in ((SITE / 'index.html').read_text(encoding='utf-8'), screen))
    assert 'aria-label="パラレル都市"' not in screen                                 # 🧰 the screen adds none: 🚪 lists every place


def test_door_to_door_in_chromium_with_a_gif():
    """🚪 PySaiyanWeBoo's Door-to-Door on the tool pages, in Chromium: only its pull-down is drawn, in a 56px row at the window's foot;
    it shows the open tool, follows the browser's own way back, and 🏠 leads to the cards. 🪐 is one door; its internal 🛗 lift
    selects areas and floors, while 🚪 continues to show the parent. On narrow screens 📦 leaves room for the tool name.
    🌐 The lift's rows and 🚪 read in the language, and the row stays. Nothing is kept. On every
    view the header and the foot are the home view's (a joined tool's styles do not reach them).
    Frames go to test-results/door-to-door/door-to-door-pulldown-<UTC>.gif."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    from btk import serve_static
    from btklib import gif_recorder

    shown = "() => document.querySelector('.ui-door-foot [data-door-select]').selectedOptions[0].textContent"
    rows = "() => [...document.querySelectorAll('.ui-chrome .ui-world-spots a')].map(a => [a.textContent, a.getAttribute('href')])"
    reached = ("s => { const n = document.querySelector(s), r = n.getBoundingClientRect(), top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);"
               " return n === top || n.contains(top) }")
    frame = ("() => ['.ui-chrome', '.ui-chrome summary', '.ui-chrome button', '.ui-door-foot', '.ui-door-foot label', '.ui-door-foot select', '.ui-door-foot a'].map(s => {"
             " const n = document.querySelector(s), r = n.getBoundingClientRect(), c = getComputedStyle(n);"       # its box and what a stray rule would change
             " return [s, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height), c.fontSize, c.fontFamily, c.lineHeight, c.margin, c.padding, c.color, c.display] })")
    lift = '[data-world-space]:not([hidden]) .ui-world-goto'
    whole = ("() => { const s = document.querySelector('.ui-door-foot [data-door-select]'), c = document.createElement('canvas').getContext('2d'), k = getComputedStyle(s);"
             " c.font = k.font; const room = s.clientWidth - parseFloat(k.paddingLeft) - parseFloat(k.paddingRight) - 20, rows = [...s.querySelector('optgroup[label^=🧰]').children].map(o => o.textContent);"   # 🧰 Tools: the views
             " return {rows, cut: rows.filter(t => c.measureText(t).width > room), size: !!document.querySelector('.ui-door-size').offsetParent} }")
    speak = "code => { const s = document.querySelector('.ui-chrome select[data-lang]'); s.value = code; s.dispatchEvent(new Event('change', {bubbles: true})) }"
    with serve_static(SITE) as origin:
        base, errors = f'{origin}/', []
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                for width, height in ((392, 848), (1280, 800)):                   # a phone and a desktop: one row at the window's foot
                    page = browser.new_page(viewport={'width': width, 'height': height})
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.goto(base + 'tools/#maps')
                    page.wait_for_selector('#door[data-door_ready]')
                    foot, select = page.locator('.ui-door-foot').bounding_box(), page.locator('.ui-door-foot [data-door-select]')
                    assert (foot['x'], foot['width'], round(foot['y'] + foot['height'])) == (0, width, height) and foot['height'] <= 64, foot
                    assert select.bounding_box()['height'] == 40 and page.evaluate(shown) == '📍 地図・座標生成工房'
                    visible = page.evaluate("[...document.querySelectorAll('.ui-door-foot .ui-door *')].filter(e => e.offsetParent && e.tagName !== 'OPTION' && e.getBoundingClientRect().width > 1).map(e => e.tagName)")
                    assert visible == ['LABEL', 'SPAN', 'SELECT'], visible                 # 🚪 and the pull-down (compact): no panel
                    assert page.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth') == 0
                    assert page.evaluate(rows)[:2] == [['📍📍 地図・座標生成工房', '#maps'], ['🧭 直線と方角', '#maps-part-1']]   # ☰ the open tool, then its sections
                    names = page.evaluate(whole)
                    assert names['size'] and not names['cut'], names   # and every tool's and area's name is whole in the closed row
                    assert '🪐 仮想・拡張エリア' in names['rows'] and not any('パラレル東京' in row for row in names['rows'])
                    page.goto(base + 'tools/#motion')                                # a tool shorter than the window: the foot stays at the window's foot,
                    page.wait_for_function(shown + " === '🎬 動画・GIF工房'")
                    foot = page.locator('.ui-door-foot').bounding_box()
                    assert round(foot['y'] + foot['height']) == height and page.evaluate(rows) == [['📍🎬 動画・GIF工房', '#motion']], foot
                    assert page.evaluate(reached, '.ui-chrome [data-menu="spots"] > summary')   # off ☰ (at a desktop's side)
                    page.goto(base + 'tools/#worlds')                             # 🪐 the world's own sheet does not hide ☰'s rows
                    page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")
                    page.click('.ui-chrome [data-menu="spots"] > summary')
                    assert page.evaluate(rows)[0] == ['📍🪐 仮想・拡張エリア', '#worlds'] and page.locator('.ui-chrome .ui-world-spots a').first.bounding_box()['height'] > 0
                    if width == 392:                                              # 🧱 every view under the same header and foot: a tool's own styles stay its own
                        page.goto(base + 'tools/#home')
                        page.wait_for_function(shown + " === '🏠 Tools'")
                        entries = page.locator('#home .ui-view-index a')
                        assert entries.count() == len(PAGES.tools_places())
                        assert entries.first.inner_text() == '📝 文書生成工房'
                        assert entries.filter(has_text='ページランク').count() == 0
                        assert entries.filter(has_text='書き方の手引き').count() == 0
                        entries.first.click()
                        page.wait_for_function("uiViews.current === 'better-than-word'")
                        assert page.locator('[data-ui-nav="handbook"]').count() == 0
                        menu = page.locator('.ui-world-side > details[data-menu="tool"]').filter(has=page.locator('summary', has_text="📚"))
                        menu.locator("> summary").click()
                        library = menu.locator('[data-library-source="rich-markdown-case"]')   # 📚 its rows, one press each
                        library.locator('input[value="agent-terms-glossary"]').click()
                        page.wait_for_function("document.querySelector('#rich-markdown-case').value === 'agent-terms-glossary'")
                        menu.locator("> summary").click()
                        library.locator('input[value="handbook"]').click()
                        page.wait_for_function("uiViews.current === 'better-than-word' && document.querySelector('#rich-markdown-source').value.startsWith('# 📗 書き方の手引き')")
                        assert page.input_value('#door-select').endswith('#better-than-word')
                        page.goto(base + 'tools/#home')
                        page.wait_for_function(shown + " === '🏠 Tools'")
                        names = page.evaluate("[...document.querySelectorAll('section[data-ui-view]')].map(view => view.id).filter(name => name !== 'home')")
                        home = page.evaluate(frame)
                        for name in names:
                            page.evaluate("name => uiViews.show(document.getElementById(name))", name)
                            page.wait_for_function("name => !document.getElementById(name).hidden && uiViews.current === name", arg=name)
                            page.evaluate('scrollTo(0, 0)')
                            assert page.evaluate(frame) == home, name
                    page.close()
                page = browser.new_page(viewport={'width': 560, 'height': 480})
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base + 'tools/#motion')
                page.wait_for_selector('#door[data-door_ready]')
                cam = gif_recorder.GifCamera(page)
                page.wait_for_function(shown + " === '🎬 動画・GIF工房'")             # 🧰 the screen's panel: the pull-down shows where you are
                cam.hold(900)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='💬 横断チャット')
                page.wait_for_url(base + 'tools/#chat')
                page.wait_for_function(shown + " === '💬 横断チャット'")
                assert page.evaluate(rows)[0] == ['📍💬 横断チャット', '#chat']   # the chrome's ☰ is the open tool's own
                page.click('.ui-chrome [data-menu="spots"] > summary')
                cam.hold(900)
                page.click('.ui-chrome [data-menu="spots"] > summary')
                assert not page.evaluate("[...document.querySelectorAll('.ui-chrome .ui-world-spots a')].some(a => a.pathname !== location.pathname)")
                cam.hold(900)
                page.go_back()                                                    # ← the browser's own way back: the pull-down follows
                page.wait_for_url(base + 'tools/#motion')
                page.wait_for_function(shown + " === '🎬 動画・GIF工房'")
                cam.hold(700)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='💬 横断チャット')       # the same door again still opens
                page.wait_for_url(base + 'tools/#chat')
                page.wait_for_function(shown + " === '💬 横断チャット'")
                cam.hold(600)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🪐 仮想・拡張エリア')
                page.wait_for_url(base + 'tools/#worlds')
                page.wait_for_selector('[data-world-shell][data-world-route="world"]')
                school = page.locator(lift + ' option[value^="#school:"]').first
                page.locator(lift).select_option(school.get_attribute('value'))
                page.wait_for_url(base + 'tools/#school')
                page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")
                page.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
                page.locator(lift).scroll_into_view_if_needed()
                assert page.locator(lift).evaluate('lift => lift.selectedOptions[0].textContent') == '🏫 Quiz School › 教室'
                cam.hold(900)
                page.locator(lift).select_option(label='🌍 村 › 🌲 森')            # 🛗 one list: another area's floor
                page.wait_for_url(base + 'tools/#world')
                page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")       # 🌍 the village is the card's own row
                page.locator(lift).scroll_into_view_if_needed()
                assert page.locator(lift).evaluate('lift => lift.selectedOptions[0].textContent') == '🌍 村 › 🌲 森'
                cam.hold(900)
                page.locator(lift).select_option(label='🗼 パラレル東京')          # 🛗 an area: 🚪 stays on the parent
                page.wait_for_url(base + 'tools/#tokyo')
                page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")
                for route, label in (('osaka', '🏮 せやかて大阪'), ('london', '🎡 Reverse London'), ('paris', '🥖 Fake Paris'), ('nagoya', '🏯 世界の尾張')):
                    option = page.locator(lift).locator(f'option[value="{route}"], option[value="#{route}"], option[value^="#{route}:"]').first
                    page.locator(lift).select_option(option.get_attribute('value'))
                    page.wait_for_url(base + 'tools/#' + route)
                    page.wait_for_selector(f'[data-world-shell][data-world-route="{route}"]')
                    assert page.evaluate(shown) == '🪐 仮想・拡張エリア'
                page.go_back()
                page.wait_for_url(base + 'tools/#paris')
                page.wait_for_selector('[data-world-shell][data-world-route="paris"]')
                assert page.evaluate(shown) == '🪐 仮想・拡張エリア'
                page.locator(lift).scroll_into_view_if_needed()
                cam.hold(900)
                page.locator('.ui-door-foot [data-door-select]').select_option(label='🏠 Tools')
                page.wait_for_url(base + 'index.html#tools')
                cam.hold(700)
                assert page.evaluate("[Object.keys(localStorage).filter(k => !k.startsWith('ui-world-rpg:')).map(k => [k, Object.keys(JSON.parse(localStorage.getItem(k)))]), sessionStorage.length]") == [[['ui-world:school-map', ['avatar']]], 0]   # the door keeps nothing (🧙 the worlds walked through keep their adventure, 🙂 the school the emoji chosen there, #848)
                gif = gif_recorder.encode_gif(cam.shots, width=392)
                page = browser.new_page(viewport={'width': 392, 'height': 848})   # 🌐 in another language (🌐 keeps the choice, so apart from the above):
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base + 'tools/#school')
                page.wait_for_function(shown + " === '🪐 仮想・拡張エリア'")
                page.locator('#school-map .ui-world-pick-grid [data-emoji]').first.click()
                page.evaluate(speak, 'en')                                        # the lift's rows read name by name, and 🚪 keeps its row
                page.wait_for_function(f"document.querySelector('{lift}').selectedOptions[0].textContent === '🏫 Quiz School › Classroom'")
                page.wait_for_function(shown + " === '🪐 Virtual & extended areas'")
                assert page.locator(lift).evaluate("lift => [...lift.options].map(o => o.textContent).filter(t => /[\u3040-\u30ff\u4e00-\u9fff]/.test(t))") == []
                page.evaluate(speak, 'ja')
                page.wait_for_function(f"document.querySelector('{lift}').selectedOptions[0].textContent === '🏫 Quiz School › 教室'")
                assert page.evaluate(shown) == '🪐 仮想・拡張エリア'
            finally:
                browser.close()
    assert errors == [] and gif[:6] == b'GIF89a'
    target = gif_recorder.gif_targets(ROOT / 'test-results' / 'door-to-door', ['door-to-door-pulldown'], run_details=['timestamp'])
    target['door-to-door-pulldown'].write_bytes(gif)


def test_chat_worker_recovers_after_failure_and_releases_page_resources(tmp_path):
    """The page uses the published worker client, retries only a later command, and releases workers/blob URLs."""
    import shutil

    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is required for the worker lifecycle contract")
    shared = tmp_path / "vendor/pswb/js"
    shared.mkdir(parents=True)
    for filename in ("async-task.js", "local-model.js"):
        shutil.copyfile(SITE / PAGES.ASSET_BASE / "js" / filename, shared / filename)
    (tmp_path / "chat.mjs").write_text(PAGES.CHAT_JS, encoding="utf-8")
    script = tmp_path / "check.mjs"
    script.write_text(r'''
import assert from "node:assert/strict";
const events = new Map(), workers = [], urls = new Set();
globalThis.addEventListener = (name, callback) => events.set(name, callback);
URL.createObjectURL = () => { const url = "blob:" + workers.length; urls.add(url); return url; };
URL.revokeObjectURL = url => urls.delete(url);
globalThis.Worker = class extends EventTarget {
  messages = []; terminated = 0;
  constructor() { super(); workers.push(this); }
  postMessage(data) {
    this.messages.push(data);
    const [id, name, args] = data;
    if (name === "boot") queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: workers.length === 1
      ? [id, "first boot failed"] : [id, null, {python: "test", setup: "🔎 1 files"}]})));
    else if (args[0] !== "pending") queueMicrotask(() => this.dispatchEvent(new MessageEvent("message", {data: [id, null, args[0]]})));
  }
  terminate() { this.terminated++; }
};
const input = new EventTarget(), status = {textContent: "loading"};
const chat = {box: {id: "tools-chat"}, ready(value = true) { this.canSend = value; },
  status(value, progress) { status.textContent = value; status.progress = progress; },
  warm(offer) { this.offer = offer; }, bubble(role, payload) { this.lastBubble = payload.text; }};   // 🔥 offered, never taken here
const choice = Object.assign(new EventTarget(), {value:"ask"}), examples = Object.assign(new EventTarget(), {replaceChildren(){}}),
  detail = {}, insert = new EventTarget(), privacy = {};
// 🔘 the header's switch "warm": what the page says is in effect (ui-chrome-switch), a press as the header sends it, 🔔 what it is told
const heard = {}, told = [], bell = [];
const autoWarmSwitch = {get checked() { return told.at(-1) === "on"; },
  press(value) { heard["ui-chrome-action"]({detail: {key: "warm", value}}); }};
const picker = {querySelector: selector => ({"#chat-command-choice":choice,"#chat-command-example":examples,
  "[data-chat-command-detail]":detail,"[data-chat-command-insert]":insert,
  "[data-chat-model-privacy]":privacy})[selector]};
globalThis.Option = class {constructor(text,value){this.text=text;this.value=value}};
const talk = Object.assign(new EventTarget(), {open: true, querySelector: selector => selector === "[data-chat-input]" ? input :
  selector === "[data-chat-command-picker]" ? picker : status,
  closest: () => ({lang: "ja"})});   // 💬 the header's chat, open as the script runs, in a Japanese chrome
globalThis.pswbChat = {bindChat: () => [chat]};
globalThis.uiViews = {current: "home"};
globalThis.location = {href: "https://portfolio.test/tools/", hash: "", search: ""};
const config = {runtime: {pyodide: "https://runtime.test/", wllama: "https://model.test/", model: "model", lite: "lite"}, nli: "vendor/pswb/js/nli-judge.js", sources: "chat/sources.json", index: "../media/chat/index.json", commands: {ask:{args:"TEXT", does:"ask", examples:["/ask x"]}}, base: "../media/chat/"};
globalThis.document = {
  documentElement: {dataset: {}}, addEventListener(type, listener) { heard[type] = listener; }, querySelectorAll: () => [], getElementById: () => null,
  createElement: () => ({dataset: {}}),
  dispatchEvent(event) { if (event.type === "ui-chrome-switch" && event.detail.key === "warm") told.push(event.detail.value);
    if (event.type === "ui-operation") bell.push([event.detail.id, event.detail.dataset.uiOperation, event.detail.dataset.uiOperationEn, event.detail.dataset.uiOperationState]); },
  querySelector: selector => selector === "#chat-config" ? {textContent: JSON.stringify(config)} : talk,
};
const settled = () => new Promise(resolve => setImmediate(resolve));
await import("./chat.mjs");
await settled();
assert.equal(autoWarmSwitch.checked, false);
assert.match(privacy.textContent, /推論サーバーへ送信しません/);
let confirms = 0;
globalThis.confirm = () => { confirms++; return false; };
chat.busy = true;
autoWarmSwitch.press("on");
assert.equal(autoWarmSwitch.checked, false);
assert.equal(confirms, 0);
assert.match(chat.lastBubble, /処理中はモデルの自動準備を開始できません/);
chat.busy = false;
autoWarmSwitch.press("on");
assert.equal(confirms, 1); // idle retries the actual consent, not a latched autoStarted flag
assert.equal(autoWarmSwitch.checked, false);
assert.deepEqual(bell, []); // nothing was started, so 🔔 was told nothing
assert.equal(workers.length, 1); assert.equal(workers[0].terminated, 1);
assert.equal(chat.canSend, true); assert.match(status.textContent, /送信で再試行/);
assert.equal(urls.size, 0); assert.equal(document.documentElement.dataset.chatReady, undefined);
assert.equal(await chat.respond("next command"), "next command");
assert.equal(workers.length, 2); assert.equal(urls.size, 0);
assert.equal(document.documentElement.dataset.chatReady, "true");
assert.deepEqual(workers[1].messages.map(data => data[1]), ["boot", "reply_html"]);
assert.deepEqual(workers[1].messages[0][2][3], ["configure_url", "https://portfolio.test/media/chat/index.json", "https://portfolio.test/media/chat/"]);
const lost = chat.respond("pending"), rejected = assert.rejects(lost, /Worker communication failed/);
await settled();
assert.equal(status.textContent, config.words.script_command_running); assert.deepEqual(status.progress,{});
workers[1].dispatchEvent(new Event("messageerror")); await rejected;
assert.equal(status.progress, undefined); assert.match(status.textContent, /送信で再試行/);
assert.equal(workers[1].terminated, 1); assert.equal(document.documentElement.dataset.chatReady, undefined);
assert.equal(workers.length, 2); // a failed command is never replayed
assert.equal(await chat.respond("retry explicitly"), "retry explicitly");
assert.equal(workers.length, 3);
const leaving = chat.respond("pending"), aborted = assert.rejects(leaving, {name: "AbortError"});
await settled(); assert.deepEqual(status.progress,{});
events.get("pagehide")(); await aborted;
assert.equal(status.progress,undefined);
assert.equal(workers[2].terminated, 1); assert.equal(urls.size, 0);
events.get("pageshow")({persisted: true}); await settled();
assert.equal(workers.length, 4); assert.equal(document.documentElement.dataset.chatReady, "true");
events.get("pagehide")(); assert.equal(workers[3].terminated, 1);
'''.replace('base: "../media/chat/"};', 'base: "../media/chat/", words: ' + json.dumps(CHAT.WORDS, ensure_ascii=False) + '};'), encoding="utf-8")
    subprocess.run([node, str(script)], check=True, timeout=15)


def test_chat_in_chromium_is_shared_by_the_front_page_header():
    """💬 The front page's header holds the same chat as the screen's: what answers is told where things are from the root. 🐍 does
    not start while the front page is idle (only the screen's 🏠 does that); a hand on 💬 starts it."""
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static
    from btklib import gif_recorder

    front = (SITE / 'index.html').read_text(encoding='utf-8')
    assert front.count('data-menu="chat"') == 1 and '<section class="ui-chat" id="tools-chat" data-ui-chat' in front
    assert json.loads(re.search(r'id="chat-config">(.*?)</script>', front).group(1)) == {
        'runtime': CHAT.RUNTIME, 'index': 'media/chat/index.json', 'base': 'media/chat/', 'sources': list(PAGES.chat_rooms()),
        'nli': PAGES.ASSET_BASE + 'js/nli-judge.js',
        'commands': {name: {'args': entry.args, 'does': entry.does, 'examples': list(entry.examples)}
                     for name, entry in CHAT.COMMANDS.items()},
        'words': {name: text for name, text in CHAT.WORDS.items() if name.startswith('script_') or name == 'index_none'}}
    shared = (SITE / PAGES.CHAT_PAGE_FILE).read_text(encoding='utf-8')
    assert f'<script type="module" src="./{PAGES.CHAT_PAGE_FILE}"></script>' in front
    client = f'../{PAGES.ASSET_BASE}js/async-task.js'
    assert f'import {{pythonRoom}} from "{client}"' in shared and (SITE / PAGES.ASSET_BASE / 'js/async-task.js').is_file()
    model_module = f'../{PAGES.ASSET_BASE}js/local-model.js'
    assert shared.count(f'import {{createLocalModel}} from "{model_module}";') == 1
    assert (SITE / PAGES.ASSET_BASE / 'js/local-model.js').is_file()
    screen = PAGES.whole_screen(SITE)
    assert screen.count(PAGES.MODEL_IMPORT) + shared.count('local-model.js') == 2  # header chat and the world use the same generated module
    assert 'function localModel(' not in front and 'function localModel(' not in screen and 'function localModel(' not in shared
    assert PAGES.CHAT_JS.partition('\n')[2] in shared
    assert f'<script type="module" src="./{PAGES.CHAT_PAGE_FILE}"></script></body>' in front[-200:]

    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                page, seen = browser.new_page(viewport={'width': 390, 'height': 740}), []
                page.route(lambda url: url.startswith('https://'), lambda r: r.abort())                # (badges and the like: not this test's)
                page.route(lambda url: url.startswith(CHAT.RUNTIME['pyodide']), lambda r: (seen.append(r.request.url.rpartition('/')[2]), r.fulfill(
                    content_type='text/javascript', headers={'Access-Control-Allow-Origin': '*'}, body='export const loadPyodide = () => new Promise(() => {});')))
                page.goto(f'{origin}/index.html')
                page.wait_for_selector('.ui-chrome[data-js]')
                page.wait_for_timeout(800)
                status = "document.querySelector('.ui-chrome [data-chat-status]').textContent"
                assert seen == [] and page.evaluate(status) == CHAT.WORDS['script_asleep_en'], seen    # idle: nothing starts here (🌐 said in English, #761)
                page.hover('.ui-chrome [data-menu=chat] > summary')                                    # a hand on 💬: 🐍 starts in its room
                page.wait_for_function(f"() => /Pyodide/.test({status})")
                page.wait_for_timeout(300)
                assert seen == ['pyodide.mjs'] and page.evaluate(status) == CHAT.WORDS['script_python_loading_en'], seen
                page.click('.ui-chrome [data-menu=chat] > summary')
                page.wait_for_selector('.ui-chrome [data-chat-input]')
                assert seen == ['pyodide.mjs'] and page.evaluate('location.hash') == ''
                # 🔥 the offer speaks the English page's language too, its buttons beside 😀＋ on one row (#761)
                offer = page.locator('.ui-chrome .ui-chat-msg').first
                sync_api.expect(offer.locator('.ui-chat-body')).to_have_text(
                    CHAT.WORDS['script_warm_en'])   # 💬 #844: the privacy and next-time notes stay in 🧰 機能・オプション
                sync_api.expect(page.locator('.ui-chrome [data-chat-model-privacy]')).to_have_text(CHAT.WORDS['script_warm_privacy_en'])
                sync_api.expect(offer.locator('[data-chat-warm] button')).to_have_text(['🔥 Warm up', 'Later'])
                assert offer.evaluate("m => new Set([...m.querySelectorAll('[data-chat-warm] button, [data-chat-react]')]"
                                      ".map(e => Math.round(e.getBoundingClientRect().top))).size") == 1
            finally:
                browser.close()


def test_chat_in_chromium_opened_by_its_view_closes_on_another_view():
    """💬 #620: #chat opens the header's chat beside its index; going on to another view closes that chat again, so it does not
    cover the next tool. A chat opened by a hand stays open beside whichever tool is in view."""
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static
    from btklib import gif_recorder

    opened = "document.querySelector('.ui-chrome [data-menu=chat]').open"
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                page = browser.new_page(viewport={'width': 1280, 'height': 800})
                page.route(lambda url: url.startswith('https://'), lambda r: r.abort())                # (the runtime and badges: not this test's)
                page.goto(f'{origin}/{PAGES.SHELL_PAGE}#chat')
                page.wait_for_selector('.ui-chrome[data-js]')
                page.wait_for_function(f"() => {opened}")                                              # 📇 #chat opens it by itself
                # 📇 #809: /table's expected reply keeps its lines and lines its columns up (monospace), as the bot's text does
                expect_box = page.locator('.ui-step[id^="steps-portfolio-chat-"]').filter(
                    has=page.locator("pre", has_text="/table ")).locator("> .ui-facts > dd").first
                style = expect_box.evaluate("el => [getComputedStyle(el).whiteSpace, getComputedStyle(el).fontFamily, el.textContent]")
                assert style[0] == 'pre-wrap' and 'monospace' in style[1] and '╭' in style[2] and '`' not in style[2], style
                page.evaluate("location.hash = '#motion'")
                page.wait_for_function(f"() => uiViews.current === 'motion' && !{opened}")              # 🎬 the next tool is not covered
                page.click('.ui-chrome [data-menu=chat] > summary')                                     # ✋ opened by a hand
                page.wait_for_function(f"() => {opened}")
                page.evaluate("location.hash = '#listen-compose'")
                page.wait_for_function("() => uiViews.current === 'listen-compose'")
                page.wait_for_timeout(300)
                assert page.evaluate(opened)                                                            # …stays beside 🎵
            finally:
                browser.close()


@pytest.mark.parametrize("previous", ["chat", "model-studio", "manual-chat"])
def test_chat_in_chromium_deferred_route_discards_previous_chrome_choices(previous):
    """A real pending view must not expose the previous route's chat or library."""
    sync_api = pytest.importorskip("playwright.sync_api")
    from btk import serve_static

    with serve_static(SITE) as origin, sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chromium")
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.route(lambda url: url.startswith("https://"), lambda route: route.abort())
            route = "home" if previous == "manual-chat" else previous
            page.goto(f"{origin}/{PAGES.SHELL_PAGE}#{route}")
            page.wait_for_function("name => uiViews.current === name", arg=route)
            chat = page.locator('.ui-chrome [data-menu=chat]')
            library = page.locator('.ui-chrome .ui-world-side [data-menu="tool"]').filter(has=page.locator("summary", has_text="📚"))
            if previous == "chat":
                sync_api.expect(chat).to_have_attribute("open", "")
            elif previous == "manual-chat":
                chat.locator("> summary").click()
                sync_api.expect(chat).to_have_attribute("open", "")
            else:
                sync_api.expect(library.locator('[data-library-source="model-case"]')).to_have_count(1)
                library.locator("> summary").click()
                sync_api.expect(library).to_have_attribute("open", "")
            target = page.locator('#better-than-word > template[data-src]')
            address = target.get_attribute("data-src")
            assert address
            held = []
            page.route("**/" + address, lambda route: held.append(route))
            page.evaluate("location.hash='better-than-word'")
            page.wait_for_function("document.documentElement.dataset.uiViewLoading === 'better-than-word'")
            # 🎞️ #841: while the deferred view is fetched, the view that was shown stays (dimmed, inert) instead of ⏳ on the dark page
            sync_api.expect(page.locator('#better-than-word [data-ui-view-wait]')).to_be_hidden()
            sync_api.expect(page.locator(f'#{route}[data-route-hold]')).to_be_visible()
            sync_api.expect(page.locator(f'#{route}')).to_have_attribute('aria-busy', 'true')
            sync_api.expect(page.locator("#better-than-word")).to_have_attribute("aria-busy", "true")
            assert chat.evaluate("e=>e.open") == (previous == "manual-chat")
            assert not library.evaluate("e=>e.open")
            assert library.evaluate("e=>e.inert")
            sync_api.expect(library.locator("[data-library-source]")).to_have_count(0)
            assert len(held) == 1
            held[0].continue_()
            page.wait_for_function("uiViews.current === 'better-than-word' && !document.documentElement.dataset.uiViewLoading")
            sync_api.expect(library.locator('[data-library-source="rich-markdown-case"]')).to_have_count(1)
            assert not library.evaluate("e=>e.inert")
            assert chat.evaluate("e=>e.open") == (previous == "manual-chat")
        finally:
            browser.close()


def test_the_header_chat_disables_storage_and_export_on_both_pages():
    spec = PAGES.chat_tool()['💬']['chat']
    assert not spec.get('keep') and {'placeholder', 'ready', 'status', 'chips'} <= set(spec)
    for path in ('index.html', PAGES.SHELL_PAGE):
        page = (SITE / path).read_text(encoding='utf-8')
        assert page.count('<section class="ui-chat"') == 1
        assert not re.search(r'<section class="ui-chat"[^>]*data-chat-keep', page)
        assert '<div class="ui-chrome ui-world-head" id="tools-chrome"' in page
        assert 'data-chat-export="json"' not in page and 'data-chat-export="md"' not in page


def test_chat_in_chromium_shows_what_it_is_preparing():
    """⏳ What the chat is doing can be seen: 💬 itself wears the first sign of the status line (💤 → ⏳ → ✅), shut or open, and a
    gauge runs under the line — with no number while 🐍 starts (how far is not known), with the model's own numbers while 🤖 loads
    — and goes when the wait is over. 🔥 The chat offers the model when it opens: on 🔥 温める the weights load before any question
    for the judge first and llama.cpp afterward; the first answer reuses the warmed weights. Stand-ins
    hold each load until the test lets it go. A GIF is kept."""
    sync_api = pytest.importorskip('playwright.sync_api')
    import pysaiyanweboo as ui
    from btk import serve_static
    from btklib import gif_recorder

    python = """export const loadPyodide = async () => ({
      FS: {mkdirTree(){}, writeFile(){}}, runPython(){return '3.test'},
      pyimport(){return {configure_url(index, base){
        if (new URL(index).pathname !== '/media/chat/index.json' || new URL(base).pathname !== '/media/chat/')
          throw Error('chat setup did not receive absolute index and base URLs');
        return '🔎 1 files';
      }, ask_nli_hypotheses(){return '{"question":"test","hypotheses":{}}'}, ask_messages: {callKwargs(){return '[]'}}, ask_tools(){return '[]'},
        ask_html: {callKwargs(){return '<p>Model answered</p>'}}, reply_html: {callKwargs(){return '<p>Python answered</p>'}}}}
    });"""
    engine = """export class Wllama {
      async loadModelFromUrl(url, {progressCallback}){progressCallback({loaded: 280 * 2 ** 20, total: 560 * 2 ** 20}); await (await fetch(url)).arrayBuffer()}
      async createChatCompletion({onData, max_tokens}){(window.tokens ??= []).push(max_tokens);
        if (!onData) return {choices: [{message: {content: ''}}]};
        if (window.holdAnswer) await new Promise(resolve=>{window.releaseAnswer=resolve});
        onData({choices:[{delta:{content:'Model answered'}}]})}
      isMultithread(){return false}
      isSupportWebGPU(){return false}
    }"""
    line = "document.querySelector('.ui-chrome [data-chat-status]').textContent"
    offer = '.ui-chrome [data-chat-warm] button'
    mark = "getComputedStyle(document.querySelector('.ui-chrome [data-menu=chat] > summary'), '::after').content"
    gauge = "(b => b && !b.hidden ? [b.hasAttribute('value'), b.value / b.max] : null)(document.querySelector('.ui-chrome [data-chat-progress]'))"
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                page, held, cors = browser.new_page(viewport={'width': 560, 'height': 480}), {}, {'Access-Control-Allow-Origin': '*'}
                model_runtime = []
                page.route(lambda u: u.startswith(CHAT.RUNTIME['pyodide']), lambda r: held.__setitem__('python', r))     # each load waits for the test
                page.route(lambda u: u.startswith(CHAT.RUNTIME['wllama']), lambda r: r.fulfill(
                    content_type='text/javascript' if r.request.url.endswith('.js') else 'application/wasm',
                    headers=cors, body=engine if r.request.url.endswith('.js') else ''))
                page.on('request', lambda r: model_runtime.append(r.url) if r.url.startswith(CHAT.RUNTIME['wllama']) else None)
                models = []
                page.route(CHAT.RUNTIME['model'], lambda r: (models.append(r.request.url), held.__setitem__('model', r)))
                page.add_init_script("Object.defineProperty(navigator,'deviceMemory',{value:8}); Object.defineProperty(performance,'memory',{value:{jsHeapSizeLimit:8*2**30}});")
                page.route('**/nli-judge.js', lambda r: r.fulfill(content_type='text/javascript', body='export const createNliJudge=()=>({async warm(){window.judgeWarm=1}, close(){}});'))
                page.goto(f'{origin}/tools/#maps')
                page.wait_for_selector('.ui-chrome[data-js]')
                cam = gif_recorder.GifCamera(page)
                assert page.evaluate(mark) == '"💤"' and page.evaluate(gauge) is None             # 💤 nothing has started: 💬 says so, shut
                cam.hold(700)
                page.click('.ui-chrome [data-menu=chat] > summary')                                # 💬 opens: 🐍 starts
                page.wait_for_function(f"() => {line}.startsWith('⏳ 🐍')")
                assert page.evaluate(mark) == '"⏳"' and page.evaluate(gauge) == [False, 0], page.evaluate(gauge)   # ⏳ at work, how far unknown
                cam.hold(900)
                held['python'].fulfill(content_type='text/javascript', headers=cors, body=python)
                page.wait_for_function(f"() => {line}.startsWith('✅ 🐍')")
                assert page.evaluate(mark) == '"✅"' and page.evaluate(gauge) is None             # ✅ ready: the gauge goes
                sync_api.expect(page.locator(offer)).to_have_count(2)                              # 🔥 the chat offers the model …
                assert models == model_runtime == []                                               # … and fetched neither weights nor runtime
                cam.hold(900)
                page.click(offer + ':text-is("🔥 温める")')                                        # 🔥 yes: the model loads before a question
                page.wait_for_function(f"() => {line} === '⏳ 🤖 50% · 280 / 560 MB'")
                assert page.evaluate('window.judgeWarm') == 1 and models == [CHAT.RUNTIME['model']]
                assert page.evaluate(mark) == '"⏳"' and page.evaluate(gauge) == [True, 0.5]
                cam.hold(1100)
                held['model'].fulfill(content_type='application/octet-stream', headers=cors, body=b'x')
                page.wait_for_function(f"() => {line}.endsWith(' · 🔥 ⚖️ 🤖')")
                assert model_runtime and page.evaluate("window.tokens") == [1]
                cam.hold(700)
                page.evaluate("window.holdAnswer=true")
                page.fill('.ui-chrome [data-chat-input]', '/ask この道具の使い方は？')
                page.keyboard.press('Enter')
                page.wait_for_function("typeof window.releaseAnswer === 'function'")
                assert page.evaluate(line) == CHAT.WORDS['script_generation_running']
                assert page.evaluate(mark) == '"⏳"' and page.evaluate(gauge) == [False, 0]
                # The local design selector works even with the modal open and an answer in flight.
                page.evaluate("""() => { window.chatDesignNodes = ["[data-chat-log]","[data-chat-form]",
                    "[data-chat-input]","[data-chat-status]","[data-chat-progress]"].map(s => document.querySelector(s)); }""")
                choice = page.locator("#chat-design-choice")
                for design in ("reading", "standard"):
                    choice.select_option(design)
                    sync_api.expect(page.locator("#chat-design-workspace")).to_have_attribute("data-ui-design", design)
                    assert page.evaluate("""() => window.chatDesignNodes.every((node,i) => node === document.querySelector(
                        ["[data-chat-log]","[data-chat-form]","[data-chat-input]","[data-chat-status]","[data-chat-progress]"][i]))""")
                    assert page.evaluate(line) == CHAT.WORDS['script_generation_running']
                    assert page.evaluate(gauge) == [False, 0]
                    assert models == [CHAT.RUNTIME['model']]
                    assert page.locator('[data-chat-send]').is_disabled()
                # At this mobile width the chat is a modal sheet. Close it through its own control
                # before reaching the header: the held answer keeps running while the sheet is shut.
                drawer = page.locator('.ui-chrome [data-menu=chat]')
                sheet = drawer.locator('dialog[data-ui-sheet]')
                sync_api.expect(sheet).to_be_visible()
                drawer.locator('[data-chat-shut]').click()
                sync_api.expect(sheet).to_be_hidden()
                assert not drawer.evaluate('el=>el.open')
                assert drawer.locator('[data-chat-send]').is_disabled()
                assert page.evaluate(line) == CHAT.WORDS['script_generation_running']
                assert page.evaluate(mark) == '"⏳"' and page.evaluate(gauge) == [False, 0]
                # The same PSWB gauge feeds the shared notification bell, without invented numbers or question text.
                bell = page.locator('#tools-chrome .ui-world-tools details[data-menu="tool"]').filter(has=page.locator('summary', has_text="🔔"))
                bell.locator('summary').click()
                overview = bell.locator('[data-notification-operations]')
                sync_api.expect(overview).to_contain_text('🔄 横断チャット')
                assert 'この道具' not in overview.inner_text() and '横断チャット ·' not in overview.inner_text()
                page.evaluate("window.releaseAnswer()")
                page.wait_for_function(f"() => {line}.startsWith('✅ 🐍')")
                sync_api.expect(overview).not_to_contain_text('🔄 横断チャット')
                bell.locator('summary').click()
                assert not drawer.evaluate('el=>el.open')
                drawer.locator('summary').first.click()
                sync_api.expect(sheet).to_be_visible()
                sync_api.expect(page.get_by_text('Model answered', exact=True)).to_have_count(1)
                page.wait_for_function(f"() => {line}.startsWith('✅ 🐍')")
                assert page.evaluate(mark) == '"✅"' and page.evaluate(gauge) is None and models == [CHAT.RUNTIME['model']]
                cam.hold(900)
                gif = gif_recorder.encode_gif(cam.shots)
            finally:
                browser.close()
    target = gif_recorder.gif_targets(ROOT / 'test-results' / 'chat-gauge', ['chat-gauge'], run_details=['timestamp'])
    target['chat-gauge'].write_bytes(gif)
    assert gif[:6] == b'GIF89a'


@pytest.mark.parametrize('width, memory, dual_warm, theme', [
    (390, 'known', False, 'github-like'), (390, 'known', False, 'modern'),
    (1280, 'known', False, 'github-like'), (1280, 'known', False, 'modern'),
    (390, 'unknown', False, 'github-like'), (390, 'low', False, 'github-like'), (390, 'unknown', True, 'github-like'),
    (390, 'lean', False, 'github-like'), (390, 'lean', False, 'modern'),
])
def test_chat_in_chromium_loads_model_only_after_submit(width, memory, dual_warm, theme):
    """Stall the first initialization, then use a 1-byte response without downloading the real model."""
    sync_api = pytest.importorskip('playwright.sync_api')
    from btk import serve_static
    from btklib import gif_recorder

    # Use the actual server-independent formatter's synthetic evidence and verified source,
    # not a second citation renderer in the browser fixture.
    from unittest.mock import patch
    source = "https://github.com/myon-bioinformatics/fixture/blob/" + "a" * 40 + "/source.toon"
    with patch.dict(CHAT._STATE, {"route": {"source": "toon_reference"}, "toon_excerpt": "実資料の見本",
                                  "toon_sources": [("Fixture source", source)], "calls": []}):
        research_html = CHAT.ask_html("Fixture supplementary", 3, 1)

    python = """export const loadPyodide = async () => ({
      FS: {mkdirTree(){}, writeFile(){}}, runPython(){return '3.test'},
      pyimport(){let judged=false,research=false;return {configure_url(index, base){
        if (new URL(index).pathname !== '/media/chat/index.json' || new URL(base).pathname !== '/media/chat/')
          throw Error('chat setup did not receive absolute index and base URLs');
        return '🔎 1 files';
      },
        ask_nli_hypotheses(text){const question = text.replace(/^\\/ask(?:\\s+--(?:no-)?nli)?\\s*/, "");
          return JSON.stringify({question, hypotheses: text.includes("keyword hit") || !text.includes("candidate") && !text.includes("judge fails") ? {} : {none: "No tool is required"}})},
        ask_messages: {callKwargs(text, {nli_scores,lite,compact}){judged=!!nli_scores && JSON.parse(nli_scores).none === 0.9; research=text.includes("fixture citation");
          return lite || compact ? JSON.stringify([{role:"user",content:compact?text:"短い質問"}]) : '[]'}},
        ask_tools(){return '[]'},
        ask_unit_reference(text){return text === "/ask ジュールのSI基本単位は？" ? __UNIT_HTML__ : ""},
        ask_html: {callKwargs(output,tokens,seconds,{nli_failed,lite,compact}){return research ? __RESEARCH_HTML__ : '<p>'+(compact?'Compact answered':lite?'Lite answered':nli_failed?'Judge failed':judged?'Judge answered':'Model answered')+'</p>'}},
        reply_html: {callKwargs(){return '<p>Python answered</p>'}}}}   // 📍 a message goes with what is open beside the chat (kwargs)
    });""".replace("__RESEARCH_HTML__", json.dumps(research_html)).replace("__UNIT_HTML__", json.dumps(CHAT.ask_unit_reference("/ask ジュールのSI基本単位は？")))
    engine = """export class Wllama {
      async loadModelFromUrl(url, {signal, progressCallback, n_ctx}) {
        const lite = url.includes("Qwen2.5-0.5B-Instruct-GGUF");
        this.kind = lite ? "lite" : "normal";
        (window.modelEvents ??= []).push("load:"+this.kind);
        if (lite) (window.liteContexts ??= []).push(n_ctx); else (window.normalContexts ??= []).push(n_ctx);
        if (!lite && (window.modelLoads = (window.modelLoads ?? 0) + 1) === 1 && !window.allowNormal) {
          progressCallback({loaded:1,total:1});
          await new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(signal.reason),{once:true}));
        }
        await (await fetch(url)).arrayBuffer();
      }
      async exit(){window.modelExits=(window.modelExits ?? 0)+1;(window.modelEvents ??= []).push("exit:"+this.kind);}
      async createChatCompletion({onData,max_tokens,tools,messages}){if(this.kind === "normal"){window.normalOutputLimit=max_tokens;window.normalTools=!!tools;window.normalMessages=messages}if(this.kind === "lite"){window.liteOutputLimit=max_tokens;window.liteTools=!!tools;
        if(window.failLite) throw new Error("lite generation failed");}
        if (window.holdLite) await new Promise(resolve=>{window.releaseLite=resolve});
        if (window.holdResearch && this.kind === "normal" && onData)
          await new Promise(resolve=>{window.releaseResearch=resolve});
        if (onData) onData({choices:[{delta:{content:'Model answered'}}]});
        else return {choices:[{message:{content:''}}]}}
      isMultithread(){return false}
      isSupportWebGPU(){return false}
    }"""
    with serve_static(SITE) as origin:
        base = f'{origin}/tools/'
        with sync_api.sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chromium')
            try:
                context = browser.new_context(viewport={'width': width, 'height': 740})
                gb = {"known": "4" if width == 390 else "8", "unknown": "undefined", "low": "0.5", "lean": "2"}[memory]
                heap = "undefined" if memory == "unknown" else "{jsHeapSizeLimit:" + gb + "*2**30}"
                context.add_init_script(f"""localStorage.setItem('portfolio-llm', {json.dumps(CHAT.RUNTIME['model'])});
                  navigator.storage.estimate = async () => ({{usage: 6e8, quota: 1e10}});
                  Object.defineProperty(navigator,'deviceMemory',{{value:{gb},configurable:true}});
                  // Safari does not report Network Information API hints. This is not proof of Wi-Fi.
                  if ({str(memory == "unknown").lower()}) Object.defineProperty(navigator,'connection',{{value:undefined}});
                  Object.defineProperty(performance,'memory',{{value:{heap}}});""")
                # The Python mock executes inside a Worker, not the document. Count the actual
                # outgoing RPC in the document instead of reading window from Pyodide.
                context.add_init_script("""window.liteReceipts = 0;
                  const original = Worker.prototype.postMessage;
                  Worker.prototype.postMessage = function(message, ...args) {
                    if (Array.isArray(message) && message[1] === "ask_html") window.liteReceipts++;
                    return original.call(this, message, ...args);
                  };""")
                page, models, pyodide, judges, model_runtime, lite_models = context.new_page(), [], [], [], [], []
                page.on('request', lambda r: model_runtime.append(r.url) if r.url.startswith(CHAT.RUNTIME['wllama']) else None)
                cors = {'Access-Control-Allow-Origin': '*'}
                page.route(lambda u: u.startswith(CHAT.RUNTIME['pyodide']), lambda r: (
                    pyodide.append(r.request.url), r.fulfill(content_type='text/javascript', headers=cors, body=python)))
                page.route(lambda u: u.startswith(CHAT.RUNTIME['wllama']), lambda r: r.fulfill(
                    content_type='text/javascript' if r.request.url.endswith('.js') else 'application/wasm',
                    headers=cors, body=engine if r.request.url.endswith('.js') else ''))
                page.route(CHAT.RUNTIME['model'], lambda r: (
                    models.append(r.request.url), r.fulfill(content_type='application/octet-stream', headers=cors, body=b'x')))
                page.route(CHAT.RUNTIME['lite'], lambda r: (
                    lite_models.append(r.request.url), r.fulfill(content_type='application/octet-stream', headers=cors, body=b'x')))
                page.route('**/local-model.js', lambda r: r.fulfill(
                    content_type='text/javascript',
                    body=(SITE / PAGES.ASSET_BASE / 'js/local-model.js').read_text().replace(
                        'loadTimeoutMs = 180000', 'loadTimeoutMs = 2200')))
                page.route('**/nli-judge.js', lambda r: (
                    judges.append(r.request.url), r.fulfill(content_type='text/javascript', body='''
                        export const createNliJudge = () => {window.judgeCreates=(window.judgeCreates??0)+1;return {close(){window.judgeCloses=(window.judgeCloses??0)+1;}, async warm(){window.judgeWarms=(window.judgeWarms??0)+1;}, async classify(premise, hypothesis){
                            if (premise === "TOONのchecklistのitemsのnoteは省略可能。" && hypothesis === "noteは必須。") {
                                await new Promise(resolve=>{window.releaseFourthVerdict=resolve});
                                return {entailment:.05,contradiction:.9,neutral:.05};
                            }
                            if (premise !== "空は青い") throw new Error("bad premise");
                            return hypothesis === "青い" ? {entailment:.9,contradiction:.05,neutral:.05} :
                              hypothesis === "赤い" ? {entailment:.05,contradiction:.9,neutral:.05} : {entailment:.05,contradiction:.05,neutral:.9};
                        }, async score(text, hypotheses){
                            (window.judgeCalls ??= []).push(text);
                            if (text === 'judge fails') throw new Error('offline');
                            if (text === 'empty candidate' && hypotheses.none) return {none:0.9};
                            throw new Error('unexpected input');
                        }};};
                    ''')))
                page.goto(base)
                page.wait_for_function("document.documentElement.dataset.chatReady === 'true'")
                drawer = page.locator('.ui-chrome [data-menu=chat]')
                assert len(pyodide) == 1 and not drawer.evaluate('el => el.open')
                assert page.evaluate("performance.getEntriesByType('resource').every(e => !e.name.includes('pyodide'))")
                if memory == "known":  # both existing widths, separate visible themes
                    settings = page.locator('.ui-chrome [data-menu="settings"]')
                    settings.locator("> summary").click()
                    settings.locator("[data-ui-theme-switch]").select_option(theme)
                    settings.locator("> summary").click()
                page.evaluate("location.hash = 'chat'")
                box = drawer.locator('[data-chat-input]')
                sync_api.expect(box).to_be_visible()
                sync_api.expect(drawer.locator('[data-chat-warm] button')).to_have_count(2)    # 🔥 offered, not taken: nothing loads
                assert models == model_runtime == []
                if memory == "known":
                    box.fill("未送信の見本")
                    page.evaluate("""() => { window.chatDraftNodes = ["[data-chat-log]","[data-chat-form]","[data-chat-input]"]
                        .map(s => document.querySelector(s)); }""")
                    for preset, gap in (("reading", "4px"), ("standard", "8px")):
                        drawer.locator("#chat-design-choice").select_option(preset)
                        sync_api.expect(drawer.locator("#chat-design-workspace")).to_have_attribute("data-ui-design", preset)
                        assert drawer.locator("#tools-chat").evaluate("el => getComputedStyle(el).gap") == gap
                        assert page.evaluate("""() => window.chatDraftNodes.every((node,i) => node === document.querySelector(
                            ["[data-chat-log]","[data-chat-form]","[data-chat-input]"][i]))""")
                        sync_api.expect(box).to_have_value("未送信の見本")
                        assert models == model_runtime == judges == []
                    box.fill("")
                if memory == "lean":
                    page.evaluate("window.allowNormal=true")
                    box.fill("/ask ジュールのSI基本単位は？"); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("1 J = 1 kg·m²·s⁻²", exact=True)).to_be_visible(timeout=20000)
                    assert models == lite_models == judges == []
                    question = "/ask 短い質問"
                    box.fill(question); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("Compact answered", exact=True)).to_be_visible(timeout=20000)
                    assert page.evaluate("window.normalContexts") == [1024]
                    assert page.evaluate("window.normalOutputLimit") == 128
                    assert not page.evaluate("window.normalTools")
                    assert page.evaluate("window.normalMessages[0].content") == question
                    assert models == [CHAT.RUNTIME['model']] and lite_models == judges == []
                    return
                if memory != "known":
                    pair = '/ask 前提: 空は青い\n命題: 青い'
                    if memory == "unknown":
                        page.once("dialog", lambda dialog: dialog.dismiss())
                    box.fill(pair)
                    box.press('Enter')
                    sync_api.expect(drawer.get_by_text("メモリ未観測か不足のため判定モデル", exact=False)).to_be_visible()
                    assert judges == models == model_runtime == []
                    warm = drawer.locator('[data-chat-warm] button')
                    if memory == "low":
                        warm.filter(has_text="温める").click()
                        sync_api.expect(drawer.locator('[data-chat-status]')).to_contain_text("判定モデル")
                        assert judges == models == model_runtime == []
                        box.fill('/ask --lite 短い質問'); box.press('Enter')
                        sync_api.expect(drawer.get_by_text("観測されたメモリが1 GiB未満", exact=False)).to_be_visible()
                        assert lite_models == models == model_runtime == []
                        return
                    if dual_warm:
                        warm.filter(has_text="両方温める").click()
                        sync_api.expect(drawer.locator('[data-chat-status]')).to_contain_text("🔥 ⚖️ 🤖")
                        assert page.evaluate("window.judgeWarms") == 1
                        assert lite_models == [CHAT.RUNTIME['lite']] and models == []
                        assert page.evaluate("window.liteContexts") == [1024]  # provider keeps the explicitly lite model's requested context
                        assert page.evaluate("window.liteOutputLimit") == 1
                        assert page.evaluate("window.judgeCloses??0") == page.evaluate("window.modelExits??0") == 0
                        box.fill(pair); box.press('Enter')
                        sync_api.expect(drawer.get_by_text("Yes（含意）", exact=False)).to_be_visible()
                        box.fill('/ask 短い質問'); box.press('Enter')
                        sync_api.expect(drawer.get_by_text("Lite answered", exact=True)).to_be_visible()
                        assert lite_models == [CHAT.RUNTIME['lite']] and models == []
                        assert page.evaluate("window.liteOutputLimit") == 64 and not page.evaluate("window.liteTools")
                        assert page.evaluate("window.judgeCloses??0") == page.evaluate("window.modelExits??0") == 0
                        box.fill(pair); box.press('Enter')
                        sync_api.expect(drawer.get_by_text("Yes（含意）", exact=False)).to_have_count(2)
                        key = page.evaluate("Object.keys(localStorage).find(k=>k.startsWith('portfolio-warm-v1:'))")
                        assert key and page.evaluate("k=>localStorage.getItem(k)", key) == "ready"
                        page.evaluate("window.dispatchEvent(new Event('pagehide'))")
                        page.wait_for_function("window.modelExits===1 && window.judgeCloses===1")
                        # The saved opt-in is not a provider cache receipt: the mock fetches on every page.
                        # On Safari with no connection hint a cache miss can therefore fetch again.
                        page.reload()
                        assert page.evaluate("navigator.connection === undefined")
                        sync_api.expect(drawer.locator('[data-chat-status]')).to_contain_text("🔥 ⚖️ 🤖")
                        sync_api.expect(drawer.locator('[data-chat-warm] button')).to_have_count(0)
                        assert lite_models == [CHAT.RUNTIME['lite'], CHAT.RUNTIME['lite']] and models == []
                        assert page.evaluate("window.judgeWarms") == 1
                        picker = drawer.locator('[data-chat-command-picker]')
                        picker.locator('summary').click()
                        sync_api.expect(picker.locator('[data-chat-model-privacy]')).to_contain_text("キャッシュ不足・削除・版更新時は再取得")
                        sync_api.expect(picker.locator('[data-chat-model-privacy]')).to_be_visible()
                        # 🔘 the switch is the header's (its 🔘 button), on after the first finished warm-up; its press is the
                        # switch's own click, sent from the page so the open 💬 drawer (one header menu at a time) stays open
                        header_switch = page.locator('.ui-chrome [data-menu="switches"] [data-chrome-switch="warm"]')
                        assert picker.locator('#chat-auto-warm').count() == 0 and header_switch.is_checked()
                        header_switch.evaluate("node => node.click()")
                        assert not header_switch.is_checked()
                        assert page.evaluate("k=>localStorage.getItem(k)", key) is None
                        page.reload()
                        sync_api.expect(drawer.locator('[data-chat-warm] button')).to_have_count(2)
                        assert len(lite_models) == 2
                        # An interrupted previous start (e.g. iOS tab eviction) cannot trigger an automatic reload loop.
                        page.evaluate("k=>localStorage.setItem(k,'pending')", key)
                        page.reload()
                        sync_api.expect(drawer.locator('[data-chat-warm] button')).to_have_count(2)
                        assert len(lite_models) == 2
                        # A memory hint can change after warming the lightweight GGUF. The
                        # main generation slot must release it, without closing the MiniLM judge.
                        warm.filter(has_text="両方温める").click()
                        sync_api.expect(drawer.locator('[data-chat-status]')).to_contain_text("🔥 ⚖️ 🤖")
                        assert len(lite_models) == 3
                        page.evaluate("""() => {
                            window.allowNormal=true;
                            Object.defineProperty(navigator,'deviceMemory',{value:8,configurable:true});
                        }""")
                        box.fill('/ask 短い質問'); box.press('Enter')
                        sync_api.expect(drawer.get_by_text("Model answered", exact=True)).to_be_visible()
                        assert models == [CHAT.RUNTIME['model']]
                        assert page.evaluate("window.modelExits??0") == 1
                        assert page.evaluate("window.judgeCloses??0") == 0
                        return
                    warm.filter(has_text="あとで").click()
                    page.once("dialog", lambda dialog: dialog.accept())
                    box.fill(pair); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("Yes（含意）", exact=False)).to_be_visible()
                    page.once("dialog", lambda dialog: dialog.dismiss())
                    box.fill('/ask 普通の質問'); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("軽量Qwenの試行を取り消しました", exact=False)).to_be_visible()
                    assert len(judges) == 1 and models == model_runtime == []
                    # Failed NLI must not silently start a fresh worker without renewed consent.
                    box.fill('/ask 前提: 意図的な失敗\n命題: 青い'); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("判定できませんでした", exact=False)).to_be_visible()
                    page.once("dialog", lambda dialog: dialog.dismiss())
                    box.fill(pair); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("メモリ未観測か不足のため判定モデル", exact=False)).to_have_count(2)
                    assert page.evaluate("window.judgeWarms??0") == 0 and models == model_runtime == []
                    page.once("dialog", lambda dialog: dialog.accept())
                    box.fill(pair); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("Yes（含意）", exact=False)).to_have_count(2)
                    assert page.evaluate("window.judgeCloses") == 1
                    # Oversized and declined lite trials cause no request.
                    box.fill('/ask --lite ' + 'あ'*100); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("256 UTF-8バイト以内", exact=False)).to_be_visible()
                    page.once("dialog", lambda dialog: dialog.dismiss())
                    box.fill('/ask --lite 短い質問'); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("軽量Qwenの試行を取り消しました", exact=False)).to_have_count(2)
                    assert lite_models == models == model_runtime == []
                    page.once("dialog", lambda dialog: dialog.accept())
                    box.fill('/ask 短い質問'); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("Lite answered", exact=True)).to_be_visible()
                    assert lite_models == [CHAT.RUNTIME['lite']] and models == []
                    assert page.evaluate("window.liteContexts") == [1024]  # provider keeps the explicitly lite model's requested context
                    assert page.evaluate("window.liteOutputLimit") == 64 and not page.evaluate("window.liteTools")
                    assert page.evaluate("window.modelExits") == 1
                    assert page.evaluate("window.judgeCloses") == 2
                    assert page.evaluate("window.liteReceipts") == 1
                    # The one-shot warm button is gone: the next premise can renew consent.
                    page.once("dialog", lambda dialog: dialog.accept())
                    box.fill(pair); box.press('Enter')
                    sync_api.expect(drawer.get_by_text("Yes（含意）", exact=False)).to_have_count(3)
                    assert models == [] and page.evaluate("window.modelExits") == 1
                    # A held inference returning after pagehide may unload but must never format a stale answer.
                    page.evaluate("window.holdLite=true")
                    page.once("dialog", lambda dialog: dialog.accept())
                    box.fill('/ask --lite 短い質問'); box.press('Enter')
                    page.wait_for_function("typeof window.releaseLite === 'function'")
                    page.evaluate("window.dispatchEvent(new Event('pagehide')); window.releaseLite()")
                    page.wait_for_function("window.modelExits===2")
                    assert page.evaluate("window.liteReceipts") == 1
                    sync_api.expect(drawer.get_by_text("Lite answered", exact=True)).to_have_count(1)
                    return
                box.fill('/a')
                example = drawer.locator('[data-chat-command-picker] > summary')
                example.hover()
                example.dispatch_event('touchstart')
                example.focus()
                example.click()
                choices = drawer.locator('#chat-command-choice')
                assert choices.locator('option').count() == len(CHAT.COMMANDS)
                for name, entry in CHAT.COMMANDS.items():
                    choices.select_option(name)
                    assert drawer.locator('#chat-command-example option').count() == len(entry.examples)
                choices.select_option('ask')
                drawer.locator('#chat-command-example').select_option('1')
                page.once('dialog', lambda dialog: dialog.dismiss())
                drawer.locator('[data-chat-command-insert]').click()
                assert box.input_value() == '/a'
                page.once('dialog', lambda dialog: dialog.accept())
                drawer.locator('[data-chat-command-insert]').click()
                assert box.input_value() == CHAT.COMMANDS['ask'].examples[1]
                assert models == model_runtime == []
                drawer.locator('[data-chat-warm] button').filter(has_text='あとで').click()
                # Complete a plain Python request to flush UI events without asking for a model.
                box.fill('ordinary text')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Python answered', exact=True)).to_be_visible()
                assert models == model_runtime == []
                for question, verdict in (
                    ('/ask 前提: 空は青い\n命題: 青い', "Yes（含意）"),
                    ('/ask 前提： 空は青い\n\n  命題： 赤い', "No（矛盾）"),
                    ('/ask premise: 空は青い\nhypothesis: 速い', "不明"),
                    ('/ask --nli 前提: TOONのchecklistのitemsのnoteは省略可能。\n命題: noteは必須。', "No（矛盾）"),
                ):
                    verdicts = drawer.get_by_text(f'⚖️ 前提に対するモデル判定（推定）: {verdict}', exact=False)
                    previous = verdicts.count()
                    box.fill(question)
                    box.press('Enter')
                    if question.startswith('/ask --nli '):
                        # The fourth reply repeats the second verdict. Hold the mock result
                        # so the old visible No cannot be mistaken for this new response.
                        page.wait_for_function("typeof window.releaseFourthVerdict === 'function'")
                        sync_api.expect(verdicts).to_have_count(previous)
                        sync_api.expect(drawer.locator('[data-chat-send]')).to_be_disabled()
                        page.evaluate("window.releaseFourthVerdict()")
                    sync_api.expect(verdicts).to_have_count(previous + 1)
                    sync_api.expect(verdicts.last).to_be_visible()
                    sync_api.expect(drawer.locator('[data-chat-send]')).to_be_enabled()
                    assert models == model_runtime == []
                assert len(judges) == 1
                for count, question in enumerate((
                    '/ask 前提: 空は青い',
                    '/ask 前提: 空は青い\n命題:',
                    '/ask 命題: 青い',
                ), 1):
                    box.fill(question)
                    box.press('Enter')
                    sync_api.expect(drawer.get_by_text('⚖️ 前提と命題をそれぞれ一行で入力してください。', exact=False)).to_have_count(count)
                    assert models == model_runtime == []
                box.fill('/ask empty candidate')
                box.press('Enter')
                sync_api.expect(drawer.locator('[data-chat-status]')).to_contain_text('モデルを初期化中')
                assert page.evaluate('window.judgeCalls') == ['empty candidate']  # default judge finished before llama
                sync_api.expect(page.get_by_text('Task timed out', exact=False)).to_be_visible()
                sync_api.expect(drawer.locator('[data-chat-status]')).to_contain_text('✅ 🐍')
                sync_api.expect(drawer.locator('[data-chat-progress]')).to_be_hidden()
                assert models == []
                assert page.evaluate('window.modelExits') == 1
                box.fill('ordinary text after timeout')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Python answered', exact=True)).to_have_count(2)
                box.fill('/ask first question')
                box.press('Enter')
                answer = page.get_by_text('Model answered', exact=True)
                sync_api.expect(answer).to_have_count(1)
                assert models == [CHAT.RUNTIME['model']] and model_runtime
                box.fill('/ask another question')
                box.press('Enter')
                sync_api.expect(answer).to_have_count(2)
                assert models == [CHAT.RUNTIME['model']] and len(pyodide) == 1
                assert len(judges) == 1
                box.fill('/ask --nli keyword hit')
                box.press('Enter')
                sync_api.expect(answer).to_have_count(3)
                assert len(judges) == 1
                box.fill('/ask empty candidate')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Judge answered', exact=True)).to_be_visible()
                assert len(judges) == 1
                box.fill('/ask --no-nli empty candidate')
                box.press('Enter')
                sync_api.expect(answer).to_have_count(4)
                assert page.evaluate("window.judgeCalls") == ["empty candidate", "empty candidate"]
                box.fill('/ask --nli judge fails')
                box.press('Enter')
                sync_api.expect(page.get_by_text('Judge failed', exact=True)).to_be_visible()
                assert len(judges) == 1
                # Known normal-fit devices keep the exact same NLI instance while switching GGUFs.
                page.evaluate("window.modelEvents=[]")
                consent = []
                page.once("dialog", lambda dialog: (consent.append(dialog.message), dialog.dismiss()))
                box.fill('/ask --lite 短い質問'); box.press('Enter')
                sync_api.expect(drawer.get_by_text("軽量Qwenの試行を取り消しました", exact=False)).to_be_visible()
                assert "起動済みの判定モデルは保持します" in consent[0]
                assert page.evaluate("window.modelEvents") == [] and not lite_models
                assert page.evaluate("window.judgeCloses??0") == 0
                page.once("dialog", lambda dialog: dialog.accept())
                box.fill('/ask --lite 短い質問'); box.press('Enter')
                sync_api.expect(drawer.get_by_text("Lite answered", exact=True)).to_be_visible()
                assert page.evaluate("window.modelEvents") == ["exit:normal", "load:lite", "exit:lite"]
                assert page.evaluate("window.judgeCloses??0") == 0
                assert page.evaluate("window.judgeCreates") == 1
                box.fill('/ask empty candidate'); box.press('Enter')
                sync_api.expect(page.get_by_text('Judge answered', exact=True)).to_have_count(2)
                assert page.evaluate("window.modelEvents") == ["exit:normal", "load:lite", "exit:lite", "load:normal"]
                assert page.evaluate("window.judgeCreates") == 1
                page.evaluate("window.failLite=true; window.modelEvents=[]")
                page.once("dialog", lambda dialog: dialog.accept())
                box.fill('/ask --lite 短い質問'); box.press('Enter')
                sync_api.expect(drawer.get_by_text("lite generation failed", exact=False)).to_be_visible()
                assert page.evaluate("window.modelEvents") == ["exit:normal", "load:lite", "exit:lite"]
                assert page.evaluate("window.judgeCloses??0") == 0
                box.fill('/ask empty candidate'); box.press('Enter')
                sync_api.expect(page.get_by_text('Judge answered', exact=True)).to_have_count(3)
                assert page.evaluate("window.judgeCreates") == 1
                assert page.evaluate("window.modelEvents") == ["exit:normal", "load:lite", "exit:lite", "load:normal"]
                # Same real provider chat: keep an expanded source and the unsent draft while
                # switching a complete investigation layout during a second held normal generation.
                before_models, before_judges = list(models), list(judges)
                box.fill('/ask --no-nli fixture citation')
                box.press('Enter')
                card = drawer.locator('[data-chat-result]').first
                sync_api.expect(card.locator('[data-chat-sources] a')).to_have_attribute("href", source)
                citation = card.locator('[data-chat-sources]')
                citation.locator('summary').click()
                assert not citation.evaluate("el => el.open")
                page.evaluate("""() => { const answer=document.querySelector('[data-chat-result]');
                    window.investigationNodes=[document.querySelector('[data-chat-log]'),
                      document.querySelector('[data-chat-input]'), answer, answer.querySelector('[data-chat-sources]'),
                      answer.querySelector('[data-chat-sources] a')]; }""")
                page.evaluate("window.holdResearch=true")
                box.fill('/ask --no-nli fixture citation again')
                box.press('Enter')
                page.wait_for_function("typeof window.releaseResearch === 'function'")
                box.fill("次の未送信の見本")
                design_root = drawer.locator("#chat-design-workspace")
                for design in ("investigation", "reading", "standard", "investigation"):
                    drawer.locator("#chat-design-choice").select_option(design)
                    sync_api.expect(design_root).to_have_attribute("data-ui-design", design)
                    assert page.evaluate("""() => { const answer=document.querySelector('[data-chat-result]');
                        return window.investigationNodes.every((node,i)=>node===[
                          document.querySelector('[data-chat-log]'),document.querySelector('[data-chat-input]'),
                          answer,answer.querySelector('[data-chat-sources]'),answer.querySelector('[data-chat-sources] a')][i]); }""")
                    assert not citation.evaluate("el=>el.open")
                    sync_api.expect(box).to_have_value("次の未送信の見本")
                    sync_api.expect(drawer.locator('[data-chat-send]')).to_be_disabled()
                    sync_api.expect(drawer.locator('[data-chat-progress]')).to_be_visible()
                    assert models == before_models and judges == before_judges
                    if design == "investigation":
                        assert card.evaluate("el=>getComputedStyle(el).display") == "grid"
                        # Verify the real card positions against the authored 192px minimum and
                        # 8px gap, not a hard-coded desktop column count tied to drawer width.
                        assert card.evaluate("""el => {
                            const cards=[...el.querySelectorAll(':scope > [data-chat-part]:not([data-chat-part="receipt"])')];
                            const xs=new Set(cards.map(card=>Math.round(card.getBoundingClientRect().x)));
                            const expected=Math.min(cards.length, Math.max(1, Math.floor((el.clientWidth+8)/200)));
                            return cards.length===3 && xs.size===expected &&
                                cards.every(card=>card.getBoundingClientRect().right<=el.getBoundingClientRect().right+1);
                        }""")
                        sync_api.expect(drawer.locator('[data-chat-verdict="no"]')).to_have_count(2)
                    else:
                        assert card.evaluate("el=>getComputedStyle(el).display") == "contents"
                citation.locator('summary').click()
                assert citation.evaluate("el=>el.open")
                page.evaluate("window.holdResearch=false; window.releaseResearch()")
                sync_api.expect(drawer.get_by_text('Fixture supplementary', exact=True)).to_have_count(2)
                assert models == before_models and judges == before_judges
                sync_api.expect(box).to_have_value("次の未送信の見本")
                assert citation.evaluate("el=>el.open")
                drawer.locator("#chat-design-choice").select_option("standard")
                # A new constrained memory hint keeps the conservative one-shot trial.
                page.evaluate("""() => {window.failLite=false; window.modelEvents=[];
                    Object.defineProperty(navigator,'deviceMemory',{value:2,configurable:true});}""")
                page.once("dialog", lambda dialog: (consent.append(dialog.message), dialog.accept()))
                box.fill('/ask --lite 短い質問'); box.press('Enter')
                sync_api.expect(drawer.get_by_text("Lite answered", exact=True)).to_have_count(2)
                assert "判定モデルも解放します" in consent[1]
                assert page.evaluate("window.judgeCloses") == 1
                assert page.evaluate("window.modelEvents") == ["exit:normal", "load:lite", "exit:lite"]
            finally:
                browser.close()


def test_chat_lite_prompt_and_receipt_never_use_grounding(monkeypatch):
    def reject(*args, **kwargs):
        raise AssertionError("lite must not ground or route")
    monkeypatch.setattr(CHAT, "grounding", reject)
    monkeypatch.setattr(CHAT, "ask_route", reject)
    monkeypatch.setitem(CHAT._STATE, "calls", [{"ok": True, "call": "OLD"}])
    monkeypatch.setitem(CHAT._STATE, "route", {"offered": ["OLD"]})
    messages = json.loads(CHAT.ask_messages("/ask --lite 短い質問", lite=True))
    assert messages == [{"role": "system", "content": CHAT.WORDS["ask_lite_system"]},
                        {"role": "user", "content": "短い質問"}]
    assert CHAT._STATE["route"] is None and not CHAT._STATE["calls"]
    with pytest.raises(ValueError, match="256"):
        CHAT.ask_messages("/ask --lite " + "あ"*100, lite=True)
    result = CHAT.ask_html("短い回答", 4, 1.0, lite=True)
    assert CHAT.RUNTIME["lite"].rsplit("/", 1)[-1] in result
    assert CHAT.RUNTIME["model"].rsplit("/", 1)[-1] not in result and "OLD" not in result
    assert "根拠取得・道具呼出なし" in result
    for key in ("model", "lite"):                                  # 📌 both GGUFs come from a fixed upstream revision (#1049)
        assert re.fullmatch(r"https://huggingface\.co/[^/]+/[^/]+/resolve/[0-9a-f]{40}/.+\.gguf", CHAT.RUNTIME[key]), key


def test_chat_toon_questions_use_current_handbook_and_named_recorded_files(monkeypatch):
    for key, value in {'route': None, 'calls': [], 'toon_sources': []}.items():
        monkeypatch.setitem(CHAT._STATE, key, value)
    assert PAGES.chat_sources()['toon-guide.md'] == CHAT.toon_guide_text((ROOT / 'docs/site.md').read_text(encoding='utf-8'))
    fetched = []
    def read(url):
        fetched.append(url)
        return _chat_fetch(url)
    for lite in (False, True):
        say = lambda question: json.loads(CHAT.ask_messages('/ask ' + question, CHAT_INDEX, read, lite=lite))[0]['content']
        assert 'labels[3]: 4月,5月,6月' in say('TOONの配列の書き方は？')
        scoped = say('TOONのchecklistのitemsのnoteは必須？')
        assert 'checklist / └ `items`' in scoped and '任意: `note`、`url`' in scoped and 'ui-mock' not in scoped
        assert 'note: 任意（必須ではない）' in scoped
        assert '手引きで確認できた項目分類' not in say('TOONのnoteは必須？')
        card = say('TOON diagram layout cards nodes noteは必須？')
        assert 'layout: cards' in card and 'note: 任意（必須ではない）' in card
        assert '手引きで確認できた項目分類' not in say('TOON diagram nodes noteは必須？')
        # Actual lightweight Qwen contradicted this row. Keep the observed classification visible;
        # model prose must never masquerade as the source and is closed by default for a classified field.
        say('TOONのchecklistのitemsのnoteは必須？')
        contradicted = CHAT.ask_html('チェックリストのitemsのnoteは必須です。', 16, 10, lite=lite)
        assert 'note: 任意（必須ではない）' in contradicted
        assert '<details data-chat-sources open>' in contradicted and '<details><summary>' in contradicted
        assert contradicted.index('data-chat-sources') < contradicted.index('<details><summary>')
        assert contradicted.index('note: 任意（必須ではない）') < contradicted.index('チェックリストのitemsのnoteは必須です。')
        graph = say('TOON graphのfont_sizeは？')
        assert '`font_size`（1〜128 px、省略時 12' in graph and '必須: `nodes`・`edges`' in graph
        assert 'ui-mock / `bubble` | 必須: `text`' in say('TOONのui-mock bubbleは？')
        assert CHAT._toon_column_fields('`label`・`state`（`done`・`todo`）') == {'label', 'state'}
        assert not CHAT._toon_column_fields('`label` または `icon`')
        assert not fetched and CHAT.ask_tools(CHAT_INDEX, read) == '[]'
        assert json.loads(CHAT.ask_nli_hypotheses('/ask TOONの配列', read))['hypotheses'] == {}
        assert '書き方の手引き' in CHAT.ask_html('回答', 3, 1, lite=lite)
        index_only = say('TaxOntOyのTOONファイルはどこ？')
        assert '本文未読' in index_only and 'otl-relations.toon' in index_only and not fetched
        inspected = say('TaxOntOy/otl-relations.toonのschemaは？')
        assert 'schema' in inspected and 'TaxOntOy/otl-relations.toon' in inspected
        assert len(fetched) == 1 and 'TaxOntOy/' in fetched[0] and fetched[0].endswith('/otl-relations.toon')
        assert CHAT_INDEX['commits']['TaxOntOy'] in CHAT.ask_html('回答', 3, 1, lite=lite)
        fetched.clear()
        assert '索引未取得' in json.loads(CHAT.ask_messages('/ask TOONファイルはどこ？', {}, read, lite=lite))[0]['content']
        assert not fetched
        assert '0件。本文未読' in say('TaxOntOy/not-found.toonの内容') and not fetched
        for qualified_miss in ('TaxOntOy/missing/otl-relations.toon', 'WrongRepo/otl-relations.toon',
                               'old-TaxOntOy/otl-relations.toon', 'TaxOntOy/otl-relations.toon.bak',
                               'TaxOntOy/資料/otl-relations.toon', 'TaxOntOy/資料otl-relations.toon',
                               'WrongRepo/with space otl-relations.toon'):
            assert '0件。本文未読' in say(qualified_miss + 'のschemaは？'), qualified_miss
            assert not fetched and not CHAT._STATE['toon_sources'], qualified_miss
        assert 'schema' in say('otl-relations.toonのschemaは？') and len(fetched) == 1
        fetched.clear()
        assert 'schema' in say('`TaxOntOy/otl-relations.toon` のschemaは？') and len(fetched) == 1
        assert 'TaxOntOy/otl-relations.toon' in say('教えてTaxOntOy/otl-relations.toonのschemaは？') and len(fetched) == 2
        fetched.clear()
        ambiguous = {**CHAT_INDEX, 'commits': {**CHAT_INDEX['commits'], 'Other': 'z' * 40},
                     'files': [*CHAT_INDEX['files'], ['Other', 'nested/otl-relations.toon', 42]]}
        result = json.loads(CHAT.ask_messages('/ask otl-relations.toonについて', ambiguous, read, lite=lite))[0]['content']
        assert '2件。本文未読' in result and not fetched
        # A qualified valid reference remains unique even when a different repository has the same basename.
        exact = json.loads(CHAT.ask_messages('/ask TaxOntOy/otl-relations.toonのschema', ambiguous, read, lite=lite))[0]['content']
        assert 'schema' in exact and len(fetched) == 1 and 'TaxOntOy/' in fetched[0]
        fetched.clear()
        assert '1件。本文未読' in say('TaxOntOy/otl-relations.toon と WrongRepo/otl-relations.toon') and not fetched

        bad = lambda url: 'a[2]: 1'
        broken = json.loads(CHAT.ask_messages('/ask TaxOntOy/otl-relations.toonの中身', CHAT_INDEX, bad, lite=lite))[0]['content']
        assert 'TOON として読めない' in broken
        big = {**CHAT_INDEX, 'files': [['TaxOntOy', 'otl-relations.toon', 65_537]]}
        assert '本文を読んでいない' in json.loads(CHAT.ask_messages('/ask TaxOntOy/otl-relations.toon', big, read, lite=lite))[0]['content']
        assert not fetched
        oversize = lambda url: 'a: ' + 'x' * 65_537
        assert 'ValueError' in json.loads(CHAT.ask_messages('/ask TaxOntOy/otl-relations.toon', CHAT_INDEX, oversize, lite=lite))[0]['content']
    CHAT.ask_messages('/ask --lite 短い質問', {}, read, lite=True)
    assert '添付した資料' not in CHAT.ask_html('普通の回答', 3, 1, lite=True)


def test_chat_source_cards_keep_provenance_separate_and_escape_attributes(monkeypatch):
    class Sources(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tags = []
        def handle_starttag(self, tag, attrs):
            self.tags.append((tag, dict(attrs)))

    safe = 'https://github.com/myon-bioinformatics/fixture/blob/' + 'a' * 40 + '/source.toon'
    quoted = 'https://github.com/myon-bioinformatics/fixture/blob/a/quote"onclick="bad'
    sources = [('実資料 <img src=x onerror=bad>', safe), ('引用符', quoted),
               ('危険', 'javascript:bad'), ('偽ホスト', 'https://github.com.evil.test/')]
    monkeypatch.setitem(CHAT._STATE, 'route', {'source': 'toon_reference'})
    monkeypatch.setitem(CHAT._STATE, 'toon_excerpt', '資料抜粋')
    monkeypatch.setitem(CHAT._STATE, 'toon_sources', sources)
    output = CHAT.ask_html('モデルによる補足', 3, 1)
    parser = Sources()
    parser.feed(output)
    assert [(tag, attrs) for tag, attrs in parser.tags if tag == 'a'] == [('a', {'href': safe}), ('a', {'href': quoted})]
    assert ('details', {'data-chat-sources': None, 'open': None}) in parser.tags
    assert '2件' in output and '&lt;img' in output and not any(tag == 'img' for tag, _ in parser.tags)
    assert output.index('資料抜粋') < output.index('data-chat-sources') < output.index('モデルによる補足')
    assert [attrs['data-chat-part'] for tag, attrs in parser.tags if 'data-chat-part' in attrs] == [
        'evidence', 'sources', 'answer', 'receipt']
    monkeypatch.setitem(CHAT._STATE, 'toon_sources', [])
    assert 'data-chat-part="sources"' not in CHAT.ask_html('補足', 3, 1)
    assert not CHAT._toon_source_cards([]) and not CHAT._toon_source_cards(sources[2:])
    monkeypatch.setitem(CHAT._STATE, 'route', None)
    assert 'data-chat-sources' not in CHAT.ask_html('通常回答', 3, 1, lite=True)
    monkeypatch.setitem(CHAT._STATE, 'calls', [])
    plain = CHAT.ask_html('普通の回答', 3, 1, nli_skipped=False)
    assert re.findall(r'data-chat-part="([^"]+)"', plain) == ['answer', 'receipt']
    monkeypatch.setitem(CHAT._STATE, 'route', {'prob_source': 'nli', 'tool_family': 'github', 'offered': ['find']})
    checked = CHAT.ask_html('実際の回答', 3, 1)
    assert re.findall(r'data-chat-part="([^"]+)"', checked) == ['route', 'answer', 'receipt']
    assert '⚖️ NLI github' in checked and '実際の回答' in checked and 'data-chat-sources' not in checked


def test_chat_toon_provider_graph_uses_exact_component_field_and_pins(monkeypatch):
    data = PAGES.toon_contracts()
    assert CHAT.toon.parse_toon(PAGES.chat_sources()['toon-contracts.toon']) == data
    expected = {}
    for kind, (required, optional) in CHAT.aa._MOCK_PART_FIELDS.items():
        scope = 'ascii_artist/ui-mock/parts/' + kind
        expected.update({(scope, field): 'required' for field in required})
        expected.update({(scope, field): 'optional' for field in optional})
    import inspect
    for kind, factory in PAGES._rich()._dragowing().FIGURE_KINDS.items():
        expected.update({('DRAgoWing/' + kind, field): 'required' if param.default is param.empty else 'optional'
                         for field, param in inspect.signature(factory).parameters.items()})
    actual = {(r['scope'], r['field']): r['relation'] for r in data['fields']}
    assert len(actual) == len(data['fields']) and actual == expected
    for key, value in {'route': None, 'calls': [], 'toon_sources': []}.items():
        monkeypatch.setitem(CHAT._STATE, key, value)
    cases = (
        ('ascii_artist/ui-mock/parts/bubble', 'text', '必須'),
        ('ascii_artist/ui-mock/parts/input', 'text', '任意（必須ではない）'),
        ('ascii_artist/ui-mock/parts/field', 'note', '任意（必須ではない）'),
        ('ascii_artist/ui-mock/parts/field', 'label', '必須'),
        ('ascii_artist/ui-mock/parts/slider', 'value', '必須'),
        ('ascii_artist/ui-mock/parts/toggle', 'on', '任意（必須ではない）'),
        ('DRAgoWing/graph', 'nodes', '必須'),
        ('DRAgoWing/graph', 'font_size', '任意（必須ではない）'),
        ('DRAgoWing/pie', 'labels', '必須'),
        ('DRAgoWing/graph', 'edge_outline', '任意（必須ではない）'),
        ('DRAgoWing/bar', 'unknown_field', '不明'),
        ('ascii_artist/ui-mock/parts/bubble', 'unknown_field', '不明'),
    )
    for lite in (False, True):
        for scope, field, status in cases:
            q = f'TOON {scope} の {field} は必須？'
            prompt = json.loads(CHAT.ask_messages('/ask ' + q, {}, lite=lite))[0]['content']
            assert f'{scope}：{field}: {status}' in prompt
            out = CHAT.ask_html('誤ったモデルの補足', 2, 1, lite=lite)
            pin = data['providers'][scope.split('/')[0]]['commit']
            assert pin in out and '<details><summary>' in out
        for query in ('TOON textは必須？', 'TOON ui-mock bubble と input の textは必須？',
                      'TOON DRAgoWing graph と pie の labelsは必須？',
                      'TOON ui-mock bubble と ui-mock input の textは必須？'):
            assert CHAT._toon_contract_evidence(query) is None


def test_tools_shell_has_one_normalized_return_link():
    from html.parser import HTMLParser
    from urllib.parse import urljoin

    class Anchors(HTMLParser):
        def __init__(self):
            super().__init__()
            self.targets = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "a" and "href" in attrs:
                self.targets.append(urljoin("https://example.test/tools/index.html", attrs["href"]))

    page = PAGES.whole_screen(SITE)
    parser = Anchors()
    parser.feed(page)
    assert parser.targets.count("https://example.test/index.html#tools") == 1
    assert 'data-testid="portfolio-back"' not in page
    assert '<a class="ui-world-home" href="../index.html#tools"' in page


def test_tools_screen_hides_the_panel_of_a_closed_chrome_menu():
    """⚙ #836: the shared sheet lays .ui-world-tools .ui-world-panel out with display:flex, which also shows the panel of a
    closed <details>. The hosted 画面デザイン select then sat in a panel squeezed to its padding, clipped, until the menu opened."""
    page = PAGES.whole_screen(SITE)
    shared_css = (SITE / PAGES.SITE_CHROME_CSS_FILE).read_text(encoding='utf-8')
    hide = '#tools-chrome .ui-world-menu:not([open]) > .ui-world-panel{display:none}'
    flex = '.ui-world-tools .ui-world-panel{display:flex'
    assert f'<link rel="stylesheet" href="../{PAGES.SITE_CHROME_CSS_FILE}">' in page
    assert hide in page
    assert flex in shared_css   # 🎨 the shared sheet's display:flex is what shows a closed menu's panel; the id selector above wins over it


# ═══ 🐍 front page (scripts/front_page.py) ═══════════════════════════════════════════════════════════════════════
# The catalog rules and the four notations are Python; the browser only switches and filters.

def _front():
    spec = importlib.util.spec_from_file_location('front_page', ROOT / 'scripts/front_page.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _canonical_front_data():
    # Expected values come directly from the native source, not the page projection.
    return _front()._rich_markdown()._toon().parse_toon(
        (ROOT / 'docs/front-profile-projects.toon').read_text(encoding='utf-8'))


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text, self.links, self.units = [], [], []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'a' and 'href' in values:
            self.links.append(values['href'])
        if 'data-project' in values:
            self.units.append(values['data-project'])

    def handle_data(self, data):
        self.text.append(data)


def _read(fragment):
    parser = _Text()
    parser.feed(fragment)
    return ''.join(parser.text), parser.links, parser.units


def test_front_page_components_have_complete_tag_boundaries():
    """Every component can be rendered independently; user text is not a shell placeholder."""
    front = _front()

    class Boundary(HTMLParser):
        void = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}

        def __init__(self):
            super().__init__()
            self.stack, self.roots = [], []

        def handle_starttag(self, tag, attrs):
            if not self.stack:
                self.roots.append(tag)
            if tag not in self.void:
                self.stack.append(tag)

        def handle_endtag(self, tag):
            assert self.stack and self.stack.pop() == tag

    import pysaiyanweboo as ui
    assert front._link('https://example.test/?a=1&b=2', 'A < B') == (
        '<a href="https://example.test/?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">A &lt; B</a>')
    entries = {entry['id']: entry for kind, entry in front.site_layout(ROOT)[1] if kind == 'section'}   # 🗺️ the Page rows' headings
    sample = [{'title': 'A < B & @@TOPICS@@', 'href': './tools/#sample', 'emoji': '🧪', 'text': 'x & y'}]
    shelf = front.shelf_section_html(ui, 'tools', entries['tools'], sample)
    assert 'A &lt; B &amp; @@TOPICS@@' in shelf and 'x &amp; y' in shelf
    components = (
        ('head', front.head_html('body{color:red}', description='A & B <tools>')),
        ('header', front.header_html()),
        ('section', front.intro_section_html()),
        ('section', front.profile_section_html('<template id="profile-test"></template>', entries['profile'])),
        ('section', front.shelf_section_html(ui, 'projects', entries['projects'], sample, '<p class="more">More</p>\n')),
        ('section', front.shelf_section_html(ui, 'tools', entries['tools'], front.tool_consoles())),
    )
    for root, fragment in components:
        reader = Boundary()
        reader.feed(fragment)
        reader.close()
        assert reader.roots == [root]
        assert reader.stack == []
    tools = front.shelf_section_html(ui, 'tools', entries['tools'], front.tool_consoles())
    assert tools.count('<a class="ui-console"') == len(front.tool_consoles()) and tools.rstrip().endswith('</section>')
    assert '@@VIEWS:profile@@' in front.profile_section_html('<template>@@VIEWS:profile@@</template>', entries['profile'])


def test_front_page_catalog_shows_active_repositories_and_curation_cannot_override_them():
    front = _front()
    repo = lambda name, **more: {'name': name, 'url': f'https://github.com/myon-bioinformatics/{name}', **more}
    catalog = {'repos': [repo('Kept', description='From GitHub', topics=['python', 'cli']), repo('Legacy', archived=True, topics=['legacy-topic']),
                         repo('Future', description=None, readmeSummary='New README summary', topics=['future-topic']), repo('Bare')]}
    curated = [{'name': 'Kept', 'desc': 'Curated text', 'topics': ['curated-topic', 'python']},
               {'name': 'Removed-repository', 'desc': 'Stale entry'}]
    for url in ('https://example.com/stale', catalog['repos'][0]['url']):
        with pytest.raises(ValueError, match='Unsupported project curation fields: url'):
            front.project_catalog(catalog, [dict(curated[0], url=url)])
    with pytest.raises(ValueError, match='Duplicate project curation'):
        front.project_catalog(catalog, [curated[0], curated[0]])
    projects = {p['name']: p for p in front.project_catalog(catalog, curated)}
    assert list(projects) == ['Kept', 'Future', 'Bare']                                  # archived and stale curated entries never show
    assert projects['Kept'] == {'name': 'Kept', 'desc': 'Curated text', 'url': 'https://github.com/myon-bioinformatics/Kept',
                                'topics': ['curated-topic', 'python', 'cli'], 'archived': False}   # the catalog owns the URL
    assert projects['Future']['desc'] == 'New README summary'                            # a refreshed repository needs no curated card
    assert projects['Bare']['desc'] == 'Explore the source and README on GitHub.'
    assert [p['name'] for p in front.project_catalog(catalog, [])] == ['Kept', 'Future', 'Bare']   # no curation at all
    assert [p['name'] for p in front.project_catalog(catalog, [{'name': 'Bare'}, {'name': 'Kept'}])] == ['Bare', 'Kept', 'Future']   # 🧭 curation order first
    with pytest.raises(ValueError, match='Invalid repository catalog'):                  # a broken catalog fails the build
        front.project_catalog({}, curated)


def test_front_page_notations_carry_the_same_profile():
    front = _front()
    profile = _canonical_front_data()['profile']
    assert json.loads(_read(front.profile_html(profile, 'json'))[0]) == profile          # the JSON notation is the data itself
    for notation in ('web', 'xml', 'json', 'markdown'):
        assert profile['career'][0]['title'] in _read(front.profile_html(profile, notation))[0], notation
    views = front.views_html(profile)                                                     # 🎛️ one template per notation, nothing else
    assert re.findall(r'<template id="([^"]+)"', views) == [f'tpl-profile-{n}' for n in ('web', 'xml', 'json', 'markdown')]
    assert '<script' not in front.profile_html({**profile, 'about': '<script>alert(1)</script>'}, 'web')   # data is escaped


def test_the_front_page_is_three_pages_of_consoles_with_optional_search_and_information():
    """🎮 The front page is three pages of one manuscript (docs/site.md, ``---``): the profile, 🚀 a row of a console per active
    repository and 🧰 a row of a console per tool place. Search and original GIFs remain in compact disclosures;
    the weekly note links to the parent repository and the AI highlights are gone. No parallel card renderer or nested GIF tabs."""
    front = _front()
    text = SITE_READ('docs/site.md')
    pages = [part for part in re.split(r'^---$', text, flags=re.M)]
    assert len(pages) == 3 and '## 🧑‍💻 Profile' in pages[0] and pages[1].lstrip().startswith('## 📦 Projects') and pages[2].lstrip().startswith('## 🧰 Tools')
    page = (SITE / 'index.html').read_text(encoding='utf-8')
    assert re.findall(r'<section id="([^"]+)" class="container', page) == ['tools', 'projects', 'profile']
    catalog = [repo for repo in json.loads((ROOT / 'api/repos.json').read_text(encoding='utf-8'))['repos'] if not repo.get('archived')]
    shelf = lambda key: page[page.index(f'id="{key}-shelf"'):page.index('</ul></section>', page.index(f'id="{key}-shelf"'))]
    assert shelf('projects').count('<a class="ui-console"') == len(catalog)
    assert shelf('tools').count('<a class="ui-console"') == len(front.tool_consoles())
    assert '<span class="ui-console-screen">🧬</span>' in shelf('projects')                 # 📦 Projects' emoji
    assert 'ai-highlights' not in page and 'api.github.com/search' not in page
    for kept in ('id="project-search-input"', 'id="guide-demos"', 'id="weekly"', 'id="projects-data"'):
        assert kept in page, kept
    assert 'tag-btn' not in page and not hasattr(front, 'projects_html') and not hasattr(front, 'portal_cards')
    # 🌐 The repository filter's words have one source: project_filters() writes them, the page script only reads data-words.
    import html as _html
    words = json.loads(_html.unescape(re.search(r'<details id="project-filters" data-words="([^"]+)"', page)[1]))
    assert set(words) == {'en', 'ja'} and all(set(said) == {'all', 'search', 'count', 'none', 'clear'} for said in words.values())
    assert f'placeholder="{words["en"]["search"]}"' in page and f'<option value="">{words["en"]["all"]}</option>' in page
    assert all('{shown}' in said['count'] and '{total}' in said['count'] for said in words.values())
    leads = {word.split('{')[0].strip() for said in words.values() for word in said.values()} - {''}
    assert leads and not [lead for lead in leads if re.search('[\'"`]' + re.escape(lead), front.SCRIPT)]   # no copy as a JS literal


def test_front_page_offers_the_shared_colour_themes_and_embeds_no_unsafe_json():
    """⚙️ holds both: 🎨 the site's colours (the chrome's, so tools/ shares the choice) and 🎛️ this page's display mode; the header has neither."""
    from pswlib import theme as psw_theme
    front = _front()
    ui = pytest.importorskip('pysaiyanweboo')
    page = PAGES.render_front()['index.html'].decode('utf-8')
    settings = page[page.index('data-menu="settings"'):page.index('data-menu="spots"')]
    for name in psw_theme.theme_palettes():
        assert f'<option value="{name}">' in settings and f'body[data-ui-theme="{name}"]' in page, name
    assert set(front.MODES) == {'modern', 'xml-like', 'json', 'markdown', 'github-like'}
    mode_options = settings[settings.index('data-chrome-choice="mode"'):].split('</select>', 1)[0]
    assert re.findall(r'<option value="([a-z-]+)">', mode_options) == list(front.MODES)
    assert 'id="theme-select"' not in page and 'id="view-mode-select"' not in page
    # 🎨 #834: every chosen colour but Modern, GitHub-like included, drives the page's own colours (its light panels on the dark
    # terminal page left the card names at a contrast of 1.06)
    assert 'body[data-ui-theme-chosen]:not([data-ui-theme-chosen="modern"]) {' in page
    assert '[data-ui-theme-chosen="github-like"])' not in page
    page = front.document()
    data = page[page.index('id="page-data">') + len('id="page-data">'):]
    assert '<' not in data[:data.index('</script>')]                                     # nothing can close the script element early



# ── 📝 the front page's manuscript (docs/site.md): profile.json / projects.json are written from it ───────────────────
def test_public_json_is_written_from_the_manuscript():
    front = _front()
    source = _canonical_front_data()
    expected = {name: json.dumps(source[key], indent=2, ensure_ascii=False) + '\n'
                for name, key in (('profile.json', 'profile'), ('projects.json', 'projects'))}
    assert front.public_json(ROOT) == expected
    for name, text in expected.items():
        assert not (ROOT / name).exists(), f'{name} is generated, not a tracked source'
        assert (SITE / name).read_bytes() == text.encode('utf-8')
    intro = front.intro_section_html(ROOT)
    assert '📦 Projects' not in intro and 'projects[' not in intro                      # 👋 the intro shows only its own section
    assert '🧑‍💻 Profile' not in intro and 'currentFocus[' not in intro



def test_native_front_source_preserves_json_and_refuses_ambiguous_inputs(tmp_path):
    front = _front()
    codec = front._rich_markdown()._toon()
    (tmp_path / "docs").mkdir()
    main = tmp_path / front.MANUSCRIPT
    source = tmp_path / front.FRONT_DATA
    original_main = (ROOT / front.MANUSCRIPT).read_text(encoding="utf-8")
    original_native = (ROOT / front.FRONT_DATA).read_text(encoding="utf-8")
    main.write_text(original_main, encoding="utf-8")
    source.write_text(original_native, encoding="utf-8")
    assert front.public_json(tmp_path) == front.public_json(ROOT)
    value = codec.parse_toon(original_native)
    value["profile"]["headline"] = "変更 & quoted"
    source.write_text(codec.dump_toon(value), encoding="utf-8")
    assert json.loads(front.public_json(tmp_path)["profile.json"])["headline"] == "変更 & quoted"
    assert front.public_json(tmp_path)["projects.json"] == front.public_json(ROOT)["projects.json"]
    for mode in ("missing-key", "extra", "schema", "topic-not-array", "mixed", "one-reference", "escape", "missing-file"):
        main.write_text(original_main, encoding="utf-8")
        source.write_text(original_native, encoding="utf-8")
        value = codec.parse_toon(original_native)
        if mode == "missing-key":
            value.pop("projects")
        elif mode == "extra":
            value["extra"] = 1
        elif mode == "schema":
            value["schema"] = "wrong/1"
        elif mode == "topic-not-array":
            value["projects"][0]["topics"] = "not array"
        elif mode == "mixed":
            main.write_text(original_main.replace("projects_source: " + front.FRONT_DATA, "projects: []", 1), encoding="utf-8")
        elif mode == "one-reference":
            main.write_text(original_main.replace("profile_source:", "unknown_source:", 1), encoding="utf-8")
        elif mode == "escape":
            main.write_text(original_main.replace("profile_source: " + front.FRONT_DATA, "profile_source: ../bad.toon", 1), encoding="utf-8")
        else:
            source.unlink()
        if mode in ("missing-key", "extra", "schema", "topic-not-array"):
            source.write_text(codec.dump_toon(value), encoding="utf-8")
        with pytest.raises(ValueError):
            front.manuscript(tmp_path)


def test_native_front_curation_remains_in_graph_and_discovery():
    front = _front()
    native = front._rich_markdown()._toon().parse_toon((ROOT / front.FRONT_DATA).read_bytes())
    graph = front._rich_markdown()._toon().parse_toon((SITE / "docs/knowledge-graph.toon").read_bytes())
    catalog = json.loads((SITE / "docs/discovery.json").read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in graph["nodes"]}
    rows = {r["id"]: r for r in catalog["rows"]}
    for project in native["projects"]:
        ident = "Repository:" + project["name"]
        if "desc" in project:
            assert nodes[ident]["desc"] == project["desc"]
            if ident in rows:
                assert project["desc"] in rows[ident]["about"]
        expected = ["Keyword:" + t for t in dict.fromkeys(project.get("topics", []))]
        actual = [e["target"] for e in graph["edges"] if e["source"] == ident and e["relation"] == "about"]
        assert actual[:len(expected)] == expected
        if ident in rows:
            assert [t["id"] for t in rows[ident]["topics"]][:len(expected)] == expected

def _manuscript_variant(name: str) -> tuple[str, list | None]:
    """📝 One named variant of the manuscript, from bare to full, and the curation it must publish (None: it must be refused)."""
    import random
    rich = _front()._rich_markdown()
    data = lambda rows: "## 📦 Projects\n\n" + rich.toon_fence('projects', [   # 🏷️ a table cell holds the topics, spaces between them
        {**row, 'topics': ' '.join(row['topics'])} if 'topics' in row else row for row in rows])
    profile = {'name': 'myon-bioinformatics', 'headline': 'h', 'about': 'a', 'motto': 'm',
               'links': {'github': 'https://github.com/myon-bioinformatics'},
               'skills': [{'category': 'Languages', 'items': [{'name': 'Python', 'level': 90}]}],
               'career': [{'year': '2020', 'title': 't', 'desc': 'd'}], 'currentFocus': ['focus']}
    person = "## 🧑‍💻 Profile\n\n" + rich.toon_fence('profile', profile)
    hello = "## 👋 Hello\n\nIntro prose.\n\n" + person
    if name.startswith('random-text-seed-'):                                            # 🎲 text with TOON's own delimiters in it
        pick = random.Random(int(name.rsplit('-', 1)[1]))
        pool = 'abcXYZ019 :,-"\'[]{}#|\\\t\n日本語　🧬'
        text = lambda size: ''.join(pick.choice(pool) for _ in range(size)).strip() or 'x'
        rows = [{'name': f'Repo{n}', 'desc': text(pick.randint(1, 120)),
                 'topics': [''.join(text(pick.randint(1, 12)).split()) for _ in range(pick.randint(0, 6))]} for n in range(pick.randint(1, 8))]
        return hello + data(rows), rows
    rows = {
        'bare-names': [{'name': 'Aoi'}, {'name': 'QueRyu'}],
        'no-curation': [],
        'japanese-and-delimiters': [{'name': 'Aoi', 'desc': '野球: "問い", 測る, 試す — 長期低迷から', 'topics': ['野球', 'a,b', '-c']}],
        'many-topics': [{'name': 'Aoi', 'desc': 'x', 'topics': [f'topic-{n:02d}' for n in range(32)]}],
        'long-description': [{'name': 'Aoi', 'desc': 'word ' * 400, 'topics': []}],
    }.get(name)
    if rows is not None:
        return hello + data(rows), rows
    one = data([{'name': 'Aoi'}])
    return {
        'heading-inside-a-fence': (hello + "```text\n## 📦 Projects is text here\n```\n\n" + one, [{'name': 'Aoi'}]),
        'intro-only': ("## 👋 Hello\n\nIntro prose.\n\n", None),
        'no-profile': ("## 👋 Hello\n\nIntro prose.\n\n" + one, None),
        'two-toon-blocks': (hello + one + "\n```toon\nother: 1\n```\n", None),
        'projects-written-twice': (hello + one + "\n" + one, None),
        'invalid-toon': (hello + "## 📦 Projects\n\n```toon\nprojects[2]:\n  - name: a\n```\n", None),
        'topic-not-text': (hello + "## 📦 Projects\n\n```toon\nprojects[1]{name,topics}:\n  a,3\n```\n", None),
    }[name]


MANUSCRIPT_VARIANTS = ('bare-names', 'no-curation', 'japanese-and-delimiters', 'many-topics', 'long-description',
                       'heading-inside-a-fence', *(f'random-text-seed-{n}' for n in range(8)),
                       'intro-only', 'no-profile', 'two-toon-blocks', 'projects-written-twice', 'invalid-toon', 'topic-not-text')


@pytest.mark.parametrize('variant', MANUSCRIPT_VARIANTS)
def test_manuscript_variants_publish_the_same_shape_or_are_refused(variant, tmp_path):
    """🎚️ A gradation of manuscripts: each valid one publishes its rows unchanged as projects.json and the page reads the same
    rows; each broken one stops the build instead of publishing a partial file."""
    front = _front()
    text, rows = _manuscript_variant(variant)
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs/site.md').write_text(text, encoding='utf-8')
    (tmp_path / 'docs/intro.ja.md').write_text((ROOT / 'docs/intro.ja.md').read_text(encoding='utf-8'), encoding='utf-8')
    if rows is None:
        with pytest.raises(ValueError):
            front.manuscript(tmp_path)
        return
    assert front.manuscript(tmp_path)['projects'] == rows
    assert json.loads(front.public_json(tmp_path)['projects.json']) == rows
    catalog = {'repos': [{'name': 'Aoi', 'url': 'https://github.com/x/Aoi', 'description': 'catalog text', 'topics': ['npb']}]}
    shown = front.project_catalog(catalog, front.manuscript(tmp_path)['projects'])
    curated = next((row for row in rows if row['name'] == 'Aoi'), {})
    assert shown == [{'name': 'Aoi', 'desc': curated.get('desc') or 'catalog text', 'url': 'https://github.com/x/Aoi',
                      'topics': list(dict.fromkeys([*curated.get('topics', []), 'npb'])), 'archived': False}]
    intro = front.intro_section_html(tmp_path)
    assert 'Intro prose.' in intro and not any(mark in intro for mark in ('language-toon', 'projects[', 'projects: []'))

def _shelf_variant(name: str) -> tuple[list, list] | None:
    """🧰 One named variant of the manuscript's 🧰 Tools rows (``tools``, ``names``), from as written to broken; None: refused."""
    import random
    written = _front().manuscript(ROOT)
    tools, names = [dict(row) for row in written['tools']], [dict(row) for row in written['names']]
    if name.startswith('random-text-seed-'):                                            # 🎲 names and texts with TOON's delimiters
        pick = random.Random(int(name.rsplit('-', 1)[1]))
        pool = 'abcXYZ019 :,-"\'[]{}#|\\日本語　🧬'
        text = lambda size: ''.join(pick.choice(pool) for _ in range(size)).strip() or 'x'
        for row in tools:
            row.update(title=f'🧪 {text(pick.randint(1, 24))}', text=text(pick.randint(1, 70)) if row['text'] else '',
                       text_en=text(pick.randint(1, 70)) if row['text_en'] else '')
        for row in names:
            row.update({code: text(pick.randint(1, 30)) for code in _front().LANGUAGES})
        return tools, names
    top = [row for row in tools if not row['in']]
    held = lambda card: [row for row in tools if row['in'] == card['id']]
    holder = next(card for card in top if held(card))                                   # the first card that holds others
    extra = {code: f'word-{code}' for code in _front().LANGUAGES}
    but = lambda tool, **change: [{**row, **change} if row['id'] == tool else row for row in tools]
    return {
        'as-written': (tools, names),
        'cards-reversed': ([row for card in reversed(top) for row in (card, *held(card))], names),
        # 📝 better-than-word has its own names row since #833, so start from the rows without it and add it back
        'translation-added': (tools, [row for row in names if row['tool'] != 'better-than-word'] + [{'tool': 'better-than-word', **extra}]),
        'no-translations': (tools, []),
        'unknown-tool': ([*tools, {**tools[-1], 'id': 'not-wired', 'from': ''}], names),
        'tool-missing': (tools[:-2] + tools[-1:], names),
        'tool-twice': ([*tools, tools[-1]], names),
        'held-before-its-card': ([*held(holder), *[row for row in tools if row['id'] != holder['id'] and row['in'] != holder['id']], holder], names),
        'name-for-no-tool': (tools, [*names, {'tool': 'nowhere', **extra}]),
        'name-twice': (tools, [*names, {'tool': 'motion', **extra}]),
        'page-without-manuscript': ([*tools, {**tools[-1], 'id': 'notes'}], names),
        'page-with-another-column': ([{**row, 'source': 'scripts/notes.py'} for row in tools], names),
        'app-from-nowhere': (but('motion', **{'from': ' '}), names),
        'holder-from-a-repository': (but('documents', **{'from': 'PySaiyanWeBoo'}), names),
    }[name]


SHELF_VARIANTS = ('as-written', 'cards-reversed', 'translation-added', 'no-translations',
                  *(f'random-text-seed-{n}' for n in range(6)))
SHELF_REFUSED = ('unknown-tool', 'tool-missing', 'tool-twice', 'held-before-its-card', 'name-for-no-tool', 'name-twice',
                 'page-without-manuscript', 'page-with-another-column', 'app-from-nowhere', 'holder-from-a-repository')


@pytest.mark.parametrize('variant', SHELF_VARIANTS + SHELF_REFUSED)
def test_tools_shelf_variants_place_the_cards_as_written_or_are_refused(variant, tmp_path):
    """🎚️ A gradation of 🧰 Tools rows in the manuscript: each valid one is the shelf in its written order, names, texts and
    translations (what builds each tool comes from WIRING, or its manuscript alone); each broken one stops the build."""
    front = _front()
    tools, names = _shelf_variant(variant)
    rich = front._rich_markdown()
    (tmp_path / 'docs').mkdir()
    profile = front.manuscript(ROOT)['profile']          # 🧑‍💻 every manuscript carries its Profile table
    (tmp_path / 'docs/site.md').write_text(
        "## 👋 Hello\n\nIntro prose.\n\n## 🧑‍💻 Profile\n\n" + rich.toon_fence('profile', profile) + "\n"
        + f"## 🧰 Tools\n\n```toon\n{rich._toon().dump_toon({'projects': [], 'tools': tools, 'names': names})}```\n",
        encoding='utf-8')
    if variant in SHELF_REFUSED:
        with pytest.raises(ValueError):
            front._shelf(front.manuscript(tmp_path))
        return
    shelf = front._shelf(front.manuscript(tmp_path))
    placed = [(tool['id'], card['id'] if tool is not card else '') for card in shelf for tool in (card, *card.get('with', ()))]
    assert placed == [(row['id'], row['in']) for row in tools]                     # 🧭 the written order and holders
    by_id = {tool['id']: tool for card in shelf for tool in (card, *card.get('with', ()))}
    wired = front.wiring({'tools': tools})
    for row in tools:
        tool = by_id[row['id']]
        assert tool['title'] == row['title'] and tool['text'].startswith(row['text'])
        assert {key: value for key, value in tool.items() if key not in {'title', 'text', 'text_en', 'words', 'with', 'id'}} \
            == {key: value for key, value in wired[row['id']].items() if key != 'words'}
        name = row['title'].partition(' ')[2]
        assert tool['words'][name] == next(([one[code] for code in front.LANGUAGES] for one in names if one['tool'] == row['id']), [name] * 10)
    if variant == 'as-written':
        assert [front._card(card) for card in shelf] == front.PORTAL


# ═══ 🧭 canonical data (docs/ssot.md) ═══════════════════════════════════════════════════════════════════════
# One owner per fact: api/repos.json (repository facts), docs/site.md (person and curation, published as
# profile.json / projects.json), services.json (endpoints). These are the relationships between them.

SERVICE_KINDS = {'external-profile', 'static-data', 'pages', 'mcp-stub'}


def canonical_data_errors(profile: dict, projects: list, catalog: dict, registry: dict) -> list[str]:
    errors = []
    repos = {repo['name']: repo for repo in catalog['repos']}
    services = registry.get('services') or {}
    for project in projects:
        repo = repos.get(project['name'])
        if repo is None:
            errors.append(f"projects.json references unknown repository: {project['name']}")
        unknown = set(project) - {'name', 'desc', 'topics', 'emoji'}
        if unknown:
            errors.append(f"unsupported project curation fields for {project['name']}: {', '.join(sorted(unknown))}")

    def url(*path):
        entry = services
        for key in path:
            entry = (entry or {}).get(key)
        return (entry or {}).get('url')

    for path in (('account', 'github'), ('portfolio', 'pages'), ('portfolio', 'profileData'),
                 ('portfolio', 'projectsData'), ('portfolio', 'repositoryCatalog')):
        if not url(*path):
            errors.append(f"services.json is missing required service URL: {'.'.join(path)}")
    if url('portfolio', 'repositoryCatalog') != 'https://myon-bioinformatics.github.io/api/repos.json':
        errors.append('portfolio.repositoryCatalog must point to the canonical repos.json endpoint')
    links = profile.get('links') or {}
    if links.get('portfolio') != url('portfolio', 'pages'):
        errors.append('profile.links.portfolio must match services.portfolio.pages.url')
    if links.get('github') != url('account', 'github'):
        errors.append('profile.links.github must match services.account.github.url')

    def check_entry(path, entry):
        if not isinstance(entry, dict):
            return
        if 'kind' in entry or 'url' in entry:
            if entry.get('kind') not in SERVICE_KINDS:
                errors.append(f"unknown service kind at {path}: {entry.get('kind')}")
            if not entry.get('url'):
                errors.append(f'missing URL at {path}')
            return
        for key, value in entry.items():
            check_entry(f'{path}.{key}', value)

    check_entry('services', services)
    for name, group in (services.get('projects') or {}).items():
        if not isinstance(group, dict):
            errors.append(f'invalid project service group at services.projects.{name}')
            continue
        repo = repos.get(name)
        if repo is None:
            errors.append(f'services.json references unknown repository: {name}')
            continue
        if not group:
            errors.append(f'empty project service group for {name}')
        seen_urls = set()
        repository_urls = {repo.get('url'), repo.get('pages')}
        for service_name, service in group.items():
            if not isinstance(service, dict):
                continue
            endpoint = service.get('url')
            if not endpoint:
                continue
            if endpoint in repository_urls or service_name == 'repository':
                errors.append(f'redundant repository endpoint for {name}.{service_name}')
            if endpoint in seen_urls:
                errors.append(f'duplicate project service URL for {name}.{service_name}')
            seen_urls.add(endpoint)
        prefix = f'https://myon-bioinformatics.github.io/{name}/'
        # 🧰 a tool built here from this repository lives at its feature route (TOOL_SOURCES), not at the repository's name
        built_here = tuple(f'https://myon-bioinformatics.github.io/tools/#{card["id"]}' for card in PAGES._front_module().portal_tools()
                           if card.get('build', {}).get('repository') == f'myon-bioinformatics/{name}')
        for service_name, service in group.items():
            if not isinstance(service, dict):
                errors.append(f'invalid service entry at services.projects.{name}.{service_name}')
            elif service.get('kind') in ('pages', 'mcp-stub') and service.get('url') and not service['url'].startswith((prefix, *built_here)):
                errors.append(f'{service_name} URL for {name} must be under {prefix}')
    return errors


def _canonical_data():
    native = _canonical_front_data()
    return [native['profile'], native['projects'],
            *(json.loads((ROOT / name).read_text(encoding='utf-8')) for name in ('api/repos.json', 'services.json'))]


def test_canonical_data_relationships_hold():
    assert canonical_data_errors(*_canonical_data()) == []


def test_canonical_data_check_reports_drift():
    profile, projects, catalog, registry = _canonical_data()
    name = next(iter(registry['services']['projects']))
    group = registry['services']['projects'][name]
    group['alias'] = dict(group['slides'])
    group['repository'] = {'kind': 'repository', 'url': next(repo['url'] for repo in catalog['repos'] if repo['name'] == name)}
    group['pages'] = {'kind': 'pages', 'url': 'https://example.test/elsewhere/'}
    projects = projects + [{'name': 'no-such-repository'}]
    existing = projects[0]['name']
    projects[0]['url'] = next(repo['url'] for repo in catalog['repos'] if repo['name'] == existing)
    registry['services']['portfolio']['broken'] = {'kind': 'unknown-kind', 'url': ''}
    errors = canonical_data_errors(profile, projects, catalog, registry)
    assert 'projects.json references unknown repository: no-such-repository' in errors
    assert f'unsupported project curation fields for {existing}: url' in errors
    assert f'pages URL for {name} must be under https://myon-bioinformatics.github.io/{name}/' in errors
    assert f'duplicate project service URL for {name}.alias' in errors
    assert f'redundant repository endpoint for {name}.repository' in errors
    assert 'unknown service kind at services.portfolio.broken: unknown-kind' in errors
    assert 'missing URL at services.portfolio.broken' in errors


# ═══ 📱 home screen ═══════════════════════════════════════════════════════════════════════════════════════
# A shortcut or home-screen icon of the portfolio opens index.html with its label and icon (manifest.webmanifest);
# a shortcut of a tool page opens that page. Every local link and asset of these pages resolves.

class PageParser(HTMLParser):
    """<title>, <link> attributes, named <meta> contents, ids, and every href/src of one page."""
    def __init__(self):
        super().__init__()
        self.title, self.links, self.metas, self.ids, self.refs, self._in_title = "", [], {}, set(), [], False
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.ids.update([values["id"]] if "id" in values else [])
        self.ids.update((values.get("data-routes") or "").split())           # 🖼️ the #sections a framed panel holds
        self.links += [values] if tag == "link" else []
        self.metas.update({values["name"]: values.get("content")} if tag == "meta" and "name" in values else {})
        self.refs += [(tag, key, values[key]) for key in ("href", "src") if values.get(key)]
        self._in_title = tag == "title"
    def handle_endtag(self, tag):
        self._in_title = False
    @classmethod
    def of(cls, text):
        parser = cls()
        parser.feed(text)
        return parser
    def handle_data(self, data):
        self.title += data if self._in_title else ""


def parse_page(path):
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def rel_links(page, rel):
    return [link for link in page.links if rel in (link.get("rel") or "").split()]


def png_size(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    return "{}x{}".format(*struct.unpack(">II", data[16:24]))


def home_manifest():
    return json.loads((SITE / "manifest.webmanifest").read_text(encoding="utf-8"))


def largest_icon(manifest):
    return max(manifest["icons"], key=lambda icon: int(icon["sizes"].split("x")[0]))


def test_home_screen_shortcut_opens_the_portfolio_with_its_label_and_real_icons():
    manifest = home_manifest()
    # 🏠 The icon opens index.html, the whole site is in scope, and it opens in the browser ("browser"), so the
    # other repositories' Pages it links to keep their back button.
    assert (manifest["id"], manifest["start_url"], manifest["scope"], manifest["display"]) == ("./", "./", "./", "browser")
    page = parse_page(SITE / "index.html")
    assert manifest["name"] == page.title
    assert manifest["description"] == json.loads((SITE / "profile.json").read_text(encoding="utf-8"))["headline"]
    assert len(manifest["short_name"]) <= 12                       # longer home-screen labels are cut off
    for icon in manifest["icons"]:
        assert icon["type"] == "image/png" and icon["sizes"] == png_size(SITE / icon["src"]), icon
    assert int(largest_icon(manifest)["sizes"].split("x")[0]) >= 144   # Chromium's smallest home-screen icon


def test_home_screen_index_head_matches_the_manifest():
    page, manifest = parse_page(SITE / "index.html"), home_manifest()
    assert [link["href"] for link in rel_links(page, "manifest")] == ["./manifest.webmanifest"]
    largest = largest_icon(manifest)
    [touch] = rel_links(page, "apple-touch-icon")                  # 🍎 iOS: icon and label come from the page itself
    assert (touch["href"], touch["sizes"]) == ("./" + largest["src"], largest["sizes"])
    assert page.metas["apple-mobile-web-app-title"] == page.metas["application-name"] == manifest["short_name"]
    for icon in rel_links(page, "icon"):
        assert (SITE / icon["href"]).is_file(), icon
        assert icon.get("type") != "image/png" or icon["sizes"] == png_size(SITE / icon["href"]), icon


def test_both_pages_carry_share_and_theme_meta():
    # 📱 #621: SNS share cards and the mobile browser chrome colour, on the front page and the Tools screen alike.
    for name in ("index.html", PAGES.SHELL_PAGE):
        page = (SITE / name).read_text(encoding="utf-8")
        assert page.count('name="theme-color"') == 2, name
        assert 'content="#ffffff" media="(prefers-color-scheme: light)"' in page, name
        assert 'content="#0b0b0c" media="(prefers-color-scheme: dark)"' in page, name
        assert 'property="og:title"' in page and 'property="og:description"' in page, name
        assert 'property="og:image" content="https://myon-bioinformatics.github.io/assets/brand/myon-profile-icon.png"' in page, name
        assert 'name="twitter:card" content="summary"' in page, name
    # 🔗 #735 C: each page names its own published address once, as canonical and og:url.
    for name, url in (("index.html", "https://myon-bioinformatics.github.io/"), (PAGES.SHELL_PAGE, "https://myon-bioinformatics.github.io/tools/")):
        page = (SITE / name).read_text(encoding="utf-8")
        assert page.count('rel="canonical"') == 1 and f'<link rel="canonical" href="{url}">' in page, name
        assert f'<meta property="og:url" content="{url}">' in page, name


def test_home_screen_tool_page_shortcuts_open_that_page_and_show_an_icon():
    for name in (PAGES.SHELL_PAGE,):
        page = parse_page(SITE / name)
        # 🔗 With the portfolio manifest linked, Android would open index.html instead of this page.
        assert not rel_links(page, "manifest"), name
        label = page.metas["apple-mobile-web-app-title"]         # 🏷️ the <title> would be cut off under the icon
        assert label == page.metas["application-name"] and len(label) <= 12, (name, label)
        for rel in ("icon", "apple-touch-icon"):
            [icon] = rel_links(page, rel)
            png_size((SITE / name).parent / icon["href"])


def test_home_screen_every_local_link_and_asset_resolves():
    import base64
    import binascii
    from urllib.parse import unquote_to_bytes
    from xml.etree import ElementTree as ET

    # The generated site is immutable during this check; keep only fragment IDs for targets.
    pages = {name: parse_page(SITE / name) for name in ("index.html", PAGES.SHELL_PAGE)}
    ids_by_path = {(SITE / name).resolve(): page.ids for name, page in pages.items()}

    def check_reference(name, tag, attribute, ref):
        url = urlparse(ref)
        if url.scheme == "data":
            # An SVG is embedded as an image, never as an active document or link: DRAgoWing's as readable text
            # (``svg_data_uri``), 🎨 the studio's as Base64.
            header, _, payload = ref.partition(",")
            assert (tag, attribute) == ("img", "src") and header in ("data:image/svg+xml", "data:image/svg+xml;base64"), (name, tag, attribute, header)
            if header.endswith(";base64"):
                drawn = base64.b64decode(payload, validate=True)
            else:
                assert not set('"\'<>&#') & set(payload), (name, header)        # nothing that ends the attribute or the address
                drawn = unquote_to_bytes(payload)
            assert ET.fromstring(drawn).tag == "{http://www.w3.org/2000/svg}svg"
            return
        if url.scheme:                                            # 🌐 other sites
            assert url.scheme == "https", (name, ref)
            return
        base = SITE if url.path.startswith("/") else (SITE / name).parent
        target = (base / url.path.lstrip("/")).resolve() if url.path else SITE / name
        target = target / "index.html" if target.is_dir() else target
        assert target.is_file(), (name, ref)
        if url.fragment and target.suffix == ".html":
            key = target.resolve()
            if key not in ids_by_path:
                ids_by_path[key] = parse_page(target).ids
            assert url.fragment.partition('?')[0] in ids_by_path[key], (name, ref)   # ✏️ #view?edit=page

    for name, page in pages.items():
        for tag, attribute, ref in page.refs:
            check_reference(name, tag, attribute, ref)

    prefix = "data:image/svg+xml;base64,"
    svg = prefix + base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"/>').decode()
    for markup in (f'<a href="{svg}">link</a>', f'<script src="{svg}"></script>',
                   '<img src="data:text/html;base64,PGh0bWwvPg==">',
                   f'<img src="{prefix}not-base64">', f'<img src="{prefix}PGh0bWwvPg==">',
                   '<img src="data:image/svg+xml,%3Chtml/%3E">', '<img src="data:image/svg+xml,<svg/>">',
                   '<a href="http://example.test/">link</a>'):
        with pytest.raises((AssertionError, binascii.Error, ET.ParseError)):
            check_reference(PAGES.SHELL_PAGE, *PageParser.of(markup).refs[0])
    # A cached target still rejects missing fragments; missing paths are not hidden by the cache.
    for ref in ("#__missing_home_screen_fragment__", "__missing_home_screen_page__.html#missing"):
        with pytest.raises(AssertionError):
            check_reference(PAGES.SHELL_PAGE, "a", "href", ref)


def test_home_screen_in_chromium_with_a_gif():
    """Chromium reads the manifest, loads every icon, opens start_url, and a tool page keeps its own shortcut.

    The frames, with a sketch of the home-screen tiles, go to test-results/home-screen/home-screen-shortcut-<UTC>.gif.
    """
    from pswlib import gif as psw_gif
    from pswlib import page as psw_page
    sync_api = pytest.importorskip("playwright.sync_api")
    ui = pytest.importorskip("pysaiyanweboo")
    import base64
    from html import escape
    from btk import serve_static
    from btklib import gif_recorder

    load = """hrefs => Promise.all(hrefs.map(href => new Promise(done => { const image = new Image();
        image.onload = () => done(image.naturalWidth + "x" + image.naturalHeight); image.onerror = () => done("error"); image.src = href; })))"""
    with serve_static(SITE) as origin:
        base, manifest, frames = f"{origin}/", home_manifest(), []
        with sync_api.sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch(channel="chromium")
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f"Chromium is not installed: {exc}")
            page = browser.new_page(viewport={"width": 392, "height": 840}, is_mobile=True, has_touch=True)
            page.route("https://**", lambda route: route.abort())  # no external data or avatars
            page.goto(base + "index.html")
            cdp = page.context.new_cdp_session(page)
            read = cdp.send("Page.getAppManifest")
            assert read["errors"] == [] and read["url"] == base + "manifest.webmanifest"
            app = read["manifest"]
            assert (app["id"], app["startUrl"], app["scope"], app["name"]) == (base, base, base, manifest["name"])
            assert [icon["url"] for icon in app["icons"]] == [base + icon["src"] for icon in manifest["icons"]]
            assert json.loads(read["data"])["short_name"] == manifest["short_name"]
            # Chromium finds nothing missing. It only notes that this is a shortcut rather than an app window
            # ("browser" display, chosen above), and that a test context is incognito.
            reasons = {error["errorId"] for error in cdp.send("Page.getInstallabilityErrors")["installabilityErrors"]}
            assert reasons <= {"manifest-display-not-supported", "in-incognito"}, reasons
            head = page.evaluate("""() => [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"]')]
                .map(link => [link.href, link.sizes.value])""")
            # Icons load in a page of their own: with any route in place, Chromium refuses favicon.ico to new Image().
            probe = browser.new_page()
            probe.goto(base + "manifest.webmanifest")
            sizes = probe.evaluate(load, [base + icon["src"] for icon in manifest["icons"]] + [href for href, _ in head])
            assert sizes[:len(manifest["icons"])] == [icon["sizes"] for icon in manifest["icons"]]
            for (href, declared), actual in zip(head, sizes[len(manifest["icons"]):]):
                assert actual != "error" and (actual in declared.split() if declared else True), (href, declared, actual)
            frames.append((page.screenshot(), "🧬 index.html · manifest ✅ · icons " + " ".join(sizes)))

            # 📱 How the tiles look (a sketch: 64px icon, 80px label): the portfolio on iOS and Android, then each tool page.
            #    An icon served by another repository's Pages shows as 🌐; every label has to fit without "…".
            tiles = [("🍎 iOS", base + largest_icon(manifest)["src"], manifest["short_name"]),
                     ("🤖 Android", base + largest_icon(manifest)["src"], manifest["short_name"])]
            for name in (PAGES.SHELL_PAGE,):
                tool = parse_page(SITE / name)
                [touch] = rel_links(tool, "apple-touch-icon")
                local = not touch["href"].startswith("/")
                tiles.append(("📄 " + name.split("/")[1], base + str(Path(name).parent / touch["href"]) if local else None,
                              tool.metas["apple-mobile-web-app-title"]))
            tile_html = "".join(f'<figure><figcaption>{escape(kind)}</figcaption>'
                                + (f'<img src="{src}" alt="" width="64" height="64">' if src else '<b>🌐</b>')
                                + f'<span>{escape(label)}</span></figure>' for kind, src, label in tiles)
            page.set_content(psw_page.render_document(title="home screen", trusted_html=f"<main>{tile_html}</main>", css=(
                "main{display:flex;flex-wrap:wrap;gap:24px;padding:32px;background:#1e2a3a;min-height:100vh;align-content:flex-start;"
                "font-family:Meiryo,'メイリオ',sans-serif}"
                "figure{margin:0;width:80px;text-align:center;color:#fff;font-size:12px}figcaption{margin-bottom:8px;opacity:.8}"
                "img,b{border-radius:16px;display:block;margin:0 auto 8px;width:64px;height:64px}b{font-size:40px;line-height:64px;background:#2e3e52}"
                "span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}")))
            page.wait_for_function("() => [...document.images].every(image => image.complete && image.naturalWidth > 0)")
            cut = page.evaluate("() => [...document.querySelectorAll('figure span')].filter(s => s.scrollWidth > s.clientWidth).map(s => s.textContent)")
            assert cut == [], cut
            frames.append((page.screenshot(), "📱 tiles (sketch) · " + " · ".join(label for _, _, label in tiles)))

            page.goto(app["startUrl"])                               # 👆 tapping the shortcut
            assert page.title() == manifest["name"]
            frames.append((page.screenshot(), "👆 start_url → " + page.title()))

            probe.goto(base + "tools/")                              # 🧰 the one screen
            assert probe.context.new_cdp_session(probe).send("Page.getAppManifest")["url"] == ""   # its shortcut opens this page
            icons = probe.evaluate("""() => [...document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"]')].map(l => l.href)""")
            assert probe.evaluate(load, icons) == ["32x32", "170x170"]
            page.goto(base + "tools/")
            frames.append((page.screenshot(), "🧰 " + page.title() + " · no manifest · icons 32x32 170x170"))
            page.locator(".ui-chrome a.ui-world-home").click()
            page.wait_for_url(base + "index.html#tools")
            frames.append((page.screenshot(), "↩️ 🏠 → index.html#tools"))

            recorder = browser.new_page()
            recorder.set_content(psw_gif.gif_recorder_document())
            recorder.evaluate("o => { window.rec = new UiGif.Recorder(o); }", {"width": 392, "height": 840, "caption": 32})
            recorder.evaluate("items => rec.add(items)", [{"png": base64.b64encode(png).decode("ascii"), "caption": caption,
                                                           "ok": True, "delay": 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate("() => rec.encodeBase64({})")["gif"])
            browser.close()
    target = gif_recorder.gif_targets(ROOT / "test-results" / "home-screen", ["home-screen-shortcut"], run_details=["timestamp"])
    target["home-screen-shortcut"].write_bytes(gif)
    assert gif[:6] == b"GIF89a"


# ═══ 💬 chat ═══════════════════════════════════════════════════════════════════════════════════════════

def test_lab_ref_matches_published_source_for_both_ci_jobs():
    """Static and browser jobs test the exact source revision published by record_chat."""
    workflow = (ROOT / '.github/workflows/ci.yml').read_text()
    refs = re.findall(r'repository: myon-bioinformatics/MAKIMONO\n\s+ref: (\S+)\n\s+path: \.test-deps/MAKIMONO\n', workflow)
    assert re.fullmatch(r"[0-9a-f]{40}", CHAT.LAB_COMMIT)
    assert refs == [CHAT.LAB_COMMIT, CHAT.LAB_COMMIT], refs
    assert not re.findall(r'path: \.test-deps/makimono\n', workflow)                    # 🪄 no flow renderer to build in CI


CHAT = PAGES._chat()


def test_server_info_version_is_the_recorded_makimono_commit():
    """💬 The chat's MCP server reports the short commit recorded for the MAKIMONO repository, and '-' when it has none."""
    assert CHAT._server_info({'lab_commit': 'a1b2c3d4e5', 'commits': {'MAKIMONO': 'fffffff'}}) == {'name': 'myon-bioinformatics chat', 'version': 'a1b2c3d'}
    assert CHAT._server_info({'commits': {'MAKIMONO': 'fffffff'}})['version'] == '-'
    assert CHAT._server_info({'commits': {'mcp-toolcall-lab': 'a1b2c3d4e5'}})['version'] == '-'
    assert CHAT._server_info(None)['version'] == '-'


@pytest.mark.parametrize(('layout', 'preload'), [
    ('repository', 'foreign'), ('bundle', 'foreign'), ('bundle', 'same'), ('bundle', 'none'),
])
@pytest.mark.parametrize('provider_name', ['mcp_inprocess', 'xprobe'])
def test_chat_session_source_identity_in_fresh_python(tmp_path, layout, preload, provider_name):
    """A preloaded name cannot replace the selected provider; the actual Worker source bundle remains usable."""
    bundle = tmp_path / 'bundle'
    for name, source in PAGES.chat_sources().items():
        path = bundle / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding='utf-8')
    source = ROOT / 'scripts/chat.py' if layout == 'repository' else bundle / 'chat.py'
    provider_path = {'mcp_inprocess': 'tools/vendor/lab/mcp_inprocess.py', 'xprobe': 'vendor/xprobe.py'}[provider_name]
    provider = ROOT / provider_path if layout == 'repository' else bundle / f'{provider_name}.py'
    foreign = tmp_path / 'unrelated.py'
    foreign.write_text('unrelated = True\n', encoding='utf-8')
    code = '''
import importlib.util, sys
from pathlib import Path
bundle, source, provider, foreign = map(Path, sys.argv[1:5])
mode = sys.argv[5]
provider_name = sys.argv[6]
assert sys.flags.no_site
sys.path.insert(0, str(bundle))
if mode != 'none':
    path = foreign if mode == 'foreign' else provider
    spec = importlib.util.spec_from_file_location(provider_name, path)
    preloaded = importlib.util.module_from_spec(spec)
    sys.modules[provider_name] = preloaded
    spec.loader.exec_module(preloaded)
spec = importlib.util.spec_from_file_location('chat', source)
chat = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(chat)
except ImportError as exc:
    assert mode == 'foreign', str(exc)
    assert str(exc) == f'module name already bound to another source: {provider_name}'
    assert sys.modules[provider_name] is preloaded
    print('rejected')
else:
    assert mode != 'foreign'
    loaded = getattr(chat, provider_name)
    assert Path(loaded.__file__).resolve() == provider.resolve()
    if mode == 'same':
        assert loaded is preloaded
    chat._STATE['lab'] = False
    result = chat.mcp_rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                          'params': {'name': 'find', 'arguments': {}}},
                         {'files': [['Example', 'data.json', 10]], 'commits': {'Example': 'a' * 40}})['result']
    assert not result['isError'] and 'data.json' in result['content'][0]['text']
    print('accepted')
'''
    command = CHAT.cli_args.Command((sys.executable, '-S', '-c', code, str(bundle), str(source), str(provider), str(foreign), preload, provider_name))
    result = CHAT.cli_args.run_command(command, cwd=tmp_path, timeout=15, max_output_bytes=16_384)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ('rejected' if preload == 'foreign' else 'accepted')


CHAT_INDEX = {'schema': 'chat-index/1', 'owner': 'myon-bioinformatics',
              'commits': {'onto': 'a' * 40, 'Aoi': 'b' * 40, 'TaxOntOy': 'c' * 40, 'OnTautoLogy': 'd' * 40},
              'files': [['onto', 'docs/graph.json', 120], ['Aoi', 'cycles/c001/outputs/allocation.jsonl', 80],
                        ['Aoi', 'cycles/c003/units.jsonl', 40 * 1024 ** 2], ['TaxOntOy', 'package.json', 30],
                        ['TaxOntOy', 'otl-relations.toon', 64], ['OnTautoLogy', 'examples/concepts.jsonl', 900]],
              'scan_errors': {},
              'repos': {'onto': 'ONTO: an index linking ontology-related repositories', 'Aoi': 'Hypothesis-driven baseball analytics.',
                        'TaxOntOy': 'TaxOntOy: Taxonomy × Ontology', 'OnTautoLogy': 'Stdlib-only Python graphlib knowledge graph.'}}
CHAT_CONCEPTS = {'schema': 'ontautology-concepts/1',                    # 🧬 a small ledger in OnTautoLogy's shape (both entry forms)
                 'concepts': {'ギター': {'id': 'C001-guitar', 'elements': ['楽器', '弦楽器', '撥弦', 'フレット', '6弦標準']},
                              'ベース': ['楽器', '弦楽器', '撥弦', 'フレット', '4弦標準', '低音主体'],
                              'ウクレレ': ['楽器', '弦楽器', '撥弦', 'フレット', '4弦標準', '小型'],
                              'バイオリン': ['楽器', '弦楽器', '擦弦', '4弦標準', '弓で弾く'],
                              'マリオ': ['ゲームキャラクター', '帽子', '赤色', '兄'], 'ルイージ': ['ゲームキャラクター', '帽子', '緑色', '弟']},
                 'similar': [['ギター', 'ベース'], ['ギター', 'ウクレレ'], ['ギター', 'バイオリン'], ['マリオ', 'ルイージ']],
                 'names': {'ギター': ['英名:Guitar', '略称:ギタ'],      # 🎩 ties; 👻 is ルイージ's (同じ beats 代用), so マリオ's face is 🍄
                           'マリオ': ['英名:Mario', '主役シリーズ:スーパーマリオ', '絵文字略称/似たもの:🍄', '絵文字略称/代用:👻', '絵文字略称:🎩'],
                           'ルイージ': ['同音語:類似', '絵文字略称/同じ:👻', '絵文字略称:🎩', '別名:マリオ']},   # マリオ stays マリオ
                 'name_basis': {'絵文字略称': ['同じ', '代用', '似たもの']}}


def _concept_jsonl(*documents):
    return ''.join(json.dumps({'id': ident, 'document': doc}, ensure_ascii=False) + '\n'
                   for ident, doc in documents)


CHAT_RAW = {'onto/docs/graph.json': json.dumps({'schema': 'graph/1', 'nodes': [{'id': 'a'}, {'id': 'b'}], 'edges': [['a', 'b']]}),
            'OnTautoLogy/examples/concepts.jsonl': _concept_jsonl(('concepts-20261115', CHAT_CONCEPTS)),
            'Aoi/cycles/c001/outputs/allocation.jsonl': '{"team": "d", "z": -0.7}\n{"team": "s", "z": 0.2}\n',
            'TaxOntOy/otl-relations.toon': 'schema: taxontoy-relations/3\nconcepts:\n  narrower: hierarchy\n  similarTo: similarity\n'
                                           'edges[2]{from,to}:\n  a,b\n  b,c\n'}


def _chat_fetch(url):
    path = url.split('raw.githubusercontent.com/myon-bioinformatics/', 1)[1]
    name, _, rest = path.partition('/')
    return CHAT_RAW[f'{name}/{rest.split("/", 1)[1]}']


LAB_CHECKOUT = ROOT / '.test-deps' / 'MAKIMONO'     # 🔌 where CI checks the lab out (ci.yml pins the commit)
needs_lab = pytest.mark.skipif(not (LAB_CHECKOUT / '.git').exists(), reason='🔌 needs the MAKIMONO checkout CI makes in .test-deps')


def _lab_fetch(url):
    """🔌 The lab's code as record_chat copies it (lab/…); PokéAPI and MediaWiki answered from the lab's own fixtures."""
    if url.startswith('lab/'):
        return (LAB_CHECKOUT / url[4:]).read_text(encoding='utf-8')
    if url.startswith('https://pokeapi.co/api/v2/pokemon/'):
        if url.endswith('/ditto'):
            return (LAB_CHECKOUT / 'fixtures/pokeapi/ditto.json').read_text(encoding='utf-8')
        raise OSError(f'HTTP 404: {url}')
    if '.wikipedia.org/w/api.php?' in url:
        assert 'origin=%2A' in url                                           # 🌐 CORS for the page
        return (LAB_CHECKOUT / 'fixtures/wikipedia/exampleville_extract.json').read_text(encoding='utf-8')
    return _chat_fetch(url)


@pytest.fixture
def mcp_session(monkeypatch):
    """A new shared MCP session and optional readers, with no trace or route."""
    for key, value in {'lab': None, 'session': None, 'context': None, 'route': None, 'trace': [], 'calls': []}.items():
        monkeypatch.setitem(CHAT._STATE, key, value)


def test_chat_local_tools_use_shared_session_when_optional_lab_cannot_load(mcp_session, monkeypatch):
    """Missing readers leave local tools callable through the same protocol and argument checks."""
    monkeypatch.setitem(sys.modules, 'makimonolib.jev_router', None)
    fetched, ran = [], []

    def offline(url):
        fetched.append(url)
        raise OSError('offline')

    run = CHAT._run_tool

    def observe(name, arguments, index, fetch):
        ran.append((name, arguments))
        return run(name, arguments, index, fetch)

    monkeypatch.setattr(CHAT, '_run_tool', observe)
    rpc = lambda message: CHAT.mcp_rpc(message, CHAT_INDEX, offline)
    listed = rpc({'jsonrpc': '2.0', 'id': 101, 'method': 'tools/list'})['result']['tools']
    assert fetched and CHAT._STATE['lab'] is False
    assert type(CHAT._STATE['session']) is CHAT.mcp_inprocess.Session
    assert [tool['name'] for tool in listed] == ['find', 'show', 'onto']
    call = lambda arguments: rpc({'jsonrpc': '2.0', 'id': 102, 'method': 'tools/call',
                                 'params': {'name': 'find', 'arguments': arguments}})
    result = call({'kind': 'onto'})['result']
    assert not result['isError'] and 'docs/graph.json' in result['content'][0]['text']
    assert call({'words': 'not an array'})['error']['code'] == -32602
    assert ran == [('find', {'kind': 'onto'})]
    route = CHAT.ask_route('find the files', offline)
    assert route['offered'] == ['find', 'show', 'onto'] and route['fallback_reason'] == 'no_backend'
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, offline))] == route['offered']
    assert json.loads(CHAT.ask_call('find', '{"kind":"onto"}', CHAT_INDEX, offline))['ok']
    assert json.loads(CHAT.ask_nli_hypotheses('/ask --nli missing readers', offline)) == {'question': 'missing readers', 'hypotheses': None}
    assert '✅ 2 · ⚠️ 0 · ❌ 1' in CHAT.mcp_log()


def test_shared_python_room_setup_survives_an_unavailable_or_invalid_index(monkeypatch):
    for key in ('index', 'base', 'fetch'):
        monkeypatch.setitem(CHAT._STATE, key, None)
    monkeypatch.setattr(CHAT, '_fetch', lambda url: '{"files": [["Test", "record.json", 1]]}')
    assert CHAT.configure_url('https://site.test/index.json', 'https://site.test/') == '🔎 1 files'
    assert CHAT._STATE['index']['files'][0][0] == 'Test'
    monkeypatch.setattr(CHAT, '_fetch', lambda url: (_ for _ in ()).throw(OSError('offline')))
    assert CHAT.configure_url('https://site.test/index.json', 'https://site.test/') == '⏸ 索引なし'
    assert CHAT._STATE['index'] is None and CHAT._STATE['base'] == 'https://site.test/'


def test_chat_answers_every_command_from_the_fleets_modules():
    """💬 Each command is one Markdown reply built by markdown.py, ascii_artist or cli_args; /help lists them all."""
    say = lambda text: CHAT.respond(text, index={})
    assert all(f'`/{name}' in say('/help') for name in CHAT.COMMANDS)
    assert say('こんにちは') == say('/help')
    flow = say('/flow 入力, 履歴 > 圧縮 > 出力')
    assert '入力 + 履歴\n ↓\n圧縮' in flow and '```mermaid' in flow and 'S1 --> T0' in flow
    table = say('/table 道具,行数;markdown,7284')
    assert '| markdown | 7284 |' in table and '╭' in table
    assert '#   #' in say('/ascii HI') and '╭────╮' in say('/box hi')
    assert say('/box Format') == '```text\n╭────────╮\n│ Format │\n╰────────╯\n```'
    assert CHAT.reply_html('/BOX\t例えば\n<em>Format</em>') == (
        CHAT.aa.box_html('例えば\n<em>Format</em>')
    )
    assert CHAT.reply_html('/box') == CHAT.aa.box_html('💬')
    assert '🧭 見出し 1 · 🔗 リンク 1' in say('/md # A\n\n[x](https://example.com)')
    asked = CHAT.ask_html('<think>台帳を探す</think>**TaxOntOy**', 8, 2.0)        # 🤖 reasoning, when there is any, is quoted as 💭
    assert '<blockquote>' in asked and '💭 台帳を探す' in asked and '<strong>TaxOntOy</strong>' in asked and '4.0 tok/s' in asked
    html = CHAT.reply_html('/md <img src=x onerror=alert(1)> **b**')
    assert '<img' not in html and '&lt;img' in html and '<strong>b</strong>' in html


def test_chat_commands_come_from_their_manuscript():
    """💬 docs/site.md#💬 横断チャットのコマンド is the commands' manuscript: COMMANDS, TYPOS, the MCP tools, KINDS and WORDS are read
    from it, and a broken manuscript (no block, two blocks, a name written twice, no examples) is refused."""
    text = SITE_READ('docs/site.md#💬 横断チャットのコマンド')
    commands, typos, tools, kinds, aliases, words = CHAT.chat_manuscript(text)
    assert commands == CHAT.COMMANDS and typos == CHAT.TYPOS
    assert kinds == CHAT.KINDS and aliases == CHAT.KIND_ALIASES and words == CHAT.WORDS
    assert tools == CHAT.CHAT_TOOLS and list(tools) == ['find', 'show', 'onto']
    assert tools['find'][1]['kind']['enum'] == list(CHAT.KINDS) and tools['show'][2] == ['target']
    assert 'chat.md' in PAGES.chat_sources() and 'toon_format/__init__.py' in PAGES.chat_sources()
    for broken in ('# 💬\n', text + '\n' + text, text.replace('\n  here:', '\n  help:', 1),        # 🗺️ a name written twice: TOON refuses it
                   text.replace('examples[1]: /help', 'examples[1]: ""'),
                   text.replace('\n  onto:\n    does: ', '\n  find:\n    does: ', 1),
                   text.replace('\n      repo,string,', '\n      words,string,', 1),
                   text.replace('\n  lock,', '\n  onto,', 1),
                   text.replace(',ndjson\n', ',onto\n', 1),
                   text.replace(',ndjson\n', ',概念\n', 1),
                   text.replace('\n  here_unknown: ', '\n  help_heading: ', 1),
                   text.replace('help_does_column: すること', 'help_does_column: ""', 1),
                   text.replace('\n  here_unknown: ', '\n  here_unknown_en: ', 1),                    # 🌐 the English is in en
                   text.replace('\nen:\n', '\nen:\n  script_wram: Warm\n', 1),                        # 🌐 of a word there is
                   text.replace(': /find onto,', ': onto,', 1),                                # 📇 an example is its /name (#650)
                   text.replace('book: 🧷 OLNM', 'book: 🧷 OLMN', 1),                         # 📇 a book page_books names
                   text.replace('\n    chip: true', '\n    chip: false', 1)):
        assert broken != text
        with pytest.raises(ValueError):
            CHAT.chat_manuscript(broken)


def test_chat_manuscript_says_what_the_code_does():
    """💬 #650: the manuscript's descriptions match what chat.py and the page do, and the books and chips have one
    source (the manuscript) that chat.py and project_pages.py both read."""
    mcp, olnm = CHAT.COMMANDS['mcp'][2], CHAT.COMMANDS['olnm'][1]
    assert all(tool in mcp for tool in CHAT._TOOLS)                                         # 🔌 every tool the server may list
    assert {'ls', 'grep', 'like', 'show', 'calc', 'sections', 'net'} <= set(re.findall(r'[a-z]+', olnm))   # 🧷 every subcommand
    assert all(f'/{name}' in CHAT.WORDS['help_footnote'] for name in ('guess', 'guide'))
    assert all(f'/{name}' in CHAT.WORDS['page_description'] for name in ('guide', 'mcp', 'ask'))
    books = PAGES.chat_books()
    assert [book['label'] for book in books] == CHAT.WORDS['page_books'].split('、')
    assert sorted(step['command'] for book in books for step in book['runbook']['steps']) == sorted(
        [example for *_, examples, _, _ in CHAT.COMMANDS.values() for example in examples] + list(CHAT.TYPOS))
    chips = PAGES.chat_tool()['💬']['chat']['chips']
    assert chips == [(f'{icon} ' + re.match(r'/\S+(?:\s+--\S+)*', example)[0], example)
                     for icon, _, _, examples, _, chip in CHAT.COMMANDS.values() if chip for example in examples]
    assert [label.split(' ', 1)[1] for label, _ in chips] == ['/help', '/here']
    assert {example.split()[1] for example in CHAT.COMMANDS["ask"].examples if example.split()[1].startswith("--")} == {"--nli", "--no-nli", "--lite"}
    script = PAGES.CHAT_JS
    assert script.count('\\/ask') == 1 and 'const ASK = /^\\s*\\/ask' in script                     # 🤖 one /ask pattern in the page
    assert script.index('const plan = generateAnswer.plan()') < script.index('await judgeAsk(text,reply)')    # 🧠 no model fits: guard before the NLI judge, messages, or tools
    assert script.index('if(!plan.model)') < script.index('await judgeAsk(text,reply)')
    assert 'const compact = plan.n_ctx < 2048' in script
    assert 'const tools=compact ? null' in script
    assert 'compact ? 128 : 256' in script
    assert all('/' + name in CHAT.WORDS['script_ask_unavailable'] for name in ('guide', 'here'))
    assert '/find' not in CHAT.WORDS['script_ask_unavailable']
    assert '/find' in CHAT.WORDS['script_ask_fallback'] and 'https://github.com/myon-bioinformatics' in CHAT.WORDS['script_ask_fallback']
    assert '短縮文脈' in CHAT.WORDS['ask_compact_note']
    assert 'script_ask_context' not in script
    assert '軽量モデルが指定されていない' in CHAT.WORDS['script_ask_no_lite']
    assert 'words.script_ask_fallback' in script and 'words.script_ask_no_lite' in script
    assert 'liteMissing(error) || (!liteUrl && unknownMemory())' not in script
    assert '107 MB' in CHAT.COMMANDS['ask'][2] and '107 MB' in CHAT.WORDS['script_nli_loading']   # ⚖️ q8, not the fp32 size
    # ⚖️ #761: the judge is seen where /ask is — its size and when it runs in /help, beside the 🔥 offer, why it does not run with no
    # 🤖, and an --nli that Jev settled alone says the judge was not read
    assert all('107 MB' in text for text in (CHAT.WORDS['script_warm'], CHAT.WORDS['script_warm_en'], CHAT.WORDS['script_nli_unavailable'], CHAT.WORDS['ask_nli_skipped']))
    assert '--nli' in CHAT.COMMANDS['ask'][2] and '560 MB' in CHAT.COMMANDS['ask'][2] and 'words.script_nli_unavailable' in script
    assert 'return {skipped:true}' in script and 'nli_skipped:!!nli.skipped' in script
    assert CHAT.WORDS['ask_nli_skipped'] in CHAT.ask_html('答え', 3, 1.0, nli_skipped=True) and CHAT.WORDS['ask_nli_skipped'] not in CHAT.ask_html('答え', 3, 1.0)
    # 🌐 #761: what the chat says of itself has its English words (🔥 the offer, ⏳ 🐍 loading, 💤 asleep), none Japanese
    for name in ('script_warm', 'script_warm_frugal', 'script_python_loading', 'script_asleep',
                 'script_answer_running', 'script_command_running', 'script_generation_running', 'script_tool_running'):
        assert not re.search(r'[\u3040-\u30ff\u3400-\u9fff]', CHAT.WORDS[name + '_en']), name
    assert 'chat.warm({ask:offerText' in script and 'sayPython("script_python_loading", {busy: true})' in script
    assert 'autoWarmAllowed()' in script and 'saveWarm("pending")' in script
    assert '推論サーバーへ送信しません' in CHAT.WORDS['script_warm_privacy'] and 'CDN' in CHAT.WORDS['script_warm_privacy']
    assert 'MCP' in CHAT.WORDS['script_warm_privacy']
    for lang, cache, may_reload, reported in (
        ('', 'キャッシュ', '再取得する場合', 'ブラウザから分かる場合'),
        ('_en', 'cache', 'may be downloaded', 'browser reports'),
    ):
        assert cache in CHAT.WORDS['script_warm_privacy' + lang]
        assert may_reload in CHAT.WORDS['script_warm_privacy' + lang]
        assert reported in CHAT.WORDS['script_warm_next' + lang]

    assert '470 MB' not in CHAT.COMMANDS['ask'][2] + CHAT.WORDS['script_nli_loading'] + CHAT.WORDS['page_expect_ask']
    assert '107 MB' in CHAT.WORDS['page_expect_ask'] and '428 MB' not in CHAT.WORDS['page_expect_ask']   # ⚖️ the size that is read, not fp32's
    assert 'cfg.report' not in script


def test_chat_says_what_tool_is_open_beside_it():
    """📍 /here: the page tells what is open beside the chat with each message (its title, what it says of itself, its sections). The
    last told stays, /ask's system message carries it, and what the page tells is text: no markup, and only #links of the page."""
    place = {'name': 'gif', 'title': '🎞 GIF工房', 'about': ['画像を選ぶ → ▶ つくる → ⬇ 保存。', '<b>端末</b>の中だけで作る。'],
             'sections': [['えらぶ [1]', '#gif-part-1'], ['外へ', 'javascript:alert(1)']]}
    try:
        CHAT._STATE['place'] = None
        assert '分からない' in CHAT.respond('/here', index={}) and '道具が分からない' in CHAT.reply_html('/here', index={})
        told = CHAT.respond('/here', index={}, place=json.dumps(place, ensure_ascii=False))
        assert told.startswith('## 📍 🎞 GIF工房\n\n画像を選ぶ → ▶ つくる → ⬇ 保存。\n\nb 端末 /b の中だけで作る。\n\n🗒️ [えらぶ  1](#gif-part-1)\n\n'), told
        assert 'javascript' not in told and '<b>' not in CHAT.reply_html('/here', index={})
        assert CHAT.respond('/here', index={}) == told                                   # the last place told stays …
        system = json.loads(CHAT.ask_messages('/ask これの使い方は？', index={}))[0]['content']
        assert 'いま横で開いている道具（「これ」「この道具」はこれのこと）: 🎞 GIF工房 画像を選ぶ' in system and '- 見出し: えらぶ [1]' in system
        other = json.loads(CHAT.ask_messages('/ask これは？', index={}, place={'title': '📝 文書生成工房', 'about': []}))[0]['content']
        assert '📝 文書生成工房' in other and 'GIF工房' not in other                        # … until the page tells another
        fragment = '#part) [outside](https://example.test)'
        html = CHAT.reply_html('/here', index={}, place={'title': 'Fragment', 'sections': [['part', fragment], ['encoded', '#%E7%AB%A0']]})
        links = LinkParser()
        links.feed(html)
        assert links.links == [quote(fragment, safe='#%'), '#%E7%AB%A0']                # Markdown punctuation cannot create another link; encoded anchors stay encoded once
    finally:
        CHAT._STATE['place'] = None


def test_chat_typos_get_what_cli_args_suggests():
    """⌨️ A mistyped command, option or --kind gets "maybe you meant" from cli_args, shown as what to type."""
    assert '⌨️ もしかして `/flow`' in CHAT.respond('/flwo a > b', index={})
    assert '⌨️ もしかして `--kind`' in CHAT.respond('/find --kidn onto', index={})
    assert '⌨️ もしかして `--kind onto`' in CHAT.respond('/find --kind ont', index={})
    # 🔧 the parser reads the MCP tools' arguments: a tool with a list of words is parsed like a CLI, the rest read as written
    assert {name for name in CHAT.COMMANDS if CHAT._cli_args(name)} == {'find'}
    assert CHAT._parse(['find', 'a', 'b', '--repo', 'Aoi', '--kind', 'onto'])[0].words == ['a', 'b']
    assert not CHAT.respond('/show --kind x', index={}).startswith('❓')     # /show reads its rest as written


def test_chat_finds_and_shows_json_jsonl_and_toon_across_repositories():
    """🔎👀 /find (and plain words) search every recorded repository; /show reads the file at its commit into tables,
    a TOON file through Ironmate's parse_toon into the same tables as its JSON would make."""
    found = CHAT.respond('onto', index=CHAT_INDEX)
    assert 'docs/graph.json' in found and 'otl-relations.toon' in found and '/blob/' + 'a' * 40 in found
    assert CHAT.kinds_of('TaxOntOy', 'package.json') == ['onto', 'config'] and CHAT.kinds_of('Aoi', 'x/units.jsonl') == ['jsonl']
    assert [path for _, path, _ in CHAT.find(CHAT_INDEX, kind='jsonl')] == ['examples/concepts.jsonl', 'cycles/c003/units.jsonl', 'cycles/c001/outputs/allocation.jsonl']
    assert 'Aoi' in CHAT.respond('Aoi jsonl', index=CHAT_INDEX) and 'onto' not in CHAT.respond('/find --repo Aoi', index=CHAT_INDEX).split('|', 5)[-1]
    graph = CHAT.respond('/show onto/docs/graph.json', index=CHAT_INDEX, fetch=_chat_fetch)
    assert '🧬 nodes **2**' in graph and '🧬 edges **1**' in graph and '`schema`' in graph
    jsonl = CHAT.respond('/show Aoi/cycles/c001/outputs/allocation.jsonl', index=CHAT_INDEX, fetch=_chat_fetch)
    assert '🧾 行 **2**' in jsonl and '| team | z |' in jsonl
    toon = CHAT.respond('/show TaxOntOy/otl-relations.toon', index=CHAT_INDEX, fetch=_chat_fetch)
    as_json = CHAT.summarize('otl-relations.json', json.dumps(CHAT.toon.parse_toon(CHAT_RAW['TaxOntOy/otl-relations.toon'])))
    assert toon.endswith(as_json) and '🧬 edges **2**' in toon and '`concepts`' in toon
    assert CHAT.kinds_of('TaxOntOy', 'otl-relations.toon') == ['onto']
    assert CHAT.summarize('x.toon', 'a[2]: 1').startswith('⚠️ TOON として読めない')
    assert '🐘' in CHAT.respond('/show Aoi/cycles/c003/units.jsonl', index=CHAT_INDEX, fetch=lambda url: pytest.fail(url))
    assert '❓ 記録にない' in CHAT.respond('/show Aoi/nope.json', index=CHAT_INDEX)
    assert '⏸' in CHAT.respond('onto', index={}) and '⏸' in CHAT.respond('/mcp', index={})
    files = [['Fleet', 'deep/example.json', 10], ['Fleet', 'example.json', 20],
             ['Fleet', 'docs/EXAMPLE.JSON', 30], ['Other', 'example.json', 40],
             ['Fleet', 'data/例題[1].json', 50], ['Fleet', 'data/Straße.json', 60],
             ['Fleet', 'with space.json', 70], ['Fleet', 'data/line\nbreak.json', 80]]
    index = {'files': files}
    assert CHAT.find(index, ['FLEET', 'example']) == [tuple(files[i]) for i in (1, 0, 2)]
    assert CHAT.find(index, ['[1]'], repo='fLEEt', kind='data') == [tuple(files[4])]
    assert CHAT.find(index, ['例題']) == [tuple(files[4])]
    assert CHAT.find(index, ['.*']) == []
    assert CHAT.find(index, ['STRASSE']) == []  # /find preserves lower(), unlike JUnit's casefold().
    assert CHAT.find(index, ['straße']) == [tuple(files[5])]
    assert CHAT.find(index, [' ']) == [tuple(files[6])]
    assert CHAT.find(index, ['line\nbreak']) == [tuple(files[7])]
    assert CHAT.find(index, ['']) == CHAT.find(index)


def _native_epsilon_archive_fixture():
    records, originals, sections = [], {}, {}
    for name, history, paths in (("summaries", "272decf3f7d5604fc837423653681343ad6d5343", CHAT._EPS_SUMMARY_MEMBERS),
                                 ("posthoc", "7721120cb14e84f946577dffdd59569de28fd7fb", CHAT._EPS_POSTHOC_MEMBERS)):
        rows = []
        for ident, path in paths.items():
            value = {"member": ident, "signed": -0.0, "integral": 20.0, "large": 9007199254740993,
                     "control": {"pass": True}, "repeat_identical": True}
            raw = (json.dumps(value, ensure_ascii=False, indent=1, allow_nan=False) + "\n").encode()
            originals[ident] = raw
            row = {"id": ident.removeprefix("posthoc/") if name == "posthoc" else ident,
                   "path": path, "bytes": len(raw), "projection": CHAT.toon.project_typed_json(raw),
                   "markdown_sha256": hashlib.sha256(ident.encode()).hexdigest()}
            rows.append(row)
            records.append({**row, "id": ident})
        sections[name] = {"history_commit": history, "format": "json-indent-1-utf8-lf", "records": rows}
    archive = CHAT.toon.dump_toon({"schema": CHAT.EPS_ARCHIVE_SCHEMA_V2, **sections}).encode()
    return records, originals, archive


def test_chat_native_epsilon_archive_members_are_authoritative_and_exact(tmp_path):
    from scripts import discovery
    commit = "a" * 40
    records, originals, archive = _native_epsilon_archive_fixture()
    old = [(row["path"], row["bytes"]) for row in records]
    all_paths = {row["id"]: row["path"] for row in records}
    root = tmp_path / "root"
    (root / "api").mkdir(parents=True)
    (root / "api/repos.json").write_text('{"repos":[{"name":"Aoi"}]}', encoding="utf-8")
    expected_pdf = None
    for label, entries, payload in (
        ("old", old, archive),
        ("transition", old + [(CHAT.EPS_ARCHIVE_PATH, len(archive))], archive),
        ("final", [(CHAT.EPS_ARCHIVE_PATH, len(archive))], archive),
        ("duplicate", [(CHAT.EPS_ARCHIVE_PATH, len(archive))] * 2, archive),
        ("invalid", old + [(CHAT.EPS_ARCHIVE_PATH, len(archive))], archive[:-1]),
        ("size", [(CHAT.EPS_ARCHIVE_PATH, len(archive) + 1)], archive),
    ):
        calls = []
        def raw(repo, ref, path):
            assert repo == f"{PAGES.OWNER}/Aoi" and ref == commit
            calls.append(path)
            return DISCOVERY_TEST_REPORT if path == discovery.PDF_REPORT else payload
        out = tmp_path / label
        PAGES.record_chat(out, root, head=lambda repo: commit, raw=raw, tree=lambda repo, ref: (entries, False))
        index = json.loads((out / 'media/chat/index.json').read_text())
        assert index["files"] == [["Aoi", path, size] for path, size in entries]
        if expected_pdf is None:
            expected_pdf = index["pdf_discovery"]
        assert expected_pdf == index["pdf_discovery"]
        assert calls == ([discovery.PDF_REPORT] if label in ("old", "duplicate") else
                         [CHAT.EPS_ARCHIVE_PATH, discovery.PDF_REPORT])
        native = label in ("transition", "final")
        receipt = CHAT._eps_receipt(index)
        assert bool(receipt) == native
        assert bool(index.get("epsilon_archive_error")) == (label in ("duplicate", "invalid", "size"))
        hits = CHAT.find(index, ["epsilon-generality"], repo="Aoi")
        logical = [(name, path, size) for name, path, size in hits if "#" in path]
        if not native:
            assert not logical
            if label in ("old", "invalid"):
                assert all(("Aoi", path, size) in hits for path, size in old)
            continue
        assert len(logical) == 28
        assert all(path not in all_paths.values() for _, path, _ in hits)
        assert len(hits) == 29
        assert ' · TOON' in CHAT.find_reply(index, ["epsilon-generality"], repo="Aoi")
        for member in receipt["members"]:
            ident = member["id"]
            target = "Aoi/" + CHAT.EPS_ARCHIVE_PATH + "#" + ident
            fetches = []
            def fetch(url):
                fetches.append(url)
                return archive.decode()
            shown = CHAT.show_reply(index, target, fetch=fetch)
            expected = originals[ident]
            assert fetches == [CHAT._file_links(index, "Aoi", target.removeprefix("Aoi/"))["raw"]]
            assert shown.endswith(CHAT.summarize(all_paths[ident], expected.decode()))
            assert CHAT._read_eps_member(receipt, member, archive.decode()).encode() == expected
            fetches.clear()
            CHAT.show_reply(index, "Aoi/" + all_paths[ident], fetch=fetch)
            assert fetches == []
        for changed in (
            {**index, "owner": "other"},
            {**index, "commits": {"Aoi": "b" * 40}},
            {**index, "files": None},
            {**index, "files": [*index["files"], index["files"][-1]]},
            {**index, "epsilon_archive": {**receipt, "history_commit": "f" * 40}},
            {**index, "epsilon_archive": {**receipt, "bytes": CHAT.SHOW_MAX + 1}},
            {**index, "epsilon_archive": {**receipt, "members": [receipt["members"][0]] * 28}},
        ):
            assert CHAT._eps_receipt(changed) is None
        target = "Aoi/" + CHAT.EPS_ARCHIVE_PATH + "#" + receipt["members"][0]["id"]
        for bad in (archive[:-1].decode(), archive.decode() + " ", "x" * (CHAT.SHOW_MAX + 1)):
            assert CHAT._say('show_unreadable', error='ValueError', link=CHAT._file_links(index, "Aoi", target.removeprefix("Aoi/"))['blob']) == CHAT.show_reply(index, target, fetch=lambda url: bad)


def test_chat_native_epsilon_v2_sections_have_namespaced_exact_members(tmp_path):
    from copy import deepcopy
    from scripts import discovery
    commit = "a" * 40
    records, originals, v2 = _native_epsilon_archive_fixture()
    doc = CHAT.toon.parse_toon(v2)
    v1 = CHAT.toon.dump_toon({"schema": "aoi-epsilon-summary-archive/1", **doc["summaries"]}).encode()
    with pytest.raises(ValueError):
        CHAT.eps_archive_receipt(v1, commit, len(v1))
    first_members = [{"id": row["id"], "bytes": row["bytes"], "sha256": hashlib.sha256(originals[row["id"]]).hexdigest()}
                     for row in records[:18]]
    root = tmp_path / "root"
    (root / "api").mkdir(parents=True)
    (root / "api/repos.json").write_text('{"repos":[{"name":"Aoi"}]}', encoding="utf-8")
    all_paths = {**CHAT._EPS_SUMMARY_MEMBERS, **CHAT._EPS_POSTHOC_MEMBERS}
    old = [(r["path"], r["bytes"]) for r in records[18:]]
    pdf_receipt = None
    for label, archive, overlap in (("v1", v1, old), ("transition", v2, old), ("final", v2, [])):
        entries = [(CHAT.EPS_ARCHIVE_PATH, len(archive)), *overlap]
        calls = []
        def raw(repo, ref, path):
            assert repo == f"{PAGES.OWNER}/Aoi" and ref == commit
            calls.append(path)
            return DISCOVERY_TEST_REPORT if path == discovery.PDF_REPORT else archive
        out = tmp_path / label
        PAGES.record_chat(out, root, head=lambda repo: commit, raw=raw, tree=lambda repo, ref: (entries, False))
        index = json.loads((out / "media/chat/index.json").read_text())
        assert calls == [CHAT.EPS_ARCHIVE_PATH, discovery.PDF_REPORT]
        assert index["files"] == [["Aoi", p, size] for p, size in entries]
        assert bool(index.get("epsilon_archive_error")) == (label == "v1")
        if pdf_receipt is None:
            pdf_receipt = index["pdf_discovery"]
        assert index["pdf_discovery"] == pdf_receipt
        receipt = CHAT._eps_receipt(index)
        hits = CHAT.find(index, ["epsilon-generality"], repo="Aoi")
        virtual = [p for _, p, _ in hits if "#" in p]
        if label == "v1":
            assert receipt is None and not virtual
            assert all(("Aoi", p, size) in hits for p, size in old)
            assert CHAT._eps_member(index, "Aoi", CHAT.EPS_ARCHIVE_PATH + "#" + next(iter(CHAT._EPS_POSTHOC_MEMBERS))) == (None, None)
            continue
        assert receipt is not None and len(virtual) == 28
        assert receipt["schema"] == "chat-epsilon-archive/2"
        assert receipt["posthoc_history_commit"] == CHAT.EPS_POSTHOC_HISTORY
        assert not any(p in all_paths.values() for _, p, _ in hits)
        assert receipt["members"][:18] == first_members
        # A complete legacy receipt, even when otherwise internally plausible, is rejected.
        legacy = {k: v for k, v in receipt.items() if k != "posthoc_history_commit"}
        legacy.update(schema="chat-epsilon-archive/1", members=first_members, bytes=len(v1),
                      sha256=hashlib.sha256(v1).hexdigest())
        assert CHAT._eps_receipt({**index, "epsilon_archive": legacy,
                                  "files": [["Aoi", CHAT.EPS_ARCHIVE_PATH, len(v1)]]}) is None
        for member in receipt["members"]:
            ident = member["id"]
            path = CHAT.EPS_ARCHIVE_PATH + "#" + ident
            fetched = []
            def fetch(url):
                fetched.append(url)
                return archive.decode()
            text = CHAT.show_reply(index, "Aoi/" + path, fetch=fetch)
            assert fetched == [CHAT._file_links(index, "Aoi", path)["raw"]]
            expected = originals[ident]
            assert text.endswith(CHAT.summarize(all_paths[ident], expected.decode()))
            assert CHAT._read_eps_member(receipt, member, archive.decode()).encode() == expected
            fetched.clear()
            CHAT.show_reply(index, "Aoi/" + all_paths[ident], fetch=fetch)
            assert fetched == []
        for changes in ({"schema": "chat-epsilon-archive/1"}, {"posthoc_history_commit": "f" * 40},
                        {"members": receipt["members"][::-1]}, {"members": receipt["members"][:-1]}):
            assert CHAT._eps_receipt({**index, "epsilon_archive": {**receipt, **changes}}) is None
        member = receipt["members"][-1]
        with pytest.raises(ValueError):
            CHAT._read_eps_member(receipt, member, archive.decode() + " ")
    for mutate in (
        lambda d: d["posthoc"].update(history_commit="f" * 40),
        lambda d: d["posthoc"].update(format="other"),
        lambda d: d["posthoc"]["records"].pop(),
        lambda d: d["posthoc"]["records"].reverse(),
        lambda d: d["posthoc"]["records"].__setitem__(1, deepcopy(d["posthoc"]["records"][0])),
        lambda d: d["posthoc"]["records"][0].update(id="posthoc/../escape"),
        lambda d: d["posthoc"]["records"][0].update(path="../escape.json"),
        lambda d: d["posthoc"]["records"][0].update(bytes=1),
        lambda d: d["posthoc"]["records"][0].update(markdown_sha256="bad"),
        lambda d: d["posthoc"]["records"][0]["projection"].update(source_sha256="f" * 64),
    ):
        bad = deepcopy(doc)
        mutate(bad)
        payload = CHAT.toon.dump_toon(bad).encode()
        with pytest.raises(ValueError):
            CHAT.eps_archive_receipt(payload, commit, len(payload))


def test_chat_native_archive_default_urllib_read_is_bounded(monkeypatch):
    import urllib.request
    reads = []
    payload = b"x" * 20
    class Response(io.BytesIO):
        def read(self, n=-1):
            reads.append(n)
            return super().read(n)
    def fake_open(url, timeout):
        assert url == "https://example.test/pinned.toon" and timeout == 30
        return Response(payload)
    monkeypatch.setattr(urllib.request, "urlopen", fake_open)
    with pytest.raises(ValueError, match="archive response exceeds"):
        CHAT._fetch("https://example.test/pinned.toon", max_bytes=10)
    assert reads == [11]
    assert CHAT._fetch("https://example.test/pinned.toon", max_bytes=20) == "x" * 20
    assert reads == [11, 21]
    assert CHAT._fetch("https://example.test/pinned.toon") == "x" * 20
    assert reads == [11, 21, -1]
    bad = {"files": None}
    assert CHAT.find(bad) == []
    assert CHAT.find_reply(bad) == CHAT.WORDS["find_no_index"]
    assert CHAT.show_reply(bad, "Aoi/unknown", fetch=lambda url: pytest.fail("invalid index fetched")) == CHAT.WORDS["find_no_index"]


def test_chat_canonical_ledger_from_generated_room_without_site_packages(tmp_path):
    """The real published bundles keep OTL's strict reader available in a source-only Worker."""
    addresses = [name.removeprefix('tools/') for name in PAGES.chat_rooms()]
    sources = room_of(addresses)
    for name, source in sources.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding='utf-8')
    code = r"""
import json, sys
from pathlib import Path
assert sys.flags.no_site
sys.path.insert(0, str(Path.cwd()))
import chat
assert Path(chat.otl.__file__).resolve().parent == Path.cwd()
chat._STATE['lab'] = False
ledger = {'schema': chat.otl.CONCEPT_SCHEMA, 'concepts': {'食品': ['栄養']}}
raw = json.dumps({'id': 'one', 'document': ledger}, ensure_ascii=False) + '\n'
index = {'owner': chat.OWNER, 'commits': {'OnTautoLogy': 'd' * 40},
         'files': [['OnTautoLogy', 'examples/concepts.jsonl', len(raw.encode())]]}
fetch = lambda _: raw
assert chat.concepts(index, fetch)['concepts'] == ledger['concepts']
assert '栄養' in chat.respond('/onto 食品', index=index, fetch=fetch)
for bad in (raw + raw, raw + '{', raw.replace('"栄養"', '"\\ud800"')):
    assert chat.concepts(index, lambda _: bad) == {}, bad
print('source-room concept ledger passed')
"""
    result = CHAT.cli_args.run_command(CHAT.cli_args.Command((sys.executable, '-S', '-c', code)),
                                       cwd=tmp_path, timeout=15, max_output_bytes=16_384)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'source-room concept ledger passed'


def test_chat_canonical_ledger_uses_provider_once_and_ignores_old_paths(monkeypatch):
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    parse, view = CHAT.otl.parse_concept_corpora, CHAT.otl.concept_view
    requests, parsed, views = [], [], []

    def provider(text):
        parsed.append(text)
        return parse(text)

    def project(corpora):
        views.append(list(corpora))
        return view(corpora)

    def unexpected_path(*args):
        pytest.fail('chat must not write a temporary ledger or use the path reader')

    def fetch(url):
        requests.append(url)
        return _chat_fetch(url)

    monkeypatch.setattr(CHAT.otl, 'parse_concept_corpora', provider)
    monkeypatch.setattr(CHAT.otl, 'concept_view', project)
    monkeypatch.setattr(CHAT.otl, 'read_concept_corpora', unexpected_path)
    old = ['OnTautoLogy', 'examples/concepts-20261115.json', 900]
    unrelated = ['Other', 'examples/concepts.jsonl', 100]
    index = CHAT_INDEX | {'files': [old, unrelated, *CHAT_INDEX['files']]}
    corpus = CHAT.concepts(index, fetch)
    assert corpus['concepts'] == CHAT_CONCEPTS['concepts']
    assert corpus['sources'] == ['OnTautoLogy/examples/concepts.jsonl@ddddddd#concepts-20261115']
    assert CHAT.concepts(index, fetch) is corpus
    assert requests == ['https://raw.githubusercontent.com/myon-bioinformatics/OnTautoLogy/' +
                        'd' * 40 + '/examples/concepts.jsonl']
    assert len(parsed) == 1 and isinstance(parsed[0], str)
    assert views == [['concepts-20261115']]
    assert CHAT.concepts(index | {'files': [old, unrelated]}, fetch) == {}
    assert CHAT.concepts(index | {'files': [['OnTautoLogy', 'examples/concepts.jsonl', CHAT.SHOW_MAX + 1]]}, fetch) == {}
    assert len(requests) == 1
    changed = index | {'commits': index['commits'] | {'OnTautoLogy': 'e' * 40}}
    assert CHAT.concepts(changed, fetch)['sources'][0].endswith('@eeeeeee#concepts-20261115')
    assert len(requests) == len(parsed) == len(views) == 2


@pytest.mark.parametrize('bad', ['duplicate-id', 'duplicate-key', 'bad-schema', 'missing-concepts', 'invalid-json', 'overlap'])
def test_chat_canonical_ledger_rejects_invalid_second_row_without_partial_cache(bad, monkeypatch):
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    good = _concept_jsonl(('one', CHAT_CONCEPTS))
    second = {
        'duplicate-id': good,
        'overlap': _concept_jsonl(('two', CHAT_CONCEPTS)),
        'duplicate-key': '{"id":"two","id":"three","document":{}}\n',
        'bad-schema': _concept_jsonl(('two', {'schema': 'unrelated/1', 'concepts': {}})),
        'missing-concepts': _concept_jsonl(('two', {'schema': CHAT.otl.CONCEPT_SCHEMA})),
        'invalid-json': '{\n',
    }[bad]
    raw = [good + second]

    def fetch(_):
        return raw[0]

    assert CHAT.concepts(CHAT_INDEX, fetch) == {}
    assert CHAT._STATE['concepts'] is None
    raw[0] = good
    assert len(CHAT.concepts(CHAT_INDEX, fetch)['concepts']) == 6


def test_chat_public_ledger_preserves_all_85_concepts(monkeypatch):
    # Immutable provider fixture, checked out by the existing full CI job, not copied into Portfolio.
    ledger = ROOT / '.test-deps/OnTautoLogy/examples/concepts.jsonl'
    if not ledger.is_file():
        pytest.skip('requires the canonical OnTautoLogy #127 ledger checkout')
    pin = 'dab9c71f650c7a855dc2edaff54c41e4cc758013'
    monkeypatch.setitem(CHAT._STATE, 'concepts', None)
    monkeypatch.setitem(CHAT._STATE, 'guess', None)
    index = CHAT_INDEX | {'commits': CHAT_INDEX['commits'] | {'OnTautoLogy': pin},
                          'files': [['OnTautoLogy', 'examples/concepts.jsonl', ledger.stat().st_size]]}
    requests = []

    def fetch(url):
        requests.append(url)
        return ledger.read_text(encoding='utf-8')

    docs = CHAT.otl.read_concept_corpora(ledger)
    assert [len(doc['concepts']) for doc in docs.values()] == [43, 11, 31]
    corpus = CHAT.concepts(index, fetch)
    assert len(corpus['concepts']) == 85
    assert corpus['concepts'] == {name: body for doc in docs.values() for name, body in doc['concepts'].items()}
    assert corpus['similar'] == [pair for doc in docs.values() for pair in doc['similar']]
    assert corpus['names'] == {name: aliases for doc in docs.values() for name, aliases in doc.get('names', {}).items()}
    assert corpus['sources'] == [f'OnTautoLogy/examples/concepts.jsonl@{pin[:7]}#{ident}' for ident in docs]
    assert '🧬 **85** 概念' in CHAT.onto_reply('', index, fetch)
    for alias, name in [('Guitar', 'ギター'), ('human', '人間'), ('ramen', 'ラーメン'), ('🦅', '東北楽天ゴールデンイーグルス')]:
        reply = CHAT.onto_reply(alias, index, fetch)
        assert f'→ **{name}**' in reply, reply
    assert 'ギター' in ' '.join(CHAT.grounding('Guitar', index, fetch)['concepts'])
    assert 'Q1' in CHAT.guess_reply('', index, fetch)
    game, _ = CHAT._STATE['guess']
    assert set(game.candidates) == {name for name, body in corpus['concepts'].items()
                                     if (body.get('elements') if isinstance(body, dict) else body) is not None}
    assert len(requests) == 1 and requests[0].endswith(f'/{pin}/examples/concepts.jsonl')


def test_chat_onto_defines_concepts_and_looks_them_up_with_ontautology():
    """🧬 /onto: genus + differentia and the table against what is similar (OnTautoLogy's define_concepts), + for a reverse
    lookup (roundtrip_elements) with the element that would tell the rest apart, and "maybe" for a name the ledger lacks."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_chat_fetch)
    listing = say('/onto')
    assert '🧬 **6** 概念' in listing and 'ギター · ベース' in listing and 'OnTautoLogy/examples/concepts.jsonl@ddddddd#concepts-20261115' in listing
    guitar = say('/onto ギター')
    assert '### 🧬 ギター' in guitar and '**6弦標準** のもの' in guitar and '✅ これだけ' in guitar
    assert '| 🤝 ベース |' in guitar and '🔑 決め手（それだけで ギター）: 6弦標準' in guitar
    assert '⚠️ 3 つ（ウクレレ・ギター・ベース）' in say('/onto 撥弦 + フレット') and '`/onto 撥弦 + フレット + 4弦標準`' in say('/onto 撥弦 + フレット')
    assert '✅ **ギター** だけ' in say('/onto 撥弦 + 6弦標準')
    assert '⌨️ もしかして: `/onto バイオリン`' in say('/onto バイオリ') and '🫥' in say('/onto 楽器 + 赤色')
    assert '🏷 guitar → **ギター**' in say('/onto guitar') and '### 🧬 ギター' in say('/onto ギタ')      # 🏷 the ledger's names
    assert '### 🧬 🍄 マリオ' in say('/onto Mario') and '❓ 台帳にない' in say('/onto スーパーマリオ') and '❓' in say('/onto 類似')
    assert '→ **ルイージ**' in say('/onto 👻\ufe0f') and '### 🧬 👻 ルイージ' in say('/onto 👻')      # 🏷 絵文字略称, the strongest wins
    assert '🏷 👻 → **ルイージ**（同じ） · ほかに `/onto マリオ`（代用）' in say('/onto 👻')
    assert '🏷 **🎩** は 2 つ: `/onto マリオ` · `/onto ルイージ`' in say('/onto 🎩') and '### 🧬 🍄 マリオ' in say('/onto マリオ')
    assert '⏸' in CHAT.respond('/onto ギター', index={})


def test_chat_guess_finds_every_concept_by_yes_and_no():
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_chat_fetch)
    for target, body in CHAT_CONCEPTS['concepts'].items():
        elements = body['elements'] if isinstance(body, dict) else body
        reply = say('/guess')
        for _ in range(10):
            element = re.search(r'『\*\*(.+?)\*\*』', reply)
            if element is None:
                break
            reply = say('y' if element.group(1) in elements else 'n')
        face = {'マリオ': '🍄 ', 'ルイージ': '👻 '}.get(target, '')
        assert f'候補は **{face}{target}**' in reply and '🎯 それは' not in reply
        assert f'🎯 それは **{face}{target}**' in say('y')
    assert '🔎' in say('y')
    first = say('/guess')
    assert '❔' in say('?') and '`y`（はい）' in say('/guess maybe') and 'おしまい' in say('/guess stop')
    assert 'Q1' in first and '🔎' in say('n')


@pytest.mark.parametrize('final_answer', ['n', '?'])
def test_chat_guess_rejects_an_unknown_with_identical_features(final_answer):
    corpus = {'schema': CHAT_CONCEPTS['schema'], 'concepts': {'うどん': ['麺']},
              'broader': {'麺': ['食品']}, 'maybe': {'うどん': ['小麦']}}

    def fetch(_):
        return _concept_jsonl(('one', corpus))

    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=fetch)
    assert CHAT.concepts(CHAT_INDEX, fetch)['maybe'] == {'うどん': ['小麦']}
    assert '食品' in say('/guess')
    assert '麺' in say('?')
    prompt = say('y')
    assert '候補は **うどん**' in prompt and '🎯 それは' not in prompt
    assert '確認できなかった' in say(final_answer)
    assert '🔎' in say('y')


def test_chat_runs_olnm_to_list_read_and_calculate():
    """🧷 /olnm runs olnm.py itself: sections, search, "maybe you meant", a one-liner's definition and the calculator; running
    a one-liner stays in the terminal, with the one-line install."""
    say = lambda text: CHAT.respond(text, index={})
    first = say('/olnm')
    assert '🧷 **OLNM**' in first and '`git`' in first and 'OneLaunchNumerousModules/HEAD/olnm.py' in first
    assert 'uvtest' in say('/olnm like uvtets') and 'git push' in say('/olnm show gp') and 'git push' in say('/olnm gp')
    assert '= **42**' in say('/olnm calc 6 mul 7') and '⚠️ ZeroDivisionError' in say('/olnm calc 1/0')
    assert '🌿 gs' in say('/olnm ls git') and 'jsonf' in say('/olnm grep json')
    assert '❓ そのワンライナーはない' in say('/olnm show gpp') and 'gp' in say('/olnm show gpp')
    assert 'git push' in say('/olnm run gp') and '▶️ `olnm doctor` は端末で' in say('/olnm doctor')


def test_chat_ask_stands_on_readme_summaries_concepts_and_files():
    """🤖 /ask's system message carries what the question names: repositories (by name, capitals or summary words, with their
    README summary), the ledger's concepts (by name or 🏷 alias, as genus + differentia) and the recorded files — and stays short."""
    ask = lambda text: json.loads(CHAT.ask_messages(text, CHAT_INDEX, _chat_fetch))
    system, user = ask('/ask OTL と baseball の Guitar は？')
    assert user == {'role': 'user', 'content': 'OTL と baseball の Guitar は？'}
    content = system['content']
    assert ('関係しそうなリポジトリ（README の要約）:\n- OnTautoLogy（OTL）: Stdlib-only Python graphlib knowledge graph.\n'
            '- Aoi: Hypothesis-driven baseball analytics.\n- TaxOntOy（TOO）: TaxOntOy: Taxonomy × Ontology\n') in content   # OTL is in its file
    assert '- ギター: 弦楽器・楽器 のうち、6弦標準 のもの（似たもの: ウクレレ・バイオリン・ベース）' in content
    assert 'リポジトリ: Aoi, OnTautoLogy, onto, TaxOntOy' in content and '記録にあるファイル: TaxOntOy/otl-relations.toon' in content
    found = CHAT.grounding('マリオとルイージの違い、オントロジーの台帳はどこ？', CHAT_INDEX, _chat_fetch)
    assert found['concepts'] == ['🍄 マリオ: ゲームキャラクター・帽子 のうち、兄 のもの（似たもの: ルイージ）',
                                 '👻 ルイージ: ゲームキャラクター・帽子 のうち、弟 のもの（似たもの: マリオ）']
    assert [c.split(':')[0] for c in CHAT.grounding('🎩 って誰？', CHAT_INDEX, _chat_fetch)['concepts']] == ['🍄 マリオ', '👻 ルイージ']
    assert 'onto/docs/graph.json' in found['files'] and [r.split('（')[0].split(':')[0] for r in found['repos']] == ['TaxOntOy', 'onto']
    assert CHAT.query_terms('概念の台帳はどこ？') == (['の台帳はどこ'], 'onto')   # 🔎 the kinds' aliases are docs/site.md's, as the plain search reads them
    assert 'onto/docs/graph.json' in CHAT.grounding('概念の台帳はどこ？', CHAT_INDEX, _chat_fetch)['files']
    quiet = CHAT.grounding('MAIN の話', CHAT_INDEX, _chat_fetch)                 # AI is not in MAIN, nothing is named
    assert quiet['repos'] == [] and quiet['concepts'] == [] and quiet['files'] == []
    assert CHAT.abbr('PySaiyanWeBoo') == 'PSWB' and CHAT.abbr('Aoi') == '' and CHAT.abbr('CaChereCyCle') == 'CCCC'
    assert len(CHAT.ask_messages('/ask ' + ' '.join(['ギター マリオ ルイージ ベース OTL onto Aoi'] * 3), CHAT_INDEX, _chat_fetch)) < 2400
    assert 'リポジトリ' not in json.loads(CHAT.ask_messages('/ask', {}))[0]['content'].split('。')[-1]


@pytest.mark.parametrize(('errors', 'note'), [({}, ''), ({'Aoi': 'truncated_tree'}, '部分取得 1 件'),
                                            ({'Broken': 'unavailable'}, '取得不可 1 件'), (None, '取得範囲は未記録')])
def test_chat_empty_search_distinguishes_index_coverage(errors, note):
    index = {'commits': {} if errors == {'Broken': 'unavailable'} else {'Aoi': 'b' * 40}, 'files': []}
    if errors is not None:
        index['scan_errors'] = errors
    for query in ('/find never-matches', 'never-matches'):
        reply = CHAT.respond(query, index=index)
        assert '0 件（索引内）' in reply
        assert ('⚠️' in reply) is bool(note)
        assert note in reply
    assert '索引を記録していない' in CHAT.respond('/find', index={})


@needs_lab
def test_chat_mcp_server_speaks_json_rpc_with_the_labs_tools(mcp_session, monkeypatch):
    """🔌 The page's MCP server answers JSON-RPC 2.0 as the lab's /mcp does: initialize, the initialized notification (no reply),
    ping, tools/list (the lab's FastMCP Wikipedia catalog, its PokéAPI reader, this chat's find · show · onto) and tools/call — an
    unknown tool or arguments against the inputSchema are -32602 errors, a tool that fails is a result with isError."""
    lab = CHAT._lab(_lab_fetch)
    assert lab and CHAT.mcp_inprocess.__name__ == 'mcp_inprocess'
    shared_rpc, delegated = CHAT.mcp_inprocess.Session.rpc, []

    def observe(session, message):
        delegated.append(message)
        return shared_rpc(session, message)

    monkeypatch.setattr(CHAT.mcp_inprocess.Session, 'rpc', observe)
    rpc = lambda message: CHAT.mcp_rpc(message, CHAT_INDEX, _lab_fetch)
    init = rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                'params': {'protocolVersion': CHAT.mcp_inprocess.PROTOCOL, 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}}})
    assert init['result']['protocolVersion'] == CHAT.mcp_inprocess.PROTOCOL and init['result']['capabilities'] == {'tools': {'listChanged': False}}
    assert rpc('{"jsonrpc": "2.0", "method": "notifications/initialized"}') is None
    assert rpc({'jsonrpc': '2.0', 'id': 2, 'method': 'ping'})['result'] == {}
    listed = rpc({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/list'})['result']['tools']
    catalog = json.loads((LAB_CHECKOUT / 'deploy/wikipedia-mcp/catalog.generated.json').read_text(encoding='utf-8'))['tools']
    assert [t['name'] for t in listed] == [t['name'] for t in catalog] + ['fetch_pokemon', *['fetch_oembed', 'search_wikidata', 'fetch_wikidata_entity', 'search_uniprot', 'fetch_github_repo'], 'find', 'show', 'onto']
    assert [t['inputSchema'] for t in listed[:len(catalog)]] == [t['inputSchema'] for t in catalog]   # 📚 the lab's, not a copy
    call = lambda name, args: rpc({'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}})
    ditto = call('fetch_pokemon', {'name': 'Ditto'})['result']
    assert not ditto['isError'] and '# ditto (#132)' in ditto['content'][0]['text'] and '| imposter | yes |' in ditto['content'][0]['text']
    assert ditto['structuredContent']['schema'] == 'pokeapi-pokemon/1' and 'markdown' not in ditto['structuredContent']   # 🧱 the record
    article = call('fetch_wikipedia_article', {'title': 'Exampleville'})['result']
    wiki = article['structuredContent']                                       # 📚 the lab's result as data, Markdown to read
    assert wiki['canonical_title'] == 'Exampleville' and wiki['extract'].startswith('Exampleville is a mock municipality')
    assert article['content'][0]['text'].startswith('### 📚 Exampleville (en)\n\n- Exampleville\n  - Geography') and '    - Climate' in article['content'][0]['text']
    section = call('fetch_wikipedia_section', {'title': 'Exampleville', 'heading': 'Geography'})['result']
    assert section['content'][0]['text'].startswith('## Geography\n\nExample Region') and section['structuredContent']['sections'][0]['heading'] == 'Geography'
    assert call('fetch_wikipedia_section', {'title': 'Exampleville'})['result']['content'][0]['text'].startswith('- Exampleville\n- Geography')
    found = call('find', {'kind': 'onto'})['result']
    assert not found['isError'] and 'docs/graph.json' in found['content'][0]['text']
    missing = call('fetch_pokemon', {'name': 'missingno'})['result']
    assert missing['isError'] and 'HTTP 404' in missing['content'][0]['text']
    assert call('fetch_wikipedia_artcle', {})['error'] == {'code': -32602, 'message': 'Unknown tool: fetch_wikipedia_artcle',
                                                           'data': {'did_you_mean': 'fetch_wikipedia_article'}}
    bad = call('fetch_wikipedia_article', {'title': 3, 'x': 1})['error']
    assert bad['code'] == -32602 and set(bad['data']['problems']) == {'arguments.title: string ではない（int）', 'arguments.x: 広告にない引数'}
    assert rpc({'jsonrpc': '2.0', 'id': 5, 'method': 'resources/list'})['error']['code'] == -32601
    assert rpc('{nope')['error']['code'] == -32700 and rpc({'id': 6})['error']['code'] == -32600
    trace = CHAT._STATE['trace']
    assert len(delegated) == 15
    assert CHAT._shared_session(CHAT_INDEX, _lab_fetch) is CHAT._STATE['session']
    assert [row['event'] for row in trace].count('mcp/request') == 15 and [row['event'] for row in trace].count('mcp/response') == 14


OPEN_API_ANSWERS = {    # 🌐 what each keyless API answers (its documented shape, cut down), by a piece of the request URL
    'oembed-providers@': [{'provider_name': 'YouTube', 'endpoints': [{'schemes': ['https://youtu.be/*'], 'url': 'https://www.youtube.com/oembed'}]},
                          {'provider_name': 'Vimeo', 'endpoints': [{'schemes': ['https://vimeo.com/*'], 'url': 'https://vimeo.com/api/oembed.{format}'}]}],
    'https://vimeo.com/api/oembed.json?': {'type': 'video', 'title': 'A Vimeo video', 'author_name': 'Someone', 'author_url': '', 'width': 640, 'height': 360},
    'https://www.youtube.com/oembed?': {'title': 'A video', 'author_name': 'A channel', 'author_url': 'https://www.youtube.com/@a', 'type': 'video',
                                        'thumbnail_url': 'https://i.ytimg.com/vi/x/hqdefault.jpg', 'thumbnail_width': 480, 'thumbnail_height': 360,
                                        'provider_name': 'YouTube', 'html': '<iframe src="https://www.youtube.com/embed/x"></iframe>'},
    'action=wbsearchentities': {'search': [{'id': 'Q6607', 'label': 'ギター', 'description': '弦楽器'}]},
    'props=labels%7Cdescriptions%7Caliases%7Cclaims': {'entities': {'Q6607': {
        'labels': {'ja': {'value': 'ギター'}}, 'descriptions': {'ja': {'value': '弦楽器'}}, 'aliases': {'ja': [{'value': 'Guitar'}]},
        'claims': {'P31': [{'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'id': 'Q1798603'}}}}],
                   'P279': [{'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {'id': 'Q1063767'}}}},
                            {'mainsnak': {'snaktype': 'somevalue'}}]}}}},
    'props=labels&': {'entities': {'Q1798603': {'labels': {'en': {'value': 'type of musical instrument'}}},
                                   'Q1063767': {'labels': {'ja': {'value': '撥弦楽器'}}}}},
    'https://rest.uniprot.org/uniprotkb/search?': {'results': [{
        'primaryAccession': 'P69905', 'proteinDescription': {'recommendedName': {'fullName': {'value': 'Hemoglobin subunit alpha'}}},
        'organism': {'scientificName': 'Homo sapiens'}, 'genes': [{'geneName': {'value': 'HBA1'}}, {'geneName': {'value': 'HBA2'}}],
        'sequence': {'length': 142}}]},
    'https://api.github.com/repos/myon-bioinformatics/ONTO': {
        'full_name': 'myon-bioinformatics/ONTO', 'html_url': 'https://github.com/myon-bioinformatics/ONTO', 'description': 'ontology index',
        'language': 'Python', 'topics': ['ontology'], 'stargazers_count': 3, 'forks_count': 0, 'open_issues_count': 1, 'archived': False,
        'license': {'spdx_id': 'MIT'}, 'pushed_at': '2026-11-28T00:00:00Z'}}


@needs_lab
def test_workshop_evidence_uses_existing_mcp_with_partial_lookup(mcp_session):
    requested = []

    def fetch(url):
        if url.startswith('lab/'):
            return _lab_fetch(url)
        requested.append(url)
        if 'action=wbsearchentities' in url:
            return json.dumps(OPEN_API_ANSWERS['action=wbsearchentities'])
        return _lab_fetch(url)

    rows = json.loads(CHAT.workshop_evidence('Exampleville', 'en', fetch))
    assert [row['status'] for row in rows] == ['found', 'found']
    assert rows[0]['sources'][0]['url'] == 'https://en.wikipedia.org/wiki/Exampleville'
    assert 'mock municipality' in rows[0]['sources'][0]['excerpt']
    assert rows[0]['sources'][0]['scope'] == 'lead'
    # Wikipedia's existing cache may already contain this fixture; Wikidata still goes through MCP.
    assert requested and all('Exampleville' in url for url in requested)
    matched = json.loads(CHAT.workshop_evidence('Exampleville', 'en', fetch, context_terms=['Climate']))
    assert matched[0]['sources'][0]['scope'] == 'term_match'
    assert 'Climate' in matched[0]['sources'][0]['excerpt']
    assert all('Climate' not in url for url in requested)

    assert rows[1]['sources'][0]['url'] == 'https://www.wikidata.org/wiki/Q6607'
    calls = [row['message']['params'] for row in CHAT._STATE['trace']
             if row['event'] == 'mcp/request' and row['message'].get('method') == 'tools/call']
    assert calls == [
        {'name': 'fetch_wikipedia_article', 'arguments': {'title': 'Exampleville', 'lang': 'en'}},
        {'name': 'search_wikidata', 'arguments': {'query': 'Exampleville', 'lang': 'en'}},
    ] * 2

    def offline(url):
        if 'action=wbsearchentities' in url:
            raise OSError('offline')
        return fetch(url)

    partial = json.loads(CHAT.workshop_evidence('Exampleville', 'en', offline))
    assert partial[0]['sources'] == rows[0]['sources']
    assert partial[1]['status'] == 'unavailable' and partial[1]['sources'] == []
    with pytest.raises(ValueError):
        CHAT.workshop_evidence('x' * 81, 'ja', fetch)


@needs_lab
def test_chat_mcp_wraps_keyless_apis_into_markdown_and_records(mcp_session):
    """🌐 The lab's keyless readers (keyless.py) are tools of the page's MCP server; the page fetches what they ask for:
    🔗 oEmbed (the provider from oembed.com's registry by the shape of the URL), 🕸️ Wikidata (search, and an item with what it is an instance and a subclass of, labelled by a second
    request), 🧬 UniProt, 🐙 GitHub — each a Markdown table to read and its record as structuredContent; a bad argument stops
    before any request, and the lab's BROWSER_BLOCKED providers are not listed."""
    asked = []

    def fetch(url):
        if url.startswith('lab/'):
            return _lab_fetch(url)
        asked.append(url)
        return json.dumps(next(answer for piece, answer in OPEN_API_ANSWERS.items() if piece in url))
    call = lambda name, args, part='result': CHAT.mcp_rpc({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': name, 'arguments': args}},
                                                         CHAT_INDEX, fetch)[part]
    CHAT._STATE['lab'] or CHAT._lab(fetch)
    CHAT._STATE['lab']['keyless']._REGISTRY.clear()                            # 📇 the registry is read once per page
    video = call('fetch_oembed', {'url': 'https://youtu.be/x'})
    assert asked[-2:] == [CHAT._STATE['lab']['keyless'].OEMBED_PROVIDERS, 'https://www.youtube.com/oembed?url=https%3A%2F%2Fyoutu.be%2Fx&format=json']
    assert video['content'][0]['text'].startswith('### 🔗 [A video](https://youtu.be/x) — YouTube') and 'html' not in video['structuredContent']
    assert video['structuredContent'] | {} == {'schema': 'oembed/1', 'url': 'https://youtu.be/x', 'provider': 'YouTube', 'type': 'video', 'title': 'A video',
                                              'author_name': 'A channel', 'author_url': 'https://www.youtube.com/@a', 'provider_name': 'YouTube',
                                              'thumbnail_url': 'https://i.ytimg.com/vi/x/hqdefault.jpg', 'thumbnail_width': 480, 'thumbnail_height': 360,
                                              'width': None, 'height': None}
    vimeo = call('fetch_oembed', {'url': 'https://vimeo.com/1'})                 # 🔗 another provider, by its scheme; the registry once
    assert asked[-1] == 'https://vimeo.com/api/oembed.json?url=https%3A%2F%2Fvimeo.com%2F1&format=json' and asked.count(asked[-3]) == 1
    assert vimeo['structuredContent']['provider'] == 'Vimeo' and '640×360' in vimeo['content'][0]['text']
    assert 'no oEmbed provider' in call('fetch_oembed', {'url': 'https://example.com/x'})['content'][0]['text']
    found = call('search_wikidata', {'query': 'ギター'})
    assert 'origin=%2A' in asked[-1] and 'language=ja' in asked[-1] and '| [Q6607](https://www.wikidata.org/wiki/Q6607) | ギター | 弦楽器 |' in found['content'][0]['text']
    item = call('fetch_wikidata_entity', {'id': 'q6607'})
    assert asked[-1].endswith('ids=Q1063767%7CQ1798603&props=labels&languages=ja%7Cen&format=json&origin=%2A')   # 🏷️ one request for the labels
    assert item['structuredContent']['instance_of'] == [{'id': 'Q1798603', 'label': 'type of musical instrument'}]  # (en when ja is missing)
    assert item['structuredContent']['subclass_of'] == [{'id': 'Q1063767', 'label': '撥弦楽器'}] and item['structuredContent']['aliases'] == ['Guitar']
    assert '| P279 subclass of | 撥弦楽器 (Q1063767) |' in item['content'][0]['text']
    protein = call('search_uniprot', {'query': 'hemoglobin', 'size': 3})
    assert 'size=3' in asked[-1] and 'fields=accession%2Cprotein_name' in asked[-1]
    assert '| [P69905](https://www.uniprot.org/uniprotkb/P69905) | Hemoglobin subunit alpha | Homo sapiens | HBA1, HBA2 | 142 |' in protein['content'][0]['text']
    repo = call('fetch_github_repo', {'repo': 'https://github.com/myon-bioinformatics/ONTO/'})
    assert asked[-1] == 'https://api.github.com/repos/myon-bioinformatics/ONTO' and repo['structuredContent']['stars'] == 3
    assert '| Python | 3 | 0 | 1 | MIT | 2026-11-28 |' in repo['content'][0]['text']
    before = len(asked)
    bad = [call('fetch_oembed', {'url': 'javascript:alert(1)'}, 'error'), call('fetch_wikidata_entity', {'id': 'Q0; drop'}, 'error'),
           call('fetch_github_repo', {'repo': '../../users/x'}, 'error')]
    assert [r['data']['problems'] for r in bad] == [['arguments.url: ^https?://[^\\s/]+/\\S*$ の形ではない'], ['arguments.id: Q42 の形ではない'],
                                                           ['arguments.repo: OWNER/NAME の形ではない']] and len(asked) == before   # 🧩 the schema's pattern; no request
    listed = {t['name'] for t in CHAT.server_tools(fetch).values()}
    assert set(CHAT._STATE['lab']['keyless'].TOOLS) <= listed and not any('niconico' in t or 'pixiv' in t for t in listed)


@needs_lab
def test_chat_mcp_command_lists_calls_and_logs(mcp_session, monkeypatch):
    """🔌 /mcp is a client of that server: tools/list with ⚖️ Jev's family of each tool, one tools/call (✅, ⚠️ isError, ❌ an
    error), and /mcp log — the requests by method, the outcomes, Jev's decisions and the last rows of the JSONL trace."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_lab_fetch)
    assert '🧾 まだ記録がない' in say('/mcp log')
    listed = say('/mcp')
    assert '| `fetch_pokemon` | pokeapi | name |' in listed and '| `find` | github | — |' in listed and '| `onto` | — | word |' in listed
    ok = say('/mcp fetch_pokemon {"name": "ditto"}')
    assert ok.startswith('### 🔌 ✅ tools/call') and '"method": "tools/call"' in ok and '| hp | 48 |' in ok
    assert 'string ではない' in say('/mcp fetch_wikipedia_article {"title": 3}') and '❌' in say('/mcp fetch_wikipedia_article {}')
    assert 'もしかして fetch_wikipedia_article' in say('/mcp fetch_wikipedia_artcle {}')
    assert '⚠️ isError' in say('/mcp fetch_pokemon {"name": "missingno"}')
    assert 'JSON ではない' in say('/mcp fetch_pokemon {name}')
    log = say('/mcp log')
    assert 'initialize 1 · notifications/initialized 1 · tools/list 1 · tools/call 5' in log and '✅ 1 · ⚠️ 1 · ❌ 3' in log, log
    assert '```jsonl\n{"event": "mcp/' in log and log.count('\n{"event"') == 8                # 🧾 the last 8 rows
    monkeypatch.setitem(CHAT._STATE, 'lab', False)                        # ⏸ no lab: this chat's own tools
    assert '`fetch_pokemon`' not in say('/mcp') and '⏸ 追加のツールを読めない' in say('/mcp') and '`onto`' in say('/mcp')


WORDS = {   # 🗣️ /mcp in words → the tool and its arguments (🏷️ named, ⚖️ Jev, 🧩 a shaped argument)
    'ditto のポケモン': ('fetch_pokemon', {'name': 'ditto'}, '⚖️ Jev'), 'ポケモンのditto': ('fetch_pokemon', {'name': 'ditto'}, '⚖️ Jev'),
    'pokemon ditto': ('fetch_pokemon', {'name': 'ditto'}, '🏷️ 名指し'),
    'https://youtu.be/x の題名': ('fetch_oembed', {'url': 'https://youtu.be/x'}, '🏷️ 名指し · 🧩 形'),
    'この動画は？https://vimeo.com/1': ('fetch_oembed', {'url': 'https://vimeo.com/1'}, '🏷️ 名指し · 🧩 形'),
    'Q6607 って何': ('fetch_wikidata_entity', {'id': 'Q6607'}, '既定の順 · 🧩 形'),
    'ギターをwikidataで探して': ('search_wikidata', {'query': 'ギター', 'lang': 'ja'}, '🏷️ 名指し'),
    '東京タワーについて調べて': ('fetch_wikipedia_article', {'title': '東京タワー', 'lang': 'ja'}, '⚖️ Jev'),
    'wikipedia 君の名は': ('fetch_wikipedia_article', {'title': '君の名は', 'lang': 'ja'}, '🏷️ 名指し'),     # 🈁 a は of the title stays
    'github myon-bioinformatics/Ironmate': ('fetch_github_repo', {'repo': 'myon-bioinformatics/Ironmate'}, '🏷️ 名指し · 🧩 形'),
    'P53 タンパク質': ('search_uniprot', {'query': 'P53'}, '🏷️ 名指し')}


@needs_lab
def test_chat_mcp_takes_words_without_json_or_quotes(mcp_session):
    """🗣️ /mcp without JSON: a tool's name and its values (key=値, an enum's value, the rest for the required arguments; quotes
    optional, 「」 too; numbers by the schema; Japanese sets lang), or a sentence — the tool it names, or ⚖️ Jev offers, or the one
    whose shaped argument (a pattern) a word fits, its free argument what is left once the naming words and particles go. The
    reply says which and shows the JSON-RPC it sent; /ask's route stays."""
    say = lambda text: CHAT.respond(text, index=CHAT_INDEX, fetch=_lab_fetch)
    tools = CHAT.server_tools(_lab_fetch)
    loose = lambda name, raw: CHAT.mcp_inprocess.loose_arguments(tools[name]['inputSchema'], raw)
    assert loose('fetch_wikipedia_article', 'New York lang=en') == {'title': 'New York', 'lang': 'en'}
    assert loose('fetch_wikipedia_section', '「東京タワー」 heading＝歴史') == {'title': '東京タワー', 'heading': '歴史'}
    assert loose('search_uniprot', 'hemoglobin size=3') == {'query': 'hemoglobin', 'size': 3}
    assert loose('find', 'onto') == {'kind': 'onto'} and loose('find', 'otl json repo=Aoi') == {'repo': 'Aoi', 'words': ['otl', 'json']}
    CHAT._STATE['route'] = {'offered': ['find']}
    assert {sentence: CHAT._shared_session(fetch=_lab_fetch).from_words(sentence) for sentence in WORDS} == WORDS
    assert CHAT._STATE['route'] == {'offered': ['find']} and CHAT._shared_session(fetch=_lab_fetch).from_words('ポケモン') is None
    ok = say('/mcp ditto のポケモン')
    assert ok.startswith('### 🔌 ✅ tools/call\n\n🗣️ → `fetch_pokemon`（⚖️ Jev）') and '"arguments": {"name": "ditto"}' in ok and '| hp | 48 |' in ok
    assert '"arguments": {"title": "東京タワー", "lang": "ja"}' in say('/mcp fetch_wikipedia_article 東京タワー')
    assert 'Q42 の形ではない' in say('/mcp fetch_wikidata_entity Q0') and say('/mcp ポケモン').startswith('🤔')
    assert '⚖️ **pokeapi ' in say('/mcp log')                                  # 🧾 Jev's decisions on the sentences join the trace


def test_chat_has_no_triage_command_and_plain_error_text_still_reaches_the_guide(monkeypatch):
    """🧭 /triage is gone (no command, state or words for it); an error is asked about as it is, or with /guide."""
    assert 'triage' not in CHAT.COMMANDS and 'triage' not in CHAT._STATE and not hasattr(CHAT, 'triage_reply')
    assert not [name for name in CHAT.WORDS if 'triage' in name]
    assert '❓' in CHAT.respond('/triage x', index={})                                       # an unknown command now
    assert 'triage' not in json.loads(CHAT.ask_messages('/ask この失敗は？', {}))[0]['content']
    assert 'triage' not in PAGES.CHAT_JS and 'guide' in CHAT.COMMANDS


@needs_lab
def test_chat_ask_offers_what_jev_picks_and_calls_through_mcp(mcp_session, monkeypatch):
    """⚖️ /ask asks the lab's Jev router which tools to offer — one family's when it is confident (wikipedia, pokeapi, github →
    find · show), none for a confident no-tool, every tool on a low confidence — and offers them from tools/list. A call runs as
    tools/call only when offered, within ASK_CALLS, with JSON arguments the server's schema check passes; ⚖️ and the 🔧 trail
    stand above the answer and every decision joins the trace."""
    offered = lambda question: (CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch),
                                [t['function']['name'] for t in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))])[1]
    assert offered('/ask ditto の種族値は？') == ['fetch_pokemon']
    assert offered('/ask Exampleville をウィキペディアで') == ['fetch_wikipedia_article', 'fetch_wikipedia_section', 'search_wikidata', 'fetch_wikidata_entity']
    assert offered('/ask TaxOntOy って何？') == [] and '呼んでよい' not in json.loads(CHAT.ask_messages('/ask TaxOntOy って何？', CHAT_INDEX, _lab_fetch))[0]['content']
    assert offered('/ask 調べて') == ['fetch_wikipedia_article', 'fetch_wikipedia_section', 'fetch_pokemon', *['fetch_oembed', 'search_wikidata', 'fetch_wikidata_entity', 'search_uniprot', 'fetch_github_repo'], 'find', 'show', 'onto']
    assert offered('/ask オントロジーの台帳はどのリポジトリ？') == ['fetch_github_repo', 'find', 'show']
    assert offered('/ask この動画は？ https://youtu.be/x') == ['fetch_oembed']                        # 🔗 a cue (a URL) where Jev says none
    assert offered('/ask ヘモグロビンのタンパク質は？') == ['search_uniprot']
    system = json.loads(CHAT.ask_messages('/ask オントロジーの台帳はどのリポジトリ？', CHAT_INDEX, _lab_fetch))[0]['content']
    assert '道具（fetch_github_repo・find・show）を呼んでよい' in system
    call = lambda name, args: json.loads(CHAT.ask_call(name, args, CHAT_INDEX, _lab_fetch))
    found = call('find', '{"kind": "onto"}')
    assert found['ok'] and found['call'] == 'find {"kind": "onto"}' and 'docs/graph.json' in found['result']
    assert call('fetch_pokemon', '{"name": "ditto"}')['result'] == '❌ 渡していない道具'
    assert '1 つの質問につき 2 回まで' in call('show', '{"target": "onto/docs/graph.json"}')['result']
    page = CHAT.ask_html('答え', 3, 1.0)
    assert '⚖️ Jev github → <code>fetch_github_repo</code> · <code>find</code> · <code>show</code>' in page
    assert page.index('🔧 ✅ <code>find {"kind": "onto"}</code>') < page.index('🔧 ❌ <code>fetch_pokemon {"name": "ditto"}</code>') < page.index('答え')
    CHAT.ask_messages('/ask ditto の種族値は？', CHAT_INDEX, _lab_fetch)
    assert 'string ではない' in call('fetch_pokemon', '{"name": 3}')['result'] and 'JSON ではない' in call('fetch_pokemon', '{name}')['result']
    CHAT.ask_messages('/ask ditto の種族値は？', CHAT_INDEX, _lab_fetch)
    ditto = call('fetch_pokemon', {'name': 'ditto'})
    assert ditto['ok'] and len(ditto['result']) <= CHAT.ASK_RESULT and ditto['result'].startswith('# ditto (#132)')
    kept = lambda: (list(CHAT._STATE['trace']), CHAT._STATE['route'], list(CHAT._STATE['calls']))
    before = kept()                                                       # 🔥 the page reads an /ask's start ahead: nothing of it is kept
    assert json.loads(CHAT.ask_messages('/ask', CHAT_INDEX, _lab_fetch, trace=False))[0]['role'] == 'system' and kept() == before
    routes = [row for row in CHAT._STATE['trace'] if row['event'] == 'jev/route_decision']
    assert {row['prob_source'] for row in routes} == {'keyword'} and routes[0]['tool_family'] == 'pokeapi'
    assert [row['question'] for row in routes if row['fallback_reason'] == 'low_confidence'] == ['調べて']
    assert '⚖️ **pokeapi 3 · wikipedia 1 · none 4 · ⏸ low_confidence 1 · github 2**' in CHAT.respond('/mcp log', index=CHAT_INDEX)
    monkeypatch.setitem(CHAT._STATE, 'lab', False)                        # ⏸ no lab: this chat's own tools, Jev not asked
    assert offered('/ask ditto の種族値は？') == ['find', 'show', 'onto'] and CHAT._STATE['route']['fallback_reason'] == 'no_backend'
    assert '⚖️ Jev ⏸ no_backend' in CHAT.ask_html('答え', 3, 1.0)


@needs_lab
def test_chat_optional_nli_judge_shares_the_mcp_tool_contract(mcp_session):
    assert json.loads(CHAT.ask_nli_hypotheses('/ask ポケモンのタイプ', _lab_fetch)) == {'question': 'ポケモンのタイプ', 'hypotheses': {}}
    question = '/ask ピカチュウのタイプは？'
    asked = json.loads(CHAT.ask_nli_hypotheses(question, _lab_fetch))
    prompts = asked['hypotheses']
    assert asked['question'] == 'ピカチュウのタイプは？'
    assert {'wikipedia', 'pokeapi', 'github', 'oembed', 'uniprot', 'none'} == prompts.keys()
    assert CHAT._STATE['route'] is None and not CHAT._STATE['trace']
    scores = dict.fromkeys(prompts, 0.1) | {'pokeapi': 0.8}
    messages = json.loads(CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch, nli_scores=json.dumps(scores)))
    assert '道具（fetch_pokemon）' in messages[0]['content']
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))] == ['fetch_pokemon']
    assert '⚖️ NLI pokeapi' in CHAT.ask_html('答え', 3, 1.0)
    assert not json.loads(CHAT.ask_call('find', '{}', CHAT_INDEX, _lab_fetch))['ok']
    CHAT.ask_messages(question, CHAT_INDEX, _lab_fetch)
    assert json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch)) == []
    scores = dict.fromkeys(prompts, 0.1) | {'github': 0.8}
    CHAT.ask_messages('/ask TaxOntOy って何？', CHAT_INDEX, _lab_fetch,
                      nli_scores=json.dumps(scores))
    assert [tool['function']['name'] for tool in json.loads(CHAT.ask_tools(CHAT_INDEX, _lab_fetch))] == [
        'fetch_github_repo', 'find', 'show',
    ]
    assert '⚖️ NLI github' in CHAT.ask_html('答え', 3, 1.0)


def test_the_chat_keeps_no_test_report_consultation():
    """🧾 The JUnit consultation is gone from the chat: no panel, command, tool or page script for it."""
    screen = shell_panel('chat')
    assert 'data-chat-report' not in screen and 'data-report-' not in screen and 'data-ui-report' not in screen
    assert 'test-results' not in CHAT.COMMANDS and 'test_results' not in CHAT.server_tools()
    assert not hasattr(CHAT, 'attach_test_report') and 'test_report' not in CHAT._STATE
    assert 'pswbReport' not in PAGES.CHAT_JS and 'attach_test_report' not in PAGES.CHAT_JS
    assert not [name for name in CHAT.WORDS if 'report' in name or name.startswith('test_results')]


def test_chat_compresses_with_talkcompress_and_markdown(monkeypatch):
    """🗂 TalkCompress's compressor (fetched once, here a stand-in) and markdown.py's compact_llm_output."""
    import types
    monkeypatch.setitem(CHAT._STATE, 'talkcompress', types.SimpleNamespace(compress=lambda text: text.replace('As soon as possible', 'ASAP')))
    reply = CHAT.respond('/compress As soon as possible, please.', index={'commits': {'TalkCompress': 'd' * 40}})
    assert 'ASAP, please.' in reply and 'ShorthandSessionEdge @ ddddddd' in reply and '📏 **' in reply
    monkeypatch.setitem(CHAT._STATE, 'talkcompress', None)
    monkeypatch.setitem(CHAT._STATE, 'fetch', lambda url: (_ for _ in ()).throw(OSError(url)))
    monkeypatch.setitem(sys.modules, 'shorthand_session_edge', None)          # not importable here
    assert '⏸ 会話を短くする部品を読めない（OSError）' in CHAT.respond('/compress a\n\n\n\nb', index={})


DISCOVERY_TEST_REPORT = '''# 東京都様式の検査資産

## NPO法人の設立認証
```toon
schema: tokyo-pdf-source-intake-v1
source_index: "https://example.test/form-index"
forms[2]{id,name,url,source_sha256}:
  npo-permit,設立認証申請書,"https://example.test/permit.pdf","1111111111111111111111111111111111111111111111111111111111111111"
  npo-budget,活動予算書,"https://example.test/budget.pdf","2222222222222222222222222222222222222222222222222222222222222222"
```

## 観測値
```toon
schema: tokyo-pdf-benchmark-v1
forms[1]{id,url,sha256}:
  privacy-request,"https://example.test/privacy.pdf","3333333333333333333333333333333333333333333333333333333333333333"
```
'''.encode()


def test_discovery_pdf_receipt_uses_semantic_schema_and_rejects_malformed_forms():
    from scripts import discovery

    report = DISCOVERY_TEST_REPORT.decode()
    commit = "b" * 40
    baseline = discovery.pdf_rows(report, commit, CHAT.toon.parse_toon)
    assert len([row for row in baseline if row["kind"] == "form"]) == 3
    # Both quoted and unquoted schemas name the same source, with identical
    # reference IDs, headings, SHAs and pinned evidence links.
    for schema in discovery.PDF_SOURCE_SCHEMAS:
        quoted = report.replace(f"schema: {schema}\n", f'schema: "{schema}"\n')
        assert discovery.pdf_rows(quoted, commit, CHAT.toon.parse_toon) == baseline
    other = '\n\n## Other research\n```toon\nschema: unrelated-research\nthis is not a source table\n```\n'
    assert discovery.pdf_rows(report + other, commit, CHAT.toon.parse_toon) == baseline
    suffix = other.replace("unrelated-research", "tokyo-pdf-source-intake-v1-other")
    assert discovery.pdf_rows(report + suffix, commit, CHAT.toon.parse_toon) == baseline
    for broken in (
        report.replace("forms[2]", "forms[3]"),
        report.replace("forms[2]{id,name,url,source_sha256}:", "unrelated[2]{id,name,url,source_sha256}:"),
        report.replace("1111" * 16, "not-a-digest"),
    ):
        with pytest.raises(ValueError):
            discovery.pdf_rows(broken, commit, CHAT.toon.parse_toon)
    for body in ('forms[0]:', 'forms: none'):
        missing = f'\n```toon\nschema: "tokyo-pdf-source-intake-v1"\n{body}\n```\n'
        with pytest.raises(ValueError):
            discovery.pdf_rows(report + missing, commit, CHAT.toon.parse_toon)



DISCOVERY_SHARED_SOURCE_REPORT = '''
## 住宅の収入再認定
```toon
schema: tokyo-pdf-source-intake-v1
source_index: https://example.test/housing-index
forms[1]{id,name,url,source_sha256}:
  housing-income,住宅収入再認定請求書,https://example.test/income.pdf,"4444444444444444444444444444444444444444444444444444444444444444"
```
## 住宅の長期不在
```toon
schema: tokyo-pdf-source-intake-v1
source_index: https://example.test/housing-index
source_title: 都営住宅居住者関係
forms[1]{id,name,url,source_sha256}:
  housing-absence,住宅長期不在届,https://example.test/absence.pdf,"5555555555555555555555555555555555555555555555555555555555555555"
```
'''.encode()


def test_discovery_shared_source_title_is_authoritative_not_first_batch():
    from scripts import discovery

    report = DISCOVERY_SHARED_SOURCE_REPORT.decode()
    commit = "b" * 40
    rows = discovery.pdf_rows(report, commit, CHAT.toon.parse_toon)
    assert len(rows) == 3
    topic, income, absence = rows
    assert topic["label"] == "都営住宅居住者関係"
    assert income["parent"] == absence["parent"] == topic["id"]
    assert income["about"] == "住宅の収入再認定"
    assert absence["about"] == "住宅の長期不在"
    old = discovery.pdf_rows(report.replace("source_title: 都営住宅居住者関係\n", ""), commit, CHAT.toon.parse_toon)
    assert old[0]["label"] == "住宅の収入再認定"
    assert old[0]["id"] == topic["id"]
    assert [{k:v for k,v in r.items() if k != "href"} for r in old[1:]] == [
        {k:v for k,v in r.items() if k != "href"} for r in rows[1:]]
    first, second = report.split("## 住宅の長期不在", 1)
    reversed_rows = discovery.pdf_rows("## 住宅の長期不在" + second + first, commit, CHAT.toon.parse_toon)
    assert {row["id"]: {k:v for k,v in row.items() if k != "href"} for row in reversed_rows} == {
        row["id"]: {k:v for k,v in row.items() if k != "href"} for row in rows}
    conflicting = first.replace("source_index: https://example.test/housing-index\n",
                                "source_index: https://example.test/housing-index\nsource_title: 別の分類\n")
    with pytest.raises(ValueError, match="conflicting PDF source titles"):
        discovery.pdf_rows(conflicting + "## 住宅の長期不在" + second, commit, CHAT.toon.parse_toon)
    for invalid in ("true", '""'):
        with pytest.raises(ValueError, match="invalid PDF source title"):
            discovery.pdf_rows(report.replace("source_title: 都営住宅居住者関係", "source_title: " + invalid), commit, CHAT.toon.parse_toon)



def test_discovery_self_parent_is_reserved_for_actual_tool_routes():
    from scripts import discovery

    href = discovery.SITE + "tools/#unit-studio"
    tool = dict(id="Tool:unit-studio", kind="workshop", label="Calculator",
                parent="Tool:unit-studio", href=href)
    group = dict(id="Tool:group", kind="workshop", label="Group", parent=tool["id"], href=href)
    topic = dict(id="Feature:unit-studio:1", kind="topic", label="Example", parent=tool["id"], href=href)
    digest = "a" * 64
    form = dict(id="PdfReference:demo:" + digest, kind="form", label="Reference",
                parent=topic["id"], href=discovery.A0 + "b" * 40 + "/" + discovery.PDF_REPORT + "#L1",
                reference_only=True, reference_id="demo", source_sha256=digest,
                workshop=discovery.SITE + "tools/#pdf-studio")
    repo = dict(id="Repository:Aoi", kind="repository", label="Aoi",
                href="https://github.com/myon-bioinformatics/Aoi")
    baseline = [tool, group, topic, form, repo]
    data = {"schema": discovery.SCHEMA, "rows": baseline}
    assert discovery.validate_catalog(data) == {row["id"]: row for row in baseline}

    mutations = [
        (row, {"parent": row["id"]}, "invalid discovery self-parent")
        for row in (group, topic, form, repo)
    ] + [
        (tool, {"href": discovery.SITE + "tools/#other"}, "invalid discovery self-parent"),
        (topic, {"parent": "missing"}, "unknown discovery parent"),
        (topic, {"parent": form["id"]}, "cyclic discovery parent"),
    ]
    for target, changes, message in mutations:
        rows = [{**row, **changes} if row["id"] == target["id"] else row for row in baseline]
        with pytest.raises(ValueError, match=message):
            discovery.validate_catalog({**data, "rows": rows})
    assert discovery.validate_catalog(data) == {row["id"]: row for row in baseline}


def test_pdf_workshop_reuses_the_existing_discovery_form_without_duplicate_ids():
    home, pdf = PAGES.discovery_form(), PAGES.discovery_form(pdf=True)
    for markup in (home, pdf):
        assert markup.count('data-portfolio-discovery') == 1
        assert markup.count('data-discovery-results') == 1
        assert markup.count('data-discovery-status') == 1
        assert 'data-chrome-private' in markup and 'autocomplete="off"' in markup
    # 🧰 #1220: every visible label wraps its own control, so the pair wraps as one unit on a narrow screen, and
    # the form's sheet caps each control at the form's width however long the options filled in after a search are.
    for markup, name in ((home, 'discovery'), (pdf, 'pdf-reference')):
        assert re.search(rf'<label for="{name}-query">(?:(?!</label>).)*?<input[^>]* id="{name}-query"[^>]*></label>', markup)
        assert re.search(rf'<label for="{name}-topic">(?:(?!</label>).)*?<select[^>]* id="{name}-topic"[^>]*>.*?</select></label>', markup)
    assert re.search(r'<label for="discovery-kind">(?:(?!</label>).)*?<select[^>]* id="discovery-kind"[^>]*>.*?</select></label>', home)
    assert 'flex-wrap:wrap' in PAGES.DISCOVERY_FORM_CSS and 'min-width:0' in PAGES.DISCOVERY_FORM_CSS
    assert 'max-width:100%' in PAGES.DISCOVERY_FORM_CSS
    assert set(re.findall(r' id="([^"]+)"', home)).isdisjoint(re.findall(r' id="([^"]+)"', pdf))
    assert 'name="kind" value="form"' in pdf and 'value="Tool:pdf-studio"' in pdf
    assert 'data-discovery-pdf' in pdf and 'data-discovery-pdf' not in home
    assert '<details id="pdf-reference-search" class="ui-panel">' in pdf
    assert '<summary id="pdf-reference-heading">' in pdf and 'id="pdf-reference-search"' not in home
    assert '提出可否が確認済みの様式として配布しません' in pdf
    staged = PAGES.view_markup(SITE, 'pdf-studio')
    assert staged.count('id="pdf-reference-form"') == 1
    assert 'id="portfolio-discovery-form"' not in staged
    whole = PAGES.whole_screen(SITE)
    assert whole.count('id="portfolio-discovery-form"') == whole.count('id="pdf-reference-form"') == 1
    assert whole.count(PAGES.DISCOVERY_FORM_CSS) == 1   # 🧰 #1220: one sheet in the screen covers both forms


def test_discovery_uses_actual_graph_routes_and_pinned_reference_metadata(monkeypatch, tmp_path):
    from scripts import discovery

    data = json.loads((SITE / discovery.CATALOG_PATH).read_text(encoding='utf-8'))
    rows = discovery.validate_catalog(data)
    routes = {tool['id'] for tool in PAGES._front_module().portal_tools()}
    assert {f'Tool:{tool}' for tool in routes} <= rows.keys()
    assert all(rows[f'Tool:{tool}']['href'] == discovery.SITE + 'tools/#' + tool for tool in routes)
    assert all(row['href'].split('#')[-1].split('?')[0] in routes for row in rows.values() if row['kind'] != 'repository')
    assert any(row['id'].startswith('Feature:unit-studio:') and '手書き' in row['label'] for row in rows.values())
    from scripts.procedure_guide import tables
    programs = {row["id"]: row for row in tables()["programs"] if row["id"] != "iryohi-kojo"}
    indexed = {ident.rsplit("/", 1)[-1]: row for ident, row in rows.items() if ident.startswith("pdf-studio/procedure/")}
    assert indexed.keys() == programs.keys()
    for ident, row in indexed.items():
        assert row["label"] == programs[ident]["name"]
        assert row["href"] == discovery.SITE + "tools/#pdf-studio?procedure=" + ident
        for wrong in ("#pdf-studio?procedure=unknown", "#pdf-studio?procedure=" + ident + "&x=1", "#pdf-studio"):
            assert not discovery._known_link({**row, "href": discovery.SITE + "tools/" + wrong})
        assert row["parent"] == "Tool:pdf-studio"
        if programs[ident].get("estimate_review"):
            headline = programs[ident]["plain"]
            assert row["about"].startswith(headline + " ")
            assert not re.search(r"[0-9０-９][0-9０-９,万千百.]*円", headline), row
            assert "月最大約4万8千円" not in row["about"]
            # Search keywords may describe the user's own expense (e.g. 10万円払った), not a benefit estimate.
            if ident == "kogaku-ryoyohi":
                assert "窓口で10万円以上払った" in row["about"]
    assert "Tool:procedure-guide" not in rows

    assert {row['label'] for row in rows.values() if row['kind'] == 'repository'} == {
        repo['name'] for repo in json.loads((ROOT / 'api/repos.json').read_text(encoding='utf-8'))['repos'] if not repo.get('archived')
    }
    # Record exactly the Aoi commit observed by the same chat-index build.
    root = tmp_path / 'root'
    (root / 'api').mkdir(parents=True)
    (root / 'api/repos.json').write_text('{"repos":[{"name":"Aoi"}]}', encoding='utf-8')
    raw_calls = []
    def raw(repo, commit, path):
        raw_calls.append((repo, commit, path))
        return DISCOVERY_TEST_REPORT
    PAGES.record_chat(tmp_path / 'site', root, head=lambda repo: 'b' * 40, raw=raw, tree=lambda repo, commit: ([], False))
    index = json.loads((tmp_path / 'site/media/chat/index.json').read_text(encoding='utf-8'))
    assert raw_calls == [(f'{PAGES.OWNER}/Aoi', 'b'*40, discovery.PDF_REPORT)]
    receipt = index['pdf_discovery']
    assert receipt['source_commit'] == index['commits']['Aoi']
    assert receipt['source_sha256'] == hashlib.sha256(DISCOVERY_TEST_REPORT).hexdigest()
    assert 'example.test' not in json.dumps(receipt)          # no deep-link expansion
    assert {row['label'] for row in receipt['rows'] if row['kind'] == 'form'} == {'設立認証申請書', '活動予算書', 'privacy-request'}
    merged, ready = discovery.with_pdf_receipt(data, receipt, 'b'*40)
    assert ready
    assert discovery.with_pdf_receipt(data, receipt, 'c'*40) == (data, False)
    malformed = {**receipt, 'rows': [{**receipt['rows'][0], 'href': 'javascript:alert(1)'}, *receipt['rows'][1:]]}
    assert discovery.with_pdf_receipt(data, malformed, 'b'*40) == (data, False)
    for changed in ({**receipt, 'schema': 'portfolio-pdf-references/1'},
                    {**receipt, 'source_lines': True}, {**receipt, 'source_lines': 0},
                    {**receipt, 'rows': [{**receipt['rows'][0], 'href': receipt['rows'][0]['href'].split('#')[0] + '#L9999999'}, *receipt['rows'][1:]]}):
        assert discovery.with_pdf_receipt(data, changed, 'b'*40) == (data, False)
    assert len(merged['rows']) == len(data['rows']) + 5
    # Same entry point the browser calls, with the local generated projection.
    monkeypatch.setattr(CHAT, '_STATE', dict(CHAT._STATE))
    fetches = []
    def fetch(url):
        fetches.append(url)
        assert url == 'https://site.test/docs/discovery.json'
        return json.dumps(data, ensure_ascii=False)
    CHAT.configure(index, 'https://site.test/media/chat/', fetch)
    search = lambda q, **kw: json.loads(CHAT.navigation_search_json(q, **kw))
    result = search('calculator', kind='workshop')
    assert result['available'] and result['pdf_available'] and result['rows'][0]['id'] == 'Tool:unit-studio'
    assert result['rows'][0]['keyword_match']
    assert result['rows'][0]['match_scope'] in ('label', 'metadata')
    scoped = search('手書き', kind='topic', topic='Tool:unit-studio')
    assert scoped['rows'][0]['href'] == discovery.SITE + 'tools/#unit-studio'
    assert scoped['rows'][0]['keyword_match']
    result = search('NPO 法人 設立', kind='topic')
    group = next(row for row in result['rows'] if row['label'] == 'NPO法人の設立認証')
    assert group['keyword_match'] and group['match_scope'] == 'label'
    forms = search('NPO', kind='form', topic=group['id'])['rows']
    assert {row['reference_id'] for row in forms} == {'npo-permit', 'npo-budget'}
    assert all(row['reference_only'] and discovery._pdf_source_href_valid(row['href'], discovery.A0+'b'*40+'/'+discovery.PDF_REPORT, receipt['source_lines']) for row in forms)
    pdf_workshop = search('設立認証申請書', kind='form', topic='Tool:pdf-studio')
    assert pdf_workshop['available'] and pdf_workshop['pdf_available']
    assert pdf_workshop['rows'][0]['reference_id'] == 'npo-permit'
    assert pdf_workshop['rows'][0]['match_scope'] == 'label'
    assert all(row['kind'] == 'form' and row['reference_only'] for row in pdf_workshop['rows'])
    assert not search('🦄🛸🦄')['rows']
    reply = CHAT.respond('calculator')
    assert '単位付き算出工房' in reply and 'キーワード一致' in reply
    assert CHAT.respond('/find --repo Aoi') == CHAT.find_reply(index, [], 'Aoi', None)
    assert len(fetches) == 1                                    # one lightweight projection per configured room
    CHAT.configure({'commits': {'Aoi': 'c'*40}, 'pdf_discovery': receipt}, 'https://site.test/media/chat/', fetch)
    partial = search('calculator', kind='workshop')
    assert partial['available'] and not partial['pdf_available'] and partial['rows']
    assert len(fetches) == 2                                    # a new recording resets the cache
    CHAT.configure({}, 'https://site.test/media/chat/', lambda url: (_ for _ in ()).throw(OSError('offline')))
    assert search('PDF')['available'] is False


def test_chat_record_indexes_every_repository_and_the_page_runs_the_pinned_modules(tmp_path, monkeypatch):
    """💬 --record (the chat card's record) records observed paths and scan errors, the lab's advertised tools and TalkCompress's files;
    the page carries chat.py and exactly the installed markdown / ascii_artist / cli_args, and an index of every example."""
    import gh_identity

    root = tmp_path / 'root'
    (root / 'api').mkdir(parents=True)
    names = ('TalkCompress', 'MAKIMONO', 'onto', 'Empty', 'BrokenHead', 'BrokenTree', 'InvalidTree')
    (root / 'api/repos.json').write_text(json.dumps({'repos': [{'name': n, **({'description': '', 'readmeSummary': '📘 [Guide](https://x.test/)  for  ' + 'x' * 200} if n == 'onto' else {})} for n in names] + [{'name': 'Old', 'archived': True}]}))
    trees = {'onto': [('docs/graph.json', 120), ('docs/graph.toon', 60), ('README.md', 9)], 'TalkCompress': [('x.jsonl', 3)],
             'MAKIMONO': [('fixtures/prompt_experiments/a.json', 50), ('fixtures/other.json', 2)], 'Empty': []}
    requests = []

    def head(repository):
        if repository.endswith('BrokenHead'):
            raise OSError('unreachable')
        return 'e' * 40

    def open_tree(method, path, *, timeout, transport):
        name = path.split('/')[2]
        assert method == 'GET' and transport == 'urllib'
        if path == f'repos/{PAGES.OWNER}/{name}/commits/{"e" * 40}':
            requests.append((name, 'commit'))
            return {'sha': 'e' * 40, 'commit': {'tree': {'sha': 'b' * 40}}}
        assert path == f'repos/{PAGES.OWNER}/{name}/git/trees/{"b" * 40}?recursive=1'
        requests.append((name, 'tree'))
        if name == 'BrokenTree':
            raise gh_identity.Error('transport_error')
        if name == 'InvalidTree':
            return {'sha': 'b' * 40, 'tree': []}  # no completeness claim
        directories = { '/'.join(path.split('/')[:i])
                        for path, _ in trees[name] for i in range(1, len(path.split('/'))) }
        return {'sha': 'b' * 40,
                'tree': [{'type': 'tree', 'mode': '040000', 'sha': 'c' * 40, 'path': path}
                         for path in sorted(directories)] +
                        [{'type': 'blob', 'mode': '100644', 'sha': 'd' * 40, 'path': path, 'size': size}
                         for path, size in trees[name]],
                'truncated': name == 'onto'}

    monkeypatch.setattr(gh_identity, 'request', open_tree)
    raw_calls = []
    def raw(repository, commit, path):
        raw_calls.append((repository, commit, path))
        return f'# {path}'.encode()
    lines = PAGES.record_chat(tmp_path / 'site', root, head=head, raw=raw)
    assert requests == [(name, phase) for name in names if name != 'BrokenHead'
                        for phase in ('commit', 'tree')]
    assert lines == [f'💬 4 repositories · 5 JSON/JSONL/TOON · 🔌 MAKIMONO ✅ {CHAT.LAB_COMMIT[:7]} · 🗂 TalkCompress ✅ eeeeeee', '⚠️ onto: truncated_tree',
                     '⏸ BrokenHead: OSError', '⏸ BrokenTree: Error', '⏸ InvalidTree: Error']
    index = json.loads((tmp_path / 'site/media/chat/index.json').read_text())
    assert [row[:2] for row in index['files']] == [['TalkCompress', 'x.jsonl'], ['MAKIMONO', 'fixtures/other.json'],
                                                   ['MAKIMONO', 'fixtures/prompt_experiments/a.json'], ['onto', 'docs/graph.json'],
                                                   ['onto', 'docs/graph.toon']]
    assert 'tools' not in index and set(index['commits']) == set(names[:4])
    assert index['lab_commit'] == CHAT.LAB_COMMIT
    assert index['commits']['MAKIMONO'] != index['lab_commit']
    assert [(commit, path) for repository, commit, path in raw_calls if repository == 'myon-bioinformatics/MAKIMONO'] == [(CHAT.LAB_COMMIT, path) for path in CHAT.LAB]
    lab = tmp_path / 'site/media/chat/lab'                                  # 🔌 the code the page's MCP server runs, at that commit
    assert sorted(str(f.relative_to(lab)) for f in lab.rglob('*') if f.is_file()) == sorted(CHAT.LAB)
    assert (lab / 'makimonolib/jev_router.py').read_text() == '# makimonolib/jev_router.py'
    assert index['repos'] == {'onto': ('📘 Guide for ' + 'x' * 200)[:159] + '…'}           # 🤖 README summaries for /ask, links as their text
    assert index['scan_errors'] == {'onto': 'truncated_tree', 'BrokenHead': 'unavailable', 'BrokenTree': 'unavailable',
                                    'InvalidTree': 'unavailable'}
    say = lambda query: CHAT.respond(query, index=index, fetch=lambda url: pytest.fail(url))
    assert '部分取得 1 件・取得不可 3 件' in say('/find graph') and 'docs/graph.json' in say('/find graph')
    assert '部分取得 1 件' in say('/find missing --repo ONTO') and '取得不可' not in say('/find missing --repo ONTO')
    assert '取得不可 1 件' in say('/find --repo brokentree')
    assert say('/find --repo Empty') == '🔎 📦 Empty: 0 件（索引内）'
    assert '索引の対象外' in say('/find --repo Old')
    assert '部分取得 1 件' in say('/show onto/missing.json')
    assert '取得不可 1 件' in say('/show BrokenTree/missing.json')
    assert '⚠️' not in say('/show Empty/missing.json')
    assert all((tmp_path / 'site/media/chat/talkcompress' / name).is_file() for name in CHAT.TALKCOMPRESS)

    page = shell_panel('chat')                                                       # 💬 a #panel of the one screen
    assert list(PAGES.chat_rooms()) == ['tools/python/toon.json', 'tools/python/words.json', 'tools/python/cli.json', 'tools/python/unit.json', 'tools/python/onto.json', PAGES.CHAT_SOURCES]
    sources = room_of(PAGES.chat_rooms(), '.')                                          # 🐍 fetched when the chat opens
    import importlib.util as util
    from tautolib import embedded_sources
    errlib = Path(util.find_spec('errlib').origin).parent     # 📦 errlib.guide: it and what it imports of errlib, not the whole package
    files = lambda n: ({f'errlib/{f}.py': errlib / f'{f}.py' for f in ('__init__', 'corpus', 'graph_algorithms', 'guide', 'knowledgegraph')}
                       if n == 'errlib.guide' else {f'{n}.py': Path(util.find_spec(n).origin)})
    assert sources == {'chat.py': (ROOT / 'scripts/chat.py').read_text(encoding='utf-8'),
                       'chat.md': SITE_READ('docs/site.md#💬 横断チャットのコマンド'),   # 💬 the commands' manuscript
                       'toon-guide.md': CHAT.toon_guide_text((ROOT / 'docs/site.md').read_text(encoding='utf-8')),  # exact derived handbook excerpt
                       'toon-contracts.toon': CHAT.toon.dump_toon(PAGES.toon_contracts()),  # exact provider scope graph projection
                       'unitcalc.py': (ROOT / 'vendor/unitcalc.py').read_text(encoding='utf-8'),
                       'discovery.py': (ROOT / 'scripts/discovery.py').read_text(encoding='utf-8'),
                       'ontolib/knowledgegraph.py': (ROOT / 'vendor/ontolib/knowledgegraph.py').read_text(encoding='utf-8'),
                       **{f'toon_format/{f.name}': f.read_text(encoding='utf-8')   # 📦 the codec with its license, as every room ships it
                          for f in sorted((ROOT / 'vendor/toon_format').iterdir()) if f.suffix == '.py' or f.name == 'LICENSE'},
                       'ironlib/json_structure.py': (ROOT / 'vendor/ironlib/json_structure.py').read_text(encoding='utf-8'),   # 📜 parse_toon
                       **{name: f.read_text(encoding='utf-8') for n in CHAT.MODULES for name, f in files(n).items()},
                       **embedded_sources()}
    # The embedded provider's exact matching bytes are aliases, not a second delivery.
    own = PAGES.chat_rooms()[PAGES.CHAT_SOURCES]
    assert own['vendor/json_structure.py'] == {'same': 'ironlib/json_structure.py'}
    assert own['vendor/toon_format/_decoder.py'] == {'same': 'toon_format/_decoder.py'}
    assert 'errlib.guide' in CHAT.MODULES and not {'errlib/triage.py', 'errlib/squad.py', 'errlib/junit_redact.py', 'errlib/xml_structure.py'} & set(sources)   # 🧹 no chat command reads JUnit: those modules stay out of the room
    assert sources['xprobe.py'] == (ROOT / 'vendor/xprobe.py').read_text(encoding='utf-8')
    screen = PAGES.whole_screen(SITE)                   # 💬 the chat is the header's: what answers is the screen's, once
    assert screen.count('id="chat-config"') == 1 and screen.rstrip().endswith('<script type="module" src="../assets/site-chat.js"></script></body></html>')
    shared = (SITE / PAGES.CHAT_PAGE_FILE).read_text(encoding='utf-8')
    assert PAGES.CHAT_JS.strip().split('\n', 1)[1] in shared and '/* 💬 PSWB chat' in (SITE / PAGES.CHAT_CHROME_FILE).read_text(encoding='utf-8')
    assert 'data-ui-chat' not in page and '<a class="ui-button" href="#tools-chat">💬 チャットを開く</a>' in page   # 📇 the panel is the index, and the way to the chat
    assert '<section class="ui-chat" id="tools-chat" data-ui-chat' in screen.split('<div class="ui-world-side">', 1)[1].split('<section id="home"', 1)[0]
    config = json.loads(re.search(r'id="chat-config">(.*?)</script>', screen).group(1))
    assert config == {'runtime': CHAT.RUNTIME, 'index': '../media/chat/index.json', 'base': '../media/chat/',
                      'sources': ['python/toon.json', 'python/words.json', 'python/cli.json', 'python/unit.json', 'python/onto.json', 'chat/sources.json'], 'nli': 'vendor/pswb/js/nli-judge.js',
                      'commands': {name: {'args': entry.args, 'does': entry.does, 'examples': list(entry.examples)}
                                   for name, entry in CHAT.COMMANDS.items()},
                      'words': {name: text for name, text in CHAT.WORDS.items() if name.startswith('script_') or name == 'index_none'}}
    assert 'id="chat-sources"' not in page
    assert all(html_escape(example) in page for _, _, _, examples, *_ in CHAT.COMMANDS.values() for example in examples)
    assert page.count('class="ui-card ui-step"') == sum(len(c[3]) for c in CHAT.COMMANDS.values()) + len(CHAT.TYPOS)
    assert page.count('<div class="ui-steps ui-shelf-row" role="group" tabindex="0" ') == len(PAGES.chat_books())   # ↔️ examples side by side
    record = page.index('<details class="ui-panel" data-chat-record><summary>🧾 ')                          # 🧾 closed, with all of them inside: the chat comes first
    assert page.index('href="#tools-chat"') < record < page.index('id="runbook-chat-index-choice"') < page.index('class="ui-card ui-step"')
    assert '💬chat-slot' not in page and not (SITE / 'tools/chat/index.html').exists()
    front = (SITE / 'index.html').read_text(encoding='utf-8')
    assert '<a class="ui-console" href="./tools/#chat">' in front and './tools/#chat' in front and 'Markdown 道具箱' not in front
    assert not (SITE / 'tools/demos/chat.html').exists() and not (SITE / 'tools/demos/index.html').exists()   # 💬 one card, one address; no 🤖 stubs list


def html_escape(text):
    from html import escape
    return escape(text)


from scripts.ci_checks import STORIES, STORIES_BYTES, STORIES_SHA256, verify_chat_story_fixture


def _verify_chat_story_fixture(data: bytes) -> bytes:
    return verify_chat_story_fixture(data, expected_bytes=STORIES_BYTES, expected_sha256=STORIES_SHA256)


def _stage_chat_story_fixture(tmp_path, mirror=None):
    """Fetch the pinned real test weights once, before browser requests; never publish them."""
    import os
    import urllib.request
    provided = os.environ.get("CHAT_MODEL_FIXTURE")
    source = Path(provided) if provided else (mirror / "model.gguf" if mirror and (mirror / "model.gguf").is_file() else None)
    if source is not None:
        with source.open("rb") as stream:
            data = stream.read(STORIES_BYTES + 1)
    else:
        with urllib.request.urlopen(STORIES, timeout=60) as response:
            data = response.read(STORIES_BYTES + 1)
    path = tmp_path / "stories260K.gguf"
    path.write_bytes(_verify_chat_story_fixture(data))
    return path


def test_chat_story_fixture_rejects_corruption(tmp_path, monkeypatch):
    import hashlib
    expected = b"GGUF test fixture"
    monkeypatch.setitem(globals(), "STORIES_BYTES", len(expected))
    monkeypatch.setitem(globals(), "STORIES_SHA256", hashlib.sha256(expected).hexdigest())
    path = tmp_path / "provided.gguf"
    monkeypatch.setenv("CHAT_MODEL_FIXTURE", str(path))
    path.write_bytes(expected)
    assert _stage_chat_story_fixture(tmp_path).read_bytes() == expected
    for changed in (b"", b"x" * len(expected), expected + b"x"):
        path.write_bytes(changed)
        with pytest.raises(ValueError, match="size or SHA-256 mismatch"):
            _stage_chat_story_fixture(tmp_path)

# 🔧 wllama's place in a test of the tool pass: the first completion calls an advertised tool and one that is not, the second answers
TOOL_ENGINE = """export class Wllama {
  async loadModelFromUrl() {}
  getLoadedContextInfo() { return {n_ctx: 2048, n_ctx_train: 32768}; }
  isMultithread() { return false; }
  isSupportWebGPU() { return false; }
  async createChatCompletion(o) {
    (globalThis.engineCalls ??= []).push(JSON.parse(JSON.stringify({messages: o.messages, tools: (o.tools ?? []).map((t) => t.function.name),
                                                                     choice: o.tool_choice ?? null, stream: !!o.stream})));
    if (!o.stream) return {choices: [{message: {role: 'assistant', content: '', tool_calls: [
      {id: 'c1', type: 'function', function: {name: 'find', arguments: '{"kind": "onto"}'}},
      {id: 'c2', type: 'function', function: {name: 'delete_repo', arguments: '{}'}}]}}], usage: {completion_tokens: 12}};
    o.onData({choices: [{delta: {content: '台帳は onto の docs/graph.json'}}]});
  }
}"""


def test_chat_in_chromium_with_pyodide_and_a_gif(tmp_path):
    """💬 In Chromium, Pyodide runs chat.py: typed and tapped commands, a typo, MCP, the cross-repo index, /show, the 📇 index's 💬 button, raw HTML stays text, and
    🤖 /ask runs llama.cpp (wllama) in the page — on a 1.2 MB model in place of the real one; 🔌 /mcp talks to the page's MCP
    server (the lab's code; PokéAPI from its fixture), and ⚖️ Jev narrows what /ask offers, the calls a model makes going through
    it (an engine that answers with tool calls stands in for the model there).
    Pyodide and wllama come from jsDelivr; CHAT_MIRROR=DIR serves them from DIR/pyodide/ and DIR/wllama/ (the esm folder), the model
    from DIR/model.gguf (or CHAT_MODEL_FIXTURE), otherwise the fixed test weights are staged before opening the context;
    TalkCompress's files from DIR/talkcompress/ (then /compress runs it). Frames go to
    test-results/chat/chat-conversation-<UTC>.gif."""
    from pswlib import gif as psw_gif
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    import base64, os
    from btk import serve_static
    from btklib import gif_recorder

    mirror = Path(os.environ['CHAT_MIRROR']) if os.environ.get('CHAT_MIRROR') else None
    cors = {'access-control-allow-origin': '*', 'access-control-expose-headers': 'content-length, content-range, etag'}
    kinds = {'.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json'}
    native_records, _, native_archive = _native_epsilon_archive_fixture()
    native_commit = CHAT_INDEX["commits"]["Aoi"]
    native_url = CHAT.cli_args.github_links(f"{PAGES.OWNER}/Aoi", ref=native_commit, path=CHAT.EPS_ARCHIVE_PATH)["raw"]
    archive_requests = []
    archive_bad = False

    def route(r):
        url = r.request.url
        for key in ('pyodide', 'wllama'):
            if url.startswith(CHAT.RUNTIME[key]):
                name = url[len(CHAT.RUNTIME[key]):].split('?')[0]
                if not mirror or not (mirror / key / name).is_file():
                    return r.continue_()
                return r.fulfill(path=str(mirror / key / name), headers={'content-type': kinds.get(Path(name).suffix, 'application/octet-stream'), **cors})
        if url.startswith(CHAT.RUNTIME['model']):
            return r.fulfill(path=str(story_fixture), headers={'content-type': 'application/octet-stream', **cors})
        if url == native_url:
            archive_requests.append(url)
            return r.fulfill(body=native_archive[:-1] if archive_bad else native_archive, headers=cors)
        if url.startswith('https://raw.githubusercontent.com/'):
            return r.fulfill(body=_chat_fetch(url), headers=cors)
        answer = next((answer for piece, answer in OPEN_API_ANSWERS.items() if piece in url), None)
        if answer is not None:                                             # 🌐 a keyless API, answered with CORS as it does
            return r.fulfill(body=json.dumps(answer), content_type='application/json', headers=cors)
        if url.startswith('https://pokeapi.co/api/v2/pokemon/') and LAB_CHECKOUT.exists():   # 🐾 PokéAPI answered from the lab's fixture
            try:
                return r.fulfill(body=_lab_fetch(url), content_type='application/json', headers=cors)
            except OSError:
                return r.fulfill(status=404, body='', headers=cors)
        return r.abort()

    def local_media(r):
        name = r.request.url.split('/media/chat/', 1)[1]
        if name == 'index.json':
            from scripts import discovery
            old = native_records[0]
            index = CHAT_INDEX | {'scan_errors': {'onto': 'truncated_tree', 'Broken': 'unavailable'},
                                  'files': [*CHAT_INDEX['files'], ['Aoi', old['path'], old['bytes']],
                                            ['Aoi', CHAT.EPS_ARCHIVE_PATH, len(native_archive)]],
                                  'epsilon_archive': CHAT.eps_archive_receipt(native_archive, native_commit, len(native_archive)),
                                  'pdf_discovery': discovery.pdf_receipt(DISCOVERY_TEST_REPORT + DISCOVERY_SHARED_SOURCE_REPORT, CHAT_INDEX['commits']['Aoi'], CHAT.toon.parse_toon)}
            return r.fulfill(body=json.dumps(index), content_type='application/json')
        if mirror and name.startswith('talkcompress/') and (mirror / name).is_file():
            return r.fulfill(path=str(mirror / name))
        if name.startswith('lab/') and (LAB_CHECKOUT / name[4:]).is_file():   # 🔌 the lab's code, as record_chat copies it
            return r.fulfill(path=str(LAB_CHECKOUT / name[4:]))
        return r.fulfill(status=404, body='')

    with serve_static(SITE) as origin:
        base, frames, errors = f'{origin}/', [], []
        with sync_api.sync_playwright() as playwright:
            try:
                browser = gif_recorder.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f'Chromium is not installed: {exc}')
            story_fixture = _stage_chat_story_fixture(tmp_path, mirror)
            context = browser.new_context(viewport={'width': 640, 'height': 800})
            context.route(lambda url: url.startswith('https://'), route)      # (a 'https://**' glob misses the dynamic import)
            context.route(lambda url: '/media/chat/' in url, local_media)      # the context's routes reach wllama's workers too
            # Capture only the proposed handoff at the Worker boundary, not other conversation traffic.
            model_requests = []
            context.on('request', lambda request: model_requests.append(request.url)
                       if request.url.startswith((CHAT.RUNTIME['model'], CHAT.RUNTIME['lite'])) else None)
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            # A direct/deferred PDF route can cold-start the same local Pyodide room,
            # not a model or a second search engine.
            page.goto(base + 'tools/#pdf-studio')
            pdf_search = page.locator('#pdf-reference-search')
            pdf_search.wait_for(timeout=180_000)
            assert not pdf_search.evaluate("detail => detail.open")
            pdf_form = page.locator('#pdf-reference-form')
            assert pdf_form.is_hidden()
            pdf_search.locator(':scope > summary').press('Enter')
            pdf_form.wait_for(timeout=180_000)
            pdf_form.locator('[name=query]').fill('設立認証申請書')
            pdf_form.locator('button[type=submit]').click()
            pdf_result = pdf_form.locator('[data-discovery-results] li a', has_text='設立認証申請書')
            pdf_result.wait_for(timeout=180_000)
            assert '/Aoi/blob/' in pdf_result.get_attribute('href')
            assert '提出可否未確認' in pdf_form.locator('[data-discovery-results]').inner_text()
            assert not model_requests
            # Existing Tools home uses precisely the same room, independently.
            page.evaluate("location.hash = '#home'")
            form = page.locator('#portfolio-discovery-form')
            form.wait_for()
            for width in (320, 1280):
                page.set_viewport_size({'width': width, 'height': 800})
                page.select_option('#discovery-kind', 'workshop')
                page.fill('#discovery-query', 'calculator')
                form.locator('button[type=submit]').click()
                page.wait_for_function("() => document.querySelector('#discovery-results li a')?.getAttribute('href') === '#unit-studio'", timeout=180_000)
                assert not model_requests
                assert page.locator('#discovery-results li').first.get_attribute('data-discovery-match') in ('label', 'metadata')
                assert page.locator('#discovery-query').bounding_box()['width'] <= width
                # 🧰 #1220: after a search fills the topic options in, no control stretches past the form's frame.
                form_box = form.bounding_box()
                for selector in ('#discovery-query', '#discovery-kind', '#discovery-topic'):
                    box = page.locator(selector).bounding_box()
                    assert box and form_box and box['x'] >= form_box['x'] - 1, (width, selector, box, form_box)
                    assert box['x'] + box['width'] <= form_box['x'] + form_box['width'] + 1, (width, selector, box, form_box)
            page.select_option('#discovery-kind', 'topic')
            page.select_option('#discovery-topic', 'Tool:unit-studio')
            page.fill('#discovery-query', '手書き')
            form.locator('button[type=submit]').click()
            page.wait_for_function("() => document.querySelector('#discovery-results li a')?.getAttribute('href') === '#unit-studio'", timeout=180_000)
            assert '手書き' in page.locator('#discovery-results li').first.inner_text()
            page.locator('#discovery-results li a').first.click()
            page.wait_for_url(base + 'tools/#unit-studio')
            assert not model_requests
            page.goto(base + 'tools/#home')
            page.select_option('#discovery-kind', 'form')
            page.select_option('#discovery-topic', '')
            page.fill('#discovery-query', 'NPO 法人 設立')
            form.locator('button[type=submit]').click()
            page.wait_for_function("() => document.querySelector('#discovery-results li a')?.href.includes('/Aoi/blob/')", timeout=180_000)
            assert '設立認証申請書' in page.locator('#discovery-results').inner_text()
            assert '提出可否未確認' in page.locator('#discovery-results').inner_text()
            assert not model_requests
            # One official source group must be discoverable by its shared title,
            # and both batch-specific forms must remain selectable within it.
            topic = page.locator('#discovery-topic')
            assert topic.locator('option', has_text='都営住宅居住者関係').count() == 1
            assert topic.locator('option', has_text='住宅の収入再認定').count() == 0
            topic.select_option(label='都営住宅居住者関係')
            for term, expected in (('収入再認定', '住宅収入再認定請求書'),
                                   ('長期不在', '住宅長期不在届')):
                page.fill('#discovery-query', term)
                form.locator('button[type=submit]').click()
                page.locator('#discovery-results li a', has_text=expected).wait_for(timeout=180_000)
                assert topic.locator('option:checked').inner_text() == '都営住宅居住者関係'
            assert not model_requests
            # The deferred PDF workshop has the same local search with its own scope and results.
            home_query = page.locator('#discovery-query').input_value()
            page.evaluate("location.hash = '#pdf-studio'")
            pdf_search = page.locator('#pdf-reference-search')
            pdf_search.wait_for(timeout=180_000)
            if not pdf_search.evaluate("detail => detail.open"):
                pdf_search.locator(':scope > summary').press('Enter')
            pdf_form = page.locator('#pdf-reference-form')
            pdf_form.wait_for(timeout=180_000)
            for width in (320, 1280):
                page.set_viewport_size({'width': width, 'height': 800})
                pdf_form.locator('[name=query]').fill('長期不在')
                pdf_form.locator('button[type=submit]').click()
                result = pdf_form.locator('[data-discovery-results] li a', has_text='住宅長期不在届')
                result.wait_for(timeout=180_000)
                assert '/Aoi/blob/' in result.get_attribute('href')
                assert '提出可否未確認' in pdf_form.locator('[data-discovery-results]').inner_text()
                assert pdf_form.locator('[name=query]').bounding_box()['width'] <= width
                assert pdf_form.locator('[name=kind]').input_value() == 'form'
                assert pdf_form.locator('[name=topic] option').evaluate_all(
                    "(options) => options.every(o => o.value === 'Tool:pdf-studio' || o.value.startsWith('PdfSource:'))")
                assert not model_requests
            page.evaluate("location.hash = '#home'")
            page.locator('#portfolio-discovery-form').wait_for()
            assert page.locator('#discovery-query').input_value() == home_query
            assert page.locator('#discovery-topic option:checked').inner_text() == '都営住宅居住者関係'
            page.set_viewport_size({'width': 640, 'height': 800})
            page.goto(base + 'tools/#chat')                                   # 🧰 the one screen's chat panel
            page.wait_for_function('() => document.documentElement.dataset.chatReady === "true"', timeout=180_000)
            status = page.locator('[data-chat-status]').text_content()
            assert status.startswith('✅ 🐍 3.') and f'🔎 {len(CHAT_INDEX["files"]) + 2} files' in status, status
            assert not archive_requests  # no implicit full native archive download
            send = page.get_by_role('button', name='送信', exact=True)
            chat_input = page.locator('[data-chat-input]')
            assert chat_input.get_attribute('aria-label') == '💬 メッセージ'
            for width in (320, 1280):
                page.set_viewport_size({'width': width, 'height': 800})
                assert send.inner_text() == '📤'
                button_box, input_box = send.bounding_box(), chat_input.bounding_box()
                assert button_box and input_box and button_box['height'] < input_box['height']
                assert abs(button_box['y'] + button_box['height'] - input_box['y'] - input_box['height']) <= 1
            page.set_viewport_size({'width': 640, 'height': 800})
            frames.append((page.screenshot(), '💬 ' + status))
            bot = page.locator('[data-chat-who="bot"]')

            def say(text, expect, *, tap=None, done=None):
                count = bot.count()
                if tap:
                    page.locator(tap).click()
                else:
                    page.fill('[data-chat-input]', text)
                    page.press('[data-chat-input]', 'Enter')
                # 💬 PySaiyanWeBoo's chat shows ⏳ at once and re-enables Send when the answer is in
                page.wait_for_function('n => document.querySelectorAll("[data-chat-who=bot]").length > n'
                                       ' && !document.querySelector("[data-chat-send]").disabled', arg=count, timeout=300_000)
                if done:
                    try:
                        page.wait_for_function('t => document.querySelector("[data-chat-who=bot]:last-child").textContent.includes(t)',
                                               arg=done, timeout=300_000)
                    except sync_api.TimeoutError:   # 🔎 say what the bot showed instead
                        raise AssertionError((text, done, bot.last.inner_text(), page.locator('[data-chat-status]').text_content(),
                                              page.evaluate('[navigator.deviceMemory, performance.memory?.jsHeapSizeLimit]'))) from None
                reply = bot.last.inner_text()
                assert expect in reply, (text, reply)
                frames.append((page.screenshot(), f'💬 {text or tap}'[:120]))
                return reply

            say('/flow 入力 > 圧縮 > 出力', 'flowchart TB')
            say('/flwo a', 'もしかして /flow')
            say('', '/mcp', tap='.ui-chat-chips [data-chat-say="/help"]')                   # ❓ a chip of the header's chat: what it answers
            page.goto(base + 'tools/#motion')                                                  # 📍 the chat comes along to another tool: what is this one?
            here = say('', '📍 🎬 動画・GIF工房', tap='.ui-chat-chips [data-chat-say="/here"]')
            card = next(card for card in PAGES._front_module().PORTAL if card.get('id') == 'motion')   # … what its card says of it
            assert card['text'].split('。')[0] in here and page.evaluate('uiViews.current') == 'motion', here
            say('/mcp', 'fetch_pokemon')                                                    # 🔌 the page's MCP server
            say('/mcp fetch_pokemon {"name": "ditto"}', 'imposter')
            say('/mcp Q6607 って何', '撥弦楽器')                               # 🗣️ in words; 🕸️ two requests from the page (the item, its labels)
            say('/mcp log', 'tools/call 2')
            assert '部分取得 1 件・取得不可 1 件' in say('onto', 'docs/graph.json')
            assert '部分取得 1 件' in say('/find missing --repo onto', '0 件（索引内）')
            assert '取得不可 1 件' in say('/find --repo Broken', '0 件（索引内）')
            assert '⚠️' not in say('/find missing --repo Aoi', '0 件（索引内）')
            say('/show onto/docs/graph.json', '🧬 nodes 2')
            # The same browser Pyodide room uses compact native metadata for
            # search and the exact pinned source only after an explicit show.
            ident = 'results-physical/daily'
            target = 'Aoi/' + CHAT.EPS_ARCHIVE_PATH + '#' + ident
            say('/find ' + ident + ' --repo Aoi', CHAT.EPS_ARCHIVE_PATH + '#' + ident)
            assert not archive_requests and not model_requests
            shown = say('/show ' + target, 'signed')
            assert 'float' in shown and ' · TOON' in shown
            assert archive_requests == [native_url] and not model_requests
            archive_bad = True
            say('/show ' + target, 'ValueError')
            assert archive_requests == [native_url, native_url] and not model_requests
            archive_bad = False
            say('/onto ギター', '6弦標準')                                     # 🧬 OnTautoLogy (ontautology.py) in Pyodide
            for final_answer, expected in [('n', '確認できなかった'), ('y', '🎯 それは ギター')]:
                question = say('/guess', 'Q1')
                for _ in range(10):
                    if '候補は ギター' in question:
                        break
                    element = re.search(r'『(.+?)』', question).group(1)
                    question = say('y' if element in CHAT_CONCEPTS['concepts']['ギター']['elements'] else 'n', 'Q')
                assert '候補は ギター' in question and '🎯 それは' not in question
                say(final_answer, expected)
            say('/olnm calc 6 mul 7', '42')                                  # 🧷 OLNM (olnm.py) in Pyodide
            say('/olnm show gp', 'git push')
            compress = mirror and (mirror / 'talkcompress').is_dir()
            say('/compress As soon as possible, please send me the report.', 'ASAP' if compress else '⏸ 会話を短くする部品')
            say('/md <img src=x onerror="window.pwned=1"> **ok**', '<img src=x')
            assert page.evaluate('() => window.pwned') is None and bot.last.locator('img').count() == 0
            page.goto(base + 'tools/#chat')
            asked = say('/ask TaxOntOy って何？', 'tok/s', done='tok/s')                 # 🤖 llama.cpp answered in the page
            assert '🤖 ' + CHAT.RUNTIME['model'].rsplit('/', 1)[-1] in asked and ' tokens · ' in asked, asked
            # Real pinned llama.cpp fixture tests the model/receipt handoff, not the quality of its answer.
            toon_answer = say('/ask TOONの配列の書き方は？', '書き方の手引き', done='tok/s')
            assert '📗 添付した資料' in toon_answer and 'tok/s' in toon_answer
            cards = bot.last.locator('details[data-chat-sources]')
            sync_api.expect(cards).to_have_count(1)
            guide = cards.locator('a[href$="#better-than-word"]')
            sync_api.expect(guide).to_be_visible()
            cards.locator('summary').click()
            sync_api.expect(guide).to_be_hidden()
            cards.locator('summary').click()
            sync_api.expect(guide).to_be_visible()
            for width, scope, expected in ((320, 'bubble', '必須'), (1280, 'input', '任意（必須ではない）')):
                page.set_viewport_size({'width': width, 'height': 800})
                say(f'/ask TOON ui-mock {scope} textは必須？', f'text: {expected}', done='tok/s')
                assert bot.last.locator('details:not([open])').count() >= 1
                assert bot.last.locator('a[href*="ascii_artist/blob/"]').count() == 1
            page.set_viewport_size({'width': 640, 'height': 800})
            page.goto(base + 'tools/#chat')                                # 📇 the index: it is under the open chat on this narrow window, so ✕;
            page.click('.ui-chrome [data-chat-shut]')                      # a step's 💬 button opens the chat again and sends
            page.click('#chat [data-chat-record] > summary')               # 🧾 the examples to try and record are a closed fold
            page.select_option('select[data-ui-choice]', '1')               # 🎨 ASCII art
            frames.append((page.screenshot(), '📇 索引 · 🎨 ASCII art'))
            say('', 'cross-repo chat', tap='.ui-step [data-chat-say^="/box"]')
            for label in ('Format', '例えば'):
                say(f'/box {label}', label)
                box = bot.last.locator('.ascii-artist-box')
                assert box.inner_text() == label
                assert box.evaluate("(box) => getComputedStyle(box).borderStyle") == 'solid'
            assert page.evaluate("document.querySelector('.ui-chrome [data-menu=chat]').open") and errors == [], errors
            tooled = context.new_page()                                            # 🔧 an engine that answers with tool calls
            tooled.route(lambda url: url.startswith(CHAT.RUNTIME['wllama'] + 'index.js'), lambda r: r.fulfill(
                content_type='text/javascript', headers=cors, body=TOOL_ENGINE))
            tooled.on('pageerror', lambda error: errors.append(str(error)))
            tooled.goto(base + 'tools/#chat')
            tooled.wait_for_function('() => document.documentElement.dataset.chatReady === "true"', timeout=180_000)
            tooled.fill('[data-chat-input]', '/ask オントロジーの台帳はどのリポジトリ？')         # ⚖️ Jev: github → find · show
            tooled.press('[data-chat-input]', 'Enter')
            tooled.wait_for_function('() => document.querySelector("[data-chat-who=bot]:last-child")?.textContent.includes("tok/s")',
                                     timeout=300_000)
            answer = tooled.locator('[data-chat-who="bot"]').last.inner_text()
            assert '⚖️ Jev github → fetch_github_repo · find · show' in answer and '🔧 ✅ find {"kind": "onto"}' in answer, answer
            assert '🔧 ❌ delete_repo {}' in answer and '台帳は onto' in answer, answer
            first, final = tooled.evaluate('globalThis.engineCalls')
            assert first['tools'] == ['fetch_github_repo', 'find', 'show'] and first['choice'] == 'auto' and not first['stream']
            results = [m['content'] for m in final['messages'] if m['role'] == 'tool']
            assert 'docs/graph.json' in results[0] and '渡していない道具' in results[1] and final['choice'] == 'none', final
            frames.append((tooled.screenshot(), '⚖️ Jev → 🔌 MCP find'))
            assert errors == [], errors
            recorder = browser.new_page()
            recorder.set_content(psw_gif.gif_recorder_document())
            recorder.evaluate('o => { window.rec = new UiGif.Recorder(o); }', {'width': 640, 'height': 800, 'caption': 32})
            recorder.evaluate('items => rec.add(items)', [{'png': base64.b64encode(png).decode('ascii'), 'caption': caption,
                                                           'ok': True, 'delay': 1200} for png, caption in frames])
            gif = base64.b64decode(recorder.evaluate('() => rec.encodeBase64({})')['gif'])
            browser.close()
    target = gif_recorder.gif_targets(ROOT / 'test-results' / 'chat', ['chat-conversation'], run_details=['timestamp'])
    target['chat-conversation'].write_bytes(gif)
    assert gif[:6] == b'GIF89a'

def _page_rows(tmp_path, view, layout) -> None:
    """🗺️ docs/site.md under ``tmp_path`` with its 🗺️ Page TOON (``view``, ``layout``) written anew, the rest as written."""
    toon = _front()._rich_markdown()._toon()
    text = SITE_READ('docs/site.md')
    head, _, rest = text.partition('## 🗺️ Page\n')
    prose, fence, tail = rest.partition('```toon\n')
    _old, _, after = tail.partition('\n```\n')
    (tmp_path / 'docs').mkdir(parents=True, exist_ok=True)
    (tmp_path / 'docs/front-profile-projects.toon').write_bytes((ROOT / 'docs/front-profile-projects.toon').read_bytes())
    (tmp_path / 'docs/site.md').write_text(f"{head}## 🗺️ Page\n{prose}{fence}{toon.dump_toon({'view': view, 'layout': layout})}```\n{after}",
                                            encoding='utf-8')


def test_documents_of_the_page_rows_become_sections_of_the_front_page(tmp_path):
    """📄 The manuscript's 🗺️ Page rows order the built-in sections and reviewed Markdown on the same page, with their headings."""
    front = _front()
    page = front.document()
    assert '@@DOCUMENTS@@' not in page and 'class="container document"' not in page          # 🗓️ no document rows on the page today
    two = front.documents_html(ROOT, [{'id': 'readme', 'title': '📘 Rich', 'source': 'docs/rich-markdown.md'},
                                      {'id': 'ssot', 'title': '📚 SSOT', 'source': 'docs/ssot.md', 'note': 'a <note>'}])
    assert two.count('<article class="document-markdown">') == 2 and '<section id="ssot" class="container document"' in two
    assert '<article class="document-markdown"><div lang="ja">' in two
    assert '<p class="section-sub">a &lt;note&gt;</p>' in two and two.count('section-sub') == 1
    ja_note = front.documents_html(ROOT, [{'id': 'ssot', 'title': 't', 'source': 'docs/ssot.md', 'note': '日本語メモ'}])
    assert '<p class="section-sub" lang="ja">日本語メモ</p>' in ja_note
    assert front.documents_html(ROOT, []) == ''
    for bad in ({'id': 'readme'}, [{'id': 'Weekly', 'title': 't', 'source': 'docs/ssot.md'}], [{'id': 'a', 'title': 't', 'source': 'docs/ssot.md', 'url': 'x'}],
                [{'id': 'a', 'title': 't', 'source': 'docs/ssot.md'}] * 2, [{'id': 'a', 'title': '', 'source': 'docs/ssot.md'}]):
        with pytest.raises(ValueError):
            front.documents_html(ROOT, bad)
    # ✍️ Move the document before the built-in sections and intro after them, and rename a heading: the manuscript alone.
    layout = [dict(row) for row in front.manuscript(ROOT)['layout']]
    layout = [{'id': 'ssot', 'title': '📚 SSOT', 'title_ja': '', 'note': '', 'note_ja': '', 'source': 'docs/ssot.md'}, *layout[1:], layout[0]]
    next(row for row in layout if row['id'] == 'tools').update(title='🧰 Kit', title_ja='🧰 道具箱', note='', note_ja='')
    _page_rows(tmp_path, 'markdown', layout)
    for name in ('api/repos.json', 'docs/ssot.md', 'docs/intro.ja.md'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes())
    native_path = tmp_path / front.FRONT_DATA
    codec = front._rich_markdown()._toon()
    native = codec.parse_toon(native_path.read_text(encoding="utf-8"))
    native["profile"]["headline"] = 'Updated & "quoted" profile'
    native_path.write_text(codec.dump_toon(native), encoding="utf-8")
    reordered = front.document(tmp_path)
    assert '<meta name="description" content="Updated &amp; &quot;quoted&quot; profile">' in reordered
    offsets = [reordered.index(f'<section id="{row["id"]}"') for row in layout]
    assert offsets == sorted(offsets)
    tools = reordered[reordered.index('<section id="tools"'):]
    assert '🧰 Kit' in tools[:tools.index('</h2>')] and '🧰 道具箱' in tools[:tools.index('</h2>')] and '🧰 Tools' not in tools[:tools.index('</h2>')]
    config = json.loads(re.search(r'id="page-data">(.*?)</script>', reordered, re.S)[1])
    assert config['defaultViewMode'] == 'markdown'


@pytest.mark.parametrize('change', ['duplicate', 'unknown', 'missing', 'document-id', 'source', 'untitled', 'mode', 'too-many'])
def test_page_rows_refuse_invalid_sections(tmp_path, change):
    """🗺️ A broken 🗺️ Page row stops the build: each built-in section once, a title on each, eight documents at most."""
    front = _front()
    layout, view = [dict(row) for row in front.manuscript(ROOT)['layout']], 'modern'
    blank = {'title': 'Extra', 'title_ja': '', 'note': '', 'note_ja': '', 'source': ''}
    layout.append({**blank, 'id': 'ssot', 'source': 'docs/ssot.md'})          # 📄 one document row to break
    if change == 'duplicate':
        layout.append({**blank, 'id': 'profile'})
    elif change == 'unknown':
        layout[0]['id'] = 'missing-renderer'
    elif change == 'missing':
        layout.pop(0)
    elif change == 'document-id':
        layout[-1]['id'] = 'projects'
    elif change == 'source':
        layout[-1]['source'] = ''
    elif change == 'untitled':
        next(row for row in layout if row['id'] == 'profile')['title'] = ''
    elif change == 'mode':
        view = 'unknown'
    else:
        layout += [{**blank, 'id': f'extra-{i}', 'source': 'docs/ssot.md'} for i in range(8)]
    _page_rows(tmp_path, view, layout)
    with pytest.raises(ValueError):
        _mode, entries = front.site_layout(tmp_path)
        front.documents_html(ROOT, [entry for kind, entry in entries if kind == 'document'])


def test_the_front_page_carries_the_shared_header_side_and_foot():
    """🧰 The front page has the parts every tool page has (add_site_chrome): the board reads its description, 🔗 its links, no 🏠
    (it is the home), ☰ ⋯ at the side, and the foot with 🚪 every tool, 🐦 X and 📦 its own size; its old nav, contact and footer are gone."""
    import re
    page = (SITE / 'index.html').read_text(encoding='utf-8')
    body = re.search(r'<body[^>]*>', page)
    assert page[body.end():].startswith('<div class="ui-chrome ui-world-head" id="tools-chrome" data-ui-chrome-startup data-ui-chrome lang="en" data-words="')   # 🌐 an English page: its chrome starts in English
    from pswlib.chrome import CHROME_STARTUP_JS
    from pswlib.shared import classic_script
    startup = classic_script(CHROME_STARTUP_JS)
    assert page.count(startup) == 1 and page.index('site-chrome.css') < page.index(startup) < page.index('</head>') < page.index('<body')
    assert page.count('data-ui-chrome-placeholder translate="no"') == 1
    assert page.count('<div class="ui-chrome ') == 1 and page.count('class="ui-door-foot">') == 1 and page.count('class="ui-world-home"') == 1
    assert page.count('<footer class="ui-door-foot">') == 1   # 🚪 the foot is the page's footer landmark (#620)
    board = page[body.end():page.index('<nav class="ui-world-tools">')]
    from html import escape
    headline = _canonical_front_data()["profile"]["headline"]
    assert f'<meta name="description" content="{escape(headline)}">' in page
    assert '>MYON<' in board and escape(headline) in board
    assert all(href in page for href in ('https://github.com/myon-bioinformatics', 'https://lit.link/myon123', 'https://linktr.ee/myon123'))
    size = re.search(r'<span class="ui-door-size"[^>]*>📦 (\d+) KB</span>', page)
    assert size and abs(int(size[1]) - len(page.encode('utf-8')) / 1024) <= 1 and 'href="https://x.com/myonitbusiness"' in page
    assert '<nav class="nav">' not in page and 'site-footer"' not in page and '📬 Contact' not in page
    assert 'class="ui-gaze"' not in page and '<a class="ui-world-home"' in page[body.end():page.index('<nav class="ui-world-tools">')]
    assert 'value="./tools/#chat"' in page or './tools/#chat' in page                       # 🚪 the doors lead from the root
    assert 'data-ui-read-cache="./tools/vendor/pswb/js/sfx.js"' in page
    assert 'data-ui-read-cache="../tools/vendor/pswb/js/sfx.js"' in (SITE / 'tools/index.html').read_text(encoding='utf-8')



def test_progress_bell_uses_shared_header_and_emoji_states(monkeypatch):
    published = {path: PAGES.progress_tool(path) for path in ("index.html", PAGES.SHELL_PAGE)}
    monkeypatch.setattr(PAGES, "progress_states", lambda: {"judgment": "todo", "maps": "doing", "listen-compose": "done"})
    root = PAGES.progress_tool("index.html")
    shell = PAGES.progress_tool(PAGES.SHELL_PAGE)
    assert root["slot"] == shell["slot"] == "head"
    assert [row["href"] for row in root["links"]] == ["./tools/#judgment", "./tools/#maps", "./tools/#listen-compose"]
    assert [row["href"] for row in shell["links"]] == ["#judgment", "#maps", "#listen-compose"]
    assert [row["label"].split(" ", 1)[0] for row in shell["links"]] == ["⏳", "🔄", "✅"]
    assert all(not any(state in row["label"] for state in ("todo", "doing", "done")) for row in shell["links"])
    for path in ("index.html", PAGES.SHELL_PAGE):
        page = (SITE / path).read_text(encoding="utf-8")
        header = page.split('<nav class="ui-world-tools">', 1)[1].split("</nav>", 1)[0]
        from pswlib.chrome_icons import icon_html
        assert header.count(icon_html("🔔") + "</summary>") == 1
        assert "ui-search-bell" not in page
        for link in published[path].get("links", []):
            assert f'href="{link["href"]}"' in header and link["label"] in header
        if not published[path].get("links"):
            assert published[path]["body"] in header
    monkeypatch.setattr(PAGES, "progress_states", dict)
    assert PAGES.progress_tool("index.html") == {"label": "通知", "label_en": "Notifications", "slot": "head", "body": "通知はありません"}


def test_a_tool_page_board_reads_its_card():
    """🧰 The board of a page starts with what the page says of itself (PySaiyanWeBoo board_sentences: a sentence per item, up to three,
    120 characters each), then the cards (tools_site); 🏠 leads to them, including the front page itself."""
    site = PAGES.tools_site('../../')
    assert site['items'][0]['text'] == PAGES.load_module('front_page', 'scripts/front_page.py').PORTAL[0]['title'] and site['home'] == '../../index.html#tools'
    assert PAGES.tools_site('./')['home'] == './index.html#tools' and site['door'][0]['href'] == '../../index.html#tools'
    switches = [row for row in site['settings'] if 'on' in row]
    assert [row for row in site['settings'] if 'href' in row] == [
        {'label': '🙂 丸顔編集工房', 'href': '../../tools/#round-face-studio'}]
    assert {'label': '🙂 丸顔編集工房', 'href': './tools/#round-face-studio'} in PAGES.tools_site('./')['settings']
    assert site['words']['丸顔編集工房'][0] == 'Round-face studio'
    assert site['table_spacing'] == 'narrow'
    assert 'pswb-table-spacing' not in str(site['spell'])
    assert 'pswb-face' not in str(site['spell']) and 'pswb-header-face' not in str(site['spell'])
    assert PAGES.tools_site('./')['face_preference'] == site['face_preference'] == 'myon-portfolio'
    assert 'font:16px/1.6 var(--ui-font,Meiryo,メイリオ,sans-serif)' in (ROOT / 'scripts/front_page.py').read_text(encoding='utf-8')
    # 🔘 every page's header has the 🔘 button with the switch for the SI base value after a unit (on to start); its words are in 🌐's languages, and off hides the note by CSS alone
    assert [{k: row[k] for k in ('label', 'key', 'on')} for row in switches] == [{'label': '🧭 SI 基本単位での値', 'key': 'si', 'on': True}, {'label': '🔥 先に温める', 'key': 'warm', 'on': False}] and site['words']['先に温める'][0] == 'Warm up ahead' and site['words']['SI 基本単位での値'][0] == 'Value in SI base units'
    rich = _front()._rich_markdown()
    # 🪧 each switch is one of TaxOntOy's signs: its label reads back to switch.<key> from the emoji, the words or both, and
    # the site's English word is the sign's
    signs, table = rich._emoji_signs()
    assert [(row['key'], 'icon' in row) for row in switches] == [('si', True), ('warm', True)]   # 🧭 and 🔥 are the virtual world's: these show their own dot art
    assert signs.keeper('🔥', table) == 'world.fire' and signs.keeper('🧭', table) == 'world.radar' and signs.confusable(table) == {}
    for row in switches:
        name, found = 'switch.' + row['key'], signs.sign('switch.' + row['key'], table)
        shape = signs.icon(name, table)   # 🖼️ TaxOntOy says the shape (an outline from Fluent UI System Icons), DRAgoWing draws it, PSWB places it
        assert shape['schema'] == 'taxontoy-icon-path/1' and row['icon'] == rich._dragowing().static_svg().icon_svg(shape)
        assert row['icon'] == f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path d="{shape["d"]}" fill="{shape["fill"]}"/></svg>'
        assert row['label'] == rich.emoji_sign(name) == f"{found['emoji']} {found['word']}"
        assert {rich.emoji_sign_name(shown, 'switch') for shown in (row['label'], found['emoji'], found['word'], found['en'])} == {name}
        assert site['words'][found['word']][0] == found['en']
    assert signs.misused(['🔥 熱波', row['label']], table, 'switch') == [{'text': '🔥 熱波', 'emoji': '🔥', 'names': ['switch.warm']}]
    assert rich.UNIT_SI_SWITCH_CSS == ':root[data-ui-off~="si"] .md-unit-si{display:none}'
    converted = rich.render_fragment("時速 60 km/h", build_time={})
    assert 'class="md-unit-si"' in converted
    assert rich.UNIT_SI_SWITCH_CSS in rich.notation_css(converted, __import__('markdown'))
    assert rich.UNIT_SI_SWITCH_CSS not in rich.notation_css('<span class="md-unit">kg</span>', __import__('markdown'))
    assert {'emoji': '🪐', 'label': '仮想・拡張エリア', 'href': '../../tools/#worlds', 'path': ['🧰 Tools']} in site['door']
    assert not any(door['href'].startswith('../../tools/#') and door['href'].partition('#')[2] in PAGES._front_module()._places for door in site['door'])
    page = '<!doctype html><html lang="en"><head><meta name="description" content="一つ目。二つ目！ Third one. markdown.py は切らない。五つ目。"><title>T</title></head><body><main></main></body></html>'
    items = re.findall(r'<span class="ui-board-item">([^<]*)</span>', PAGES.add_site_chrome(page, 'tools/index.html', title='MYON'))
    assert items[:3] == ['一つ目。', '二つ目！', 'Third one.'] and items[3].endswith(site['items'][0]['text'].partition(' ')[2]) and len(items) <= 12


def test_the_side_door_lists_the_oss_behind_the_modules_the_site_delivers(tmp_path, monkeypatch):
    """📜 🚪 in the side lists the OSS behind the browser modules (MAKIMONO's builder, ``oss()``): those
    pipelines/pages-browser-modules.toml builds into {documents} on every page (the rich Markdown's), and into {assets} too on the
    🧰 screen. Without the builder's checkout there are none."""
    (tmp_path / 'pipelines').mkdir()
    (tmp_path / 'pipelines/pages-browser-modules.toml').write_text((ROOT / 'pipelines/pages-browser-modules.toml').read_text(encoding='utf-8'), encoding='utf-8')
    monkeypatch.setattr(PAGES, 'ROOT', tmp_path)
    PAGES.oss_doors.cache_clear()
    assert PAGES.oss_doors('{documents}') == ()                                           # no checkout: nothing to list
    builder = tmp_path / '.test-deps/makimono/tools/build/browser-modules'
    builder.mkdir(parents=True)
    (builder / 'build.py').write_text(                                                     # the builder's oss(): a row per name, as asked
        'def oss(*names):\n    return [{"name": "owner/" + n, "version": "1", "license": "MIT", "href": "https://github.com/owner/" + n} for n in names]\n',
        encoding='utf-8')
    PAGES.oss_doors.cache_clear()
    try:
        assert PAGES.oss_doors('{documents}') == ({'label': '📜 shiki', 'href': 'https://github.com/owner/shiki'},
                                                 {'label': '📜 temml', 'href': 'https://github.com/owner/temml'})
        screen = [row['label'] for row in PAGES.oss_doors('{documents}', '{assets}')]
        assert screen[:2] == ['📜 shiki', '📜 temml'] and {'📜 tone', '📜 3dmol', '📜 plotly'} <= set(screen)
        rows = PAGES.oss_doors('{documents}')
        monkeypatch.undo()                                                                 # 🧰 the real site, told those rows
        site = PAGES.tools_site('./', oss=rows)
        assert site['doors'] == list(rows) and 'doors' not in PAGES.tools_site('./')
        page = '<!doctype html><html lang="ja"><head><title>T</title></head><body><main><p>本文</p></main></body></html>'
        built = PAGES.add_site_chrome(page, 'index.html', oss=rows)
        side = built[built.index('<div class="ui-world-side">'):]
        assert '<a href="https://github.com/owner/temml">📜 temml</a>' in side and side.index('data-menu="clip"') < side.index('data-menu="door"')
        with monkeypatch.context() as front_config:
            front_config.setattr(PAGES, 'oss_doors', lambda *outputs: rows if outputs == ('{documents}',) else ())
            front_page = PAGES.render_front()['index.html'].decode('utf-8')
        front_side = front_page[front_page.index('<div class="ui-world-side">'):]
        assert 'id="home-manual"' in front_page and 'id="home-hint"' in front_page
        assert '<a href="https://github.com/owner/temml">📜 temml</a>' in front_side
    finally:
        PAGES.oss_doors.cache_clear()


def test_a_document_table_draws_its_number_columns_as_bars(tmp_path):
    """📊 table_bars: a column of numbers gets a bar per row against the column's largest; the .md itself is an ordinary table."""
    front = _front()
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs/days.md').write_text('# t\n\n| 日付 | PR |\n|---|---:|\n| 12-07 | 4 |\n| 12-08 | 8 |\n| 12-09 | 2 |\n', encoding='utf-8')
    drawn_doc = front.documents_html(tmp_path, [{'id': 'days', 'title': 't', 'source': 'docs/days.md'}])
    levels = [int(level) for level in re.findall(r'<td class="document-number" style="text-align:right">\d+<span class="skill-bar-track" aria-hidden="true">'
                                                 r'<span class="skill-bar-fill" style="--level:(\d+)%"></span></span></td>', drawn_doc)]
    assert levels == [50, 100, 25] and drawn_doc.count('document-number') == 3 and '<td>12-07</td>' in drawn_doc   # the dates keep their cells
    body = '<table><tbody>\n<tr><td>a</td><td>1,200</td><td>x</td></tr>\n<tr><td>b</td><td>300</td><td>2</td></tr>\n</tbody></table>'
    drawn = front.table_bars(body)
    assert re.findall(r'--level:(\d+)%', drawn) == ['100', '25'] and '<td>x</td>' in drawn and '<td>2</td>' in drawn   # every cell a number, or none
    # table_alignment: a column's alignment colon is its text-align on every cell; the bars stay and so does the alignment
    aligned = ('<table><tbody>\n<tr><td style="text-align:left">a</td><td style="text-align:right">1,200</td><td style="text-align:center">x</td></tr>\n'
               '<tr><td style="text-align:left">b</td><td style="text-align:right">300</td><td style="text-align:center">y</td></tr>\n</tbody></table>')
    drawn = front.table_bars(aligned)
    track = '<span class="skill-bar-track" aria-hidden="true"><span class="skill-bar-fill" style="--level:%d%%"></span></span>'
    assert drawn == ('<table><tbody>\n'
                     '<tr><td style="text-align:left">a</td><td class="document-number" style="text-align:right">1,200' + track % 100 + '</td><td style="text-align:center">x</td></tr>\n'
                     '<tr><td style="text-align:left">b</td><td class="document-number" style="text-align:right">300' + track % 25 + '</td><td style="text-align:center">y</td></tr>\n'
                     '</tbody></table>')
    plain = '<table><tbody>\n<tr><td>a</td><td> 5 </td><td></td><td>0</td></tr>\n<tr><td>b</td><td>10</td><td></td><td>0</td></tr>\n</tbody></table>'
    assert front.table_bars(plain) == ('<table><tbody>\n<tr><td>a</td><td class="document-number"> 5 ' + track % 50 + '</td><td></td><td class="document-number">0' + track % 0
                                       + '</td></tr>\n<tr><td>b</td><td class="document-number">10' + track % 100 + '</td><td></td><td class="document-number">0' + track % 0
                                       + '</td></tr>\n</tbody></table>')
    assert front.table_bars('<table><tbody>\n<tr></tr>\n<tr><td>1</td></tr>\n</tbody></table>') == '<table><tbody>\n<tr></tr>\n<tr><td>1</td></tr>\n</tbody></table>'
    assert re.findall(r'<td class="document-number" style="text-align:right">([\d,]+)<span', drawn) == ['1,200', '300']
    assert re.findall(r'--level:(\d+)%', drawn) == ['100', '25']
    assert '<td style="text-align:left">a</td>' in drawn and '<td style="text-align:center">x</td>' in drawn and '<td style="text-align:center">y</td>' in drawn
    for kept in ('<p>no table</p>', '<table><tbody>\n<tr><td>a</td><td>b</td></tr>\n</tbody></table>',
                 '<table><tbody>\n<tr><td>0</td></tr>\n</tbody></table>', '<table><tbody>\n<tr><td align="right">3</td></tr>\n</tbody></table>',
                 '<table><tbody>\n<tr><td style="text-align:right">3</td><td style="color:red">4</td></tr>\n</tbody></table>',    # another style is not ours
                 '<table><tbody>\n<tr><td style="text-align:justify">3</td></tr>\n</tbody></table>'):
        assert front.table_bars(kept) == kept


def test_the_front_page_sheet_names_only_what_the_page_can_draw():
    """🧹 Every class and id the front page's own sheet (STYLE) selects is one the page can hold: written by the generator or its
    script, or present in the built page. A rule for something nobody draws any more is dead weight on every visit."""
    front = _front()
    source = (ROOT / 'scripts/front_page.py').read_text(encoding='utf-8')
    assert source.count(front.STYLE) == 1
    drawn = source.replace(front.STYLE, '') + (SITE / 'index.html').read_text(encoding='utf-8').replace(front.STYLE, '')
    selectors = re.findall(r'(?:^|[{};])\s*([^{}@;]+?)\s*\{', re.sub(r'/\*.*?\*/', '', front.STYLE, flags=re.S))
    names = sorted(set(re.findall(r'[.#]([A-Za-z_][\w-]*)', ' '.join(selectors))))
    assert len(names) > 30 and 'skill-bar-fill' in names and 'portal-card' not in names
    unused = [name for name in names if not re.search(r'(?<![\w-])' + re.escape(name) + r'(?![\w-])', drawn)]
    assert unused == [], unused


def test_markdown_fragment_rejects_invalid_paths():
    front = _front()
    with pytest.raises(ValueError):
        front.markdown_fragment(ROOT, '../README.md')
    with pytest.raises(ValueError):
        front.markdown_fragment(ROOT, 'docs/not-found.md')


def test_front_page_renders_intro_and_rich_markdown_documents(tmp_path, monkeypatch):
    front = _front()
    intro = front.intro_section_html()
    from html import unescape

    assert '<section id="intro" class="container intro">' in intro
    headings = re.findall(r'<h2 id="intro-title"><span data-texts="([^"]+)">(.*?)</span></h2>', intro)
    assert len(headings) == intro.count('<h2') == 1
    dictionary, title = headings[0]
    assert json.loads(unescape(dictionary)) == {"en": "👋 Hello", "ja": "👋 はじめまして"}
    assert unescape(title) == "👋 Hello"
    assert '<div lang="en" data-portfolio-intro="en">' in intro
    assert '<div lang="ja" data-portfolio-intro="ja" hidden>' in intro
    (tmp_path / 'docs').mkdir()
    monkeypatch.setattr(front, "site_layout", lambda root: ("modern", [
        ("document", {"id": "rich", "title": "📝 Rich", "source": "docs/heat-pump.md"})
    ]))
    rendered = front.document(ROOT)
    assert 'class="dragowing-figure"' in rendered
    assert 'figure.dragowing-figure :is(img,svg){display:block;max-width:none!important}' in rendered
    # The top page is not sandboxed like the editor, so only Markdown and the existing fence owners can emit markup.
    (tmp_path / 'docs/rich.md').write_text('<div data-raw-marker="front">plain</div>', encoding='utf-8')
    assert '<div data-raw-marker="front">' not in front.markdown_fragment(tmp_path, 'docs/rich.md')
    with pytest.raises(ValueError, match="Markdown source"):
        front.intro_section_html(tmp_path)


def test_rich_markdown_terminal_draws_the_same_document_with_the_same_owners():
    """🖥️ The page's Markdown＋TOON in a terminal: ascii_artist figures, DRAgoWing charts, PSWB blocks and captions,
    Ironmate math and the FFSS circuit's table and stepped frames, each drawn as text by its owner, none left as source."""
    rich = _front()._rich_markdown()
    source = rich.preset_documents()["docs/site.md#handbook"]                  # 📗 gathered, as the editor opens it
    notes = [(label, path, SITE_READ(path)) for path, label in rich.simulation_entries()]
    source_pocket = SITE_READ("docs/site.md#simulation")
    (app,) = rich._app_fences(source_pocket, "simulation")                   # 🧪 the app runs in the page, not in the prose
    prose = rich.picked_out(source_pocket[:app.start()] + source_pocket[app.end():], "simulation")   # 🪄 and its topics are its cards
    pocket = prose + "".join("\n\n" + rich.toon_fence("ffss", value) for _, _, text in notes for value in rich.toon_values(text, "ffss"))
    extra = ('```toon\nblocks[1]:\n  - type: kv\n    rows[1]:\n      - [2]: 担当,myon\n```\n\n'
             '```toon\ncaption:\n  text: 字幕の一行\n```')
    plain = rich.render_terminal("# 端末\n\n" + source + "\n\n" + extra + "\n\n" + pocket, color=False, width=80)
    assert plain.startswith("端末\n══")
    # ✍ a :::samples card repeats a drawn fence as written, under its own "── n / N ✍ toon ──" line; no other source is left
    cards = re.split(r"^(?= *── \d+ / \d+ )", plain, flags=re.M)                # indented when the row sits in a fold
    assert not any("┌─ toon" in card for card in cards if " ✍ " not in card.split("\n", 1)[0]) and "┌─ mathml" not in plain, plain
    assert any("┌─ toon" in card for card in cards)
    assert "📊 " in plain and "担当  myon" in plain and "字幕の一行" in plain
    assert "| 条件 |" not in plain and "│ 条件" in plain   # the circuit's table is drawn, not left as pipes
    assert "── ⏱️ 0 ──" in plain and "\x1b[" not in plain
    assert "\x1b[" in rich.render_terminal(pocket, width=80)


def test_rich_markdown_initializes_only_selected_renderers(monkeypatch, tmp_path):
    rich = _front()._rich_markdown()
    original = rich.importlib.util.spec_from_file_location
    loaded = []

    def observe(name, *args, **kwargs):
        if name in ("rich_markdown_dragowing", "rich_markdown_entry", "makimonolib"):
            loaded.append(name)
        return original(name, *args, **kwargs)

    monkeypatch.setattr(rich.importlib.util, "spec_from_file_location", observe)
    rich._dragowing.cache_clear()
    assert "<h1>Plain</h1>" in rich.render_fragment("# Plain", build_time={})
    # 📈 DRAgoWing names the chart kinds, so it is read once; the build-time tools are not.
    assert loaded == ["rich_markdown_dragowing"]
    blocks = '```pswb-blocks\n[{"type":"text","text":"Shared block"}]\n```'
    assert '<p>Shared block</p>' in rich.render_fragment(blocks, build_time={})
    assert 'language-pswb-blocks' in rich.render_fragment(blocks, build_time={}, blocks=False)
    source = SITE_READ("docs/site.md#handbook")
    fence = re.search(r'^```toon\n"?multi-series"?:\n.*?^```$', source, re.S | re.M)[0]
    result = rich.render_fragment(fence + "\n\n" + fence, build_time={})
    assert result.count('class="dragowing-figure"') == 2
    assert loaded == ["rich_markdown_dragowing"]

    lab = tmp_path / ".test-deps/makimono"
    (lab / "modules").mkdir(parents=True)
    (lab / "makimonolib").mkdir()
    for name in ("shiki.mjs", "temml.mjs", "shiki.build.json"):
        (lab / "modules" / name).write_text('{"languages":["python"]}', encoding="utf-8")
    (lab / "makimonolib/esm.py").touch()
    monkeypatch.setattr(rich, "ROOT", tmp_path)
    extras = rich.summoned()
    assert set(extras) == {"latex", "python"}
    assert "<p>Plain</p>" in rich.render_fragment("Plain", build_time=extras)
    assert loaded == ["rich_markdown_dragowing"]
    assert not (lab / "modules/temml-bridge.mjs").exists()


def test_portfolio_worlds_share_one_engine_and_standalone_stays_self_contained():
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    import pysaiyanweboo as ui
    world = PAGES._world()
    css, js = PAGES.WORLD_ASSETS
    assert (SITE / js).read_text(encoding='utf-8') == world.WORLD_JS
    assert (SITE / css).read_text(encoding='utf-8') == '@layer components{' + world.world_base_css() + '}'
    css_link = '<link rel="stylesheet" href="./worlds/world.css">'                # 📁 under the panel's own name
    js_link = '<script type="module" src="./worlds/world.js"></script>'
    page = shell_panel('worlds')                                     # 🌍 a #panel of the one screen
    assert not (SITE / 'tools/demos').exists() and not (SITE / 'tools/worlds.html').exists()
    assert page.count(css_link) == page.count(js_link) == 1
    screen = PAGES.whole_screen(SITE)
    assert screen.index('css/bundle.css') < screen.index(css_link)
    assert world.world_base_css() not in page and world.WORLD_JS not in page
    assert page.index(js_link) < page.index('export function bindRpgWorlds') and 'tokyo-range' not in page and 'area-return' not in page
    assert page.count('class="ui-button map-point-link"') == 21
    assert page.count('id="world-switcher"') == 1 and 'id="world-favorites"' not in page and "'ui-chrome-fav'" in page   # ⭐ the header's
    for route in ('world', 'school', 'tokyo', 'london', 'paris', 'osaka', 'nagoya'):
        assert f'<option value="#{route}' in page and f'id="{route}"' in page
    assert 'id="camera"' not in page and '<option value="#camera' not in page
    assert 'id="demo-shots"' not in page
    assert 'data-world-nav' not in page and '🧰 道具' not in page
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')     # 🛗 🚪 one list of the world's places (SPACES and their specs' floors)
    from types import SimpleNamespace

    calls = []

    def read_spec(name):
        calls.append(('read', name))
        return world.example_data(name)

    def validate_spec(data):
        calls.append(('validate', data['id']))
        return world.world_validate(data)

    tree = shell.places(SimpleNamespace(example_data=read_spec, world_validate=validate_spec))
    specs = [spec for spec, _, _ in shell.SPACE_GROUPS]
    assert specs == ['overworld', 'school', 'nagoya', 'cities']
    assert calls == [(action, spec) for spec in specs for action in ('read', 'validate')]
    assert len({id(place['floors']) for place in tree}) == len(tree)
    assert [place['route'] for place in tree] == list(shell.SPACES) and [floor['label'] for floor in tree[0]['floors']][-1] == '📷 実空間×仮想'
    assert not any(place['floors'] for place in tree if place['spec'] == 'cities')                        # a city is an area: a floor of the shared map
    for spec in dict.fromkeys(place['spec'] for place in tree):
        options = re.findall(r'<option value="([^"]+)">([^<]*)</option>', shell.lift_options(tree, spec))
        assert options and len(options) == len({value for value, _ in options}) == len({label for _, label in options}), spec
    lift = shell.lift_options(tree, 'school')
    for row in ('<option value="#world:forest">🌍 村 › 🌲 森</option>', '<option value="classroom">🏫 Quiz School › 教室</option>',     # its own floors: the engine's values
                '<option value="#tokyo">🗼 パラレル東京</option>', '<option value="#world:real">🌍 村 › 📷 実空間×仮想</option>'):
        assert row in lift and page.count(row) >= 1, row
    assert '<option value="london">🎡 Reverse London</option>' in shell.lift_options(tree, 'cities')
    front = PAGES._front_module()
    assert front._places == {place['route']: place['label'] for place in tree} | {'overworld-spot-real-gate': '📷 実空間×仮想'}   # 🪐 preview routes and translations use the same places
    for name in ('school', 'overworld', 'cities'):
        world_data = world.example_data(name)
        standalone = world.world_document(world_data)
        games = world.world_game_modules([world_data])
        module = world.WORLD_JS + ('\n' + games if games else '')                # a world with no game module adds no empty line
        assert world.world_base_css() in standalone and _psw_shared.module_script(module) in standalone
        assert 'worlds/' not in standalone and './vendor/pswb/' not in standalone


def test_world_catalog_rejects_duplicates_before_rendering(monkeypatch):
    """All areas share one identity contract, including public floor routes."""
    shell = PAGES.load_module('world_shell', 'scripts/world_shell.py')
    groups = shell.SPACE_GROUPS
    for extra, message in (
        ((groups[0],), "duplicate world spec"),
        ((('other', False, (('world', '🧪 Other'),)),), "duplicate world route"),
        ((('other', False, (('other', '🏫️ Other'),)),), "duplicate world emoji"),
        ((('other', False, (('other', '🧪 quiz  school'),)),), "duplicate world name"),
        ((('other', False, (('other', '🧪 Other'), ('second', '🧩 Second'))),), "invalid world group"),
        ((('other', True, ()),), "invalid world group"),
    ):
        with pytest.raises(ValueError, match=message):
            shell._space_index(groups + extra)
    with pytest.raises(ValueError, match="must not be empty"):
        shell._space_index(())

    # Use a small checked provider to isolate the routing contract, without
    # rebuilding the world or launching a browser for these negative cases.
    from types import SimpleNamespace

    for spec, by_floor, areas in groups:
        monkeypatch.setattr(shell, 'SPACE_GROUPS', ((spec, by_floor, areas),))
        provider = SimpleNamespace(
            example_data=lambda name: {'id': name + '-wrong', 'floors': []},
            world_validate=lambda data: data,
        )
        with pytest.raises(ValueError, match="world spec ID mismatch"):
            shell.places(provider)
        if by_floor:
            for floor_ids in (
                [route for route, _ in areas[:-1]],
                [route for route, _ in areas] + ['unregistered'],
            ):
                provider.example_data = lambda name: {
                    'id': name, 'floors': [{'id': fid} for fid in floor_ids],
                }
                with pytest.raises(ValueError, match="world floor routes do not cover"):
                    shell.places(provider)


def test_each_panel_brings_the_rows_it_declares_to_the_screens_header():
    """⚙️ ⋯ A panel that declares rows (PySaiyanWeBoo chrome_rows_script; Ironmate's studios: 📋 the shelf, 💻 ⇄ 📱) gets them in the
    screen's one header while it shows, a panel that declares none gets none, and the screen tells the header which panel shows."""
    from pswlib import chrome as psw_chrome
    import pysaiyanweboo as ui
    shelf = psw_chrome.chrome_rows_script({'screen': [{'label': '📋 シェルフ', 'key': 'shelf'}], 'replaces': '#studio-head'})
    page = lambda body, head='': f'<!doctype html><html><head>{head}<title>T</title></head><body>{body}</body></html>'.encode()
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">'                    # 🔒 an app: framed
    shell = PAGES.render_shell(ui, {'tools/app/index.html': (page('<header id="studio-head">🏭</header>' + shelf, csp), 'myon-bioinformatics/App'),
                                    'tools/a/index.html': (page('<p>a</p>'), None)}).decode()
    assert '<template data-chrome-view="app" data-replaces="#studio-head">' in shell and 'data-chrome-view="a"' not in shell
    assert shell.index('<template data-chrome-view="app"') < shell.index('<section id="app"')               # the header's, not the panel's
    assert "document.dispatchEvent(new CustomEvent('ui-chrome-view',{detail:{name:view.id,root:frame?frame.contentDocument:view}}))" in shell   # PySaiyanWeBoo views
    front = PAGES.render_front()['index.html'].decode('utf-8')                                              # 🎛️ the front page declares its own
    assert psw_chrome.chrome_rows_of(_front().document())['settings'][0]['key'] == 'mode' and front.count('data-chrome-choice="mode"') >= 1


def test_a_tools_own_formats_are_rows_of_the_headers_save_and_ironmate_writes_office():
    """💾 A card says what its tool also leaves as a file (``saves``); the screen gives that tool those rows of the header's 💾 and
    answers them: CSV from the tool's own table or the blocks PySaiyanWeBoo hands over, Excel (and Word) by Ironmate's page writer
    (vendored), which takes PySaiyanWeBoo's blocks as they are. No Office XML is written here."""
    from pswlib import chrome as psw_chrome, views as psw_views
    import base64, io, random, zipfile
    import pysaiyanweboo as ui
    front = PAGES._front_module()
    saves = {tool['id']: tool['saves'] for tool in front.portal_tools() if 'saves' in tool}
    assert saves == {'simplex-cells': ('csv', 'xlsx')}   # 📝 Better than Word brings its own rows, the same formats as its 📂
    assert PAGES.SAVES == {'csv': '🧮 CSV', 'xlsx': '📊 Excel'}
    page = lambda body: f'<!doctype html><html><head><title>T</title></head><body><main>{body}</main></body></html>'
    documents, answered = PAGES.save_rows(ui, {'simplex-cells': page('<p>a</p>'), 'motion': page('<p>c</p>')})
    assert answered == {'simplex-cells': ['csv', 'xlsx']} and documents['motion'] == page('<p>c</p>')
    assert psw_chrome.chrome_rows_of(documents['simplex-cells'])['save'] == [{'label': '🧮 CSV', 'key': 'csv'}, {'label': '📊 Excel', 'key': 'xlsx'}]
    own_rows = [{'label': '📊 Excel', 'href': '#excel'}, {'label': '行列 JSON（元の順序・数式付き）', 'href': '#matrix'}]
    own = psw_chrome.chrome_rows_script({'save': own_rows, 'settings': [{'label': '🎚 x', 'key': 'x'}]})
    kept = psw_chrome.chrome_rows_of(PAGES.save_rows(ui, {'simplex-cells': page('<p>b</p>' + own)})[0]['simplex-cells'])   # a view's own declaration stays, not doubled
    assert kept['save'] == [*own_rows, {'label': '🧮 CSV', 'key': 'csv'}] and kept['settings'][0]['key'] == 'x'
    provider = '<button type="button" class="ui-button" id="xlsx-save" data-chrome-io="📊 Excel" disabled>Excel を保存</button>'
    native, answered = PAGES.save_rows(ui, {'simplex-cells': page(provider)})
    assert answered == {'simplex-cells': ['csv']}
    assert psw_chrome.chrome_rows_of(native['simplex-cells'])['save'] == [{'label': '🧮 CSV', 'key': 'csv'}]
    integrated = PAGES.render_shell(ui, {'tools/simplex-cells/index.html': (page(provider).encode(), 'myon-bioinformatics/DRAgoWing')}).decode()
    assert 'id="xlsx-save" data-chrome-io="📊 Excel"' in integrated
    assert 'data-chrome-action="xlsx"' not in integrated
    shell = PAGES.render_shell(ui, {'tools/simplex-cells/index.html': (page('<p id="downloads"></p>').encode(), 'myon-bioinformatics/DRAgoWing'),
                                    'tools/#motion': (page('<p>🎞</p>').encode(), None)}).decode()
    config = json.loads(re.search(r'<script type="application/json" id="save-config">(.*?)</script>', shell)[1])
    assert config == {'saves': {'simplex-cells': ['csv', 'xlsx']}, 'pyodide': CHAT.RUNTIME['pyodide'],
                      'sources': ['python/toon.json', 'python/xml.json', 'python/ooxml.json', 'python/room.json', 'python/unit.json', 'save/python.json']}   # 📦 only the PDF receipt gate is unique to this room
    assert room_of(config['sources']) == PAGES.save_sources()                   # 📦 the bundles together are the room's files
    assert shell.count('const office = async (kind, blocks, title, saved)') == 1 and [shell.count(f'data-chrome-action="{key}"') for key in PAGES.SAVES] == [1, 1]
    plain = PAGES.render_shell(ui, {'tools/#motion': (page('<p>🎞</p>').encode(), None)}).decode()
    plain_config = json.loads(re.search(r'<script type="application/json" id="save-config">(.*?)</script>', plain)[1])
    assert plain_config['saves'] == {} and 'data-chrome-action="xlsx"' not in plain   # no Office row without such a tool, but the room
    assert 'target.addEventListener("ui-toon", toon)' in plain                          # 📜 still answers the header's and the editor's TOON
    assert not any(mark in PAGES.SAVE_JS for mark in ('w:document', 'worksheet', '[Content_Types]')) and '"ironlib.page_ooxml", "page_file"' in PAGES.SAVE_JS
    sources = PAGES.save_sources()                                              # 🐍 the room's files are the vendored bytes
    toon_files = sorted(f'toon_format/{path.name}' for path in (ROOT / 'vendor/toon_format').iterdir()
                        if path.suffix == '.py' or path.name == 'LICENSE')
    assert sorted(sources) == ['aoi_mesh3d.py', 'aoi_pdf_text_coverage.py', 'application_assistance.py', 'ironlib/json_structure.py', 'ironlib/page_ooxml.py', 'ironlib/xlsx_ooxml.py', 'ironlib/xlsx_spec.py',
                               'ironlib/xml_structure.py', 'makimono_pyodide.py', *toon_files, 'unitcalc.py']
    # 📜 ui-toon: the same room answers PySaiyanWeBoo's TOON asks with Ironmate's reader/writer, laid out as the room lays it out
    assert 'target.addEventListener("ui-toon", toon)' in PAGES.SAVE_JS and '"dump_toon" : "parse_toon"' in PAGES.SAVE_JS
    assert '["ironlib.page_ooxml", "deck_file", [input?.deck, input?.shell]]' in PAGES.SAVE_JS
    with tempfile.TemporaryDirectory() as room:
        for name, text in sources.items():
            (Path(room) / name).parent.mkdir(parents=True, exist_ok=True)
            (Path(room) / name).write_text(text, encoding='utf-8')
        spec = importlib.util.spec_from_file_location('room_json_structure', Path(room) / 'ironlib/json_structure.py')
        structure = importlib.util.module_from_spec(spec)
        saved_toon = {name: sys.modules.pop(name) for name in list(sys.modules) if name == 'toon_format' or name.startswith('toon_format.')}
        try:
            spec.loader.exec_module(structure)
            deck = {'schema': 'ironmate-slide-deck/1', 'title': '資料', 'slides': [{'schema': 'ironmate-image-studio/1', 'width': 1280,
                    'height': 720, 'background': '#FFFFFF', 'layers': []}]}
            assert structure.parse_toon(structure.dump_toon(deck)) == deck
            # 📽 … and the slide editor's 📤 PPTX with Ironmate's deck writer, from what the page measured (op "pptx")
            spec = importlib.util.spec_from_file_location('room_page_ooxml', Path(room) / 'ironlib/page_ooxml.py')
            office = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(office)
            shell = json.loads((ROOT / 'vendor/ironlib/slide_shell.json').read_text(encoding='utf-8'))
            text = {'id': 't', 'kind': 'text', 'x': 0, 'y': 0, 'w': 400, 'h': 80, 'rotation': 0, 'opacity': 1, 'text': '題名',
                    'fill': '#000000', 'fontSize': 40, 'font': 'sans', 'mono': False, 'bold': True, 'wrap': True, 'lines': [['題名']]}
            made = office.deck_file({**deck, 'slides': [{**deck['slides'][0], 'layers': [text]}]}, shell)
            assert made['name'] == '資料.pptx' and (made['native'], made['slides']) == (1, 1)
        finally:
            for name in list(sys.modules):
                if name == 'toon_format' or name.startswith('toon_format.'):
                    sys.modules.pop(name, None)
            sys.modules.update(saved_toon)
    assert all(sources[f'ironlib/{name}.py'] == (ROOT / 'vendor/ironlib' / f'{name}.py').read_text(encoding='utf-8') for name in ('page_ooxml', 'xlsx_ooxml', 'xlsx_spec'))
    locked = {row['destination'] for row in json.loads((ROOT / 'vendor.lock.json').read_text(encoding='utf-8'))['files']}
    assert {f'vendor/{name}' for name in sources if name.startswith('ironlib/')} <= locked
    # 🧱 → 📄 the seam: what PySaiyanWeBoo reads out of its own Markdown is what Ironmate's writer takes, unchanged
    sys.path.insert(0, str(ROOT / 'vendor'))
    try:
        from ironlib import page_ooxml
    finally:
        sys.path.remove(str(ROOT / 'vendor'))
    rng = random.Random(20261209)
    value = f'{rng.randint(1, 9) / 10 ** (digits := rng.randint(1, 9)):.{digits}f}'   # A×10^-N, as a cell shows it
    blocks = psw_views.markdown_blocks('\n\n'.join(('> https://example.test/tools/#better-than-word · 2026-12-09T10:00:00.000Z', '# 巻物 & *Scroll*', 'A **bold** word.',
                                             '- one\n  - inner', f'| 名前 | 値 |\n| --- | --- |\n| a\\|b | {value} |', '```python\nprint(1)\n```')))
    assert [block['kind'] for block in blocks] == ['quote', 'heading', 'text', 'item', 'item', 'table', 'code']
    word = page_ooxml.page_file('docx', blocks, 'Better than Word', '2026-12-09T10:00:00.000Z')
    assert word['name'] == 'Better than Word.docx' and word['type'].endswith('wordprocessingml.document')
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(word['base64']))) as package:
        assert package.testzip() is None and '巻物 &amp; Scroll' in (document := package.read('word/document.xml').decode()) and 'a|b' in document
    book = page_ooxml.page_file('xlsx', [{'kind': 'table', 'rows': [['', '0', '1'], ['0', value, 'x']]}], 'ヒートマップ')
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(book['base64']))) as package:
        assert package.testzip() is None and f'<v>{float(value)!r}</v>' in package.read('xl/worksheets/sheet2.xml').decode()
    with pytest.raises(ValueError):
        page_ooxml.page_file('docx', [{'kind': 'picture'}], 't')


def test_a_tools_own_formats_are_saved_from_the_header_in_chromium_and_a_gif():
    """💾 In Chromium: a tool that offers a CSV of its own saves that as 🧮 CSV and, through Ironmate in a real Pyodide room, as
    📊 Excel. Pyodide comes from jsDelivr; CHAT_MIRROR=DIR serves the files it holds from DIR/pyodide/.
    Frames go to test-results/tool-saves/tool-saves-header-<UTC>.gif."""
    sync_api = pytest.importorskip('playwright.sync_api')
    ui = pytest.importorskip('pysaiyanweboo')
    import io, os, zipfile
    from btk import serve_static
    from btklib import gif_recorder
    mirror = Path(os.environ['CHAT_MIRROR']) if os.environ.get('CHAT_MIRROR') else None
    kinds = {'.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json'}

    def outside(r):
        url = r.request.url
        if not url.startswith(CHAT.RUNTIME['pyodide']):
            return r.abort()
        name = url[len(CHAT.RUNTIME['pyodide']):].split('?')[0]
        if not mirror or not (mirror / 'pyodide' / name).is_file():
            return r.continue_()
        return r.fulfill(path=str(mirror / 'pyodide' / name), headers={'content-type': kinds.get(Path(name).suffix, 'application/octet-stream'), 'access-control-allow-origin': '*'})

    page_of = lambda body: f'<!doctype html><html lang="ja"><head><title>T</title></head><body><main>{body}</main></body></html>'.encode()
    csv = ',0,1\r\n0,0.5,"x,y"\r\n'
    offer = ('<h1>🌡️</h1><p id="downloads"></p><script>{const a=document.createElement("a");a.download="heatmap.csv";a.textContent="heatmap.csv";'
             f'a.href=URL.createObjectURL(new Blob([{json.dumps(csv)}],{{type:"text/csv"}}));document.getElementById("downloads").append(a)}}</script>')
    shell = PAGES.render_shell(ui, {'tools/simplex-cells/index.html': (page_of(offer), 'myon-bioinformatics/DRAgoWing')})
    saved, errors, gif = {}, [], b''
    with serve_static(SITE) as origin:
        with sync_api.sync_playwright() as playwright:
            try:
                browser = gif_recorder.launch_chromium(playwright)
            except Exception as exc:  # noqa: BLE001 - no browser on this machine
                pytest.skip(f'Chromium is not installed: {exc}')
            try:
                context = browser.new_context(viewport={'width': 640, 'height': 800})
                context.route(lambda url: url.startswith('https://'), outside)
                context.route(lambda url: url.split('#')[0].split('?')[0] == f'{origin}/tools/', lambda r: r.fulfill(body=shell, content_type='text/html; charset=utf-8'))
                context.add_init_script("addEventListener('ui-chrome-action', e => (window.heard ??= {})[e.detail.key] = e.detail, true)")
                page = context.new_page()
                page.on('pageerror', lambda error: errors.append(str(error)))
                menu, said = '.ui-chrome [data-menu="save"]', '.ui-chrome [data-save-said]'

                def save(view, key, wait=15000):
                    if page.evaluate("document.querySelector('.ui-chrome [data-menu=save]').open") is False:
                        page.click(menu + ' > summary')
                    with page.expect_download(timeout=wait) as download:
                        page.click(f'{menu} [data-chrome-action="{key}"]:visible')
                    saved[view, key] = (download.value.suggested_filename, Path(download.value.path()).read_bytes())
                    assert page.locator(said).text_content() == '💾 ' + download.value.suggested_filename
                    return saved[view, key][1]

                page.goto(f'{origin}/tools/#simplex-cells')                            # 🧮 a tool with a CSV of its own
                page.wait_for_function("uiViews.current === 'simplex-cells' && document.querySelector('#simplex-cells a[download]') && document.querySelector('.ui-chrome[data-js]')")
                cam = gif_recorder.GifCamera(page)
                page.click(menu + ' > summary')
                assert page.locator(f'{menu} [data-chrome-action]:visible').evaluate_all("rows => rows.map(row => row.textContent.trim())") == ['🧮 CSV', '📊 Excel']
                cam.hold(500)
                assert save('simplex-cells', 'csv').decode('utf-8') == csv and saved['simplex-cells', 'csv'][0] == '表作成工房.csv'
                book = save('simplex-cells', 'xlsx', wait=60000)                       # the room is up: the CSV's rows, as a workbook
                with zipfile.ZipFile(io.BytesIO(book)) as made:
                    assert made.testzip() is None and saved['simplex-cells', 'xlsx'][0] == '表作成工房.xlsx'
                    sheet = made.read('xl/worksheets/sheet2.xml').decode('utf-8')
                    assert '<v>0.5</v>' in sheet and '>x,y</t>' in sheet and '<f>' not in sheet
                cam.hold(700)
                gif = gif_recorder.encode_gif(cam.shots, width=392)
            finally:
                browser.close()
    assert errors == [] and gif[:6] == b'GIF89a'
    target = gif_recorder.gif_targets(ROOT / 'test-results' / 'tool-saves', ['tool-saves-header'], run_details=['timestamp'])
    target['tool-saves-header'].write_bytes(gif)


def test_the_one_screen_keeps_one_owner_per_id():
    """🆔 Two tools of the one screen never share an id (getElementById would hand one the other's element): the portfolio's own
    panels fail the build, a tool of another repository gets ⏸ in its place; a <body> class (ui-elements) holds for its panel."""
    import pysaiyanweboo as ui
    page = lambda body, attrs='', head='': f'<!doctype html><html><head>{head}<title>T</title></head><body{attrs}>{body}</body></html>'.encode()
    with pytest.raises(ValueError, match=r"\['status'\]"):
        PAGES.render_shell(ui, {'tools/a/index.html': (page('<p id="status">'), None), 'tools/b/index.html': (page('<p id="status">'), None)})
    csp = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">'                    # 🔒 an app: framed
    shell = PAGES.render_shell(ui, {'tools/a/index.html': (page('<p id="status">'), None),
                                    'tools/simplex-cells/index.html': (page('<p id="status">'), 'myon-bioinformatics/DRAgoWing'),
                                    'tools/own/index.html': (page('<i id="own">', ' class="ui-elements"'), 'myon-bioinformatics/myon-bioinformatics'),
                                    'tools/app/index.html': (page('<p id="status"><a href="#status">s</a><a href="../a/">a</a>', head=csp), 'myon-bioinformatics/App')}).decode()
    heatmap = re.search(r'<section id="simplex-cells"[^>]*><template>(.*?)</template>', shell, re.S)[1]
    assert '⏸' in heatmap and 'id がほかとぶつかるので、ここでは開かない（status）' in heatmap and 'id="status"' not in heatmap
    assert '<section id="own" class="ui-elements" data-ui-view' in shell and '<i id="own">' in shell
    assert '<p id="status">' in shell and shell.count('id="status"') == 1
    framed = re.search(r'<section id="app"[^>]*><template><iframe[^>]*\bsrcdoc="([^"]*)"', shell, re.S)   # 🖼️ an app that owns its document: framed,
    assert framed and 'data-routes' not in shell[framed.start() - 200:framed.start()]                    # its own ids (status is the joined panel's)
    from html import unescape
    inner = unescape(framed[1])
    assert '<base href="./app/">' in inner and '<a target="_top" href="/tools/#a">' in inner and '<a href="#status">' in inner


def test_the_skip_link_is_added_once_and_only_to_a_page_with_the_header(monkeypatch):
    """⌨️ 本文へ移動 comes with the site's header once: a page that has it keeps it, a page without a header gets nothing."""
    from pswlib import page as psw_page
    import pysaiyanweboo as ui
    plain = psw_page.render_document(title='plain', theme='modern', trusted_html='<main>本文</main>')
    assert PAGES.add_skip_link(plain) == plain                                       # no header: nothing to put it in
    site = PAGES._site()
    text = 'Go <note> & "read"'
    words = {**site['words'], '本文へ移動': [text] * len(PAGES._front_module().LANGUAGES)}
    monkeypatch.setattr(PAGES, '_site', lambda: {**site, 'words': words})
    monkeypatch.setattr(psw_page, 'page_language', lambda page: 'en')
    built = PAGES.add_site_chrome(plain, 'tools/index.html', title='MYON')
    assert html.escape(text) + '</button>' in built                               # translated content, not raw HTML
    assert built.count('class="ui-skip-content"') == 1 and built.index('class="ui-skip-content"') < built.index('class="ui-board"')
    assert PAGES.add_skip_link(built) == built                                       # twice: still once


def test_makimono_is_described_as_capability_integration_not_an_mcp_lab():
    import runpy
    profile = _canonical_front_data()['profile']
    line = next(item for item in profile['currentFocus'] if 'MAKIMONO' in item)
    assert 'Cross-runtime capability integration' in line and 'tool-call experiments' not in line
    lessons = runpy.run_path(str(ROOT / 'scripts/world.py'))['SCHOOL_LESSONS']
    lesson = next(row for rows in lessons.values() for row in rows if row['repo'] == 'MAKIMONO')
    assert '機能統合' in lesson['choices'][lesson['correct']] and '機能統合' in lesson['explanation']
    assert 'MCP' not in lesson['prompt'] + ''.join(lesson['choices'])


def test_rich_markdown_text_formats_reuse_markdown_provider(monkeypatch):
    import base64
    import markdown as md

    monkeypatch.syspath_prepend(str(ROOT / 'vendor'))
    rich = _front()._rich_markdown()
    original = "# 日本語\n\n**文字**\n"
    assert rich.opened_text("a.MD", original) == original
    assert rich.opened_text("a.txt", original) == original
    html_source = "<h1>日本語</h1><p><strong>文字</strong></p><script>bad()</script>"
    result = rich.opened_text("a.htm", html_source)
    assert result == md.html_to_markdown(html_source) and "# 日本語" in result and "bad()" not in result
    csv_source = '名前,値\n"東京,横浜",2\n'
    table = rich.opened_text("a.csv", csv_source)
    data = '{"名前":"日本語","値":2}'
    fenced = rich.opened_text("a.JSON", data)
    assert md.markdown_to_json(fenced) == {"名前": "日本語", "値": 2}
    assert rich.opened_text("a.xml", "<script>text</script>") == md.code_block("<script>text</script>", "xml")
    toon = "math:\n  frac[2]: x,2"
    assert rich.opened_text("a.toon", toon) == md.code_block(toon, "toon")
    math = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>'
    for name in ("a.mathml", "a.mml", "a.xml"):
        assert rich.opened_text(name, math) == md.code_block(math, "mathml")
    from ironlib import xml_structure as xml
    for suffix, sample, expected in (
        ("graphml", '<graphml xmlns="http://graphml.graphdrawing.org/xmlns"/>', ["graphml"]),
        ("gexf", '<gexf xmlns="http://gexf.net/1.3"/>', ["gexf"]),
        ("sbml", '<sbml xmlns="http://www.sbml.org/sbml/level3/version2/core"/>', ["sbml"]),
        ("cellml", '<model xmlns="http://www.cellml.org/cellml/2.0#"/>', ["cellml"]),
        ("phyloxml", '<phyloxml xmlns="http://www.phyloxml.org"/>', ["phyloxml"]),
        ("musicxml", '<score-partwise/>', ["musicxml"]),
        ("ssml", '<speak xmlns="http://www.w3.org/2001/10/synthesis"/>', ["ssml"]),
        ("kml", '<kml xmlns="http://www.opengis.net/kml/2.2"/>', ["kml"]),
        ("gpx", '<gpx xmlns="http://www.topografix.com/GPX/1/1"/>', ["gpx"]),
        ("svg", '<svg xmlns="http://www.w3.org/2000/svg"><script>bad()</script></svg>', ["svg"]),
        ("jats", '<article/>', ["jats", "docbook"]),
        ("xhtml", '<html xmlns="http://www.w3.org/1999/xhtml"/>', ["xhtml"]),
        ("xml", '<PubmedArticleSet/>', ["pubmed"]),
        ("xml", '<testsuites/>', ["junit"]),
    ):
        assert xml.xml_profile(sample.encode())["candidates"] == expected
        imported = rich.opened_text("a." + suffix, sample)
        assert imported == ("XML 形式候補（ルートによる識別・スキーマ未検証）: "
                            + ", ".join(expected) + "\n\n" + md.code_block(sample, "xml"))
        assert "<script>" not in md.markdown_to_html(imported, raw_html=True)
    for sample in ('<r/>', '<graphml xmlns="urn:foreign"/>',
                   '<!DOCTYPE article SYSTEM "file:///nonexistent.dtd"><article/>', '<invalid>'):
        assert rich.opened_text("a.graphml", sample) == md.code_block(sample, "xml")
    def read(kind, text):
        return base64.b64decode(rich.saved(kind, text, "2026-12-10T00:00:00Z")["base64"]).decode()
    assert read("txt", original) == original
    assert read("csv", table) == csv_source
    formulas = "| a | b |\n| --- | --- |\n| =1+1 | -5 |\n| @SUM(A1) | +cmd |\n| -2+3 | 1.5e3 |\n"   # 🧮 no cell runs as a formula (#1049)
    assert read("csv", formulas) == "a,b\n'=1+1,-5\n'@SUM(A1),'+cmd\n'-2+3,1.5e3\n"
    assert json.loads(read("json", fenced)) == json.loads(data)
    for kind, source in (("csv", original), ("json", original)):
        with pytest.raises(ValueError):
            read(kind, source)
    with pytest.raises(ValueError, match="未対応"):
        rich.opened_text("a.exe", original)
    with pytest.raises(ValueError, match="2 MiB"):
        rich.opened_text("a.html", "x" * (2 ** 21 + 1))


# 🪄 The pocket: each note's ```toon ffss: circuit, computed by FFSS's engine (simulate_cases); written cases shade from as
# written to refused. The same ffss kind draws in the preview, the 💾 HTML and the 🪄 view.
FFSS_RELAXATION = """unit: 量
observe: {observe}
quantity: volume
node_labels:
  body: 体
circuit:
  dt: 1
  t_end: {t_end}
  tanks[2]{{name,area,volume}}:
    body,1,{start}
    out,1,0
  links[1]{{law,src,dst,tau,delay}}:
    valve,body,out,{tau},0
cases[{count}]:
{cases}
"""


def _ffss_fence(raw):
    return '```toon\nffss:\n' + ''.join('  ' + line if line.strip() else line for line in raw.splitlines(True)) + '```'


def _relaxation_raw(*, observe='body', t_end=10, start=100, tau=2, openings=(1,), labels=None):
    labels = labels or [f'case {index}' for index in range(len(openings))]
    cases = '\n'.join(f'  - label: {label}\n    openings[1]: {value}' for label, value in zip(labels, openings))
    return FFSS_RELAXATION.format(observe=observe, t_end=t_end, start=start, tau=tau, count=len(openings), cases=cases)


def _relaxation(**options):
    return _ffss_fence(_relaxation_raw(**options))


def test_pocket_computes_each_note_as_its_hand_chart_and_its_exact_curve():
    import math
    rich = _front()._rich_markdown()
    notes = [(label, path, SITE_READ(path)) for path, label in rich.simulation_entries()]
    with_circuits = [(label, path, text) for label, path, text in notes if rich.toon_values(text, "ffss")]
    assert [path for _, path, _ in with_circuits] == ['docs/nephron-filtration.md', 'docs/first-order-relaxation.md']
    shown = rich.gathered_markdown('# 🪄 推定・推移工房\n\n```toon\ngather:\n  kind: ffss\n```\n', notes)
    assert all(f'## {label}' in shown for label, _, _ in with_circuits) and shown.count('```toon\nffss:\n') == 2
    assert shown.startswith('# 🪄 推定・推移工房\n') and 'gather:' not in shown
    drawn = [rich.ffss_markdown(value) for _, _, text in with_circuits for value in rich.toon_values(text, "ffss")]
    charts = [rich._toon().parse_toon(rich.TOON_FENCE.search(markdown)[1])['multi-series']
              for markdown in drawn]
    assert len(charts) == 2
    nephron = (ROOT / 'docs/nephron-filtration.md').read_text(encoding='utf-8')            # 💧 the engine redraws the note's own chart
    hand = rich._toon().parse_toon(re.search(r'^```toon\n("?multi-series"?:.*?)^```$', nephron, re.M | re.S)[1])['multi-series']
    assert [(s['name'], s['x']) for s in charts[0]['series']] == [(s['name'], s['x']) for s in hand['series']]
    assert all(math.isclose(a, b, abs_tol=1e-3) for s, h in zip(charts[0]['series'], hand['series']) for a, b in zip(s['y'], h['y']))
    assert charts[1]['axes']['x'] == {'label': '経過時間', 'unit': 'ms', 'type': 'continuous'}
    assert charts[1]['axes']['y']['unit'] == 'µC'
    for series, opening in zip(charts[1]['series'], (1, 0.5, 0.25), strict=True):         # 🔌 Q₀·e^(−t/RC), RC = 2 / opening
        assert series['x'] == list(range(0, 10001, 1000))
        assert all(math.isclose(y, 100 * math.exp(-ms / 1000 * opening / 2), abs_tol=1e-10)
                   for ms, y in zip(series['x'], series['y'], strict=True))
    for result in drawn:
        totals = result.split("総量の誤差（整数単位）", 1)[1].split("```", 1)[0]
        assert totals.count("| 0 |") == 3  # no case loses or gains any amount


@pytest.mark.parametrize('seed', range(6))
def test_pocket_random_circuits_follow_the_first_order_law(seed):
    import math
    import random
    rich = _front()._rich_markdown()
    pick = random.Random(seed)
    value = lambda low, high: pick.randint(1, 9) * 10 ** -pick.randint(low, high)          # A×10^-N
    tau, start = value(-1, 0), value(-3, 0)
    openings = [value(1, 2) for _ in range(pick.randint(1, 4))]
    (block,) = rich.toon_values(_relaxation(tau=tau, start=start, openings=openings, t_end=pick.randint(1, 12)), "ffss")
    run = rich._ffss_engine().simulate_cases(block)
    for case, opening in zip(run['cases'], openings):
        assert case['conservation_error_q'] == 0, case['label']
        for t, y in zip(case['t'], case['y']):
            expected = start * math.exp(-t * opening / tau)
            assert math.isclose(y, expected, rel_tol=1e-9, abs_tol=1e-9 * start), (seed, case['label'], t)


@pytest.mark.parametrize('name, text', [
    ('as-written', _relaxation()),
    ('several-cases', _relaxation(openings=(1, 0.5, 0.25, 0))),
    ('observe-the-outlet', _relaxation(observe='out')),
    ('unknown-observe', None),
    ('key-too-many', None), ('key-missing', None), ('circuit-key-too-many', None),
    ('quantity-missing', None), ('unknown-quantity', None), ('flow-needs-a-link', None),
    ('label-for-no-tank', None), ('labels-twice', None), ('no-cases', None),
    ('opening-missing', None), ('opening-above-one', None), ('opening-negative', None), ('opening-is-yes', None),
])
def test_pocket_circuits_are_read_as_written_or_refused(name, text):
    rich = _front()._rich_markdown()
    base = _relaxation_raw()
    broken = {
        'unknown-observe': _relaxation_raw(observe='blood'),
        'key-too-many': base.replace('unit: 量\n', 'unit: 量\ncolor: red\n'),
        'key-missing': base.replace('unit: 量\n', ''),
        'quantity-missing': base.replace('quantity: volume\n', ''),
        'unknown-quantity': base.replace('quantity: volume\n', 'quantity: mass\n'),
        'flow-needs-a-link': base.replace('quantity: volume\n', 'quantity: flow\n'),
        'circuit-key-too-many': base.replace('  dt: 1\n', '  dt: 1\n  speed: 2\n'),
        'label-for-no-tank': base.replace('  body: 体\n', '  body: 体\n  blood: 血液\n'),
        'labels-twice': _relaxation_raw(openings=(1, 0.5), labels=['same', 'same']),
        'no-cases': base.replace('cases[1]:\n  - label: case 0\n    openings[1]: 1\n', 'cases[0]:\n'),
        'opening-missing': base.replace('openings[1]: 1', 'openings[0]:'),
        'opening-above-one': _relaxation_raw(openings=(1.5,)),
        'opening-negative': _relaxation_raw(openings=(-0.1,)),
        'opening-is-yes': _relaxation_raw(openings=('true',)),
    }
    if text is None:
        assert broken[name] != base, name
        (block,) = rich.toon_values(_ffss_fence(broken[name]), "ffss")
        with pytest.raises(ValueError):
            rich.ffss_markdown(block)
        return
    (block,) = rich.toon_values(text, "ffss")
    shown = rich.ffss_markdown(block)
    assert shown.count('| 0 |') == text.count('- label:')
    assert '## 🧪' in rich.gathered_markdown('```toon\ngather:\n  kind: ffss\n```\n', [('🧪 試し', 'docs/test.md', text)])
    html = rich.render_fragment(text, build_time={})                                       # 📝 the same kind in any document
    assert 'class="dragowing-figure"' in html and '総量の誤差' in html and 'language-toon' not in html
    assert html.count('<figure class="aa-term">') == text.count('- label:')                # 🖥️ each case, stepped by hand


@pytest.mark.parametrize('quantity, expected, observed', [('volume', 100, '蓄積量'), ('head', 50, 'ポテンシャル')])
def test_pocket_uses_one_execution_per_case_and_preserves_quantity(monkeypatch, quantity, expected, observed):
    rich = _front()._rich_markdown()
    engine = rich._ffss_engine()
    (block,) = rich.toon_values(_relaxation(openings=(1, 0.5)), "ffss")
    block['circuit']['tanks'][0]['area'] = 2
    block['quantity'] = quantity
    block['unit'] = 'モデル量' if quantity == 'volume' else 'モデルポテンシャル'
    original_run = engine.Network.run
    calls = []

    def counted_run(self, *args, **kwargs):
        calls.append(self)
        return original_run(self, *args, **kwargs)

    monkeypatch.setattr(engine.Network, 'run', counted_run)
    shown = rich.ffss_markdown(block)
    chart = rich._toon().parse_toon(rich.TOON_FENCE.search(shown)[1])['multi-series']
    assert len(calls) == len(block['cases']) == 2
    assert all(series['y'][0] == expected for series in chart['series'])
    assert chart['title'] == '体の' + observed and chart['axes']['y']['unit'] == block['unit']
    assert '最終観測値・体の' + observed in shown
    assert 'ポテンシャル 50.00 モデルポテンシャル' in shown and '蓄積量 100.00 モデル量' in shown
    assert shown.count('| 0 |') == 2


def test_pocket_uses_observed_times_and_solver_ticks_without_recomputing(monkeypatch):
    rich = _front()._rich_markdown()
    (block,) = rich.toon_values(_relaxation(t_end=200.5, openings=(1, 0.5)), "ffss")
    block["circuit"]["dt"] = 0.5
    engine = rich._ffss_engine()
    expected = engine.simulate_cases(block)
    call = engine.Network.run
    invocations = []

    def recorded(self, *args, **kwargs):
        invocations.append(self)
        return call(self, *args, **kwargs)

    monkeypatch.setattr(engine.Network, "run", recorded)
    selected = dict(block, x={"quantity": "step", "label": "経過ターン", "unit": "ターン"})
    charts, table, screens = rich._ffss_parts(selected, both=True)
    assert len(invocations) == 2 and selected["x"]["quantity"] == "step"
    assert [name for name, _ in charts] == ["経過ターン", "モデル進行座標"]
    for label, source in charts:
        chart = rich._toon().parse_toon(rich.TOON_FENCE.search(source)[1])["multi-series"]
        assert chart["axes"]["x"]["label"] == label and chart["axes"]["y"]["unit"] == block["unit"]
        assert chart["axes"]["x"]["type"] == ("discrete" if label == "経過ターン" else "continuous")
        for series, case in zip(chart["series"], expected["cases"], strict=True):
            assert series["x"] == (case["t"] if label == "モデル進行座標" else [*range(0, 401, 2), 401])
            assert series["y"] == case["y"]
    assert "最終観測値・体の蓄積量" in table and "🔢 経過ターン 401 ターン" in screens
    for bad in ("seconds", None, 1, [], {"quantity": "step", "observe": "body"}):
        with pytest.raises(ValueError):
            rich.ffss_markdown(dict(block, x=bad))
    for bad in ("seconds", None, 1, []):
        with pytest.raises(ValueError, match="x_axis"):
            rich.ffss_markdown(dict(block, x_axis=bad))
    assert len(invocations) == 2
    legacy = rich._ffss_parts(dict(block, x_axis="step"), both=True)[0]
    assert [label for label, _ in legacy] == ["計算ステップ", "モデル進行座標"]
    source = _relaxation(t_end=2).replace("ffss:\n", "ffss:\n  x:\n    quantity: step\n    label: 経過ターン\n    unit: ターン\n", 1)
    rendered = rich.render_fragment(source, build_time={})
    assert "経過ターン (ターン)" in rendered and "🔢 経過ターン 2 ターン" in rendered
    assert "経過ターン" in rich.render_terminal(source, color=False, width=100)


def test_pocket_plots_actual_flow_against_remaining_stock_and_keeps_small_values():
    import math

    rich = _front()._rich_markdown()
    raw = _relaxation_raw(t_end=2, observe=0).replace('unit: 量', 'unit: A\nlabel: 電流\nscale: 0.000001')
    raw = raw.replace('quantity: volume', 'quantity: flow').replace('dt: 1', 'dt: 0.5')
    fence = _ffss_fence(raw + 'x:\n  quantity: volume\n  observe: body\n  unit: µC\n  label: 電荷\n')
    (block,) = rich.toon_values(fence, "ffss")
    charts, table, screens = rich._ffss_parts(block, both=True)
    assert [label for label, _ in charts] == ['電荷', 'モデル進行座標', '計算ステップ']
    stock = [100 * math.exp(-i / 4) for i in range(5)]
    rates = [(a - b) / 0.5 * 1e-6 for a, b in zip(stock, stock[1:])]
    for (_, source), xs in zip(charts, [stock[1:], [0.5, 1, 1.5, 2], [1, 2, 3, 4]], strict=True):
        chart = rich._toon().parse_toon(rich.TOON_FENCE.search(source)[1])['multi-series']
        (series,) = chart['series']
        assert series['x'] == pytest.approx(xs)
        assert series['y'] == pytest.approx(rates, abs=1e-15)
    assert '最終観測値・電流 (A)' in table and f'{rates[-1]:.12g}' in table and '未観測' in screens
    drawn = rich.render_fragment(fence, build_time={})
    assert '電荷 (µC)' in drawn and '最終観測値・電流 (A)' in drawn and 'language-toon' not in drawn
    assert '未観測' in rich.render_terminal(fence, color=False, width=100)


def test_the_pocket_panel_shows_each_case_on_the_site():
    panel = shell_panel('simulation')
    for label in ('腎モデル・混合のみ', '腎モデル・すべて遅延', 'RC = 2 s', 'RC = 8 s'):
        assert label in panel, label
    from scripts import pocket_lab as lab
    topics = lab.topics()
    assert panel.count('data-sim=') == len(topics) >= 35 and 'plotly.js' in panel and 'async-task.js' in panel
    assert panel.count('data-pocket-history>') == len(topics)
    assert panel.count('data-ui-history-input required') == sum(len(topic['spec']['params']) for topic in topics)
    assert 'js/input.js' in lab.MODULES['history'] and 'js/input.js' in PAGES.ASSETS
    assert 'type="range" data-ui-history-input' not in panel
    # A canonical anchor belongs to the existing shared estimate card, never another view.
    assert re.findall(r'<section id="simulation-([^" ]+)" class="ui-card" data-sim="([^" ]+)"', panel) == [
        (topic["id"], topic["id"]) for topic in topics]
    ids = re.findall(r'\bid="([^"]+)"', re.sub(r'<script\b[^>]*>.*?</script>', '', panel, flags=re.S))
    assert len(ids) == len(set(ids))
    assert 'id="simulation-ising-replay"' in panel
    root = (SITE / PAGES.SHELL_PAGE).read_text(encoding="utf-8")
    routes = re.search(r'<section\b[^>]*\bid="simulation"[^>]*\bdata-routes="([^"]*)"', root)
    assert routes and {f'simulation-{topic["id"]}' for topic in topics} <= set(routes[1].split())
    assert 'simulation-ising-replay' in routes[1].split()
    assert not re.search(r'<section\b[^>]*\bid="simulation-magsafe"[^>]*\bdata-ui-view', root)
    text = SITE_READ(lab.SOURCE)
    for bad in ('"m agsafe"', '"../magsafe"', '"magsafe#other"'):
        with pytest.raises(ValueError, match="element id"):
            lab.topics(text.replace('id: magsafe', f'id: {bad}', 1))


def test_pocket_design_presets_use_one_provider_preference_and_fixed_live_regions():
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome
    import copy
    import pysaiyanweboo as ui
    from scripts import pocket_lab as lab

    rich = lab._rich()
    spec = rich.app_designs(ui, SITE_READ(lab.SOURCE), lab.TOOL)
    vocabulary = dict(regions=("conditions", "observation"), movable=("conditions",), variables=("--ui-pocket-space", "--ui-pocket-card"))
    design = psw_theme.validate_design_presets(spec, **vocabulary)
    designs = design["presets"]
    assert design["default"] == 'iconic'
    assert [(row['id'], row['labels'], row['regions']) for row in designs] == [
        ('iconic', 'iconic', ['conditions', 'observation']),
        ('textual', 'words', ['observation', 'conditions']),
        ('compact', 'words', ['conditions', 'observation']),
    ]
    panel, count = lab.pocket_panel(ui)['tools/#simulation'], len(lab.topics())
    assert panel.count('data-ui-draft="portfolio-simulation-design"') == 1
    assert panel.count('id="simulation-design-choice"') == 1
    assert panel.count('data-ui-design-workspace') == count  # one real wrapper a topic; the controller is the provider's
    assert panel.count('data-ui-design-region="conditions" data-ui-design-movable') == panel.count('data-ui-design-region="observation"') == count
    assert '[data-ui-design-scope="simulation"][data-ui-design="iconic"]{--ui-pocket-space:8px;--ui-pocket-card:16rem}' in panel
    assert '[data-ui-design-scope="simulation"][data-ui-design="textual"]{--ui-pocket-space:14px;--ui-pocket-card:16rem}' in panel
    assert '[data-ui-design-scope="simulation"][data-ui-design="compact"]{--ui-pocket-space:8px;--ui-pocket-card:16rem}' in panel
    assert '[data-ui-design-scope=simulation][data-ui-design=compact] .pocket-workspace' in panel
    assert 'grid-template-columns:minmax(0,1fr) minmax(0,2fr)' in panel
    assert design["movable"] == ["conditions"]  # no figure or calculation is moved

    settings = psw_chrome.chrome_rows_of(panel)['settings']
    assert [(row['key'], row['options']) for row in settings if 'options' in row] == [('simulation-design', [
        {'value': row['id'], 'label': row['label']} for row in designs])]
    assert [(row['key'], row['on']) for row in settings if 'on' in row] == [('simulation-before', True)]   # 🔘 the last figure stays, dotted
    assert 'data-ui-design-iconic="🌊 物理・工学" data-ui-design-words="物理・工学" aria-label="🌊 物理・工学"' in panel
    assert 'data-ui-design-words="長い名前の実験"' in psw_theme.design_label_attrs('長い名前の実験')
    for changed in ('missing-region', 'duplicate-region', 'unknown-labels', 'css-injection', 'foreign-var', 'bad-default'):
        broken = copy.deepcopy(spec)
        if changed == 'missing-region':
            broken['presets'][0]['regions'].pop()
        elif changed == 'duplicate-region':
            broken['presets'][0]['regions'] = ['conditions', 'conditions']
        elif changed == 'unknown-labels':
            broken['presets'][0]['labels'] = 'html'
        elif changed == 'css-injection':
            broken['presets'][0]['vars']['--ui-pocket-space'] = '8px;display:none'
        elif changed == 'foreign-var':
            broken['presets'][0]['vars']['--ui-max'] = '100px'
        else:
            broken['default'] = 'not-a-design'
        with pytest.raises(ValueError):
            psw_theme.validate_design_presets(broken, **vocabulary)


def test_pocket_categories_bind_every_real_case_to_existing_library_and_refuse_broken_partitions():
    import copy
    from scripts import pocket_lab as lab

    rich = lab._rich()
    text = SITE_READ(lab.SOURCE)
    data = rich.app_data(text, lab.TOOL)
    _, words, found = lab.lab(text)
    options = lab.case_options(text)
    groups = lab.category_rows(data, options)
    from collections import Counter
    authored = [row["case"] for row in data["library"]]
    assert len(groups) == 7 and len(authored) == len(set(authored))
    assert Counter(key for key, _ in options) == Counter(authored)
    by_category = {key: dict(cases) for key, _, cases in groups}
    assert "thin-lens-imaging" in by_category["physics"]
    assert "bernoulli-streamline" in by_category["physics"]
    assert "arrhenius-ramp" in by_category["chemistry"]
    assert options[-1] == ('pharmacist-exam-quiz', words['quiz'])
    assert dict(pair for _, _, cases in groups for pair in cases) == dict(options)
    panel = shell_panel('simulation')
    assert re.findall(r'data-pick-category="([a-z-]+)"', panel) == [key for key, _, _ in groups]
    assert re.findall(r'data-pick-experiment="([a-z0-9-]+)"', panel) == [key for _, _, cases in groups for key, _ in cases]
    # Only the default physics group and its heat button are active, with no duplicate library picker.
    assert re.findall(r'data-pick-category="([a-z-]+)" aria-pressed="true"', panel) == ['physics']
    assert re.findall(r'data-pick-experiment="([a-z0-9-]+)" aria-pressed="true"', panel) == ['heat']
    assert re.findall(r'data-experiment-group="([a-z-]+)"(?! hidden)', panel) == ['physics']
    assert panel.count('id="simulation-case"') == 1
    assert panel.count(f'>{words["conditions"]}</h3>') == panel.count(f'>{words["observation"]}</h3>') == panel.count(f'>{words["calculation"]}</h3>') == len(found)
    # 💾 every topic hands its lines to the shared save menu, and the ones drawn as a map their GIF too
    assert panel.count('data-csv data-chrome-io=') == len(found)
    assert panel.count('data-gif data-chrome-io=') == sum(topic["spec"].get("view", {}).get("kind") == "map" for topic in found) == 2
    for mutation in ('missing', 'duplicate', 'unknown', 'empty', 'no-category'):
        broken = copy.deepcopy(data)
        rows = broken['library']
        if mutation == 'missing':
            rows.pop()
        elif mutation == 'duplicate':
            rows.append(rows[0])
        elif mutation == 'unknown':
            rows[0]['case'] = 'no-such-experiment'
        elif mutation == 'empty':
            broken['categories']['nobody'] = '🫥 空'
        else:
            rows[0]['category'] = 'no-such-category'
        with pytest.raises(ValueError, match='🪄'):
            lab.category_rows(broken, options)


def test_pocket_graded_categories_project_only_explicit_derivatives():
    from scripts import pocket_lab as lab
    rich = lab._rich()
    text = SITE_READ(lab.SOURCE)
    original = rich.app_data(text, lab.TOOL)
    full = lab.case_options(text)
    for level in rich.GRADATION:
        graded = rich.gradation(text, level)
        projected = lab.project_graded_categories(text, graded)
        current = rich.app_data(projected, lab.TOOL)
        options = lab.case_options(projected)
        groups = lab.category_rows(current, options)
        assert dict(pair for _, _, cases in groups for pair in cases) == dict(options)
        assert all(cases for _, _, cases in groups)
        assert {k:v for k,v in current.items() if k not in ("categories", "library")} == {k:v for k,v in original.items() if k not in ("categories", "library")}
        if level == "bare":
            assert len(options) == len(full) - len(lab.topics(text))   # no topic: the notes and the quiz stay
            # A hand-authored broken short manuscript is not implicitly a projection.
            with pytest.raises(ValueError, match="unknown"):
                lab.category_rows(original, options)
        else:
            assert options == full
            assert projected == graded
    # Canonical unknown topic ID must fail even when a derivative would have removed it.
    bad = text.replace("id: reversible", "id: no-such-topic", 1)
    with pytest.raises(ValueError, match="unknown"):
        lab.project_graded_categories(bad, rich.gradation(bad, "bare"))


@pytest.mark.parametrize('fence', ['gather:\n  kind: nowhere\n', 'gather:\n  kind: ffss\n  more: 1\n', 'gather:\n  kind: Bad Kind\n'])
def test_gather_fills_a_kind_the_notes_hold_or_is_refused(fence):
    """🧲 ``gather:`` stands for every fence of one kind the notes hold; a kind no note holds, another key, or a name that is
    no fence kind is refused, so a manuscript page is never silently empty."""
    rich = _front()._rich_markdown()
    note = ('🧪 試し', 'docs/test.md', '# 試し\n\n```toon\nffss:\n  x: 1\n```\n')
    assert rich.gathered_markdown('前\n\n```toon\ngather:\n  kind: ffss\n```\n\n後\n', [note]) \
        == '前\n\n## 🧪 試し\n\n原稿：`docs/test.md`\n\n```toon\nffss:\n  x: 1\n```\n\n後\n'
    with pytest.raises(ValueError, match='🧲'):
        rich.gathered_markdown(f'```toon\n{fence}```\n', [note])



def test_site_split_reuses_the_same_immutable_manuscript_and_keeps_fence_boundaries():
    rich = _front()._rich_markdown()
    text = ("# Front\n\n---\nnot a heading\n\n"
            "````toon\n---\n# nested code\n```\n````\n\n"
            "~~~text\n---\n# fenced\n~~~\n\n---\n\n# Page\nBody\n")
    expected = ["# Front\n\n---\nnot a heading\n\n"
                "````toon\n---\n# nested code\n```\n````\n\n"
                "~~~text\n---\n# fenced\n~~~\n", "# Page\nBody\n"]
    rich._site_pages.cache_clear()
    first = rich.site_split(text)
    assert first == expected
    first[0] = "Changed by the caller"
    assert rich.site_split(text) == expected
    assert rich._site_pages.cache_info().hits == 1
    changed = text.replace("Body", "Other")
    assert rich.site_split(changed)[-1] == "# Page\nOther\n"
    assert rich._site_pages.cache_info().misses == 2

    # A large stress manuscript has more pages than the per-page cache.
    original = rich.read(rich.SITE)
    guide = rich.read(rich.SOURCE)
    pages = rich.site_split(original)
    stress = rich.site_join([pages[0], *[page.rstrip() + "\n\n" + guide.replace("# ", "## ", 1)
                                          for page in pages[1:]]])
    rich._site_pages.cache_clear()
    whole = rich.site_split(stress)
    assert len(whole) == len(pages)
    for page in whole[1:]:
        title = page.partition("\n")[0].removeprefix("# ")
        assert rich._site_page(stress, title) == page
    assert rich._site_pages.cache_info().misses == 1
    assert rich._site_pages.cache_info().hits == len(whole) - 1

def test_site_pages_is_every_page_of_the_site_a_page_each():
    """🗂️ ``gather: {pages: site}`` is the whole site as one 改ページ manuscript: 🏠 the front page, then each 🧰 page in
    docs/site.md's ``tools`` order, a page each (``---``), every fence drawn or named in a line, nothing left to gather."""
    rich = _front()._rich_markdown()
    documents = rich.preset_documents()
    text = documents['docs/site-pages.md']
    pages = [f"docs/site.md#{row['id']}" for row in _front().manuscript(ROOT)['tools'] if row['from'] and row['id'] != rich.EXAMPLES]   # 🗃️ samples of how to write
    heads = re.findall(r'^(# [^\n]+)\n\n原稿：`([^`]+)`$', text, re.M)      # each page: its title, its manuscript
    assert len(pages) >= 10 and [path for _, path in heads] == ['docs/site.md', *pages]
    assert text.count('\n---\n') >= len(pages) and '# 🏠 トップ' in text and not rich.GATHER.search(rich._outside_examples(text))   # 📗 a gather shown as written stays
    assert '> 🧰 `app: better-than-word`' in text
    for key in ('profile', 'projects'):
        assert f'> 📄 `{key}`：サイトが表や一覧に描くデータ（原本：`docs/front-profile-projects.toon`）' in text
    drawn = rich.render_fragment(text, heading_ids=True)                 # the room draws it the same (the isolated-room test)
    assert 'class="language-toon"' not in drawn and 'rich-fence-error' not in drawn


def test_every_tool_s_help_leads_to_its_examples_and_holds_none_itself():
    """🧭 What to try with each tool (what to enter, what to do, what to see) is on 🗃️ 例の工房 alone; the tool's ❓ ends with the link to it."""
    import pysaiyanweboo as ui
    rich = _front()._rich_markdown()
    sections = rich.example_sections(rich.read('docs/site.md#examples'))
    page = PAGES.view_markup(SITE, 'examples')   # 🪶 with each tool's and kind's file it fetches when opened (#1061)
    page += ''.join((SITE / 'tools' / far).read_text(encoding='utf-8') for far in re.findall(r'<template data-src="([^"]*)"></template>', page))
    for tool, (_, section) in sections.items():
        table = section.partition(':::details 🧭 操作の例\n')[2].partition('\n:::')[0]
        assert len(re.findall(r'^\| ', table, re.M)) >= 5, tool   # the heading, the rule, three rows
        manual = rich.help_parts(ui, rich.read(f'docs/site.md#{tool}'), tool)[1][0]['html']
        assert manual.count(f'href="#examples-{tool}"') == 1 and '記載例' not in manual, tool
    assert page.count('🧭 操作の例') == len(sections)


def test_a_manuscript_page_is_a_tool_with_no_python(tmp_path):
    """🧰 The handbook is a library manuscript, not a separate tool; 🪄 keeps its manuscript around
    its app: its topics are the app's cards, the notes' figures open below them."""
    front, rich = _front(), _front()._rich_markdown()
    cards = {tool['id']: tool for tool in front.portal_tools()}
    assert "handbook" not in cards and rich.SOURCE in rich.preset_documents()
    card = cards['simulation']
    assert card['make'] == 'scripts/pocket_lab.py:pocket_panel' and card['source'] == 'docs/site.md#simulation'
    assert card['from'] == ('FluidFullSpeedSimulation', 'DRAgoWing', 'MAKIMONO', 'PySaiyanWeBoo', 'SciSeqInfSuites', 'Aoi')
    import pysaiyanweboo as ui
    from scripts import pocket_lab as lab
    made, found = PAGES._named(card['make'])(ui), lab.topics()
    page = rich.around_app(ui, made['tools/#simulation'], card['source'], card['id'])
    assert '<title>🪄 推定・推移工房' in page and 'class="manuscript-panel tool-manuscript"' in page
    assert page.count('class="dragowing-figure"') >= 2 and 'gather:' not in page and 'language-toon' not in page
    assert 'id="simulation-case"' in page and 'how-to-write' not in page   # ✍️ how a topic is written is on 🗃️ 例の工房
    applied = '<mrow><mi>ln</mi><mrow><mo>(</mo><mn>2</mn><mo>)</mo></mrow></mrow>'
    assert f'<mfrac>{applied}<mi>T</mi></mfrac>' in page                 # 🧮 ln(2)/T is ln(2) over T, not ln of 2/T
    assert 'id="simulation-status"' not in page and 'ui-studio-lead' in page and 'ui-studio-row' in page
    # 📚 one pull-down at the page's top: each topic, then the library; only the first topic shows
    picker = page.index('class="library-picker"')
    assert page.index('<h1>') < picker < page.index('data-sim="heat"')
    assert page.count('data-library-of="simulation-case"') == page.count('<option value=', picker, page.index('</select>', picker))
    assert re.search(r'<section class="ui-card pocket-quiz"[^>]* data-library-case="pharmacist-exam-quiz"', page) and page.count('data-ui-quiz ') == 1
    assert page.count('data-quiz-kind=') == 3
    assert 'Henderson–Hasselbalch' in page
    # 🪄 a question opens its topic with its own numbers, under the names that topic gives them
    specs = {topic['id']: topic['spec'] for topic in found}
    opened = {case: json.loads(html.unescape(given)) for case, given in re.findall(r'data-quiz-open-case="([a-z-]+)" data-quiz-open-params="([^"]*)"', page)}
    assert opened == {'dilution': {'C1': 10, 'V1': 5, 'V2': 25}, 'oral-dose': {'T': 8}, 'buffer-ph': {}}
    assert all(set(given) <= {row['name'] for row in specs[case]['params']} for case, given in opened.items())
    assert lab.worked(specs['dilution'], opened['dilution'])[0]['C2'] == 2   # the question's answer
    assert '臨床的な妥当性は未検証' in page
    assert lab.quiz_source_href() in page and '問題の元の資料' in page
    assert re.findall(r'data-library-case="([a-z0-9-]+)"(?! hidden)', page) == ['heat']
    assert page.count('class="ffss-experiment"') == page.count('<p class="ffss-view-label"><strong>状態と移送</strong></p>') >= 2   # the notes' circuits
    assert 'data-ui-tabs' not in page
    assert 'data-ui-coach-target="[data-sim]:not([hidden]) .pocket-values"' in page
    # 📦 each topic's first answer and the room that gives the next ones are files the page fetches when it needs them
    assert {f"tools/simulation/{topic['id']}.json" for topic in found} | {'tools/simulation/python.json'} <= set(made)
    assert re.findall(r'data-answer="\./simulation/([a-z0-9-]+)\.json"', page) == [topic['id'] for topic in found]


def test_every_topic_answers_any_condition_its_sliders_reach_with_a_figure_and_its_calculation():
    """🪄 One picture and one calculation for each topic, from the manuscript's own numbers and from numbers drawn anywhere in the sliders' ranges:
    the result row is there, every line is drawable, and the last conditions come back dotted under the new ones."""
    import random
    from scripts import pocket_lab as lab
    rng = random.Random()
    for topic in lab.topics():
        spec = topic['spec']
        assert topic['prose'] and {'id', 'x', 'params', 'lines', 'values'} <= set(spec), topic['id']
        assert all(row['min'] <= row['value'] <= row['max'] and row['step'] > 0 and re.match(r'\W', row['label']) for row in spec['params']), topic['id']
        own = lab.conditions(spec)
        drawn = {row['name']: row['min'] + row['step'] * rng.randint(0, round((row['max'] - row['min']) / row['step'])) for row in spec['params']}
        first, second = lab.evaluate(spec), lab.evaluate(spec, drawn, own)
        json.dumps([first, second], allow_nan=False)
        assert first['params'] == own and [one['title'] for one in first['figures']] == [one['title'] for one in second['figures']], topic['id']
        for answer in (first, second):
            assert answer['html'].count('data-result') == 1 and answer['html'].count('<tr') == 1 + len(spec['values']), topic['id']
            assert ('pocket-check' in answer['html']) == ('check' in spec), topic['id']
        dotted = [trace['name'] for one in second['figures'] for trace in one['figure']['data'] if trace.get('line', {}).get('dash') == 'dot']
        assert bool(dotted) == (second['params'] != own) and all(name.startswith('前回・') for name in dotted), topic['id']
        if 'view' in spec:   # 🎞️ time is one slider over Plotly's own frames
            figure = first['figures'][0]['figure']
            assert [step['args'][0][0] for step in figure['layout']['sliders'][0]['steps']] == [frame['name'] for frame in figure['frames']], topic['id']
        assert all('rangeslider' in one['figure']['layout']['xaxis'] for one in first['figures'] if 'model' in spec and one['title'].startswith(spec['x']['label'] + 'と')), topic['id']
        table = list(csv.reader(io.StringIO(lab.csv_text(spec, drawn))))
        assert len(table[0]) == 1 + len(spec['lines']) and len(table) > 3 and all(len(row) == len(table[0]) for row in table), topic['id']


def test_a_formula_is_arithmetic_said_with_its_numbers_and_units():
    """🧮 What a manuscript's formula may hold, how it is written out, and that nothing else of Python runs there."""
    from scripts import pocket_lab as lab
    names = {'体重': 60, '身長': 170, 'k_e': -.5}
    assert lab.number("体重/(身長/(100*'cm/m'))**2", names) == pytest.approx(60 / 1.7 ** 2)
    said = lambda name: {'体重': '60 kg', '身長': '170 cm', 'k_e': '−0.5 /h'}[name]
    assert lab.written("体重/(身長/(100*'cm/m'))**2", said) == '60 kg ÷ (170 cm ÷ 100 cm/m)²'
    assert lab.written('3*k_e + sqrt(2)', said) == '3 × (−0.5 /h) + √2'
    assert [lab.figures_of(value) for value in (0, 12345.6, .0866434, -273.15, 1.4e-13, float('nan'))] == ['0', '12,346', '0.08664', '−273.1', '1.40×10⁻¹³', '—']
    assert lab.number('1/0', {}) != lab.number('1/0', {}) and lab.number('ln(0)', {}) != 0   # no value: the screen shows —
    for refused in ("__import__('os')", 'names', '(1).real', '[1][0]', '体重 if 1 else 2', "体重*'kg'", 'peak(体重)'):
        with pytest.raises(ValueError):
            lab.number(refused, names)
    with pytest.raises(ValueError, match='model'):
        lab.worked({'x': {'key': 't'}, 'params': [], 'lines': [], 'values': [], 'model': 'os.system'})


def test_the_page_room_answers_as_the_build_does(tmp_path):
    """🐍 The files the page's room gets are enough on their own (no checkout, no site-packages): the same answer, CSV and GIF as the build's."""
    from scripts import pocket_lab as lab
    for file, text in lab.python_sources().items():
        (tmp_path / file).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / file).write_text(text, encoding='utf-8')
    specs = {topic['id']: topic['spec'] for topic in lab.topics()}
    asked = [('heat', {'D': .5}, None), ('queue', {'届く': 9}, {'届く': 6}), ('altitude', {}, None), ('orbit', {'v': .9}, {}), ('brown', {}, None), ('dilution', {}, None)]
    run = subprocess.run([sys.executable, '-I', '-S', '-c', 'import json, sys; sys.path.insert(0, sys.argv[1]); import makimono_pyodide as room\n'
                          'asked = json.load(sys.stdin); call = lambda name, *args: json.loads(room.invoke_json("pocket_lab", name, json.dumps({"args": args})))\n'
                          'print(json.dumps([[call("evaluate", *one) for one in asked], call("csv_text", asked[1][0]), call("gif_base64", asked[0][0])]))', str(tmp_path)],
                         input=json.dumps([[specs[key], given, before] for key, given, before in asked]), text=True, capture_output=True, cwd=tmp_path)
    assert run.returncode == 0, run.stderr[-2000:]
    answers, table, gif = json.loads(run.stdout)
    assert answers == json.loads(json.dumps([lab.evaluate(specs[key], given, before) for key, given, before in asked]))
    assert table == lab.csv_text(specs['queue']) and gif == lab.gif_base64(specs['heat'])
    assert base64.b64decode(gif)[:10] == b'GIF89a' + (256).to_bytes(2, 'little') * 2


def test_a_manuscript_says_its_own_help_for_the_side():
    """❓ 💡 A manuscript's ``## ❓`` section is its page's manual and ``## 💡`` its hints (a toon ``hints`` table): both leave the prose
    and come back as PySaiyanWeBoo's sheet and tour, opted into the shared side, so each page says its own help in Markdown＋TOON."""
    from pswlib import page as psw_page
    rich = _front()._rich_markdown()
    import pysaiyanweboo as ui
    text = SITE_READ('docs/site.md#better-than-word')
    rest, (manual, hint) = rich.help_parts(ui, text, 'better-than-word')
    assert '## ❓' not in rest and '## 💡' not in rest and 'app: better-than-word' in rest and '| 操作 |' not in rest
    assert 'data-chrome-help="manual"' in manual['html'] and 'id="better-than-word-manual"' in manual['html'] and '<table' in manual['html']
    assert 'data-chrome-help="hint"' in hint['html'] and 'data-ui-coach-target="#rich-markdown-workspace"' in hint['html']
    # 🌐 #627: a Japanese help keeps lang="ja" on its opener and its sheet or tour, also on the English top page; other help adds none
    assert manual['html'].startswith('<button type="button" lang="ja" ') and ' id="better-than-word-manual" lang="ja"' in manual['html']
    assert hint['html'].startswith('<button type="button" lang="ja" ') and ' id="better-than-word-hint" lang="ja"' in hint['html']
    assert 'lang=' not in rich.help_parts(ui, '# t\n\n## ❓ Help\n\n- Read the page.\n', 'x')[1][0]['html']
    top = (SITE / 'index.html').read_text(encoding='utf-8')
    assert '<html lang="en">' in top and ' id="home-manual" lang="ja"' in top and ' id="home-hint" lang="ja"' in top
    page = rich.around_app(ui, psw_page.render_document(title='x', trusted_html='<main></main>'), 'docs/site.md#better-than-word', 'better-than-word')
    assert page.count('data-chrome-help=') == 2 and '| 操作 |' not in page
    assert rich.help_parts(ui, '# t\n\n本文\n', 'x') == ('# t\n\n本文\n', [])
    # 🎨 #867: a manual is a rendered fragment, so its alert and footnote bring their styles as the page's own do
    styled = rich.help_parts(ui, '# t\n\n## ❓ 使い方\n\n> [!NOTE]\n> 確認します。\n\n脚注[^a]。\n\n[^a]: 注です。\n', 'x')[1][0]
    assert 'markdown-alert' in styled['html'] and '.markdown-alert' in styled['css'] and '.footnotes' in styled['css']
    for bad in ('## 💡 ヒント\n\n本文だけ\n', '## ❓ a\n\nx\n\n## ❓ b\n\ny\n'):
        with pytest.raises(ValueError):
            rich.help_parts(ui, bad, 'x')
    # every 🧰 page (docs/site.md ``tools``) says both, so the side shows ❓ and 💡 on each; 📝 the editor reads the hints as a table
    sources = [(row['id'], f"docs/site.md#{row['id']}") for row in _front().manuscript(ROOT)['tools'] if row['from']]
    assert len(sources) == len(PAGES._front_module().portal_tools())
    # 📏 and each says enough: ❓ rows (table rows and list items) and 💡 hints per page, 🏠 the top's too, at least the floor
    fill, ids = {}, {key for page in (SITE / 'tools/index.html', *(SITE / 'tools/views').glob('*.html'))
                     for key in re.findall(r'\sid="([^"]+)"', page.read_text(encoding='utf-8'))}
    builds = {card['id']: card['build']['repository'] for card in PAGES._front_module().portal_tools() if 'build' in card}
    receipt = json.loads(_RECEIPT.read_text(encoding='utf-8')) if _RECEIPT.is_file() else {'commits': {}, 'failed': {}}
    for tool, source in [('home', 'docs/site.md'), *sources]:
        rest, parts = rich.help_parts(ui, SITE_READ(source), rich.page_key(source))
        assert [part['html'].count('data-chrome-help="manual"') + 2 * part['html'].count('data-chrome-help="hint"') for part in parts] == [1, 2], source
        manual, hint = (part['html'] for part in parts)
        missing = set(re.findall(r'<a [^>]*href="#([^"]+)"', manual)) - ids   # ↪️ a manual's row that jumps to a field lands on one
        if tool in builds and tool not in MADE:
            # The bare follow-main stage does not fetch another repository's UI.
            # If a checkout was actually supplied, failing to build is not an
            # excuse to skip the live target check.
            assert builds[tool] not in receipt['commits'] and tool not in receipt['failed'], (tool, receipt)
            placeholder = shell_panel(tool)
            assert '⏸' in placeholder and f'https://github.com/{builds[tool]}' in placeholder, tool
            assert not re.search(r'data-chrome-help="(?:manual|hint)"', placeholder), tool
        else:
            assert not missing, (source, missing)
        fill[tool] = (manual.count('<tr') - manual.count('<thead') + manual.count('<li'), hint.count('data-ui-coach-target='))
    assert all(rows >= 4 and hints >= 2 for rows, hints in fill.values()), fill
    assert '<td>どこを直すか</td>' in rich.render_fragment(rich.preset_documents()['docs/site.md#handbook'], build_time={})


def test_manuscript_help_keeps_fenced_headings_as_code():
    import pysaiyanweboo as ui

    rich = _front()._rich_markdown()
    example = "~~~markdown\n## 💡 Example only\nplain text\n~~~\n\n"
    manual = "## ❓ Manual\n\n```text\n## A literal heading\n```\n\n### Details\n\nafter the example\n\n"
    prose = "# Tools\n\n" + example
    tail = "## Notes\n\nKeep this in the manuscript.\n"
    rest, (sheet,) = rich.help_parts(ui, prose + manual + tail, "example")
    assert rest == prose + tail
    assert "## A literal heading" in sheet["html"]
    assert "after the example" in sheet["html"]


@pytest.mark.parametrize('level', ('bare', 'prose', 'manual', 'as-written', 'everything'))
def test_every_tool_manuscript_is_a_page_at_each_level_of_its_gradation(level, tmp_path):
    """📶 Every 🧰 page's manuscript (docs/site.md ``pages``) cut to a level of its gradation, from bare (its title and app) to
    everything (all of it, then every notation 📗 the handbook shows) is still a page: its app once, its prose around it, ❓ from
    the level that holds it and 💡 from the one after; as written it is the manuscript itself. tests/test_front_page.py tries the
    same levels in a browser in each language and width (project_pages.py --stage DIR --gradation LEVEL)."""
    from pswlib import page as psw_page
    import pysaiyanweboo as ui
    front, rich = _front(), _front()._rich_markdown()
    assert rich.GRADATION == ('bare', 'prose', 'manual', 'as-written', 'everything')
    rank = rich.GRADATION.index(level)
    for row in (row for row in front.manuscript(ROOT)['tools'] if row['from']):
        source = f"docs/site.md#{row['id']}"
        written = SITE_READ(source)
        text = rich.gradation(written, level)
        sizes = [len(rich.gradation(written, step)) for step in rich.GRADATION]
        assert sizes == sorted(sizes) and rich.gradation(written, 'as-written') == written, row
        assert rich.app_named(text) == rich.app_named(written), row                     # 🧰 the app, at every level
        path = tmp_path / f"{row['id']}.md"
        path.write_text(text, encoding='utf-8')
        key = row['id'] if rich.app_named(written) else path.stem
        if rich.app_named(written):
            page = rich.around_app(ui, psw_page.render_document(title='x', trusted_html='<main></main>'), str(path), row['id'])
        else:
            page = rich.manuscript_panel(ui, str(path))
        assert (f'id="{key}-manual"' in page) == (rank >= 2) and (f'id="{key}-hint"' in page) == (rank >= 3), (level, row)
        # 📚 a section the pull-down at the top of the page opens (🎬 its examples) is not shown again below it
        prose = re.findall(r'^## (?![❓💡] )(.+)$', rich.picked_out(rich.gradation(written, 'prose'), row['id']), re.M)
        shown = [html.escape(heading.strip(), quote=False) in page for heading in prose]
        assert all(shown) if rank >= 1 else not any(shown), (level, row)
        if level == 'bare' and rich.app_named(written):
            assert 'data-manuscript=' not in page and 'data-made-of' in page, row        # nothing around the app but its 📦 repositories
        if level == 'everything' and source != rich.SOURCE:
            assert all(mark in page for mark in ('ascii-artist-card-diagram', 'dragowing-figure', '<math')), row
    with pytest.raises(KeyError):
        rich.gradation(written, 'more-than-everything')


def test_pocket_checkpoint_tables_use_the_notes_circuits_fixed_provider_once(monkeypatch):
    from math import exp
    rich = _front()._rich_markdown()
    notes = [(title, path, SITE_READ(path)) for path, title in rich.simulation_entries()]
    all_exhibits = rich.gathered_markdown('# 🧪\n\n```toon\ngather:\n  kind: ffss\n```\n', notes)
    blocks = rich.toon_values(all_exhibits, "ffss")
    assert [b['checkpoints'] for b in blocks] == [[1, 3, 6], [1, 2, 10]]
    engine = rich._ffss_engine()
    views = engine.case_views
    calls = []

    def tracked(block):
        result = views(block)
        calls.append(result["simulation"])
        return result

    monkeypatch.setattr(engine, 'case_views', tracked)
    for i, block in enumerate(blocks):
        charts, table, screens = rich._ffss_parts(block, both=True)
        assert len(calls) == i + 1 and len(charts) >= 2 and screens
        rows = [f"| {step} | {case['y'][case['step'].index(step)]:.6g} | "
                f"{case['label']} |" for step in block['checkpoints'] for case in calls[-1]['cases']]
        offsets = [table.index(row) for row in rows]
        assert len(set(offsets)) == len(rows) == 9 and offsets == sorted(offsets)
    cap = blocks[-1]
    charts, scaled, _ = rich._ffss_parts(cap, both=True)
    assert 'ms' in charts[0][1] and 'µC' in scaled
    assert f"| 2 | {100 * exp(-1):.6g} |" in scaled
    assert "計算ステップ" in rich.render_terminal(all_exhibits, color=False, width=100)
    assert rich.render_fragment(all_exhibits, build_time={}).count("総量の誤差（整数単位）") == 2


@pytest.mark.parametrize("steps", [[], [True], [1.0], [2, 1], [1, 1], [-1], [11], "2"])
def test_pocket_checkpoint_rejects_invalid_or_missing_steps(steps):
    rich = _front()._rich_markdown()
    (block,) = rich.toon_values(_relaxation(), "ffss")
    with pytest.raises(ValueError, match="ffss checkpoints"):
        rich._ffss_parts({**block, "checkpoints": steps})


def test_pocket_checkpoint_does_not_invent_a_step_zero_flow():
    rich = _front()._rich_markdown()
    (block,) = rich.toon_values(_relaxation(), "ffss")
    block.update(quantity="flow", observe=0, checkpoints=[0])
    with pytest.raises(ValueError, match="observed steps"):
        rich._ffss_parts(block)


def test_paged_html_manual_keeps_all_steps_in_terminal():
    rich = _front()._rich_markdown()
    manual = SITE_READ("docs/site.md#better-than-word")
    help_section = manual.split("## ❓ 使い方", 1)[1].split("## 💡 ヒント", 1)[0]
    for color, width in ((False, 40), (True, 100)):
        rendered = rich.render_terminal(help_section, color=color, width=width)
        steps = ["① 区切りを入れる", "② 保存形式を選ぶ", "③ 保存したHTMLを開く"]
        positions = [rendered.index(step) for step in steps]
        assert positions == sorted(positions)


def test_slide_studio_composes_native_regions_from_its_manuscript(tmp_path, monkeypatch):
    """Only the PSWB slots move; shared controls, model, files and host protocol do not."""
    from pswlib import chrome as psw_chrome
    from scripts import publish_slide_studio as studio
    import pysaiyanweboo as ui
    from pswlib import workbench

    office = tmp_path / "office" / "ironlib"
    office.mkdir(parents=True)
    shell_raw = (ROOT / "vendor/ironlib/slide_shell.json").read_bytes()
    (office / "slide_shell.json").write_bytes(shell_raw)
    (office / "studio_model.cjs").write_bytes(b"/* Test model: the publisher must not rewrite it. */")
    source = SITE_READ("docs/site.md#slide-studio")
    parse_layout = studio.slide_layout
    authored, design = studio.slide_app(source)
    shell, presets = json.loads(shell_raw), studio.preset_catalog()
    assert workbench.workbench_pages(shell, presets, layout=authored) == workbench.workbench_pages(shell, presets)
    # The same source design reaches HTML and CSS/JS, while a legacy layout is still byte-identical.
    active = tmp_path / "active"
    studio.publish(office.parent, active)
    configured = (active / "index.html").read_bytes()
    assert configured.count(b'data-ui-draft="workbench-design"') == 1
    assert configured.count(b'data-ui-design-movable') == 1
    assert b'data-ui-design-region="status" data-ui-design-movable' in configured
    assert b'id="workbench-design-presets"' in configured
    assert [(row["id"], row["vars"]["--ui-workbench-rail"]) for row in design["presets"]] == [
        ("standard", "0px"), ("compact", "0px"), ("cards", "400px"),
    ]
    assert configured.count(b'<option value="cards"') == 1
    assert design["default"] == "standard"
    assert next(row["labels"] for row in design["presets"] if row["id"] == "standard") == "words"   # 🖼 #809: the first toolbar shows words
    # The standard/compact design formulas are unchanged; the new rail adds layout only.
    from copy import deepcopy
    legacy = deepcopy(design)
    legacy["presets"].pop()
    for row in legacy["presets"]:
        del row["vars"]["--ui-workbench-rail"]
    previous = workbench.workbench_static_assets(design_presets=legacy)
    assets = workbench.workbench_static_assets(design_presets=design)
    assert assets["studio.js"] == previous["studio.js"]
    assert b'--ui-workbench-rail' not in previous["style.css"]
    assert b'.slides-deck{flex:0 0 var(--ui-workbench-rail)' in assets["style.css"]
    assert b'data-ui-design="cards"' in assets["style.css"]
    for name, content in assets.items():   # 🖼 the 🧰 frame's gutter is the one rule the Portfolio adds after PySaiyanWeBoo's (#809)
        assert (active / name).read_bytes() == content + (studio.FRAME_CSS.encode() if name == "style.css" else b"")
    # 🎨 #808 #809: the editor takes the 🧰 screen's palette (modern, dark), not the standalone light green
    assert b'data-ui-theme="modern"' in configured and b'data-ui-theme="green"' not in configured
    assert b'margin-inline-start:16px' in (active / "style.css").read_bytes()
    assert (active / "model.js").read_bytes() == (office / "studio_model.cjs").read_bytes()
    invalid_rail = source.replace("16px,16px,400px", "16px,16px,401px")
    assert invalid_rail != source
    with pytest.raises(ValueError, match="workbench design"):
        studio.publish(office.parent, tmp_path / "invalid-rail", manuscript=invalid_rail)
    assert not (tmp_path / "invalid-rail").exists()
    source = re.sub(r"\ndesign\[[^\n]*\n(?:[ ]+[^\n]*\n)+(?=```)", "\n", source, count=1)
    assert studio.slide_app(source) == (authored, None)
    output = tmp_path / "default"
    studio.publish(office.parent, output, manuscript=source)
    normal = (output / "index.html").read_bytes()
    assert normal.index(b'id="pixel-library"') < normal.index(b'id="slides-toolbar"')
    assert '<option value="triangle" selected title="傾いた辺にできるドットの段差を見る、基本の形">'.encode() in normal   # 🔰 the library's first shape
    changed = source.replace("deck[7]: library,editor,pager,status,toolbar,paste,pixel", "deck[7]: toolbar,library,editor,pager,status,paste,pixel")
    assert changed != source
    alternate = studio.slide_layout(changed)
    assert alternate != authored
    reordered = tmp_path / "reordered"
    studio.publish(office.parent, reordered, manuscript=changed)
    moved = (reordered / "index.html").read_bytes()
    assert moved.index(b'id="slides-toolbar"') < moved.index(b'id="pixel-library"')
    assert normal.split(b'</head>')[0] == moved.split(b'</head>')[0]
    assert psw_chrome.chrome_rows_of(normal.decode()) == psw_chrome.chrome_rows_of(moved.decode())
    for key in (b'workbench-shell', b'workbench-presets'):
        pattern = rb'<script[^>]*id="' + key + rb'"[^>]*>(.*?)</script>'
        assert re.search(pattern, normal, re.S)[1] == re.search(pattern, moved, re.S)[1]
    for name in ("model.js", "studio.js", "style.css"):
        assert (reordered / name).read_bytes() == (output / name).read_bytes()
    for invalid in (source.replace("page[2]: canvas,deck", "page[2]: canvas,canvas"),
                    source.replace("page[2]: canvas,deck", 'page[2]: canvas,"<script>"'),
                    source.replace("page[2]: canvas,deck", "page[1]: canvas")):
        bad = parse_layout(invalid)
        assert bad != authored
        refused = tmp_path / "refused"
        with pytest.raises(ValueError, match="workbench layout"):
            studio.publish(office.parent, refused, manuscript=invalid)
        assert not refused.exists()


def test_pixel_presets_use_pswb_sizes_within_each_shape_bounds():
    """📐 The slide editor's 🎲 presets take PySaiyanWeBoo's PIXEL_GRID_SIZES; a shape is drawn only where its bounds allow."""
    from pswlib import pixel_grid
    spec = importlib.util.spec_from_file_location('slide_studio_presets', ROOT / 'scripts/publish_slide_studio.py')
    studio = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(studio)
    _, catalog = studio.preset_catalog()
    assert catalog['sizes'] == pixel_grid.PIXEL_GRID_SIZES
    for mask in pixel_grid.PIXEL_GRID_MASKS:
        low, high = pixel_grid.PIXEL_GRID_MASK_BOUNDS[mask]
        drawn = {int(key.rsplit('/', 1)[1]) for key in catalog['grids'] if key.startswith(mask + '/')}
        assert drawn == {size for size in pixel_grid.PIXEL_GRID_SIZES if low <= size <= high}, mask


def test_python_rooms_load_what_they_share_from_one_bundle_each():
    """📦 A module several rooms run ships once: each room lists the shared bundles it holds whole, then its own (MAKIMONO's
    pythonRoom writes them in order), so nothing of 50 KB or more ships twice in the site's bundles. Bytes a room
    holds under two paths (each provider's own pin) ship once too: the second is ``{same: file}``."""
    from scripts import board_studio, unit_studio
    rich = _front()._rich_markdown()
    bundles = {path.relative_to(SITE).as_posix(): json.loads(path.read_text(encoding='utf-8'))
               for path in sorted((SITE / 'tools').glob('*/*.json'))
               if path.name in ('python.json', 'sources.json') or path.parent.name == 'python'
               or path.relative_to(SITE).as_posix() == board_studio.RIG_ROOM}
    assert {name for name in bundles if name.startswith('tools/python/')} == {f'tools/python/{name}.json' for name in rich.SHARED_ROOMS}
    assert {'tools/chat/sources.json', 'tools/molecule/python.json', rich.ROOM} <= set(bundles)
    assert bundles[board_studio.RIG_ROOM] == {'pythdragoras_joint_kinematics_3d.py': board_studio.rig_provider_source()}
    assert 'pythdragoras_joint_kinematics_3d.py' not in bundles[board_studio.ROOM]
    assert bundles[unit_studio.EXACT_SOURCES] == {
        'pythdragoras.py': (ROOT / 'vendor/pythdragoras.py').read_text(encoding='utf-8'),
        'unit_studio.py': (ROOT / 'scripts/unit_studio.py').read_text(encoding='utf-8')}
    assert 'pythdragoras.py' not in bundles[unit_studio.SOURCES]
    assert bundles[PAGES.SAVE_SOURCES] == {'aoi_mesh3d.py': (ROOT / 'vendor/aoi_mesh3d.py').read_text(encoding='utf-8'),
                                           'aoi_pdf_text_coverage.py': (ROOT / 'vendor/aoi_pdf_text_coverage.py').read_text(encoding='utf-8'),
                                           'application_assistance.py': (ROOT / 'vendor/aoi_application_assistance.py').read_text(encoding='utf-8')}
    assert '"aoi_pdf_text_coverage", "audit_text_coverage"' in PAGES.SAVE_JS
    same = {file: held['same'] for file, held in bundles[rich.ROOM].items() if not isinstance(held, str)}   # ♻️ pinned twice, shipped once
    assert same['vendor/ironmate/toon_format/_decoder.py'] == 'toon_format/_decoder.py'
    assert not [file for name, files in bundles.items() for file in files if file.startswith('pswlib/') and file.rsplit('/', 1)[-1] in (
        'html.py', 'mathml.py', 'xml_structure.py', 'json_structure.py')]       # 🏷 Ironmate's modules ship once, under ironlib/
    assert not any(held for name in bundles if name.startswith('tools/python/') for held in bundles[name].values() if not isinstance(held, str))
    held = {}
    for name, files in bundles.items():
        for file, text in files.items():
            if isinstance(text, str):
                held.setdefault(text, []).append((name, file))
    assert [places for text, places in held.items() if len(places) > 1 and len(text.encode()) >= 50_000] == []   # whatever the path
    assert same['vendor/cli_args/cli_args.py'] == 'cli_args.py'                 # 📦 DRAgoWing's own pin, from the bundle 💬 loads too
    whole = {'toon_format/__init__.py': '1', 'toon_format/LICENSE': '2', 'ironlib/json_structure.py': '3', 'markdown.py': '4', 'mine.py': '5',
             'vendor/copy.py': '3'}
    split = rich.room_bundles(whole, 'tools/mine/python.json')                  # 📦 only a bundle held whole is taken out (words: no ascii_artist.py)
    assert list(split) == ['tools/python/toon.json', 'tools/mine/python.json'] and split['tools/mine/python.json'] == {
        'markdown.py': '4', 'mine.py': '5', 'vendor/copy.py': {'same': 'ironlib/json_structure.py'}}
    assert list(rich.room_bundles({'makimono_pyodide.py': '1'}, 'tools/mine/python.json')) == ['tools/python/room.json']   # nothing of its own left
    assert json.loads(rich.room_files(split)['tools/python/toon.json']) == split['tools/python/toon.json']



def test_ask_compact_uses_short_context_without_changing_the_question():
    from unittest.mock import patch
    question = "ジュールのSI基本単位は？"
    found = {"repos": ["不要な巨大要約" * 100], "concepts": ["J = kg m² s⁻²"],
             "files": ["repo/units.py"], "names": ["not-needed"] * 100}
    with patch.object(CHAT, "grounding", return_value=found), patch.dict(CHAT._STATE, {"route": {"offered": ["find"]}, "calls": [{"ok": True, "call": "find"}]}):
        messages = json.loads(CHAT.ask_messages("/ask " + question, compact=True))
        assert messages[-1] == {"role": "user", "content": question}
        assert "J = kg m² s⁻²" in messages[0]["content"]
        assert "不要な巨大要約" not in messages[0]["content"] and "not-needed" not in messages[0]["content"]
        assert len("".join(m["content"] for m in messages).encode("utf-8")) <= 640
        assert CHAT._STATE["route"] is None and CHAT._STATE["calls"] == []
        receipt = CHAT.ask_html("答え", 3, 1, compact=True)
        assert CHAT.WORDS["ask_compact_note"] in receipt and CHAT.RUNTIME["model"].rsplit("/", 1)[-1] in receipt
        assert CHAT.RUNTIME["lite"].rsplit("/", 1)[-1] not in receipt
        longer = "長い質問" * 300
        assert json.loads(CHAT.ask_messages("/ask " + longer, compact=True))[-1]["content"] == longer



@pytest.mark.parametrize("width", [320, 390, 1280])
def test_centrality_audit_keeps_console_cards_aligned_and_scrollable(width):
    from btk import serve_static
    sync_api = pytest.importorskip("playwright.sync_api")
    with serve_static(SITE) as origin, sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chromium")
        try:
            page = browser.new_page(viewport={"width": width, "height": 900}, service_workers="block")
            page.goto(origin + "/index.html")
            cards = page.locator("#tools a.ui-console")
            assert cards.count() == len(PAGES._front_module().PORTAL)
            assert page.locator("#tools .ui-console-text").count() == 0
            sizes = cards.evaluate_all("els=>els.map(el=>{const r=el.getBoundingClientRect();return [r.y,r.height]})")
            assert max(y for y, _ in sizes) - min(y for y, _ in sizes) <= 1
            assert max(h for _, h in sizes) - min(h for _, h in sizes) <= 1
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.goto(origin + "/tools/#honesty")
            table = page.locator("#honesty-centrality")
            sync_api.expect(table).to_be_hidden()                              # 🧭 one section at a time: its link opens it
            page.locator("#honesty .ui-navbar a", has_text="制約と負債").click()
            debt = page.locator("#honesty .ui-filter").last
            assert debt.locator('li[data-ui-tags]').count() == 11
            done = debt.get_by_label('✅ 移管完了')
            done.check()
            sync_api.expect(debt.locator('li[data-ui-tags]:visible')).to_have_count(5)
            done.uncheck()
            sync_api.expect(debt.locator('li[data-ui-tags]:visible')).to_have_count(11)
            page.goto(origin + "/tools/#honesty-公開リンクの中心性")          # 🔗 a section has an address of its own
            sync_api.expect(table).to_be_visible()
            sync_api.expect(debt).to_be_hidden()
            assert table.locator("a").count() == 0  # report-generated links never affect the measured graph
            assert table.locator("tbody tr").count() == len(PAGES._front_module().portal_tools()) + 2
            region = table.locator("xpath=ancestor::*[@data-ui-scroll='table']")
            assert region.count() == 1
            dimensions = region.evaluate("el=>({wide:el.scrollWidth>el.clientWidth,scroll:(el.scrollLeft=el.scrollWidth)})")
            if dimensions["wide"]:
                assert region.evaluate("el=>el.scrollLeft") > 0
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        finally:
            browser.close()


def test_direct_si_unit_reference_is_exact_and_unambiguous():
    for label, expected in (("ジュール", "1 J = 1 kg·m²·s⁻²"), ("J", "1 J = 1 kg·m²·s⁻²"),
                            ("ニュートン", "1 N = 1 kg·m·s⁻²"), ("クーロン", "1 C = 1 s·A"), ("kg", "1 kg = 1 kg")):
        output = CHAT.ask_unit_reference(f"/ask {label}のSI基本単位は？")
        assert expected in output and "生成モデル未使用" in output
    for text in ("/ask CのSI基本単位は？", "/ask FのSI基本単位は？", "/ask 何かのSI基本単位は？",
                 "/ask --lite ジュールのSI基本単位は？", "/ask 1+1のSI基本単位は？",
                 "/ask ジュールのSI基本単位は？\n次の質問", "/ask ジュールについて詳しく"):
        assert not CHAT.ask_unit_reference(text)
    assert PAGES.chat_sources()['unitcalc.py'] == (ROOT / 'vendor/unitcalc.py').read_text(encoding='utf-8')
    assert 'ontolib/knowledgegraph.py' in PAGES.chat_rooms()['tools/python/onto.json']
    assert 'ontolib/knowledgegraph.py' not in PAGES.chat_rooms()[PAGES.CHAT_SOURCES]
    assert 'unitcalc.py' in PAGES.chat_rooms()['tools/python/unit.json']
    assert 'unitcalc.py' not in PAGES.chat_rooms()[PAGES.CHAT_SOURCES]


def test_every_tool_lists_its_repositories_once_at_its_end_and_not_in_its_words():
    """📦 A repository's own name is no term of the trade: a tool's words do without it, and the closed list at the page's end names it."""
    rich, front = PAGES._rich(), _front().manuscript(ROOT)
    roles = {row['name'] for row in front['made_of']}
    tools = [row for row in front['tools'] if row['from']]
    assert {name for row in tools for name in row['from'].split()} == roles
    for row in tools:
        listed = rich.made_of(row['id'])['html']
        assert '<details' in listed and '<details open' not in listed
        assert re.findall(r'href="https://github\.com/myon-bioinformatics/([^"]+)"', listed) == row['from'].split()
    own = r'(?<![A-Za-z])(?:SSIS|FFSS|PSWB|Aoi|ONTO|SciSeqInfSuites|FluidFullSpeedSimulation|DRAgoWing|PythDRagoras|TaxOntOy)(?![A-Za-z])'
    notes = [(path, rich.read(path)) for path, _ in rich.simulation_entries()]
    for path, text in [(f"docs/site.md#{row['id']}", rich.read(f"docs/site.md#{row['id']}")) for row in tools
                       if row['id'] not in {'chat', 'honesty'}] + notes:   # 🔎 a search over the repositories, and the list of what is owed to them
        shown = re.sub(r'https?://[^\s)"]+', '', re.sub(r'^python -S .+$', '', text, flags=re.M))
        assert not re.findall(own, shown), path


# ── 🧭 行政手続きナビ (scripts/procedure_guide.py, docs/procedures.md) ──────────────────────────────────────────────────

@pytest.fixture(scope="module")
def guide():
    sys.path.insert(0, str(ROOT / "vendor"))
    from scripts import procedure_guide
    return procedure_guide, procedure_guide.Guide(procedure_guide.tables(ROOT))


def test_every_procedure_decides_and_estimates_as_its_own_samples_say(guide):
    tool, ready = guide
    public = tool.Guide(tool.published(tool.tables(ROOT), {}))
    assert len(ready.programs) == len(public.programs) == 104
    assert sum(len(program["tests"]) for program in ready.programs.values()) == 391
    for name, program in ready.programs.items():
        said = {sample["truth"] for sample in program["tests"]}
        assert {"true", "false"} <= said, name                                             # each has a sample that fits and one that does not
        for sample in program["tests"]:
            assert ready.truth(sample["facts"])[name] == sample["truth"], (name, sample)
            if sample.get("amount") is not None:
                res = tool.results(public, {**tool.start(), "facts": sample["facts"]})
                card = next(((row, sure) for sure, rows in ((True, res["likely"]), (False, res["confirm"]))
                             for row in rows if row["id"] == name), None)
                assert card is not None, (name, sample, "no visible card")
                row, sure = card
                got = next((one["range"] for one in row["amounts"]
                            if one["range"] is not None and (sure or one["range"][1] > 0)), None)
                assert got is not None and abs(got[0] - sample["amount"]) <= 1 and got[0] == got[1], (name, sample, got)
            if sample.get("formula_amount") is not None:
                # Historical arithmetic evidence, never a fallback for the first visible estimate.
                got = next((amount for row in ready.amounts(program, sample["facts"])
                            if (amount := tool.estimate(row["expr"], sample["facts"], ready.cuts)[0]) is not None), None)
                assert got is not None and abs(got[0] - sample["formula_amount"]) <= 1 and got[0] == got[1], (name, sample, got)


def test_procedures_carry_their_official_source_and_ask_only_what_they_use(guide):
    tool, ready = guide
    used = {tool.condition(atom)[0] for atom in ready.atoms}
    for name, program in ready.programs.items():
        assert program["kind"] in tool.KINDS and program["docs"] and program["deadline"] and program["where"], name
        assert all(tool.condition(atom)[0] in ready.events for atom in ready._atoms(program["needs"][0])), name    # what happened comes first
        assert all(one["with"] in ready.programs and one["kind"] in ("either", "first") for one in program["relations"]), name
        assert program["sources"] and all(re.fullmatch(r"\d{4}-\d\d-\d\d", one["checked"]) and one["quotes"] for one in program["sources"]), name
        for place in program.get("places", ()):                                               # 📍 each city's own row, with its own evidence
            assert place["id"] in {option[1] for option in ready.facts["city"]["options"]} and place["until"] and place["copay"] and place["limit"] and place["apply"], place
            assert place["sources"] and all(one["quotes"] and one["url"].startswith("https://") for one in (*place["sources"],)) and place["form"]["url"].startswith("https://"), place
        for link in (program["form"], program.get("online"), *program["sources"]):
            assert link is None or urlparse(link["url"]).scheme == "https", (name, link)
        for row in program["amounts"]:
            used |= tool.names_in(row["expr"])
            beside = [atom for side in ("when", "unless") for atom in (row.get(side) or "").split(" & ") if atom]
            assert {tool.condition(atom)[0] for atom in beside} <= set(ready.facts), (name, beside)
    assert used - set(ready.events) == set(ready.facts)                                       # no question that changes nothing (マイナンバー, 氏名 …)


def test_a_range_decides_only_when_all_of_it_lies_on_one_side(guide):
    tool, ready = guide
    assert tool.holds("medical_paid > 100000", {"medical_paid": [100001, 200000]}) is True
    assert tool.holds("medical_paid > 100000", {"medical_paid": [50000, 100000]}) is False
    assert tool.holds("medical_paid > 100000", {"medical_paid": [50000, 200000]}) is None and tool.holds("medical_paid > 100000", {}) is None
    amount = ready.programs["iryohi-kojo"]["amounts"][0]["expr"]
    facts = {"medical_paid": [200000, 299999], "reimbursed": 0, "salary": 5000000}
    assert tool.estimate(amount, facts, ready.cuts) == ((100000, 199999), [])
    assert tool.estimate(amount, {"medical_paid": 300000}, ready.cuts)[0] is None             # nothing is guessed for what was not said
    with pytest.raises(ValueError):
        tool.value_of("__import__('os')", {})


def test_an_exception_keeps_a_procedure_open_and_an_estimate_is_the_person_s_own(guide):
    """❗ A need with ``else`` never sends anyone away; ``when`` / ``unless`` leave only the estimate that is theirs."""
    tool, ready = guide
    late = {"ev_death": "yes", "dead_relation": "parent", "debt_refuse": "yes", "death_months": 5}
    got = tool.results(ready, {**tool.start(), "facts": late})
    row = next(row for row in got["confirm"] if row["id"] == "sozoku-hoki")
    assert row["open"] == [] and "知ってから3か月以内" in row["exceptions"][0]
    assert ready.truth({**late, "debt_refuse": "no"})["sozoku-hoki"] == "false" and ready.truth({**late, "death_months": 1})["sozoku-hoki"] == "true"
    paid = {"ev_medical": "yes", "insurance": "kenpo", "age": 45, "salary": 3000000, "medical_month": 90000}
    shown = lambda **more: [amount["expr"] for amount in ready.amounts(ready.programs["kogaku-ryoyohi"], paid | more)]
    every = [amount["expr"] for amount in ready.programs["kogaku-ryoyohi"]["amounts"]]
    assert shown() == every[:2] and shown(nontax="yes") == every[1:2] and shown(nontax="no", kogaku_many="yes") == [every[0], every[2]]
    for eligible, name in (({"ev_sick": "yes", "work_injury": "yes", "work": "none"}, "rosai"),                      # hurt at work, then left the job
                           ({"ev_child": "yes", "single_parent": "no", "yoikusha": "yes", "kids": 1, "salary": 2000000}, "jido-fuyo"),
                           ({"ev_death": "yes", "dead_living": "yes", "dead_relation": "child", "dead_kousei": "no", "kids18": 1}, "izoku-nenkin")):
        assert ready.truth(eligible)[name] == "true", name


def test_a_city_s_own_row_takes_the_place_of_the_general_one(guide):
    tool, ready = guide
    from scripts.cli_support import rich_markdown as rich
    words = tool.guide_words()
    state = tool.step(ready, tool.start(), {"kind": "consult", "text": "横浜市で子どもの病院代がかかる", "events": []})
    assert state["facts"]["city"] == "yokohama"
    cards = lambda city: tool.view(ready, {**state, "facts": {**state["facts"], "youngest_age": 6, "city": city}}, words)["cards"]
    row = next(row for row in ready.programs["kodomo-iryohi"]["places"] if row["id"] == "yokohama")
    assert "📍 横浜市" in cards("yokohama") and row["form"]["url"] in cards("yokohama") and row["sources"][0]["url"] in cards("yokohama")
    assert "📍" not in cards("other") and "市区町村で違う" in cards("other")
    # City information remains provisional until its full date/age/insurance/income rule is modeled.
    assert 'data-program="kodomo-iryohi" data-truth="unknown"' in cards("yokohama")
    assert "自治体の窓口で確認" in cards("yokohama")
    source = row["sources"][0]
    data = tool.tables(ROOT)
    now = tool.published(data, {tool.address(source): {"state": "same", "on": "2026-12-30", "found": []}})
    local = next(p for p in now["programs"] if p["id"] == "kodomo-iryohi")
    chosen = next(p for p in local["places"] if p["id"] == "yokohama")
    assert chosen["sources"][0]["observation"] == "unverified" and "quotes" not in chosen["sources"][0]
    now = tool.published(data, {tool.address(source): {"state": "changed", "on": "2026-12-30", "found": [], "missing": source["quotes"]}})
    facts = {**state["facts"], "youngest_age": 6, "city": "yokohama"}
    state2 = {**state, "facts": facts}
    results = tool.results(tool.Guide(now), state2)
    candidate = next(p for p in results["confirm"] if p["id"] == "kodomo-iryohi")
    assert candidate["held"] and candidate["amounts"] == []
    assert "確認未完了" in tool.view(tool.Guide(now), state2, words)["cards"]
    unknown = {**state2, "facts": {**facts, "city": "other"}}
    assert not next(p for p in tool.results(tool.Guide(now), unknown)["confirm"] if p["id"] == "kodomo-iryohi")["held"]



def test_the_guide_goes_from_words_to_the_next_question_and_never_stops_at_unknown(guide):
    tool, ready = guide
    state = tool.step(ready, tool.start(), {"kind": "consult", "text": "去年入院して、病院代が３０万円かかった", "events": []})
    assert state["facts"] == {"ev_medical": "yes", "medical_paid": 300000}
    first = tool.results(ready, state)
    assert "iryohi-kojo" in {row["id"] for row in first["confirm"]} and first["question"]["for"] == "decide"
    asked = []
    while question := tool.results(ready, state)["question"]:                                  # わからない to everything: it ends, and what is open stays
        assert question["fact"] not in asked
        asked.append(question["fact"])
        state = tool.step(ready, state, {"kind": "skip", "fact": question["fact"]})
    last = tool.results(ready, state)
    assert asked and {row["id"] for row in last["confirm"]} == {row["id"] for row in first["confirm"]} and not last["likely"]
    state = tool.step(ready, state, {"kind": "answer", "fact": "medical_paid", "value": 0})
    assert "iryohi-kojo" in {row["id"] for row in tool.results(ready, state)["away"]}          # 🚫 said with the answer that took it away
    state = tool.step(ready, state, {"kind": "drop", "fact": "medical_paid"})
    assert "iryohi-kojo" in {row["id"] for row in tool.results(ready, state)["confirm"]}
    for wrong in ({"kind": "answer", "fact": "taxed", "value": "maybe"}, {"kind": "answer", "fact": "name", "value": "yes"}):
        with pytest.raises(ValueError):
            tool.step(ready, state, wrong)


@pytest.mark.parametrize("text,facts", [
    ("父が亡くなった", {"dead_relation": "parent"}), ("先月お母さんが病院で亡くなった", {"dead_relation": "parent"}), ("私の父が他界して2か月", {"dead_relation": "parent", "death_months": 2}),
    ("夫が亡くなって3か月たった", {"dead_relation": "spouse", "death_months": 3}), ("昨日、妻を亡くした", {"dead_relation": "spouse"}), ("今朝、祖父が亡くなった", {"dead_relation": "grand", "death_months": 0}),
    ("兄が亡くなった", {"dead_relation": "sibling"}), ("7歳の娘が亡くなった", {"dead_relation": "child", "youngest_age": None}),
    ("叔父が亡くなった", {"dead_relation": None}), ("義父が亡くなった", {"dead_relation": None}), ("友人の母が亡くなった", {"dead_relation": None}), ("父の兄が亡くなった", {"dead_relation": None}),
    ("横浜市で7歳の子どもの病院代がかかる", {"youngest_age": 7, "city": "yokohama"}), ("息子が3歳で保育園", {"youngest_age": 3}), ("5歳と2歳の子どもがいる", {"youngest_age": None}),
    ("子どもが生まれる", {"youngest_age": 0}), ("妊娠中に会社を辞めた", {"youngest_age": 0}), ("生後3か月の赤ちゃん", {"youngest_age": 0}), ("子どもが生まれた", {"youngest_age": None}), ("流産した。妊娠中だった", {"youngest_age": None}),
    ("82歳の母の介護、要介護3", {"care_age": 82, "care_level": "kaigo", "ev_care": "yes"}), ("要支援2と言われた", {"care_level": "shien"})])
def test_the_guide_does_not_ask_again_what_was_written(guide, text, facts):
    """💬 Who died, how old the child is, how much care: read where the words say it, and left to the question where they do not."""
    got = guide[1].read(text)
    assert {name: got.get(name) for name in facts} == facts


def test_unticking_what_happened_takes_it_back(guide):
    tool, ready = guide
    state = tool.step(ready, tool.start(), {"kind": "consult", "text": "父が亡くなった", "events": []})
    state = tool.step(ready, state, {"kind": "consult", "text": "7歳の子の病院代", "events": []})                 # its box was unticked before 🔎
    assert {name for name in ready.events if name in state["facts"]} == {"ev_medical"} | ({"ev_child"} & set(state["facts"]))
    again = tool.step(ready, state, {"kind": "consult", "text": "", "events": ["ev_medical"]})
    assert again["facts"]["ev_medical"] == "yes" and "ev_child" not in again["facts"] and again["facts"]["youngest_age"] == 7


def test_the_guide_reads_the_examples_the_page_offers(guide):
    tool, ready = guide
    from scripts.cli_support import rich_markdown as rich
    words = tool.guide_words()
    for text in words["samples"].split(" / "):
        assert any(name in ready.read(text) for name in ready.events), text
    assert ready.read("こんにちは") == {}
    shown = tool.view(ready, tool.step(ready, tool.start(), {"kind": "consult", "text": "<b>父が亡くなった</b>"}), words)
    assert "<b>" not in "".join(shown.values()) and "相続放棄" in shown["cards"]


def test_a_source_that_loses_its_sentence_holds_the_estimate(guide):
    """🔁 Found before and gone now is a change; never found is not one; a page that does not answer keeps what was known."""
    tool, _ = guide
    source = lambda url, *quotes: {"url": url, "title": "t", "as_of": "", "checked": "2026-12-30", "quotes": list(quotes)}
    row = next(row for row in tool.tables(ROOT)["programs"] if row["id"] == "iryohi-kojo")
    data = {**tool.tables(ROOT), "programs": [{**row, "relations": [], "sources": [source("https://a.example/1#top", "最高で200万円", "10 万円"), source("https://a.example/2", "書いていない句")]}]}
    pages = {"https://a.example/1": tool.page_text("<p>最高で<b>200</b>万円、\n10万円</p><script>x</script>".encode("shift_jis"), "text/html; charset=Shift_JIS"),
             "https://a.example/2": "別の文"}
    assert tool.page_text("<title>会議録</title>二十三区は全て".encode("cp932")) == "会議録二十三区は全て"                  # 📜 an old page that does not say its charset
    assert "pypdf[crypto]" in (ROOT / "pyproject.toml").read_text(encoding="utf-8")                                                    # 🔒 or the locked official PDFs go unread
    first = tool.observe(data, {}, pages.__getitem__, "2026-12-30")
    assert [first[url]["state"] for url in pages] == ["same", "unmatched"]
    assert "now" not in first["https://a.example/1"] and first["https://a.example/2"]["now"] == {"書いていない句": "別の文"}
    assert tool.observe(data, first, {"https://a.example/2": "別の文"}.__getitem__, "2027-01-02") == {**first, "https://a.example/2": {**first["https://a.example/2"], "on": "2027-01-02"}}   # what matched waits a week, what did not is read the next day
    away = tool.observe(data, first, {}.__getitem__, "2027-01-06")
    assert [away[url]["state"] for url in pages] == ["unread", "unread"] and len(away["https://a.example/1"]["found"]) == 2
    assert tool.observe(data, away, None, "2027-01-06") == away and tool.observe(data, away, pages.__getitem__, "2027-01-07")["https://a.example/1"]["state"] == "same"   # asked again the next day
    pages["https://a.example/1"] = "最高で300万円、10万円"
    for before in (first, away):
        changed = tool.observe(data, before, pages.__getitem__, "2027-01-20")
        assert changed["https://a.example/1"]["state"] == "changed" and changed["https://a.example/2"]["state"] == "unmatched"
        assert changed["https://a.example/1"]["now"] == {"最高で200万円": "最高で300万円、10万円"}                                   # 🔎 what the page says instead
    assert tool.observe(data, changed, pages.__getitem__, "2027-01-27")["https://a.example/1"]["state"] == "changed"     # until the manuscript is read again
    assert tool.published(data, first)["programs"][0]["held"] is False
    held = tool.Guide(tool.published(data, changed))
    state = {**tool.start(), "facts": {"ev_medical": "yes", "taxed": "yes", "medical_paid": 300000, "reimbursed": 0, "salary": 5000000}}
    assert held.truth(state["facts"]) == {"iryohi-kojo": "true"} and tool.results(held, state)["likely"][0]["amounts"] == []
    assert tool.results(tool.Guide(data), state)["likely"][0]["amounts"][0]["range"] == (200000, 200000)  # immutable manuscript comparison
    published = tool.published(data, first)
    public_program = published["programs"][0]
    assert public_program["amount_owner"] == "application-assistance" and public_program["amounts"] == []
    assert [source["observation"] for source in public_program["sources"]] == ["same", "unmatched"]
    assert tool.results(tool.Guide(published), state)["likely"][0]["amounts"] == []
    cards = tool.view(tool.Guide(published), state, tool.guide_words(), today=__import__("datetime").date(2027, 1, 1))["cards"]
    assert "data-guide-detail" in cards and "data-guide-source-state=\"unmatched\"" in cards
    assert "ページの基準日: 基準日未確認（最新とは限りません）" in cards   # 🧭 an empty as_of is shown unverified, never silently current (#1100)
    assert "200,000" not in cards and "20万円" not in cards
    unknown = tool.published(data, {})["programs"][0]
    unread = tool.published(data, away)["programs"][0]
    assert all(row["observation"] == "unverified" for row in unknown["sources"])
    assert all(row["observation"] == "unread" for row in unread["sources"])
    assert unread["sources"][0]["observed_on"] == "2027-01-06"
    assert "data-guide-detail" not in tool.view(held, state, tool.guide_words())["cards"]


def test_the_source_monitor_keeps_previous_evidence_when_pdf_crypto_is_unavailable(guide, monkeypatch):
    from types import SimpleNamespace
    tool, _ = guide
    row = next(row for row in tool.tables(ROOT)["programs"] if row["id"] == "iryohi-kojo")
    source = {"url": "https://example.test/protected.pdf", "title": "official", "checked": "2026-12-30", "as_of": "", "quotes": ["対象条件"]}
    data = {"programs": [{**row, "sources": [source]}]}
    previous = {source["url"]: {"state": "same", "on": "2026-12-30", "found": ["対象条件"], "missing": []}}
    def inaccessible(*args, **kwargs):
        raise ModuleNotFoundError("crypto backend unavailable")
    monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=inaccessible))
    result = tool.observe(data, previous, lambda _: tool.page_text(b"%PDF-encrypted fixture"), "2027-01-08")
    evidence = result[source["url"]]
    assert evidence == {"state": "unread", "on": "2027-01-08", "found": ["対象条件"], "missing": [], "error": "ModuleNotFoundError", "matched_on": "2026-12-30"}
    public = tool.published(data, result)["programs"][0]["sources"][0]
    assert public["seen"] == "" and public["observation"] == "unread"
    monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=lambda _: SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: "Ո଒ͷհޢΛ")])))
    garbled = tool.observe(data, previous, lambda _: tool.page_text(b"%PDF-letters without a map"), "2027-01-08")[source["url"]]
    assert garbled["state"] == "unread" and garbled["found"] == ["対象条件"]                                # 🔡 not an amendment
    for text in ("対象条件", "カタカナ", "対象条件：𠮷"):
        monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=lambda _: SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: text)])))
        assert tool.page_text(b"%PDF-readable fixture") == tool.plain(text)
    monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=lambda _: SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: "対象条件")])))
    assert tool.observe(data, previous, lambda _: tool.page_text(b"%PDF-readable table"), "2027-01-08")[source["url"]]["state"] == "same"



def test_the_source_monitor_distinguishes_unreadable_from_a_missing_quote(monkeypatch):
    from types import SimpleNamespace
    from scripts import procedure_guide as tool
    url = "https://example.test/official"
    quote = "対象条件"
    source = {"url": url, "title": "official", "checked": "2026-12-30", "as_of": "", "quotes": [quote]}
    data = {"programs": [{"id": "example", "sources": [source]}]}
    previous = {url: {"state": "same", "on": "2026-12-30", "found": [quote], "missing": []}}
    def observe(raw, before=previous):
        return tool.observe(data, before, lambda _: tool.page_text(raw), "2027-01-08")[url]
    maintenance = "<title>ただ今メンテナンス中です｜参考機関</title><body>お待ちください</body>".encode()
    for raw, kind in ((maintenance, "SourceMaintenanceError"), (b"<script>document.write('x')</script><!-- hidden -->", "SourceUnreadableTextError"),
                      ("<p>&nbsp;�</p>".encode(), "SourceUnreadableTextError")):
        unread = observe(raw)
        assert unread == {"state": "unread", "on": "2027-01-08", "found": [quote], "missing": [], "error": kind, "matched_on": "2026-12-30"}
        public = tool.published(data, {url: unread})["programs"][0]
        assert public["sources"][0]["seen"] == "" and not public["held"]
        assert observe(raw, {})["state"] == "unread"
    ordinary = "<title>制度の案内</title><p>メンテナンス中です。対象条件</p>".encode()
    assert observe(ordinary)["state"] == "same"
    absent = "<title>制度の案内</title><p>別の条件</p>".encode()
    changed = observe(absent)
    assert changed["state"] == "changed" and quote in changed["now"]
    assert observe(absent, {})["state"] == "unmatched"
    sticky = observe(maintenance, {url: {**changed, "on": "2027-01-07"}})
    assert sticky["state"] == "changed" and "now" not in sticky
    assert tool.published(data, {url: sticky})["programs"][0]["held"]
    for unreadable in (None, "", "Ո଒ͷհޢΛ"):
        monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=lambda _: SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: unreadable)])))
        assert observe(b"%PDF-fixture")["error"] == "SourceUnreadableTextError"
    monkeypatch.setitem(sys.modules, "pypdf", SimpleNamespace(PdfReader=lambda _: SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: quote)])))
    assert observe(b"%PDF-readable")["state"] == "same"


def test_procedure_copy_keeps_source_observation_warnings(guide, monkeypatch):
    """Copied summaries keep the card's applicable source warning, not another region's."""
    from copy import deepcopy
    from datetime import date
    tool, _ = guide
    monkeypatch.setattr(tool, "jst_day", lambda: date(2027, 1, 1))
    words = tool.guide_words()
    full = tool.tables(ROOT)

    def only(ident):
        row = deepcopy(next(p for p in full["programs"] if p["id"] == ident))
        return {**full, "programs": [row]}, row

    def matched(row):
        seen = {}
        for source in [*row["sources"], *(s for loc in row.get("places", ()) for s in loc["sources"])]:
            rec = seen.setdefault(tool.address(source), {"state": "same", "on": "2027-01-01", "found": []})
            rec["found"] = sorted(set(rec["found"]) | set(source["quotes"]))
        return seen

    def changed_observation(seen, url, status):
        observation = deepcopy(seen)
        if status == "unverified":
            observation.pop(url)
        else:
            record = observation[url]
            record["state"] = status
            if status in ("changed", "unmatched"):
                record["missing"], record["found"] = record["found"], []
        return observation

    data, row = only("jido-teate")
    seen = matched(row)
    state = {**tool.start(), "facts": next(sample["facts"] for sample in row["tests"]
                                          if sample["truth"] == "true" and (sample.get("amount") or 0) > 0)}
    baseline_guide = tool.Guide(tool.published(data, seen))
    baseline = tool.summary(baseline_guide, state, words)
    baseline_result = tool.results(baseline_guide, state)
    baseline_card = next(c for c in baseline_result["likely"] + baseline_result["confirm"] if c["id"] == row["id"])
    assert any(amount["range"] is not None and amount["range"][1] > 0 for amount in baseline_card["amounts"])
    url = tool.address(row["sources"][0])
    for status in ("same", "unread", "unmatched", "unverified", "changed"):
        current = tool.Guide(tool.published(data, changed_observation(seen, url, status)))
        card_html = tool.view(current, state, words)["cards"]
        copied = tool.summary(current, state, words)
        if status in ("unread", "unmatched", "unverified"):
            assert words[status] in card_html and words[status] in copied
            assert copied.replace(f"  ❗ {words[status]}\n", "") == baseline
            assert tool.results(current, state) == baseline_result
        elif status == "same":
            assert copied == baseline
        else:
            assert words["held"] in copied and words["held"] in card_html
            assert 'class="guide-amount"' not in card_html
            result = tool.results(current, state)
            assert all(not c["amounts"] for c in result["likely"] + result["confirm"])

    data, row = only("kodomo-iryohi")
    seen = matched(row)
    local = next(loc for loc in row["places"] if loc["id"] == "yokohama")
    selected = tool.Guide(tool.published(data, changed_observation(seen, tool.address(local["sources"][0]), "unread")))
    canary = "PRIVATE-CANARY-DO-NOT-COPY"
    state = tool.step(selected, tool.start(), {
        "kind": "consult", "text": f"横浜市で子どもの病院代がかかる {canary}", "events": []})
    state["facts"]["youngest_age"] = 6
    assert state["facts"]["city"] == "yokohama"
    assert words["unread"] in tool.view(selected, state, words)["cards"]
    copy_selected = tool.summary(selected, state, words)
    assert words["unread"] in copy_selected and canary not in copy_selected
    other = {**state, "facts": {**state["facts"], "city": "other"}}
    assert words["unread"] not in tool.summary(selected, other, words)
    assert tool.kept(state) == tool.kept(deepcopy(state))
    assert canary not in tool.kept(state)


def test_frozen_source_receipt_ages_in_existing_guide_room(guide, monkeypatch):
    """Fake official receipts and dates, not real law or financial changes."""
    import datetime
    p, _ = guide
    words = p.guide_words()
    src=lambda i: {'url':f'https://example.test/{i}', 'title':f'Source {i}', 'as_of':'', 'checked':'2026-12-30','quotes':[f'条件{i}']}
    main,local,other=map(src,('main','local','other'))
    form=lambda tag:{'url':f'https://example.test/form/{tag}','label':'Form'}
    place=lambda ident, source:{'id':ident,'sources':[source],'until':'','copay':'','limit':'','apply':'','change':'','form':form(ident)}
    program=lambda ident,sources,places=[]:{'id':ident,'name':ident,'emoji':'🧭','kind':'money','plain':'example','needs':['event = yes'],'amounts':[{'expr':'123','unit':'円','label':'amount','note':'test'}],'sources':sources,'places':places,'relations':[],'deadline':'date','form':form(ident),'docs':['doc'],'where':'office','check':['check'],'words':['example']}
    data={'events':[{'id':'event','emoji':'🧭','label':'demo'},{'id':'unused','emoji':'','label':'unused'}],'facts':[{'id':'city','kind':'choice','choices':'local:Local|other:Other','cuts':'','ask':'City','note':'','unit':'','cost':1}],'says':[],
    'programs':[program('localized',[main],[place('local',local),place('other',other)]),program('national',[main])]}
    unused=program('unrelated',[src(i) for i in range(337)]);unused['needs']=['unused = yes'];data['programs'].append(unused)
    all_sources={one['url']:one for p in data['programs'] for one in [*p['sources'],*(one for a in p['places'] for one in a['sources'])]}
    assert len(all_sources)==340
    receipt=lambda one,day:{'state':'same','on':day,'found':one['quotes'],'missing':[]}
    before={url:receipt(one,'2026-12-30') for url,one in all_sources.items()}
    before[main['url']]=receipt(main,'2027-01-09');before[other['url']]=receipt(other,'2027-01-09')
    state={'facts':{'event':'yes','city':'local'},'skipped':[],'asked':None}
    select=lambda got,id:next(r for list_ in (got['likely'],got['confirm']) for r in list_ if r['id']==id)
    card=lambda got,id:got['shown']['cards'].split('data-program="'+id+'"',1)[1].split('</article>',1)[0]
    date=datetime.date.fromisoformat
    monkeypatch.setitem(p._GUIDES, 'guide', p.Guide(p.published(data,before)))
    assert p._GUIDES['guide'].freshness_days==10
    a=p.act(state,None,words,today=date('2027-01-09'))
    b=p.act(state,None,words,today=date('2027-01-10'))
    assert '123円' in card(a,'localized') and words['stale'] not in card(a,'localized')
    assert '123円' not in card(b,'localized') and words['stale'] in card(b,'localized') and words['held_stale'] in card(b,'localized')
    assert words['stale'] in b['summary'] and words['held_stale'] in b['summary'] and 'form/local' in b['summary']
    assert '123円' in card(b,'national') and words['stale'] not in card(b,'national')
    assert b['review_day']=='2027-01-10'
    assert '123円' in card(p.act(state,{'kind':'answer','fact':'city','value':'other'},words,today=date('2027-01-10')),'localized')
    assert p._GUIDES['guide'].programs['localized']['places'][0]['sources'][0]['matched_on']=='2026-12-30'
    # Retry after prior matched: attempt is newer but does not reset last successful match.
    def fetch_fail(url):raise TimeoutError()
    failed=p.observe(data,before,fetch_fail,'2027-01-09',limit=340)
    assert failed[local['url']]['state']=='unread' and failed[local['url']]['matched_on']=='2026-12-30'
    p._GUIDES['guide']=p.Guide(p.published(data,failed))
    unread=p.act(state,None,words,today=date('2027-01-10'))
    assert words['stale'] in card(unread,'localized') and words['unread'] in card(unread,'localized') and '2026-12-30' in card(unread,'localized') and '2027-01-09' in card(unread,'localized')
    assert words['unread'] in unread['summary'] and words['stale'] in unread['summary']
    changed={**before,local['url']:{'state':'changed','on':'2027-01-08','found':[],'missing':local['quotes']}}
    sticky=p.observe(data,changed,fetch_fail,'2027-01-09',limit=340)
    assert sticky[local['url']]['state']=='changed'
    p._GUIDES['guide']=p.Guide(p.published(data,sticky))
    assert words['held'] in card(p.act(state,None,words,today=date('2027-01-10')),'localized')
    # Unknown last match is not fabricated.
    unseen={**before,local['url']:{'state':'unread','on':'2027-01-09','found':local['quotes'],'missing':[]}}
    p._GUIDES['guide']=p.Guide(p.published(data,unseen))
    u=p.act(state,None,words,today=date('2027-01-10'))
    assert words['unread'] in card(u,'localized') and words['stale'] not in card(u,'localized') and '123円' in card(u,'localized')
    # At most 150 per day. Simulate 313 synchronized matches, 27 fresh, one missed round.
    urls=list(all_sources); queue={url:receipt(all_sources[url],'2026-12-30' if i<313 else '2027-01-05') for i,url in enumerate(urls)}
    for day,n in [('2027-01-06',150),('2027-01-07',150),('2027-01-08',13)]:
     after=p.observe(data,queue,lambda url:p.plain(all_sources[url]['quotes'][0]),day)
     assert sum(after[u]!=queue[u] for u in queue)==n
     pub=p.published(data,after);assert pub['source_freshness_days']==10
     assert not any(p.source_is_stale(one,10,date(day)) for row in pub['programs'] for one in [*row['sources'],*(one for place in row.get('places',[]) for one in place['sources'])])
     queue=after

    for bad in ("", "not-a-date", "2027-02-31","2026-12-3","2027-02-01"):
     corrupt={**before,local['url']:{**before[local['url']],"on":bad}}
     p._GUIDES['guide']=p.Guide(p.published(data,corrupt))
     u=p.act(state,None,words,today=date('2027-01-10'))
     assert words['receipt_date_unknown'] in card(u,'localized') and words['receipt_date_unknown'] in u['summary'], bad
     assert words['stale'] not in card(u,'localized') and '123円' in card(u,'localized'), bad
     assert words['matched'] not in card(u,'localized') and words['observed'] not in card(u,'localized'), bad
     en={k:v for k,v in words.items() if k not in p.FRESHNESS_WORD_FALLBACK}
     u=p.act(state,None,en,today=date('2027-01-10'))
     assert p.FRESHNESS_WORD_FALLBACK['receipt_date_unknown'] in card(u,'localized'), bad


    # Invalid attempt dates are immediately due; they neither abort the scheduled
    # pass nor postpone a real observation indefinitely. A known change stays held.
    valid = {url: receipt(one, '2027-01-09') for url, one in all_sources.items()}
    local_url = local['url']
    for bad in ("", "not-a-date", "2027-02-31", "2026-12-3", "2027-02-01"):
        malformed = {**valid, local_url: {**valid[local_url], "on": bad}}
        calls = []
        def match(url):
            calls.append(url)
            return p.plain(all_sources[url]["quotes"][0])
        got = p.observe(data, malformed, match, "2027-01-10")
        assert calls == [local_url]
        assert got[local_url] == receipt(local, "2027-01-10")
        assert all(got[url] == valid[url] for url in valid if url != local_url)
        got = p.observe(data, malformed, fetch_fail, "2027-01-10")
        assert got[local_url]["state"] == "unread" and "matched_on" not in got[local_url]
        malformed[local_url] = {"state": "changed", "on": bad, "found": [], "missing": local["quotes"]}
        got = p.observe(data, malformed, fetch_fail, "2027-01-10")
        assert got[local_url]["state"] == "changed"
        # A prior valid complete match survives a malformed attempt date, while
        # a malformed last-match date is never promoted to a successful receipt.
        malformed[local_url] = {"state": "unread", "on": bad, "matched_on": "2027-01-08",
                                "found": local["quotes"], "missing": []}
        got = p.observe(data, malformed, fetch_fail, "2027-01-10")
        assert got[local_url]["matched_on"] == "2027-01-08"
        malformed[local_url] = {**malformed[local_url], "on": "2027-01-10", "matched_on": bad}
        got = p.observe(data, malformed, fetch_fail, "2027-01-10")
        assert "matched_on" not in got[local_url]


def test_the_answers_are_kept_only_as_a_file_and_open_again(guide):
    """💾 📂 What was answered comes back as it was; what the tables no longer take is asked again; another file changes nothing."""
    tool, ready = guide
    state = tool.step(ready, tool.start(), {"kind": "consult", "text": "父が亡くなった。病院代が30万円", "events": []})
    state = tool.step(ready, state, {"kind": "answer", "fact": "taxed", "value": "yes"})
    wide = next(option[1] for option in ready.facts["salary"]["options"] if isinstance(option[1], list))
    state = tool.step(ready, state, {"kind": "answer", "fact": "salary", "value": wide})
    state = tool.step(ready, state, {"kind": "skip", "fact": "nontax"})
    text = tool.kept(state)
    assert tool.opened(ready, text) == state and "30万円" not in text and "父" not in text                    # the answers, never the sentence
    old = tool.kept({**state, "facts": {**state["facts"], "taxed": "maybe", "gone_question": "yes"}, "skipped": ["nontax", "gone_question"]})
    again = tool.opened(ready, old)
    assert "taxed" not in again["facts"] and "gone_question" not in again["facts"] and again["skipped"] == ["nontax"]
    for other in ("", "a: 1", "procedure-guide: 1", "procedure-guide:\n  facts[1]: x", "{"):
        with pytest.raises(ValueError):
            tool.opened(ready, other)


def test_the_guide_s_room_answers_as_the_repository_does(guide, tmp_path):
    tool, _ = guide
    for name, source in tool.python_sources(ROOT).items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(source, encoding="utf-8")
    assert "quotes" not in (tmp_path / "procedures.json").read_text(encoding="utf-8")
    published = json.loads((tmp_path / "procedures.json").read_text(encoding="utf-8"))
    held = {row["id"] for row in published["programs"] if row.get("estimate_review") and not row["amounts"]}
    assert {"kogaku-ryoyohi", "jido-fuyo", "konenrei-keizoku"} <= held
    public = tool.Guide(published)
    for ident in held:
        raw = tool.Guide(tool.tables(ROOT)).programs[ident]
        state = {**tool.start(), "facts": next(one["facts"] for one in raw["tests"] if one["truth"] == "true")}
        out = tool.results(public, state)
        row = next(one for one in out["confirm"] if one["id"] == ident)
        assert not row["amounts"] and public.programs[ident]["form"] and public.programs[ident]["estimate_review"]
        card = tool.view(public, state, tool.guide_words())["cards"]
        block = card.split(f'data-program="{ident}"', 1)[1].split("</article>", 1)[0]
        assert 'data-truth="unknown"' in block and 'class="guide-amount"' not in block
        assert raw["plain"] in block and not re.search(r"[0-9０-９][0-9０-９,万千百.]*円", raw["plain"])
        assert "月最大約4万8千円" not in block
        summary = tool.summary(public, state, tool.guide_words())
        assert raw["estimate_review"] in summary and raw["form"]["url"] in summary
    from scripts.cli_support import rich_markdown as rich
    words = tool.guide_words()
    asked = json.dumps({"args": [tool.start(), {"kind": "consult", "text": "会社をクビになった", "events": []}, words]})
    code = f"import makimono_pyodide as room; print(room.invoke_json('procedure_guide', 'act', {asked!r}))"
    got = json.loads(subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert got["events"] == ["ev_left_job"] and "雇用保険の基本手当" in got["shown"]["cards"] and got["state"]["facts"]["leave_reason"] == "company"
    code = f"""import json, makimono_pyodide as room
text = json.loads(room.invoke_json('procedure_guide', 'kept', {json.dumps({"args": [got["state"]]})!r}))
for one in (text, 'a: 1'):
    print(room.invoke_json('procedure_guide', 'act', json.dumps({{'args': [{tool.start()!r}, {{'kind': 'open', 'text': one}}, {words!r}]}})))"""
    back, other = map(json.loads, subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, check=True).stdout.splitlines())
    assert back["state"] == got["state"] and back["said"] == words["answers_opened"]
    assert other["state"] == tool.start() and other["said"] == words["answers_not_opened"]

def test_procedure_guide_search_preview_is_not_an_answer(guide):
    tool, _ = guide
    words = tool.guide_words()
    ready = tool.Guide(tool.published(tool.tables(ROOT), {}))
    state = tool.start()
    for ident, program in ready.programs.items():
        preview = tool.view(ready, state, words, preview=ident)["selected"]
        assert f'data-program="{ident}"' in preview and 'data-truth="unknown"' in preview
        assert html.escape(program["form"]["url"], quote=True) in preview
        assert 'class="guide-amount"' not in preview and 'data-guide=' not in preview
        assert ('data-guide-detail' in preview) == (ident == "iryohi-kojo")
    for wrong in ("", "unknown", "https://example.test", "iryohi-kojo&x=1"):
        assert tool.view(ready, state, words, preview=wrong) == {"selected": ""}
    assert state == tool.start()


def test_native_site_toon_is_exact_actual_staged_input():
    from scripts.cli_support import rich_markdown as rich, toon

    source = (ROOT / "docs/site.md").read_bytes().decode("utf-8")
    asset = (SITE / "docs/site.toon").read_bytes()
    assert rich._SITE_ARCHIVE_ACTIVE.get() is None
    assert rich.site_source(ROOT) == source
    scope = rich.site_archive_paths(ROOT)
    restored = rich.import_site_archive(asset.decode("utf-8"), scope)
    assert set(restored) == {"docs/site.md", *(path for path, _ in scope)}
    with rich.site_archive_build_input(ROOT) as fresh:
        assert fresh and rich.site_toon_bytes(ROOT) == asset
        assert all(text.encode("utf-8") == (ROOT / path).read_bytes() == rich.manuscript_source(path, ROOT).encode("utf-8")
                   for path, text in restored.items())
    assert rich._SITE_ARCHIVE_ACTIVE.get() is None
    assert "docs/site.toon" not in PAGES.PUBLIC_SOURCE_FILES
    archive = toon.parse_toon(asset)
    assert archive["schema"] == rich.SITE_ARCHIVE_SCHEMA
    native_front = next(part for part in archive["companions"] if part["path"] == _front().FRONT_DATA)
    assert native_front["format"] == "toon" and native_front["value"]["schema"] == _front().FRONT_SCHEMA
    assert native_front["value"]["profile"] == _front().manuscript(ROOT)["profile"]
    assert native_front["value"]["projects"] == _front().manuscript(ROOT)["projects"]
    document = archive["main"]
    assert len(document["pages"]) == len(rich.site_split(source))
    assert any(part["kind"] == "toon" and part["value"].get("app") == "unit-studio"
               for page in document["pages"] for part in page["parts"])
    ui = next(part for part in archive["companions"] if part["path"] == "docs/ui-mock-screens.md")
    assert any(part["kind"] == "toon" and part["opening"].startswith("~~~")
               for page in ui["document"]["pages"] for part in page["parts"])
    assert not (SITE / "docs/site.md").exists()
    assert "/docs/site.toon" not in (SITE / "sitemap.xml").read_text(encoding="utf-8")
    registry = next(part for part in archive["companions"] if part["path"] == rich.PRESET_MANIFEST)
    registry["value"]["presets"].append({"path": "docs/unreviewed.md", "label": "unreviewed"})
    with pytest.raises(ValueError, match="scope"):
        rich.import_site_archive(toon.dump_toon(archive), scope)


def test_native_site_toon_stale_format_never_overrides_edit():
    from scripts.cli_support import rich_markdown as rich, toon

    tick = chr(96) * 3
    literal = tick + tick[0] + "markdown\n" + tick + "toon\nwords:\n  label: literal\n" + tick + "\n" + tick + tick[0] + "\n"
    native = tick + 'toon\napp: unit-studio\nwords:\n  expression: "before"\n' + tick + "\n"
    text = "# One\n\n" + literal + "\n" + native + "\n--- \t\n\n# Two\n\nEnd\n\n"
    packed = rich.site_toon_document(text)
    assert any(part["kind"] == "literal-fence" and part["text"] == literal for part in packed["pages"][0]["parts"])
    part = next(part for part in packed["pages"][0]["parts"] if part["kind"] == "toon")
    assert 'original_format' in part
    assert rich.import_site_toon(toon.dump_toon(packed)) == text
    part["value"]["words"]["expression"] = "after"
    changed = rich.import_site_toon(toon.dump_toon(packed))
    assert rich.app_data(rich.site_split(changed)[0], "unit-studio")["words"] == {"expression": "after"}
    assert literal in changed and rich.site_split(changed)[1] == rich.site_split(text)[1]
    assert "before" not in changed
    assert rich.opened_text("unknown.toon", "plain: value") == __import__("markdown").code_block("plain: value", "toon")
    assert rich.opened_text("site.toon", toon.dump_toon(packed)) == changed
    saved = rich.saved("toon", text, None)
    assert rich.opened_text(saved["name"], base64.b64decode(saved["base64"]).decode("utf-8")) == text
    part["original_format"] = 'words: "unterminated'
    with pytest.raises(ValueError):
        rich.import_site_toon(toon.dump_toon(packed))
    with pytest.raises(ValueError):
        rich.import_site_toon("schema: " + rich.SITE_TOON_SCHEMA + "\nschema: duplicate\n")


def test_site_archive_scope_and_companion_native_edit_are_strict():
    from scripts.cli_support import rich_markdown as rich, toon
    import copy

    main = "# Main\nText\n"
    tilde = '~~~toon\nvalue: "before"\n~~~\n'
    literal = chr(96)*4 + 'markdown\n~~~toon\nvalue: literal\n~~~\n' + chr(96)*4 + '\n'
    companion = "# Companion\n\n" + literal + "\n" + tilde
    scope = (("docs/intro.ja.md", "markdown"), ("scripts/london-dragon.toon", "toon"))
    native = {"path": "scripts/london-dragon.toon", "format": "toon", "value": {"label": "before"},
              "original_format": 'label: "before"\n'}
    archive = {"schema": rich.SITE_ARCHIVE_SCHEMA, "main": rich.site_toon_document(main),
               "companions": [{"path": scope[0][0], "format": "markdown", "document": rich.site_toon_document(companion)}, native]}
    original = rich.import_site_archive(toon.dump_toon(archive), scope)
    assert original == {"docs/site.md": main, scope[0][0]: companion, scope[1][0]: 'label: "before"\n'}
    part = next(part for part in archive["companions"][0]["document"]["pages"][0]["parts"] if part["kind"] == "toon")
    assert part["original_format"] and part["opening"] == "~~~toon\n"
    part["value"]["value"] = "after"
    native["value"]["label"] = "after"
    changed = rich.import_site_archive(toon.dump_toon(archive), scope)
    assert changed["docs/site.md"] == main and literal in changed[scope[0][0]]
    assert 'value: after' in changed[scope[0][0]] and changed[scope[1][0]] == "label: after\n"
    assert rich.opened_site_archive("site.toon", toon.dump_toon(archive), scope) == {"text": main, "companions": 2}
    assert rich.opened_site_archive("site.toon", "\ufeff" + toon.dump_toon(archive).replace("\n","\r\n"), scope) == {"text": main, "companions": 2}
    with pytest.raises(ValueError):
        rich.opened_text("site.toon", toon.dump_toon(archive))
    for edit in (lambda d: d["companions"].pop(), lambda d: d["companions"].append(copy.deepcopy(d["companions"][0])),
                 lambda d: d["companions"][0].update({"path": "../private.md"}),
                 lambda d: d["companions"][0].update({"format": "toon"}),
                 lambda d: d.update({"schema": "unknown/1"})):
        bad = copy.deepcopy(archive)
        edit(bad)
        with pytest.raises(ValueError):
            rich.import_site_archive(toon.dump_toon(bad), scope)


def test_site_toon_fence_boundaries_and_raw_dispatch_match_actual_scanner():
    from scripts.cli_support import rich_markdown as rich, toon
    import copy

    tick = chr(96) * 3
    inner = tick + 'toon\napp: unit-studio\nwords:\n  expression: hidden\n' + tick + '\n'
    literal = "# A\n\n~~~markdown\n" + inner + "~~~\n"
    assert rich.app_named(literal) == []
    packed = rich.site_toon_document(literal)
    assert rich.import_site_toon(toon.dump_toon(packed)) == literal
    assert all(part["kind"] != "toon" for page in packed["pages"] for part in page["parts"])
    active = "# A\n\n" + tick + 'toon\napp: unit-studio\nwords:\n  expression: active\n' + tick + "\n"
    native = rich.site_toon_document(active)
    assert rich.app_named(rich.import_site_toon(toon.dump_toon(native))) == ["unit-studio"]
    bad = copy.deepcopy(native)
    part = next(part for part in bad["pages"][0]["parts"] if part["kind"] == "toon")
    part["original_format"] = "# ignored metadata\napp: unit-studio\nwords:\n  expression: active\n"
    with pytest.raises(ValueError, match="dispatch"):
        rich.import_site_toon(toon.dump_toon(bad))
    bad = copy.deepcopy(native)
    bad["pages"][0]["parts"][0]["text"] = "# A\nBefore"
    with pytest.raises(ValueError, match="boundary|boundaries"):
        rich.import_site_toon(toon.dump_toon(bad))
    bad = copy.deepcopy(native)
    bad["pages"][0]["parts"][1] = {"kind": "literal-fence", "text": active.split("\n\n", 1)[1].rstrip("\n")}
    with pytest.raises(ValueError, match="native object"):
        rich.import_site_toon(toon.dump_toon(bad))
    assert rich.import_site_toon("\ufeff" + toon.dump_toon(native).replace("\n","\r\n")) == active
    assert rich.opened_text("site.toon", toon.dump_toon(native).replace("\n","\r\n")) == active


def test_site_archive_snapshot_is_scoped_and_recompiles_after_edit(tmp_path, monkeypatch):
    from scripts.cli_support import rich_markdown as rich

    docs = tmp_path / "docs"
    docs.mkdir()
    main = docs / "site.md"
    other = docs / "intro.ja.md"
    main.write_text("# A\n", encoding="utf-8")
    other.write_text("# Other\n", encoding="utf-8")
    scope = (("docs/intro.ja.md", "markdown"),)
    monkeypatch.setattr(rich, "site_archive_paths", lambda root=rich.ROOT: scope)
    assert rich._SITE_ARCHIVE_ACTIVE.get() is None
    with rich.site_archive_build_input(tmp_path) as fresh:
        assert fresh and rich.site_source(tmp_path) == "# A\n"
        first = rich.site_toon_bytes(tmp_path)
        with rich.site_archive_build_input(tmp_path) as nested:
            assert not nested and rich.site_toon_bytes(tmp_path) == first
        main.write_text("# B edited\n", encoding="utf-8")
        with pytest.raises(ValueError, match="changed"):
            rich.site_source(tmp_path)
    assert rich._SITE_ARCHIVE_ACTIVE.get() is None and rich.site_source(tmp_path) == "# B edited\n"
    with rich.site_archive_build_input(tmp_path) as fresh:
        assert fresh and rich.site_source(tmp_path) == "# B edited\n"
        second = rich.site_toon_bytes(tmp_path)
        assert second != first and rich.import_site_archive(second.decode(), scope)["docs/site.md"] == "# B edited\n"
    assert rich._SITE_ARCHIVE_ACTIVE.get() is None
    with pytest.raises(RuntimeError):
        with rich.site_archive_build_input(tmp_path):
            raise RuntimeError("test teardown")
    assert rich._SITE_ARCHIVE_ACTIVE.get() is None


def test_native_site_toon_nested_literal_headings_never_activate_world_floor():
    from copy import deepcopy
    from scripts import world, front_page
    from scripts.cli_support import rich_markdown as rich, toon

    source = (ROOT / "docs/world-demo.md").read_text(encoding="utf-8")
    original = world.world_manuscript(source)
    floor = deepcopy(original["floors"][0])
    floor["id"] = "hidden-floor"
    floor["spots"] = [dict(floor["spots"][0], id="hidden-spot")]
    for key in ("props", "actors", "portals", "links"):
        floor.pop(key, None)
    block = "## Hidden\n```toon\n" + toon.dump_toon({"floor": floor}) + "```\n"
    literal = source + "\n~~~markdown\n" + block + "~~~\n"
    restored = rich.import_site_toon(toon.dump_toon(rich.site_toon_document(literal)))
    assert restored == literal and world.world_validate(world.world_manuscript(restored)) == world.world_validate(original)
    active = source + "\n" + block
    assert len(world.world_validate(world.world_manuscript(active))["floors"]) == len(original["floors"]) + 1
    front = "# Front\n\n~~~markdown\n~~~not-a-closer\n## Hidden\n```toon\nprofile: hidden\n```\n~~~\n## Real\nText\n"
    with pytest.raises(ValueError, match="ambiguous code fence"):
        front_page._sections(front)
    with pytest.raises(ValueError, match="ambiguous code fence"):
        rich.site_toon_document(front)
    valid = front.replace("~~~not-a-closer\n", "literal text\n")
    assert len(front_page._sections(valid)) == 2 and front_page._sections(valid)[1] == "## Real\nText\n"


def test_toon_guide_ignores_other_projected_pages_but_rejects_duplicate_owner_sections():
    from scripts.cli_support import rich_markdown as rich
    source = rich.site_source(ROOT)
    original = CHAT.toon_guide_text(source)
    extra = "\n---\n\n# Another display\n\n### TOON の書き方（早見）\nFake projection\n\n### 📖 項目の一覧（部品ごと・全部）\nFake fields\n"
    assert CHAT.toon_guide_text(source + extra) == original
    marker = "### TOON の書き方（早見）\n"
    assert marker in source
    duplicate = source.replace(marker, marker + "Fake duplicate\n\n" + marker, 1)
    with pytest.raises(ValueError, match="duplicate TOON guide section"):
        CHAT.toon_guide_text(duplicate)


def test_explicit_site_archive_worker_deadline_does_not_change_ordinary_editor_calls():
    from scripts.cli_support import rich_markdown as rich
    start = rich.SCRIPT.index("const python = async (progress, name, ...args)")
    end = rich.SCRIPT.index("\n};", start) + 3
    runner = """
let calls = [], booting;
const room = {ready: true, call: async (method, args, kwargs, options) => {
  calls.push({method, name: args[1], options: options ?? null});
  if (JSON.parse(args[2]).args[0] === 'invalid') throw new Error('invalid archive');
  return JSON.stringify('ok');
}};
""" + rich.SCRIPT[start:end] + """
(async () => {
  const normal = await python(() => {}, 'preview', 'ordinary');
  const archive = await python(() => {}, 'opened_site_archive', 'site.toon');
  let rejected = false;
  try { await python(() => {}, 'opened_site_archive', 'invalid'); }
  catch (err) { rejected = err.message === 'invalid archive'; }
  console.log(JSON.stringify({normal, archive, rejected, calls}));
})();
"""
    observed = json.loads(subprocess.check_output(["node", "-e", runner], text=True))
    assert observed == {"normal": "ok", "archive": "ok", "rejected": True, "calls": [
        {"method": "invoke_json", "name": "preview", "options": None},
        {"method": "invoke_json", "name": "opened_site_archive", "options": {"timeoutMs": 180000}},
        {"method": "invoke_json", "name": "opened_site_archive", "options": {"timeoutMs": 180000}},
    ]}


def test_rich_markdown_append_document_page_is_a_lossless_native_separator():
    import markdown as md
    from scripts.cli_support import rich_markdown as rich

    sources = (
        "# First\n\nText\n",
        "# First\n\nText",
        "# First\n\n---\n",
        "# First\n\n---\n\n---\n\n## Second\n",
        "# First\n\n```text\n---\n```\n",
        "---\ntitle: Demo\n---\n\n# First\r\n",
    )
    for source in sources:
        suffix = rich.append_document_page(source)
        assert suffix.endswith("# 新しい頁\n")
        result = source + suffix
        assert result.startswith(source)
        before, after = md.split_slides(source), md.split_slides(result)
        assert after[:-1] == before
        assert after[-1]["content"] == "# 新しい頁"
    assert "---" not in rich.append_document_page("# First\n\n---\n")
    for source in ("", "   ", "# First\n\n```text\n---\n", "# First\n\n~~~~text\n"):
        with pytest.raises(ValueError):
            rich.append_document_page(source)


def test_rich_markdown_plain_open_identity_uses_canonical_format_contract():
    from scripts.cli_support import rich_markdown as rich
    suffixes = sorted(suffix for suffix, kind in rich.TEXT_FORMATS.items() if kind == "markdown")
    assert suffixes == [".markdown", ".md", ".txt"]
    for suffix in suffixes:
        for source in ("", "# Page\r\n本文\r\n", "\ufeff# BOM", "  # Literal\n"):
            assert rich.opened_text("note" + suffix.upper(), source) == source
    with pytest.raises(ValueError, match="未対応"):
        rich.opened_text(".md", "# Hidden name")
    with pytest.raises(ValueError, match="16 MiB"):
        rich.opened_text("big.md", "x" * (16 * 2**20 + 1))


def test_discovery_pdf_source_line_ranges_are_exact_at_each_immutable_revision():
    from scripts import discovery

    original = DISCOVERY_TEST_REPORT.decode()
    old = "b" * 40
    new = "c" * 40
    first = next(line for line in original.splitlines() if line.startswith("  npo-permit,"))
    inserted = first.replace("npo-permit", "npo-other").replace("1" * 64, "a" * 64)
    revised = original.replace("forms[2]{", "forms[3]{", 1).replace(first, inserted + "\n" + first, 1)
    before = discovery.pdf_receipt(original.encode(), old, CHAT.toon.parse_toon)
    after = discovery.pdf_receipt(revised.encode(), new, CHAT.toon.parse_toon)

    def line_refs(receipt, report):
        lines = report.splitlines()
        evidence = discovery.A0 + receipt["source_commit"] + "/" + discovery.PDF_REPORT
        assert receipt["source_lines"] == report.count("\n") + int(not report.endswith("\n"))
        refs = {}
        for row in receipt["rows"]:
            assert discovery._pdf_source_href_valid(row["href"], evidence, receipt["source_lines"])
            match = re.fullmatch(r"L([1-9]\d*)(?:-L([1-9]\d*))?", row["href"].split("#")[-1])
            first = int(match[1]); last = int(match[2] or match[1])
            if row["kind"] == "form":
                assert first == last
                assert lines[first-1].lstrip().startswith(row["reference_id"] + ",")
                refs[row["reference_id"]] = (first, last)
            else:
                assert last > first
                assert lines[first-1] == "```toon" and lines[last-1] == "```"
        return refs

    old_refs = line_refs(before, original)
    new_refs = line_refs(after, revised)
    for ident, bounds in old_refs.items():
        assert new_refs[ident] == (bounds[0]+1, bounds[1]+1)
    assert new_refs["npo-other"][0] + 1 == new_refs["npo-permit"][0]
    assert new_refs["npo-permit"][0] + 1 == new_refs["npo-budget"][0]
    # The old immutable report continues to resolve all old references.
    assert line_refs(before, original) == old_refs
    evidence = discovery.A0 + new + "/" + discovery.PDF_REPORT
    for suffix in ("", "#L0", "#L01", "#L2-L2", "#L3-L2", "#L9999999", "?x=1#L1", "#L1-L0", "#L1/"):
        assert not discovery._pdf_source_href_valid(evidence+suffix, evidence, after["source_lines"])
    assert not discovery._pdf_source_href_valid(after["rows"][0]["href"], discovery.A0+old+"/"+discovery.PDF_REPORT, before["source_lines"])
    assert not discovery._pdf_source_href_valid(evidence + f'#L{after["source_lines"]+1}', evidence, after["source_lines"])


def test_discovery_non_tabular_pdf_reference_cites_its_complete_fence():
    from scripts import discovery
    report = """# Source
## Batch
```toon
schema: tokyo-pdf-source-intake-v1
source_index: https://example.test/current
forms[1]:
  - id: example
    name: Example
    url: https://example.test/blank.pdf
    source_sha256: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
```
"""
    receipt = discovery.pdf_receipt(report.encode(), "b"*40, CHAT.toon.parse_toon)
    group, form = receipt["rows"]
    assert group["href"] == form["href"]
    assert group["href"].endswith("#L3-L11")
    assert report.splitlines()[2] == "```toon"
    assert report.splitlines()[10] == "```"


def test_model_studio_explicit_rig_uses_canonical_provider_and_lazy_bundle():
    import copy
    import hashlib
    import math
    import pysaiyanweboo as ui
    from scripts import board_studio, model_studio
    rich = PAGES._rich()
    rig = rich.app_data(SITE_READ(model_studio.SOURCE), "model-studio")["rig"]
    assert set(rig) == {"dog", "eagle"}
    codec = rich._toon()
    dog = board_studio.rig_figure(codec.dump_toon(rig["dog"]))
    assert dog["positions"] == [(1,0,-1),(-1,0,-1),(0,0,0),(2,0,-1),(0,-2,0)]
    changed = copy.deepcopy(rig["dog"])
    changed["joints"][0]["angles_rad"] = [0,0,math.pi/2]
    got = board_studio.rig_figure(codec.dump_toon(changed))
    assert got["positions"][3] == pytest.approx((1,1,-1))
    assert got["positions"][:3] == dog["positions"][:3] and got["positions"][4] == dog["positions"][4]
    for bad in ({"schema":"bad"}, {**changed,"joints":[{**changed["joints"][0],"parent":0}, *changed["joints"][1:]]}):
        with pytest.raises(ValueError):
            board_studio.rig_figure(codec.dump_toon(bad))
    parts = model_studio.model_panel(ui)
    page = parts["tools/#model-studio"]
    assert page.count('id="ui-tabs-model-board-games-2"') == 1
    assert page.count('id="model-rig-source"') == 1
    board = json.loads(parts[board_studio.ROOM])
    own = json.loads(parts[board_studio.RIG_ROOM])
    assert "pythdragoras_joint_kinematics_3d.py" not in board
    assert set(own) == {"pythdragoras_joint_kinematics_3d.py"}
    assert own["pythdragoras_joint_kinematics_3d.py"] == board_studio.rig_provider_source()
    assert hashlib.sha256(own["pythdragoras_joint_kinematics_3d.py"].encode()).hexdigest() == "48b75b736ae418179ef944c6e2b7103cc956910e6d6e52567cd9551d37b6a406"
