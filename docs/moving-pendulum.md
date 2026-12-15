# 🎢 移動台と振り子（極座標・$\arctan$・楕円積分・$\tanh$・2018年東大物理第1問）

加速度 $a$ で水平運動する台上の振り子を、極座標 $\theta$ のオイラー＝ラグランジュ方程式と三角関数の合成（$\arctan$）・楕円積分 $K(k)$・双曲線関数 $\tanh$ で機械的に整理し、SSIS（`moving_pendulum_reference`）・DRAgoWing・Markdown＋TOON でまとめたノートです。

## 座標変換と解法の分岐（条件より数学で機械化）

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "極座標 θ による機械的な解法パイプライン",
    "sections": [{
      "heading": "4 つのフェーズ",
      "items": [
        {"label": "1. 有効重力と平衡角 α = atan2(a, g)", "state": "done", "note": "張力 T を消去せずに極座標で U_eff = -ml√(g²+a²)cos(θ-α) を組めば見かけの重力が自動で出る。"},
        {"label": "2. 小振幅の時刻・逆算 (arccos / arcsin)", "state": "done", "note": "ω_eff = √(g_eff / l) より T0 = 2π√(l / g_eff)、任意角への到達時刻も arccos で直接求まる。"},
        {"label": "3. 大振幅の厳密周期 (第1種楕円積分 K(k))", "state": "done", "note": "振幅 θ_max に対し k = sin(θ_max / 2) とおくと T = 4√(l / g_eff) K(k)。AGM で機械的に収束する。"},
        {"label": "4. 臨界軌道 (セパラトリクス: tanh / sech)", "state": "done", "note": "頂点 θ = α + π に達する臨界解は θ(t) = α + 2 arcsin(tanh(ω_eff t)) で厳密に閉じる。"}
      ]
    }]
  }
}
```

## 状態遷移の整理（DRAgoWing）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["cart", "polar", "small", "elliptic", "tanh"],
    "edges": [["cart", "polar"], ["polar", "small"], ["polar", "elliptic"], ["polar", "tanh"]],
    "positions": {"cart": [-2.2, 0.4], "polar": [-0.4, 0.4], "small": [1.6, 1.3], "elliptic": [1.6, 0.4], "tanh": [1.6, -0.5]},
    "node_labels": {
      "cart": "台(a) + 振り子",
      "polar": "極座標 θ + atan2(a,g)",
      "small": "小振幅: arccos / arcsin",
      "elliptic": "大振幅: 楕円積分 K(k)",
      "tanh": "臨界: tanh / sech"
    },
    "edge_labels": ["ラグランジアン", "小角近似", "一般振幅", "セパラトリクス"],
    "directed": true,
    "margin": {"l": 80, "r": 80, "t": 64, "b": 64},
    "title": "極座標から各領域の解析解への機械的分岐"
  }
}
```

## 運動方程式・駆動力・解析式（SSIS `moving_pendulum_reference`）

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><mover><mi>θ</mi><mo>¨</mo></mover><mo>=</mo><mo>−</mo><mfrac><msqrt><mrow><msup><mi>g</mi><mn>2</mn></msup><mo>+</mo><msup><mi>a</mi><mn>2</mn></msup></mrow></msqrt><mi>l</mi></mfrac><mi>sin</mi><mo>(</mo><mi>θ</mi><mo>−</mo><mi>α</mi><mo>)</mo><mo>,</mo><mi>α</mi><mo>=</mo><mi>arctan</mi><mfrac><mi>a</mi><mi>g</mi></mfrac><mo>,</mo><mi>F</mi><mo>=</mo><mo>(</mo><mi>M</mi><mo>+</mo><mi>m</mi><mo>)</mo><mi>a</mi><mo>−</mo><mi>m</mi><mi>l</mi><mo>(</mo><mover><mi>θ</mi><mo>¨</mo></mover><mi>cos</mi><mi>θ</mi><mo>−</mo><msup><mover><mi>θ</mi><mo>˙</mo></mover><mn>2</mn></msup><mi>sin</mi><mi>θ</mi><mo>)</mo></mrow></math>
```

| 状態・領域 | 平衡角 / 振幅 | 周期・時間発展 | 台を引く力 $F$ |
| --- | --- | --- | --- |
| 加速直後（$\theta=0, \dot{\theta}=0$） | $\alpha = \arctan(a/g)$ | $\ddot{\theta} = a/l$ | $Ma$ |
| 折り返し点（$\theta=2\alpha, \dot{\theta}=0$） | 振幅 $\alpha$ | $T = 4\sqrt{l/g_{\text{eff}}} K(\sin(\alpha/2))$ | $Ma + mg\sin(2\alpha)$ |
| 臨界軌道（$E = m g_{\text{eff}} l$） | 頂点 $\alpha + \pi$ へ漸近 | $\theta(t) = \alpha + 2\arcsin(\tanh(\omega_{\text{eff}} t))$ | ラグランジアン式から連続算出 |
