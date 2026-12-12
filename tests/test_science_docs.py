"""Regression tests for Rich Markdown science notes in docs/."""

import importlib.util, json, sys
from pathlib import Path

import ascii_artist as aa, cli_args, markdown as md, pysaiyanweboo as ui, pytest
from pswlib import render_market as market

ROOT = Path(__file__).resolve().parents[1]
PARAMS_DOCS = ("fluidized-filter.md", "stacked-spring.md", "bottleneck-queue.md", "semicircular-rail.md")


def _load_dragowing():
    spec = importlib.util.spec_from_file_location(
        "dw", ROOT / "vendor/dragowing/dragowing.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_science_rich_markdown_docs_render_with_params_and_figures() -> None:
    dw = _load_dragowing()
    renderers = market.fence_renderers(ascii_artist=aa, dragowing=dw)
    for name, expect_params in (
        ("heat-pump.md", False),
        *((name, True) for name in PARAMS_DOCS),
    ):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        html = md.markdown_to_html(text, raw_html=True, fence_renderers=renderers)
        assert "dragowing-figure" in html, name
        assert "<math" in html, name
        if expect_params:
            assert 'class="ui-params"' in html, name
            assert ui.parameter_controls_css() in market.fragment_css(
                html, ascii_artist=aa
            ), name


def test_rich_markdown_presets_replay_provider_output_in_isolated_room(monkeypatch, tmp_path):
    """Exercise the shipped room, without installed PSWB or access to the repository."""
    rich = cli_args.load_vendored("portfolio_science_rich", ROOT / "tools/rich_markdown.py")
    monkeypatch.setattr(rich, "summoned", lambda: {})
    sources = {path: (ROOT / path).read_text(encoding="utf-8") for path, _ in rich.PRESETS}
    assert len(sources) == 12
    params = {path: block["text"] for path, source in sources.items()
              for block in md.markdown_to_blocks(source) if block.get("lang") == "pswb-blocks"}
    assert set(params) == {f"docs/{name}" for name in PARAMS_DOCS}

    # TOON uses RenderMarket's same blocks owner; the fixture adds no shipped document.
    fixture = json.loads(params["docs/fluidized-filter.md"])
    fixture[0].update(id="toon-params", title="TOON parameters <script>parent.trapped=1</script>")
    toon_body = rich._toon_codec().dumps({"blocks": fixture})
    toon_path = tmp_path / "params.toon.md"
    toon_path.write_text(md.code_block(toon_body, "toon"), encoding="utf-8")
    sources[str(toon_path)] = toon_path.read_text(encoding="utf-8")
    monkeypatch.setattr(rich, "PRESETS", (*rich.PRESETS, (str(toon_path), "TOON params")))
    made = rich.panel(ui)
    assert ui.parameter_controls_css() in made["tools/#rich-markdown"]
    room = json.loads(made[rich.ROOM])
    assert {name for name in room if name.startswith("pswlib/")} == {
        "pswlib/html.py", "pswlib/mathml.py", "pswlib/render_market.py"}
    assert "pysaiyanweboo.py" not in room
    bundle = tmp_path / "room"
    for name, source in room.items():
        target = bundle / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source, encoding="utf-8")

    cases = dict(sources)
    for path in (*params, str(toon_path)):
        cases[f"append:{path}"] = sources[path] + "\n\n## 本文の追記\n\nブロックの外を編集しても表示を保つ。\n"
    fallback = {}
    for language, body, title in (("pswb-blocks", params["docs/fluidized-filter.md"], "ろ材パラメータ"),
                                  ("toon", toon_body, "TOON parameters")):
        changed = md.code_block(body.replace(title, "新しいパラメータ"), language)
        assert 'class="ui-params"' in rich.render_fragment(changed, build_time={})
        fallback.update({
            f"changed:{language}": changed,
            f"invalid:{language}": md.code_block("[<script>parent.trapped=1</script>", language),
            f"unfinished:{language}": f"```{language}\n{body}",
        })
    cases.update(fallback)
    command = cli_args.Command((sys.executable, "-I", "-S", "-c", '''
import json
import sys
assert sys.flags.isolated and sys.flags.no_site
sys.path.insert(0, sys.argv[1])
import rich_markdown
shown = {name: rich_markdown.preview(source) for name, source in json.load(sys.stdin).items()}
assert "pysaiyanweboo" not in sys.modules
assert {name for name in sys.modules if name.startswith("pswlib.")} == {
    "pswlib.html", "pswlib.mathml", "pswlib.render_market"}
print(json.dumps(shown, ensure_ascii=False))
''', str(bundle)))
    result = cli_args.run_command(command, cwd=tmp_path, stdin=json.dumps(cases),
                                  timeout=60, max_output_bytes=4 * 1024 * 1024)
    assert result.returncode == 0, result.stderr
    shown = json.loads(result.stdout)
    for path, source in cases.items():
        if path in fallback:
            assert shown[path].rstrip("\n") == md.markdown_to_html(source).rstrip("\n"), path
        else:
            assert shown[path] == rich.render_fragment(source, build_time={}, with_toc=True), path
    for path in (*params, str(toon_path)):
        assert shown[path].count('class="ui-params"') == 1, path
        assert shown[f"append:{path}"].count('class="ui-params"') == 1, path
    assert "&lt;script&gt;parent.trapped=1&lt;/script&gt;" in shown[str(toon_path)]


def test_rich_markdown_params_preserve_document_controls(monkeypatch):
    """BlueProbe observes the actual provider output, also compared with the room above."""
    checkout = ROOT / ".test-deps/blueprobe"
    if not (checkout / "blueprobe.py").is_file():
        pytest.skip("BlueProbe standalone checkout is required (CI provisions its fixed SHA)")
    monkeypatch.syspath_prepend(str(checkout))
    import blueprobe

    rich = cli_args.load_vendored("portfolio_science_rich", ROOT / "tools/rich_markdown.py")
    for name in PARAMS_DOCS:
        source = (ROOT / "docs" / name).read_text(encoding="utf-8")
        block, = [block for block in md.markdown_to_blocks(source) if block.get("lang") == "pswb-blocks"]
        params, = json.loads(block["text"])
        tree = blueprobe.HtmlTree(rich.render_fragment(source, build_time={}, with_toc=True))
        assert len(tree.css(".ui-params")) == 1, name
        assert tree.css_first(".ui-params").attributes["id"] == params["id"]
        assert tree.css_first(".ui-params .ui-title").text() == params["title"]
        assert len(tree.css(".ui-params-range")) == len(params["controls"])
        for control in params["controls"]:
            ident = control["id"]
            assert tree.css_first(f'label[for="{ident}"]').text() == f'{control["label"]} {control["unit"]}'
            assert tree.css_first(f'output[for="{ident}"]').text() == str(control["value"])
            observed = tree.css_first(f'input[id="{ident}"]').attributes
            assert {key: observed[key] for key in ("min", "max", "step", "value")} == {
                key: str(control[key]) for key in ("min", "max", "step", "value")}
        assert [node.text() for node in tree.css(".ui-params-metric dt")] == [row["label"] for row in params["metrics"]]
        assert [node.text() for node in tree.css(".ui-params-metric dd")] == [row["value"] for row in params["metrics"]]
        assert tree.css_first(".ui-params-note").text() == params["note"]
