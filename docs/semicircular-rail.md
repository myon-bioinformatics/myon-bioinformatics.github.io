# 🎢 半円レールの水平投射・飛距離比（京大2022 物理 Q1）

下端（高さ R）での速さを v₀ とし、その場で水平に出る場合と、半円レールに沿って上端（高さ 3R）まで上がってから水平に出る場合を比較します。上端まで接触を保つ条件は v₀² ≥ 5gR です。条件を満たすとき、飛距離の比は v₀ が大きくなるほど √3 に近づきます（[解析解の計算](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/17c7917f4d66682d8f69b64b40a053c98cb90200/ssislib/semicircular_rail.py)）。

## 下端 vs 上端の比較

1. **下端から水平投射** — 高さ $R$ から落下時間 $t_B = \sqrt{2R/g}$、水平速度 $v_0$ で飛距離 $x_B = v_0 t_B$。
2. **上端から水平投射** — $2R$ 上昇で位置エネルギー $2 m g R$ を失い $v_T = \sqrt{v_0^2 - 4 g R}$、落下時間 $t_T = \sqrt{6R/g} = \sqrt{3} t_B$。
3. **高速極限（v₀ → ∞）** — 上昇による減速割合が 0 に近づき $v_T / v_0 \to 1$、よって飛距離比 $x_T / x_B \to \sqrt{3}$。

## 初速と飛距離比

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
v_T = sqrt(v_0^2 - 4 g R) ; x_T/x_B = sqrt(3) sqrt(1 - (4 g R)/v_0^2)
```

## 数値で確かめる

```toon
calculation:
  title: 下端と上端からの飛距離
  condition: 空気抵抗と、レールとの摩擦を無視する。
  digits: 4
  symbols[3]{symbol,label,value,unit}:
    v_0,下端での初速,10,m/s
    R,半径,1,m
    g,重力加速度,9.8,m/s²
  results[7]{symbol,label,expression,unit}:
    "",上端まで接触を保つ初速の下限,sqrt(5 * g * R),m/s
    t_B,下端からの落下時間,sqrt(2 * R / g),s
    x_B,下端からの飛距離,v_0 * t_B,m
    v_T,上端での速さ,sqrt(v_0^2 - 4 * g * R),m/s
    t_T,上端からの落下時間,sqrt(6 * R / g),s
    x_T,上端からの飛距離,v_T * t_T,m
    "",飛距離の比,x_T / x_B,"1"
```

```toon
blocks[1]:
  - type: pager
    prev: 🌀 重ねた 2 物体の分離と再衝突
    prev_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/stacked-spring.md
    next: 📏 倒立振子の安定化
    next_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/inverted-pendulum.md
```
