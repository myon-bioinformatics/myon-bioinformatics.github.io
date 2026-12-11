# 🐟 流動性ろ材（MBBR）とロールろ材の比較

エアレーションで循環する流動性ろ材は、フンやゴミを溜め込まず目詰まりしないため、週1回の掃除が不要で安定した硝化能力を保てます（FFSS [`fluidlib/fluidized_filter.py`](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/125)）。

## ろ材方式の比較

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "ロールろ材 vs 流動性ろ材",
    "sections": [{
      "heading": "循環・目詰まり・メンテナンス",
      "items": [
        {"label": "ロールろ材（固定式）", "state": "todo", "note": "フンやゴミを物理的に捕捉して溜め込むため目詰まり・虫発生・水質悪化を招き、週1回の掃除が必要。"},
        {"label": "流動性ろ材（エア循環）", "state": "done", "note": "エアレーションでろ材が絶えず動き自己洗浄されるためゴミが溜まらず、安定した硝化で鯉の健康を保つ。"}
      ]
    }]
  }
}
```

## 14日間の累積硝化量（DRAgoWing）

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [1, 3, 5, 7, 10, 14],
    "y": [7.36, 22.08, 36.8, 51.52, 73.6, 103.04],
    "name": "流動性ろ材 (g)",
    "x_title": "経過日数 (日)",
    "y_title": "累積硝化量 (g)",
    "title": "流動性ろ材の累積硝化量（負荷 10 g/日）"
  }
}
```

## 質量保存と硝化反応

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>M</mi><mtext>in</mtext></msub><mo>=</mo><msub><mi>M</mi><mtext>nitrified</mtext></msub><mo>+</mo><msub><mi>M</mi><mtext>trapped</mtext></msub><mo>+</mo><msub><mi>M</mi><mtext>effluent</mtext></msub><mo>+</mo><msub><mi>M</mi><mtext>cleaned</mtext></msub></mrow></math>
```

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mtext>NH</mtext><mn>3</mn></msub><mo>→</mo><msubsup><mtext>NO</mtext><mn>2</mn><mo>-</mo></msubsup><mo>→</mo><msubsup><mtext>NO</mtext><mn>3</mn><mo>-</mo></msubsup></mrow></math>
```
