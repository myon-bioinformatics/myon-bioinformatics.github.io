# 🐟 流動性ろ材（MBBR）とロールろ材の比較

FFSSの[簡易モデル](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/d07893c6adf4b23cac712f24957b1fe2d13d1f68/fluidlib/fluidized_filter.py)でろ材2方式を比較します。図はモデルの計算例で、実設備の清掃頻度・水質・魚の健康を予測するものではありません。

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
        {"label": "ロールろ材（固定式）", "state": "todo", "note": "固形分の一部を捕捉する設定。清掃を入れると除去量として別に計上する。"},
        {"label": "流動性ろ材（エア循環）", "state": "done", "note": "この計算例では捕捉分がゼロになる設定。目詰まりや清掃の有無を実証したものではない。"}
      ]
    }]
  }
}
```

## 14日間の累積換算量（DRAgoWing）

モデルの既定条件での計算例です。質量はモデル内の同一基準で数え、硝酸イオンの実測質量を表しません。

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [1, 3, 5, 7, 10, 14],
    "y": [7.36, 22.08, 36.8, 51.52, 73.6, 103.04],
    "name": "流動性ろ材 (g)",
    "x_title": "経過日数 (日)",
    "y_title": "累積換算量（モデル） (g)",
    "title": "流動性ろ材の累積換算量（モデル）（負荷 10 g/日）"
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

## パラメータと運転状態

ろ材パラメータ（表の値は固定です）。

| 条件 | 値 |
| --- | --- |
| エアレーション流量 | 12 L/min |
| フン・給餌負荷 | 10 g/日 |

| 代表値 | 値 |
| --- | --- |
| 蓄積ゴミ | 0.0 g |
| 目詰まり率 | 0% |
| 硝化効率 | 74% |
| 水質状態 | 良好 |

エアレーション循環によりゴミを溜め込まず、目詰まりを防ぎます。
