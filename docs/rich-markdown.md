# リッチMarkdownの書き方

書き方は [📗 書き方の手引き](https://myon-bioinformatics.github.io/tools/#better-than-word?edit=handbook)、種類ごとの見本は [🗃️ 例の工房](https://myon-bioinformatics.github.io/tools/#examples-better-than-word) にあります。

## HTMLとターミナルの対応表（実描画）

同じ原稿を markdown リポジトリの `markdown_to_html()`（既定設定）と
`markdown_to_terminal(color=False)` で実際に描画した結果です。
測定日 2026-12-27、markdown main `c278423`、Portfolio main `ae1cc24`。
描画していない項目は「未測定」と書き、対応済みと混同しません。

| 機能 | HTML | ターミナル |
| --- | --- | --- |
| frame（コマ、`:::cards`） | `<div class="markdown-cards">` に `<section class="markdown-card">` が並び、`▦ 1 / 2` の位置表示付き。横スクロールは `cards_stylesheet()` のCSS scroll-snap | `▦ コマ（2）` の下に `── 1 / 2 ──` 見出しで全コマを縦に列挙 |
| frame（TOON `frame:` フェンス） | 既定では `<pre><code class="language-toon">` のコード表示。図として描くには呼ぶ側の `fence_renderers` が必要 | 既定では `┌─ toon` のコード箱。図として描くには呼ぶ側の `fence_renderers` が必要 |
| footnote（`[^a]`） | 上付きリンク `<sup class="footnote-ref">` と末尾の `<section class="footnotes">`、戻りリンク `↩` 付き | 本文に `[1]`、末尾に区切り線と `[1] 脚注の内容` |
| details（`:::details`） | `<details><summary>` で開閉。本文は通常のブロック描画 | `▸ 見出し` の下に本文を字下げして常時表示（開閉なし） |
| math（インライン `$…$` / `\(…\)`） | 既定では原文のまま。`inline_math=` に描画関数を渡すとその出力に置換 | `\(…\)` は括弧表記に変換、`$…$` は原文のまま。`inline_math=` でも置換可 |
| math（表示 `$$…$$`） | 既定では段落内に原文のまま | `$$` を落として字下げ表示（式そのものは原文） |
| 表（GFMパイプ表） | `<table>`。列揃えは `table_alignment=True` のときだけ `style="text-align:…"` | 罫線表（表示幅で整列、右揃え列は数値が右寄せ） |
| alert（`> [!NOTE]`） | `<aside class="markdown-alert">` に題名と本文 | `▎ Note` のラベルと `│` バー付き本文 |
| タスク（`- [x]`） | `<input type="checkbox" disabled checked />` | `☑` / `☐` |
| コードフェンス | `<pre><code class="language-…">` | `┌─ 言語` の箱 |
| リンク | `<a href>` | ラベルと `<URL>` を併記（色ありではOSC 8） |

### 未測定

- 実ブラウザでの表示（frameの横スクロール、detailsの開閉操作）は未測定です。HTMLは文字列出力の確認までです。
- 色ありターミナル（ANSI SGR・OSC 8）の実表示は未測定です。`color=False` の配置確認までです。
- `fence_renderers` 経由のTOON図・Mermaid図の描画は未測定です（呼ぶ側のレンダラ次第のため）。
- mathの実描画（MathML変換等）は未測定です。既定とコールバック置換の確認までです。
