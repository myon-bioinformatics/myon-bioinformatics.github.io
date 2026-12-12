# Cross-project Single Sources of Truth

This repository owns canonical public data that is shared across the myon-bioinformatics projects.

## Canonical data

| Domain | Canonical source | Responsibility |
| --- | --- | --- |
| Front-page introduction (EN / JA) | [intro.md](intro.md), [intro.ja.md](intro.ja.md) | Edit the two Markdown versions together. The README links here rather than keeping another copy. |
| Person / skills / career | `profile.json` | Profile facts, career, and current focus. The front-page metadata and shared header use `headline`. Keep historical experience separate from current focus. Language bars follow [docs/skills.md](skills.md); Domain and Tools & Infra stay self-assessed |
| Repository facts | `api/repos.json` | Generated GitHub repository metadata, including `pages` (the GitHub Pages root, from `has_pages`); do not hand-edit |
| Portfolio curation | `projects.json` | Optional descriptions and extra topics for repository presentation (each repository's own Pages carry its guide, verification and GIF demo) |
| Public service endpoints | `services.json` | Non-derivable public endpoints, including API/static data and tool routes |

## Portfolioの編集方針

**目標：普段のコンテンツ更新は Markdown＋TOON だけで済ませる。** ページ本文・説明・見出しなど読み物は Markdown、表や数式・図・カードなど項目の構造が必要なときは既存の TOON を使う。文章で済む箇所に構造を足さず、Markdown 内の短い `toon` フェンスも使う。翻訳は同じ項目・画面に対応付け、README や公開用 HTML に同じ原稿を持たない。

以下は現状と移行順。既存の公開データを先に消したり、Markdown で実行経路を定義したりしない。

| 順序 | いま直接編集する場所 | 移すものと残すもの |
| --- | --- | --- |
| 1 | `docs/intro*.md`・`docs/*.md` | 自己紹介・解説は既存の Markdown を正本にする。図や数式には RenderMarket の既存 TOON、Temml、Ironmate などを用途に応じて使う。 |
| 2 | `scripts/front_page.py` の `PORTAL`（カード名・説明・翻訳・画面の組み立てが混在） | まず1カードの表示名・説明・翻訳を Markdown＋TOON 側へ。既存の画面 ID・提供元・ビルドや操作の定義は動かさない。動的に得られる項目は複製しない。 |
| 3 | `profile.json`・`projects.json` | 人が書く紹介・補足・追加トピックなどを Markdown＋TOON に寄せる。公開 JSON は既存の URL と形を保ち、移した範囲は生成して二重入力をなくす。履歴や GitHub 由来の事実は上書きしない。 |
| 4 | `site.xml` の画面順や文書の登録 | 編集頻度を見て、必要なら並びや編集用の文書情報だけを TOON から扱う。既存の入口・アンカー・公開 URL は保つ。 |

`api/repos.json` の GitHub 観測、`services.json` の公開先、固定 SHA・検査証跡は本文の編集対象ではない。Python は計算と組み立て、ESM はブラウザ動作、PSWB／RenderMarket は共有表示を担当する。HTML は公開・検査用に生成する。機能追加や公開先の変更はコンテンツ更新とは別に扱う。

移行は小さく一件ずつ。既存の Markdown／TOON の読み取りと検証を再利用し、意図した文面を除いて表示・言語切替・公開データの形・リンクと操作が変わらないことを検査してから、旧原稿を取り除く。

### 機械が読むJSONL

追記・差分・逐次処理をする独立レコード（一覧、観測、ログ、証跡）は、重複する定義を除いたうえで JSONL を優先する。人が直す文章・カードの構造は Markdown＋TOON のままにする。1つの設定文書や公開 API を、拡張子を揃えるためだけに JSONL にしない。既存の公開 JSON が必要なら同じ URL と形式を保ち、正本は二重にしない。

たとえばワールド／大阪のガイドの JSON と Markdown は、現状は両方ともゲーム仕様からの生成物。既存テストは JSON を照合・参照するため、まず参照先と検査の独立性を確認する。必要なら同じ生成元から JSONL を出し、ノード・辺・診断の区別、順序と参照が復元できることを確認したうえで、旧スナップショットを重複保守しない形にする。元の証跡と新たな計測を混同しない。

## Ownership rules

1. Change a fact in its canonical source first.
2. Consumers should read or generate from the canonical source instead of copying the same fact by hand.
3. Generated outputs may be committed, but their generated regions must be clearly marked and reproducible.
4. `api/repos.json` is generated from GitHub and is the source of truth for repository facts such as repository URL, description, language, topics, stars, and update time.
5. `projects.json` is intentionally curated. Only `name`, `desc`, and `topics` are accepted. `name` identifies the repository; URL is owned exclusively by `api/repos.json` and even a matching redundant URL in curation is rejected. Projects membership comes from the `api/repos.json` catalog, excluding archived repositories; the candidate pool is shuffled on each page load. Curated `desc` overrides the catalog description; curated topics are combined with catalog topics. Stale curation cannot add a repository absent from the public catalog. The existing daily repos API workflow updates membership without manual card registration. A pinned-repository GraphQL dump is not a source and must not overwrite this file.
6. `services.json` owns public endpoints. README files and demos should consume service entries rather than inventing new canonical URLs.
   A repository's Pages root is a repository fact (`api/repos.json` `pages`, refreshed daily), so the portfolio links every one from there;
   `services.json` keeps the endpoints that cannot be derived (sub-pages such as Ironmate's tools and slides, MCP stubs, static data).
7. `profile.json` may temporarily keep URL fields required by current renderers/generators, but CI must enforce that those compatibility values match the canonical entries in `services.json`.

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
                    │
projects.json ──────┼──> Portfolio / profile README / MCP / other consumers
profile.json ───────┤
services.json ──────┘

central templates / reusable workflows
                    └──> repository-local policy and CI callers
```

The goal is one authoritative owner for each fact, with many presentation layers.

## Editing policy: Markdown + TOON, and JSONL consolidation

Routine content updates should not require touching Python or scattered JSON.
Prose is Markdown, structure (diagrams, tables, math) is TOON inside the
Markdown (see [docs/rich-markdown.md](rich-markdown.md); TOON is vendored at
`vendor/toon_format`), and record collections are consolidated JSONL — one
file per domain, one record per line, instead of many small JSON files.
For example, virtual-world JSON belongs in the virtual-world section of a
consolidated world JSONL, not in per-feature JSON files. Reorganisation
happens together with the format shift, not as a separate cleanup.

Inventory at main `94ba313` (2026-12-12): 16 JSON files outside `vendor/`,
1 JSONL (`docs/guide-demos.jsonl`).

| Category | Files | Direction |
| --- | --- | --- |
| Hand-edited canonical | `profile.json`, `projects.json`, `services.json`, `project-ironmate.json` | Markdown + TOON / JSONL, in the order below |
| Guide data | `docs/world-guide.json` (6,511 lines), `docs/osaka-guide.json` (2,869) | The paired `.md` becomes canonical; JSON becomes generated, or records move to the domain JSONL |
| Evidence | `docs/evidence/browser.json`, `docs/evidence/maps-plan.json` | Stay as observed evidence; do not hand-edit |
| Generated / lock | `api/repos.json`, `pswb-assets.lock.json`, `vendor.lock.json`, `package-lock.json` | Stay generated; never hand-edit |
| Config / fixtures | `package.json`, `assets/brand/portfolio-brand-manifest.json`, `scripts/london-dragon.json`, `tests/fixtures/html-import/cases.json` | Stay; not content |
| Python-embedded prose | `scripts/front_page.py`, `scripts/world*.py`, `scripts/chat.py` | Move prose to Markdown manuscripts the code reads |

Migration order:

1. `projects.json` curation (`desc` / `topics`) to a Markdown manuscript with
   a TOON table — the most frequently edited content.
2. `profile.json` prose to `docs/intro*.md`; JSON keeps facts only, then the
   remaining records join the profile JSONL.
3. World / Osaka guide JSON: the existing `.md` becomes canonical and the
   JSON is generated from it, or its records move into the consolidated
   virtual-world JSONL section.
4. `services.json` and `project-ironmate.json` to TOON tables / JSONL records.
5. Python-embedded prose to Markdown manuscripts, starting with
   `scripts/front_page.py`.

Until a step lands, the current canonical source above stays authoritative;
consumers must not read both the old and new forms.
