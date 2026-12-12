# 🚧 ボトルネック通過と滞留の保存則

流入速度がボトルネック通過上限を超えると、超過分がバッファ（手前の車列や在庫）に滞留し、総台数・総量は廃棄されずに保存されます（FFSS [`fluidlib/domain_queues.py`](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/121)）。

## 流入・バッファ・流出のフロー

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "ボトルネックと滞留の 3 区分",
    "sections": [{
      "heading": "流入 → ボトルネック → 流出",
      "items": [
        {"label": "流入車両 (6 台/s)", "state": "doing", "note": "上流から一定レートでボトルネック手前へ到着する。"},
        {"label": "バッファ / ボトルネック (上限 4 台/s)", "state": "todo", "note": "超過分 2 台/s が手前に蓄積し、渋滞・滞留台数が増加する。"},
        {"label": "流出と台数保存", "state": "done", "note": "通過率 67% でも廃棄は発生せず、総車両数 = 通過 + 滞留 が常に成立。"}
      ]
    }]
  }
}
```

## ボトルネック手前の滞留推移（DRAgoWing）

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [0, 3, 6, 9, 12, 14],
    "y": [0, 6, 12, 18, 24, 28],
    "name": "滞留台数 (台)",
    "x_title": "経過時間 (s)",
    "y_title": "滞留台数 (台)",
    "title": "流入 6 台/s・通過上限 4 台/s のときの滞留台数"
  }
}
```

## 離散時間の台数保存則

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>N</mi><mtext>in</mtext></msub><mo>=</mo><msub><mi>N</mi><mtext>out</mtext></msub><mo>+</mo><msub><mi>N</mi><mtext>queue</mtext></msub></mrow></math>
```

## パラメータと運転状態

以下は操作部品の配置見本です。表示値は固定で、操作による再計算は行いません。

```pswb-blocks
[
  {
    "type": "params",
    "id": "bottleneck-params",
    "title": "流入・ボトルネック条件",
    "controls": [
      {"id": "inflow", "label": "流入車両", "unit": "[台/s]", "min": 1, "max": 12, "step": 1, "value": 6},
      {"id": "cap", "label": "ボトルネック通過上限", "unit": "[台/s]", "min": 1, "max": 12, "step": 1, "value": 4}
    ],
    "metrics": [
      {"id": "state", "label": "状態", "value": "⚠ 渋滞発生"},
      {"id": "queue", "label": "滞留台数", "value": "28 台"},
      {"id": "rate", "label": "通過率", "value": "67%"},
      {"id": "conserved", "label": "台数保存", "value": "OK (廃棄なし)"}
    ],
    "note": "流入がボトルネック容量を超えると、手前に車列が滞留します（総車両数 = 通過 + 滞留）。"
  }
]
```
