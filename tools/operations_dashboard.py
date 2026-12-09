"""Read-only Portfolio dashboard: one recorded source and declarative table views.

The parent owns observations and verdicts. PSWB owns tables, tabs, filters and
scrolling. This module projects published observations without recalculating
verdicts; adding a table never requires another renderer or GitHub collector.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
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
        ('checked', '観測時刻'), ('jobs_complete', 'job取得完了'), ('jobs_error', 'job取得エラー'),
        ('url', '証跡'), ('corpus_ref', '提供元の失敗証跡照合'))),
    ('run-jobs', '🧪 main CIのjob証跡', ('main_workflows', 'runs'), (
        ('repository', 'リポジトリ'), ('run_id', 'Run ID'), ('attempt', 'Attempt'),
        ('head_sha', 'Run SHA'), ('current_main', '現main SHA'), ('id', 'Job ID'),
        ('name', 'Job'), ('conclusion', '結果'), ('failed_steps', '失敗step'), ('url', '証跡'))),
    ('record-events', '📋 PR / Issueのイベント証跡', ('records',), (
        ('repository', 'リポジトリ'), ('record_id', '観測ID'), ('type', '種類'),
        ('name', '名称'), ('run_id', 'Run ID'), ('attempt', 'Attempt'), ('job_id', 'Job ID'),
        ('head_sha', '実行SHA'), ('review_sha', 'レビューSHA'),
        ('historical', '過去の記録'), ('status', '状態'), ('conclusion', '結果'),
        ('at', '時刻'), ('corpus_ref', '提供元の失敗証跡照合'), ('url', '証跡'))),
    ('failure-cases', '🧯 失敗コーパス（保存済み）', ('ci_failure_evidence',), (
        ('repository', 'リポジトリ'), ('run_id', 'Run ID'), ('run_key', '照合キー'),
        ('id', 'Case ID'), ('name', 'ケース'), ('attempt', 'Attempt'),
        ('head_sha', '実行SHA'), ('historical', '過去の記録'), ('assessment', '保存済み判定'),
        ('findings', 'ONTO指摘'), ('junit_url', 'JUnit'), ('triage_url', 'トリアージ'),
        ('ledger_url', '取得不能台帳'), ('source_sha', 'コーパスSHA'), ('url', 'Actions'))),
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
    ('dependency-order', '🔗 依存順序', ('plan',), (
        ('order', '順序'), ('id', '対象'), ('prerequisites', '前提'), ('waiting', '統合待ち'))),
    ('dependency-blocked', '⚠️ ブロックされた対象', ('plan',), (
        ('id', '対象'), ('missing', '欠損参照'), ('prerequisites', '前提'), ('cycle', '循環経路（全体）'))),
    ('inspections', '📦 公開Artifact検査', ('pages_inspections',), (
        ('repository', 'リポジトリ'), ('status', '検査報告'), ('head_sha', '対象SHA'),
        ('current_main', '現main SHA'), ('workflow_status', 'CI'), ('browser_status', '公開後ブラウザ'),
        ('report_url', '報告Artifact'), ('url', 'Actions'))),
    ('artifact-sites', '📦 Pagesリンク検証の対象', ('pages_links', 'sites'), (
        ('repository', 'リポジトリ'), ('base_url', 'サイト'), ('status', '取得範囲'),
        ('file_count', 'ファイル数'), ('html_count', 'HTML数'), ('head_sha', '対象SHA'),
        ('artifact_url', '証跡'))),
    ('links', '🔗 Pagesリンク検証', ('pages_links', 'findings'), (
        ('status', '判定'), ('source_url', '参照元'), ('target_url', '参照先'))),
    ('added', '➕ 前回公開から追加', ('comparison', 'added'), (
        ('id', '対象'), ('title', '件名'), ('url', '証跡'))),
    ('changed', '🆚 前回公開から変更', ('comparison', 'changed'), (
        ('id', '対象'), ('changes', '前回 / 今回'), ('url', '証跡'))),
    ('absent', '❔ 前回一覧に存在・今回不在', ('comparison', 'absent'), (
        ('id', '対象'), ('title', '件名'), ('url', '証跡'))),
    ('count-changes', '🔢 件数の変化', ('comparison', 'counts'), (
        ('repository', 'リポジトリ'), ('changes', '前回 / 今回'))),
    ('evidence-changes', '🧾 保存済み証跡との差分', ('changes',), (
        ('id', '対象'), ('change', '差分'), ('before', '前回'), ('after', '今回'))),
    ('weeks', '🗓️ 週次スナップショット', ('history', 'weeks'), (
        ('week', '週'), ('at', '観測時刻'))),
    ('operations', '▶️ プロジェクト別実行手順', ('operations',), (
        ('repo', 'リポジトリ'), ('title', '手順'), ('execution', '実行環境'), ('input', '入力'),
        ('output', '出力'), ('command', 'コマンド'), ('dep', '依存'), ('failure', '失敗時'),
        ('source_sha', '提供元SHA'), ('checked_at', '観測時刻'), ('guide_url', '詳細ガイド'))),
)

# The existing tabs component supports at most eight tabs. Related datasets
# share a tab but keep separate filters and row counts.
GROUPS = (
    ('🔀 統合監査', ('integrations',)),
    ('📦 リポジトリ', ('counts',)),
    ('🔁 CI・失敗証跡', ('runs', 'run-jobs', 'failure-cases')),
    ('📌 固定SHA', ('pins',)),
    ('📋 PR / Issue', ('records', 'record-events')),
    ('🔗 依存・証跡', ('dependency-order', 'dependency-blocked', 'inspections', 'artifact-sites', 'links')),
    ('📝 履歴・差分', ('added', 'changed', 'absent', 'count-changes', 'evidence-changes', 'weeks')),
    ('📖 実行手順', ('operations',)),
)


def _lookup(document, path):
    value = document
    for part in path:
        if value is None:
            return None
        if not isinstance(value, dict):
            raise ValueError(f'invalid audit path: {path}')
        value = value.get(part)
    return value


def _plan_rows(plan, key):
    """Display the producer's order, blockers and edges without graph calculation."""
    if plan is None:
        return None
    if not isinstance(plan, dict):
        raise ValueError('invalid dependency plan')
    nodes = plan.get('order' if key == 'dependency-order' else 'blocked')
    if nodes is None:
        return None
    if not isinstance(nodes, list) or any(not isinstance(node, str) for node in nodes):
        raise ValueError('invalid dependency identities')
    return [{'id': node, 'order': i + 1, 'prerequisites': (plan.get('edges') or {}).get(node),
             'waiting': (plan.get('waiting') or {}).get(node),
             'missing': (plan.get('missing') or {}).get(node), 'cycle': plan.get('cycle')}
            for i, node in enumerate(nodes)]


def _children(rows, key, fields):
    """Flatten published child observations, retaining the parent's identity."""
    if rows is None:
        return None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f'invalid parent rows: {key}')
    # If some parent observations omit children, that coverage is unknown.
    # Parent rows (including their own coverage flags) remain visible separately.
    result = []
    observed = False
    for row in rows:
        children = row.get(key)
        if children is None:
            continue
        if not isinstance(children, list) or any(not isinstance(child, dict) for child in children):
            raise ValueError(f'invalid child rows: {key}')
        observed = True
        result.extend({**child, **{target: row.get(source) for target, source in fields}}
                      for child in children)
    return result if observed or not rows else None


def _failure_rows(corpus):
    """Display historical cases; exact matches are only the producer's references."""
    if corpus is None:
        return None
    if not isinstance(corpus, dict):
        raise ValueError('invalid failure corpus')
    if corpus.get('status') != 'available':
        return None
    runs = corpus.get('runs')
    if not isinstance(runs, dict) or any(not isinstance(run, dict) for run in runs.values()):
        raise ValueError('invalid failure corpus runs')
    rows = _children([dict(run, run_key=key, source_sha=corpus.get('source_sha'))
                      for key, run in runs.items()], 'cases',
                     tuple((field, field) for field in ('repository', 'run_id', 'run_key', 'source_sha', 'url')))
    if rows is None:
        return None
    for row in rows:
        links = row.get('links') or {}
        for role in ('junit', 'triage', 'ledger'):
            row[role + '_url'] = links.get(role)
    return rows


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
        rows = _lookup(document, path)
        if key in ('dependency-order', 'dependency-blocked'):
            rows = _plan_rows(rows, key)
        elif key == 'run-jobs':
            rows = _children(rows, 'jobs', tuple((field, field) for field in
                             ('repository', 'run_id', 'attempt', 'head_sha', 'current_main')))
        elif key == 'record-events':
            rows = _children(rows, 'events', (('repository', 'repository'), ('record_id', 'id')))
        elif key == 'failure-cases':
            rows = _failure_rows(rows)
        if path[0] == 'comparison' and _lookup(document, ('comparison', 'available')) is not True:
            rows = None
        if rows is None:
            datasets[key] = None
            continue
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError(f'invalid audit rows: {key}')
        projected = [[row.get(field) for field, _ in columns] for row in rows]
        datasets[key] = projected
    return {'schema': 'portfolio-operations/1', 'source': SOURCE,
            'source_sha256': hashlib.sha256(raw).hexdigest(),
            'built_at': document['built_at'], 'coverage': document['coverage'],
            'previous_at': _lookup(document, ('comparison', 'previous_at')),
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
    if (field == 'url' or field.endswith('_url')) and isinstance(value, str):
        if value.startswith('https://github.com/'):
            return {'text': 'GitHub', 'href': value}
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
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
        heading += '<p><a href="../' + RECORD + '" download>↓ 表のJSON</a></p>'
    tables = {key: (label, _table(ui, key, label, columns,
                                 data['datasets'][key] if data is not None else None))
              for key, label, _, columns in DATASETS}
    views = []
    for label, keys in GROUPS:
        content = ''
        if keys[0] == 'runs':
            content += ui.notice_html('jobは取得分のみ。失敗コーパスは保存済みの事実であり、現行CIの結論を変更しません。Run ID・Attempt・SHAの一致は提供元の corpus_ref / exact_cases で確認します。')
        elif keys[0] == 'dependency-order':
            content += ui.notice_html('提供元の順序案。承認・CIの成功を意味しません。')
        elif keys[0] == 'added':
            previous = data.get('previous_at') if data is not None else None
            content += ui.notice_html(f"比較元: {previous or '未取得'}。一覧からの不在をマージ・クローズとは判定しません。")
        elif keys[0] == 'operations':
            guide = (ROOT / 'docs/operations.md').read_text(encoding='utf-8')
            content += markdown.markdown_to_html(guide)
        content += ''.join(ui.page_heading(tables[key][0], level=2) + tables[key][1] for key in keys)
        views.append((label, content))
    body = '<main class="ui-page">' + heading + ui.tabs_html(views, id='operations-datasets') + '</main>'
    return ui.render_document(title='🧭 統合運用', trusted_html=body, css=ui.bundled_css(),
                              scripts=ui.shared_scripts('./vendor/pswb', names=('records.js',)))
