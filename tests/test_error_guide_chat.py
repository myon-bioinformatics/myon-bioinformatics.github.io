"""🧭 Error guide: CCCC's checked snapshot, no new page, partial words and failure triage."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _module(name, file):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


assets = _module('error_guide_portfolio_pages', 'scripts/project_pages.py')
chat = _module('error_guide_portfolio_chat', 'scripts/chat.py')
GUIDE = json.dumps({'schema': 'error-guide/1', 'index': {'schema': 'kg-vectors/1'}, 'kinds': {}}, ensure_ascii=False)
SHA = hashlib.sha256(GUIDE.encode()).hexdigest()


def _configure(content=GUIDE, sha=SHA):
    chat.configure({'error_guide': {'path': 'error-guide.json', 'sha256': sha}},
                   'https://example.invalid/media/chat/',
                   fetch=lambda url: content if url.endswith('/error-guide.json') else None)


def test_guide_recovers_precomputed_json_once(monkeypatch):
    import errlib
    fake = SimpleNamespace(explain=lambda text, graph: [{'query': text}], markdown=lambda hits: '✅ 観測された事例（原因の断定ではない）')
    monkeypatch.setattr(errlib, 'guide', fake, raising=False)
    _configure()
    assert '✅ 観測された事例' in chat.respond('/guide ImportError')
    assert '✅ 観測された事例' in chat.respond('ImportError')
    assert chat._STATE['error_guide_key'] == (SHA, 'https://example.invalid/media/chat/')
    assert '`/guide ERROR`' in chat.help_reply()


def test_guide_answers_from_the_room_sources_alone(tmp_path):
    """🐍 The room holds errlib.guide and what it imports of errlib, not the whole package: a fresh Python with only
    ``chat_sources()`` on its path gives the guide's own advice from a real graph (``errlib.guide.build()``)."""
    import subprocess
    from errlib import guide
    graph = json.dumps(guide.build(), ensure_ascii=False)
    for name, source in assets.chat_sources().items():
        path = tmp_path / 'room' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding='utf-8')
    (tmp_path / 'error-guide.json').write_text(graph, encoding='utf-8')
    asked = ["ModuleNotFoundError: No module named 'yaml'", 'subprocess.CalledProcessError: exit 1', 'AssertionError: assert 1 == 2']
    code = '''
import hashlib, json, sys
from pathlib import Path
assert sys.flags.no_site and sys.flags.isolated
sys.path.insert(0, sys.argv[1])
import chat
graph = Path(sys.argv[2]).read_text(encoding='utf-8')
chat.configure({'error_guide': {'path': 'error-guide.json', 'sha256': hashlib.sha256(graph.encode()).hexdigest()}},
               'https://example.invalid/media/chat/', fetch=lambda url: graph if url.endswith('/error-guide.json') else None)
print(json.dumps({'replies': [chat.respond('/guide ' + text) for text in json.loads(sys.argv[3])],
                  'errlib': sorted(name for name in sys.modules if name.startswith('errlib.'))}))
'''
    done = subprocess.run([sys.executable, '-I', '-S', '-c', code, str(tmp_path / 'room'), str(tmp_path / 'error-guide.json'),
                           json.dumps(asked)], capture_output=True, text=True, encoding='utf-8', timeout=60)
    assert done.returncode == 0, done.stderr
    room = json.loads(done.stdout)
    assert room['replies'] == [chat.WORDS['guide_heading'] + '\n\n' + guide.markdown(guide.explain(text, json.loads(graph))) for text in asked]
    assert all('###' in reply for reply in room['replies'])                       # advice, not the "unavailable" line
    assert set(room['errlib']) <= {'errlib.' + Path(name).stem for name in assets.chat_sources() if name.startswith('errlib/')}


def test_room_import_closure_rejects_installed_but_unshipped_modules(tmp_path):
    # A sibling in site-packages is internal to fleet_check, even if the room never ships it.
    base = tmp_path / 'site-packages'
    package = base / 'errlib'
    package.mkdir(parents=True)
    (package / '__init__.py').write_text('', encoding='utf-8')
    guide = package / 'guide.py'
    guide.write_text('import installed_dependency\n', encoding='utf-8')
    dependency = 'def answer(): return 42\n'
    (base / 'installed_dependency.py').write_text(dependency, encoding='utf-8')
    checked = assets.load_module('fleet_check', 'vendor/fleet_check.py').check_imports(base, 'errlib/guide.py')
    assert 'installed_dependency.py' in checked['modules'] and not checked['external']
    with pytest.raises(ValueError, match='installed_dependency.py'):
        assets._chat_package_sources(base, 'errlib.guide', {})
    with pytest.raises(ValueError, match='installed_dependency.py'):
        assets._chat_package_sources(base, 'errlib.guide', {'installed_dependency.py': 'different'})
    assert assets._chat_package_sources(base, 'errlib.guide', {'installed_dependency.py': dependency}) == {
        'errlib/guide.py': 'import installed_dependency\n'}
    guide.write_text('import importlib\ndef run(name): return importlib.import_module(name)\n', encoding='utf-8')
    with pytest.raises(ValueError, match='unreviewed dynamic import'):
        assets._chat_package_sources(base, 'errlib.guide', {})


def test_invalid_checksum_or_schema_refuses_advice(monkeypatch):
    import errlib
    monkeypatch.setattr(errlib, 'guide', SimpleNamespace(explain=lambda *_: []), raising=False)
    _configure(content='{"schema":"error-guide/1"}', sha=SHA)
    assert 'ValueError' in chat.guide_reply('ImportError')
    _configure(content='{"schema":"other","index":{"schema":"kg-vectors/1"}}',
               sha=hashlib.sha256('{"schema":"other","index":{"schema":"kg-vectors/1"}}'.encode()).hexdigest())
    assert '検証' in chat.guide_reply('ImportError')
    chat.configure({}, 'https://example.invalid/media/chat/', fetch=lambda _: 'unknown')
    assert '未公開' in chat.guide_reply('ImportError')


def test_recorder_uses_existing_cccc_get_and_records_sha(tmp_path, monkeypatch):
    raw_calls = []
    def remote(repository, commit, path):
        raw_calls.append((repository, commit, path))
        return b'fake executable; replaced at subprocess boundary' if path == 'cccc.py' else b'{"id":"test"}\n'
    def run(command, **options):
        assert command[1] == '-S' and command[3] == '--store'
        assert command[5] == 'get' and command[6] == 'Err-o-RoadRunner.error-guide'
        Path(command[-1]).write_text(GUIDE, encoding='utf-8')
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(assets.subprocess, 'run', run)
    folder = tmp_path / 'media/chat'
    first = assets.record_error_guide(folder, '1' * 40, raw=remote)
    assert first == {'path': 'error-guide.json', 'sha256': SHA, 'bytes': len(GUIDE.encode()),
                     'repository': 'CaChereCyCle', 'commit': '1' * 40}
    before = (folder / 'error-guide.json').stat().st_mtime_ns
    assert assets.record_error_guide(folder, '1' * 40, raw=remote) == first
    assert (folder / 'error-guide.json').stat().st_mtime_ns == before
    assert {path for _, _, path in raw_calls} == {'cccc.py', 'store.jsonl'}


def test_recorder_rejects_missing_and_invalid_guide(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match='unavailable'):
        assets.record_error_guide(tmp_path, '1' * 40, raw=lambda *_: None)
    monkeypatch.setattr(assets.subprocess, 'run', lambda command, **kwargs:
                        (Path(command[-1]).write_text('{"schema":"wrong"}'), SimpleNamespace())[1])
    with pytest.raises(ValueError, match='unsupported schema'):
        assets.record_error_guide(tmp_path, '1' * 40, raw=lambda *_: b'dummy')
