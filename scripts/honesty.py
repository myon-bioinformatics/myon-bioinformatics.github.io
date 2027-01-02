"""🪞 セルフ正直工房: a built static site, measured as it is and written up as a Markdown＋TOON manuscript.

Standard library only and no knowledge of this site: ``measure`` reads a mapping of published path → bytes, ``gain`` reads
(kind, source, drawn) triples, ``manuscript`` writes what they found. The caller draws the manuscript with whatever draws its
other manuscripts, so the write-up uses no figure of its own; its numbers go in the caller's page parts (``blocks``: ``stats``,
``list``, ``progress``), written as TOON by the writer the caller hands in (``dump``), so no title or label is quoted by hand."""
import gzip
import re
from collections import Counter
from html.parser import HTMLParser

class _Read(HTMLParser):
    """📖 What one HTML page says, read as a browser parses it: text inside <script> and <style> is not markup, and what sits in
    a <template> is not in the document until a script puts it there (counted apart, as ``inert``)."""

    def __init__(self, page: str):
        super().__init__(convert_charrefs=True)
        self.whole, self.lang, self.title, self.meta, self.rel = False, '', '', {}, set()
        self.h1, self.images, self.bare, self.inert = 0, 0, 0, 0
        self.script, self.style, self.structured = 0, 0, False
        self._template, self._inside = 0, None
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'template':
            self._template += 1
        elif tag == 'html':
            self.whole, self.lang = True, attrs.get('lang') or ''
        elif tag == 'meta':
            for key in ('name', 'property'):
                if attrs.get(key):
                    self.meta.setdefault(attrs[key], attrs.get('content') or '')
        elif tag == 'link':
            self.rel |= set((attrs.get('rel') or '').split())
        elif tag == 'title' and not self._template:
            self._inside = 'title'
        elif tag == 'script':
            self.structured |= attrs.get('type') == 'application/ld+json'
            self._inside = None if 'src' in attrs else 'script'
        elif tag == 'style':
            self._inside = 'style'
        elif tag in ('h1', 'img') and self._template:
            self.inert += 1
        elif tag == 'h1':
            self.h1 += 1
        elif tag == 'img':
            self.images += 1
            self.bare += 'alt' not in attrs

    def handle_endtag(self, tag):
        if tag == 'template':
            self._template = max(self._template - 1, 0)
        elif tag == self._inside:
            self._inside = None

    def handle_data(self, data):
        if self._inside == 'title':
            self.title += data
        elif self._inside == 'script':
            self.script += len(data.encode('utf-8'))
        elif self._inside == 'style':
            self.style += len(data.encode('utf-8'))


class _Stretch(HTMLParser):
    """📏 How long one document or fragment is as it opens, counted from its markup: headings, paragraphs, table rows, ``details``
    and the text. What it holds but does not show yet (in a closed ``details``, a ``hidden`` element, a closed ``dialog``, a
    popover, a ``template``) makes no page longer: only its text is counted, apart, as ``folded``. Script, style and textarea
    are not the page a reader scrolls. An ``iframe`` ``srcdoc`` is counted as the document inside the frame. ``shut`` names the
    classes and ``turns`` the attributes of what the page's own style or script hides as it opens: every element of such a
    class, and all but the first with such an attribute (a script shows one of them at a time). ``whole`` counts it all as shown."""

    _SKIP = {'script', 'style', 'textarea'}
    _VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}

    def __init__(self, page: str, shut=(), turns=(), whole=False):
        super().__init__(convert_charrefs=True)
        self._whole, self._shuts, self._turns, self._met = whole, set(shut), set(turns), set()
        self.h1 = self.h2 = self.h3 = self.p = self.li = self.tr = self.details = self.table = self.iframe = 0
        self.text, self.folded, self._skip, self._srcdocs = 0, 0, 0, []
        self._shut, self._depth, self._line, self._said = '', 0, False, False   # the closed element it is in: its tag, how deep, whether its summary shows, and whether this is it
        self.feed(page)
        self.close()
        for inner in self._srcdocs:
            nested = _Stretch(inner, shut, turns, whole)
            for name in ('h1', 'h2', 'h3', 'p', 'li', 'tr', 'details', 'table', 'iframe', 'text', 'folded'):
                setattr(self, name, getattr(self, name) + getattr(nested, name))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self._SKIP:
            self._skip += 1
            return
        turns = self._turns & attrs.keys()
        hidden = bool('hidden' in attrs or 'popover' in attrs or turns & self._met or self._shuts & set((attrs.get('class') or '').split()))
        self._met |= turns
        if self._shut:
            self._depth += tag == self._shut
            self._said |= self._line and tag == 'summary' and self._depth == 1
            if not self._said:
                return
        elif not self._whole and tag not in self._VOID and (hidden or tag == 'template' or tag in ('details', 'dialog') and 'open' not in attrs):
            self._shut, self._depth = tag, 1
            # 🧭 a section a nav opens has no summary of its own to see: the nav's link is its line
            self._line = tag == 'details' and not hidden and 'ui-nav-section' not in (attrs.get('class') or '').split()
            if not self._line:
                return
        if tag == 'iframe':
            self.iframe += 1
            srcdoc = attrs.get('srcdoc')
            if srcdoc:
                self._srcdocs.append(srcdoc)
        elif tag in ('h1', 'h2', 'h3', 'p', 'li', 'tr', 'details', 'table'):
            setattr(self, tag, getattr(self, tag) + 1)

    def handle_endtag(self, tag):
        if tag in self._SKIP:
            self._skip = max(self._skip - 1, 0)
        elif self._shut:
            self._said &= tag != 'summary'
            self._depth -= tag == self._shut
            if not self._depth:
                self._shut = ''

    def handle_data(self, data):
        if self._skip:
            return
        if self._shut and not self._said:
            self.folded += len(''.join(data.split()))
        else:
            self.text += len(''.join(data.split()))


# 📏 a view is 縦長 when any of these counts is reached. The numbers are the line, not a pixel height: the build does not open
# a browser. Chosen so a one-screen tool stays under them and a gathered handbook, a note pile or a long table does not.
TALL = (
    ('headings', '見出し（h2・h3）が 12 以上', lambda row: row['h2'] + row['h3'] >= 12),
    ('paragraphs', '段落が 40 以上', lambda row: row['p'] >= 40),
    ('rows', '表の行が 40 以上', lambda row: row['tr'] >= 40),
    ('details', '折りたたみが 20 以上', lambda row: row['details'] >= 20),
    ('text', '本文が 4,000 字以上', lambda row: row['text'] >= 4000),
)


def stretch(page: str, *, shut=(), turns=(), whole=False) -> dict:
    """📏 ``page`` (a whole document or a fragment) as length counts, plus its bytes and gzip size. ``shut`` and ``turns``: what
    the caller knows its pages hide by style or script; ``whole``: everything opened (``_Stretch``)."""
    read, data = _Stretch(page, shut, turns, whole), page.encode('utf-8')
    return {'h1': read.h1, 'h2': read.h2, 'h3': read.h3, 'p': read.p, 'li': read.li, 'tr': read.tr, 'details': read.details,
            'table': read.table, 'iframe': read.iframe, 'text': read.text, 'folded': read.folded, 'bytes': len(data),
            'gzip': len(gzip.compress(data, mtime=0))}


def tall(row: dict) -> list[str]:
    """📏 The 縦長 lines ``row`` has reached, in ``TALL`` order."""
    return [label for _, label, test in TALL if test(row)]


def reflect(row: dict) -> str:
    """🪞 What one subpage should own up to, from the counts alone."""
    notes = []
    if row.get('partial'):
        notes.append('測った結果を入れる前の画面')
    if row.get('unbuilt'):
        notes.append('このビルドでは作っていない')
    if row.get('deferred'):
        notes.append('開くまで別ファイルを取る')
    if row.get('iframe') and not (row['h2'] or row['h3'] or row['text']):
        notes.append('枠の中の別文書で、中の見出しと本文はこの HTML から数えられない')
    notes += tall(row)
    if not tall(row) and tall(row.get('whole', row)):
        notes.append('測った HTML 内の折りたたみ等を全部開くと、縦の長さの線に届く')
    return '・'.join(notes) if notes else '測った範囲では、重さも縦の長さも線を越えていない'


# 🔎 what a page can be checked for from its own HTML: (id, label, test of what was read and its bytes). Self-inspection,
# not a search engine's score.
PAGE_CHECKS = (
    ('lang', 'html に lang がある', lambda read, data: bool(read.lang)),
    ('title', 'タイトルが 10〜60 字', lambda read, data: 10 <= len(read.title.strip()) <= 60),
    ('description', '説明文が 50〜160 字', lambda read, data: 50 <= len(read.meta.get('description', '')) <= 160),
    ('canonical', 'canonical がある', lambda read, data: 'canonical' in read.rel),
    ('viewport', 'viewport がある', lambda read, data: bool(read.meta.get('viewport'))),
    ('og', 'OG（title・description・image）がそろう',
     lambda read, data: all(read.meta.get(f'og:{name}') for name in ('title', 'description', 'image'))),
    ('h1', 'h1 が 1 つ', lambda read, data: read.h1 == 1),
    ('alt', '画像すべてに alt', lambda read, data: read.bare == 0),
    ('structured', '構造化データ（JSON-LD）がある', lambda read, data: read.structured),
    ('light', 'gzip で 500 KB 以下', lambda read, data: len(gzip.compress(data, mtime=0)) <= 500_000),
)
# 🗺️ and for the site as a whole: (id, label, published path).
SITE_CHECKS = (('robots', 'robots.txt がある', 'robots.txt'), ('sitemap', 'sitemap.xml がある', 'sitemap.xml'))


def measure(files) -> dict:
    """⚖️ ``files`` (published path → bytes) as numbers: each HTML page's weight and checks, bytes by kind of file, site checks.
    An .html file with no ``<html>`` is a piece some page fetches, and ``404.html`` is the error page: both count in the weight by kind
    and are not checked as pages."""
    pages, kinds = [], Counter()
    for path in sorted(files):
        data = files[path]
        kinds[path.rsplit('.', 1)[-1].lower() if '.' in path.rsplit('/', 1)[-1] else '(なし)'] += len(data)
        if not path.endswith('.html'):
            continue
        read = _Read(data.decode('utf-8'))
        if not read.whole or path == '404.html':               # 🧩 a piece a page fetches (no <html> of its own), 🧭 the error page nobody is sent to: weight, not a page
            continue
        pages.append({
            'path': path, 'bytes': len(data), 'gzip': len(gzip.compress(data, mtime=0)), 'script': read.script, 'style': read.style,
            'title': read.title.strip(), 'h1': read.h1, 'images': read.images, 'inert': read.inert,
            **{key: stretch(data.decode('utf-8'))[key] for key in ('h2', 'h3', 'p', 'tr', 'details', 'text')},
            'checks': [{'id': name, 'label': label, 'ok': bool(test(read, data))} for name, label, test in PAGE_CHECKS]})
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


def _plain(text) -> str:
    return ' '.join(str(text).split())


def _stats(*items) -> dict:
    """🔢 A ``stats`` part: (name, value, optional note) tiles. A whole number stays a number, anything else is said as text."""
    return {'type': 'stats', 'items': [[name, value if type(value) is int else _plain(value), *note] for name, value, *note in items]}


def _toon(dump, kind: str, value) -> list[str]:
    return ['```toon', dump({kind: value}).rstrip('\n'), '```', '']


def _fence(dump, *blocks: dict) -> list[str]:
    return _toon(dump, 'blocks', list(blocks))


def _checklist(dump, title: str, heading: str, checks: list[dict]) -> list[str]:
    return _toon(dump, 'checklist', {'title': title, 'sections': [{'heading': heading, 'items': [
        {'label': check['label'], 'state': 'done' if check['ok'] else 'todo', 'note': ''} for check in checks]}]})


def _bar(dump, rows, title: str, y_title: str, suffix: str) -> list[str]:
    labels, values = zip(*rows)
    return _toon(dump, 'bar', {'labels': list(labels), 'values': list(values), 'title': title, 'y_title': y_title, 'value_suffix': suffix})


def _listing(dump, rows: list[dict], fold: str = '') -> list[str]:
    """📋 ``rows`` (``text``, ``note`` and, when there is one, ``icon`` / ``href``) as ``list`` parts of at most 100 rows. A row the
    part cannot hold whole (text over 300 characters, a note over 100, a link that is not plain HTTPS) is not cut short: the
    rows are then written as Markdown bullets, which hold anything. ``fold`` puts the parts under that closed heading."""
    rows = [{**row, 'text': _plain(row['text']), 'note': _plain(row['note'])} for row in rows]
    if all(0 < len(row['text']) <= 300 and len(row['note']) <= 100
           and re.fullmatch(r'https://[^\s\\@]+', row.get('href', 'https://-')) for row in rows):
        parts = [{'type': 'list', 'items': rows[at:at + 100]} for at in range(0, len(rows), 100)]
        return _fence(dump, *([{'type': 'accordion', 'items': [{'text': fold, 'blocks': parts}]}] if fold else parts))
    return [f'- {row.get("icon", "") + " " if "icon" in row else ""}'
            + (f'[{_cell(row["text"])}]({row["href"]})' if 'href' in row else _cell(row['text'])) + f': {_cell(row["note"])}。'
            for row in rows] + ['']


def _observation_lead(observed: dict | None) -> list[str]:
    """The snapshot's scope and time, distinct from measurements of the current build."""
    if not observed:
        return []
    totals, rows = observed.get('totals') or {}, observed.get('repos') or []
    ci = sum((row.get('ci') or {}).get('observed') is True for row in rows)
    issues, pulls = (totals.get(key, '未観測') for key in ('openIssues', 'openPulls'))
    return [
        f'GitHub の観測時刻: `{_cell(str(observed.get("generatedAt") or "未観測"))}`（UTC）。'
        f'公開・非フォークの観測対象 {len(rows)} リポジトリ、CI を取得できたのは {ci} / {len(rows)} 件。'
        f'未解決 Issue {issues} 件、PR {pulls} 件。'
        '現在のオンライン状態ではなく、[観測原本](/api/honesty.json) の時点です。', '',
        '点検・重さ・画面の長さ・TOON の計測は、今回のビルドから得た値です。GitHub の観測とは更新時刻が異なります。', '',
    ]


def _known(observed: dict | None, dump) -> list[str]:
    """🩹 Known issues and 📉 objective metrics from a published observation, or a line that the JSON is not there yet."""
    if not observed:
        return ['## 🩹 既知の不具合', '', '公開の観測 JSON がまだありません。毎日の GitHub 観測が済むまで、件数は出しません。', '']
    totals, rows = observed.get('totals') or {}, observed.get('repos') or []
    labeled = [item for row in rows for item in row.get('labeled') or []]
    out = ['## 🩹 既知の不具合', '', *_fence(dump, _stats(('未解決 Issue', totals.get('openIssues', '未観測'), '件'),
                                ('うち bug / limitation', totals.get('labeled', '未観測'), '件')))]
    opened = [row for row in rows if row.get('openIssues') or row.get('openPulls')]
    if opened:
        out += ['| リポジトリ | 未解決 Issue | 未解決 PR |', '| --- | ---: | ---: |']
        out += [f'| `{_cell(row["name"])}` | {row.get("openIssues", 0)} | {row.get("openPulls", 0)} |' for row in opened]
        out.append('')
    other = [(row['name'], item) for row in rows for item in row.get('otherOpen') or []]
    if other:
        out += _listing(dump, [{'text': item['title'] or f'#{item["number"]}',
                               'note': f'{name} · {"PR" if item["kind"] == "pr" else "Issue"} #{item["number"]}',
                               **({'href': item['url']} if item.get('url') else {})}
                              for name, item in other], fold='残る Issue・PR（bug / limitation 以外）')
    if any('otherOpen' not in row for row in opened):
        out += ['未解決 Issue・PR のリンク内訳は未観測です。次の GitHub 観測更新後に表示します。', '']
    if labeled:
        out += _listing(dump, [{'text': item['title'], 'note': ' · '.join([item['repo'], ', '.join(item.get('labels') or [])]),
                                'href': item['url']} for item in labeled])
    elif totals.get('labeled') == 0:
        out += ['`bug` / `limitation` の未解決 Issue は、この観測では 0 件です。', '']
    else:
        out += ['`bug` / `limitation` の明細は、この観測では取得できていません。', '']
    missing = [row['name'] for row in rows if row.get('tests') is False]
    scans = [row for row in rows if type(row.get('codeScanning')) is int]
    test_known = sum(type(row.get('tests')) is bool for row in rows)
    ci_known = sum((row.get('ci') or {}).get('observed') is True for row in rows)
    out += ['## 📉 客観指標', '',
            f'観測時刻は `{_cell(str(observed.get("generatedAt") or ""))}`。滞留は最後の更新が 14 日 / 30 日より前の未解決です。', '',
            'CI 失敗の分母は、公開・非アーカイブ・非フォークの各リポジトリで取得できた直近最大 20 件のワークフロー実行数です（ワークフロー・イベントを限定しない）。'
            '分子は結論が failure の実行だけです。実行中・取消なども分母に入り、取得できなかった実行は含まれません。この値は成功率ではありません。', '',
            *_fence(dump, _stats(
                ('未解決 PR', totals.get('openPulls', '未観測'), '件'),
                ('14 日以上滞留した Issue', totals.get('staleIssues14', '未観測'), '件'),
                ('30 日以上滞留した Issue', totals.get('staleIssues30', '未観測'), '件'),
                ('14 日以上滞留した PR', totals.get('stalePulls14', '未観測'), '件'),
                ('30 日以上滞留した PR', totals.get('stalePulls30', '未観測'), '件'),
                ('直近 CI の失敗', totals.get('ciFailed', '未観測') if totals.get('ciSampled') else '未観測',
                 f'/ {totals.get("ciSampled", 0)} 回'),
                ('tests / test を取得できなかったリポジトリ', len(missing), '個'),
                ('静的検査の警告', sum(row['codeScanning'] for row in scans) if scans else '未観測', '観測できた件数')))]
    archived = sum(row.get('archived') is True for row in rows)
    if all('archived' in row for row in rows) and rows:
        out += [f'アーカイブ済み {archived} / {len(rows)} リポジトリは CI・テスト・静的検査の取得対象外です。', '']
    out += [
        f'観測範囲: CI 取得 {ci_known} / {len(rows)}、tests / test 判定記録 {test_known} / {len(rows)}、'
        f'静的検査の警告取得 {len(scans)} / {len(rows)} リポジトリ。'
        '対象外・取得不能・未観測を正常やゼロ件とはみなしません。'
        'tests / test を取得できなかった場合も、テストそのものがないとは断定できません。', '',
    ]
    failures = [row for row in rows if (row.get('ci') or {}).get('failed', 0) > 0]
    if failures:
        out += ['| CI 失敗が観測されたリポジトリ | 失敗 / 取得実行数 | 最新実行の結論 |',
                '| --- | ---: | --- |']
        out += [f'| `{_cell(row["name"])}` | {row["ci"]["failed"]} / {row["ci"]["sampled"]} | '
                f'{_cell(str(row["ci"].get("latest") or "結論なし"))} |' for row in failures]
        out.append('')
        detail = [(row['name'], name, counts) for row in failures
                  for name, counts in (row['ci'].get('byWorkflow') or {}).items() if counts['failed']]
        unknown = [row['name'] for row in failures if not row['ci'].get('byWorkflow')]
        if unknown:
            out += ['ワークフロー別の内訳は未観測: ' + '・'.join(_cell(name) for name in unknown) + '。', '']
        if detail:
            out += ['| リポジトリ | ワークフロー | 同じ標本内の失敗 / 取得実行数 |',
                    '| --- | --- | ---: |']
            out += [f'| `{_cell(repo)}` | {_cell(name)} | {counts["failed"]} / {counts["sampled"]} |'
                    for repo, name, counts in detail]
            out.append('')
    with_jobs = [row for row in rows if isinstance((row.get('ci') or {}).get('jobs'), dict)]
    if ci_known and not with_jobs:
        out += ['ジョブ別・failure-identity・デプロイ成否の観測記録は未取得です。', '']
    elif with_jobs:
        job_failures = sorted(
            ((row['name'], jname, count)
             for row in with_jobs
             for jname, count in (row['ci']['jobs'].get('failedJobs') or {}).items()
             if count > 0),
            key=lambda item: (-item[2], item[0].lower(), item[1]),
        )
        if job_failures:
            out += ['| リポジトリ | 失敗したジョブ | 失敗回数（標本内） |',
                    '| --- | --- | ---: |']
            out += [f'| `{_cell(repo)}` | {_cell(jname)} | {count} |'
                    for repo, jname, count in job_failures]
            out.append('')

        def _counts_cell(bucket):
            if not isinstance(bucket, dict) or not bucket.get('sampled'):
                return '未観測'
            return f'{bucket.get("succeeded", 0)} / {bucket.get("failed", 0)} / {bucket.get("skipped", 0)}（標本 {bucket["sampled"]}）'

        job_trends = [
            (row['name'], row['ci']['jobs'].get('failureIdentity'), row['ci']['jobs'].get('deploy'))
            for row in with_jobs
            if ((row['ci']['jobs'].get('failureIdentity') or {}).get('sampled')
                or (row['ci']['jobs'].get('deploy') or {}).get('sampled'))
        ]
        if job_trends:
            out += ['| リポジトリ | failure-identity（成功 / 失敗 / skip） | Pages deploy（成功 / 失敗 / skip） |',
                    '| --- | --- | --- |']
            out += [f'| `{_cell(repo)}` | {_counts_cell(fi)} | {_counts_cell(dep)} |'
                    for repo, fi, dep in job_trends]
            out.append('')

        unobserved_job_runs = sum(int((row['ci']['jobs'].get('unobservedRuns') or 0)) for row in with_jobs)
        if unobserved_job_runs > 0:
            out += [f'ジョブ詳細を取得できなかった実行が {unobserved_job_runs} 件あり、未観測として扱います。', '']
    if missing:
        out += ['tests / test が見つからないリポジトリ: ' + '・'.join(f'`{_cell(name)}`' for name in missing) + '。', '']
    return out


def _counts(row: dict) -> str:
    return (f'見出し {row["h2"] + row["h3"]}、段落 {row["p"]}、表の行 {row["tr"]}、折りたたみ {row["details"]}、'
            f'本文 {row["text"]:,} 字')


def _views(views: list[dict], dump) -> list[str]:
    """🪞 Each subpage's length and what it should own up to (⚠️ on the ones that are 縦長), then those with their counts."""
    line = '、'.join(label for _, label, _ in TALL)
    out = ['## 🪞 サブページ', '',
           '各画面の HTML に含まれる、開いた時に出ている分を数えました。折りたたみの中など、同じ HTML 内で隠れている本文は右端に分けました。'
           '別途読み込むファイルや実行時に生成する本文は、この表の集計には含めません。画素の高さはブラウザで測っていません。', '',
           '| 画面 | そのまま | 見出し | 段落 | 表の行 | 折りたたみ | 本文（字） | HTML 内の隠れた本文（字） |',
           '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    out += [f'| {_cell(row.get("title") or row["id"])} | {_size(row["bytes"])} | {row["h2"] + row["h3"]} | {row["p"]} | '
            f'{row["tr"]} | {row["details"]} | {row["text"]:,} | {row["folded"]:,} |' for row in views]
    out.append('')
    out += _listing(dump, [{**({'icon': '⚠️'} if tall(row) else {}), 'text': row.get('title') or row['id'], 'note': reflect(row)}
                           for row in views], fold='🪞 画面ごとに反省すること（⚠️ は縦の長さの線に届いた画面）')
    name = lambda row: _cell(row.get('title') or row['id'])
    length = lambda row: row['h2'] + row['h3'] + row['p'] + row['tr'] + row['details']
    by_length = lambda rows, of: sorted((row for row in rows if tall(of(row))), key=lambda row: (-length(of(row)), row['id']))
    long, opened = by_length(views, lambda row: row), by_length((row for row in views if 'whole' in row), lambda row: row['whole'])
    out += ['## 📐 縦の長さ', '', f'次のどれかに届くと ⚠️ です。{line}。', '']
    if long:
        out += [f'⚠️ 開いた時に {len(long)} 画面（長い順）: ' + '、'.join(map(name, long)) + '。', '',
                f'いちばん縦に長い画面は {name(long[0])} です（{_counts(long[0])}）。', '']
    else:
        out += ['開いた時に線に届く画面は、このビルドではありません。', '']
    if opened:
        out += [f'📖 測った HTML 内の折りたたみ等を全部開くと {len(opened)} 画面（長い順）: ' + '、'.join(map(name, opened)) + '。', '',
                f'同じ HTML 内を全部開いていちばん長いのは {name(opened[0])} です（{_counts(opened[0]["whole"])}）。', '']
    return out


def _pages_roots(observed: dict | None) -> list[str]:
    """A live HTTP document observation, not the staged site's files or a browser measurement."""
    rows = [(row["name"], row["pageRoot"]) for row in (observed or {}).get("repos", [])
            if isinstance(row.get("pageRoot"), dict)]
    if not rows:
        return ["GitHub Pages 各リポジトリの入口 HTML の実測は未観測です。", ""]
    good = sorted(((name, root) for name, root in rows if root.get("status") == "ok"
                   and type(root.get("bytes")) is int and root["bytes"] > 0
                   and type(root.get("gzipBytes")) is int and root["gzipBytes"] > 0),
                  key=lambda item: (-item[1]["bytes"], item[0].lower()))
    done = {name for name, _ in good}
    out = ["### 🌐 公開中の GitHub Pages 入口 HTML（別時点の HTTP 観測）", "",
           f"公開・非アーカイブ・非フォークで Pages が有効な入口の取得成功 {len(good)} / {len(rows)} 件。",
           "HTTP 200 の初期 HTML 本文（バイト）だけです。gzip は同じ本文をローカル圧縮した値で、通信量ではありません。"
           "画像・外部ファイル・下層ページ・実行後の DOM は含めません。未取得は 0 B や正常とはみなしません。", ""]
    if good:
        name, root = good[0]
        out += [f"取得できた入口の中で最大: `{_cell(name)}`（{root['bytes']:,} B、gzip {root['gzipBytes']:,} B）。", "",
                "| リポジトリ | HTML 本文 (B) | gzip (B) | 観測時刻 (UTC) |",
                "| --- | ---: | ---: | --- |"]
        out += [f"| `{_cell(name)}` | {root['bytes']:,} | {root['gzipBytes']:,} | {_cell(str(root.get('observedAt') or '未記録'))} |"
                for name, root in good]
        out.append("")
    missing = [(name, root) for name, root in rows if name not in done]
    if missing:
        reasons = {"redirect": "リダイレクト（追跡しない）", "http_error": "HTTP エラー",
                   "too_large": "16 MiB 上限超過", "unexpected_response": "HTML 本文を確定できない",
                   "unavailable": "取得不能"}
        out += ["| 未取得の入口 | 理由 | 観測時刻 (UTC) |", "| --- | --- | --- |"]
        for name, root in missing:
            reason = reasons.get(root.get("status"), "未確認")
            if type(root.get("httpStatus")) is int:
                reason += f" ({root['httpStatus']})"
            out.append(f"| `{_cell(name)}` | {reason} | {_cell(str(root.get('observedAt') or '未記録'))} |")
        out.append("")
    return out


def manuscript(report: dict, gains: list[dict], unsupported: list[str], tools: dict, *, dump, top: int = 8, context=(),
               used=None, observed=None, views=None) -> str:
    """📝 The write-up: 🔎 checks, ⚖️ weight, 🪞 each subpage and 📏 how long it is, 📏 what TOON saves, 🚧 what TOON does not
    reach yet, 🩹 known issues and 📉 metrics.
    ``dump`` is the caller's TOON writer (a mapping → TOON text), which writes every page part here.
    ``unsupported`` names the kinds that could not be drawn on their own and nobody said why; ``context`` is (kind, reason)
    pairs for the kinds that are drawn only with what is around them, the reason in the caller's words; ``tools`` counts the
    site's tools (``all``) and those that are a manuscript alone (``manuscript``); ``used`` (kind → count) says how often each
    kind is written outside the samples, so a kind that saves little shows where it is really used; ``observed`` is the
    published GitHub observation (``api/honesty.json``), drawn as it is; ``views`` are the caller's named subpages, each
    already measured with ``stretch`` (and ``whole``, the same with everything opened, ``deferred`` / ``partial`` when the caller knows that)."""
    passed, checked = report['passed'], report['checked']
    heavy = max(report['pages'], key=lambda page: page['bytes'])
    step = max(1, -(-checked // 4))                       # 🔢 items are counted in whole numbers: 22 reads 0·6·12·18·22, not 5.5 and 16.5 (#840)
    ticks = [*range(0, checked, step), checked]
    out = [f'## 🔎 点検 {passed}/{checked}', '',
           '静的 HTML・メタ情報だけの点検です。検索エンジンの採点ではありません。画像の alt は属性の有無（空欄も含む）、lang は初期属性だけを調べます。画像疎通・言語切替・RTL・コントラスト・実描画や操作後の可視性はこの点検では未計測です。', '',
           ':::cards 点検の結果', *_toon(dump, 'needle', {'value': passed, 'lo': 0, 'hi': checked, 'title': '満たした項目', 'unit': '項目', 'ticks': ticks})]
    for page in report['pages']:
        out += ['---', *_checklist(dump, page['path'], 'ページ', page['checks'])]
    out += ['---', *_checklist(dump, 'サイト全体', 'ファイル', report['site'])[:-1], ':::', '', *_observation_lead(observed),
            '## ⚖️ 重さ', '',
            '今回の Portfolio ビルド内にある公開ファイルだけを、自己計測の報告を挿入する前に数えています。姉妹 Pages の容量は下の別観測です。自己計測ページの最終サイズは画面の容量表示で確認できます。', '',
            *_fence(dump, _stats(('公開するファイルの合計', _size(report['bytes'])),
                                 ('このビルドでいちばん重いページ', _size(heavy['bytes']), heavy['path']))),
            '| ページ | そのまま | gzip | 埋め込みスクリプト | 埋め込みスタイル | 開くまで出ない見出し・画像 |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    out += [f'| `{_cell(page["path"])}` | {_size(page["bytes"])} | {_size(page["gzip"])} | {_size(page["script"])} | '
            f'{_size(page["style"])} | {page["inert"]} |' for page in report['pages']]
    out += ['', '見出しと画像の点検は、開いてすぐ文書にあるものだけを数えます。道具を開くまで出ない分は、右端の列です。']
    out += ['', *_bar(dump, [(name, round(count / 1_000_000, 2)) for name, count in list(report['kinds'].items())[:top]],
                      'ファイルの種類ごとの合計', 'MB', ' MB')]
    out += _pages_roots(observed)
    if views:
        out += _views(views, dump)
    source, drawn = sum(row['source'] for row in gains), sum(row['drawn'] for row in gains)
    out += ['## 📏 TOON で短く書けた分', '',
            '手引きの見本で、原稿の字数と HTML の字数を比べます。倍率が大きいほど短く書けますが、ページは重くなります。', '',
            *_fence(dump, _stats(('手引きの見本', sum(row['count'] for row in gains), '個'), ('原稿', f'{source:,}', '字'),
                                 ('HTML', f'{drawn:,}', '字'), ('倍率', f'約 {drawn / max(source, 1):.0f}', '倍')))]
    best = gains[:top]
    if best:
        out += _bar(dump, [(row['kind'], round(row['times'])) for row in best], '原稿 1 字が何字になるか（大きい順）', '倍', '倍')
    least = sorted(gains, key=lambda row: (row['times'], row['kind']))[:top]
    out += ['ほとんど増えない種類は、Markdown のままで足りる候補です。'
            + ('右端は、手引き以外の原稿で使った回数です。' if used is not None else ''), '',
            '| 種類 | 見本（個） | 原稿（字） | 出力（字） | 倍率（倍） |' + (' 見本以外（回） |' if used is not None else ''),
            '| --- | ---: | ---: | ---: | ---: |' + (' ---: |' if used is not None else '')]
    out += [f'| `{_cell(row["kind"])}` | {row["count"]} | {row["source"]:,} | {row["drawn"]:,} | {row["times"]:.1f} |'
            + (f' {used.get(row["kind"], 0)} |' if used is not None else '') for row in least]
    out += ['', '## 🚧 TOON がまだ届いていないところ', '',
            f'- 道具 {tools["all"]} 個のうち、原稿（Markdown＋TOON）だけで出来ているのは {tools["manuscript"]} 個。'
            f'残り {tools["all"] - tools["manuscript"]} 個は Python・JavaScript の作り込みを持ちます。']
    if 0 <= tools['manuscript'] <= tools['all'] > 0:      # 📊 a bar needs a maximum above 0 and a value inside it
        out += ['', *_fence(dump, {'type': 'progress', 'id': 'honesty-manuscript-tools', 'label': '原稿だけで出来ている道具',
                                   'value': tools['manuscript'], 'maximum': tools['all']})]
    reasons = {}
    for kind, reason in context:
        reasons.setdefault(reason, []).append(kind)
    if reasons:
        out += ['- 手引きの見本のうち、周りがあって初めて描ける種類（単体では描けないのが仕様）:']
        out += [f'  - {"・".join(f"`{kind}`" for kind in kinds)}: {reason}。' for reason, kinds in reasons.items()]
    out += ([f'- 手引きの見本のうち、単体では描けなかった種類: {"・".join(f"`{name}`" for name in unsupported)}。']
            if unsupported else [f'- {"それ以外の" if reasons else "手引きの"}見本は、どれも単体で描けました。'])
    out += [''] + _known(observed, dump)
    return '\n'.join(out) + '\n'
