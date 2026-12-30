# Cross-project Single Sources of Truth

This repository owns canonical public data that is shared across the myon-bioinformatics projects.

## Canonical data

| Domain | Canonical source | Responsibility |
| --- | --- | --- |
| Front-page introduction (EN / JA) | [site.md](site.md) (EN, first section), [intro.ja.md](intro.ja.md) (JA) | Edit the two Markdown versions together. The README links here rather than keeping another copy. |
| Person / skills / career | the 🧑‍💻 Profile TOON table in [site.md](site.md) → `profile.json` (generated) | Profile facts, career, and current focus. The front-page metadata and shared header use `headline`. Keep historical experience separate from current focus. Language bars follow [docs/skills.md](skills.md); Domain and Tools & Infra stay self-assessed. The parent repository's `sync_readme.py` reads `profile.json`, so its URL and shape stay |
| Repository facts | `api/repos.json` | Generated GitHub repository metadata, including `pages` (the GitHub Pages root, from `has_pages`); do not hand-edit |
| Honesty observation | `api/honesty.json` | Generated GitHub observation for 🪞 セルフ正直工房: open issues, `bug` / `limitation`, stale issues and PRs, recent CI failures, tests folders, code-scanning counts; do not hand-edit |
| Portfolio curation | the 📦 Projects TOON table in [site.md](site.md) → `projects.json` (generated) | Optional descriptions and extra topics for repository presentation (each repository's own Pages carry its guide, verification and GIF demo) |
| Public service endpoints | `services.json` | Non-derivable public endpoints, including API/static data and tool routes |

## Portfolioの編集方針

**目標：普段のコンテンツ更新は Markdown＋TOON だけで済ませる。** ページ本文・説明・見出しなど読み物は Markdown、表や数式・図・カードなど項目の構造が必要なときは既存の TOON を使う。文章で済む箇所に構造を足さず、Markdown 内の短い `toon` フェンスも使う。翻訳は同じ項目・画面に対応付け、README や公開用 HTML に同じ原稿を持たない。

以下は、普段の内容更新でいま Python や JSON を触る箇所と、Markdown＋TOON へ寄せる順番（main `70fd203`、2026-12-13 時点で確認）。手間が小さく、更新の回数が多いものから進める。既存の公開データを先に消したり、Markdown で実行経路を定義したりしない。

| 順序 | 普段の更新 | いま Python／JSON を触る箇所 | 寄せ方と残すもの |
| --- | --- | --- | --- |
| 1 | 解説ノートを足す・直す（`docs/*.md`） | ✅ 移行済み: 追加の登録は `docs/better-than-word-presets.toon` の1行。図は名前付きの `toon` フェンス（`checklist:`・`graph:` など、JSON の `kind` がそのまま見出しのキー）で書く。11本の JSON フェンスは、描画した HTML が前後で同じことを確かめて置き換えた。ダニエル電池のノートだけは、E34 の実行結果から DRAgoWing が出したフェンスとテストが1文字ずつ照合するので JSON のまま。テストは `tests/test_science_docs.py` の1件がカタログを回し、どのノートも図が描ける・`<script>` がない・このリポジトリへのリンク先がある、を確かめる。解説ノートの数式は、キーのない `toon` フェンスの1行か `math:` の TOON で書き、同じ式の MathML フェンスは置かない。手引きの MathML 例と、📂 で開いた `.mathml` は従来どおり `mathml` フェンスのまま。 | 新しい図は `toon` フェンスで書き、既存の JSON フェンスは触るときに同じ描画の `toon` へ置き換える。テストはカタログ（`preset_entries`）を回す共通の検査（描画できる、`<script>` がない、リンク先がある）に寄せ、ノート個別のテストと文面の個数の固定値は増やさない。手間は小さく、公開の形は変わらない。 |
| 2 | 🧰 道具カードの名前・説明・翻訳 | ✅ 移行済み: `docs/site.md` の 🧰 Tools の TOON（`tools` の表1行が道具1つ：並び・名前・日英の説明・まとめ先 `in`・提供元 `from`。10言語の名前は `names` の表）を直す。以前は `scripts/front_page.py` の `PORTAL` に、表示名・説明・訳語と画面 ID・提供元・ビルドや操作の定義が混在していた。 どの道具も、`tools` の1行と、`docs/site.md` にあるカードと同じ題名の原稿1枚がページになる。動く道具は原稿の `app: <id>` フェンスの位置に置かれ、説明の文章はその上下に書く（例：`docs/site.md#gif`）。道具の書き方は1つで、同じフェンスの `app:` の下に `layout[n]: 領域`、`design[n]{id,label,labels,寸法…}`、`words:`（`名前: 文`。多い道具は `_話題:` の見出しや `song_pad:` のようなまとまりで字下げでき、読む名前は `song_pad_family` のまま）、`en:`（同じ名前の英語）、`abbr:` を書く。決まった値（スキーマ・標準のデザイン・領域の順）は `tools/rich_markdown.py` の `app_designs`・`app_words` が補う（📍 地図は `docs/site.md#maps` の `words`・`tokyo`。以前は `scripts/map_tool.py` の `WORDS` と文字列。🎧 試聴と 🎼 作曲は `docs/site.md#listen-compose` の `words`（作曲は `song_` の語）・`abbr`、🎬 動画工房は `docs/site.md#video` の `words`、⚛️ 分子ビューアは `docs/site.md#molecule` の `words`・`abbr`（接触の種類の名前も。色と並びは Python）で、どれも `tools/rich_markdown.py` の `app_words` が読む。以前は `scripts/listen_lab.py`・`scripts/publish_composition.py`・`scripts/motion_lab.py`・`scripts/project_pages.py` の文字列。💬 横断チャットは `docs/site.md` の 💬 横断チャットのコマンドのページの `words`（6 の行）。🧰 画面そのもの（説明・ホーム画面の名前・撮れていないカードの一言・README の表の見出し）は `docs/site.md` の 🧰 Tools の `site`、サイト共通の 🌐 訳語（開く・本文へ移動など）は同じ TOON の `words` の表。Python に残る日本語は、ほかのページや他リポジトリの文言に合わせて読む・置き換えるための一致文字列だけ）。画面まで原稿だけでできる道具は原稿1枚で足す・作り直す（例：🪄 `docs/site.md#simulation`。ノートにある図は `gather:` で集める）。どの原稿で何が変わるかと書き方の見本は 📗 `docs/site.md#handbook`（ビルド時に原稿から集める）。 | `PORTAL` は原稿を ID で `WIRING`（提供元・`make`／`build`・保存形式・リンク・🎥 の操作）と読み合わせて作る。🪐 はトップでは1項目とし、内部の場所の名前・訳語・見本の撮影先はワールドから取得し、原稿に複製しない。README の道具の表は従来どおり生成。 |
| 3 | プロジェクトの説明・追加トピック | ✅ 移行済み: `docs/site.md` の 📦 Projects の TOON 表を直す。以前は `projects.json` を手で編集していた（2026-11-13 以降 27 回）。 | Markdown＋TOON の表を原稿にし、`projects.json` は既存の URL と形のまま生成して二重入力をなくす。受け付けるキーの検査（Ownership rules 5）は生成の前後で同じに保つ。他リポジトリも読むので形は変えない。 |
| 4 | プロフィールの文章 | ✅ 移行済み: 自己紹介は `docs/site.md` の冒頭（英語）と `docs/intro.ja.md`（日本語）、見出し・現在の関心・経歴・スキル・リンクは `docs/site.md` の 🧑‍💻 Profile の TOON 表を直す。以前は `profile.json` を手で編集していた（同 6 回）。 | 文章と表は Markdown＋TOON の原稿にし、`profile.json` は既存の URL と形のまま生成する（親リポジトリが raw で読む）。履歴や GitHub 由来の事実は上書きしない。 |
| 5 | 画面の並び・週次ノートの登録 | ✅ 移行済み: `docs/site.md` の 🗺️ Page の TOON（`view` で最初の表示、`layout` で並び・見出し・下の一行・載せる文書）を直す。以前は `site.xml` と `scripts/front_page.py` の見出しの文字列に分かれていた。 | 並びと文書の登録、見出しの文言を原稿にし、既存の入口・アンカー・公開 URL は保つ。 |
| 6 | ワールド／大阪ガイド、横断チャットの文言 | 7エリアすべて移行済み: `docs/world-school.md`・`docs/world-nagoya.md`・`docs/world-overworld.md`・`docs/world-cities.md`（東京・ロンドン・パリ・大阪）の原稿（`#` の下の TOON がワールド全体、`##` 1つが `floor:` なら1フロア、`rpg:`・`rescue:`・`detective:`・`education:` ならゲームの一部）を `scripts/world.py` の `world_manuscript` が読む。`quizzes: 名古屋の文化` は 🏫 黒板の単元名。村の土地は `land:`（テーマと種）とスポットだけを書く。ワールドのデータに Python の定数は残っていない（🏫 黒板問題は `docs/world-lessons.md` の原稿）。 chrome の文言（11言語）は `docs/world-text.md` の原稿（`WORLD_TEXT`）。ガイドのグラフ（TOON）と Markdown はどちらも `scripts/world_guide.py`／`scripts/osaka_guide.py` の生成物。横断チャットのコマンド一覧（アイコン・引数・説明・例）・入力ミスの例・MCP 道具の説明（`find`・`show`・`onto`）・ファイルの種類のアイコンと別名・返事と 🤖 /ask の案内文とチャット画面の文言（`words`。`{名前}` は `_say` やページの `word` が埋める。`script_` で始まる語はページの JS へ、`page_` で始まる語はチャットのページと 📇 索引へ）は `docs/site.md` の 💬 横断チャットのコマンドのページ（`COMMANDS`・`TYPOS`・`CHAT_TOOLS`・`KINDS`・`KIND_ALIASES`・`WORDS`）。Python に残るのは入力の読み方（🎯 の「はい」「やめる」などの答え、検索語の正規表現）だけ。 | 手間が大きいので最後。ゲーム仕様の文言を Markdown＋TOON の原稿として読む形にし、ガイドは同じ原稿から生成する（下の JSONL の節も参照）。 |

内容更新の対象外: `api/repos.json`（GitHub 観測の生成物）、`services.json`（公開先。機能追加や公開先の変更のときだけ）、`project-ironmate.toon`（Ironmate の機能メタデータ）、ロック類（`vendor.lock.json`・`package-lock.json`・`uv.lock`）、`docs/evidence/` の証跡、設定・テスト用の固定データ。Python は計算と組み立て、ESM はブラウザ動作、PSWB／RenderMarket は共有表示を担当する。🧮 表作成工房（`#simplex-cells`）は DRAgoWing の数式・ヒートマップと Ironmate の入出力を維持し、セルを先頭に組み立てる。🧊 3D工房（`#model-studio`）は既存の MAKIMONO の Plotly ESM で編集したメッシュをプレビューし、文言は `docs/site.md#model-studio` の words に置く。HTML は公開・検査用に生成する。

移行は小さく一件ずつ。既存の Markdown／TOON の読み取りと検証を再利用し、意図した文面を除いて表示・言語切替・公開データの形・リンクと操作が変わらないことを検査してから、旧原稿を取り除く。

### scripts/ の大きさと固有ドメインロジックの置き場（#622・#650・#675）

**ファイルは分けない。重複を消して縮める。** ファイルを増やさず既存を広げる方針なので、#622 の分割案（`world_*.py`・`chat_shell.py`・`molecule_lab.py`・`guide_recorder.py` など）と、文字列（`MOLECULE_SCRIPT`・`CHAT_JS` など）の別ファイル化は採らない。大きなモジュールは、同じ形のコードを1つの関数にまとめて縮める（例：🎮 RPG・救助・探偵のクエスト・バッジ・クイズ・一覧の検査は `scripts/world.py` の `_world_rows`・`_world_quests`・`_world_badges`・`_world_quizzes`、📥 チャットの取得と書き出しは `scripts/chat.py` の `_fetch_tree`、`{}`・`[]` の JSON 行は `scripts/front_page.py` の `json_lines` の1分岐、🎹 SSIS と 📝 rich Markdown の読み込みは `publish_composition._signal`・`project_pages._rich` で1回）。

- 🧮 汎用の計算（信号処理・数値解法・画面部品・汎用マークアップ）は持ち主のリポジトリの公開関数を固定 SHA（`uv.lock`・CI の `ref:`）で呼び、写しを置かない（`listen_lab.py` のフィルタとスペクトルは SciSeqInfSuites の `ssislib.signal`・`ssislib.wave`、ばねの解法は FFSS、画面部品は PSWB、汎用マークアップは Ironmate）。
- 🎮 ここに残すのは、ここでしか使わないもの: ワールドの原稿（`docs/world-*.md`）と遊び方の規則、各工房の画面の組み立て（`world.py`・`world_shell.py`・`motion_lab.py`・`listen_lab.py`）、公開ページの受け入れ試験。
- ⬆️ 他リポジトリへ移すのは、持ち主にすでに同じ公開関数があるときだけ（`gh api search/code` で確かめる）。新しい移し先は作らない。移したら旧コードと旧 import は残さない。2026-12-21 時点で、`<script>` に入れる JSON の `<` 置換は PySaiyanWeBoo にも非公開の関数しかないので、ここに残す。
- 💬 `CHAT_JS` は `scripts/project_pages.py` の Python 文字列のまま1か所に置く（`.js` を増やさず、JS は Python から組む）。チャットのコマンドの引数は 💬 原稿の `tools` から読む（`chat.parser` は語の配列をとる道具を CLI として読み、コマンド名で分けない）。

### 機械が読むJSONL

追記・差分・逐次処理をする独立レコード（一覧、観測、ログ、証跡）は、重複する定義を除いたうえで JSONL を優先する。人が直す文章・カードの構造は Markdown＋TOON のままにする。1つの設定文書や公開 API を、拡張子を揃えるためだけに JSONL にしない。既存の公開 JSON が必要なら同じ URL と形式を保ち、正本は二重にしない。

たとえばワールド／大阪のガイド（`docs/world-guide.toon`・`docs/osaka-guide.toon` と同名の `.md`）は、両方ともゲーム仕様からの生成物。Markdown は既存 GitHub 閲覧リンクのため保持し、TOON は Git へ保存せず [Pages のワールド探索ガイド](https://myon-bioinformatics.github.io/docs/world-guide.toon) と [大阪の捜査手帳](https://myon-bioinformatics.github.io/docs/osaka-guide.toon) として毎回生成する。チャット索引はこの生成グラフのバイト数・SHA-256・生成元コミットを記録し、同じファイル名で検索・閲覧・質問できる。グラフは Ironmate の `dump_toon` で TOON に書き、テストは `parse_toon` で読んで生成結果と照合する（ノード・辺・診断の順序と参照もそのまま）。元の証跡と新たな計測を混同しない。

The portfolio web manifest owns its app name, icons, scope and start URL.
Its description is derived from the manuscript's profile headline by the
same `--refresh-content` command; it is not a second profile definition.
The browser evidence GIF's date, browser, counts and digest belong to
`docs/evidence/browser.json`, rather than a copied README snapshot.

## Ownership rules

1. Change a fact in its canonical source first.
2. Consumers should read or generate from the canonical source instead of copying the same fact by hand.
3. Generated outputs may be committed, but their generated regions must be clearly marked and reproducible.
4. `api/repos.json` is generated from GitHub and is the source of truth for repository facts such as repository URL, description, language, topics, stars, and update time.
5. Projects curation is written in the 📦 Projects section of `docs/site.md` (one TOON table); `projects.json` publishes it unchanged and is rewritten by `scripts/project_pages.py --refresh-content` (a test fails when the two differ). Only `name`, `desc`, and `topics` are accepted. `name` identifies the repository; URL is owned exclusively by `api/repos.json` and even a matching redundant URL in curation is rejected. Projects membership comes from the `api/repos.json` catalog, excluding archived repositories; the candidate pool is shuffled on each page load. Curated `desc` overrides the catalog description; curated topics are combined with catalog topics. Stale curation cannot add a repository absent from the public catalog. The existing daily repos API workflow updates membership without manual card registration. A pinned-repository GraphQL dump is not a source and must not overwrite this file.
6. `services.json` owns public endpoints. README files and demos should consume service entries rather than inventing new canonical URLs.
   A repository's Pages root is a repository fact (`api/repos.json` `pages`, refreshed daily), so the portfolio links every one from there;
   `services.json` keeps the endpoints that cannot be derived (sub-pages such as Ironmate's tools and slides, MCP stubs, static data).
7. The manuscript's profile table may keep URL fields required by current renderers/generators (published in `profile.json`), but CI must enforce that those compatibility values match the canonical entries in `services.json`.

## Catalog refresh evidence (#1055)

The scheduled repos API job owns the observation timestamps in both
`api/repos.json` and `api/honesty.json`. An unchanged refresh means there is
no byte change to either file or the Pages marker; unchanged repository rows
alone do not justify suppressing a fresh honesty observation.
The producer records its own run, attempt, triggering SHA, base, target and
changed/no-op state in `repos-api-refresh-<attempt>` independently of the
optional compressed catalog delta. A failed push does not produce a successful
receipt; unavailable receipt evidence does not hide a successful push.

The Pages build/Chromium/deploy SHA gate stays unchanged for this evidence
stage. A later default-branch commit alone does not prove that the refresh
changed anything. Before using the receipt to skip builds, verify actual
changed/no-op/failed producer runs and the Pages queue with unrelated pushes,
so a no-op never cancels a needed deployment. Do not report build savings until
they are measured.

## `services.json` schema

Services are grouped by responsibility rather than encoded into flat compound keys:

- `services.account`: account/external profile endpoints.
- `services.portfolio`: endpoints owned by the portfolio repository itself.
- `services.projects.<repository-name>`: repository-specific non-derivable tool or MCP stub endpoints. Empty groups, repository URLs, repository Pages roots, and duplicate endpoint aliases are not retained.

Allowed `kind` values:

- `external-profile`: an external public profile/account URL.
- `static-data`: a static JSON/data endpoint published by GitHub Pages.
- `pages`: a distinct published feature route, not the repository's Pages root.
- `mcp-stub`: a browser-accessible MCP stub/demo endpoint under the corresponding project's Pages path.

Project `pages` and `mcp-stub` entries must map to a repository that exists in `api/repos.json`. The validator also enforces the expected GitHub Pages path prefix so repository renames/removals cannot silently drift.

## Shared repository policy and workflows

Cross-repository agent instructions and reusable GitHub Actions are maintained in the special profile repository:

- `myon-bioinformatics/myon-bioinformatics/templates/agents/<Repo>.md` (each repository's whole AGENTS.md: the parent's common head and its own 🎯 section; locked here as `AGENTS.md`)
- `myon-bioinformatics/myon-bioinformatics/templates/CLAUDE.md`
- `myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-actionlint.yml`
- `myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-pages-static.yml`

A repository's own agent rules are its 🎯 section, written in the parent; no local override. Other local files should document only the delta where practical.

## Intended dependency direction

```text
GitHub API ──> api/repos.json
           └─> api/honesty.json
                    │
projects.json ──────┼──> Portfolio / profile README / MCP / other consumers
profile.json ───────┤
services.json ──────┘

central templates / reusable workflows
                    └──> repository-local policy and CI callers
```

The goal is one authoritative owner for each fact, with many presentation layers.
