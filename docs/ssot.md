# Cross-project Single Sources of Truth

This repository owns canonical public data that is shared across the myon-bioinformatics projects.

## Canonical data

| Domain | Canonical source | Responsibility |
| --- | --- | --- |
| Front-page introduction (EN / JA) | [site.md](site.md) (EN, first section), [intro.ja.md](intro.ja.md) (JA) | Edit the two Markdown versions together. The README links here rather than keeping another copy. |
| Person / skills / career | the 🧑‍💻 Profile in [front-profile-projects.toon](front-profile-projects.toon) → `profile.json` (generated) | Profile facts, career, and current focus. The front-page metadata and shared header use `headline`. Keep historical experience separate from current focus. Language bars follow [docs/skills.md](skills.md); Domain and Tools & Infra stay self-assessed. The parent repository's `sync_readme.py` reads the same native TOON at one immutable commit; the generated public JSON URL and shape stay |
| Repository facts | `api/repos.json` | Generated GitHub repository metadata, including `pages` (the GitHub Pages root, from `has_pages`); do not hand-edit |
| Honesty observation | `api/honesty.json` | Generated GitHub observation for 🪞 セルフ正直工房: open issues, `bug` / `limitation`, stale issues and PRs, recent CI failures, tests folders, code-scanning counts; do not hand-edit |
| Portfolio curation | the 📦 Projects in [front-profile-projects.toon](front-profile-projects.toon) → `projects.json` (generated) | Optional descriptions and extra topics for repository presentation (each repository's own Pages carry its guide, verification and GIF demo) |
| Public service endpoints | `services.json` | Non-derivable public endpoints, including API/static data and tool routes |

## Portfolioの編集方針

**目標：普段のコンテンツ更新は Markdown＋TOON だけで済ませる。** ページ本文・説明・見出しなど読み物は Markdown、表や数式・図・カードなど項目の構造が必要なときは既存の TOON を使う。文章で済む箇所に構造を足さず、Markdown 内の短い `toon` フェンスも使う。翻訳は同じ項目・画面に対応付け、README や公開用 HTML に同じ原稿を持たない。

どのページをどの原稿で直すかは、📗 書き方の手引きの [🗺️ どこを直すと何が変わるか](https://myon-bioinformatics.github.io/tools/#better-than-word?edit=handbook) に、ビルドのたびに原稿から集めて出す。写しはここに置かない。直したあとに要る手順だけを書く。

| 直す内容 | 原稿 | 直したあと |
| --- | --- | --- |
| 解説ノート | `docs/*.md`。📚 に出す登録は `docs/better-than-word-presets.toon` の1行 | `tests/test_science_docs.py` がカタログを回し、図が描ける・`<script>` がない・リンク先がある、を確かめる。ノート個別のテストや文面の個数の固定値は増やさない |
| 🧰 道具のカードとページ | `docs/site.md` の 🧰 Tools の表と、カードと同じ題名のページ1枚 | 動く道具を足すときだけ `scripts/front_page.py` の `WIRING` に1行 |
| 📦 プロジェクト・🧑‍💻 プロフィール | `docs/front-profile-projects.toon` の TOON | 公開ビルドで `projects.json`・`profile.json` を生成する。Git に写しを置かず、公開 URL と形は変えない。親は同じ正本を読む。見出し変更時は `--refresh-content` で manifest も更新する |
| 🗺️ トップの並び | `docs/site.md` の 🗺️ Page | なし |
| 🪐 ワールドと各ガイド | `docs/world-*.md` | 公開時にMarkdown・TOON両形式を生成する。個別の生成確認には `scripts/world_guide.py <出力先>`・`scripts/osaka_guide.py <出力先>` を使用する。生成したガイドはGitに入れない |
| 💬 横断チャットの文言 | `docs/site.md` の 💬 横断チャット と 💬 横断チャットのコマンド | なし。Python に残るのは入力の読み方だけ |

手引きの MathML の例と 📂 で開いた `.mathml` は `mathml` フェンスのままにする。ダニエル電池のノートの図は、実行結果とテストが1文字ずつ照合するので JSON のままにする。

内容更新の対象外: `api/repos.json`（GitHub 観測の生成物）、`services.json`（公開先。機能追加や公開先の変更のときだけ）、`project-ironmate.toon`（Ironmate の機能メタデータ）、ロック類（`vendor.lock.json`・`package-lock.json`・`uv.lock`）、`docs/evidence/` の証跡、設定・テスト用の固定データ。Python は計算と組み立て、ESM はブラウザ動作、PSWB／RenderMarket は共有表示を担当する。HTML は公開・検査用に生成する。

### scripts/ の大きさと固有ドメインロジックの置き場（#622・#650・#675）

**ファイルは分けない。重複を消して縮める。** ファイルを増やさず既存を広げる方針なので、#622 の分割案（`world_*.py`・`chat_shell.py`・`molecule_lab.py`・`guide_recorder.py` など）と、文字列（`MOLECULE_SCRIPT`・`CHAT_JS` など）の別ファイル化は採らない。大きなモジュールは、同じ形のコードを1つの関数にまとめて縮める（例：🎮 RPG・救助・探偵のクエスト・バッジ・クイズ・一覧の検査は `scripts/world.py` の `_world_rows`・`_world_quests`・`_world_badges`・`_world_quizzes`、📥 チャットの取得と書き出しは `scripts/chat.py` の `_fetch_tree`、`{}`・`[]` の JSON 行は `scripts/front_page.py` の `json_lines` の1分岐、🎹 SSIS と 📝 rich Markdown の読み込みは `publish_composition._signal`・`project_pages._rich` で1回）。

- 🧮 汎用の計算（信号処理・数値解法・画面部品・汎用マークアップ）は持ち主のリポジトリの公開関数を固定 SHA（`uv.lock`・CI の `ref:`）で呼び、写しを置かない（`listen_lab.py` のフィルタとスペクトルは SciSeqInfSuites の `ssislib.signal`・`ssislib.wave`、ばねの解法は FFSS、画面部品は PSWB、汎用マークアップは Ironmate）。
- 🎮 ここに残すのは、ここでしか使わないもの: ワールドの原稿（`docs/world-*.md`）と遊び方の規則、各工房の画面の組み立て（`world.py`・`world_shell.py`・`motion_lab.py`・`listen_lab.py`）、公開ページの受け入れ試験。
- ⬆️ 他リポジトリへ移すのは、持ち主にすでに同じ公開関数があるときだけ（`gh api search/code` で確かめる）。新しい移し先は作らない。移したら旧コードと旧 import は残さない。`<script>` に入れる JSON は PySaiyanWeBoo の `pswlib.shared.script_json` を呼ぶ。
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
5. Projects curation is written in the native `docs/front-profile-projects.toon`, referenced by the 📦 Projects section of `docs/site.md`; the existing page build generates `projects.json` without a tracked copy (a test checks the staged public bytes against the source). Only `name`, `emoji`, `desc`, and `topics` are accepted. `name` identifies the repository; URL is owned exclusively by `api/repos.json` and even a matching redundant URL in curation is rejected. Projects membership comes from the `api/repos.json` catalog, excluding archived repositories; curated repositories come first, in the table's order. Curated `desc` overrides the catalog description; curated topics are combined with catalog topics. Stale curation cannot add a repository absent from the public catalog. The existing daily repos API workflow updates membership without manual card registration. A pinned-repository GraphQL dump is not a source and must not overwrite this file.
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
- `myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-*.yml` (called here: `actionlint`, `change-detection`, `evidence-commit`, `follow-main`, `junit-identity`)

A repository's own agent rules are its 🎯 section, written in the parent; no local override. Other local files should document only the delta where practical.

## Intended dependency direction

```text
GitHub API ──> api/repos.json ─────────┐
           └─> api/honesty.json ───────┤
front-profile-projects.toon ────────────┼──> Portfolio / profile README
  └─> generated projects.json / profile.json ──> MCP / other consumers
services.json ─────────────────────────┘

central templates / reusable workflows
                    └──> repository-local policy and CI callers
```

The goal is one authoritative owner for each fact, with many presentation layers.
