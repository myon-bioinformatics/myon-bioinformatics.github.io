# 🌂 倒立振子の同時停止（2019 東大物理 第1問）

傾いた棒を台車の加速度 $a(t)$ だけで直立させ、**棒と台車を同時に止める**条件を SSIS・DRAgoWing・リッチ Markdown で最小限にまとめたノートです。

## 3 つの段階（$\theta_1 = \theta_0 / 2$）

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "同時停止の 3 段階（等半周期 T1 = T2）",
    "sections": [{
      "heading": "角度と台車速度の変化",
      "items": [
        {"label": "1. 初期傾き θ0", "state": "todo", "note": "静止状態から台車を加速し、棒を反対側へ戻す。"},
        {"label": "2. 中間折り返し -θ0/2", "state": "doing", "note": "逆向き・半分の傾きで一度静止し、台車速度は正のまま。"},
        {"label": "3. 直立・同時停止 0", "state": "done", "note": "後半の減速で加速度の面積の和が 0 になり、棒も台車も同時に止まる。"}
      ]
    }]
  }
}
```

## 因果と面積則（DRAgoWing）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["eom", "area", "ratio", "stop"],
    "edges": [["eom", "area"], ["area", "ratio"], ["ratio", "stop"]],
    "positions": {"eom": [0, 0], "area": [1.5, 0], "ratio": [3, 0], "stop": [4.5, 0]},
    "node_labels": {
      "eom": "運動方程式",
      "area": "加速度の面積 Δv=0",
      "ratio": "θ1 = θ0 / 2",
      "stop": "棒・台車 同時停止"
    },
    "edge_labels": ["積分", "cos 項相殺", "実現"],
    "directed": true,
    "margin": {"l": 72, "r": 72, "t": 64, "b": 64},
    "title": "同時停止条件の導出経路"
  }
}
```

## 運動方程式と同時停止条件（SSIS `inverted_pendulum_reference`）

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><mi>ℓ</mi><msup><mi>θ</mi><mo>″</mo></msup><mo>=</mo><mi>g</mi><mi>θ</mi><mo>−</mo><mi>a</mi><mo>(</mo><mi>t</mi><mo>)</mo><mo>;</mo><msub><mi>θ</mi><mn>1</mn></msub><mo>=</mo><mfrac><msub><mi>θ</mi><mn>0</mn></msub><mn>2</mn></mfrac></mrow></math>
```

## FFSS 離散積分・面積則の確認（`fluidlib/inverted_pendulum.py`）

| 条件 | 終端角度 θ | 終端台車速度 v | 意味 |
| --- | --- | --- | --- |
| `θ1 = θ0 / 2` | `0` | `0` | 加速度面積の正負が相殺し同時停止 |
| `θ1 = θ0` | `0` | `< 0` | 棒は立つが台車が左へ動き続ける |

