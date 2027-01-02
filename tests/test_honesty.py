"""🪞 scripts/honesty.py: a site measured from its files alone, and the manuscript that says what was found."""
import re
import gzip
import html

from scripts.cli_support import load_module, toon

honesty = load_module('honesty', 'scripts/honesty.py')


def write(*args, **given):
    """📜 The manuscript as the site asks for it: page parts written by Ironmate's TOON writer."""
    return honesty.manuscript(*args, dump=toon.dump_toon, **given)


def parts(text, kind):
    """🧱 Every ``kind`` page part the manuscript holds, read back by the TOON reader in the order written."""
    return [block for fence in re.findall(r'^```toon\n(blocks\[.*?)^```$', text, re.M | re.S)
            for block in toon.parse_toon(fence)['blocks'] if block['type'] == kind]

GOOD = ('<!doctype html><html lang="ja"><head><title>十文字以上のタイトルです</title>'
        '<meta name="description" content="' + '説' * 60 + '"><meta name="viewport" content="width=device-width">'
        '<link rel="canonical" href="https://example.test/"><meta property="og:title" content="t">'
        '<meta property="og:description" content="d"><meta property="og:image" content="i.png">'
        '<script type="application/ld+json">{}</script><style>a{color:red}</style></head>'
        '<body><h1>見出し</h1><img src="a.png" alt="絵"><script>let a = 1;</script><script src="x.js"></script></body></html>')
TRICKY = 'broken|pipe, "quoted": [x] {y} - #1 \\ `z`'     # what an issue title can hold
BARE = ('<html><head><title>短い</title></head><body><h1>a</h1><h1>b</h1><img src="a.png">'
        '<script>const text = "<h1>x</h1><img src=x>";</script><template><h1>c</h1><img src="b.png"></template></body></html>')


def test_measure_counts_what_the_files_say_and_nothing_else():
    files = {'index.html': GOOD.encode(), 'tools/index.html': BARE.encode(), 'robots.txt': b'User-agent: *\n',
             'assets/a.js': b'x' * 300, 'assets/b.js': b'y' * 200, 'LICENSE': b'mit'}
    report = honesty.measure(files)
    good, bare = report['pages']
    assert [page['path'] for page in report['pages']] == ['index.html', 'tools/index.html']
    assert all(check['ok'] for check in good['checks']) and [check['id'] for check in good['checks']] == [row[0] for row in honesty.PAGE_CHECKS]
    assert {check['id'] for check in bare['checks'] if check['ok']} == {'light'}          # every other check fails on the bare page
    assert good['bytes'] == len(GOOD.encode()) and good['gzip'] == len(gzip.compress(GOOD.encode(), mtime=0))
    assert good['script'] == len('let a = 1;') + len('{}') and good['style'] == len('a{color:red}') and (good['h1'], bare['h1']) == (1, 2)
    assert (bare['images'], bare['inert'], good['inert']) == (1, 2, 0)   # markup in a script is text; a template's is inert
    assert report['kinds'] == {'html': len(GOOD.encode()) + len(BARE.encode()), 'js': 500, 'txt': 14, '(なし)': 3}
    assert [(check['id'], check['ok']) for check in report['site']] == [('robots', True), ('sitemap', False)]
    assert (report['passed'], report['checked']) == (len(honesty.PAGE_CHECKS) + 1 + 1, 2 * len(honesty.PAGE_CHECKS) + 2)
    assert report['bytes'] == sum(len(data) for data in files.values())
    assert honesty.measure(files) == report                                              # the same files, the same report
    piece = {'tools/views/a.html': b'<h1>a</h1><img src="x.png">'}                          # 🧩 no <html>: a piece some page fetches
    with_piece = honesty.measure(files | piece)
    assert [page['path'] for page in with_piece['pages']] == ['index.html', 'tools/index.html']
    assert (with_piece['passed'], with_piece['checked']) == (report['passed'], report['checked'])
    assert with_piece['kinds']['html'] == report['kinds']['html'] + len(piece['tools/views/a.html'])
    assert honesty.stretch(GOOD)['h1'] == 1 and honesty.stretch(GOOD)['text'] == len('十文字以上のタイトルです見出し')
    long = '<h1>題</h1>' + '<h2>節</h2><p>本文</p>' * 12 + '<table>' + '<tr><td>行</td></tr>' * 40 + '</table>'
    counted = honesty.stretch(long + '<script>document.write("<h2>x</h2>")</script>')
    assert (counted['h2'], counted['p'], counted['tr'], counted['text']) == (12, 12, 40, len('題') + 12 * len('節本文') + 40)
    framed = honesty.stretch('<iframe srcdoc="&lt;h1&gt;枠&lt;/h1&gt;&lt;h2&gt;中&lt;/h2&gt;&lt;p&gt;本文&lt;/p&gt;"></iframe>')
    # 📏 what a page holds but does not show as it opens is its folded text, not its length; ``whole`` opens everything
    shut = ('<p>出</p><details><summary>題</summary><h2>中</h2><p>隠れた</p><details><summary>奥</summary></details></details>'
            '<details open><summary>開</summary><p>見</p></details><div hidden><img src="a.png"><div><h2>後</h2></div><p>で</p></div>'
            '<dialog><h2>窓</h2></dialog><template><h2>型</h2></template><details class="ui-nav-section" name="n"><summary>節</summary><h2>次</h2></details><p>末</p>')
    seen, whole = honesty.stretch(shut), honesty.stretch(shut, whole=True)
    assert (seen['h2'], seen['p'], seen['details'], seen['text'], seen['folded']) == (0, 3, 2, len('出題開見末'), len('中隠れた奥後で窓型節次'))
    assert (whole['h2'], whole['p'], whole['details'], whole['folded']) == (5, 5, 4, 0) and whole['text'] == seen['text'] + seen['folded']
    # An external fragment contributes to the whole-site weight, not to either text count of this view.
    deferred = '<p>出</p><details><summary>題</summary><p>隠</p><template data-src="views/kind.html"></template></details>'
    deferred += '<script>document.write("実行時本文")</script>'
    assert [honesty.stretch(deferred)[key] for key in ('text', 'folded')] == [2, 1]
    assert [honesty.stretch(deferred, whole=True)[key] for key in ('text', 'folded')] == [3, 0]
    piece = {'tools/views/kind.html': '<p>別ファイルの本文</p>'.encode()}
    assert honesty.measure(files | piece)['bytes'] == report['bytes'] + len(piece['tools/views/kind.html'])
    rooms = '<aside class="ui-sheet"><p>紙</p></aside><section data-room><p>一</p></section><section data-room><p>二</p></section><p>末</p>'
    assert [honesty.stretch(rooms, shut=('ui-sheet',), turns=('data-room',))[key] for key in ('p', 'text', 'folded')] == [2, 2, 2]
    assert honesty.reflect({**honesty.stretch('<p>a</p>'), 'whole': counted}) == '測った HTML 内の折りたたみ等を全部開くと、縦の長さの線に届く'
    assert (framed['iframe'], framed['h1'], framed['h2'], framed['p'], framed['text']) == (1, 1, 1, 1, len('枠中本文'))
    assert honesty.tall(counted) == ['見出し（h2・h3）が 12 以上', '表の行が 40 以上']
    assert '開くまで別ファイルを取る' in honesty.reflect({**counted, 'deferred': True})
    assert honesty.reflect({**honesty.stretch(GOOD), 'unbuilt': True}) == 'このビルドでは作っていない'
    assert honesty.reflect(honesty.stretch(GOOD)) == '測った範囲では、重さも縦の長さも線を越えていない'


def test_gain_ranks_kinds_by_how_much_one_character_became():
    rows = honesty.gain([('bar', 'x' * 10, 'y' * 1000), ('bar', 'x' * 10, 'y' * 3000), ('hints', 'x' * 100, 'y' * 150)])
    assert [(row['kind'], row['count'], row['source'], row['drawn'], row['times']) for row in rows] == [
        ('bar', 2, 20, 4000, 200.0), ('hints', 1, 100, 150, 1.5)]
    assert honesty.gain([]) == []


def test_manuscript_says_the_numbers_as_markdown_and_toon():
    report = honesty.measure({'index.html': GOOD.encode(), 'tools/index.html': BARE.encode()})
    gains = honesty.gain([('bar', 'x' * 10, 'y' * 1000), ('hints', 'x' * 100, 'y' * 150)])
    text = write(report, gains, ['app', 'xyz'], {'all': 17, 'manuscript': 1})
    assert text.startswith(f'## 🔎 点検 {report["passed"]}/{report["checked"]}\n')
    assert f'needle:\n  value: {report["passed"]}\n  lo: 0\n  hi: {report["checked"]}\n' in text
    ticks = [int(tick) for tick in re.search(r'  ticks\[\d+\]: ([\d,]+)\n', text)[1].split(',')]   # 🔢 #840: whole numbers, from 0 to the count
    assert ticks[0] == 0 and ticks[-1] == report['checked'] and ticks == sorted(set(ticks)) and 2 <= len(ticks) <= 5
    lists = [toon.parse_toon(fence)['checklist'] for fence in re.findall(r'```toon\n(checklist:.*?)\n```', text, re.S)]
    assert [one['title'] for one in lists] == ['index.html', 'tools/index.html', 'サイト全体']
    first, second = ({row['label']: row['state'] for row in one['sections'][0]['items']} for one in lists[:2])
    assert (first['h1 が 1 つ'], second['h1 が 1 つ']) == ('done', 'todo')
    assert '| `tools/index.html` | 0 KB | 0 KB | 0 KB | 0 KB | 2 |' in text                 # the two inert ones
    assert '  labels[2]: bar,hints\n  values[2]: 100,2\n' in text
    assert '道具 17 個のうち、原稿（Markdown＋TOON）だけで出来ているのは 1 個。残り 16 個は' in text
    assert parts(text, 'progress') == [{'type': 'progress', 'id': 'honesty-manuscript-tools', 'label': '原稿だけで出来ている道具',
                                        'value': 1, 'maximum': 17}]
    assert not parts(write(report, gains, [], {'all': 0, 'manuscript': 0}), 'progress')    # 📊 no bar without a maximum
    weight, saved = parts(text, 'stats')                                                # 🔢 the numbers are tiles, not a sentence
    assert weight['items'] == [['公開するファイルの合計', honesty._size(report['bytes'])],
                               ['このビルドでいちばん重いページ', honesty._size(len(GOOD.encode())), 'index.html']]
    assert saved['items'] == [['手引きの見本', 2, '個'], ['原稿', '110', '字'], ['HTML', '1,150', '字'], ['倍率', '約 10', '倍']]
    assert not parts(text, 'list')
    assert '単体では描けなかった種類: `app`・`xyz`。' in text
    assert '手引きの見本は、どれも単体で描けました。' in write(report, gains, [], {'all': 1, 'manuscript': 1})
    assert '周りがあって' not in text                                                    # no reason given, none said
    told = write(report, gains, [], {'all': 1, 'manuscript': 1}, context=[('xyz', '立体'), ('app', '印'), ('mesh', '立体')])
    assert ('- 手引きの見本のうち、周りがあって初めて描ける種類（単体では描けないのが仕様）:\n  - `xyz`・`mesh`: 立体。\n  - `app`: 印。\n'
            '- それ以外の見本は、どれも単体で描けました。\n') in told and '単体では描けなかった種類' not in told
    both = write(report, gains, ['bar'], {'all': 1, 'manuscript': 1}, context=[('app', '印')])
    assert '  - `app`: 印。\n- 手引きの見本のうち、単体では描けなかった種類: `bar`。\n' in both and 'どれも単体で' not in both
    assert text.count('```toon') == text.count('\n```\n') and text.endswith('\n')
    assert '| 種類 | 見本（個） | 原稿（字） | 出力（字） | 倍率（倍） |\n' in text and '見本以外' not in text          # ✍️ asked for only with ``used``
    counted = write(report, gains, [], {'all': 1, 'manuscript': 1}, used={'hints': 18})
    assert '| 種類 | 見本（個） | 原稿（字） | 出力（字） | 倍率（倍） | 見本以外（回） |\n| --- | ---: | ---: | ---: | ---: | ---: |\n' in counted
    assert '| `hints` | 1 | 100 | 150 | 1.5 | 18 |' in counted and '| `bar` | 1 | 10 | 1,000 | 100.0 | 0 |' in counted
    assert '## 🪞 サブページ' not in text and '## 📐 縦の長さ' not in text          # 🪞 asked for only with ``views``
    views = [{**honesty.stretch(GOOD), 'id': 'short', 'title': '短い画面'},
             {**honesty.stretch('<h1>題</h1>' + '<h2>節</h2><p>' + '文' * 4000 + '</p>'),
              'id': 'long', 'title': '長い|画面', 'deferred': True, 'partial': True}]
    noted = write(report, gains, [], {'all': 1, 'manuscript': 1}, views=views)
    assert '## 🪞 サブページ' in noted and '## 📐 縦の長さ' in noted
    assert 'HTML 内の隠れた本文（字）' in noted
    assert '別途読み込むファイルや実行時に生成する本文は、この表の集計には含めません。' in noted
    assert '| 短い画面 |' in noted and '| 長い\\|画面 |' in noted
    fold, = parts(noted, 'accordion')                                    # 🪗 closed: one row a screen; ⚠️ only where ``tall`` says so
    row, = fold['items']
    owned, = row['blocks']
    assert '反省すること' in row['text'] and 'open' not in row and owned['type'] == 'list' and not parts(noted, 'list')
    assert owned['items'] == [
        {'text': '短い画面', 'note': '測った範囲では、重さも縦の長さも線を越えていない'},
        {'icon': '⚠️', 'text': '長い|画面', 'note': '測った結果を入れる前の画面・開くまで別ファイルを取る・本文が 4,000 字以上'}]
    assert '| 長い\\|画面 | 12 KB | 1 | 1 | 0 | 0 | 4,002 | 0 |' in noted           # the counts are the table's; 📐 names the screens, longest first
    assert '⚠️ 開いた時に 1 画面（長い順）: 長い\\|画面。' in noted and '全部開く' not in noted
    folded = {**honesty.stretch('<p>短い</p>'), 'id': 'folded', 'title': '畳んだ画面', 'whole': views[1]}
    apart = write(report, gains, [], {'all': 1, 'manuscript': 1}, views=[folded])
    assert '開いた時に線に届く画面は、このビルドではありません。' in apart and '📖 測った HTML 内の折りたたみ等を全部開くと 1 画面（長い順）: 畳んだ画面。' in apart
    assert '同じ HTML 内を全部開いていちばん長いのは 畳んだ画面 です（見出し 1、段落 1、' in apart
    assert 'いちばん縦に長い画面は 長い\\|画面 です（見出し 1、段落 1、表の行 0、折りたたみ 0、本文 4,002 字）。' in noted
    wordy = write(report, gains, [], {'all': 1, 'manuscript': 1}, views=[{**views[1], 'title': '題' * 301}])
    assert not parts(wordy, 'list') and not parts(wordy, 'accordion')    # 📋 a row the part cannot hold whole is not cut short
    assert f'- ⚠️ {"題" * 301}: 測った結果を入れる前の画面・開くまで別ファイルを取る・本文が 4,000 字以上。' in wordy
    assert '## 🩹 既知の不具合' in text and '公開の観測 JSON がまだありません' in text
    observed = {'generatedAt': '2026-12-26T00:00:00Z',
                'totals': {'openIssues': 2, 'labeled': 1, 'openPulls': 1, 'staleIssues14': 1, 'staleIssues30': 0,
                           'stalePulls14': 0, 'stalePulls30': 0, 'ciFailed': 1, 'ciSampled': 4},
                'repos': [{'name': 'Aoi', 'openIssues': 2, 'openPulls': 1, 'tests': False, 'codeScanning': 3,
                           'labeled': [{'repo': 'Aoi', 'title': TRICKY, 'url': 'https://example.test/1',
                                        'labels': ['bug', 'a: "b", [c]']}]}]}
    drawn = write(report, gains, [], {'all': 1, 'manuscript': 1}, observed=observed)
    assert '各リポジトリで取得できた直近最大 20 件' in drawn
    assert 'ワークフロー・イベントを限定しない' in drawn
    assert '分子は結論が failure の実行だけ' in drawn
    assert '実行中・取消なども分母に入り' in drawn
    assert 'この値は成功率ではありません' in drawn
    known, metrics = parts(drawn, 'stats')[-2:]
    assert known['items'] == [['未解決 Issue', 2, '件'], ['うち bug / limitation', 1, '件']]
    assert '| `Aoi` | 2 | 1 |' in drawn
    assert parts(drawn, 'list') == [{'type': 'list', 'items': [                 # 📜 the writer quotes what a title can hold
        {'text': TRICKY, 'note': 'Aoi · bug, a: "b", [c]', 'href': 'https://example.test/1'}]}]
    assert metrics['items'] == [
        ['未解決 PR', 1, '件'], ['14 日以上滞留した Issue', 1, '件'], ['30 日以上滞留した Issue', 0, '件'],
        ['14 日以上滞留した PR', 0, '件'], ['30 日以上滞留した PR', 0, '件'], ['直近 CI の失敗', 1, '/ 4 回'],
        ['tests / test を取得できなかったリポジトリ', 1, '個'], ['静的検査の警告', 3, '観測できた件数']]
    assert 'tests / test が見つからないリポジトリ: `Aoi`。' in drawn
    observed['repos'][0]['codeScanning'] = None
    assert parts(write(report, gains, [], {'all': 1, 'manuscript': 1}, observed=observed), 'stats')[-1]['items'][-1] == [
        '静的検査の警告', '未観測', '観測できた件数']
    observed['repos'][0]['labeled'][0]['url'] = 'http://example.test/1'            # 🔗 a link the part refuses: bullets, whole
    plain = write(report, gains, [], {'all': 1, 'manuscript': 1}, observed=observed)
    assert not parts(plain, 'list') and '](http://example.test/1): Aoi · bug, a: "b", [c]。' in plain
    observed['repos'][0]['labeled'] = []
    observed['totals']['labeled'] = 0
    assert '`bug` / `limitation` の未解決 Issue は、この観測では 0 件です。' in write(
        report, gains, [], {'all': 1, 'manuscript': 1}, observed=observed)
    # 🖥️ what was written is drawn: the real parts in HTML, and the same numbers in the terminal projection
    from scripts.cli_support import rich_markdown as rich
    observed['totals']['labeled'] = 1
    observed['repos'][0]['labeled'] = [{'repo': 'Aoi', 'title': TRICKY, 'url': 'https://example.test/1', 'labels': ['bug']}]
    whole = write(report, gains, [], {'all': 17, 'manuscript': 1}, observed=observed, views=views)
    page = rich.render_fragment(whole, build_time={})
    assert page.count('class="ui-grid ui-stats"') == 4 and page.count('<ul class="ui-list">') == 2 and 'blocks[' not in page
    assert '<progress class="ui-progress-bar" id="honesty-manuscript-tools" max="17" value="1">1 / 17</progress>' in page
    assert '<b class="ui-stat-value">1</b><span class="ui-stat-label">直近 CI の失敗</span><span class="ui-stat-hint">/ 4 回</span>' in page
    assert '<a class="ui-list-row" href="https://example.test/1"><span>' + html.escape(TRICKY, quote=False).replace('`z`', '<code>z</code>') + '</span><small>Aoi · bug</small></a>' in page
    shown = rich.render_terminal(whole, color=False)
    assert 'この値は成功率ではありません' in page and 'この値は成功率ではありません' in shown
    assert re.search(r'^直近 CI の失敗 +1  \(/ 4 回\)$', shown, re.M) and '1 / 17' in shown and 'blocks[' not in shown
    assert TRICKY.replace('`z`', 'z') + ' — Aoi · bug <https://example.test/1>' in shown and '⚠️ 長い|画面 — 測った結果を入れる前の画面' in shown



def test_ci_sample_counts_failure_only_even_when_not_all_runs_succeed(monkeypatch):
    from scripts import repos_catalog

    monkeypatch.setattr(repos_catalog, 'fetch_all_repos', lambda owner: [
        {'name': 'sample'}, {'name': 'unobserved'},
        {'name': 'archived', 'archived': True}, {'name': 'fork', 'fork': True},
    ])
    monkeypatch.setattr(repos_catalog, '_search', lambda query: [])
    calls = []

    def optional(path):
        calls.append(path)
        if path == 'repos/example/sample/actions/runs?per_page=20':
            return {'workflow_runs': [
                {'conclusion': None, 'event': 'pull_request'},
                {'conclusion': 'success', 'event': 'push'},
                {'conclusion': 'failure', 'event': 'schedule'},
                {'conclusion': 'cancelled', 'event': 'workflow_dispatch'},
            ]}
        return None

    monkeypatch.setattr(repos_catalog, '_optional', optional)
    observation = repos_catalog.build_honesty('example')
    rows = {row['name']: row for row in observation['repos']}
    assert rows['sample']['ci'] == {
        'sampled': 4, 'failed': 1, 'latest': None, 'observed': True,
        'byWorkflow': {'(名称不明)': {'sampled': 4, 'failed': 1}},
        'jobs': {'observedRuns': 0, 'unobservedRuns': 0, 'failedJobs': {},
                 'failureIdentity': {'sampled': 0, 'succeeded': 0, 'failed': 0, 'skipped': 0},
                 'deploy': {'sampled': 0, 'succeeded': 0, 'failed': 0, 'skipped': 0}},
    }
    assert rows['unobserved']['ci']['observed'] is False
    assert rows['archived']['ci']['observed'] is False and 'fork' not in rows
    assert [path for path in calls if '/actions/runs?' in path] == [
        'repos/example/sample/actions/runs?per_page=20', 'repos/example/unobserved/actions/runs?per_page=20']
    assert (observation['totals']['ciFailed'], observation['totals']['ciSampled']) == (1, 4)
    text = write(honesty.measure({'index.html': GOOD.encode()}), [], [], {'all': 0, 'manuscript': 0}, observed=observation)
    assert ['直近 CI の失敗', 1, '/ 4 回'] in parts(text, 'stats')[-1]['items']
    assert 'この値は成功率ではありません' in text
    assert 'CI 取得 1 / 3、tests / test 判定記録 2 / 3、静的検査の警告取得 0 / 3' in text
    assert 'アーカイブ済み 1 / 3' in text and '| `sample` | 1 / 4 | 結論なし |' in text
    assert '| `sample` | (名称不明) | 1 / 4 |' in text
    assert '未観測を正常やゼロ件とはみなしません' in text


def test_ci_job_level_failure_identity_and_deploy_drilldown(monkeypatch):
    from scripts import repos_catalog

    monkeypatch.setattr(repos_catalog, 'fetch_all_repos', lambda owner: [
        {'name': 'sample'}, {'name': 'unobserved'},
    ])
    monkeypatch.setattr(repos_catalog, '_search', lambda query: [])
    calls = []

    def optional(path):
        calls.append(path)
        if path == 'repos/example/sample/actions/runs?per_page=20':
            return {'workflow_runs': [
                {'id': 101, 'name': 'CI', 'event': 'pull_request', 'conclusion': 'failure'},
                {'id': 102, 'name': 'Pages', 'event': 'push', 'conclusion': 'success'},
                {'id': 103, 'name': 'Pages', 'event': 'pull_request', 'conclusion': 'success'},
            ]}
        if path == 'repos/example/sample/actions/runs/101/jobs?per_page=100':
            return {'jobs': [
                {'name': 'static', 'conclusion': 'failure'},
                {'name': 'failure-identity / collect', 'conclusion': 'success'},
            ]}
        if path == 'repos/example/sample/actions/runs/102/jobs?per_page=100':
            return {'jobs': [
                {'name': 'build', 'conclusion': 'success'},
                {'name': 'deploy', 'conclusion': 'success'},
            ]}
        if path == 'repos/example/unobserved/actions/runs?per_page=20':
            return {'workflow_runs': [
                {'id': 201, 'name': 'CI', 'event': 'push', 'conclusion': 'failure'},
            ]}
        if path == 'repos/example/unobserved/actions/runs/201/jobs?per_page=100':
            return None
        return None

    monkeypatch.setattr(repos_catalog, '_optional', optional)
    observation = repos_catalog.build_honesty('example')
    rows = {row['name']: row for row in observation['repos']}
    assert 'repos/example/sample/actions/runs/103/jobs?per_page=100' not in calls
    assert rows['sample']['ci']['jobs'] == {
        'observedRuns': 2, 'unobservedRuns': 0,
        'failedJobs': {'static': 1},
        'failureIdentity': {'sampled': 1, 'succeeded': 1, 'failed': 0, 'skipped': 0},
        'deploy': {'sampled': 1, 'succeeded': 1, 'failed': 0, 'skipped': 0},
    }
    assert rows['unobserved']['ci']['jobs'] == {
        'observedRuns': 0, 'unobservedRuns': 1,
        'failedJobs': {},
        'failureIdentity': {'sampled': 0, 'succeeded': 0, 'failed': 0, 'skipped': 0},
        'deploy': {'sampled': 0, 'succeeded': 0, 'failed': 0, 'skipped': 0},
    }
    text = write(honesty.measure({'index.html': GOOD.encode()}), [], [], {'all': 0, 'manuscript': 0}, observed=observation)
    assert '| `sample` | static | 1 |' in text
    assert '| `sample` | 1 / 0 / 0（標本 1） | 1 / 0 / 0（標本 1） |' in text
    assert 'ジョブ詳細を取得できなかった実行が 1 件あり、未観測として扱います。' in text

    legacy = {'generatedAt': '2026-12-28T21:07:20Z',
              'totals': {'openIssues': 0, 'openPulls': 0, 'ciFailed': 0, 'ciSampled': 2},
              'repos': [{'name': 'Aoi', 'openIssues': 0, 'openPulls': 0,
                         'ci': {'observed': True, 'sampled': 2, 'failed': 0, 'latest': 'success'}}]}
    legacy_text = write(honesty.measure({'index.html': GOOD.encode()}), [], [], {'all': 0, 'manuscript': 0}, observed=legacy)
    assert 'ジョブ別・failure-identity・デプロイ成否の観測記録は未取得です。' in legacy_text


def test_honesty_exposes_pr_only_repositories_and_unlabeled_work():
    observed = {'generatedAt': '2026-12-29T00:00:00Z',
                'totals': {'openIssues': 0, 'openPulls': 1, 'ciFailed': 0, 'ciSampled': 0},
                'repos': [{'name': 'Aoi', 'openIssues': 0, 'openPulls': 1, 'archived': False,
                           'ci': {'observed': False}, 'tests': None, 'codeScanning': None,
                           'otherOpen': [{'kind': 'pr', 'number': 123, 'title': 'fix',
                                          'url': 'https://github.com/example/Aoi/pull/123'}]}]}
    text = write(honesty.measure({'index.html': GOOD.encode()}), [], [], {'all': 1, 'manuscript': 1}, observed=observed)
    assert '| `Aoi` | 0 | 1 |' in text
    assert '2026-12-29T00:00:00Z' in text and 'CI を取得できたのは 0 / 1' in text
    assert '静的検査の警告取得 0 / 1' in text
    assert ['直近 CI の失敗', '未観測', '/ 0 回'] in parts(text, 'stats')[-1]['items']
    fold, = parts(text, 'accordion')
    assert fold['items'][0]['blocks'][0]['items'] == [
        {'text': 'fix', 'note': 'Aoi · PR #123', 'href': 'https://github.com/example/Aoi/pull/123'}]


def test_legacy_snapshot_keeps_totals_but_explains_missing_drilldowns():
    observed = {'generatedAt': '2026-12-28T21:07:20Z',
                'totals': {'openIssues': 1, 'openPulls': 0, 'ciFailed': 1, 'ciSampled': 20},
                'repos': [{'name': 'Aoi', 'openIssues': 1, 'openPulls': 0,
                           'ci': {'observed': True, 'sampled': 20, 'failed': 1, 'latest': 'success'}}]}
    report = honesty.measure({'index.html': GOOD.encode()})
    text = write(report, [], [], {'all': 1, 'manuscript': 1}, observed=observed)
    assert '| `Aoi` | 1 / 20 | success |' in text
    assert 'ワークフロー別の内訳は未観測: Aoi。' in text
    assert '未解決 Issue・PR のリンク内訳は未観測' in text
    row = observed['repos'][0]
    row['otherOpen'] = []
    row['ci']['byWorkflow'] = {'CI': {'sampled': 20, 'failed': 1}}
    text = write(report, [], [], {'all': 1, 'manuscript': 1}, observed=observed)
    assert '| `Aoi` | CI | 1 / 20 |' in text and '内訳は未観測' not in text


def test_issue_search_rejects_partial_or_changing_results(monkeypatch):
    import pytest
    from scripts import repos_catalog
    row = lambda i: {'repository_url': 'https://api.github.com/repos/example/Aoi', 'number': i}
    first = [row(i) for i in range(100)]
    for replies in (
        [{'total_count': 0, 'incomplete_results': True, 'items': []}],
        [{'total_count': 1001, 'incomplete_results': False, 'items': first}],
        [{'total_count': 2, 'incomplete_results': False, 'items': [row(0)]}],
        [{'total_count': 101, 'items': first}, {'total_count': 102, 'items': [row(100)]}],
        [{'total_count': 101, 'items': first}, {'total_count': 101, 'items': [row(0)]}],
    ):
        pending = iter(replies)
        monkeypatch.setattr(repos_catalog, 'get_json', lambda path: next(pending))
        with pytest.raises(ValueError, match='GitHub issue search'):
            repos_catalog._search('user:example is:open')
    for total, replies in [(0, [[]]), (100, [first]), (101, [first, [row(100)]])]:
        pending = iter(replies)
        monkeypatch.setattr(repos_catalog, 'get_json', lambda path: {'total_count': total, 'items': next(pending)})
        assert repos_catalog._search('user:example is:open') == [row(i) for i in range(total)]


def test_documented_host_requirements_are_not_blanket_rendering_exemptions():
    from scripts.project_pages import _honesty_needs_context

    for kind, message in (
        ('grid-height', '3D figures require an explicit Plotly host'),
        ('xyz', '3D figures require an explicit Plotly host'),
        ('structure', '3D figures require an explicit Plotly host'),
        ('graph', '3D figures require an explicit Plotly host'),
        ('spatial', '3D figures require an explicit Plotly host'),
        ('app', 'TOON fence requires exactly one renderer key'),
        ('gather', 'TOON renderer is not selected by the host'),
    ):
        assert _honesty_needs_context(kind, True, ValueError(message))
        for written, error in (
            (False, ValueError(message)),
            (True, ValueError('fixture broken')),
            (True, ValueError(message + ' (unexpected)')),
            (True, TypeError(message)),
        ):
            assert not _honesty_needs_context(kind, written, error), (kind, written, error)
    assert not _honesty_needs_context('unknown', True, ValueError('TOON renderer is not selected by the host'))



def test_toon_usage_counts_renderable_fences_not_literal_examples():
    from scripts.project_pages import _honesty_toon_kinds

    caption = 'caption:\n  runs[1]:\n    - text: 見本\n'
    for marker in ('```', '````', '~~~', '~~~~'):
        written = f'{marker}toon\n{caption}{marker}\n'
        assert _honesty_toon_kinds(written) == {'caption': 1}
        # A different outer delimiter keeps the TOON code literal.
        outer = '````' if marker.startswith('~') else '~~~~'
        assert not _honesty_toon_kinds(f'{outer}markdown\n{written}{outer}\n')
    for literal in ('````markdown\n```toon\n' + caption + '```\n````\n',
                    '```toon meta\n' + caption + '```\n',
                    '```toon\n' + caption,
                    '```toon\n' + caption + '``` trailing\n'):
        assert not _honesty_toon_kinds(literal)
    assert _honesty_toon_kinds('~~~toon\n' + caption + '~~~\n\n```toon\n' +
                               caption + '```\n') == {'caption': 2}


def test_pages_root_observation_is_bounded_initial_html_only(monkeypatch):
    from email.message import Message
    from io import BytesIO
    from urllib.error import HTTPError, URLError
    from http.client import IncompleteRead
    from scripts import repos_catalog

    url = 'https://example.github.io/repo/'
    body = '<!doctype html><html lang="ja"><img src="other.png">絵</html>'.encode()
    calls = []

    class Response(BytesIO):
        def __init__(self, data, *, kind='text/html', encoding='identity', length=None, status=200, final=url):
            super().__init__(data)
            self.status, self.final = status, final
            self.headers = Message()
            self.headers['Content-Type'] = kind
            self.headers['Content-Encoding'] = encoding
            if length is not None:
                self.headers['Content-Length'] = str(length)

        def geturl(self):
            return self.final

    class Opener:
        def open(self, request, timeout):
            calls.append((request.full_url, request.get_header('Accept-encoding'), timeout))
            if isinstance(result, Exception):
                raise result
            return result

    def opener(handler):
        # Neither same-domain nor outside redirects can expand the target scope.
        assert handler.redirect_request(None, None, 302, '', {}, url + 'redirect') is None
        return Opener()

    monkeypatch.setattr(repos_catalog, 'build_opener', opener)
    result = Response(body, length=len(body))
    observed = repos_catalog.observe_pages_root(url)
    assert observed['status'] == 'ok' and observed['url'] == url and observed['observedAt'].endswith('Z')
    assert observed['bytes'] == len(body) and observed['gzipBytes'] == len(gzip.compress(body, mtime=0))
    assert calls == [(url, 'identity', repos_catalog.PAGES_ROOT_TIMEOUT)]
    for value, status in [
        (Response(body, status=206), 'unexpected_response'),
        (Response(body, final=url + 'other'), 'unexpected_response'),
        (Response(body, kind='image/png'), 'unexpected_response'),
        (Response(body, encoding='gzip'), 'unexpected_response'),
        (Response(body, length=len(body) + 1), 'unexpected_response'),
        (Response(b''), 'unexpected_response'),
        (HTTPError(url, 302, 'Moved', {}, None), 'redirect'),
        (HTTPError(url, 404, 'Missing', {}, None), 'http_error'),
        (URLError('unavailable'), 'unavailable'),
        (IncompleteRead(b'partial'), 'unavailable'),
    ]:
        result = value
        observed = repos_catalog.observe_pages_root(url)
        assert observed['status'] == status and 'bytes' not in observed and 'gzipBytes' not in observed
    monkeypatch.setattr(repos_catalog, 'PAGES_ROOT_LIMIT', len(body))
    result = Response(body)
    assert repos_catalog.observe_pages_root(url)['bytes'] == len(body)
    for value in [Response(body + b'x'), Response(body, length=len(body) + 1)]:
        result = value
        assert repos_catalog.observe_pages_root(url)['status'] == 'too_large'


def test_honesty_observes_only_active_public_pages_and_keeps_scope_separate(monkeypatch):
    from scripts import repos_catalog

    monkeypatch.setattr(repos_catalog, 'fetch_all_repos', lambda owner: [
        {'name': 'example.github.io', 'has_pages': True},
        {'name': 'parent', 'has_pages': True},
        {'name': 'unavailable', 'has_pages': True},
        {'name': 'no-pages'}, {'name': 'archived', 'archived': True, 'has_pages': True},
        {'name': 'private', 'private': True, 'has_pages': True},
        {'name': 'fork', 'fork': True, 'has_pages': True},
    ])
    monkeypatch.setattr(repos_catalog, '_search', lambda query: [])
    monkeypatch.setattr(repos_catalog, '_optional', lambda path: None)
    seen = []
    def page(url):
        seen.append(url)
        data = {'url': url, 'observedAt': '2027-01-02T18:00:00Z'}
        if url.endswith('/unavailable/'):
            return {**data, 'status': 'http_error', 'httpStatus': 404}
        return {**data, 'status': 'ok', 'bytes': 5_155_000 if url.endswith('/parent/') else 344_000, 'gzipBytes': 2000}
    monkeypatch.setattr(repos_catalog, 'observe_pages_root', page)
    observation = repos_catalog.build_honesty('example')
    rows = {row['name']: row for row in observation['repos']}
    assert set(seen) == {'https://example.github.io/', 'https://example.github.io/parent/', 'https://example.github.io/unavailable/'}
    assert len(seen) == 3 and 'pageRoot' not in rows['no-pages'] and 'pageRoot' not in rows['archived']
    assert 'private' not in rows and 'fork' not in rows
    report = honesty.measure({'index.html': GOOD.encode(), 'tools/index.html': BARE.encode()})
    def render(given):
        return write(report, [], [], {'all': 23, 'manuscript': 1}, observed=given)
    drawn = render(observation)
    assert '静的 HTML・メタ情報だけの点検' in drawn and '画像疎通・言語切替・RTL・コントラスト・実描画や操作後の可視性はこの点検では未計測' in drawn
    assert 'このビルドでいちばん重いページ' in drawn
    assert '入口の取得成功 2 / 3 件' in drawn
    assert '取得できた入口の中で最大: `parent`（5,155,000 B、gzip 2,000 B）' in drawn
    assert '| `parent` | 5,155,000 | 2,000 | 2027-01-02T18:00:00Z |' in drawn
    assert '| `unavailable` | HTTP エラー (404) | 2027-01-02T18:00:00Z |' in drawn
    assert '通信量ではありません' in drawn and '未取得は 0 B や正常とはみなしません' in drawn
    assert '道具 23 個のうち、原稿（Markdown＋TOON）だけで出来ているのは 1 個。残り 22 個は' in drawn
    assert '入口 HTML の実測は未観測' in render({'repos': [{'name': 'legacy'}]})
    assert '取得成功 0 / 1 件' in render({'repos': [rows['unavailable']]})
    assert '入口の中で最大' not in render({'repos': [rows['unavailable']]})

    # Same canonical HTML/terminal renderer the workshop uses, not only the manuscript text.
    from scripts.cli_support import rich_markdown as rich
    page = rich.render_fragment(drawn, build_time={})
    terminal = rich.render_terminal(drawn, color=False)
    for projection in (page, terminal):
        assert '5,155,000' in projection and '2,000' in projection and 'HTTP エラー (404)' in projection
        assert '入口の取得成功 2 / 3 件' in projection and '未取得は 0 B や正常とはみなしません' in projection
