# 🎢 半円レールの水平投射・飛距離比（京大2022 物理 Q1）

下端（高さ $R$）での速さを $v_0$ とし、その場で水平に出る場合と、半円レールに沿って上端（高さ $3R$）まで上がってから水平に出る場合を比較します。上端まで接触を保つ条件は $v_0^2 \ge 5gR$ です。条件を満たすとき、飛距離の比は $v_0$ が大きくなるほど $\sqrt{3}$ に近づきます（[SSISの解析解](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/17c7917f4d66682d8f69b64b40a053c98cb90200/ssislib/semicircular_rail.py)）。

## 下端 vs 上端の比較

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "下端 (高さ R) vs 上端 (高さ 3R)",
    "sections": [{
      "heading": "落下時間・水平速度・飛距離",
      "items": [
        {"label": "下端から水平投射", "state": "done", "note": "高さ R から落下時間 t_B = √(2R/g)、水平速度 v_0 で飛距離 x_B = v_0 t_B。"},
        {"label": "上端から水平投射", "state": "done", "note": "2R 上昇で位置エネルギー 2mgR を失い v_T = √(v_0^2 - 4gR)、落下時間 t_T = √(6R/g) = √3 t_B。"},
        {"label": "高速極限 (v_0 → ∞)", "state": "done", "note": "上昇による減速割合が 0 に近づき v_T / v_0 → 1、よって飛距離比 x_T / x_B → √3。"}
      ]
    }]
  }
}
```

## 初速と飛距離比（DRAgoWing）

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [7.5, 10.0, 15.0, 25.0, 50.0, 100.0],
    "y": [0.954, 1.351, 1.574, 1.677, 1.718, 1.729],
    "name": "飛距離比 x_T / x_B",
    "x_title": "初速 v₀ (m/s)",
    "y_title": "飛距離比 x_T / x_B",
    "title": "R = 1.0 m のときの飛距離比（√3 ≈ 1.732 へ漸近）"
  }
}
```

## 力学的エネルギー保存と飛距離比

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>v</mi><mi>T</mi></msub><mo>=</mo><msqrt><mrow><msubsup><mi>v</mi><mn>0</mn><mn>2</mn></msubsup><mo>-</mo><mn>4</mn><mi>g</mi><mi>R</mi></mrow></msqrt><mo>;</mo><mfrac><msub><mi>x</mi><mi>T</mi></msub><msub><mi>x</mi><mi>B</mi></msub></mfrac><mo>=</mo><msqrt><mn>3</mn></msqrt><msqrt><mrow><mn>1</mn><mo>-</mo><mfrac><mrow><mn>4</mn><mi>g</mi><mi>R</mi></mrow><msubsup><mi>v</mi><mn>0</mn><mn>2</mn></msubsup></mfrac></mrow></msqrt></mrow></math>
```

## パラメータと代表値（v₀ = 10.0 m/s, R = 1.0 m）

以下は操作部品の配置見本です。表示値は固定で、操作による再計算は行いません。

```pswb-blocks
[
  {
    "type": "params",
    "id": "rail-params",
    "title": "半円レール 発射条件",
    "buttons": [{"id": "launch", "label": "▶ 発射", "primary": true}],
    "controls": [
      {"id": "v0", "label": "初速 v₀", "unit": "[m/s]", "min": 4.0, "max": 24.0, "step": 0.5, "value": 10.0},
      {"id": "radius", "label": "半径 R", "unit": "[m]", "min": 0.5, "max": 2.0, "step": 0.1, "value": 1.0}
    ],
    "metrics": [
      {"id": "xb", "label": "下端飛距離 x_B", "value": "4.52 m"},
      {"id": "xt", "label": "上端飛距離 x_T", "value": "6.10 m"},
      {"id": "ratio", "label": "飛距離比 x_T / x_B", "value": "1.351"},
      {"id": "limit", "label": "極限比 (v₀→∞)", "value": "√3 ≈ 1.732"}
    ],
    "note": "上端通過の条件は v₀² ≥ 5gR（R = 1.0 m で √5gR ≈ 7.0 m/s）。"
  }
]
```
