<p align="center">
  <img src="https://myon-bioinformatics.github.io/assets/brand/myon-profile-icon.png" alt="Portfolio icon: a white cat beside a code window and a plant" width="160" height="160">
</p>

<h1 align="center">🧭 myon-bioinformatics.github.io</h1>
<p align="center">公開リポジトリのポートフォリオ / project hub — <a href="https://github.com/myon-bioinformatics">myon</a></p>

<p align="center">
  <img alt="Last commit" src="https://img.shields.io/github/last-commit/myon-bioinformatics/myon-bioinformatics.github.io">
  <img alt="License" src="https://img.shields.io/github/license/myon-bioinformatics/myon-bioinformatics.github.io">
  <a href="https://github.com/myon-bioinformatics"><img alt="GitHub followers" src="https://img.shields.io/github/followers/myon-bioinformatics?style=social"></a>
  <a href="https://twitter.com/myonitbusiness"><img alt="Twitter Follow" src="https://img.shields.io/twitter/follow/myonitbusiness?style=social"></a>
</p>

このリポジトリは [GitHub Pages](https://myon-bioinformatics.github.io/) で公開している、myon-bioinformatics の**公開リポジトリ向けポートフォリオ / プロジェクトハブ**です。トップページでは公開・非アーカイブのリポジトリをカードで一覧し、🌐 各リポジトリの利用ガイド（GitHub Pages）や、このサイト上の 🧰 Tools（実用の道具）へ案内します。

はじめての方や採用の方向けの短い自己紹介は、下の **Intro/Profile** が早いです。

Artwork: the supplied cat/code/plant icon and favicon are cropped from the new project brand sheet.
The pair labelled `yourself` is assigned here to the portfolio; the parent and Yourself repository icons remain unchanged.
See [brand assets and concept-review notes](docs/brand-assets.md).

## 🗺️ 概念図

[![Concept map: biological data and practical challenges flow through development and verification to tools, public work and intended social impact](assets/brand/repository-concept.jpg)](assets/brand/repository-concept.jpg)

2026-10-22 にいただいた概念図を、加工せず掲載しています。全体の方向を示すもので、[いまの技術の主軸や図との差分](docs/brand-assets.md#概念図の確認メモ2026-10-22)は別に記録しています。

---

## 📍 公開サイト

- **Site:** https://myon-bioinformatics.github.io
- **Intro/Profile:** https://github.com/myon-bioinformatics
- **Links:** <a href="https://lit.link/myon123">lit.link</a> / <a href="https://linktr.ee/myon123">Linktree</a>

> If you’re a beginner or recruiter and want a quick overview of me, the **Intro/Profile** link above is the fastest route.

---

## 🖼️ 最新の公開画面

Latest successful render — GitHub Pages のデプロイが成功したときだけ、次の安定 URL に Chromium のスクリーンショットが置き換わります。実行ごとのアーカイブではなく、人間向けの `latest` です。

- [Desktop 1440×900](https://myon-bioinformatics.github.io/evidence/latest/desktop.png)
- [Mobile 390×844](https://myon-bioinformatics.github.io/evidence/latest/mobile.png)
- [Evidence metadata (SHA / timestamp / viewport)](https://myon-bioinformatics.github.io/evidence/latest/meta.json)

見たい変更が公開されたかを調べるときは、まず上の metadata の SHA を確認します。対象と一致したら、同じ記録の画面サイズを見て画像を開いてください。異なる SHA の画像しかない場合、その変更の表示はまだこの記録からは判断できません。

[![Latest desktop render](https://myon-bioinformatics.github.io/evidence/latest/desktop.png?v=25e9697c)](https://myon-bioinformatics.github.io/evidence/latest/desktop.png)

The inline README preview uses a cache-busting query only for GitHub's image
proxy. The link target remains the stable `/evidence/latest/desktop.png` URL.

---

## 🔄 サイトの作り方と更新

公開リポジトリ一覧の通常更新（`repos-api.yml`）では、変更をGitへ保存した後だけ
[TalkCompress](https://github.com/myon-bioinformatics/TalkCompress) の固定SHAの
公開API `talkcompress.py` を利用する（差分モードに必要な2ファイルのみ取得）。前版を持つ利用者向けのオプション
`repos-api-delta` は、復元検証に成功し、メタデータを含む全体が元JSONより
UTF-8バイト数・zlib圧縮バイト数の両方で小さいときだけActions成果物として保存する。
変更なし・費用悪化・上限超過の場合は発行しない。元の `api/repos.json` は引き続き正本であり、
Pagesや通常のGitHub取得は変更しない。成果物には前後のcommit SHA、パス、
codec commit、前版/復元後SHA-256付き差分を含む。
`scripts/repos_catalog_delta.py --mode decode` で正しい前版・前後commit SHA・`--talkcompress-root` で固定チェックアウトを指定すると
元のUTF-8バイト列を復元できる。zlibは比較条件であり、実際のGitHub ZIPサイズやCI時間の短縮を保証しない。

トップページの `index.html` は git に置かず、公開のたびに Python が書きます。`scripts/front_page.py` が `profile.json`・`api/repos.json`・`projects.json` からページを組み立て、`scripts/project_pages.py` がピン留めした [PySaiyanWeBoo](https://github.com/myon-bioinformatics/PySaiyanWeBoo) で共有 UI や道具ページを生成します。正本の役割は [docs/ssot.md](docs/ssot.md) を参照してください。

| 正本 | 役割 |
| --- | --- |
| [英語の自己紹介](docs/intro.md)・[日本語の自己紹介](docs/intro.ja.md) | トップの紹介文。表示内容を変えるときは、この2つのMarkdownを編集 |
| `profile.json` | サイトの短い見出し・プロフィール・スキル・経歴・いまの関心。技術の利用歴と現在の関心は別に記録 |
| `api/repos.json` | GitHub から生成した公開リポジトリの事実（URL・説明・トピック・⭐・Pages の有無）。手編集しない |
| `projects.json` | 任意の説明の上書き・追加トピック。カタログにないリポジトリは足せない |
| `services.json` | このサイトが持つ公開エンドポイント（サブページなど、カタログから導けない URL） |
| `site.xml` | トップページの区画順と初期表示（`defaultViewMode`）。`section` は既存区画の `id`、`document` は Markdown の `id`・`title`・`source`・任意の `note`。要素を動かすと表示順も変わる |

主な workflow（いずれもイベントまたは定期実行あり）:

- **Update repos API**（[`.github/workflows/repos-api.yml`](.github/workflows/repos-api.yml)）— 毎日 06:00 JST（`cron: "0 21 * * *"`）と、カタログ用スクリプト / Pages workflow の変更時。`api/repos.json` を更新し、週が替わった月曜には 🗓️ `docs/weekly-view.md`（前の週にマージした PR）も書き直す。`GITHUB_TOKEN` による commit は `push` workflow を起こさないため、成功時だけ **Pages** を `workflow_run` で起動する。失敗・キャンセルではサイトを出し直さない。
- **Pages**（[`.github/workflows/pages.yml`](.github/workflows/pages.yml)）— `main` への push、および上記の成功後。公開用に指定した静的ファイルを `--copy-source` で配置し、動く見本 GIF・4次元ポケットシミュレーション・リポジトリ地図・他リポジトリから組む道具をベストエフォートで足し、検証済みの共有資産を書いて公開する。
- **CI** など — 変更の検証。[HTML import published](.github/workflows/html-import-published.yml) は Pages 成功後にのみ、公開済みの HTML 取込をブラウザで確認する。PR/push の Docker 検査は当該 checkout のオフライン環境だけを検査し、旧公開版を重複検査しない。

カードの検索・トピック絞り込みは 5 つの表示モードで共通です。候補の並びはページを開くたびにシャッフルされます。アーカイブ済みの公開リポジトリはカタログに残っても、サイトの Projects には出しません。

## 🧰 Tools

普段のコンテンツ更新は、Portfolio全体で **Markdown＋TOONだけ** を編集できる形を目指します。文章・解説は Markdown、数式・図・カードの項目など構造が必要な箇所は TOON です。現状と移行順は [編集方針](docs/ssot.md#portfolioの編集方針) を参照してください。

HTML は管理する原稿ではなく、公開・検査時の出力です。文章・表・数式・図の原稿はリッチMarkdownに置き、`markdown.py` で読み、PSWB / RenderMarket の既存部品で組み立てます。計算は提供元の Python、ブラウザ専用機能は MAKIMONO の ESM に置き、図は ascii_artist・DRAgoWing の正規部品を使います。Gradio と Portfolio で共用できるものは同じ原稿・計算を使い、HTML を別々に保守しません。

Pages の入口は残し、個別の手書きHTML・中間生成・検査の重複は増やしません。生成DOMと資産参照は BlueProbe、表示・操作は BrowserTestKit、検査命題は PythDRagoras、名前や移設への依存は xprobe の既存検査を優先します。移行時は対象に応じて、幅320px・1280pxと明暗、数式・図・表、クリック結果、PythonとPyodideの一致を確認します。

トップの **🧰 Tools** は、実用の道具だけを置く棚です（リポジトリカードとは別に手で管理）。各リポジトリの使い方・検証・GIF は、そのリポジトリの Pages（🧩 機能一覧 / 🔬 検証ガイド / 🎞 GIF デモ）にあり、ここでは写しません。組み立ての要るもの（ビルド）だけをここで作ります。カード名は用途、🧩 出どころはその部品のリポジトリです。公開時に他リポジトリの default branch から組むもの（MAKIMONO、DRAgoWing のヒートマップなど）は、組み立てに失敗すると ⏸ ページになります。コード本体は各リポジトリに残します。「組み立てる場所」は公開用の画面を作る場所、「部品の提供元」は機能の正規提供元です。「このサイト」は独自実装を意味しません。

🗂 似た道具は 1 枚のカードにまとめます（`scripts/front_page.py` の `PORTAL` の `with`）。📝 文書生成工房は入口を 1 つにし、共通ヘッダーの下で 📝 リッチMarkdown・📄 HTML文書取込・🗃️ 形式変換・検証 を PySaiyanWeBoo の views グループで切り替えます。📂・💾 は選択中の機能に従います。提供元と各機能は引き続き記録します。

💾 道具ごとの保存形式もカードに書きます（`saves`）。共通ヘッダーの 💾（Markdown・HTML・JSON）に、その道具を開いている間だけ行が増えます：📄 HTML文書取込と 🗃️ 形式変換・検証は 📃 TXT と 📄 Word、🌡️ ヒートマップは 🧮 CSV と 📊 Excel。PySaiyanWeBoo が「見えている内容」をブロック（見出し・段落・表など）にして行へ渡し、TXT と CSV はその場で作ります（道具が自分の CSV を出していれば、それが表）。Word と Excel を書くのは Ironmate（`vendor/ironlib/page_ooxml.py`）で、初めて押したときに Pyodide の部屋で動きます（`scripts/project_pages.py` の `SAVES`・`save_rows`・`save_sources`）。ここでは Office XML を組み立てません。

📝 リッチMarkdown は「打つ欄 + プレビュー」の文書づくりです（`tools/rich_markdown.py`）。Markdown が原本で、打つと Pyodide の部屋が描き直します（図は ascii_artist・DRAgoWing、数式は MathML。ビルド時に Shiki・Temml が描いた色付きコードと TeX は変更なしならそのまま出し、新しい完全なフェンスは同じ ESM を初回だけ遅延取得して描きます。未対応・不正・大きすぎるフェンスは原文表示のままです）。文書の先頭には閉じた 📑 目次（`<details>`）が付き、見出しの id と目次は markdown（PR #234）が `raw_html=True`・`heading_ids=True`・`reserved_ids` で直接付けます（`markdown_to_html` と `table_of_contents` に `raw_html=True` と `reserved_ids` を同じように渡します）。画面の周りにある id（ヘッダー、💬 のシート、🏠、この道具のパネル・入力欄・枠・設定など）は `RESERVED_IDS` として予約され、見出しの id がそれらや raw HTML の id と重なるときは、見出しを外さずに `-1`、`-2` … を付けます。記号や絵文字だけの見出しは id が空になるので目次に載せません。プレビューの枠の中では同じ文書内の `#` リンクだけが働き、スクロールは即時です。打った HTML が動かないよう、プレビューはスクリプトを実行しない枠（`sandbox`）の中です。💾 は 📝 Markdown・📄 Word・📽 PowerPoint・📊 Excel（この道具が自分で宣言する行）、📂 は文書・テキスト（Word・HTML・CSV・コードなど）。Markdown をブロックにするのは markdown（`markdown_to_blocks`・`blocks_to_markdown`）、Office を書いて Word を読むのは Ironmate（`page_ooxml.page_file`・`file_blocks`）で、ここは両者をつなぐだけです。Word に言葉のないもの（図・数式・色付きコード・脚注・`:::details`）は打った Markdown のまま Word に残り、開けば元の Markdown に戻ります。広い画面では原稿とプレビューを横並び、狭い画面では縦並びにし、その下で HTML → Markdown を行います。HTML・CSV・JSON/JSONL・XML・YAML・TOML・TeX・Python/JavaScript/TypeScript の UTF-8 入力は既存 markdown の変換またはコードフェンスに委譲します。TXT は原稿そのまま、CSV は最初の表、JSON は最初の JSON コードを保存します。HTML の完全な再現や任意の形式への可逆変換ではありません。印刷の機能は持ちません。

既知の制限: `<div title=` のように閉じていない raw HTML のタグのあとに空行が続くと、ブラウザがそのタグの書きかけの部分として次の見出しの開始タグを読み込み、見出しでなくなり、見出しに付くはずだった id がそのタグの属性になります。

📂 入力はヘッダーの 📂、出力は 💾 に寄せます。道具が自分で持つファイル選択や保存ボタンに `data-chrome-io="ラベル"` を付けると、PySaiyanWeBoo のヘッダーがその道具を開いている間だけ行として並べ、道具側のボタンは隠します（行を押すと道具のボタンが働くので、道具のスクリプトは変えません）。いまは 🎞 GIF工房（画像・ポインタ画像・GIF）、📄 HTML文書取込（HTML・結果 JSON）、📝 リッチMarkdown（Markdown・Word を開く）がこの形です。「描画」「コピー」など出し入れ以外のボタンは道具の中に残します。

🧰 道具は全部 **1 つの画面** `tools/` のパネルです（公開する HTML はトップの `index.html` と `tools/index.html` の 2 枚だけ。`scripts/project_pages.py` の `render_shell`）。ヘッダー・フッター・⚙️ 設定は画面に 1 つで、道具はリロードなしで切り替わり、開いたときに初めて読み込まれます（それまでは `<template>` の中で眠っている。スクリプトは元のページと同じ順に 1 つずつ動く）。

🖼️ 自分の CSP を持つ文書（アプリ）は枠（`<iframe srcdoc>`）で、ほかは画面に入って動きます。ファイルはサイトの根から（`/tools/…`）読み、`#` リンクは枠の中に留まり、外へ出るリンクは画面で開きます。🆔 id がぶつかると、このサイトの道具ならビルドが止まり、ほかのリポジトリの道具なら ⏸ になります。

`#workbench` のような道具の中の見出しへのリンクは、その道具を開いてそこへ移ります。Pyodide に渡すチャットの Python は開いたときに `tools/chat/sources.json` から読みます。

🧭 エラー指南: ヘッダーの 💬 横断チャットに `/guide ImportError` または `No module named 'yaml'` のような一部の文を入れると、Err-o-RoadRunner の `error-guide/1` ナレッジグラフから、確かめること・直し方の候補・実際の CI 事例を表示します。`/triage` にログを貼ったときも補足します。公開時に CaChereCyCle の `Err-o-RoadRunner.error-guide` を CCCC 自身の `get` でSHA-256検証して取り出し、チャットには検索用の JSON だけを配布します（モデルの追加ダウンロードなし）。キャッシュが欠落・不一致のときは指南だけを表示せず、既存の `/triage` はそのまま使用できます。字面の n-gram TF-IDF は意味埋め込みとは区別し、修正候補を根本原因の確定とは扱いません。

<!-- 🧰 tools: --refresh-lock writes this table from the cards (front_page.py PORTAL) -->
| 🏷️ 道具 | 📝 説明 | 🛠️ 組み立てる場所 | 🧩 部品の提供元 | 🔗 開く |
| --- | --- | --- | --- | --- |
| 📝 文書生成工房 |  | このサイト · myon-bioinformatics | markdown · ascii_artist · DRAgoWing · Ironmate · PySaiyanWeBoo · myon-bioinformatics | [開く](https://myon-bioinformatics.github.io/tools/#rich-markdown) |
| 📍 地図URL・座標ピン留め | 実在の緯度・経度から Apple Maps と Google Maps の URL を作り、地点をピン留め・共有。 | このサイト | PySaiyanWeBoo | [開く](https://myon-bioinformatics.github.io/tools/#maps) |
| 🪐 仮想・拡張エリア | 緯度・経度ではなく、歩いて回る空間。🌍 🏫 🗼 🎡 🥖 🏮 🏯 📷 | このサイト | PySaiyanWeBoo · OnTautoLogy | [開く](https://myon-bioinformatics.github.io/tools/#worlds) · [🏫 Quiz School](https://myon-bioinformatics.github.io/tools/#school) · [🗼 パラレル東京](https://myon-bioinformatics.github.io/tools/#tokyo) · [🎡 Reverse London](https://myon-bioinformatics.github.io/tools/#london) · [🥖 Fake Paris](https://myon-bioinformatics.github.io/tools/#paris) · [🏮 せやかて大阪](https://myon-bioinformatics.github.io/tools/#osaka) · [🏯 世界の尾張](https://myon-bioinformatics.github.io/tools/#nagoya) · [📷 実空間×仮想](https://myon-bioinformatics.github.io/tools/#overworld-spot-real-gate) |
| 📽️ 画像・スライド工房 | 画像とスライドを1画面で編集。ヒートマップのシーン JSON を取り込み、PNG・SVG・PPTX に出力。 | このサイト | PySaiyanWeBoo · Ironmate | [開く](https://myon-bioinformatics.github.io/tools/#slide-studio) |
| 🌡️ ヒートマップ | 数値行列か Plotly の heatmap を描き、SVG・PNG・CSV・Excel・シーン JSON に。工房で編集できる。 | DRAgoWing | DRAgoWing · Ironmate | [開く](https://myon-bioinformatics.github.io/tools/#heatmap) · [📽️ 画像・スライド工房で編集](https://myon-bioinformatics.github.io/tools/#slide-studio) |
| 💬 横断チャット | Markdown・ASCII アート・圧縮・索引・🧯 triage・🔌 MCP・🧾 テスト結果の相談を Python と 🤖 LLM で。 | このサイト | markdown · ascii_artist · cli_args · xprobe · TalkCompress · MAKIMONO · Err-o-RoadRunner · PySaiyanWeBoo | [開く](https://myon-bioinformatics.github.io/tools/#chat) |
| 🧭 統合運用 | 親の公開観測から PR・Issue・CI・固定SHA を切り替え、検索して証跡を確認。 | このサイト | myon-bioinformatics · PySaiyanWeBoo | [開く](https://myon-bioinformatics.github.io/tools/#operations) |
| 🎞 GIF工房 | 手持ちの画像を並べて GIF に。端末の中で完結し、画像はどこにも送らず保存もしない。 | このサイト | PySaiyanWeBoo | [開く](https://myon-bioinformatics.github.io/tools/#gif) |
| 🪄 4次元ポケットシミュレーション | 分野横断の実験台。現在は水・金・通貨・そうめん・概念の循環を2D / 3Dで操作。 | このサイト | FluidFullSpeedSimulation · DRAgoWing · ONTO · PySaiyanWeBoo | [開く](https://myon-bioinformatics.github.io/tools/#simulation) |
| 🧠 リポジトリ地図 | どのリポジトリがどのファイルを写して使うか。vendor.lock.json と Aoi の subtree から公開ごとに描き直す。 | このサイト | ONTO · DRAgoWing · PySaiyanWeBoo | [開く](https://myon-bioinformatics.github.io/tools/#repo-map) |
| 🎵 音楽スタジオ | 歌詞・コード進行・曲順を組んで作曲。4 種の試験音を無加工・LPF・HPF・BPF で聴き比べる。 | このサイト | SciSeqInfSuites · DRAgoWing · PySaiyanWeBoo | [開く](https://myon-bioinformatics.github.io/tools/#listen) |
| ⚛️ 分子ビューア | PDB・mmCIF・SDF・XYZ か PDB ID の原子を 3Dmol で回し、📏 SSIS が距離を数え図に。ファイルは端末の中だけ。 | このサイト | MAKIMONO · SciSeqInfSuites · DRAgoWing · PySaiyanWeBoo | [開く](https://myon-bioinformatics.github.io/tools/#molecule) |
<!-- /🧰 tools -->

1 つの道具に 1 枚のカード（`scripts/front_page.py` の `PORTAL`）です。カードの題名（絵文字 ＋ 日本語）が、カード・🚪・道具の画面の 🏠 一覧・タブの名前です。説明は 70 字以内で、開いている間は画面の掲示板にも出ます。最初のリンクは「開く →」で、書かなければその道具の `#パネル` です。ほかのリンクは関連する場所へ行き、自分の絵文字と名前を持ちます。🌐 のほかの言語の名前は `words` に書きます。道具の作り方もカードに書きます。

| 🏷️ カードの欄 | 🛠️ 作るもの |
| --- | --- |
| `build` | ほかのリポジトリが作る道具（リポジトリ・作り方・そのサイトのどのフォルダか）。公開のたびにその main から作り、`tools/<id>/` に置く |
| `make` | このサイトが作る道具。`scripts/project_pages.py` の関数（`モジュール:関数` なら `scripts/モジュール.py` の関数）の名前。関数はページか、`{置き場所: 中身}`（`#パネル` 1 つと、一緒に置くファイル）を返す |
| `record` | 公開のたびに記録するもの（`--record`）。`output` を受け取る `make` は、その記録から作る |

どれを書いても、パネル・🚪・🏠・タブ・掲示板・この表まで自動でそろいます。新しい道具を足すときは、カードを 1 件足して `python scripts/project_pages.py --refresh-lock` で表と lock を書き直します。

🧰 Tools are built for deployment by `scripts/project_pages.py --record` and placed at `tools/<card id>/`. For 📽️ 画像・スライド工房, Portfolio assembles the editor and presets using the pinned PySaiyanWeBoo package, and reads only the current Office model and PPTX shell from the checked-out Ironmate revision. It does not run the old Ironmate site builder. Other external tools still build from their configured repositories; a tool that could not be built shows a ⏸ panel. Ironmate's project metadata is in `project-ironmate.json`.

## 🚀 公開リポジトリ

サイトの Projects は、公開・非アーカイブのリポジトリが対象です。名前は GitHub、**🌐 Pages** はその利用ガイド、**📄** があるものはこのポートフォリオ上の記録ページです。下は同じ公開リポジトリをテーマ別にしたもので、説明は各リポジトリの GitHub 説明（またはこのリポジトリのキュレーション）に沿っています。最新の所属・URL は `api/repos.json` が正本です。

### このサイト・紹介

| リポジトリ | 一言 | 🌐 Pages |
| --- | --- | --- |
| [myon-bioinformatics.github.io](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io) | このポートフォリオ | https://myon-bioinformatics.github.io/ |
| [myon-bioinformatics](https://github.com/myon-bioinformatics/myon-bioinformatics) | プロフィール（About me for everyone）と横断の運用ダッシュボード | https://myon-bioinformatics.github.io/myon-bioinformatics/ |

### 野球データ研究（Aoi 系）

| リポジトリ | 一言 | 🌐 Pages |
| --- | --- | --- |
| [Aoi](https://github.com/myon-bioinformatics/Aoi) | 答えより、より良い問いを探す野球（NPB）研究の枠組み | https://myon-bioinformatics.github.io/Aoi/ |
| [QueRyu](https://github.com/myon-bioinformatics/QueRyu) | NPB ページの、礼儀正しく再現可能な取得 | https://myon-bioinformatics.github.io/QueRyu/ |
| [BlueProbe](https://github.com/myon-bioinformatics/BlueProbe) | 解釈の前に、NPB ページの HTML/CSS/DOM を観察して取り出す | https://myon-bioinformatics.github.io/BlueProbe/ |
| [SakAnalytics](https://github.com/myon-bioinformatics/SakAnalytics) | シーズン指標・マジックナンバーシミュレーション | https://myon-bioinformatics.github.io/SakAnalytics/ |
| [PythDRagoras](https://github.com/myon-bioinformatics/PythDRagoras) | 説明を命題として反例と突き合わせ、規則を探す | https://myon-bioinformatics.github.io/PythDRagoras/ |
| [DRAgoWing](https://github.com/myon-bioinformatics/DRAgoWing) | 研究記録を再判定せず、Plotly.js の報告や図にする | https://myon-bioinformatics.github.io/DRAgoWing/ |
| [NagoyAction](https://github.com/myon-bioinformatics/NagoyAction) | 研究パイプラインを TOML で一度定義し、手元と Actions で同じコマンドを回す | https://myon-bioinformatics.github.io/NagoyAction/ |

### 生命科学

| リポジトリ | 一言 | 🌐 Pages |
| --- | --- | --- |
| [SciSeqInfSuites](https://github.com/myon-bioinformatics/SciSeqInfSuites) | DNA / タンパク質配列向けの、標準ライブラリだけの Python CLI | https://myon-bioinformatics.github.io/SciSeqInfSuites/ |

### 単一ファイルのツール

| リポジトリ | 一言 | 🌐 Pages |
| --- | --- | --- |
| [gh_identity](https://github.com/myon-bioinformatics/gh_identity) | GitHub CLI を観察する、標準ライブラリだけの単一ファイル | https://myon-bioinformatics.github.io/gh_identity/ |
| [xprobe](https://github.com/myon-bioinformatics/xprobe) | テキスト検索・境界ケース・失敗寄りのテスト支援 | https://myon-bioinformatics.github.io/xprobe/ |
| [yourself](https://github.com/myon-bioinformatics/yourself) | ホスト・OS・ランタイムの事実を読み取り専用で出す | https://myon-bioinformatics.github.io/yourself/ |
| [cli_args](https://github.com/myon-bioinformatics/cli_args) | CLI 引数の定義・検証・実行・出力の再利用部品 | https://myon-bioinformatics.github.io/cli_args/ |
| [markdown](https://github.com/myon-bioinformatics/markdown) | 標準ライブラリだけの Markdown ユーティリティ | https://myon-bioinformatics.github.io/markdown/ |
| [ascii_artist](https://github.com/myon-bioinformatics/ascii_artist) | ASCII アートとテキスト図の生成・変換・配置 | https://myon-bioinformatics.github.io/ascii_artist/ |
| [Err-o-RoadRunner](https://github.com/myon-bioinformatics/Err-o-RoadRunner) | 失敗が起きるまで待ってから、FOUND / NOT FOUND / HINT を出す | https://myon-bioinformatics.github.io/Err-o-RoadRunner/ |
| [nvd_nist_known_vulns](https://github.com/myon-bioinformatics/nvd_nist_known_vulns) | NVD CVE API 2.0 の、標準ライブラリだけのクライアント | https://myon-bioinformatics.github.io/nvd_nist_known_vulns/ |
| [OneLaunchNumerousModules](https://github.com/myon-bioinformatics/OneLaunchNumerousModules) | bash/zsh のワンライナーと、標準ライブラリのツール起動、閉じたネットワーク向けのダイヤル | https://myon-bioinformatics.github.io/OneLaunchNumerousModules/ |

### 文書・画像・UI・資産

| リポジトリ | 一言 | 🌐 Pages |
| --- | --- | --- |
| [Ironmate](https://github.com/myon-bioinformatics/Ironmate) | Markdown→PPTX、既存 PPTX の編集、Image / Slide Studio | https://myon-bioinformatics.github.io/Ironmate/ |
| [PySaiyanWeBoo](https://github.com/myon-bioinformatics/PySaiyanWeBoo) | 静的ページ向けの共有 CSS テーマと UI 部品（標準ライブラリの 1 モジュール） | https://myon-bioinformatics.github.io/PySaiyanWeBoo/ |
| [CaChereCyCle](https://github.com/myon-bioinformatics/CaChereCyCle) | アイコンや概念図などの公開資産を JSONL にまとめ、片付けて再利用する | https://myon-bioinformatics.github.io/CaChereCyCle/ |

### LLM / MCP

| リポジトリ | 一言 | 🌐 Pages |
| --- | --- | --- |
| [MAKIMONO](https://github.com/myon-bioinformatics/MAKIMONO) | クロスランタイムの機能統合。必要な道具を呼び出す | https://myon-bioinformatics.github.io/MAKIMONO/ |
| [TalkCompress](https://github.com/myon-bioinformatics/TalkCompress) | 読む相手にとって意味が残る、短い表現の実験 | https://myon-bioinformatics.github.io/TalkCompress/ |

### 検証・シミュレーション

| リポジトリ | 一言 | 🌐 Pages |
| --- | --- | --- |
| [BrowserTestKit](https://github.com/myon-bioinformatics/BrowserTestKit) | Playwright のクロスブラウザ検証と、スクリーンショット証拠 | https://myon-bioinformatics.github.io/BrowserTestKit/ |
| [FluidFullSpeedSimulation](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation) | このポートフォリオの「4次元ポケットシミュレーション」でも記録を使う公開リポジトリ（GitHub 説明文は未設定） | https://myon-bioinformatics.github.io/FluidFullSpeedSimulation/ |

### オントロジー

| リポジトリ | 一言 | 🌐 Pages |
| --- | --- | --- |
| [ONTO](https://github.com/myon-bioinformatics/ONTO) | オントロジー関連リポジトリをつなぐ索引 | https://myon-bioinformatics.github.io/ONTO/ |
| [TaxOntOy](https://github.com/myon-bioinformatics/TaxOntOy) | Taxonomy × Ontology | https://myon-bioinformatics.github.io/TaxOntOy/ |
| [TopOntoLogy](https://github.com/myon-bioinformatics/TopOntoLogy) | Topology × Ontology | https://myon-bioinformatics.github.io/TopOntoLogy/ |
| [OnTautoLogy](https://github.com/myon-bioinformatics/OnTautoLogy) | 標準ライブラリの graphlib による知識グラフ（順序・閉路・オントロジー検査） | https://myon-bioinformatics.github.io/OnTautoLogy/ |

## 🎨 見た目とブランド

ツールページの見た目は、ピン留めした PySaiyanWeBoo の CSS 層（`tokens → base → components → themes/modern`）と `ui-*` クラスでそろえています。プロジェクト一覧の初期表示も `modern`（`site.xml`）で、ヘッダーから `xml-like` / `json` / `markdown` / `github-like` に切り替えでき、選択はブラウザの local storage に残ります。色テーマも PySaiyanWeBoo のパレットです。

このサイト自身のアイコンとファビコンは `assets/brand/` です（プロフィールアイコン、16 / 32 / 48 の PNG、`favicon.ico`、`manifest.webmanifest`）。記録と切り出しの注記は [docs/brand-assets.md](docs/brand-assets.md) にあります。

他の公開リポジトリの利用ガイドからは、🏠 ポートフォリオとしてこのサイトへ戻るリンクが置かれているものがあります。ガイド側の `docs/guide.page.json` や favicon 一式は各リポジトリが持っており、このリポジトリがそれらを配布しているわけではありません。

🎞 利用ガイドの公開 GIF デモは Projects 内の `#guide-demos` に集約します。正本の保存先は Portfolio の `media/guide-demos/<repository>/NN.gif`、登録簿は `docs/guide-demos.jsonl` の一つです。移管済みの `stored` 行は元コミット・Git blob SHA・容量・ラベルを固定し、公開時はローカルの原本を照合して同じ相対パスに配布します。移管未完了の行だけが既存の `--record` で QueRyu を利用します。`--stage` では移管済み画像を通信なしで確認できます。公開先の古い管理対象 GIF は削除し、生成した `manifest.jsonl` は公開成果物にだけ置きます。検証済み画像を PSWB のタブで切り替え、リンク先は従来の利用ガイドです。`media/pages/` は生成したカード見本、`docs/evidence/` と `test-results/` は技術・CI 証跡として分離します。元ガイドの GIF タブと公開専用資産は集約先が公開・確認できてから撤去し、README・CI と兼用する証跡は保持します。

## 🎛️ Display mode

- Default mode is **modern**
- Set `defaultViewMode` on the root of `site.xml` to `modern`, `xml-like`, `json`, `markdown`, or `github-like`. The build embeds it in the page; the browser needs no configuration request.
- Users can switch mode from the page header, and their choice is saved in browser local storage.

`site.xml` also determines the front page's section order. Keep each built-in section (`intro`, `profile`, `projects`, `ai-highlights`, `tools`) once, and place up to eight Markdown documents between them as needed. The build reads elements in source order; unknown sections, duplicate IDs, missing document fields and invalid defaults fail the build. Markdown stays in `.md` files and uses the pinned markdown.py renderer; PSWB supplies HTML components and assets. The XML contains placement and references, with no action expressions or additional rendering engine.

```xml
<document id="weekly" title="🗓️ 週次ノート" source="docs/weekly-view.md" />
```

Move that element before `<section id="tools" />` to put the weekly note above Tools. The manifest is a build input and is not published as a runtime resource.

Every page’s shared header (`add_site_chrome()`) gets its animated face from PSWB’s Python `component_parts("gaze-avatar")` API. Project URL buttons use the same pinned PSWB release’s `copyText` helper. Reusable interaction changes belong in PSWB; the portfolio owns placement, labels and project data.

---

## 🚀 ローカルで見る

`index.html` はリポジトリに含まれないので、先にサイトを生成してから公開します。

```bash
git clone https://github.com/myon-bioinformatics/myon-bioinformatics.github.io
cd myon-bioinformatics.github.io
uv run --locked python scripts/project_pages.py --stage .generated-site
python -m http.server 8080 --directory .generated-site
# → http://localhost:8080
```

他リポジトリから組む道具（DRAgoWing のヒートマップなど）を同じ形で見るには、そのリポジトリを `.test-deps/<name>` に置いてから `--stage` します。💬 チャットの 🔌 MCP サーバーのテストは、MAKIMONO を `.test-deps/MAKIMONO` に置くと走ります（CI はコミットを固定）。置けないときは ⏸ ページのままです。生成コマンドの詳細は下の Shared asset generator entry points を参照してください。

`--record` も取得済みの `.test-deps/<name>` と `.test-deps/flow/<name>` を使います。未取得なら既定ブランチを一度だけ clone して残し、実際のコミットを各 receipt に記録します。同じ実行中に参照先を取り直さず、4次元ポケットシミュレーションとヒートマップが共有する DRAgoWing も再利用します。Pages は録画に使った同じソースで CPython・RDF・Pyodide の接続テストを通してから公開します。ローカルで別の版を試す場合は、対象の checkout を明示的にそのコミットへ切り替えてください。
ローカルの未コミット編集は保持されます。receipt のコミット ID はその編集内容を識別しないため、公開と同じ再現性が必要な検証にはコミット済みの checkout を使います。

### 🧭 絵文字の経路と命題を書く

[`tests/test_front_page.py`](tests/test_front_page.py) の経路テストは、絵文字の操作経路と、成立させたい名前付き命題を組にして追加します。現在は 🏠 から大阪・名古屋・🏫 Quiz School を訪れて戻る経路を対象にしています。たとえば `🏠 ↔ 🏮` の宣言は次の形です。

```python
pytest.param("🏠 ↔ 🏮", {
    "success": {"col": "ok", "op": "==", "value": True},
    "arrival": {"col": "emojis", "op": "covers_nonempty", "value": ["🏮"]},
    "round_trip": {"col": "emojis", "op": "sequence_equals", "value": ["🏠", "🏮", "🏠"]},
    "verified": {"col": "verification", "op": "set_equals", "value": ["url+marker"]},
}, id="osaka")
```

同じアダプターで `🏠 → 🏮 → 🏯 → 🏫 → 🏠` も実行します。各宣言に URL・セレクター・クリック手順を書く必要はありません。アプリ固有の対応付けは `portfolio_trail` fixture に置き、生成済み HTML のリンクを PySaiyanWeBoo の `page_doors` で読み取ります。入口以降は実際のリンク・🚪・🏠 を操作し、テーマと画面の表示を確認します。

BrowserTestKit が経路を解決・実行して証跡を検証し、PythDRagoras の `compare_conditions` が各命題を評価します。判定用の処理をこのサイトに複製しません。`sequence_equals` は再訪を含む順序をそのまま比較し、`covers_nonempty` は空の必須集合を合格にしません。320/1280px × github-like/terminal の各条件で、経路ごとに一度だけ実行し、その証跡を命題評価と異常系の再検証に使います。元の計画・証跡・命題・判定は `test-results/route-trail/` に保存され、既存の browser evidence artifact に含まれます。

命題は上の構造化された条件として指定します。失敗した経路の完了済み部分も保存でき、証跡の不整合と命題が成立しないことを区別します。これは証跡の整合性検査であり、任意の JSON の真正性を証明するものではありません。

---

## 🧑‍🎤 About me (short)

[Introduction (English)](docs/intro.md) · [自己紹介（日本語）](docs/intro.ja.md)

- Skills (JP): https://myon-bioinformatics.github.io
- Tips (JP): https://qiita.com/myon-bioinformatics
- Career (JP): https://job-draft.jp/users/58541
- Composer Portfolio: https://www.youtube.com/@freez-myon
- Wantedly: https://www.wantedly.com/id/myon123

---

## 🔄 カードの手入れ

掲載対象は `api/repos.json`（毎日の Update repos API）が決めます。説明文・追加トピックを足すときは [docs/intro.md](docs/intro.md) の 📦 Projects の TOON 表を直し、`uv run --locked python scripts/project_pages.py --refresh-lock` で `projects.json` を書き直します（形は [docs/ssot.md](docs/ssot.md)）。ピン留めリポジトリからカードを自動生成する処理はなく、`projects.json` を定期更新する workflow もありません。

---

## 🎞️ Browser evidence

![Portfolio search and tag filter, the ⚙️ display modes and colours, then the tools (📍 map pins, 🧾 test report, 🎞 GIF, 📄 HTML import, 🪐 worlds) in Chromium](docs/evidence/browser.gif)

🗓️ 2026-11-07 · 🧭 Chromium 153 · 🐧 Linux · 🎞️ 2026-11-29 (Chromium 158) · receipt [`docs/evidence/browser.json`](docs/evidence/browser.json)

| 🧪 Suite | ✅ | ⏭️ | 📝 |
| --- | ---: | ---: | --- |
| Playwright Test, generated site (`playwright.generated.config.js`) | 91 | 1 | |
| Playwright Test, source tree (`playwright.config.js`) | 90 | 2 | |
| `pytest tests` | 105 | 0 | +1 local-only: Python/Node browser path differed because this machine aliases Chromium revisions |
| `tools/portable_playwright.py` / `.mjs` (project catalog) | 11 + 11 | | |
| 🎞️ evidence GIF shots | 10 | | 🪄 4次元ポケットシミュレーション needs the recorded FFSS / DRAgoWing build, so it is not in the local GIF |

🌐 Avatars and badges are external and were refused (listed per shot in the receipt).
📦 The shared Web UI is one git dependency following main (the `pages` group in `pyproject.toml` → PySaiyanWeBoo, resolved to one commit in `uv.lock`; `uv run --locked --only-group pages` installs it); `pswb-assets.lock.json` records that commit and the SHA-256 of what that generator writes (`tools/vendor/pswb/`); the 🧰 panels are built from this repository's own source and are not in it, so a change to a tool no longer touches the lock. The front page (`index.html`) is built by `scripts/front_page.py` from `profile.json`, `api/repos.json` and `projects.json`: the profile and projects in each display mode (cards, XML-like, JSON, Markdown) are rendered in Python, and the colour themes are PySaiyanWeBoo's palettes. It is not in the lock, because the repository catalog is refreshed by a workflow. None of these files are kept in git: the Pages build writes them, `uv run --locked python scripts/project_pages.py --stage .generated-site` writes the whole site for tests and local previews, and `--refresh-lock` rewrites the lock after the pin moves. To move the pin, run `uv lock --upgrade-package pysaiyanweboo`, review the resolved commit in `uv.lock`, and refresh. The three vendored copies of `web_ui.py` (two generators and a 92 KB adapter) are gone.

🔁 Re-record (the site as CI builds it; 🧾 the plan is the receipt's):

```sh
uv run --locked python scripts/project_pages.py --stage .generated-site
uvx --from git+https://github.com/myon-bioinformatics/BrowserTestKit evidence-gif docs/evidence/browser.gif --serve .generated-site --force
```

📱🧰📚 Home-screen shortcuts, the tool pages and the project pages with their recorded runs, in Chromium (recorded before the 🤖 stubs were removed):

![Portfolio home-screen manifest and icons, tile labels, start_url, the HTML import page, the demos and every project page with its recorded run, in Chromium at 392×840](docs/evidence/home-screen.gif)

🗓️ 2026-11-13 · `uv run --locked --only-group browser python -m pytest tests/test_site.py -k home_screen` writes `test-results/home-screen/home-screen-shortcut-<UTC>.gif` (CI keeps it in the browser evidence artifact); copy the newest one to `docs/evidence/home-screen.gif` to update this.

### 🧰 Tools の共通ヘッダー（電光掲示板・時計・☰ ⋯ ⭐ ⚙️）と 🚪 ドア to ドア

🧰 Tools のページは、どれも同じヘッダーとサイド、そしてフッターの 🚪 プルダウンを持ちます（`add_site_chrome` の 1 か所で付けるので、ページごとの作り込みはしません）。ワールドのページは同じ部品でできた自前のヘッダーとサイドを持つので、足りない 🫧 とフッターだけを足します。ワールドの中の移動（階・土地・街）は 🛗、道具から道具へは 🚪 です。📟 掲示板に流す説明は、カードの文、なければページの `<meta name="description">`、どちらもなければ仮置きの汎用の一文（ページ名＋「🚪 でほかの道具へ、🏠 で一覧へ。」）です。

| | |
|---|---|
| 📟 | 電光掲示板：`TOOLS`、時計（`hh:mm:ss`）、🧰 Tools のカード名が流れる |
| 📟 🪐 | ワールドを開いている間は、その空間の掲示板（`TRAVEL`・`INFO`・`PARALLEL`：時計・「あと N 分」・ゲージごと）がこの位置に入り、掲示板は画面に 1 つ（`scripts/world_shell.py` の `HEADER_JS`） |
| 🏠 | 🧰 Tools のカードへもどる |
| ⭐ | ☰ で ☆ を付けた場所（ページや見出し）の一覧。このブラウザに保存し、どの道具のページからでも開ける |
| ⚙️ | ⏯️ 掲示板を止める ・ 🌐 アイコンの言葉（11 言語。保存。ワールドもこの 🌐 に従い、ワールド自身の 🌐 は 🧰 Tools の中では出さない） ・ 📜 復活の呪文（このサイトの設定を 1 つの呪文に：🎨 💻⇄📱 🌐 ⭐ 表示モード 📍 ピンと各ワールドの ⭐ 🌐 🏷️ 🫥 🎒 🧙 冒険。🔮 で戻して再読み込み。冒険を移すのはここだけ。キーは `project_pages.py` の `spell_keys`、チェックリストの下書きは含めない） |
| ☰ | そのページ固有：このページ自身（📍）と見出し（`h2`）、ページが足した行。ほかの道具は並べない（移動は 🚪） |
| ⋯ | この画面の操作：⬆️ 先頭へ ・ ⬇️ 末尾へ |
| 🚪 | ドア to ドア：フッターのプルダウンで、トップページから 1 遷移で行ける全ページへ（🏠 でカードへ）。行はトップページのリンクそのものを読んで作る（PySaiyanWeBoo の `page_doors`）ので、カード・カードのリンク・プロジェクトを足せば増える。名前はリンクの上の見出しで付く（例：`🧰 Tools` の下に `🪐 仮想・拡張エリア › 🗼 パラレル東京`、`🚀 Projects` の下に `Aoi › 🌐 Pages`）。ヘッダーとは別の部品で、PySaiyanWeBoo の共通機能 Door-to-Door のプルダウンだけの形（`door_html(compact=True)` / door.css / door.js）をそのまま使っている（「戻る」で戻っても今のページの表示に戻る）。何も保存しない |

絵文字は用途に応じて key-value で足せます（`href`＝リンク、`links`＝リンクの一覧、`body`＝ひとこと。`slot` は `head` か `side`）。
トップページは 🔗（GitHub などのリンク）を足しています。🧰 1 つの画面（`tools/`）は何も足しません（行き先は 🚪 に全部あります）。

```python
add_site_chrome(page, 'index.html', {'🔗': {'label': 'リンク', 'label_en': 'Links', 'links': [{'label': '🐙 GitHub', 'href': 'https://github.com/myon-bioinformatics'}]}})
```

![Tools の共通ヘッダー：☰（このページと見出し）で ☆ を付け、⭐ に並び、🌐 を English にして次の道具へ移っても両方が引き継がれ、⭐ から見出しへ戻る（Chromium 560×480）](docs/evidence/tools-chrome.gif)

🗓️ 2026-11-27 · `python tests/world_browser.py ToolChromeTests` writes `test-results/tools-chrome/tools-chrome-star-and-language-<UTC>.gif`; copy the newest one to `docs/evidence/tools-chrome.gif` to update this.
![ドア to ドア：フッターの 🚪 プルダウンで GIF工房 → 4次元ポケットシミュレーション、ブラウザの「戻る」でも表示が付いてきて、同じドアをもう一度開け、見出し 2 つ下の「🪐 › 🏫 学校」（狭い画面では見出しは絵文字だけ）へ。そこから 🛗 で「🌍 村 › 🌲 森」「🗼 パラレル東京」へ動くと 🚪 の表示も付いてきて、🏠 でカードへ（Chromium 560×480、名称変更前の記録）](docs/evidence/door-to-door.gif)

🗓️ 2026-11-29 · `uv run --locked --only-group browser python -m pytest tests/test_site.py -k door_to_door` writes `test-results/door-to-door/door-to-door-pulldown-<UTC>.gif`（`docs/evidence/door-to-door.gif` へコピー）。
部品は PySaiyanWeBoo（`component_parts('chrome' | 'door' | 'gaze-avatar')`・`door_html(foot=True)`・`add_part`・`stamp_page_size`）、ポートフォリオ側は指定だけ：`scripts/project_pages.py`（`tools_site` / `front_doors` / `add_site_chrome`）。同じテストが、どの道具を開いてもヘッダーとフッターの位置・文字・余白が 🏠 と同じであることも確かめます（道具の CSS が共通部分に漏れない）。

### 🎥 Tools カードの動く見本と 🗓️ 週次ノート

- 🎥 🧰 Tools の各カードにも、🚀 Projects のカードと同じ動く見本（GIF）が付きます。絵を押すと、その道具が開きます。絵があるカードでは、文字のリンクは開き先が複数ある（似た道具が並ぶ）カードにだけ残します。公開のたびに `--record-samples` が、いま公開中の道具のページを撮ります（`media/pages/tools/<id>.gif`）。開き先が複数あるカードは、開き先ごとに 1 コマです。🪐 仮想・拡張エリアは手書きの一覧を持ちません。開き先は `scripts/world_shell.py` の `SPACES`（「開く」が最初の空間＝村）と、`scripts/world.py` で `real` の付いた階（📷 カメラの映像を背景にする AR。村の「実空間×仮想」）で、説明の絵文字も 🌐 の訳語（`WORLD_TEXT`）もそこから取ります。空間や階を足せば、カードのリンク・🚪 の行・見本のコマも増えます。最初に選択を求めるページは、カードの `tap` に書いた場所を押してから撮ります（ワールドの絵文字選び）。ページを開けなかったカードには、名前と 🎥 ⏳ のかわりの絵を付け、どのカードも同じ形にそろえます。
- 🧭 統合運用は親の公開観測を既存のカード記録時に一度取得し、同じ `tools/#operations` 内の表へ投影します。観測時刻・取得範囲・原本 SHA-256 と原本へのリンクを表示し、未取得は 0 件と区別します。依存順序、公開Artifact、CI job・失敗証跡、履歴・差分、優先確認、研究監査、公開用開発タスクとプロジェクト別実行手順も同じ観測の投影で、操作案内は引き続き `docs/operations.md` を利用します。
- 🗓️ 週次ノートは `docs/weekly-view.md`（ふつうの Markdown）です。前の週（月〜日、日本時間）にマージした PR を、毎日の Update repos API が月曜に書き直します（`scripts/repos_catalog.py --weekly`、GitHub の REST 検索）。
- 📊 ビルド時に markdown.py で HTML にし、表の数値だけの列は棒にします（`table_bars`、JS なし）。別の `.md` を載せるときは `site.xml` の表示したい位置に `document` 要素を足します。

📍 地図（実在の緯度・経度）と 🪐 仮想・拡張エリア（歩いて回る空間）は別のカードです。下は 🪐 のカードの見本そのもの（Chromium 392×704 を 240×456 に）。

![🪐 仮想・拡張エリアの動く見本: ワールドの空間と 📷 実空間×仮想を 1 コマずつ](docs/evidence/tools-sample-worlds.gif)

![Tools カードの動く見本を押すと 🎞 GIF工房が開き、戻って 🗓️ 週次ノートの表が棒で描かれている（Chromium 560×480）](docs/evidence/tools-sample-weekly-bars.gif)

🗓️ 2026-11-27 · `uv run --locked --group browser python -m pytest tests/test_front_page.py -k tools_card_picture` writes `test-results/front-page/front-page-tools-sample-weekly-bars-<UTC>.gif`（`docs/evidence/tools-sample-weekly-bars.gif` へコピー）。

### 💬 横断チャット

トップページと 🧰 Tools の画面のヘッダーにある **💬**（横断チャット）は、リポジトリ横断の道具に話しかける会話欄です（トップページでは、💬 に触れるまで 🐍 を起動しません）。PySaiyanWeBoo の共通ヘッダーの部品（`tools` の `chat`）で、どの道具を開いていても横で開いたまま使えます（幅 960px 未満では下から重なるシート。✕ で閉じても会話は残ります）。`tools/#chat` は 📇 索引と 🧾 テスト結果の取り込み（JUnit XML）をまとめたページで、開くと 💬 も開きます。「テスト結果を取り込む」の「💬 不具合を相談」は、集計と先頭100件の失敗名だけを同じ 💬 に共有し、編集できる質問を用意します。原文は共有せず、質問の送信でモデルに相談します。ページの中の Python（Pyodide）が `scripts/chat.py` を動かし、markdown.py・ascii_artist・cli_args・ontautology.py（OnTautoLogy）・olnm.py（OLNM）は `pyproject.toml` の pages グループで固定したコミットのものがそのまま動きます。

| | コマンド | 出どころ |
| --- | --- | --- |
| 📍 | `/here` | いま横で開いている道具（画面が、道具の名前・自己紹介・見出しをメッセージと一緒に渡す）。🤖 `/ask` もこれを踏まえるので、「この道具の使い方は？」と聞ける |
| 📝📊 | `/md` `/table` | markdown.py（表示・数え上げ・CSV→表） |
| 🎨📦🔀 | `/ascii` `/box` `/flow A, B > C` | ascii_artist（banner・枠・流れ図と Mermaid） |
| 🗂 | `/compress` | TalkCompress の ShorthandSessionEdge（公開時に記録）と markdown.py の compact_llm_output |
| 🔌 | `/mcp 道具 {JSON}` | MAKIMONO のプロンプト実験が広告する道具（✅ tools/call／❌ 断る） |
| 🧬🎯 | `/onto ギター` `/onto 撥弦 + フレット` `/guess` | OnTautoLogy の `define_concepts`（属＝似たものと共通・種差＝決め手）と `roundtrip_elements`（要素から逆引き）。台帳は全リポジトリの `concepts-*.json`（ontautology-concepts/1、索引のコミットの raw）。🏷 台帳の `names`（略称・英名・別名・読み・絵文字略称）でも引ける（`/onto 中日`・`/onto 🐯`）。`絵文字略称/根拠:🐯` は台帳の `name_basis` の強い順（同じ ＞ 代用 ＞ … ＞ 親会社）で、取り合う 🦅 は強い方（楽天）へ、見出しの顔は取られていないいちばん強いもの（ソフトバンクは 🐶）。同じ強さで重なる名前は候補を並べる。🎯 は y / n / ? で回答。食い違いを 1 回まで許し、最後の候補名に y と答えると確定 |
| 🧷 | `/olnm ls git` `/olnm show gp` `/olnm calc 6 mul 7` | OLNM の olnm.py そのもの（探す・読む・もしかして・電卓）。ワンライナーの実行は端末で（入れ方の 1 行を返す） |
| 🔎👀 | `onto` `/find --kind jsonl` `/show REPO/PATH` | 公開時に `--record`（チャットのカードの `record`）で取得した JSON / JSONL の索引（`media/chat/index.json`）と、そのコミットの raw |
| ⌨️ | `/flwo` → `/flow` | cli_args の「もしかして」 |
| 🤖 | `/ask 質問` | llama.cpp（wllama 4.0.0、jsDelivr）が Qwen3.5-0.8B（Q4_0、約 560 MB、Hugging Face）を端末の中で動かす。初回だけ読み、あとはブラウザが保存。🔥 💬 を初めて開くと「先に温めますか？」の吹き出しが出て、🔥 温める なら質問の前に重みと /ask の頭（案内・コマンド・リポジトリ・道具）を 1 度読んでおく（あとで なら最初の /ask で読む）。GitHub Pages は COOP/COEP を返せないので CPU は 1 スレッド、WebGPU があれば GPU。考えた過程（reasoning）を書いたときは 💭 で引用して見せる。📚 質問が名指すもの（リポジトリ名・頭文字の略称 OTL / PSWB・要約の単語・見つかるファイル、台帳の概念と 🏷 別名）だけを、README の要約（`api/repos.json`、索引の `repos`）・属＋種差・ファイル名としてシステムに渡す（文脈は 2048 トークン） |

📇 索引（`tools/#chat`）は olnm の検証ガイドと同じ PySaiyanWeBoo の runbook（検索・状態の絞り込み・記録の JSON 保存）で、各例の 💬 送る を押すと 💬 が開いて送られます。

検索結果の「0 件」は索引内の一致件数です。検索範囲に部分取得・取得不可のリポジトリがあれば、結果にも表示します。

![The cross-repo chat in Chromium: Pyodide runs scripts/chat.py — a flow, a typo, MCP checks, the onto index, /show, /compress, raw HTML kept as text, 🤖 /ask through llama.cpp (on a tiny random test model, so its words are noise), and a step sent from the index](docs/evidence/chat.gif)

#### 🔥 実行環境は先に、モデルは送信してから

- 🐍 Pyodide は道具のホームなどで Web Worker 上に起動します。起動や応答の間も画面操作を妨げません。
- 入力欄を操作すると wllama の実行環境だけを準備します。ヘッダーのチャットを開くだけではモデルを取得しません。省データ設定や 2G・3G 回線ではこの準備を省きます。
- 🤖 モデル（約 560 MB）は、チャットで `/ask` を送るか、ワールドの「もっと話す」で質問を送ったときだけ読み込みます。入力中や例に触れただけでは取得しません。進み具合は回答欄に表示します。
- ⏳ 準備中かどうかは見て分かります。💬 のボタンには、ステータス行の先頭の印（💤 → ⏳ → ✅、失敗は ⚠️）がそのまま付くので、閉じたままでも分かります。ステータス行の下にはゲージが出ます。🐍 の起動中は量の分からない「動いている」だけの棒、🤖 モデルの読み込み中は読み込んだ量の棒です（作り物のパーセントは出しません）。印とゲージは PySaiyanWeBoo のチャット部品のものです。
- 💬 会話と取り込んだテスト結果の要約は、そのページを開いている間だけ使います。再読み込み後の復元や履歴の書き出しは行いません。以前にブラウザへ保存した履歴は読み込まず、削除や移行もしません。

![チャットの準備中が見える：💬 に 💤、開くと ⏳ と量なしのゲージ、✅ で消え、/ask を送るとモデルの読み込みが 50% のゲージで見える（Chromium 560×480、Pyodide と wllama は読み込みを止めておける代役）](docs/evidence/chat-gauge.gif)

```sh
uv run --locked --only-group pages python scripts/chat.py "/flow 入力, 履歴 > 圧縮 > 出力"      # 💬 the same reply in the shell
uv run --locked --only-group pages python scripts/project_pages.py --record .generated-site  # 📼 every card's recording: 🔎 the cross-repo index (GITHUB_TOKEN), 🌊, 🧠, 🧰
uv run --locked --only-group browser python -m pytest tests/test_site.py -k chat_in_chromium   # 🎞 test-results/chat/chat-conversation-<UTC>.gif（/ask は 1.2 MB の stories260K で。CHAT_MIRROR=DIR で通信なし）
```

### 🪄 4次元ポケットシミュレーション

[`tools/#simulation`](https://myon-bioinformatics.github.io/tools/#simulation) は物理・化学・生命・経済・情報・確率の実験を受け入れる共通入口です。現在操作できるのは流体・資金・概念などの循環モデルで、ほかの分野は正規提供元と共通操作の接続を検証してから追加します。計算処理は専門リポジトリに置き、操作・Worker・再生は既存の PSWB pylab、可視化は DRAgoWing、結果の文書は既存のリッチMarkdown経路を再利用します。静的な計算に再生操作は強制せず、実験ごとに必要な表示・操作だけを使用します。旧 #flow への別名や新しい公開ページは作りません。内部の flow_lab.py と media/flow は循環モデル専用のままです。

🏛️ モニアック式の実験台と 🧠 知識の流れは 1 つの回路です。📜 TTL の槽（`<urn:ffss:tank:…>`）と管（`<urn:ffss:link:…>`、`f:rate`・`f:tau`…）を、ページの別室（Web Worker）の Pyodide が 🐍 [`scripts/flow_lab.py`](scripts/flow_lab.py) を通して FFSS の `fluidlib/moniac_engine.py` でそのまま流し、DRAgoWing の `graph_figure` が 2D / 3D で描きます。🎚 ONTO に登録した変数（ε: 0 < ε ≤ 1/100、`examples/variables.ttl`）は係数に IRI を名指しして使い、値・下限・上限のつまみで動かします（外や非有限値はブラウザか Python が断る）。最初の値と範囲は ONTO の登録どおりで、つまみによる変更はその実験の TTL に反映します。実験台そのもの（Pyodide の別室・ボタン・つまみ・図）は PySaiyanWeBoo の共通部品 `pylab` で、ここは `flow_lab` とプリセットを渡すだけです。🧠 流路になるのは述語に `f:tau`（双方向の弁）か `f:direction "forward"`（片方向、矢印）を書いた関係だけで、ほかの関係は詳細に表示します。🎛 つまみ（TTL の係数）を流しながら変えても総量は ⚖️ ±0。どの Python も公開時に記録した FFSS・DRAgoWing のもの（`media/flow/python.json`）で、💴🪙⛏️ の検証済みの回路は FFSS の TTL、📋 手続きの順序は ONTO の手順ガイドから並びます。

実験ごとのGIFと説明は [FFSS の README](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation#readme) を正本とし、Portfolio では再生成・コピーしません。DRAgoWing の静止図は提供元に公開された閲覧経路を確認するまで実験台の下に残します。

![The flow lab in Chromium: Pyodide runs flow_lab.py beside FFSS's engine — the bench stepped, a knob turned while it flows, a tank stimulated, 3D, then concepts flowing](docs/evidence/flow-lab.gif)

```sh
uv run --locked --only-group test python -m pytest tests/test_flow_lab.py                          # 🐍 CPython（.test-deps/flow/ に FFSS・DRAgoWing・ONTO）
uv run --locked --only-group browser python -m pytest tests/test_flow_lab.py -k chromium          # 🎞 test-results/flow/flow-lab-<UTC>.gif（CHAT_MIRROR=DIR で通信なし）
```

### 🎵 音楽スタジオ

[`tools/#listen`](https://myon-bioinformatics.github.io/tools/#listen) は、`scripts/listen_lab.py` が作る 16 個の試験音（〰️ 正弦波 440 Hz・🎹 A メジャーコード・🌫️ シード固定のノイズ・🔇 前後が無音の 440 Hz の 4 音 × 無加工・LPF 800 Hz・HPF 2000 Hz・BPF 440 Hz）を `<audio>` と ▶ ボタンで聴き比べるパネルです。自動再生はしません。▶ を押したときだけ、一度に 1 音だけ鳴ります。主周波数・peak / rms（dBFS）・無音区間は `clips.json` の値を丸めずに表示します。

- 計算は `vendor/ssislib`（SciSeqInfSuites）の `wave.sample_wave` と `signal`（固定SHA）です。スペクトルの図は `vendor/dragowing/dragowing.py`（DRAgoWing）の `series_figure` を、`figure_svg` / `write_svg`（`vendor/dragowing/vendor/tools/stdlib_min/plotly_min.py`）で SVG にしたものです。DRAgoWing の `dragowing.py`・`plotly_min.py`・`LICENSE` は `vendor.lock.json` でピンしています。
- SVG はライト（`spectrum/<id>-light.svg`）とダーク（`spectrum/<id>-dark.svg`）の 2 種です。⚙️ 🎨 でテーマを選んでいれば（`pswb-theme`）、そのテーマの背景が暗いか明るいかで切り替わります。選んでいないとき（JavaScript なしも）は `prefers-color-scheme` に従います。文字・線と背景のコントラスト比は 4.5 以上です。グリッドとゼロ線は描きません。y が `null` のところで線を切ります。
- 指標とスペクトルは、書き出したPCM WAVをSSISの `read_wav` で再読して計算します。`clips.json` に音源の生成引数・乱数seed・フィルタQ・無音判定・窓とDFTの条件を残すので、同じ `vendor.lock.json` の実装と実行環境で音と解析値を再生成できます。振幅スペクトルだけから元の波形を復元する機能ではありません。
- WAV・`clips.json`・SVG は git に入れません。カードの `make`（`scripts/listen_lab.py:listen_panel`）が、サイトのビルド（`--output` / `--stage`）のたびに `media/listen/` に置きます。手元では `python scripts/listen_lab.py --output media/listen` で同じものを書けます。Pages のワークフローは、置いたパネルを Chromium で鳴らして確かめます。

- 音楽スタジオを開くと Portfolio の作曲画面（`#composition`）が表示されます。「Tone.js で作曲する」は 4 つのトラック（🎤 メロディ・🎹 コード・🥁 リズム・💿 効果音）を同時に鳴らします。トラックごとに 🎛 音色・🎚 トランスポーズ（半音、トラック全体）・🎹（コードを 1 音ずつ鳴らす）を選び、音を並べます。音は直打ち（`C4`・`D♭4`、🎹 のトラックは `C`・`Am7`・`Gsus4`）か数字（`I`〜`vii`、キーに従う。大文字は長三和音、小文字は短三和音）で、`null` は休符です（`-` は `m7-5` のようにフラットの意味に空けてあります）。長さは音符を後ろに付けます（`♬` 十六分・`♪` 八分・`♩` 四分・`🎵` 二分・`🎶` 全音符。`C4♩♪` のように並べると足し算で、付点になります。付けなければ八分）。コードは `I7`・`ii7`・`Vm`（= `v`）・`IVmaj7`・`♭III` のように書け、`I on ♭III` や `C/E` で低音（転回形・オンコード）を指定できます。低音が先に、根音の下で鳴ります。キーは五度圏の順に並び（隣どうしが近い調）、短調（`Am` など）ではその自然短音階の上で数字を数えます。🎹 のボタンは、最後に触れたトラックの終わりに、選んだオクターブと音の長さで音を足します（⌫ で 1 つ消す）。`Aメロ = …` の行を書いたトラックは、曲順どおりに並びます。🔁 `( … )*回数` で囲むと、その中身を繰り返します（小節でも、トラック全体でも、曲順 `(Aメロ サビ)*2` でも。入れ子も可、1〜64 回）。トラックの 🔁 にチェックを入れると、そのトラックを、ループしない一番長いトラックの終わりまで繰り返します（リズムは最初からチェック済み）。再生ボタンの隣の 🔁 は曲全体で、曲が終わるたびに最初から鳴らし直します（■ で止まります）。💾 は曲を MusicXML（`song.musicxml`）で保存し、📂 で開き直せます（トラック = `<part>`、キー・テンポ・トランスポーズ・打った文字を保持）。DTD 付きの MusicXML は読みません。「🎧 試聴する」を開くと、同じ画面で試験音を聴き比べられます。曲の計算は Python で、ページの中（Pyodide）で動きます。曲順の並び替えは QueRyu（`queryu.arrange_text`）、音名・キー（♭/♯、長調・短調）・数字・コードの構成音と低音・音符の長さ・トランスポーズと時間割は SciSeqInfSuites（`ssislib.signal.note_plan`）、MusicXML の読み書きは Ironmate（`ironlib.music_xml`）が計算し、再生とタイムラインは PySaiyanWeBoo、入力欄・操作・下書き保存は Portfolio が担当します。Pyodide は作曲欄に最初に触れたときに、Tone.js は作った曲を初めて再生するときに読み込みます。🎛 音色は MAKIMONO の Tone ビルドが登録したもの（`tone-studio.build.json` の `voices`）を選べます。波形の 4 種（〰️ sine・🔺 triangle・🟥 square・🪚 sawtooth）と、録音を鳴らす 14 種（🎸 guitar・🎹 piano・🪗 harmonium・⛪ organ・harp・🎻 violin・contrabass・flute・bassoon・🎺 trumpet・french-horn・trombone・tuba・xylophone）です。それに 🥁 drums（C2 キック・D2 スネア・F♯2 ハイハット など General MIDI の鍵盤）と効果音 9 種（💿 scratch・⏪ backspin・🐕 dog・🐓 rooster・🐦 crow・🔔 bell・🚪 door・💨 swoosh・🫰 snap）です。効果音は C4 で元の高さ、ほかの鍵盤で高さが変わります。ドラムと効果音は [sonic-pi-net/sonic-pi](https://github.com/sonic-pi-net/sonic-pi)（CC0）と [karolpiczak/ESC-50](https://github.com/karolpiczak/ESC-50) の ESC-10（CC BY 3.0）の録音です。録音は MAKIMONO が [nbrosowsky/tonejs-instruments](https://github.com/nbrosowsky/tonejs-instruments)（CC BY 3.0）から取り込みます。元の録音のライセンスを確認できた楽器だけを登録しています（University of Iowa MIS、VSCO 2 CE と Freesound の CC0 録音）。音色の横の © が出どころへのクレジットで、ライセンスは録音と一緒に `tools/vendor/<楽器>.LICENSE.txt` に置かれます。

カードの文言や DRAgoWing のピンを変えるときの手順:

1. DRAgoWing のピンを動かすときは、`vendor.lock.json` の DRAgoWing の 3 行の `ref` と `commit` を新しいコミットのフル SHA にします。そのコミットのファイルを `vendor/dragowing/` に置き直し、`blob_sha` と `sha256` を書き直します。CI の Vendor lock と同じ `python -S vendor_sync.py check --manifest vendor.lock.json` で確かめられます。
2. `uv run --locked python scripts/project_pages.py --refresh-lock` で、README の道具の表と `pswb-assets.lock.json` を書き直します。カードの題名や説明を変えたときも同じです。
3. `uv run --locked python -m pytest tests/test_listen_lab.py tests/test_fleet.py tests/test_site.py` で確かめます。

### 🌍 ワールド

**🌍 ワールド**は [1 つの画面のパネル](https://myon-bioinformatics.github.io/tools/#worlds) です。フッターの 🛗 1 つで、エリアも階も移動します。一覧は「エリア › 階」で、どのエリアにいても同じです（例：`🌍 村 › 🌲 森`、`🏫 Quiz School › 校庭`、`🗼 パラレル東京`）。🌐 を切り替えると一覧も 11 言語で読めます（`🌍 Village › 🌲 Forest`。階の名前は `scripts/world.py` の `WORLD_TEXT`）。エリアは村（`#world`）、Quiz School（`#school`）、パラレル東京（`#tokyo`）、Reverse London（`#london`）、Fake Paris（`#paris`）、せやかて大阪（`#osaka`）、世界の尾張（`#nagoya`）です。この一覧は `scripts/world_shell.py` の `places()` 1 か所（`SPACES` と各ワールドの階）から作り、🪐 のカードのリンクも同じ一覧なので、🚪 にも同じ名前で並びます。ワールドの上部には、エリアや道具の一覧を別に持ちません。ページを読み直さず、直リンクやブラウザの「戻る」でも空間を切り替えられます。⭐ はヘッダーの 1 つだけです。各空間の ☰ で ☆ を付けた場所は「エリア › 場所」（例：`🗼 パラレル東京 › 神田`）として道具や見出しと同じ ⭐ に並び、そこで ★ を外せば空間の ☆ も外れます（PySaiyanWeBoo の `ui-chrome-fav`）。村のRPGや街の範囲指定、フェイクパリの消防ヒーロー活動（定型会話・ドロップ/宝箱・消火ミッション・緑化）、せやかて大阪の西の名探偵調査（定型会話・ドロップ/宝箱・シャドウ現場検証・ロジックバースト・緑化）など、その場の操作は各空間に残しています。

**🐉 竜と秘宝**で、竜のいるフロアの宝箱と竜からもらえる秘宝の場所、取得条件、収集状況を確認できます。宝箱を開けたり竜との絆を最大まで深めたりすると、取得済みになります。世界の尾張では 🛗 から名古屋の街歩きへ移動できます。[ワールド探索ガイド](docs/world-guide.md)

村・リバースロンドン・世界の尾張の冒険は、このブラウザに自動で残ります（ワールドごとに `ui-world-rpg:<id>`。主人公の経験値・HP・MP は 3 つで共通）。読み直しても続きから遊べます。別のブラウザへ移すのは **ヘッダーの ⚙️ 📜 復活の呪文** 1 つだけで、色・言葉・ピンなどサイトの設定と全ワールドの冒険（経験値、装備、討伐やクエストの進捗、リバースロンドンと世界の尾張の宝箱と竜の発見・絆）が 1 つの呪文に入ります。バッグは各ワールドの `ui-world:<id>` が持ち、同じ呪文で一緒に移ります。現在位置と戦闘途中の状態は入りません。ワールドは読めない冒険（項目が変わる前のものや別のワールドのもの）を読まず、はじめから始めます。

村で拾った癒しの水は、人に使うとMPが10回復します。パリでは火に向き合って「💧 目の前の火を消す」を押すと、正面1マスの火が一つ消えます。大阪では不審な痕跡（シャドウ）に向き合って現場検証やロジックバーストで解明を進められます。昼ヶ丘のサツマイモは、人が食べると経験値が20増えます。ロンドンでは、nogardの木の看板を2回めくって「🍠 ドラゴンにあげる」を押すと、ドラゴン経験値が20増えます。いずれも同じ村のバッグから1個を使います。

探索の巻物は何度でも使えます。移動中は近くの未取得のどうぐを光らせ、戦闘中はやくそうを探します。範囲・成功率・消費ターンは、ゲーム内の説明と会話が共通の道具定義を参照します。拾ったやくそうの個数も冒険に残ります。「💡 ヒント」はターンを使わず、残りHP・MP、手持ちの回復薬、敵の予告や弱点に応じて次の一手を示します。竜の巻物はリバースロンドンで初めてドラゴンをなでると受け取り、共通メニューから何度でも同じドラゴンを呼べます。戦闘中に使うとドラゴンが敵1体を攻撃し、1ターン進みます。

話題を尋ねた定型会話と「もっと話す」の応答は、冒険全体で直近3回の話題を順番に保持します。「さっきの話」「2回前の話」「3回前の話」で同じ概念の根拠を引き直せます。冒険には竜の巻物の入手状態と話題IDが残り、質問や返答の全文は保存しません。

村人に接触するとその場で定型台詞が出ます。道具屋ではサツマイモの贈り先を尋ねられます。村人やドラゴンの「もっと話す」から自由文を送るときだけ、横断チャットと共通のwllamaで端末内生成を使います。質問に含まれる名前・別名から、ワールドの知識グラフを最大2段、5関係までたどり、会話欄の「GitHubの根拠」に該当する実装を表示します。公開時に固定済みのONTO語彙検査とOnTautoLogyの探索を使うため、質問ごとのGitHub API呼び出しはありません。

ドラゴンの原画は画像編集のドット絵で作成した20×15の `ironmate-pixel-grid/1` JSONです。「原画JSONを保存」から編集ツールに読み込めます。地図と詳細欄の画像はビルド時に同じ原画から生成されます。看板に現れたドラゴンを詳細欄でタップするとなでられます。体色と背景の塗りつぶしは同じ欄で変更・リセットできます。色を変えた状態は両形式ともv3で保存します。元の色では、消火位置またはドラゴン経験値があると両形式ともv2で保存し、そのほかは従来のv1で保存します。v1を読み込むと火とドラゴン経験値は初期状態に戻ります。どちらも手動保存です。読み込みに成功すると現在の冒険と村のバッグを置き換えます。お気に入りや表示設定は端末ごとに保持します。


```sh
uv run --locked --only-group pages python scripts/world.py example school | uv run --locked --only-group pages python scripts/world.py page - > school.html
uv run --locked --only-group samples python scripts/world.py record media/world --force     # 🎞 demo GIFs from real Chrome
uv run --locked --only-group browser python tests/world_browser.py -v                      # 🧪 every world in Chromium
```

**🏫 Quiz School**は教室・校庭・理科室・図書室・情報実習室の 5 階です。歩いて住人と話し、おとしものを拾い、鍵とクイズで宝箱を開けます。🏆 学習手帳は取得・宝箱・正答と初回の経験値をブラウザーに記録し、同じ主人公の経験値へ反映します。学校データは `scripts/world_school.py`、会話・鍵・クイズの共通動作は `scripts/world_education.py` に置き、移動・🎒・🛗・ハッシュ画面は既存エンジンを使います。

📖 [教室・土地・実在の場所](docs/world-classroom.md) · [動き](docs/world-motion.md) · [共有掲示板](docs/world-shared-board.md)。PySaiyanWeBoo から移しました（同じページを描きます）。

### 📍 地図URL・座標ピン留め

🧰 Tools → **📍 地図URL・座標ピン留め** (`tools/#maps`) で、緯度・経度からApple MapsとGoogle MapsのURLを生成できます。地図URLからの座標入力、端末内のピン保存・解除、地点リンクのコピー、端末の共有メニューに対応します。共有先は保存操作なしで同じ座標を開けます。ピンはブラウザごとの保存で、端末間では同期しません。保存やコピーが許可されていない場合は画面に表示します。

![📍 地図ツール: 神田を選んで 350 m の範囲を作り、📌 ピン留めは読み直しても残り、🗼 パラレル東京の対応地点と行き来する（Chromium 392×872）](docs/evidence/maps.gif)

パラレル都市 (`tools/#tokyo`) 内の東京21地点と相互に移動できます。画面・ピン留め・共有・地点リストは固定済みPSWBの座標部品（`coordinates_html(spec)`）で、このリポジトリが渡すのは東京の地点と日本語の言葉だけです（`scripts/map_tool.py` の `map_spec`）。ミニチュアは `scripts/world.py` から再利用します。東京の座標はミニチュア用の概略値で、施設の正確な入口を保証するものではありません。URLだけを作るため地図APIキーは不要です。

Flutterの範囲指定も引き継いでいます。中心＋半径（25 / 100 / 350 / 1,000 / 3,000 m・自由指定）から南北東西の境界と範囲URLを生成し、半径をピン・共有リンクに保存します。初期値は100 m、「指定なし」は地点のみです。自由指定の半径は半角の数字で入れます。範囲内の東京の地点は中心からの直線距離で絞り込み、移動先から戻っても半径を保持します。「元の指定範囲へ戻る」は元の中心も復元します。範囲URLは表示範囲の指定で、円や矩形を地図上に描画するものではありません。日付変更線・極付近では表現できないApple Mapsの`spn`を省略します。

```sh
uv run --locked --only-group browser python -m pytest tests/test_maps.py -q
```

このテストはピン保存・再読込・共有先の別ブラウザ・東京の対応地点を確認し、`test-results/maps/map-links-pins-<UTC>.gif` と実行結果JSONを自動保存します。CIの `portfolio-browser-evidence` artifactにも含まれます。共有メニューはブラウザAPIへの引き渡しをテストし、実機の共有先アプリでの受信は対象外です。

BrowserTestKitの共通レコーダーでも操作プランから再生成できます（GIFと実行記録JSONを出力）。

```sh
uv run --locked python scripts/project_pages.py --stage .generated-site
uvx --from git+https://github.com/myon-bioinformatics/BrowserTestKit evidence-gif \
  test-results/maps/walkthrough.gif --serve .generated-site \
  --plan docs/evidence/maps-plan.json --timestamp --git-commit
```

GIFは操作確認用です。テストの成否はpytestのアサーションと実行結果で確認します。

## 🧪 CI evidence

The published site is static and does not need Python. The development and
test environment declares Python 3.12 or newer. Implementation and the main
suite follow the newest Python 3.x (3.15 today), which is also recommended.
The [main CI result parity job](.github/workflows/ci.yml)
checks a representative result on Python 3.12 by SHA-256 comparison against 3.15.

The catalog refresh keeps its latest-Python-3 lane using setup-uv's `"3"`
selector with `UV_PYTHON_PREFERENCE=only-managed` during environment creation.
uv tracks its latest stable release at run time; the setup-uv action remains
pinned by full commit SHA. This selects the newest stable Python 3 offered by
the uv provider selected for that run,
not an older Python already installed on the runner; it does not promise a
Python release newer than that provider knows. Other migrated CI jobs use 3.15.

[CI](.github/workflows/ci.yml) and the Python job in
[Stagehand v4 dual-SDK reference](.github/workflows/stagehand-v4-reference.yml)
produce pytest JUnit and call the parent's pinned shared failure-identity
collector. Raw artifacts are `junit-portal-py3.15` and
`junit-stagehand-python-py3.15`, retained for 14 days. Compact artifacts are
`portal-failure-identity` and `stagehand-python-failure-identity`; the shared
collector does not set `retention-days`, so repository-default retention applies. Missing or invalid expected XML fails collection; the original
test exit code remains authoritative.

The Stagehand reference checks SDK surfaces. Its separate screenshot job uses
Playwright Chromium; it does not demonstrate Stagehand agent execution. See
[docs/stagehand-v4-reference.md](docs/stagehand-v4-reference.md) for the reference scope. Pages deployment owns the
stable `evidence/latest/` screenshots described above.

### Shared browser controls

HTML Import exposes an explicit HTTP(S) source link in a new tab; pasting or changing extraction options stays local. PSWB owns `source_link`, `view_tabs`, `adopt_document`, and `navigation.js`. The portfolio vendors the pinned implementation. See [HTML Import contract](docs/html-import.md).

### Portfolio search, highlights and image evidence

- Project text search and topic filters work together in each view mode.
- AI & Tech Highlights displays public GitHub search results, or explicitly labelled curated examples when the API is unavailable. Curated examples do not claim current star counts.

Verification: `uv run --locked pytest tests` (includes the canonical-data check of `docs/ssot.md`) and, in a browser, `uv run --locked --group browser python -m pytest tests/test_front_page.py` (the front page, Python Playwright) plus `uv run --locked --group browser python -m pytest tests/test_site.py -k html_import_in_a_browser` (HTML import; `HTML_IMPORT_BROWSERS=chromium,webkit` as the Docker contract runs it). Python test dependencies are the `test` and `browser` groups of `pyproject.toml`, pinned in `uv.lock`; the brand-asset tests read images with the vendored `pillow_min` module from the parent repository's `tools/stdlib_min/` (`vendor/pillow_min.py`, recorded in `vendor.lock.json`). Animated evidence is the GIF recorded with BrowserTestKit's `tools/evidence_gif.py` (see Re-record above). The portal workflow preserves browser evidence as an Actions artifact.

## Browser suite without a Playwright install

The Docker contract and published acceptance workflows share `.github/actions/html-import-image`.
Main push builds save BuildKit dependency layers in the Actions cache; both workflows reuse them.
The lockfile pins Playwright and its browser builds, so dependency changes rebuild the browser layer.
The first build or an evicted cache downloads browsers again. Source edits reuse dependency layers;
local `.venv` and `.generated-site` directories are excluded from the Docker context.

The HTML import's browser tests are Python (`tests/test_site.py`, `-k html_import_in_a_browser`): the image installs Chromium and
WebKit through Python Playwright, and `HTML_TOOL_BASE_URL` points the same tests at the published site.

### Shared asset generator entry points

```sh
uv run --locked python scripts/project_pages.py --stage .generated-site   # the whole site; the Node browser specs serve it
uv run --locked python scripts/project_pages.py --output /tmp/portfolio-site  # the generated files only
uv run --locked python scripts/project_pages.py --refresh-lock
uv run --locked python -c "from scripts.project_pages import main; main(['--output', '/tmp/portfolio-site'])"
```

`main(argv=None)` uses process arguments when omitted and accepts an explicit argument
list after import. Both `--output` and `--refresh-lock` may be supplied together.
Normal generation verifies the installed git commit, dependency pin and all asset hashes
before writing output. Refresh only accepts the installed commit specified in the pin;
rendering or provenance failures leave the previous lock and checked-in assets intact.

## 📄 License

[MIT](license)（Copyright (c) 2023 myon）.

### 🧠 リポジトリ地図の概念枢軸

既存の `tools/#repo-map` は配置の観測を1件ずつ保持し、4次元ポケットシミュレーションと同じ固定SHAの ONTO `knowledgegraph.concept_memberships` と DRAgoWing `graph_figure(positions=…)` / `figure_svg` を再利用し、提供元・独立した概念・利用先の3列を描画します。全ての実在する役割別の参加関係を一度に `graph_figure` に渡し、DRAgoWingの色指定・辺インデックスを使ってstatement IDを対応付けます。Portfolioでは辺の経路を計算しません。`media/map/graph.json` (`repo-map/2`) に元の配置記録、観測元commit、取得不能、表示用の概念グラフ、提供元SHAを保存します。既知の機能名は明示的な複数選択の表示分類です。未分類の元ファイルも元の観測に保持します。同じリポジトリは提供側と利用側の両方に現れます。線は概念への参加を示し、左右全組合せの依存は作りません。概念を共有しても直接依存・API実行・利用候補の成立は推論しません。図を作れないときは古いSVGを残さず、観測済みの直接関係だけ表示します。新しい公開HTMLや実行依存はありません。

### GitHub Actions の運用ビュー

既存の `tools/#repo-map` に概念（配置記録）と別の運用ビューを表示する。Workflow/job/needs と SHA で確認した reusable workflow 呼出しは宣言であり、実行結果ではない。親の [fleet records](https://github.com/myon-bioinformatics/myon-bioinformatics/blob/main/docs/fleet-records.md) は別時点の証跡として元の statement ID と時刻を保持する。現行 HEAD の main/push の限定観測（最大24 workflow、各1 run/attempt）だけを gh_identity で取得し、job ID は宣言の job 名から推定しない。親の ci-failure-handoff/1 は一致する run/attempt/SHA と artifact の SHA-256 を確認してから表示する。未取得・候補・取消等は成功や停止確定としない。NagoyAction の rfp_workflow_check と xprobe の既存ロック済み YAML backend、#349 の ONTO/DRAgoWing を再利用する。公開するのは識別子・状態・ハッシュで、ログや診断本文は公開しない。全件は既存の media/map/graph.json の operations に入り、図は1 workflow周辺のみ。新規HTMLなし。
