# 🕰️ 振り子の壁衝突（糸と棒の跳ね返り・2001年東大物理第1問）

滑らかな鉛直の壁に角 θ で当たる振り子の運動を、**糸（放物運動で頂点が支点 O の真下）**と**剛体棒（完全弾性衝突の力積ベクトル）**で比較し、SSIS（`pendulum_wall_reference`）・DRAgoWing・Markdown＋TOON で最小限に整理したノートです。

## 糸と棒で変わる跳ね返りの構造

1. **糸＋反発係数 $e$** — 鉛直速度 $v_0 \sin\theta$ は不変。水平速度 $e v_0 \cos\theta$ で頂点まで時間 $(v_0 \sin\theta) / g$ 進み、頂点が支点真下なら $e = \frac{1}{2(\cos\theta - \cos\theta_0)\cos\theta}$。
2. **剛体棒＋完全弾性衝突（$e = 1$）** — 棒に垂直なまま速さ $v_0$ で逆向きになり、全力積 $\Delta p = 2 m v_0$ を壁（水平）と棒（角度 $\theta$）のベクトル和へ分解。

## 衝突前後の経路（DRAgoWing）

```toon
graph:
  nodes[4]: start,wall,apex,rod_back
  edges[3]:
    - [2]: start,wall
    - [2]: wall,apex
    - [2]: wall,rod_back
  positions:
    start[2]: -2,1.5
    wall[2]: 1.5,0.5
    apex[2]: 0,1.4
    rod_back[2]: 0.2,-0.4
  node_labels:
    start: 始点 (θ0)
    wall: 壁衝突 (θ)
    apex: 放物線の頂点 (Oの真下)
    rod_back: 棒で逆向き (v0)
  edge_labels[3]: 落下・加速,"糸: 放物運動","棒: 力積 2mv0"
  directed: true
  margin:
    l: 80
    r: 80
    t: 64
    b: 64
  title: 振り子の壁衝突：糸と棒の分岐
```

## 反発係数と力積の解析式（SSIS `pendulum_wall_reference`）

```toon
math: e = 1/(2 (cos θ - cos θ_0) cos θ), I_wall = (2 m v_0)/(cos θ), I_rod = 2 m v_0 tan θ
```

| 条件（θ₀ = 90°） | 糸の反発係数 e | 壁からの力積 I_wall（棒・e = 1） | 棒からの力積 I_rod（棒・e = 1） |
| --- | --- | --- | --- |
| θ = 30° | 2/3 | (4/√3) m v₀ | (2/√3) m v₀ |
| θ = 45° | 1 | 2√2 m v₀ | 2 m v₀ |

```toon
blocks[1]:
  - type: pager
    prev: 📏 倒立振子の安定化
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/inverted-pendulum.md"
    next: 🎢 移動台と振り子
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/moving-pendulum.md"
```
