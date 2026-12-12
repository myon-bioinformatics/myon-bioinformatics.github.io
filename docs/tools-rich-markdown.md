# 🧰 ポートフォリオ ツールズ（Rich Markdown 統合ガイド）

ポートフォリオの各ツールは **「共通は共通ヘッダー、固有はサイドバー、記述は Rich Markdown」** の方針で整理しています。

## UI 配置の原則（ボタン削減）

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "共通ヘッダー vs サイドバーの責務分離",
    "sections": [{
      "heading": "UI の配置ルール",
      "items": [
        {"label": "共通ヘッダー (🏠 🚪 📂 💾 📋 💬 ⚙️)", "state": "done", "note": "画面切替・ファイル入力・保存/書き出し・コピー・横断チャットなど全ツール共通の操作を集約。"},
        {"label": "サイドバー (✍️ 原稿・📚 切替・ui-params)", "state": "done", "note": "ツールごとに異なる原稿・プリセット選択・スライダー・モード切替を配置し、個別ボタンを減らす。"},
        {"label": "本文 (Rich Markdown)", "state": "done", "note": "markdown_to_html + ascii-figure + dragowing-figure + mathml + pswb-blocks で宣言的に記述。"}
      ]
    }]
  }
}
```

## ツール構成マップ（DRAgoWing）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["header", "sidebar", "richmd", "sims", "office"],
    "edges": [["header", "richmd"], ["sidebar", "richmd"], ["richmd", "sims"], ["richmd", "office"]],
    "positions": {"header": [0, 2], "sidebar": [0, 0], "richmd": [2, 1], "sims": [4, 2], "office": [4, 0]},
    "node_labels": {
      "header": "共通ヘッダー (📂 💾 📋)",
      "sidebar": "サイドバー (📚 固有UI)",
      "richmd": "Rich Markdown",
      "sims": "科学・物理・生体ノート",
      "office": "Word / PPTX / XLSX"
    },
    "edge_labels": ["共通I/O", "固有選択", "図・数式", "書き出し"],
    "directed": true,
    "margin": {"l": 72, "r": 72, "t": 64, "b": 64},
    "title": "共通ヘッダー・サイドバー・Rich Markdown の役割分担"
  }
}
```

## ポートフォリオ ツール一覧

| ツール ID | 名称 | 共通ヘッダー利用 | サイドバー / 固有要素 |
| --- | --- | --- | --- |
| `#rich-markdown` | 📝 リッチMarkdown | `📂` 読込・`💾` 7形式保存・`📋` コピー | `📚` ドキュメント切替・原稿エディタ |
| `#html-import` | 📄 HTML文書取込 | `💾` TXT / Word 保存 | HTML 入力欄・抽出オプション |
| `#format-lab` | 🗃️ 形式変換・検証 | `💾` TXT / Word 保存 | 変換対象テキスト・形式選択 |
| `#maps` | 📍 地図URL・座標ピン留め | `🏠` / `🚪` / `💬` | 座標・ピン一覧 |
| `#worlds` | 🪐 仮想・拡張エリア | `🏠` / `⚙️` 言語切替 | シーン選択・操作パッド |
| `#slide-studio` | 📽️ 画像・スライド工房 | `📂` / `💾` | レイヤー・スライド詳細設定 |
| `#heatmap` | 🌡️ ヒートマップ | `📂` / `💾` CSV / XLSX | 行列・配色パラメータ |
| `#operations` | 🧭 統合運用 | `🏠` / `🚪` / `💬` | データセット別タブ・フィルタ |
| `#gif` | 🎞 GIF工房 | `📂` / `💾` GIF 保存 | フレーム順序・遅延 |
| `#simulation` | 🪄 4次元ポケットシミュレーション | `🏠` / `🚪` / `💬` | 物理・生体モデル別パラメータ |
| `#repo-map` | 🧠 リポジトリ地図 | `🏠` / `🚪` / `💬` | グラフ探索・焦点切替 |
| `#listen` | 🎵 音楽スタジオ | `🏠` / `🚪` / `💬` | 波形・譜面選択 |
| `#molecule` | ⚛️ 分子ビューア | `🏠` / `🚪` / `💬` | 構造・原子間距離条件 |
