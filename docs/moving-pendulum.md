# 🎢 移動台と振り子（極座標・$\arctan$・楕円積分・$\tanh$・2018年東大物理第1問）

加速度 $a$ で水平運動する台上の振り子を、極座標 $\theta$ のオイラー＝ラグランジュ方程式と三角関数の合成（$\arctan$）・楕円積分 $K(k)$・双曲線関数 $\tanh$ で機械的に整理し、SSIS（`moving_pendulum_reference`）・DRAgoWing・Markdown＋TOON でまとめたノートです。

## 座標変換と解法の分岐（条件より数学で機械化）

極座標 θ による解法は、機械的に進む 4 つのフェーズです。

1. **有効重力と平衡角 α = atan2(a, g)** — 張力 $T$ を消去せずに極座標で $U_{\text{eff}} = -m l \sqrt{g^2 + a^2} \cos(\theta - \alpha)$ を組めば、見かけの重力が自動で出る。
2. **小振幅の時刻・逆算（arccos / arcsin）** — $\omega_{\text{eff}} = \sqrt{g_{\text{eff}} / l}$ より $T_0 = 2\pi \sqrt{l / g_{\text{eff}}}$。任意角への到達時刻も arccos で直接求まる。
3. **大振幅の厳密周期（第1種楕円積分 $K(k)$）** — 振幅 $\theta_{\text{max}}$ に対し $k = \sin(\theta_{\text{max}} / 2)$ とおくと $T = 4\sqrt{l / g_{\text{eff}}} K(k)$。AGM で機械的に収束する。
4. **臨界軌道（セパラトリクス：tanh / sech）** — 頂点 $\theta = \alpha + \pi$ に達する臨界解は $\theta(t) = \alpha + 2\arcsin(\tanh(\omega_{\text{eff}} t))$ で厳密に閉じる。

## 状態遷移の整理（DRAgoWing）

```toon
graph:
  nodes[5]: cart,polar,small,elliptic,tanh
  edges[4]:
    - [2]: cart,polar
    - [2]: polar,small
    - [2]: polar,elliptic
    - [2]: polar,tanh
  positions:
    cart[2]: -2.2,0.4
    polar[2]: -0.4,0.4
    small[2]: 1.6,1.3
    elliptic[2]: 1.6,0.4
    tanh[2]: 1.6,-0.5
  node_labels:
    cart: 台(a) + 振り子
    polar: "極座標 θ + atan2(a,g)"
    small: "小振幅: arccos / arcsin"
    elliptic: "大振幅: 楕円積分 K(k)"
    tanh: "臨界: tanh / sech"
  edge_labels[4]: ラグランジアン,小角近似,一般振幅,セパラトリクス
  directed: true
  margin:
    l: 80
    r: 80
    t: 64
    b: 64
  title: 極座標から各領域の解析解への機械的分岐
```

## 運動方程式・駆動力・解析式（SSIS `moving_pendulum_reference`）

```toon
math:
  row[36]:
    - over[2]:
        - θ
        - op: ¨
    - op: =
    - op: −
    - frac[2]:
        - sqrt:
            row[3]:
              - sup[2]: g,2
              - op: +
              - sup[2]: a,2
        - l
    - sin
    - op: (
    - θ
    - op: −
    - α
    - op: )
    - op: ","
    - α
    - op: =
    - arctan
    - frac[2]: a,g
    - op: ","
    - F
    - op: =
    - op: (
    - M
    - op: +
    - m
    - op: )
    - a
    - op: −
    - m
    - l
    - op: (
    - over[2]:
        - θ
        - op: ¨
    - cos
    - θ
    - op: −
    - sup[2]:
        - over[2]:
            - θ
            - op: ˙
        - 2
    - sin
    - θ
    - op: )
```

| 状態・領域 | 平衡角 / 振幅 | 周期・時間発展 | 台を引く力 $F$ |
| --- | --- | --- | --- |
| 加速直後（$\theta=0, \dot{\theta}=0$） | $\alpha = \arctan(a/g)$ | $\ddot{\theta} = a/l$ | $Ma$ |
| 折り返し点（$\theta=2\alpha, \dot{\theta}=0$） | 振幅 $\alpha$ | $T = 4\sqrt{l/g_{\text{eff}}} K(\sin(\alpha/2))$ | $Ma + mg\sin(2\alpha)$ |
| 臨界軌道（$E = m g_{\text{eff}} l$） | 頂点 $\alpha + \pi$ へ漸近 | $\theta(t) = \alpha + 2\arcsin(\tanh(\omega_{\text{eff}} t))$ | ラグランジアン式から連続算出 |

```toon
blocks[1]:
  - type: pager
    prev: 📐 振子と壁の接触
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/pendulum-wall.md"
    next: ❄️ エアコンのヒートポンプ
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/heat-pump.md"
```
