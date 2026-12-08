"""Read-only Portfolio dashboard: one recorded source and declarative table views.

The parent owns observations and verdicts. PSWB owns tables, tabs, filters and
scrolling. This module only selects public scalar fields from the published
snapshot; adding a table never requires another renderer or GitHub collector.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'https://myon-bioinformatics.github.io/myon-bioinformatics/unified-data.json'
RECORD = 'media/operations/dashboard.json'
MAX_BYTES = 64 * 1024 * 1024
# (id, label, path in provider snapshot, (provider key, column title), ...)
DATASETS = (
    ('integrations', '🔀 統合監査', ('integrations',), (
        ('repository', 'リポジトリ'), ('open_prs', 'open PR'),
        ('branch', '既定ブランチ'), ('head_sha', 'SHA'), ('ci', 'CI'),
        ('checked_at', '観測時刻'), ('next', '次の確認'))),
    ('counts', '📦 リポジトリ', ('counts',), (
        ('repository', 'リポジトリ'), ('pull_requests', 'open PR'),
        ('issues', '純Issue'), ('open_issues_count', '合算'),
        ('complete', '取得完了'), ('fresh', '今回の観測'), ('checked', '観測時刻'))),
    ('runs', '🔁 CI', ('main_workflows', 'runs'), (
        ('repository', 'リポジトリ'), ('name', 'Workflow'), ('run_id', 'Run ID'),
        ('attempt', 'Attempt'), ('status', '状態'), ('conclusion', '結果'),
        ('current_main', '現main SHA'), ('head_sha', '実行SHA'),
        ('checked', '観測時刻'), ('url', '証跡'))),
    ('pins', '📌 固定SHA', ('pins',), (
        ('repository', '利用側'), ('destination', '配置先'),
        ('source_repository', '提供元'), ('commit', '固定SHA'),
        ('main_sha', '比較main'), ('freshness', '比較結果'),
        ('compatibility', '互換性'))),
    ('records', '📋 PR / Issue', ('records',), (
        ('repository', 'リポジトリ'), ('kind', '種類'), ('number', '番号'),
        ('title', '件名'), ('github_state', '観測状態'),
        ('inventory_absent', '今回一覧に不在'), ('head_sha', '観測SHA'),
        ('metadata_checked', '観測時刻'), ('url', '証跡'))),
)


def project(raw: bytes) -> dict:
    """Project the exact source bytes; absent datasets remain absent, not empty."""
    if len(raw) > MAX_BYTES:
        raise ValueError('audit snapshot too large')
    document = json.loads(raw)
    if (not isinstance(document, dict) or document.get('schema') != 'integrated-operations/1'
            or not isinstance(document.get('built_at'), str) or not document['built_at']
            or not isinstance(document.get('coverage'), str)):
        raise ValueError('invalid audit snapshot')
    datasets = {}
    for key, _, path, columns in DATASETS:
        rows = document
        for part in path:
            if rows is None:
                break
            if not isinstance(rows, dict):
                raise ValueError(f'invalid audit path: {key}')
            rows = rows.get(part)
        if rows is None:
            datasets[key] = None
            continue
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError(f'invalid audit rows: {key}')
        projected = [[row.get(field) for field, _ in columns] for row in rows]
        if any(type(value) not in (str, int, float, bool, type(None))
               for row in projected for value in row):
            raise ValueError(f'invalid audit cell: {key}')
        datasets[key] = projected
    return {'schema': 'portfolio-operations/1', 'source': SOURCE,
            'source_sha256': hashlib.sha256(raw).hexdigest(),
            'built_at': document['built_at'], 'coverage': document['coverage'],
            'datasets': datasets}


def record(output: Path, *, opener=urlopen) -> list[str]:
    """Existing card recording job; a failed refresh cannot reuse a stale copy."""
    target = output / RECORD
    target.unlink(missing_ok=True)
    with opener(SOURCE, timeout=30) as response:
        raw = response.read(MAX_BYTES + 1)
    data = project(raw)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    return [f"🧭 統合運用: {data['built_at']} / {data['source_sha256']}"]


def _cell(field, value):
    if field == 'url' and isinstance(value, str):
        url = urlsplit(value)
        if url.scheme == 'https' and url.netloc == 'github.com':
            return {'text': 'GitHub', 'href': value}
    if isinstance(value, bool):
        return 'はい' if value else 'いいえ'
    return value


def _table(ui, key, label, columns, rows):
    if rows is None:
        return ui.notice_html('このデータセットは未取得です。', tone='warn')
    identity = f'operations-{key}'
    if not rows:
        return ui.notice_html('観測済みの行: 0件。監査対象全体の完了を意味しません。')
    body = ui.stat_tiles((('観測行数', len(rows)),))
    body += ui.filter_input(identity, id=identity + '-filter', label='検索', count_id=identity + '-count')
    body += f' <output id="{identity}-count"></output>'
    table = ui.table(tuple(title for _, title in columns),
                     [tuple(_cell(field, value) for (field, _), value in zip(columns, row, strict=True))
                      for row in rows],
                     id=identity, missing='未取得',
                     row_ids=tuple(f'{identity}-{i}' for i in range(len(rows))))
    return ui.records_board(body + ui.scroll_html(table, label=label, kind='table'),
                            id=identity + '-board')


def panel(ui, output: Path) -> str:
    """Build only the existing #operations view; never fetch during tests/render."""
    import markdown

    target = output / RECORD
    data = json.loads(target.read_text(encoding='utf-8')) if target.is_file() else None
    if data is not None and data.get('schema') != 'portfolio-operations/1':
        raise ValueError('invalid dashboard recording')
    heading = ui.page_heading('🧭 統合運用', lead='公開済みの観測を切り替えて確認するダッシュボード')
    if data is None:
        heading += ui.notice_html('このビルドでは監査データを取得していません。', tone='warn',
                                  href=SOURCE, link_label='提供元の原本')
    else:
        heading += ui.stat_tiles((('観測時刻', data['built_at']),))
        heading += ui.notice_html(data['coverage'] + ' / 原本 SHA-256: ' + data['source_sha256'],
                                  href=SOURCE, link_label='提供元の原本')
    views = [(label, _table(ui, key, label, columns,
                            data['datasets'][key] if data is not None else None))
             for key, label, _, columns in DATASETS]
    guide = (ROOT / 'docs/operations.md').read_text(encoding='utf-8')
    views.append(('📖 実行手順', markdown.markdown_to_html(guide)))
    body = '<main class="ui-page">' + heading + ui.tabs_html(views, id='operations-datasets') + '</main>'
    return ui.render_document(title='🧭 統合運用', trusted_html=body, css=ui.bundled_css(),
                              scripts=ui.shared_scripts('./vendor/pswb', names=('records.js',)))
