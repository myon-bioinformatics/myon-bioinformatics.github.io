# 📝 リッチMarkdown

文章・表・図・カード・数式を、一つの Markdown 原稿から。
原稿をコピーして、必要な部分から自分の文書に使えます。

## Markdown と TOON で書く

文章は Markdown、図と数式の構造は TOON で指定できます。以下は同じ既存の描画部品を使う模式例です。配列の `[n]` は要素数、表形式のヘッダーは列名です。HTML・SVG・MathML は専門部品が生成します。

```toon
renderer: math
value:
  frac[2]: x,2
```

```toon
renderer: dragowing-figure
value:
  kind: multi-series
  args:
    title: 復元の完全性（TOON）
    x_title: セクション番号
    series[2]:
      - name: 正常
        color: "#15803d"
        x[5]: -0.5,0.5,null,2.5,4.5
        y[5]: 0,0,null,0,0
      - name: 異常
        color: "#b91c1c"
        x[8]: 0.5,0.5,2.5,2.5,null,4.5,4.5,5.5
        y[8]: 0,1,1,0,null,0,1,1
    shapes[2]{type,xref,x0,x1,yref,y0,y1,fillcolor,opacity}:
      rect,x,0.5,2.5,y domain,0,1,"#dc2626",0.12
      rect,x,4.5,5.5,y domain,0,1,"#dc2626",0.12
```

```toon
renderer: ascii-figure
value:
  schema: ascii-artist-figure/1
  kind: diagram
  data:
    title: ワークフローの部分再実行（TOON）
    layout: cards
    connections: lines
    appearance: tinted
    nodes[6]{id,label,tone}:
      input,入力・変更確認,neutral
      py,Python検査,warning
      js,JS検査,success
      rerun,関連テスト再実行,warning
      restore,検証済み結果復元,success
      join,検証結果の統合,neutral
    rows[4]:
      - [1]: input
      - [2]: py,js
      - [2]: rerun,restore
      - [1]: join
    edges[6]{source,target}:
      input,py
      input,js
      py,rerun
      js,restore
      rerun,join
      restore,join
```

この編集画面では `math`・`ascii-figure`・`dragowing-figure` の3種類を選択できます。PSWB全体の配布を増やさないため、汎用 `pswb-blocks` はこの画面では未接続です。通常の Markdown と既存 JSON フェンスも引き続き利用できます。

📂 既存の入力メニューから `.toon`・`.mathml` / `.mml` を読み込むと、そのまま対応するフェンスとして編集できます。GraphML・SBML・CellML・phyloXML・MusicXML・SSML・KML・GPX・SVGなどはIronmateの既存XML識別を使い、ルートによる形式候補と原文を表示します。候補はXSD・意味・実行の検証結果ではありません。MathMLは既存の安全な表示経路へ、それ以外のXMLはエスケープしたコードへ渡します。Mermaid等の別レンダラーをこの入口に追加したわけではありません。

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

## 区間ごとの変化を比べる

同じ座標配置で系譜の関係を比較する模式図です。緑の破線は区間2で異なる関係を示します。注釈は表示専用であり、節点や辺を追加しません。

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": [
      "s1r",
      "s1m",
      "s1a",
      "s1b",
      "s1c",
      "s2r",
      "s2m",
      "s2a",
      "s2b",
      "s2c",
      "s3r",
      "s3m",
      "s3a",
      "s3b",
      "s3c"
    ],
    "edges": [
      [
        "s1r",
        "s1m"
      ],
      [
        "s1m",
        "s1a"
      ],
      [
        "s1m",
        "s1b"
      ],
      [
        "s1r",
        "s1c"
      ],
      [
        "s2r",
        "s2m"
      ],
      [
        "s2m",
        "s2a"
      ],
      [
        "s2m",
        "s2c"
      ],
      [
        "s2r",
        "s2b"
      ],
      [
        "s3r",
        "s3m"
      ],
      [
        "s3m",
        "s3a"
      ],
      [
        "s3m",
        "s3b"
      ],
      [
        "s3r",
        "s3c"
      ]
    ],
    "positions": {
      "s1r": [
        0,
        3
      ],
      "s1m": [
        -0.6,
        1.5
      ],
      "s1a": [
        -1.2,
        0
      ],
      "s1b": [
        0,
        0
      ],
      "s1c": [
        1.2,
        0
      ],
      "s2r": [
        5,
        3
      ],
      "s2m": [
        4.4,
        1.5
      ],
      "s2a": [
        3.8,
        0
      ],
      "s2b": [
        5,
        0
      ],
      "s2c": [
        6.2,
        0
      ],
      "s3r": [
        10,
        3
      ],
      "s3m": [
        9.4,
        1.5
      ],
      "s3a": [
        8.8,
        0
      ],
      "s3b": [
        10,
        0
      ],
      "s3c": [
        11.2,
        0
      ]
    },
    "labels": "none",
    "edge_colors": [
      "#64748b",
      "#64748b",
      "#64748b",
      "#64748b",
      "#64748b",
      "#64748b",
      "#15803d",
      "#64748b",
      "#64748b",
      "#64748b",
      "#64748b",
      "#64748b"
    ],
    "edge_dashes": [
      "solid",
      "solid",
      "solid",
      "solid",
      "solid",
      "solid",
      "dash",
      "solid",
      "solid",
      "solid",
      "solid",
      "solid"
    ],
    "annotations": [
      {
        "x": 0.16,
        "y": 0.98,
        "text": "区間1"
      },
      {
        "x": 0.5,
        "y": 0.98,
        "text": "区間2"
      },
      {
        "x": 0.84,
        "y": 0.98,
        "text": "区間3"
      }
    ],
    "title": "区間ごとの構造（模式）"
  }
}
```

## 状態列を比較する

以下はキャッシュの説明用入力であり、実測結果ではありません。行列の値と表示ラベルを分けて扱います。

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "panel",
  "data": {
    "title": "正常な再生成と連続MISS",
    "columns": 1,
    "figures": [
      {
        "schema": "ascii-artist-figure/1",
        "kind": "grid",
        "data": {
          "title": "正常な再生成",
          "matrix": [
            [
              0,
              1,
              0,
              1,
              0,
              1
            ]
          ],
          "items": [
            {
              "value": 0,
              "char": "M",
              "label": "MISS",
              "color": "#697589"
            },
            {
              "value": 1,
              "char": "H",
              "label": "HIT",
              "color": "#32834a"
            }
          ],
          "cell_style": "blocks",
          "show_labels": true,
          "caption": "異常候補なし"
        }
      },
      {
        "schema": "ascii-artist-figure/1",
        "kind": "grid",
        "data": {
          "title": "連続したMISS",
          "matrix": [
            [
              1,
              0,
              0,
              0,
              1,
              1
            ]
          ],
          "items": [
            {
              "value": 0,
              "char": "M",
              "label": "MISS",
              "color": "#697589"
            },
            {
              "value": 1,
              "char": "H",
              "label": "HIT",
              "color": "#32834a"
            }
          ],
          "cell_style": "blocks",
          "show_labels": true,
          "caption": "調査候補あり"
        }
      }
    ],
    "caption": "連続MISSは調査候補であり、リークの確定診断ではない。"
  }
}
```

## 異常の位置と継続区間を波形で読む

復元の完全性を 0（完全復元）・1（復元不一致または破損）で示す模式図です。観測列は `[0, 1, 1, 0, 0, 1]`、異常箇所は 1・2・5、連続区間は半開区間 `[1, 3)` と `[5, 6)` です。実測結果ではありません。

既存の `multi-series` で同じ x 座標を繰り返して垂直な変化を描き、`null` で線を分けます。各セクションの幅は1、中心はセクション番号です。矩形は判定済み区間の表示だけを担い、描画側では異常を推論しません。文字数・容量の波形は完全性の信号とは別のものです。

```dragowing-figure
{
  "kind": "multi-series",
  "args": {
    "title": "復元の完全性（模式）",
    "x_title": "セクション番号",
    "y_title": "完全性の異常信号",
    "series": [
      {"name":"完全復元","x":[-0.5,0.5,null,2.5,4.5],"y":[0,0,null,0,0],"color":"#15803d"},
      {"name":"復元不一致・破損","x":[0.5,0.5,2.5,2.5,null,4.5,4.5,5.5],"y":[0,1,1,0,null,0,1,1],"color":"#b91c1c"}
    ],
    "shapes": [
      {"type":"rect","xref":"x","x0":0.5,"x1":2.5,"yref":"y domain","y0":0,"y1":1,"fillcolor":"#dc2626","opacity":0.12,"line":{"width":0}},
      {"type":"rect","xref":"x","x0":4.5,"x1":5.5,"yref":"y domain","y0":0,"y1":1,"fillcolor":"#dc2626","opacity":0.12,"line":{"width":0}}
    ]
  }
}
```

## 分岐と合流を図にする

同一の到達集合に至る方式の模式図です。狭い画面では名前付きの接続を読み取れます。

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "キャッシュ検査の流れ（模式）",
    "layout": "cards",
    "connections": "lines",
    "appearance": "tinted",
    "nodes": [
      {
        "id": "q",
        "label": "検査方式"
      },
      {
        "id": "hit",
        "label": "結果を復元",
        "tone": "success"
      },
      {
        "id": "miss",
        "label": "直接探索",
        "tone": "info"
      },
      {
        "id": "out",
        "label": "厳密到達集合"
      }
    ],
    "rows": [
      [
        "q"
      ],
      [
        "hit",
        "miss"
      ],
      [
        "out"
      ]
    ],
    "edges": [
      {
        "source": "q",
        "target": "hit",
        "label": "保存済み",
        "tone": "success"
      },
      {
        "source": "q",
        "target": "miss",
        "label": "未保存",
        "style": "dashed"
      },
      {
        "source": "hit",
        "target": "out"
      },
      {
        "source": "miss",
        "target": "out"
      }
    ]
  }
}
```

### ワークフローの部分再実行

入力確認から二つの検査に分かれ、検証結果を再び統合する例です。各接続は明示した辺だけを描画します。狭い画面では既存の名前付き接続に切り替わります。

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "ワークフローの部分再実行（模式）",
    "layout": "cards",
    "connections": "lines",
    "appearance": "tinted",
    "nodes": [
      {"id":"input","label":"入力・変更確認","tone":"neutral"},
      {"id":"py","label":"Python検査","tone":"warning"},
      {"id":"js","label":"JS検査","tone":"success"},
      {"id":"rerun","label":"関連テスト再実行","tone":"warning","note":"影響あり・再実行"},
      {"id":"restore","label":"検証済み結果復元","tone":"success","note":"影響なし・再利用候補"},
      {"id":"join","label":"検証結果の統合"}
    ],
    "rows": [["input"],["py","js"],["rerun","restore"],["join"]],
    "edges": [
      {"source":"input","target":"py"},
      {"source":"input","target":"js"},
      {"source":"py","target":"rerun"},
      {"source":"js","target":"restore"},
      {"source":"rerun","target":"join"},
      {"source":"restore","target":"join"}
    ],
    "caption": "再利用は入力・依存関係・実行環境と証跡の同一性を検証できる場合に限る。実際のCI判定ではない。"
  }
}
```

## 分類体系と概念の関係を読む

既存の集合模式図とカード接続図を組み合わせます。以下は分類の説明用入力であり、実測・推論結果ではありません。

### 集合の5関係

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "panel",
  "data": {
    "title": "RCC-5の集合関係（模式）",
    "columns": 2,
    "figures": [
      {
        "schema": "ascii-artist-figure/1",
        "kind": "set-relation",
        "data": {
          "title": "一致",
          "a": "分類A",
          "b": "分類B",
          "relation": "equal"
        }
      },
      {
        "schema": "ascii-artist-figure/1",
        "kind": "set-relation",
        "data": {
          "title": "真部分集合",
          "a": "分類A",
          "b": "分類B",
          "relation": "proper_subset"
        }
      },
      {
        "schema": "ascii-artist-figure/1",
        "kind": "set-relation",
        "data": {
          "title": "真上位集合",
          "a": "分類A",
          "b": "分類B",
          "relation": "proper_superset"
        }
      },
      {
        "schema": "ascii-artist-figure/1",
        "kind": "set-relation",
        "data": {
          "title": "部分重複",
          "a": "分類A",
          "b": "分類B",
          "relation": "overlap"
        }
      },
      {
        "schema": "ascii-artist-figure/1",
        "kind": "set-relation",
        "data": {
          "title": "排他",
          "a": "分類A",
          "b": "分類B",
          "relation": "disjoint"
        }
      }
    ],
    "caption": "非空集合の関係を明示する模式図。面積は件数を表さず、未知の所属や排他性を自動判定しません。"
  }
}
```

### 属性表から概念束へ

| 対象 | 弦楽器 | 電子楽器 |
| --- | --- | --- |
| アコースティックギター | ✓ | — |
| エレキギター | ✓ | ✓ |
| シンセサイザー | — | ✓ |

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "概念束（模式）",
    "layout": "cards",
    "connections": "lines",
    "appearance": "tinted",
    "nodes": [
      {
        "id": "all",
        "label": "楽器全体",
        "tone": "neutral",
        "note": "対象3件"
      },
      {
        "id": "string",
        "label": "弦楽器",
        "tone": "info"
      },
      {
        "id": "electronic",
        "label": "電子楽器",
        "tone": "info"
      },
      {
        "id": "both",
        "label": "エレキギター",
        "tone": "success",
        "note": "両方の属性"
      }
    ],
    "rows": [
      [
        "all"
      ],
      [
        "string",
        "electronic"
      ],
      [
        "both"
      ]
    ],
    "edges": [
      {
        "source": "all",
        "target": "string"
      },
      {
        "source": "all",
        "target": "electronic"
      },
      {
        "source": "string",
        "target": "both"
      },
      {
        "source": "electronic",
        "target": "both"
      }
    ],
    "caption": "表は完全な二値属性の模式例。概念束の辺は包含関係を示し、描画側ではFCAを計算しません。"
  }
}
```

### 分類の分割と統合

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "分類体系の変遷（模式）",
    "layout": "cards",
    "connections": "lines",
    "appearance": "tinted",
    "nodes": [
      {
        "id": "a",
        "label": "分類A",
        "tone": "neutral",
        "note": "変更前"
      },
      {
        "id": "b",
        "label": "分類B",
        "tone": "neutral",
        "note": "変更前"
      },
      {
        "id": "c",
        "label": "分類C",
        "tone": "neutral",
        "note": "変更前"
      },
      {
        "id": "a1",
        "label": "分類A1",
        "tone": "info",
        "note": "変更後"
      },
      {
        "id": "a2",
        "label": "分類A2",
        "tone": "info",
        "note": "変更後"
      },
      {
        "id": "bc",
        "label": "分類BC",
        "tone": "success",
        "note": "変更後"
      }
    ],
    "rows": [
      [
        "a",
        "b",
        "c"
      ],
      [
        "a1",
        "a2",
        "bc"
      ]
    ],
    "edges": [
      {
        "source": "a",
        "target": "a1",
        "label": "分割"
      },
      {
        "source": "a",
        "target": "a2",
        "label": "分割"
      },
      {
        "source": "b",
        "target": "bc",
        "label": "統合"
      },
      {
        "source": "c",
        "target": "bc",
        "label": "統合"
      }
    ],
    "caption": "明示した対応だけを表示。名称変更や所属移動を分割・統合と断定するものではありません。"
  }
}
```

### 専門分野の責務

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "3つの専門体系（模式）",
    "layout": "cards",
    "connections": "lines",
    "appearance": "tinted",
    "nodes": [
      {
        "id": "onto",
        "label": "ONTO — 12分類",
        "tone": "neutral",
        "note": "汎用グラフアルゴリズム"
      },
      {
        "id": "tol",
        "label": "TopOntoLogy — 8分類",
        "tone": "success",
        "note": "位相・構造・持続性"
      },
      {
        "id": "too",
        "label": "TaxOntOy — 10分類",
        "tone": "info",
        "note": "分類・所属・概念体系"
      }
    ],
    "rows": [
      [
        "onto"
      ],
      [
        "tol",
        "too"
      ]
    ],
    "edges": [
      {
        "source": "onto",
        "target": "tol"
      },
      {
        "source": "onto",
        "target": "too"
      }
    ],
    "caption": "機能分類の設計上の整理。実装の網羅性や依存グラフの実測結果を意味しません。"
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

<article class="ui-card" markdown="1">

### 原稿を持ち運ぶ

文章と図の入力を、一つの Markdown ファイルで保存できます。

</article>

:::details 表示に対応していない場所では？
通常の Markdown ビューアーでは、図や数式の入力がコードとして読めます。この画面では対応する描画部品が表示に変換します。
:::

## 数式を添える

グラフの独立な閉路数を表す式です。E は辺数、V は節点数、C は連結成分数です。

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>β</mi><mn>1</mn></msub><mo>=</mo><mi>E</mi><mo>−</mo><mi>V</mi><mo>+</mo><mi>C</mi></mrow></math>
```

### TeX で書く

同じ式を TeX で書くこともできます。ビルド時に MathML へ変換するので、ページに数式用の JavaScript は載りません。

```latex
\beta_1 = E - V + C, \qquad x = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}
```

## コードを色付きで載せる

言語名を付けたコードは、ビルド時に色を付けます。色は明るい画面と暗い画面の両方をあらかじめ持っています。

```python
def 閉路数(辺: int, 節点: int, 成分: int = 1) -> int:
    """グラフの独立な閉路数 β₁ = E − V + C。"""
    return 辺 - 節点 + 成分  # </script> もそのまま文字として表示
```

## 数式の表示例

分数・上下添字・長い数式・行列を同じネイティブMathMLで表示します。幅の狭い画面では縦に並べます。以下は表示検査用の例であり、CIの実測結果ではありません。

<div class="ui-grid rich-markdown-math-grid" markdown="1">

<article class="ui-card" markdown="1">

### 分数

```mathml
<math><mfrac><mrow><mi>a</mi><mo>+</mo><mi>b</mi></mrow><mrow><mi>c</mi><mo>+</mo><mi>d</mi></mrow></mfrac></math>
```

分子と分母の位置関係、文字の重なりを確認する例です。

</article>

<article class="ui-card" markdown="1">

### 上下添字

```mathml
<math><msub><mi>x</mi><mn>1</mn></msub><mo>+</mo><msup><mi>y</mi><mn>2</mn></msup></math>
```

添字の文字寸法と、基準文字に対する上下の配置を確認する例です。

</article>

<article class="ui-card" markdown="1">

### 長い数式

```mathml
<math><mrow><msub><mi>a</mi><mn>1</mn></msub><mo>+</mo><msub><mi>a</mi><mn>2</mn></msub><mo>+</mo><msub><mi>a</mi><mn>3</mn></msub><mo>+</mo><msub><mi>a</mi><mn>4</mn></msub><mo>+</mo><msub><mi>a</mi><mn>5</mn></msub><mo>+</mo><msub><mi>a</mi><mn>6</mn></msub><mo>+</mo><msub><mi>a</mi><mn>7</mn></msub><mo>+</mo><msub><mi>a</mi><mn>8</mn></msub><mo>+</mo><msub><mi>a</mi><mn>9</mn></msub><mo>+</mo><msub><mi>a</mi><mn>10</mn></msub><mo>+</mo><msub><mi>a</mi><mn>11</mn></msub><mo>+</mo><msub><mi>a</mi><mn>12</mn></msub><mo>+</mo><msub><mi>a</mi><mn>13</mn></msub><mo>+</mo><msub><mi>a</mi><mn>14</mn></msub><mo>+</mo><msub><mi>a</mi><mn>15</mn></msub><mo>+</mo><msub><mi>a</mi><mn>16</mn></msub><mo>+</mo><msub><mi>a</mi><mn>17</mn></msub><mo>+</mo><msub><mi>a</mi><mn>18</mn></msub><mo>+</mo><msub><mi>a</mi><mn>19</mn></msub><mo>+</mo><msub><mi>a</mi><mn>20</mn></msub><mo>+</mo><msub><mi>a</mi><mn>21</mn></msub><mo>+</mo><msub><mi>a</mi><mn>22</mn></msub><mo>+</mo><msub><mi>a</mi><mn>23</mn></msub><mo>+</mo><msub><mi>a</mi><mn>24</mn></msub><mo>+</mo><msub><mi>a</mi><mn>25</mn></msub><mo>+</mo><msub><mi>a</mi><mn>26</mn></msub><mo>+</mo><msub><mi>a</mi><mn>27</mn></msub><mo>+</mo><msub><mi>a</mi><mn>28</mn></msub><mo>+</mo><msub><mi>a</mi><mn>29</mn></msub><mo>+</mo><msub><mi>a</mi><mn>30</mn></msub><mo>+</mo><msub><mi>a</mi><mn>31</mn></msub><mo>+</mo><msub><mi>a</mi><mn>32</mn></msub></mrow></math>
```

式を縮小せず、式の領域内を横にスクロールして両端まで読みます。

</article>

<article class="ui-card" markdown="1">

### 行列

```mathml
<math><mo>(</mo><mtable><mtr><mtd><mn>1</mn></mtd><mtd><mn>2</mn></mtd><mtd><mn>3</mn></mtd></mtr><mtr><mtd><mn>4</mn></mtd><mtd><mn>5</mn></mtd><mtd><mn>6</mn></mtd></mtr></mtable><mo>)</mo></math>
```

セルの順序・行列の配置・重なりを確認する例です。

</article>

</div>
