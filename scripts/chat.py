#!/usr/bin/env python3
"""💬 The portfolio's cross-repo chat bot: one Markdown reply per message, made by the fleet's own single-file modules.

The same file runs in CPython (tests, ``python scripts/chat.py "/flow 入力 > 圧縮 > 出力"``) and in the chat page
(tools/chat/), where Pyodide loads it next to markdown.py (md-market), ascii_artist.py, cli_args.py,
ontautology.py (🧬 /onto, 🎯 /guess), olnm.py (🧷 /olnm) and Err-o-RoadRunner's errlib (triage) (🧯 /triage) — the commits
resolved in uv.lock for pyproject.toml's pages group. The vendor-locked xprobe.py owns literal text matching, and
``mcp_inprocess.py`` provides the local MCP session; optional Wikipedia tools,
PokéAPI readers and Jev routing are loaded from the lab commit the index recorded. What it knows about the other repositories is ``media/chat/index.json``,
written at deploy time by ``project_pages.py --record`` (the chat card's ``record``): every JSON / JSONL file of every active repository at its
commit, and the MAKIMONO code the MCP server runs. TalkCompress's shorthand compressor is fetched on first use.

``respond(text)`` → Markdown, ``reply_html(text)`` → HTML (markdown.py escapes raw HTML), ``configure(index, base)``
for the page. 🔌 ``mcp_rpc`` is an MCP server in the page (JSON-RPC 2.0: initialize, ping, tools/list, tools/call); /mcp and 🤖 /ask
are its clients. A tool wraps an API (the lab's readers; the page fetches the keyless ones itself) and shapes what it reads: Markdown
for people and the model, and the record itself as ``structuredContent``, whether a model reads it or not. /ask: ``ask_messages`` (the context, and ⚖️ Jev's choice of the tools to offer), ``ask_tools`` (those tools, from
tools/list) and ``ask_call`` (one call: offered, then the server's check of its arguments — MAKIMONO's rule). Every
message and decision joins the 🧾 trace (``/mcp log``, JSONL). Every command is a cli_args subparser, so a typo gets "maybe you meant".
"""
from __future__ import annotations

import argparse
import contextlib
import difflib
import hashlib
import importlib.util
import io
import json
import re
import sys
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import quote

import ascii_artist as aa
import cli_args
import markdown as md
import ontautology as otl

# Repository scripts/chat.py uses the vendor file; the Worker bundle places both files together.
# Always check the registered module's source identity, including when its name was loaded earlier.
_CHAT_SOURCE = Path(__file__).resolve()
_MCP_SOURCE = (_CHAT_SOURCE.parent.parent / 'tools/vendor/lab/mcp_inprocess.py'
               if _CHAT_SOURCE.parent.name == 'scripts' else _CHAT_SOURCE.with_name('mcp_inprocess.py'))
mcp_inprocess = cli_args.load_vendored('mcp_inprocess', _MCP_SOURCE)
_SEARCH_SOURCE = (_CHAT_SOURCE.parent.parent / 'vendor/xprobe.py'
                  if _CHAT_SOURCE.parent.name == 'scripts' else _CHAT_SOURCE.with_name('xprobe.py'))
xprobe = cli_args.load_vendored('xprobe', _SEARCH_SOURCE)

OWNER = 'myon-bioinformatics'
MODULES = ('markdown', 'ascii_artist', 'cli_args', 'ontautology', 'olnm', 'errlib', 'mcp_inprocess', 'xprobe')   # 📦 the page writes these next to this file in Pyodide
# 🐍 the page's Python (Pyodide, CPython 3.14, stdlib only), 🤖 llama.cpp in WebAssembly (wllama; WebGPU when the browser has it)
# and the GGUF /ask loads once (then the browser keeps it): GitHub Pages sends no COOP/COEP, so the CPU runs one thread
RUNTIME = {'pyodide': 'https://cdn.jsdelivr.net/npm/pyodide@314.0.8/',
           'wllama': 'https://cdn.jsdelivr.net/npm/@wllama/wllama@4.0.0/esm/',
           'model': 'https://huggingface.co/ggml-org/Qwen3.5-0.8B-GGUF/resolve/main/Qwen3.5-0.8B-Q4_0.gguf'}
SHOW_MAX = 2 * 1024 ** 2   # 👀 bytes /show reads
FIND_ROWS = 20
# 🗂 TalkCompress's shorthand compressor (layer 3) and the files it imports or reads, in the repository's layout
TALKCOMPRESS = ('shared/__init__.py', 'shared/ledger.py', 'shared/lex_policy.py', 'shared/romance_gate.py',
                'shared/unicode_boundary.py', 'ShorthandSessionEdge/shorthand_session_edge.py',
                'ShorthandSessionEdge/ledger/conventions.json')
_ONTO = {'ontology', 'taxonomy', 'kgraph', 'graph', 'graphs', 'knowledge', 'triples', 'owl', 'rdf', 'skos', 'otl', 'relations'}
_CONFIG = {'package.json', 'tsconfig.json', 'renovate.json', 'deno.json', 'jsconfig.json', 'biome.json', '.eslintrc.json',
           'manifest.json', 'devcontainer.json', 'settings.json', 'launch.json', 'extensions.json', 'tasks.json'}

# 💬 The commands' words (icon, arguments, what it does, examples), the typo examples, the MCP tools'
# descriptions and the file kinds' icons and aliases are a manuscript (docs/chat.md, one ```toon block):
# the help table, the parser, the page's
# chips and its 📇 index come from COMMANDS, and the page writes the manuscript and the pinned TOON codec
# next to this file in Pyodide.
def _toon_codec():
    """The pinned TOON codec (vendor/toon_format), admitted only from its reviewed place, as in rich_markdown."""
    package = (_CHAT_SOURCE.parent.parent / 'vendor/toon_format/__init__.py'
               if _CHAT_SOURCE.parent.name == 'scripts' else _CHAT_SOURCE.with_name('toon_format') / '__init__.py')
    module = sys.modules.get('toon_format')
    if module is not None:
        if Path(module.__file__).resolve() != package.resolve():
            raise RuntimeError('unexpected TOON provider')
        return module
    spec = importlib.util.spec_from_file_location('toon_format', package,
                                                  submodule_search_locations=[str(package.parent)])
    module = importlib.util.module_from_spec(spec)
    sys.modules['toon_format'] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop('toon_format', None)
        raise
    return module


def chat_manuscript(text: str) -> tuple[dict, tuple, dict, dict, dict, dict]:
    """💬 The commands, typo examples, MCP tools, file kinds and fixed words from their manuscript
    (docs/chat.md): one ```toon block with ``commands`` (name, icon, args, does, examples per
    command), ``typos``, ``tools`` (name, does and its arguments' name, type, does, need per
    tool), ``kinds`` (name, icon and optional aliases per kind) and ``words`` (name and text per
    fixed wording); a name or alias written twice, a command without an example, or a missing word
    is refused here. A tool becomes (description, properties, required) for the page's MCP server;
    the kinds' names are the six kinds_of can return and the words' names are the forty-two the
    replies use, kept in code."""
    blocks = re.findall(r"^```toon\n(.*?)^```[ \t]*$", text, re.M | re.S)
    if len(blocks) != 1:
        raise ValueError(f"💬 a chat manuscript has one ```toon block, not {len(blocks)}")
    data = _toon_codec().loads(blocks[0], strict=True)
    if not isinstance(data, dict) or set(data) != {'commands', 'typos', 'tools', 'kinds', 'words'}:
        raise ValueError('💬 the block is commands, typos, tools, kinds and words')
    commands = {}
    if not isinstance(data['commands'], list) or not data['commands']:
        raise ValueError('💬 commands is a list with a row per command')
    for row in data['commands']:
        if (not isinstance(row, dict) or set(row) != {'name', 'icon', 'args', 'does', 'examples'}
                or not all(isinstance(row[key], str) for key in ('name', 'icon', 'args', 'does'))
                or not row['name'] or not row['icon'] or not row['does']
                or not isinstance(row['examples'], list) or not row['examples']
                or not all(isinstance(example, str) and example for example in row['examples'])):
            raise ValueError('💬 a command is name, icon, args, does and its examples')
        if row['name'] in commands:
            raise ValueError(f"💬 /{row['name']} is written twice")
        commands[row['name']] = (row['icon'], row['args'], row['does'], tuple(row['examples']))
    typos = data['typos']
    if not isinstance(typos, list) or not typos or not all(isinstance(t, str) and t for t in typos):
        raise ValueError('💬 typos is a list of typo examples')
    kinds, aliases = {}, {}
    if not isinstance(data['kinds'], list) or not data['kinds']:
        raise ValueError('💬 kinds is a list with a row per kind')
    for row in data['kinds']:
        if (not isinstance(row, dict) or set(row) not in ({'name', 'icon'}, {'name', 'icon', 'aliases'})
                or not all(isinstance(row[key], str) and row[key] for key in ('name', 'icon'))
                or ('aliases' in row and (not isinstance(row['aliases'], list) or not row['aliases']
                    or not all(isinstance(alias, str) and alias for alias in row['aliases'])))):
            raise ValueError('💬 a kind is name, icon and its aliases')
        if row['name'] in kinds:
            raise ValueError(f"💬 the kind {row['name']} is written twice")
        kinds[row['name']] = row['icon']
        for alias in row.get('aliases', []):
            if alias in aliases:
                raise ValueError(f'💬 the alias {alias} is written twice')
            aliases[alias] = row['name']
    if set(kinds) != {'onto', 'jsonl', 'lock', 'config', 'test', 'data'} or set(aliases) & set(kinds):
        raise ValueError('💬 the kinds are onto, jsonl, lock, config, test and data, and no alias is a kind')
    tools = {}
    if not isinstance(data['tools'], list) or not data['tools']:
        raise ValueError('💬 tools is a list with a row per tool')
    for row in data['tools']:
        if (not isinstance(row, dict) or set(row) != {'name', 'does', 'args'}
                or not all(isinstance(row[key], str) and row[key] for key in ('name', 'does'))
                or not isinstance(row['args'], list) or not row['args']):
            raise ValueError('💬 a tool is name, does and its args')
        if row['name'] in tools:
            raise ValueError(f"💬 the tool {row['name']} is written twice")
        props, required = {}, []
        for arg in row['args']:
            if (not isinstance(arg, dict) or set(arg) != {'name', 'type', 'does', 'need'}
                    or not all(isinstance(arg[key], str) and arg[key] for key in arg)
                    or arg['type'] not in ('string', 'array') or arg['need'] not in ('必須', '任意')):
                raise ValueError('💬 a tool argument is name, type (string or array), does and need (必須 or 任意)')
            if arg['name'] in props:
                raise ValueError(f"💬 {row['name']}'s {arg['name']} is written twice")
            prop = {'type': arg['type']}
            if arg['type'] == 'array':
                prop['items'] = {'type': 'string'}
            if arg['name'] == 'kind':
                prop['enum'] = list(kinds)
            prop['description'] = arg['does']
            props[arg['name']] = prop
            if arg['need'] == '必須':
                required.append(arg['name'])
        tools[row['name']] = (row['does'], props, required)
    words = {}
    if not isinstance(data['words'], list) or not data['words']:
        raise ValueError('💬 words is a list with a row per fixed wording')
    for row in data['words']:
        if (not isinstance(row, dict) or set(row) != {'name', 'text'}
                or not all(isinstance(row[key], str) and row[key] for key in ('name', 'text'))):
            raise ValueError('💬 a word is name and text')
        if row['name'] in words:
            raise ValueError(f"💬 the word {row['name']} is written twice")
        words[row['name']] = row['text']
    if set(words) != {'help_heading', 'help_command_column', 'help_does_column', 'help_footnote',
                      'here_unknown', 'here_ask_hint', 'md_headings', 'md_links', 'md_code',
                      'table_usage', 'flow_usage', 'compress_usage', 'test_results_not_shared',
                      'test_results_query_too_long', 'test_results_passed', 'test_results_failed',
                      'test_results_skipped', 'test_results_xfailed', 'test_results_xpassed',
                      'test_results_error', 'find_no_index', 'find_all', 'find_repo_column',
                      'find_file_column', 'find_size_column', 'find_kind_column', 'guide_usage',
                      'guide_unpublished', 'guide_heading', 'guide_unavailable', 'triage_usage',
                      'triage_heading', 'triage_compare', 'triage_ask_hint', 'guess_stop',
                      'onto_ledger_unreadable', 'guess_ledger_inconsistent', 'guess_no_observed',
                      'guess_answer_hint', 'guess_keys', 'guess_unconfirmed', 'guess_not_guessed'}:
        raise ValueError('💬 the words are the fixed wordings the replies use')
    return commands, tuple(typos), tools, kinds, aliases, words


_MANUSCRIPT = (_CHAT_SOURCE.parent.parent / 'docs/chat.md'
               if _CHAT_SOURCE.parent.name == 'scripts' else _CHAT_SOURCE.with_name('chat.md'))
COMMANDS, TYPOS, _TOOLS, KINDS, KIND_ALIASES, WORDS = chat_manuscript(_MANUSCRIPT.read_text(encoding='utf-8'))
# 🔧 This bot's read-only commands as tools of the page's MCP server (name → description, properties,
# required, from the manuscript); test_results joins them only when a report is shared (server_tools).
CHAT_TOOLS = {name: spec for name, spec in _TOOLS.items() if name != 'test_results'}
ASK_CALLS, ASK_RESULT = 2, 600   # 🔧 calls per question, characters of a result the model reads (the context is 2048 tokens)
# 🔌 MAKIMONO's code the page's MCP server runs, in the repository's layout (record_chat copies it at the lab's commit into
# media/chat/lab/): its Wikipedia tools with their FastMCP catalog, its PokéAPI reader, its keyless API readers and Jev's router.
LAB_COMMIT = 'f34117f1d4521d844f8636d7d88a1b62e2d94cdf'
LAB = tuple(f'makimonolib/{name}' for name in (
    '__init__.py', 'catalog.py', 'wikipedia_tool.py', 'pixiv_dictionary_tool.py', 'pixiv_markup_normalize.py', 'markdown_lib.py', 'vendor_support.py',
    'jev_router.py', 'jev_backend.py', 'jev_shim.py', 'jev_typesafe.py', 'record.py', 'mcp_inprocess.py', 'fixture_selection.py', 'mock/__init__.py', 'mock/common.py',
    'adapters/__init__.py', 'adapters/pokeapi.py', 'adapters/keyless.py')) + (
        'deploy/wikipedia-mcp/catalog.generated.json', 'LICENSE', 'vendor.lock.json',
        'vendor/cli_args.py', 'vendor/cli_args-LICENSE', 'vendor/markdown.py', 'vendor/markdown-LICENSE')
POKEAPI = 'https://pokeapi.co/api/v2/pokemon/{name}'
# ⚖️ Jev's tool families → the server's tools /ask offers ('none': no tool; another family or a low confidence: every tool)
FAMILIES = {'wikipedia': ('fetch_wikipedia_article', 'fetch_wikipedia_section', 'search_wikidata', 'fetch_wikidata_entity'),
            'pokeapi': ('fetch_pokemon',), 'github': ('find', 'show', 'fetch_github_repo'), 'none': ()}
_STATE = {'index': None, 'base': '', 'fetch': None, 'talkcompress': None, 'concepts': None, 'guess': None, 'triage': None, 'calls': [],
          'lab': None, 'session': None, 'context': None, 'route': None, 'trace': [], 'place': None, 'test_report': None, 'error_guide': None, 'error_guide_key': None}


def configure(index=None, base: str = '', fetch=None) -> None:
    """For the page: the recorded index (dict or JSON text), the URL of media/chat/ and an optional fetch(url) -> text."""
    _STATE.update(index=json.loads(index) if isinstance(index, str) else index, base=base, fetch=fetch,
                  error_guide=None, error_guide_key=None)


def configure_url(index_url: str, base: str) -> str:
    """Prepare the new shared browser Python room; an unavailable index does not stop local commands."""
    try:
        index = json.loads(_fetch(index_url))
    except Exception:  # Pyodide's XMLHttpRequest may raise JsException; the index is optional.
        index = None
    configure(index if isinstance(index, dict) else None, base)
    files = index.get('files') if isinstance(index, dict) else None
    return f'🔎 {len(files)} files' if isinstance(files, list) else '⏸ 索引なし'


def _fetch(url: str) -> str:
    """Text at ``url``; an HTTP error raises OSError. In the page a synchronous XMLHttpRequest (Pyodide), else urllib."""
    if 'pyodide' in sys.modules:
        from js import XMLHttpRequest
        request = XMLHttpRequest.new()
        request.open('GET', url, False)
        request.send(None)
        if request.status != 200:
            raise OSError(f'HTTP {request.status}: {url}')
        return request.responseText
    import urllib.request
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read().decode('utf-8')


@contextlib.contextmanager
def _quiet():
    with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
        yield err


def parser() -> argparse.ArgumentParser:
    """The commands as cli_args subparsers: typos of a command, an option or a --kind get "maybe you meant"."""
    top = cli_args.make_parser(prog='💬', exit_on_error=False, add_help=False)
    sub = top.add_subparsers(dest='command', required=True)
    for name, (_, _, what, _) in COMMANDS.items():
        command = sub.add_parser(name, help=what, add_help=False, exit_on_error=False)
        if name == 'find':
            command.add_argument('words', nargs='*')
            command.add_argument('--repo')
            command.add_argument('--kind', choices=list(KINDS))
    return top


def _parse(argv: list[str], top: argparse.ArgumentParser | None = None) -> tuple[argparse.Namespace | None, str]:
    """Parsed args, or the parser's message (with its "maybe you meant") when the argv does not parse."""
    with _quiet() as err:
        try:
            return (top or parser()).parse_args(argv), ''
        except argparse.ArgumentError as exc:
            return None, str(exc)
        except SystemExit:
            lines = [line for line in err.getvalue().splitlines() if line.strip()]
            return None, lines[-1].split('error: ', 1)[-1] if lines else 'usage'


def _code(text: str, lang: str = 'text') -> str:
    return md.code_block(text.rstrip('\n'), lang=lang).rstrip('\n')


def _cell(value) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text.replace('\n', ' ')
    return text if len(text) <= 60 else text[:59] + '…'


def _kv(rows) -> str:
    return ' · '.join(f'{key} **{value}**' for key, value in rows)


def help_reply() -> str:
    rows = [[icon, f'`/{name}{" " + args if args else ""}`', what] for name, (icon, args, what, _) in COMMANDS.items()]
    return '\n\n'.join([WORDS['help_heading'],
                        md.table([' ', WORDS['help_command_column'], WORDS['help_does_column']], rows),
                        WORDS['help_footnote']]).strip()


def _place(place=None) -> dict:
    """📍 What is open beside the chat, as the page tells it with a message (JSON text or a dict: ``title``, ``about`` (what the tool
    says of itself, a sentence each), ``sections`` ([label, href] of its headings)); the last one told stays."""
    if place is not None:
        _STATE['place'] = json.loads(place) if isinstance(place, str) else place
    return _STATE['place'] or {}


def here_reply() -> str:
    place = _place()
    if not place.get('title'):
        return WORDS['here_unknown']
    plain = lambda text: re.sub(r'[\[\]<>]', ' ', str(text)).strip()
    sections = ' · '.join(f'[{plain(label)}]({quote(str(href), safe="#%")})' for label, href in place.get('sections', []) if str(href).startswith('#'))
    return '\n\n'.join(part for part in [f'## 📍 {plain(place["title"])}', *map(plain, place.get('about', [])), '☰ ' + sections if sections else '',
                                         WORDS['here_ask_hint']] if part)


def md_reply(text: str) -> str:
    counts = [(WORDS['md_headings'], len(md.extract_sections(text))),
              (WORDS['md_links'], len(md.extract_links(text))),
              (WORDS['md_code'], len(md.extract_code_blocks(text)))]
    return text.strip() + '\n\n---\n\n' + ' · '.join(f'{k} {v}' for k, v in counts)


def table_reply(text: str) -> str:
    csv_text = text.replace(';', '\n').strip()
    rows = [line.split(',') for line in csv_text.splitlines() if line.strip()]
    if len(rows) < 2:
        return WORDS['table_usage']
    return md.csv_to_markdown_table(csv_text, align=True).strip() + '\n\n' + _code(
        aa.render_table(rows[1:], headers=rows[0], style='rounded'))


def ascii_reply(text: str) -> str:
    return _code(aa.banner(text.strip() or 'HI', fallback='?'))


def _box_text(text: str) -> str:
    return text.strip() or '💬'


def box_reply(text: str) -> str:
    return _code(aa.generate_box(_box_text(text), style='rounded'))


def flow_reply(text: str) -> str:
    parts = [part.strip() for part in re.split(r'\s*(?:>|→|->)\s*', text) if part.strip()]
    if len(parts) < 2:
        return WORDS['flow_usage']
    sources = [s.strip() for s in parts[0].split(',') if s.strip()]
    spec = {'title': text.strip()[:120], 'sources_label': '📥', 'sources': [{'title': s} for s in sources[:8]],
            'steps': [{'title': s} for s in parts[1:9]]}
    return _code(aa.flow([' + '.join(sources), *parts[1:]])) + '\n\n' + aa.flow_mermaid(spec).strip()


def _talkcompress(fetch, base: str):
    """TalkCompress's shorthand_session_edge: importable (a checkout on sys.path) or fetched from ``base``talkcompress/
    (all files first, so a failed fetch leaves nothing half written on the path)."""
    if _STATE['talkcompress'] is None:
        try:
            import shorthand_session_edge
        except ImportError:
            texts = {name: fetch(f'{base}talkcompress/{name}') for name in TALKCOMPRESS}
            root = Path('/tmp/talkcompress')
            for name, text in texts.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding='utf-8')
            sys.path[:0] = [p for p in (str(root), str(root / 'ShorthandSessionEdge')) if p not in sys.path]
            import shorthand_session_edge
        _STATE['talkcompress'] = shorthand_session_edge
    return _STATE['talkcompress']


def compress_reply(text: str, fetch=None, base: str | None = None, commit: str | None = None) -> str:
    text = text.strip()
    if not text:
        return WORDS['compress_usage']
    out = []
    try:
        short = _talkcompress(fetch or _STATE['fetch'] or _fetch, _STATE['base'] if base is None else base).compress(text)
        at = f' @ {commit[:7]}' if commit else ''
        out += [f'### 🗂 TalkCompress（ShorthandSessionEdge{at}）', _code(short),
                _kv([('📏', f'{len(text)} → {len(short)} 文字'), ('📉', f'{len(short) / len(text):.0%}')])]
    except Exception as exc:      # ⏸ not recorded in this build, or offline
        out.append(f'⏸ TalkCompress を読めない（{type(exc).__name__}）')
    compact = md.compact_llm_output(text)
    if compact.strip() != text:
        out += ['### 🧹 markdown.py compact_llm_output', _code(compact)]
    return '\n\n'.join(out)


def _lab(fetch=None, base: str | None = None):
    """🔌 MAKIMONO's modules (``LAB``): importable (a checkout on sys.path, ``--lab``) or fetched from ``base``lab/ (all
    files first); False when neither works (not recorded, offline). Its Wikipedia tool reads MediaWiki through ``_STATE['get']``
    (in the page the browser's XMLHttpRequest, with ``origin=*`` for CORS, in place of urllib); the rest runs as the lab wrote it."""
    if _STATE['lab'] is None:
        try:
            try:
                import makimonolib.jev_router  # noqa: F401
            except ImportError:
                get, base = fetch or _STATE['fetch'] or _fetch, _STATE['base'] if base is None else base
                texts = {name: get(f'{base}lab/{name}') for name in LAB}
                root = Path(tempfile.gettempdir()) / 'MAKIMONO'
                for name, text in texts.items():
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_text(text, encoding='utf-8')
                sys.path.insert(0, str(root))
            from makimonolib.mcp_inprocess import browser_tools
            from makimonolib.adapters import keyless
            from makimonolib.jev_backend import KeywordBackend
            def get(url: str) -> str:
                return (_STATE.get('get') or _STATE['fetch'] or _fetch)(url)

            readers = browser_tools(get)
            _STATE['lab'] = {'keyless': keyless, 'readers': readers, 'router': KeywordBackend()}
        except Exception:
            _STATE['lab'] = False
    return _STATE['lab']


_REPORT_COUNTS = ('passed', 'failed', 'skipped', 'xfailed', 'xpassed', 'error')
_REPORT_LIMIT, _REPORT_HITS = 100, 8


def attach_test_report(data: str) -> bool:
    """Keep only a bounded projection of the last report shared by the current page."""
    if not isinstance(data, str) or len(data) > 250_000:
        return False
    try:
        obj = json.loads(data)
    except ValueError:
        return False
    if not isinstance(obj, dict) or not isinstance(counts := obj.get('counts'), dict) or not isinstance(rows := obj.get('failures'), list):
        return False
    if any(type(counts.get(k)) is not int or not 0 <= counts[k] <= 50_000 for k in _REPORT_COUNTS):
        return False
    total = obj.get('failure_count')
    if type(total) is not int or not 0 <= total <= sum(counts.values()):
        return False
    if len(rows) > _REPORT_LIMIT or any(not isinstance(row, list) or len(row) != 3 or
                                      not all(isinstance(v, str) and len(v) <= 120 for v in row) or
                                      row[2] not in ('failure', 'error') or not row[1] for row in rows):
        return False
    if sum(counts.values()) <= 0 or len(rows) != min(_REPORT_LIMIT, total):
        return False
    _STATE['test_report'] = {'counts': {k: counts[k] for k in _REPORT_COUNTS}, 'failures': rows, 'failure_count': total}
    return True


def test_results_reply(query: str = '') -> str:
    report = _STATE['test_report']
    if report is None:
        return WORDS['test_results_not_shared']
    if len(query) > 160:
        return WORDS['test_results_query_too_long']
    terms = query.casefold().split()
    counts = report['counts']
    matches = [row for row in report['failures'] if all(
        xprobe.search_text(' '.join(row), term, normalize=('casefold',), max_matches=1) for term in terms)]
    labels = {key: WORDS[f'test_results_{key}'] for key in _REPORT_COUNTS}
    rows = [dict(zip(('class', 'name', 'kind'), row, strict=True)) for row in matches[:_REPORT_HITS]]
    scope = f'失敗・エラー {report["failure_count"]} 件中、共有された先頭 {len(report["failures"])} 件を検索'
    summary = ' ／ '.join(f'{label} {counts[key]}' for key, label in labels.items())
    msg = f'### 🧾 共有したテスト結果\n\n{summary}\n\n{scope}：{len(matches)} 件一致（最大 {_REPORT_HITS} 件表示）。'
    return msg + ('\n\n' + _code(json.dumps(rows, ensure_ascii=False), 'json') if rows else '')


def server_tools(fetch=None) -> dict:
    """🔌 What the page's MCP server lists (name → MCP tool: name, description, inputSchema): the lab's Wikipedia tools (its FastMCP
    catalog), its PokéAPI reader and keyless API readers (``adapters/keyless.py``: oEmbed, Wikidata, UniProt, GitHub; the
    page fetches them itself, they answer with CORS) and this bot's find · show · onto (without the lab, only these). The lab's
    ``BROWSER_BLOCKED`` providers (Niconico, pixiv) are not listed: a browser cannot read them."""
    lab = _lab(fetch)
    tools = lab['readers']['tools'] if lab else {}
    local = CHAT_TOOLS
    if _STATE['test_report'] is not None:
        local = CHAT_TOOLS | {'test_results': _TOOLS['test_results']}
    return {**tools, **{name: {'name': name, 'description': what, 'inputSchema': {
        'type': 'object', 'properties': props, 'required': required, 'additionalProperties': False}} for name, (what, props, required) in local.items()}}


def _run_tool(name: str, args: dict, index: dict | None, fetch) -> tuple[str, dict | None]:
    """🔧 One listed tool, its arguments already checked: its result as Markdown (what people and the model read) and, for an
    API, the record it read (``structuredContent``: the same facts as data, used or not by a model)."""
    if name == 'find':
        return find_reply(index, args.get('words', []), args.get('repo'), args.get('kind')), None
    if name == 'show':
        return show_reply(index, args['target'], fetch), None
    if name == 'onto':
        return onto_reply(args['word'], index, fetch), None
    if name == 'test_results':
        return test_results_reply(args.get('query', '')), None
    lab, _STATE['get'] = _lab(fetch), fetch or _STATE['fetch'] or _fetch
    return lab['readers']['run'](name, args)


TRACE_ROWS = 400   # 🧾 the trace keeps its last rows


def _server_info(index: dict | None) -> dict[str, str]:
    version = ((index or {}).get('lab_commit') or '-')[:7]
    return {'name': 'myon-bioinformatics chat', 'version': version}


def _shared_session(index=None, fetch=None):
    """Use the pinned stdlib session even when optional readers or routing are unavailable."""
    lab = _lab(fetch)
    _STATE['context'] = (_STATE['index'] if index is None else index, fetch)
    if _STATE['session'] is None:
        _STATE['session'] = mcp_inprocess.Session(
            lambda: server_tools(_STATE['context'][1]),
            lambda name, args: _run_tool(name, args, *_STATE['context']),
            info=lambda: _server_info(_STATE['context'][0]), rows=TRACE_ROWS, calls=ASK_CALLS, clip=ASK_RESULT,
        )
    session = _STATE['session']
    readers = lab['readers'] if lab else {}
    session.families = readers.get('families', {}) | FAMILIES if lab else {}
    session.cues = readers.get('cues', {}) | {'test_results': ('テスト結果', 'test results', 'junit')}
    session.backend = lab['router'] if lab else None
    session.trace = _STATE['trace']
    session.route = _STATE['route']
    session.trail = _STATE['calls']
    return session


def mcp_rpc(message, index: dict | None = None, fetch=None) -> dict | None:
    """The page's JSON-RPC entry point; the shared session validates and invokes its registered tools."""
    return _shared_session(index, fetch).rpc(message)


def _rpc(method: str, params: dict | None = None, *, index: dict | None = None, fetch=None, notify: bool = False) -> dict | None:
    """The shared client's handshake and numbered requests, using this host's current tools."""
    return _shared_session(index, fetch).request(method, params, notify=notify)


def mcp_reply(text: str, index: dict | None, fetch=None) -> str:
    """🔌 /mcp: the page's server's tools/list, one tools/call, or (log) the 🧾 trace."""
    name, _, raw = text.strip().partition(' ')
    if name == 'log':
        return mcp_log()
    if not name:
        listed = _rpc('tools/list', index=index, fetch=fetch)['result']['tools']
        family = {tool: f for f, names in FAMILIES.items() for tool in names}
        rows = [[f'`{t["name"]}`', family.get(t['name'], '—'), ', '.join(t['inputSchema'].get('required', [])) or '—', _cell(t['description'])]
                for t in listed]
        return ('## 🔌 ページの中の MCP サーバー（tools/list）\n\n' + md.table(['道具', '⚖️ Jev', '必須', '説明'], rows).strip()
                + ('' if _lab(fetch) else '\n\n⏸ MAKIMONO の追加ツールを読めない（このビルドは記録していないか、オフライン）')
                + '\n\n🗣️ `/mcp ditto のポケモン`・`/mcp 道具 値`（key=値 も、JSON も）で tools/call、`/mcp log` で記録（JSONL）')
    tools, said = server_tools(fetch), []
    if name in tools or '_' in name or raw.lstrip().startswith('{'):   # 🔧 a tool's name (or a typo of one), then its arguments
        try:
            arguments = mcp_inprocess.loose_arguments(tools[name]['inputSchema'] if name in tools else {}, raw)
        except json.JSONDecodeError as exc:
            return f'❌ 引数が JSON ではない（{exc.msg}, {exc.pos} 文字目）'
    else:                                                 # 🗣️ a sentence: the tool and its arguments from its words
        picked = _shared_session(index, fetch).from_words(text.strip())
        if not picked:
            return '🤔 どの道具か決められない（`/mcp` で一覧、`/mcp 道具 値` で名指し）'
        name, arguments, why = picked
        said = [f'🗣️ → `{name}`（{why}）']
    response = _rpc('tools/call', {'name': name, 'arguments': arguments}, index=index, fetch=fetch)
    ok, result = mcp_inprocess.call_text(response)
    sent = next(row['message'] for row in reversed(_STATE['trace']) if row['event'] == 'mcp/request')
    head = ('✅ tools/call' if ok else '⚠️ isError' if 'result' in response else '❌ 断る（JSON-RPC のエラー）')
    body = result if len(result) <= 1500 else result[:1499] + '…'
    return '\n\n'.join([f'### 🔌 {head}', *said, _code(json.dumps(sent, ensure_ascii=False), 'json'),
                          body if ok else _code(body)]
                         + ([f'🧱 structuredContent: `{"` `".join(response["result"]["structuredContent"])}`']
                            if ok and response['result'].get('structuredContent') else []))


def mcp_log(rows: int = 8) -> str:
    """🧾 The trace in numbers (requests by method, tools/call outcomes, ⚖️ Jev's decisions) and its last ``rows`` as JSONL."""
    trace = _STATE['trace']
    if not trace:
        return '🧾 まだ記録がない（/ask か /mcp で MCP を話すと、JSON-RPC と ⚖️ Jev の判定が JSONL で残る）'
    summary = _STATE['session'].summary()
    methods, outcomes, routes = summary['methods'], summary['outcomes'], summary['routes']
    clip = lambda line: line if len(line) <= 240 else line[:239] + '…'
    return '\n\n'.join(['### 🧾 MCP の記録', _kv([
        ('📨', ' · '.join(f'{m} {n}' for m, n in methods.items()) or '—'),
        ('🔧', ' · '.join(f'{k} {n}' for k, n in outcomes.items())),
        ('⚖️', ' · '.join(f'{k} {n}' for k, n in routes.items()) or '—'),
        ('🧾', f'{len(trace)} 行（下は最後の {min(rows, len(trace))} 行）')]),
        _code('\n'.join(clip(json.dumps(row, ensure_ascii=False)) for row in trace[-rows:]), 'jsonl')])


def kinds_of(repo: str, path: str) -> list[str]:
    """🏷 The kinds of one recorded file (``KINDS``): onto, jsonl, lock, config, test, else data."""
    name = path.rsplit('/', 1)[-1].lower()
    found = []
    words = re.split(r'[^a-z0-9]+', path.lower())
    if 'onto' in repo.lower() or any(w.startswith('onto') or w in _ONTO for w in words):
        found.append('onto')
    if name.endswith(('.jsonl', '.ndjson')):
        found.append('jsonl')
    if 'lock' in name:
        found.append('lock')
    if name in _CONFIG or path.startswith('.') or '/.' in path:
        found.append('config')
    if re.search(r'(^|/)(tests?|fixtures?|__snapshots__)/', path):
        found.append('test')
    return found or ['data']


def find(index: dict, words=(), repo: str | None = None, kind: str | None = None) -> list[tuple[str, str, int]]:
    """Recorded files whose ``repo/path`` holds every word (case ignored), best first: file name hits, data, short paths."""
    words = [w.lower() for w in words if w]
    hits = []
    for name, path, size in index.get('files', []):
        where = f'{name}/{path}'.lower()
        if repo and name.lower() != repo.lower():
            continue
        if any(not xprobe.search_text(where, w, max_matches=1, multiline=True) for w in words) or (kind and kind not in kinds_of(name, path)):
            continue
        base = path.rsplit('/', 1)[-1].lower()
        score = (-sum(bool(xprobe.search_text(base, w, max_matches=1, multiline=True)) for w in words),
                 kinds_of(name, path) == ['config'], path.count('/'), where)
        hits.append((score, (name, path, size)))
    return [hit for _, hit in sorted(hits)]


def _size(size: int) -> str:
    return f'{size} B' if size < 1024 else f'{size / 1024:.1f} KB' if size < 1024 ** 2 else f'{size / 1024 ** 2:.1f} MB'


def _file_links(index: dict, name: str, path: str) -> dict[str, str]:
    return cli_args.github_links(f'{index.get("owner", OWNER)}/{name}', ref=index["commits"].get(name, "HEAD"), path=path)


def _index_note(index: dict, repo: str | None = None) -> str:
    """Report scan coverage for the requested repository or the full search scope."""
    errors = index.get('scan_errors')
    if errors is None:
        return '⚠️ 索引の取得範囲は未記録です。'
    if repo:
        key = repo.lower()
        statuses = [status for name, status in errors.items() if name.lower() == key]
        if not statuses and not any(name.lower() == key for name in index['commits']):
            return 'ℹ️ このリポジトリは索引の対象外です。'
    else:
        statuses = list(errors.values())
    counts = [f'{label} {statuses.count(status)} 件' for status, label in
              [('truncated_tree', '部分取得'), ('unavailable', '取得不可')] if status in statuses]
    return f'⚠️ {"・".join(counts)}。未取得のファイルは検索範囲に含まれません。' if counts else ''


def find_reply(index: dict | None, words=(), repo=None, kind=None) -> str:
    if not index or 'files' not in index:
        return WORDS['find_no_index']
    hits = find(index, words, repo, kind)
    label = ' '.join([*words, *([f'📦 {repo}'] if repo else []), *([f'{KINDS[kind]} {kind}'] if kind else [])]) or WORDS['find_all']
    note = _index_note(index, repo)
    if not hits:
        names = {name.lower(): name for name, _, _ in index['files']}
        near = [names[n] for n in names if any(w.lower() in n or n in w.lower() for w in words)][:5]
        return '\n\n'.join(part for part in (f'🔎 {label}: 0 件（索引内）', note,
                            f'📦 リポジトリ: {", ".join(near)} → `/find --repo {near[0]}`' if near else '') if part)
    repos = sorted({name for name, _, _ in hits}, key=str.lower)
    rows = [[f'📦 {name}', f'[{path}]({_file_links(index, name, path)["blob"]})', _size(size), ''.join(KINDS[k] for k in kinds_of(name, path))]
            for name, path, size in hits[:FIND_ROWS]]
    more = f'（上位 {FIND_ROWS} 件）' if len(hits) > FIND_ROWS else ''
    return '\n\n'.join(part for part in (f'🔎 {label}: {len(hits)} 件 · 📦 {len(repos)} リポジトリ{more}', note,
                        md.table([WORDS['find_repo_column'], WORDS['find_file_column'], WORDS['find_size_column'], WORDS['find_kind_column']], rows).strip(),
                        f'👀 `/show {hits[0][0]}/{hits[0][1]}` で中身') if part)


def summarize(path: str, text: str) -> str:
    """👀 JSON / JSONL as tables: top-level keys, the first records, and the size of a graph (nodes, edges, @graph)."""
    if path.lower().endswith(('.jsonl', '.ndjson')):
        records, bad = [], 0
        for line in text.splitlines():
            if line.strip():
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    bad += 1
        head = _kv([('🧾 行', len(records)), *([('⚠️ 読めない行', bad)] if bad else [])])
        return head + '\n\n' + _records(records)
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return f'⚠️ JSON として読めない（{exc.msg}, {exc.lineno} 行目）'
    if isinstance(data, list):
        return _kv([('📚 配列', f'{len(data)} 件')]) + '\n\n' + _records(data)
    if not isinstance(data, dict):
        return _kv([('🔹 値', _cell(data))])
    rows = [[f'`{key}`', type(value).__name__, _cell(len(value) if isinstance(value, (list, dict)) else value)]
            for key, value in list(data.items())[:30]]
    graph = [(k, len(data[k])) for k in ('nodes', 'edges', 'links', '@graph', 'triples', 'classes', 'terms')
             if isinstance(data.get(k), (list, dict))]
    out = [_kv([('🔑 キー', len(data)), *[(f'🧬 {k}', n) for k, n in graph]]),
           md.table(['キー', '型', '中身・数'], rows).strip()]
    if len(data) > 30:
        out.append(f'…ほか {len(data) - 30} キー')
    return '\n\n'.join(out)


def _records(records: list) -> str:
    objects = [r for r in records[:5] if isinstance(r, dict)]
    if not objects:
        return _code('\n'.join(_cell(r) for r in records[:5])) if records else ''
    keys = list(dict.fromkeys(k for r in objects for k in r))[:8]
    return md.table(keys, [[_cell(r.get(k, '')) for k in keys] for r in objects]).strip()


def show_reply(index: dict | None, target: str, fetch=None) -> str:
    if not index or 'files' not in index:
        return WORDS['find_no_index']
    target = re.sub(r'^https://github\.com/[^/]+/', '', target.strip()).replace('/blob/', '/', 1)
    name, _, path = target.partition('/')
    rows = {(n.lower(), p): (n, p, s) for n, p, s in index['files']}
    found = rows.get((name.lower(), path))
    if found is None and '/' in path:            # a pasted blob URL: REPO/COMMIT/PATH
        found = rows.get((name.lower(), path.split('/', 1)[1]))
    if found is None:
        near = find(index, [path.rsplit('/', 1)[-1]] if path else [name])
        return '\n\n'.join(part for part in (f'❓ 記録にない: `{target}`', _index_note(index, name),
                            f'🔎 近いもの: `/show {near[0][0]}/{near[0][1]}`' if near else '') if part)
    name, path, size = found
    links = _file_links(index, name, path)
    if size > SHOW_MAX:
        return f'🐘 {_size(size)} は大きすぎる（{_size(SHOW_MAX)} まで）→ [GitHub で開く]({links["blob"]})'
    commit = index["commits"].get(name, "HEAD")
    try:
        text = (fetch or _STATE['fetch'] or _fetch)(links['raw'])
    except Exception as exc:
        return f'⏸ 読めない（{type(exc).__name__}）→ [GitHub で開く]({links["blob"]})'
    return '\n\n'.join([f'### 👀 [{name}/{path}]({links["blob"]})',
                        f'📦 {name} @ {commit[:7]} · {_size(size)} · ' + ''.join(KINDS[k] for k in kinds_of(name, path)),
                        summarize(path, text)])


def chat_reply(text: str, index: dict | None) -> str:
    """Text without a command searches: a kind's name (onto, jsonl, …; オントロジー) filters by kind, the other words must all
    appear in ``repo/path``; a greeting gets the help."""
    words = re.findall(r'[A-Za-z0-9_.@-]{2,}|[ぁ-んァ-ヶー一-龠々]{2,}', text)
    if not words or re.fullmatch(r'\s*(hi|hello|help|こんにちは|ヘルプ|使い方)\W*', text, re.I):
        return help_reply()
    aliases = {**{k: k for k in KINDS}, **KIND_ALIASES}
    kind = next((aliases[w.lower()] for w in words if w.lower() in aliases), None)
    rest = [w for w in words if w.lower() not in aliases and w.lower() != 'json']
    reply = find_reply(index, rest, None, kind)
    if ': 0 件' in reply and len(rest) > 1:             # every word did not fit: the words that find something on their own
        loose = [w for w in rest if find(index or {}, [w], None, kind)]
        if loose:
            reply = find_reply(index, loose, None, kind)
    return reply


# ── 🧬 /onto and 🎯 /guess: OnTautoLogy's canonical concept ledger (ontautology-concepts/1) ──────────────────

CONCEPT_LEDGER = ('OnTautoLogy', 'examples/concepts.jsonl')


def concepts(index: dict | None = None, fetch=None) -> dict:
    """Fetch the canonical ledger at the recorded commit and label its sources."""
    index = _STATE['index'] if index is None else index
    if not index:
        return {}
    name, path = CONCEPT_LEDGER
    commit = index.get('commits', {}).get(name)
    if not commit or not any((repo, file) == CONCEPT_LEDGER and size <= SHOW_MAX
                             for repo, file, size in index.get('files', [])):
        return {}
    reader = fetch or _STATE['fetch'] or _fetch
    key = (index.get('owner', OWNER), commit, reader)
    if _STATE['concepts'] and _STATE['concepts'][0] == key:
        return _STATE['concepts'][1]
    try:
        raw = reader(_file_links(index, name, path)['raw'])
    except Exception:  # The browser's XMLHttpRequest can raise a JsException.
        return {}
    try:
        if not isinstance(raw, str) or len(raw.encode('utf-8')) > SHOW_MAX:
            return {}
        corpora = otl.parse_concept_corpora(raw)
        corpus = otl.concept_view(corpora)
    except ValueError:
        return {}
    corpus['sources'] = [f'{name}/{path}@{commit[:7]}#{ident}' for ident in corpora]
    _STATE['concepts'] = (key, corpus)
    return corpus


def _concept_icon(names: otl.ConceptNames, concept: str) -> str:
    face = names.preferred(concept, '絵文字略称')
    return f'{face} ' if face else ''


def _ledger(corpus: dict) -> str:
    return f'📚 台帳: {" · ".join(corpus["sources"])}（OnTautoLogy の concepts.jsonl）'


def _few(items, n: int = 4) -> str:
    items = list(items)
    return '・'.join(items[:n]) + (f' …ほか {len(items) - n}' if len(items) > n else '') if items else '—'


def _of(definition: dict, bold: str = '') -> str:
    """📐 "genus のうち、differentia のもの"; only "differentia のもの" when it shares nothing with all that is like it."""
    genus = f'{bold}{_few(definition["genus"], 6)}{bold} のうち、' if definition['genus'] else ''
    return f'{genus}{bold}{_few(definition["differentia"], 4)}{bold} のもの'


def onto_reply(text: str, index: dict | None = None, fetch=None) -> str:
    """🧬 A concept: what makes it itself (genus + differentia, OnTautoLogy's define_concepts) and how it differs from what is
    like it; elements joined with + : which concepts have them all (roundtrip_elements); nothing: the ledger."""
    corpus = concepts(index, fetch)
    if not corpus.get('concepts'):
        return WORDS['onto_ledger_unreadable']
    names = list(corpus['concepts'])
    text, said = text.strip(), ''
    name_index = otl.ConceptNames(corpus)
    called = name_index.lookup(text) if text not in corpus['concepts'] else []
    why = lambda basis: f'（{basis}）' if basis else ''
    if len(called) > 1 and name_index.winner(called) is None:           # a tie: which one is meant is the user's to say
        return '\n\n'.join([f'🏷 **{text}** は {len(called)} つ: ' + ' · '.join(f'`/onto {c}`{why(b)}' for c, b, _ in called), _ledger(corpus)])
    if called:
        said = f'🏷 {text} → **{called[0][0]}**{why(called[0][1])}' + (
            ' · ほかに ' + ' · '.join(f'`/onto {c}`{why(b)}' for c, b, _ in called[1:]) if called[1:] else '')
        text = called[0][0]
    if not text:
        return '\n\n'.join([f'🧬 **{len(names)}** 概念 · 🤝 似ている組 **{len(corpus["similar"])}**', ' · '.join(names),
                            '例: `/onto ギター`（〇〇を〇〇たらしめるもの）· `/onto 撥弦 + フレット`（要素から逆引き）· `/guess`（当てっこ）',
                            _ledger(corpus)])
    if text not in corpus['concepts']:
        words = [w for w in re.split(r'\s*\+\s*|\s+', text) if w]
        known = set(otl.observed_elements(corpus))
        if all(w in known for w in words):
            found = otl.roundtrip_elements(corpus, words)
            matched = found['matched']
            head = f'🔁 **{" + ".join(found["query"])}** を全部もつもの: '
            if found['verdict'] == 'unique':
                return head + f'✅ **{matched[0]}** だけ → `/onto {matched[0]}`'
            more = otl.distinguishing_element(corpus, matched, words) if matched else None
            return '\n\n'.join(part for part in [
                head + (f'⚠️ {len(matched)} つ（{_few(matched, 8)}）' if matched else '🫥 台帳にない'),
                f'➕ 見分けるなら: `/onto {" + ".join(words)} + {more}`' if more else ''] if part)
        near = difflib.get_close_matches(text, names, n=3, cutoff=0.3) + difflib.get_close_matches(text, sorted(known), n=3, cutoff=0.6)
        return '\n\n'.join(part for part in [f'❓ 台帳にない: **{text}**', f'⌨️ もしかして: {" · ".join(f"`/onto {n}`" for n in near)}' if near else '',
                                             '`/onto` で台帳の一覧（要素は + でつなぐと逆引き）'] if part)
    result = otl.define_concepts(corpus, [text])['concepts'][text]
    if not result['elements_observed']:
        return f'### 🧬 {_concept_icon(name_index, text)}{text}\n\n⏸ 要素はまだ観測されていない（似たもの: {_few(result["similar"])}）'
    definition, differ = result['definition'], result['differentia']
    verdict = definition['roundtrip']['verdict']
    rows = [[f'🤝 {other}', _few(result['genus']['by_similar'][other]['common']), _few(differ['vs_similar'][other]['only_target'], 3),
             _few(differ['vs_similar'][other]['only_similar'], 3)] for other in result['similar'] if other in differ['vs_similar']]
    keys = ' · '.join('＋'.join(k) for k in differ['minimal_keys'][:5])
    return '\n\n'.join(part for part in [
        f'### 🧬 {_concept_icon(name_index, text)}{text}', said,
        f'📐 {_of(definition, "**")}'
        f'（🔁 逆引き {"✅ これだけ" if verdict == "unique" else "⚠️ " + _few(definition["roundtrip"]["matched"])}）',
        md.table(['似たもの', '🤝 共通', f'🆚 {text}だけ', '🆚 相手だけ'], rows).strip() if rows else '🤝 似たものはまだない',
        f'🔑 決め手（それだけで {text}）: {keys}' if keys else '',
        f'🧩 要素 {len(result["elements"])}: ' + ' · '.join(result['elements']),
        _ledger(corpus)] if part)


_YES, _NO, _SKIP = {'y', 'yes', 'はい', 'うん', 'o', '⭕'}, {'n', 'no', 'いいえ', 'ううん', 'x', '❌'}, {'?', '？', 'わからない', 'skip', 'パス'}


def guess_reply(text: str = '', index: dict | None = None, fetch=None) -> str:
    """Render a turn of OnTautoLogy's guessing game in Markdown."""
    answer, session = text.strip().lower(), _STATE['guess']
    if answer in ('stop', 'やめる'):
        _STATE['guess'] = None
        return WORDS['guess_stop']
    if session is None or answer in ('', 'new', 'again', 'もう一回'):
        _STATE['guess'] = None
        corpus = concepts(index, fetch)
        if not corpus.get('concepts'):
            return WORDS['onto_ledger_unreadable']
        try:
            game = otl.GuessGame(corpus, binary=True, confirm_name=True, lies=1)
        except ValueError:
            return WORDS['guess_ledger_inconsistent']
        if not game.candidates:
            return WORDS['guess_no_observed']
        _STATE['guess'] = game, corpus
        intro = f'🎯 台帳の {len(game.candidates)} 個から思い浮かべて（{_few(game.candidates, 6)}）。はい＝`y`・いいえ＝`n`・わからない＝`?`'
    else:
        game, corpus = session
        if answer in _YES | _NO | _SKIP:
            value = None if answer in _SKIP else answer in _YES
            _, question = game.question
            game.answer(value)
            mark = {True: '⭕', False: '❌', None: '❔'}[value]
            intro = f'{mark} {question}'
        else:
            intro = WORDS['guess_answer_hint']
    name_index = otl.ConceptNames(corpus)
    if game.question is not None:
        kind, question = game.question
        prompt = (f'候補は **{_concept_icon(name_index, question)}{question}**。思い浮かべたものと同じ？' if kind == 'name'
                  else f'『**{question}**』？（のこり {len(game.candidates)}）')
        return '\n\n'.join([intro, f'❓ Q{len(game.log) + 1}: {prompt}', WORDS['guess_keys']])

    _STATE['guess'] = None
    if game.guess is not None:
        name = game.guess
        return '\n\n'.join([intro, f'🎯 それは **{_concept_icon(name_index, name)}{name}**！ {len(game.log)} 問で',
                            f'🧬 `/onto {name}` で、何が {name} を {name} にしているか'])
    if game.log and game.log[-1].get('identity'):
        result = WORDS['guess_unconfirmed']
    elif len(game.candidates) > 1:
        result = f'🤷 見分けられない: {_few(game.candidates, 6)}'
    else:
        result = WORDS['guess_not_guessed']
    return f'{intro}\n\n{result}'


# ── 🧷 /olnm: OneLaunchNumerousModules (olnm.py), the terminal's one-liners, run here as far as a browser can ─────────────

def _olnm_like(olnm, word: str) -> list[str]:
    """olnm's closest names (it prints them too; that print is not the reply)."""
    with _quiet(), contextlib.redirect_stdout(io.StringIO()):
        return olnm.like(word) if word else []


def olnm_reply(text: str, index: dict | None = None) -> str:
    """🧷 olnm.py itself: list, search, read and "maybe you meant" its one-liners, and its quote-free calculator. Running a
    one-liner needs a shell, so that stays in the terminal (the reply says how to get olnm there)."""
    import olnm
    index = _STATE['index'] if index is None else index
    argv = text.split()
    commit = ((index or {}).get('commits') or {}).get('OneLaunchNumerousModules', 'HEAD')
    url = cli_args.github_links(f'{OWNER}/OneLaunchNumerousModules', ref=commit, path='olnm.py')['raw']
    install = _code(f'curl -fsSL {url} -o ~/.olnm.py'
                    " && echo 'eval \"$(python3 ~/.olnm.py init)\"' >> ~/.bashrc", 'sh')
    if not argv or argv == ['ls']:
        counts = {}
        for entry in olnm.entries():
            counts[entry['section']] = counts.get(entry['section'], 0) + 1
        return '\n\n'.join([f'🧷 **OLNM**: 端末の bash/zsh で使うワンライナー **{sum(counts.values())}** 本（olnm.py 1 ファイル）',
                            ' · '.join(f'`{s}` {n}' for s, n in counts.items()),
                            '例: `/olnm ls git` · `/olnm grep json` · `/olnm like uvtets` · `/olnm show gp` · `/olnm calc 6 mul 7`',
                            '⬇️ 端末に入れる', install])
    sub, rest = argv[0], argv[1:]
    if sub == 'calc':
        words = getattr(olnm, '_CALC_WORDS', {})
        expression = ' '.join(words.get(w, w) for w in rest)
        try:
            return f'🧮 `{" ".join(rest)}` = **{olnm.calc(expression)}**'
        except (SyntaxError, ValueError, ZeroDivisionError, OverflowError) as exc:
            return f'🧮 ⚠️ {type(exc).__name__}: {exc}（数と + - * / ** % と mul div pow lpar rpar）'
    if sub not in ('ls', 'grep', 'like', 'show', 'sections', 'net'):
        named = [w for w in argv if w in olnm.names()]
        if named:                                       # a one-liner's own name (alone, or after run): read it
            sub, rest = 'show', named[:1]
        else:
            near = _olnm_like(olnm, sub)
            return '\n\n'.join(part for part in [f'▶️ `olnm {sub}` は端末で（ブラウザでは探す・読む・電卓まで）',
                                                 f'⌨️ もしかして: {" · ".join(f"`/olnm show {n}`" for n in near[:4])}' if near else '',
                                                 install] if part)
    if sub == 'show' and rest and rest[0] not in olnm.names():
        near = _olnm_like(olnm, rest[0])
        return f'❓ そのワンライナーはない: `{rest[0]}`' + (f'\n\n⌨️ もしかして: {" · ".join(f"`/olnm show {n}`" for n in near[:4])}' if near else '')
    with _quiet() as err, contextlib.redirect_stdout(io.StringIO()) as out:
        try:
            olnm.main([sub, *rest])
        except SystemExit:
            pass
    shown = out.getvalue().strip() or (err.getvalue().strip().splitlines() or ['（なし）'])[-1]
    tail = f'▶️ 端末で `{rest[0]}`（olnm を入れたシェル）' if sub == 'show' else ''
    return '\n\n'.join(part for part in [f'🧷 `olnm {" ".join([sub, *rest])}`', _code(shown, 'sh' if sub == 'show' else 'text'), tail] if part)


def _saved_error_guide():
    """♻️ The SHA-checked, prebuilt CCCC asset; never embed or run an embedding model here."""
    meta = ((_STATE.get('index') or {}).get('error_guide') or {})
    if not isinstance(meta, dict) or meta.get('path') != 'error-guide.json':
        return None
    wanted = meta.get('sha256')
    if not isinstance(wanted, str) or not re.fullmatch(r'[0-9a-f]{64}', wanted):
        raise ValueError('error-guide SHA-256 is missing')
    key = (wanted, _STATE['base'])
    if _STATE['error_guide_key'] == key:
        return _STATE['error_guide']
    reader = _STATE.get('fetch') or _fetch
    serialized = reader(_STATE['base'] + 'error-guide.json')
    if not isinstance(serialized, str) or len(serialized.encode('utf-8')) > (512 << 10):
        raise ValueError('error-guide response is invalid or oversized')
    if hashlib.sha256(serialized.encode('utf-8')).hexdigest() != wanted:
        raise ValueError('error-guide SHA-256 mismatch')
    guide = json.loads(serialized)
    if guide.get('schema') != 'error-guide/1' or guide.get('index', {}).get('schema') != 'kg-vectors/1':
        raise ValueError('error-guide schema mismatch')
    _STATE['error_guide'], _STATE['error_guide_key'] = guide, key
    return guide


def guide_reply(text: str) -> str:
    """🧭 Partial-word lookup, advice, and links to observed CI cases; hypotheses remain suggestions."""
    if not text.strip():
        return WORDS['guide_usage']
    try:
        graph = _saved_error_guide()
        if graph is None:
            return WORDS['guide_unpublished']
        from errlib import guide as guide_api
        hits = guide_api.explain(text[:4000], graph)
        return WORDS['guide_heading'] + '\n\n' + guide_api.markdown(hits)
    except (OSError, ImportError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return WORDS['guide_unavailable'].format(error=type(exc).__name__)


def triage_reply(text: str) -> str:
    """🧯 Err-o-RoadRunner's triage on a pasted log: JUnit XML, a GitHub Actions log or stderr (a traceback, a Node stack, …).

    Its facts about the machine that runs it (Python, environment, node / gh, lock files) would describe this page, not the
    failure, so they are left out. The lines are kept for /ask, which may explain them — as a guess, beside the facts. A JUnit
    report also points to the chat's test report input (#chat), which compares it with the previous run."""
    from errlib import triage
    text = text.strip('\n')
    if not text.strip():
        return WORDS['triage_usage']
    junit, path = [], Path(tempfile.gettempdir()) / 'junit.xml'
    if text.lstrip().startswith(('<?xml', '<testsuite')):
        path.write_text(text.strip(), encoding='utf-8')
        junit = [str(path)]
    actions = text if re.search(r'^(\S+Z )?##\[(error|group)\]', text, re.M) else None
    runtime, triage.collect_runtime_facts = triage.collect_runtime_facts, lambda report, root: None
    try:
        report = triage.triage(exit_code=None, stderr_text=None if junit or actions else text, log_text=None,
                               actions_log_text=actions, junit_paths=junit, project_root=None)
    finally:
        triage.collect_runtime_facts = runtime
    tidy = lambda lines: [line.replace(f' ({path})', '') for line in lines if line.rpartition(': ')[2] != 'exit code']   # 📋 no exit code, no file
    _STATE['triage'] = [line for line in tidy(report.lines()) if not line.startswith('NOT FOUND')]   # 🤖 for /ask: facts and hints
    groups = [('✅ FOUND', tidy(report.found)), ('❔ NOT FOUND', tidy(report.not_found)), ('💡 HINT', tidy(report.hints))]
    out = [WORDS['triage_heading']] + [f'**{label}**\n\n' + md.bullet_list(lines).strip() for label, lines in groups if lines]
    if junit:
        out.append(WORDS['triage_compare'])
    advice = guide_reply(text)
    if not advice.startswith('⏸'):
        out.append(advice)
    return '\n\n'.join(out + [WORDS['triage_ask_hint']])


def abbr(name: str) -> str:
    """The capitals of a CamelCase name, as the fleet shortens them (OnTautoLogy → OTL, PySaiyanWeBoo → PSWB); '' below two."""
    caps = re.sub(r'[^A-Z]', '', name)
    return caps if len(caps) >= 2 else ''


def _said(word: str, text: str) -> bool:
    """``word`` in ``text``: as a whole word when it is ASCII (AI is not in MAIN), anywhere when it is not (中日 in 中日の本拠地)."""
    if re.fullmatch(r'[\x00-\x7f]+', word):
        return re.search(rf'(?<![A-Za-z0-9]){re.escape(word)}(?![A-Za-z0-9])', text, re.I) is not None
    return word.casefold() in text.casefold()


def grounding(question: str, index: dict | None = None, fetch=None, *, repos: int = 3, ideas: int = 3) -> dict:
    """🤖 What /ask gives the model to stand on (the context is 2048 tokens, so a few lines): the repositories the question names
    (by name or capitals), whose summary has its words or whose recorded files it finds, with their README summary; the ledger's
    concepts it names (or their 🏷 aliases), each as genus + differentia; and those files."""
    index = (_STATE['index'] if index is None else index) or {}
    words = re.findall(r'[A-Za-z][A-Za-z0-9_.@-]{2,}', question)
    kind = 'onto' if re.search(r'onto|オントロジー|概念', question, re.I) else None
    hits = [(name, path) for word in (words if words else [''] if kind else [])
            for name, path, _ in find(index, [word] if word else [], None, kind)[:6]]
    hits = list(dict.fromkeys(hits))[:12]
    summaries = index.get('repos') or {}
    score = {name: 3 * (_said(name, question) or bool(abbr(name) and _said(abbr(name), question)))
             + sum(w.casefold() in summary.casefold() for w in words) + sum(n == name for n, _ in hits)
             for name, summary in summaries.items()}
    near = sorted((n for n in score if score[n]), key=lambda n: (-score[n], n))[:repos]
    corpus = concepts(index, fetch)
    named, asked = {}, question.replace('\ufe0f', '')            # concept → where the question first names it
    name_index = otl.ConceptNames(corpus)
    for alias, called in name_index.claims.items():
        for concept, _, _ in called:                                  # one letter only when it is the name or a symbol (🐯, not 中)
            if (len(alias) > 1 or alias == name_index.key(concept) or unicodedata.category(alias)[0] == 'S') and _said(alias, asked):
                named[concept] = min(named.get(concept, len(asked)), asked.casefold().find(alias))
    defined = []
    for concept in sorted(named, key=named.get)[:ideas]:
        result = otl.define_concepts(corpus, [concept])['concepts'][concept]
        if result['elements_observed']:
            definition = result['definition']
            defined.append(f'{_concept_icon(name_index, concept)}{concept}: {_of(definition)}'
                           + (f'（似たもの: {_few(result["similar"], 3)}）' if result['similar'] else ''))
    return {'repos': [f'{n}{f"（{abbr(n)}）" if abbr(n) else ""}: {summaries[n]}' for n in near], 'concepts': defined,
            'files': [f'{n}/{p}' for n, p in hits], 'names': sorted(summaries or index.get('commits', {}), key=str.casefold)}


def _ask_question(text: str) -> str:
    return re.sub(r'^/ask\s*', '', text.strip(), flags=re.I) or 'こんにちは'


def ask_nli_hypotheses(text: str, fetch=None) -> str:
    """Request local inference only after keyword routing returned an empty list."""
    if not _lab(fetch):
        return 'null'
    return json.dumps(_shared_session(fetch=fetch).nli_hypotheses(_ask_question(text)), ensure_ascii=False)


def ask_messages(text: str, index: dict | None = None, fetch=None, place=None, nli_scores=None, trace: bool = True) -> str:
    """🤖 The chat messages /ask sends to the model (JSON): who it is, the commands, what ``grounding`` finds for the question and
    the last 🧯 triage. A new question starts a new 🔧 trail (``ask_call``) and asks ⚖️ Jev which tools to offer (``ask_route``).
    ``trace=False`` (🔥 the page reading an /ask's start ahead) leaves the trail, the route and the 🧾 trace as they were."""
    question = _ask_question(text)
    found, here = grounding(question, index, fetch), _place(place)
    if trace:
        _STATE['calls'] = []
    scores = json.loads(nli_scores) if nli_scores else None
    route = ask_route(question, fetch, nli_scores=scores, trace=trace)
    offered = route['offered']
    report = _STATE['test_report'] if 'test_results' in route['cued'] else None
    lines = lambda title, rows: f'\n{title}:\n' + '\n'.join(f'- {row}' for row in rows) if rows else ''
    system = ('あなたは myon-bioinformatics のポートフォリオにある横断チャットの案内役。日本語で、短く、Markdown で答える。'
              '下の資料にあることを根拠にし、分からないことは分からないと言う。索引にない情報の有無は断定しない。道具はコマンドで: '
              + ' '.join(f'/{n}' for n in COMMANDS if n != 'ask') + '（概念は /onto 名前、ファイルは /show リポジトリ/パス）。'
              + ('\nいま横で開いている道具（「これ」「この道具」はこれのこと）: ' + ' '.join([str(here['title']), *map(str, here.get('about', []))])
                 + ''.join('\n- 見出し: ' + str(label) for label, _ in here.get('sections', [])[:8]) if here.get('title') else '')
              + ('\nリポジトリ: ' + ', '.join(found['names']) if found['names'] else '')
              + lines('関係しそうなリポジトリ（README の要約）', found['repos'])
              + lines('台帳の概念（OnTautoLogy）', found['concepts'])
              + ('\n記録にあるファイル: ' + ', '.join(found['files']) if found['files'] else '')
              + ('\n資料が足りなければ道具（' + '・'.join(offered) + '）を呼んでよい。道具の結果は事実として使う。' if offered else '')
              + ('\n共有済みテスト結果: 失敗・エラー ' + str(report['failure_count']) + '件、共有された失敗名 '
                 + str(len(report['failures'])) + '件。原文・例外メッセージ・スタックは未共有。原因は断定せず、必要な証拠を尋ねる。'
                 + (' 名前と集計は test_results で確認できる。' if 'test_results' in offered else '') if report is not None else '')
              + ('\n直前の 🧯 triage（FOUND は事実、HINT は推測。説明は推測として書く）:\n' + '\n'.join(_STATE['triage'][:16])
                 if _STATE['triage'] and report is None else ''))
    return json.dumps([{'role': 'system', 'content': system}, {'role': 'user', 'content': question}], ensure_ascii=False)


def ask_route(question: str, fetch=None, *, nli_scores=None, trace: bool = True) -> dict:
    """⚖️ Jev (the lab's keyword router, ``decide_route``) on the question: which of the server's tools /ask offers — one family's
    when it is confident, none when it is confident no tool is needed, else every tool. A keyless API whose ``cues`` (the lab's
    ``keyless.TOOLS``) the question names joins them, and alone stands in for none or every tool (Jev has no family for it). The
    decision joins the 🧾 trace."""
    session = _shared_session(fetch=fetch)
    row = session.decide(question, nli_scores=nli_scores if session.backend is not None else None, trace=trace)
    if trace:
        _STATE['route'] = row
    return row


def ask_tools(index: dict | None = None, fetch=None) -> str:
    """The offered tools from the shared session as OpenAI-style JSON tools for wllama."""
    return json.dumps(_shared_session(index, fetch).openai_tools(), ensure_ascii=False)


def ask_call(name: str, arguments, index: dict | None = None, fetch=None) -> str:
    """One model tool call through the shared offered-tool, call-budget and argument checks."""
    return json.dumps(_shared_session(index, fetch).call(name, arguments), ensure_ascii=False)


def ask_html(output: str, tokens: int, seconds: float, *, threads: int = 1, webgpu: bool = False, nli_failed: bool = False) -> str:
    """🤖 The model's answer as HTML: ⚖️ the tools Jev offered, the 🔧 calls the model made (✅ ran, ❌ refused), its reasoning (if
    it wrote any) quoted as 💭, the answer, what produced it and how fast."""
    parts = md.split_reasoning(output)
    thought = '\n'.join(parts['reasoning']).strip()
    route = _STATE['route'] or {}
    judge = 'NLI' if route.get('prob_source') == 'nli' else 'Jev'
    trail = (f'⚖️ {judge} {route.get("tool_family") if not route.get("fallback_reason") else "⏸ " + route["fallback_reason"]} → '
             + (' · '.join(f'`{t}`' for t in route['offered']) or '道具なし') + '  \n' if route else '')
    if nli_failed:
        trail += '⚠️ 判定モデルを使えなかったため、通常の道具選択で続けました。  \n'
    trail += ''.join(f'🔧 {"✅" if c["ok"] else "❌"} `{c["call"]}`  \n' for c in _STATE['calls'])
    answer = (trail + '\n' if trail else '') + ('> 💭 ' + thought.replace('\n', '\n> ') + '\n\n' if thought else '') + (parts['answer'].strip() or '…')
    speed = f'{tokens / seconds:.1f} tok/s' if seconds > 0 else ''
    where = '⚡ WebGPU' if webgpu else f'🧮 CPU 🧵{threads}'
    model = RUNTIME['model'].rsplit('/', 1)[-1]
    return md.markdown_to_html(answer + f'\n\n---\n\n🤖 {model} · {where} · {tokens} tokens · {speed}')


def _split_command(text: str) -> tuple[str, str]:
    head, rest = (re.split(r'\s', text[1:], maxsplit=1) + [''])[:2]
    return head, rest


def respond(text: str, *, index: dict | None = None, fetch=None, place=None) -> str:
    """💬 One reply in Markdown for one message (``place``: what the page has open beside the chat, ``_place``)."""
    index = _STATE['index'] if index is None else index
    _place(place)
    text = (text or '').strip()
    if not text.startswith('/'):
        if _STATE['guess'] and text.lower() in _YES | _NO | _SKIP | {'stop', 'やめる'}:   # 🎯 a game is on: y / n / ? answer it
            return guess_reply(text, index, fetch)
        if re.search(r'(?i)\b(?:[a-z_]+(?:Error|Exception)|No module named|cannot import name)\b|モジュールが見つからない', text):
            answer = guide_reply(text)
            if not answer.startswith('⏸'):
                return answer
        return chat_reply(text, index)
    head, rest = _split_command(text)
    name = head.lower()
    args, problem = _parse([name, *(rest.split() if name == 'find' else [])])
    if args is None:
        return '\n\n'.join(part for part in [f'❓ `/{head}`: {problem}', _maybe(problem), '`/help` で一覧'] if part)
    if name == 'help':
        return help_reply()
    if name == 'here':
        return here_reply()
    if name == 'find':
        return find_reply(index, args.words, args.repo, args.kind)
    if name == 'show':
        return show_reply(index, rest, fetch)
    if name == 'mcp':
        return mcp_reply(rest, index, fetch)
    if name == 'onto':
        return onto_reply(rest, index, fetch)
    if name == 'guess':
        return guess_reply(rest, index, fetch)
    if name == 'olnm':
        return olnm_reply(rest, index)
    if name == 'compress':
        return compress_reply(rest, fetch, commit=(index or {}).get('commits', {}).get('TalkCompress'))
    if name == 'test-results':
        return test_results_reply(rest)
    if name == 'triage':
        return triage_reply(text.strip()[len('/triage'):])
    if name == 'guide':
        return guide_reply(rest)
    if name == 'ask':                                   # the page answers it with wllama; here there is no model
        return '🤖 `/ask` はチャットのページで、ブラウザの中の llama.cpp（wllama）が答える'
    return {'md': md_reply, 'table': table_reply, 'ascii': ascii_reply, 'box': box_reply, 'flow': flow_reply}[name](rest)


def _maybe(problem: str) -> str:
    """⌨️ The parser's suggestion as what to type: a command, an option, or an option with the choice it meant."""
    found = re.search(r"(?:maybe you meant|did you mean) '([^']+)'", problem)
    if not found:
        return ''
    option = re.match(r'argument (--[a-z-]+):', problem)
    hint = found.group(1)
    typed = hint if hint.startswith('-') else f'{option.group(1)} {hint}' if option else f'/{hint}'
    return f'⌨️ もしかして `{typed}`'


def reply_html(text: str, **kwargs) -> str:
    """💬 One reply as HTML (markdown.py's renderer, raw HTML escaped)."""
    message = (text or '').strip()
    if message.startswith('/'):
        head, rest = _split_command(message)
        if head.lower() == 'box':
            _place(kwargs.get('place'))
            return aa.box_html(_box_text(rest))
    return md.markdown_to_html(respond(text, **kwargs))


def main(argv=None) -> int:
    cli = cli_args.make_parser(description='💬 one reply (Markdown) per message, as in the chat page')
    cli.add_argument('message', nargs='+', help='the message, e.g. "/flow a > b"')
    cli.add_argument('--index', type=Path, help='a recorded media/chat/index.json (for /find, /show, /mcp)')
    cli.add_argument('--talkcompress', type=Path, help='a TalkCompress checkout (for /compress)')
    cli.add_argument('--lab', type=Path, help='a MAKIMONO checkout (for /mcp and the tools of /ask)')
    cli.add_argument('--html', action='store_true', help='print the HTML the page shows')
    args = cli.parse_args(argv)
    if args.talkcompress:
        sys.path[:0] = [str(args.talkcompress), str(args.talkcompress / 'ShorthandSessionEdge')]
    if args.lab:
        sys.path.insert(0, str(args.lab))
    index = json.loads(args.index.read_text(encoding='utf-8')) if args.index else None
    text = ' '.join(args.message)
    print(reply_html(text, index=index) if args.html else respond(text, index=index))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
