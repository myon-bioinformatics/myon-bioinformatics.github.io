# 🌀 重ねた 2 物体の分離と再衝突（東大 2009 物理 Q1）

同じ質量 m の 2 物体をばねの上に重ねて単振動させると、垂直抗力 N = −½kx が 0 になる **自然長 (x = 0) で分離** し、上側が 1 周期で自然長に戻る初期条件を選び、そこで完全弾性衝突を仮定すると速度が入れ替わります（SSIS [ssislib/stacked_spring.py](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/218)）。

## 分離・単振動・再衝突の 3 段階

```toon
blocks[1]:
  - type: gallery
    label: 分離から 2 周期までの流れ（自然長 x = 0 基準）
    items[3]{art,title,note}:
      1️⃣,自然長 x = 0 で分離,一体運動の垂直抗力 N = −kx/2 が 0 となる自然長で上側が離れる。
      2️⃣,分離後（上は投げ上げ・下は単振動）,下は周期 T = 2π√(m/k) で単振動し、上は v_sep = gT/2 で打ち上げられて 1 周期後に戻る。
      3️⃣,完全弾性衝突で速度交換,等質量衝突で下は −v_sep・上は +v_sep となり、2 周期目は逆回しの対称軌道を描く。
```

## 上側物体の軌道（DRAgoWing・放物運動の解析式）

```toon
series:
  x[9]: 0,0.248,0.497,0.745,0.993,1.242,1.49,1.739,1.987
  y[9]: 0,0.91,1.21,0.91,0,0.91,1.21,0.91,0
  name: 上側物体 x_U (m)
  x_title: 時刻 t (s)
  y_title: 自然長からの高さ x (m)
  title: "m = 1.0 kg, k = 40 N/m の 2 周期軌道 (T ≈ 0.99 s で再衝突)"
```

## 分離条件と初期縮み量

```toon
math: N = -k x/2 ≥ 0 ; v_sep = π g sqrt(m/k)
```

## パラメータと代表値（m = 1.0 kg, k = 40 N/m）

重ねた 2 物体の条件（表の値は固定です）。

| 条件 | 値 |
| --- | --- |
| ばね定数 k | 40 N/m |
| 質量 m (各) | 1.0 kg |
| 重力加速度 g | 9.8 m/s² |

| 代表値 | 値 |
| --- | --- |
| 分離位置 | x = 0 (自然長) |
| 単振動周期 T | 0.99 s |
| 分離初速 $v_sep$ | 4.87 m/s |
| 必要縮み量 d | 1.68 m |

自然長 x = 0 で垂直抗力 N = 0 となり分離し、1 周期後に等質量弾性衝突で速度が入れ替わります。

```toon
blocks[1]:
  - type: pager
    next: 🎢 半円レールの水平投射・飛距離比
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/semicircular-rail.md"
```
