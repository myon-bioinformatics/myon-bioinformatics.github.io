"""🪞 scripts/honesty.py: a site measured from its files alone, and the manuscript that says what was found."""
import re
import gzip

from scripts.cli_support import load_module

honesty = load_module('honesty', 'scripts/honesty.py')

GOOD = ('<!doctype html><html lang="ja"><head><title>十文字以上のタイトルです</title>'
        '<meta name="description" content="' + '説' * 60 + '"><meta name="viewport" content="width=device-width">'
        '<link rel="canonical" href="https://example.test/"><meta property="og:title" content="t">'
        '<meta property="og:description" content="d"><meta property="og:image" content="i.png">'
        '<script type="application/ld+json">{}</script><style>a{color:red}</style></head>'
        '<body><h1>見出し</h1><img src="a.png" alt="絵"><script>let a = 1;</script><script src="x.js"></script></body></html>')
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
    text = honesty.manuscript(report, gains, ['app', 'xyz'], {'all': 17, 'manuscript': 1})
    assert text.startswith(f'## 🔎 点検 {report["passed"]}/{report["checked"]}\n')
    assert f'needle:\n  value: {report["passed"]}\n  lo: 0\n  hi: {report["checked"]}\n' in text
    ticks = [int(tick) for tick in re.search(r'  ticks\[\d+\]: ([\d,]+)\n', text)[1].split(',')]   # 🔢 #840: whole numbers, from 0 to the count
    assert ticks[0] == 0 and ticks[-1] == report['checked'] and ticks == sorted(set(ticks)) and 2 <= len(ticks) <= 5
    assert text.count('checklist:') == 3 and '        "h1 が 1 つ",done,""' in text and '        "h1 が 1 つ",todo,""' in text
    assert '| `tools/index.html` | 0 KB | 0 KB | 0 KB | 0 KB | 2 |' in text                 # the two inert ones
    assert '  labels[2]: bar,hints\n  values[2]: 100,2\n' in text
    assert '道具 17 個のうち、原稿（Markdown＋TOON）だけで出来ているのは 1 個。残り 16 個は' in text
    assert '単体では描けなかった種類: `app`・`xyz`。' in text
    assert '手引きの見本は、どれも単体で描けました。' in honesty.manuscript(report, gains, [], {'all': 1, 'manuscript': 1})
    assert '周りがあって' not in text                                                    # no reason given, none said
    told = honesty.manuscript(report, gains, [], {'all': 1, 'manuscript': 1}, context=[('xyz', '立体'), ('app', '印'), ('mesh', '立体')])
    assert ('- 手引きの見本のうち、周りがあって初めて描ける種類（単体では描けないのが仕様）:\n  - `xyz`・`mesh`: 立体。\n  - `app`: 印。\n'
            '- それ以外の見本は、どれも単体で描けました。\n') in told and '単体では描けなかった種類' not in told
    both = honesty.manuscript(report, gains, ['bar'], {'all': 1, 'manuscript': 1}, context=[('app', '印')])
    assert '  - `app`: 印。\n- 手引きの見本のうち、単体では描けなかった種類: `bar`。\n' in both and 'どれも単体で' not in both
    assert text.count('```toon') == text.count('\n```\n') and text.endswith('\n')
    assert '| 種類 | 見本 | 原稿 | 出力 | 倍率 |\n' in text and '見本以外' not in text          # ✍️ asked for only with ``used``
    counted = honesty.manuscript(report, gains, [], {'all': 1, 'manuscript': 1}, used={'hints': 18})
    assert '| 種類 | 見本 | 原稿 | 出力 | 倍率 | 見本以外 |\n| --- | ---: | ---: | ---: | ---: | ---: |\n' in counted
    assert '| `hints` | 1 | 100 | 150 | 1.5 | 18 |' in counted and '| `bar` | 1 | 10 | 1,000 | 100.0 | 0 |' in counted
    assert '## 🪞 サブページ' not in text and '## 📐 縦の長さ' not in text          # 🪞 asked for only with ``views``
    views = [{**honesty.stretch(GOOD), 'id': 'short', 'title': '短い画面'},
             {**honesty.stretch('<h1>題</h1>' + '<h2>節</h2><p>' + '文' * 4000 + '</p>'),
              'id': 'long', 'title': '長い|画面', 'deferred': True, 'partial': True}]
    noted = honesty.manuscript(report, gains, [], {'all': 1, 'manuscript': 1}, views=views)
    assert '## 🪞 サブページ' in noted and '## 📐 縦の長さ' in noted
    assert '| 短い画面 |' in noted and '- 短い画面: 測った範囲では、重さも縦の長さも線を越えていない。' in noted
    assert '| 長い\\|画面 |' in noted and '- 長い\\|画面: 測った結果を入れる前の画面・開くまで別ファイルを取る・本文が 4,000 字以上。' in noted
    assert '- 長い\\|画面: 見出し 1、段落 1、表の行 0、details 0、本文 4,002 字。本文が 4,000 字以上。' in noted
    assert 'いちばん縦に長い画面は 長い\\|画面 です' in noted
    assert '## 🩹 既知の不具合' in text and '公開の観測 JSON がまだありません' in text
    observed = {'generatedAt': '2026-12-26T00:00:00Z',
                'totals': {'openIssues': 2, 'labeled': 1, 'openPulls': 1, 'staleIssues14': 1, 'staleIssues30': 0,
                           'stalePulls14': 0, 'stalePulls30': 0, 'ciFailed': 1, 'ciSampled': 4},
                'repos': [{'name': 'Aoi', 'openIssues': 2, 'openPulls': 1, 'tests': False, 'codeScanning': 3,
                           'labeled': [{'repo': 'Aoi', 'title': 'broken|pipe', 'url': 'https://example.test/1',
                                        'labels': ['bug']}]}]}
    drawn = honesty.manuscript(report, gains, [], {'all': 1, 'manuscript': 1}, observed=observed)
    assert '未解決の Issue は 2 件、うち `bug` / `limitation` は 1 件です。' in drawn
    assert '| `Aoi` | 2 | 1 |' in drawn
    assert '| `Aoi` | [broken\\|pipe](https://example.test/1) | bug |' in drawn
    assert '| 直近 CI の失敗 | 1 / 4 |' in drawn and 'tests / test が見つからないリポジトリ: `Aoi`。' in drawn
    assert '| 静的検査の警告（観測できた件数） | 3 |' in drawn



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
