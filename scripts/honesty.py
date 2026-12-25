"""🪞 セルフ正直工房: a built static site, measured as it is and written up as a Markdown＋TOON manuscript.

Standard library only and no knowledge of this site: ``measure`` reads a mapping of published path → bytes, ``gain`` reads
(kind, source, drawn) triples, ``manuscript`` writes what they found. The caller draws the manuscript with whatever draws its
other manuscripts, so the write-up uses no figure of its own."""
import gzip
import re
from collections import Counter

# 🔎 what a page can be checked for from its own HTML: (id, label, test). Self-inspection, not a search engine's score.
PAGE_CHECKS = (
    ('lang', 'html に lang がある', lambda page: bool(re.search(r'<html\b[^>]*\blang="[^"]+"', page))),
    ('title', 'タイトルが 10〜60 字', lambda page: 10 <= len(_title(page)) <= 60),
    ('description', '説明文が 50〜160 字', lambda page: 50 <= len(_meta(page, 'name', 'description')) <= 160),
    ('canonical', 'canonical がある', lambda page: bool(re.search(r'<link\b[^>]*\brel="canonical"', page))),
    ('viewport', 'viewport がある', lambda page: bool(_meta(page, 'name', 'viewport'))),
    ('og', 'OG（title・description・image）がそろう',
     lambda page: all(_meta(page, 'property', f'og:{name}') for name in ('title', 'description', 'image'))),
    ('h1', 'h1 が 1 つ', lambda page: len(re.findall(r'<h1\b', page)) == 1),
    ('alt', '画像すべてに alt', lambda page: all(re.search(r'\balt=', tag) for tag in re.findall(r'<img\b[^>]*>', page))),
    ('structured', '構造化データ（JSON-LD）がある', lambda page: 'application/ld+json' in page),
    ('light', 'gzip で 500 KB 以下', lambda page: len(gzip.compress(page.encode('utf-8'), mtime=0)) <= 500_000),
)
# 🗺️ and for the site as a whole: (id, label, published path).
SITE_CHECKS = (('robots', 'robots.txt がある', 'robots.txt'), ('sitemap', 'sitemap.xml がある', 'sitemap.xml'))


def _title(page: str) -> str:
    found = re.search(r'<title>(.*?)</title>', page, re.S)
    return found[1].strip() if found else ''


def _meta(page: str, key: str, name: str) -> str:
    for tag in re.findall(r'<meta\b[^>]*>', page):
        if re.search(rf'\b{key}="{re.escape(name)}"', tag):
            found = re.search(r'\bcontent="([^"]*)"', tag)
            return found[1] if found else ''
    return ''


def measure(files) -> dict:
    """⚖️ ``files`` (published path → bytes) as numbers: each HTML page's weight and checks, bytes by kind of file, site checks."""
    pages, kinds = [], Counter()
    for path in sorted(files):
        data = files[path]
        kinds[path.rsplit('.', 1)[-1].lower() if '.' in path.rsplit('/', 1)[-1] else '(なし)'] += len(data)
        if not path.endswith('.html'):
            continue
        page = data.decode('utf-8')
        pages.append({
            'path': path, 'bytes': len(data), 'gzip': len(gzip.compress(data, mtime=0)),
            'script': sum(len(body.encode('utf-8')) for body in re.findall(r'<script\b(?![^>]*\bsrc=)[^>]*>(.*?)</script>', page, re.S)),
            'style': sum(len(body.encode('utf-8')) for body in re.findall(r'<style\b[^>]*>(.*?)</style>', page, re.S)),
            'title': _title(page), 'h1': len(re.findall(r'<h1\b', page)),
            'checks': [{'id': name, 'label': label, 'ok': bool(test(page))} for name, label, test in PAGE_CHECKS]})
    site = [{'id': name, 'label': label, 'ok': path in files} for name, label, path in SITE_CHECKS]
    marks = [check['ok'] for page in pages for check in page['checks']] + [check['ok'] for check in site]
    return {'pages': pages, 'kinds': dict(kinds.most_common()), 'site': site, 'bytes': sum(kinds.values()),
            'passed': sum(marks), 'checked': len(marks)}


def gain(drawn) -> list[dict]:
    """📏 (kind, source, drawn) triples, by kind: how many characters of output one character of source became, most first."""
    rows = {}
    for kind, source, output in drawn:
        row = rows.setdefault(kind, {'kind': kind, 'count': 0, 'source': 0, 'drawn': 0})
        row['count'] += 1
        row['source'] += len(source)
        row['drawn'] += len(output)
    return sorted(({**row, 'times': row['drawn'] / max(row['source'], 1)} for row in rows.values()),
                  key=lambda row: (-row['times'], row['kind']))


def _size(count: int) -> str:
    return f'{count / 1_000_000:.2f} MB' if count >= 1_000_000 else f'{count / 1000:.0f} KB'


def _cell(text: str) -> str:
    return text.replace('|', '\\|').replace('\n', ' ')


def manuscript(report: dict, gains: list[dict], unsupported: list[str], tools: dict, *, top: int = 8) -> str:
    """📝 The write-up: 🔎 checks, ⚖️ weight, 📏 what TOON saves, 🚧 what TOON does not reach yet. ``unsupported`` names the
    kinds that could not be drawn on their own; ``tools`` counts the site's tools (``all``) and those that are a manuscript
    alone (``manuscript``)."""
    passed, checked = report['passed'], report['checked']
    heavy = max(report['pages'], key=lambda page: page['bytes'])
    out = [f'## 🔎 点検 {passed}/{checked}', '',
           '検索エンジンの採点ではなく、公開する HTML から機械的に確かめられる項目の自己点検です。', '',
           '```toon', 'needle:', f'  value: {passed}', '  lo: 0', f'  hi: {checked}', '  title: 満たした項目', '  unit: 項目', '```', '']
    for page in report['pages']:
        out += ['```toon', 'checklist:', f'  title: "{page["path"]}"', '  sections[1]:', '    - heading: ページ',
                f'      items[{len(page["checks"])}]{{label,state,note}}:']
        out += [f'        "{check["label"]}",{"done" if check["ok"] else "todo"},""' for check in page['checks']]
        out += ['```', '']
    out += ['```toon', 'checklist:', '  title: サイト全体', '  sections[1]:', '    - heading: ファイル',
            f'      items[{len(report["site"])}]{{label,state,note}}:']
    out += [f'        "{check["label"]}",{"done" if check["ok"] else "todo"},""' for check in report['site']]
    out += ['```', '',
            '## ⚖️ 重さ', '', f'公開するファイルは合計 {_size(report["bytes"])}。いちばん重いページは `{heavy["path"]}` です。', '',
            '| ページ | そのまま | gzip | 埋め込みスクリプト | 埋め込みスタイル | `<h1>` |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    out += [f'| `{_cell(page["path"])}` | {_size(page["bytes"])} | {_size(page["gzip"])} | {_size(page["script"])} | '
            f'{_size(page["style"])} | {page["h1"]} |' for page in report['pages']]
    kinds = list(report['kinds'].items())[:top]
    out += ['', '```toon', 'bar:', f'  labels[{len(kinds)}]: ' + ','.join(name for name, _ in kinds),
            f'  values[{len(kinds)}]: ' + ','.join(f'{count / 1_000_000:.2f}' for _, count in kinds),
            '  title: ファイルの種類ごとの合計', '  y_title: MB', '  value_suffix: " MB"', '```', '']
    source, drawn = sum(row['source'] for row in gains), sum(row['drawn'] for row in gains)
    out += ['## 📏 TOON で短く書けた分', '',
            f'手引きの見本 {sum(row["count"] for row in gains)} 個を 1 つずつ描くと、原稿 {source:,} 字が HTML {drawn:,} 字に'
            f'なります（約 {drawn / max(source, 1):.0f} 倍）。倍率が大きいほど TOON で書く得が大きく、同時にページを重くする側でもあります。', '']
    best = gains[:top]
    if best:
        out += ['```toon', 'bar:', f'  labels[{len(best)}]: ' + ','.join(row['kind'] for row in best),
                f'  values[{len(best)}]: ' + ','.join(f'{row["times"]:.0f}' for row in best),
                '  title: 原稿 1 字が何字になるか（大きい順）', '  y_title: 倍', '  value_suffix: 倍', '```', '']
    least = sorted(gains, key=lambda row: (row['times'], row['kind']))[:top]
    out += ['ほとんど増えない種類は、Markdown のままで足りる候補です。', '', '| 種類 | 見本 | 原稿 | 出力 | 倍率 |', '| --- | ---: | ---: | ---: | ---: |']
    out += [f'| `{_cell(row["kind"])}` | {row["count"]} | {row["source"]:,} | {row["drawn"]:,} | {row["times"]:.1f} |' for row in least]
    out += ['', '## 🚧 TOON がまだ届いていないところ', '',
            f'- 道具 {tools["all"]} 個のうち、原稿（Markdown＋TOON）だけで出来ているのは {tools["manuscript"]} 個。'
            f'残り {tools["all"] - tools["manuscript"]} 個は Python・JavaScript の作り込みを持ちます。']
    out += ([f'- 手引きの見本のうち、単体では描けなかった種類: {"・".join(f"`{name}`" for name in unsupported)}。']
            if unsupported else ['- 手引きの見本は、どれも単体で描けました。'])
    return '\n'.join(out) + '\n'
