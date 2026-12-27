# 🌂 倒立振子の同時停止（2019 東大物理 第1問）

傾いた棒を台車の加速度 a(t) だけで直立させ、**棒と台車を同時に止める**条件を SSIS・DRAgoWing・Markdown＋TOON で最小限にまとめたノートです。

## 3 つの段階（等半周期 T₁ = T₂、θ₁ = θ₀ / 2）

```toon
blocks[1]:
  - type: gallery
    label: 角度と台車速度の変化
    items[3]{art,title,note}:
      1️⃣,初期傾き θ₀,静止状態から台車を加速し、棒を反対側へ戻す。
      2️⃣,中間折り返し −θ₀/2,逆向き・半分の傾きで一度静止し、台車速度は正のまま。
      3️⃣,直立・同時停止 0 rad,後半の減速で加速度の面積の和が 0 になり、棒も台車も同時に止まる。
```

## 因果と面積則（DRAgoWing）

```toon
graph:
  nodes[4]: eom,area,ratio,stop
  edges[3]:
    - [2]: eom,area
    - [2]: area,ratio
    - [2]: ratio,stop
  positions:
    eom[2]: 0,0
    area[2]: 1.5,0
    ratio[2]: 3,0
    stop[2]: 4.5,0
  node_labels:
    eom: 運動方程式
    area: 加速度の面積 Δv=0
    ratio: θ1 = θ0 / 2
    stop: 棒・台車 同時停止
  edge_labels[3]: 積分,cos 項相殺,実現
  directed: true
  margin:
    l: 72
    r: 72
    t: 64
    b: 64
  title: 同時停止条件の導出経路
```

## 運動方程式と同時停止条件（SSIS `inverted_pendulum_reference`）

```toon
ℓ θ^"″" = g θ - a(t) ; θ_1 = θ_0/2
```

## FFSS 離散積分・面積則の確認（`fluidlib/inverted_pendulum.py`）

```toon
blocks[1]:
  - type: switch
    label: θ₁ を θ₀ / 2 にする（オフは θ₁ = θ₀）
    on: true
    blocks[1]:
      - type: list
        items[3]{icon,text,value}:
          📐,終端角度 θ,0 rad
          🛒,終端台車速度 v,0 m/s
          ✅,加速度面積の正負が相殺し同時停止,""
    off[1]:
      - type: list
        items[3]{icon,text,value}:
          📐,終端角度 θ,0 rad
          🛒,終端台車速度 v,< 0 m/s
          ⚠️,棒は立つが台車が左へ動き続ける,""
```

```toon
blocks[1]:
  - type: pager
    prev: 🎢 半円レールの水平投射・飛距離比
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/semicircular-rail.md"
    next: 📐 振子と壁の接触
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/pendulum-wall.md"
```
