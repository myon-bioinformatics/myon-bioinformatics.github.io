# 🕰️ 振り子の壁衝突（糸と棒の跳ね返り・2001年東大物理第1問）

滑らかな鉛直の壁に角 $\theta$ で当たる振り子の運動を、**糸（放物運動で頂点が支点 O の真下）**と**剛体棒（完全弾性衝突の力積ベクトル）**で比較し、SSIS（`pendulum_wall_reference`）・DRAgoWing・リッチ Markdown で最小限に整理したノートです。

## 糸と棒で変わる跳ね返りの構造

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "衝突前後の運動と力積の分解",
    "sections": [{
      "heading": "2 つのモデル",
      "items": [
        {"label": "1. 糸＋反発係数 e", "state": "done", "note": "鉛直速度 v0 sinθ は不変。水平速度 e v0 cosθ で頂点まで時間 v0 sinθ / g 進み、頂点が支点真下なら e = 1 / (2(cosθ - cosθ0)cosθ)。"},
        {"label": "2. 剛体棒＋完全弾性衝突 (e=1)", "state": "done", "note": "棒に垂直なまま速さ v0 で逆向きになり、全力積 Δp = 2mv0 を壁（水平）と棒（角度θ）のベクトル和へ分解。"}
      ]
    }]
  }
}
```

## 衝突前後の経路（DRAgoWing）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["start", "wall", "apex", "rod_back"],
    "edges": [["start", "wall"], ["wall", "apex"], ["wall", "rod_back"]],
    "positions": {"start": [-2, 1.5], "wall": [1.5, 0.5], "apex": [0, 1.4], "rod_back": [0.2, -0.4]},
    "node_labels": {
      "start": "始点 (θ0)",
      "wall": "壁衝突 (θ)",
      "apex": "放物線の頂点 (Oの真下)",
      "rod_back": "棒で逆向き (v0)"
    },
    "edge_labels": ["落下・加速", "糸: 放物運動", "棒: 力積 2mv0"],
    "directed": true,
    "margin": {"l": 80, "r": 80, "t": 64, "b": 64},
    "title": "振り子の壁衝突：糸と棒の分岐"
  }
}
```

## 反発係数と力積の解析式（SSIS `pendulum_wall_reference`）

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><mi>e</mi><mo>=</mo><mfrac><mn>1</mn><mrow><mn>2</mn><mo>(</mo><mi>cos</mi><mi>θ</mi><mo>−</mo><mi>cos</mi><msub><mi>θ</mi><mn>0</mn></msub><mo>)</mo><mi>cos</mi><mi>θ</mi></mrow></mfrac><mo>,</mo><mspace width="1.2em"/><msub><mi>I</mi><mtext>wall</mtext></msub><mo>=</mo><mfrac><mrow><mn>2</mn><mi>m</mi><msub><mi>v</mi><mn>0</mn></msub></mrow><mrow><mi>cos</mi><mi>θ</mi></mrow></mfrac><mo>,</mo><mspace width="1.2em"/><msub><mi>I</mi><mtext>rod</mtext></msub><mo>=</mo><mn>2</mn><mi>m</mi><msub><mi>v</mi><mn>0</mn></msub><mi>tan</mi><mi>θ</mi></mrow></math>
```

| 条件（$\theta_0 = 90^\circ$） | 糸の反発係数 $e$ | 壁からの力積 $I_{\text{wall}}$（棒・$e=1$） | 棒からの力積 $I_{\text{rod}}$（棒・$e=1$） |
| --- | --- | --- | --- |
| $\theta = 30^\circ$ | $2/3$ | $\frac{4}{\sqrt{3}} m v_0$ | $\frac{2}{\sqrt{3}} m v_0$ |
| $\theta = 45^\circ$ | $1$ | $2\sqrt{2} m v_0$ | $2 m v_0$ |
