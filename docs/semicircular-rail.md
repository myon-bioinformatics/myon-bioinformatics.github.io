# 🎢 半円レールの水平投射・飛距離比（京大2022 物理 Q1）

下端（高さ R）での速さを v₀ とし、その場で水平に出る場合と、半円レールに沿って上端（高さ 3R）まで上がってから水平に出る場合を比較します。上端まで接触を保つ条件は v₀² ≥ 5gR です。条件を満たすとき、飛距離の比は v₀ が大きくなるほど √3 に近づきます（[SSISの解析解](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/17c7917f4d66682d8f69b64b40a053c98cb90200/ssislib/semicircular_rail.py)）。

## 下端 vs 上端の比較

1. **下端から水平投射** — 高さ $R$ から落下時間 $t_B = \sqrt{2R/g}$、水平速度 $v_0$ で飛距離 $x_B = v_0 t_B$。
2. **上端から水平投射** — $2R$ 上昇で位置エネルギー $2 m g R$ を失い $v_T = \sqrt{v_0^2 - 4 g R}$、落下時間 $t_T = \sqrt{6R/g} = \sqrt{3} t_B$。
3. **高速極限（v₀ → ∞）** — 上昇による減速割合が 0 に近づき $v_T / v_0 \to 1$、よって飛距離比 $x_T / x_B \to \sqrt{3}$。

## 初速と飛距離比（DRAgoWing）

```toon
series:
  x[6]: 7.5,10,15,25,50,100
  y[6]: 0.954,1.351,1.574,1.677,1.718,1.729
  name: 飛距離比 x_T / x_B
  x_title: 初速 v₀ (m/s)
  y_title: 飛距離比 x_T / x_B
  title: R = 1.0 m のときの飛距離比（√3 ≈ 1.732 へ漸近）
```

## 力学的エネルギー保存と飛距離比

```toon
math: v_T = sqrt(v_0^2 - 4 g R) ; x_T/x_B = sqrt(3) sqrt(1 - (4 g R)/v_0^2)
```

## パラメータと代表値（v₀ = 10.0 m/s, R = 1.0 m）

半円レール 発射条件（表の値は固定です）。

| 条件 | 値 |
| --- | --- |
| 初速 v₀ | 10.0 m/s |
| 半径 R | 1.0 m |
| 重力加速度 g | 9.8 m/s² |

| 代表値 | 値 |
| --- | --- |
| 下端飛距離 $x_B$ | 4.52 m |
| 上端飛距離 $x_T$ | 6.10 m |
| 飛距離比 $x_T / x_B$ | 1.351 |
| 極限比 (v₀→∞) | √3 ≈ 1.732 |

上端通過の条件は v₀² ≥ 5gR（R = 1.0 m で √5gR ≈ 7.0 m/s）。

```toon
blocks[1]:
  - type: pager
    prev: 🌀 重ねた 2 物体の分離と再衝突
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/stacked-spring.md"
    next: 📏 倒立振子の安定化
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/inverted-pendulum.md"
```
