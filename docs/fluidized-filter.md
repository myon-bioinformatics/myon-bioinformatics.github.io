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

以下は操作部品の配置見本です。表示値は固定で、操作による再計算は行いません。

```pswb-blocks
[
  {
    "type": "params",
    "id": "filter-params",
    "title": "ろ材パラメータ",
    "choices": [
      {"label": "流動性ろ材 (エア循環)", "value": "fluidized", "selected": true},
      {"label": "ロールろ材 (固定式)", "value": "roll"}
    ],
    "buttons": [{"id": "clean", "label": "🧽 週1掃除 (リセット)"}],
    "controls": [
      {"id": "air", "label": "エアレーション流量", "unit": "[L/min]", "min": 0, "max": 20, "step": 1, "value": 12},
      {"id": "load", "label": "フン・給餌負荷", "unit": "[g/日]", "min": 2, "max": 20, "step": 1, "value": 10}
    ],
    "metrics": [
      {"id": "trapped", "label": "蓄積ゴミ", "value": "0.0 g"},
      {"id": "clog", "label": "目詰まり率", "value": "0%"},
      {"id": "eff", "label": "硝化効率", "value": "74%"},
      {"id": "quality", "label": "水質状態", "value": "良好"}
    ],
    "note": "エアレーション循環によりゴミを溜め込まず、目詰まりを防ぎます。"
  }
]
```
