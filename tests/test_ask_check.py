"""🧪 端末メモリ観測・汎用PSWB計画の参考検査。実際の /ask 経路・推論は対象外。

2026-12-21 の iPhone Safari 監査の罠を固定する: navigator.deviceMemory /
performance.memory が無い環境で plan() が level "none" になり、lite が無いと
読み込めず、lean で通常重みを保持すると n_ctx が 1024 に半減して通常の
/ask プロンプト（約1349トークン）が収まらない。修正（PSWB #603 /
github.io #677 以降）が外れたらここが失敗する。
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROMPT_TOKENS = 1349
RESERVE_TOKENS = 256


def test_ask_check_is_in_existing_judgment_view_with_all_items():
    from scripts.search_tool import ASK_CHECK_JS, search_panel
    import pysaiyanweboo as ui
    page = search_panel(ui)
    assert 'id="ask-check"' in page
    assert not (ROOT / 'ask-check.html').exists()
    assert "'ask-check.html'" not in (ROOT / 'scripts/project_pages.py').read_text(encoding='utf-8')
    assert "実際の /ask の経路ではありません" in page
    assert "実iPhoneでの動作は未検証" in page
    page = ASK_CHECK_JS
    assert "汎用計画の n_ctx が通常プロンプト参考長＋余白を収める" in page
    assert "参考検査" in page
    for item in ('navigator.deviceMemory', 'performance.memory', 'deviceMemoryGb()',
                 'plan()', 'n_ctx', 'fail closed'):
        assert item in page, item
    # 判定結果に端末を特定できる情報を含めない
    for identifying in ('userAgent', 'hardwareConcurrency', 'platform', 'language'):
        assert identifying not in page, identifying
    # モデルは読み込まない（計画の判定だけ）
    assert 'loadModelFromUrl' not in page


def test_memory_api_absence_constraints_are_reproduced_without_a_device(tmp_path):
    from pswlib import sources as psw_sources
    node = shutil.which('node')
    if node is None:
        pytest.skip('Node is required for the /ask constraint reproduction')
    ui = pytest.importorskip('pysaiyanweboo')
    for name in ('local-model.js', 'async-task.js'):   # local-model.js imports async-task.js beside it
        (tmp_path / name).write_text(psw_sources.js_source(name), encoding='utf-8')
    script = tmp_path / 'check.mjs'
    script.write_text(f'''
import assert from "node:assert/strict";
import {{createLocalModel, deviceMemoryGb}} from "./local-model.js";
const PROMPT = {PROMPT_TOKENS}, RESERVE = {RESERVE_TOKENS};
// iOS Safari 相当: 両APIとも無い
const gb = deviceMemoryGb({{navigator: {{}}, performance: {{}}}});
assert.equal(gb, undefined);
const runtime = {{wllama: "", model: "model", lite: "lite"}};
const plan = createLocalModel(runtime, {{memory: () => gb}}).plan();
assert.equal(plan.level, "none");
assert.equal(plan.model, "lite");
assert.ok(plan.n_ctx >= PROMPT + RESERVE, `lite n_ctx ${{plan.n_ctx}} must hold the normal prompt reference length`);
// lite が無いと未観測では読み込まない（例外ではなく計画として返る）
const noLite = createLocalModel({{wllama: "", model: "model"}}, {{memory: () => gb}}).plan();
assert.equal(noLite.model, null);
// lean で通常重みを保持すると n_ctx は半減し、通常プロンプトが収まらない（/ask 側の案内条件）
const lean = createLocalModel({{wllama: "", model: "model"}}, {{memory: () => 2}}).plan();
assert.equal(lean.level, "lean");
assert.equal(lean.n_ctx, 1024);
assert.ok(lean.n_ctx < PROMPT);
// 観測できる環境では通常どおり full
const full = createLocalModel(runtime, {{memory: () => 8}}).plan();
assert.deepEqual([full.level, full.n_ctx, full.model], ["full", 2048, "model"]);
console.log(JSON.stringify({{gb: String(gb), plan, noLite, lean, full}}));
''', encoding='utf-8')
    result = subprocess.run([node, str(script)], check=True, timeout=15,
                            capture_output=True, text=True)
    assert '"level":"none"' in result.stdout
