# 💧 腎臓のろ過と再吸収（180 L 出して 1〜2 L にする理由）

尿素（MW 60.06）はブドウ糖（MW 180.16）より小さいため、単純な「網」では必要な糖やアミノ酸まで失うか、尿素を止められます。腎臓は **圧力ろ過＋選択的再吸収** の 2 段階で解決します（FFSS [`fluidlib/nephron.py`](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/119)）。

## 網フィルタと腎臓方式の比較

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "尿素(MW60) と 糖(MW180) の仕分け",
    "sections": [{
      "heading": "方式ごとの結果",
      "items": [
        {"label": "網（尿素を通す目）", "state": "todo", "note": "より大きい糖や水まで一緒に流出してしまう。"},
        {"label": "網（糖を止める目）", "state": "doing", "note": "糖は守れるが、尿素が抜けず目詰まりする。"},
        {"label": "腎臓（180Lろ過 → 99%再吸収）", "state": "done", "note": "血球・たんぱく質を残し、糖100%と水99%を回収して尿1〜2Lにする。"}
      ]
    }]
  }
}
```

## 2 段階の物質経路（DRAgoWing）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["blood", "glom", "tubule", "reabs", "urine"],
    "edges": [["blood", "glom"], ["glom", "tubule"], ["tubule", "reabs"], ["tubule", "urine"]],
    "positions": {"blood": [0, 1], "glom": [1.5, 1], "tubule": [3, 0], "reabs": [4.5, 1], "urine": [4.5, 0]},
    "node_labels": {
      "blood": "血管 (血液)",
      "glom": "糸球体 (180L/日)",
      "tubule": "尿細管",
      "reabs": "血液へ回収",
      "urine": "尿 (1〜2L/日)"
    },
    "edge_labels": ["圧送", "ろ過", "水99%・糖100%", "尿素排出"],
    "directed": true,
    "margin": {"l": 72, "r": 72, "t": 64, "b": 64},
    "title": "ネフロンのろ過と再吸収フロー"
  }
}
```

## 毎日の収支（整数保存）

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>V</mi><mtext>urine</mtext></msub><mo>=</mo><msub><mi>V</mi><mtext>GFR</mtext></msub><mo>×</mo><mo>(</mo><mn>1</mn><mo>−</mo><mi>r</mi><mo>)</mo><mo>;</mo><msub><mi>V</mi><mtext>GFR</mtext></msub><mo>=</mo><mn>180</mn><mo>,</mo><mi>r</mi><mo>=</mo><mn>0.99</mn><mo>⇒</mo><msub><mi>V</mi><mtext>urine</mtext></msub><mo>=</mo><mn>1.8</mn></mrow></math>
```

| 成分 | 分子量 | 糸球体 | 尿細管 | 最終行き先 |
| --- | --- | --- | --- | --- |
| たんぱく質 | 大 | 通過しない | — | 血液に保持 |
| ブドウ糖 | 180.16 | ろ過される | ほぼ 100% 再吸収 | 血液へ回収 |
| 水 | 18.02 | 約 180 L/日 | 約 99% 再吸収 | 尿 1〜2 L/日 |
| 尿素 | 60.06 | ろ過される | 大部分がそのまま通過 | 尿へ排出 |
