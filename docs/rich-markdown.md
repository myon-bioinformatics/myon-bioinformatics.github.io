# 📝 リッチMarkdown

文章・表・図・カード・数式を、一つの Markdown 原稿から。
原稿をコピーして、必要な部分から自分の文書に使えます。

## 手順と状態を並べる

架空の申請フローを使った表示の見本です。以下の状態や数値はサンプル入力です。

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "申請の進め方",
    "sections": [{
      "heading": "確認すること",
      "items": [
        {"label": "原稿を用意", "state": "done", "note": "説明と根拠を同じ文書にまとめる。"},
        {"label": "内容を審査", "state": "doing", "note": "関係図と表で確認する。"},
        {"label": "結果を共有", "state": "todo", "note": "原稿を渡して再利用する。"}
      ]
    }]
  }
}
```

## 関係を図で読む

長い日本語ラベルや、戻り・分岐を含む図です。
小さい画面では図の中を横に動かして読めます。

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["a", "b", "c"],
    "edges": [["a", "b"], ["b", "a"], ["b", "c"]],
    "positions": {"a": [0, 0], "b": [3, 0], "c": [3, 2]},
    "node_labels": {"a": "申請状態ABC123長い日本語ラベル", "b": "審査", "c": "根拠"},
    "edge_labels": ["提出", "差戻し", "参照"],
    "directed": true,
    "margin": {"l": 128, "r": 48, "t": 96, "b": 80},
    "title": "申請・審査・根拠の関係"
  }
}
```

## 表で比べ、カードで補足する

| 観点 | 原稿に書くもの | 表示されるもの |
| --- | --- | --- |
| 本文 | 見出し・段落・リスト | 文書の流れ |
| 状態 | 名前・状態・説明 | 記号付きの一覧 |
| 関係 | 節点・辺・余白 | ラベル付きの図 |
| 補足 | 見出し・説明 | カード |

```pswb-blocks
[
  {"type": "card", "title": "原稿を持ち運ぶ", "text": "文章と図の入力を、一つの Markdown ファイルで保存できます。"},
  {"type": "details", "summary": "表示に対応していない場所では？", "blocks": [
    {"type": "text", "text": "通常の Markdown ビューアーでは、図やカードの入力がコードとして読めます。この画面では対応する描画部品が表示に変換します。"}
  ]}
]
```

## 数式を添える

グラフの独立な閉路数を表す式です。E は辺数、V は節点数、C は連結成分数です。

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>β</mi><mn>1</mn></msub><mo>=</mo><mi>E</mi><mo>−</mo><mi>V</mi><mo>+</mo><mi>C</mi></mrow></math>
```
