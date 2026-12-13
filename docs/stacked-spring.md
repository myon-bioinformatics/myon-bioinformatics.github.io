# 🌀 重ねた 2 物体の分離と再衝突（東大 2009 物理 Q1）

同じ質量 $m$ の 2 物体をばねの上に重ねて単振動させると、垂直抗力 $N = -\frac{1}{2}kx$ が 0 になる **自然長 ($x=0$) で分離** し、上側が 1 周期で自然長に戻る初期条件を選び、そこで完全弾性衝突を仮定すると速度が入れ替わります（SSIS [`ssislib/stacked_spring.py`](https://github.com/myon-bioinformatics/SciSeqInfSuites/pull/218)）。

## 分離・単振動・再衝突の 3 段階

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "重ねた 2 物体の運動（自然長 x = 0 基準）",
    "sections": [{
      "heading": "分離から 2 周期までの流れ",
      "items": [
        {"label": "1. 自然長 x = 0 で分離", "state": "done", "note": "一体運動の垂直抗力 N = -kx/2 が 0 となる自然長で上側が離れる。"},
        {"label": "2. 分離後（上は投げ上げ・下は単振動）", "state": "done", "note": "下は周期 T = 2π√(m/k) で単振動し、上は v_sep = gT/2 で打ち上げられて 1 周期後に戻る。"},
        {"label": "3. 完全弾性衝突で速度交換", "state": "done", "note": "等質量衝突で下は -v_sep・上は +v_sep となり、2 周期目は逆回しの対称軌道を描く。"}
      ]
    }]
  }
}
```

## 上側物体の軌道（DRAgoWing・放物運動の解析式）

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [0.000, 0.248, 0.497, 0.745, 0.993, 1.242, 1.490, 1.739, 1.987],
    "y": [0.00, 0.91, 1.21, 0.91, 0.00, 0.91, 1.21, 0.91, 0.00],
    "name": "上側物体 x_U (m)",
    "x_title": "時刻 t (s)",
    "y_title": "自然長からの高さ x (m)",
    "title": "m = 1.0 kg, k = 40 N/m の 2 周期軌道 (T ≈ 0.99 s で再衝突)"
  }
}
```

## 分離条件と初期縮み量

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><mi>N</mi><mo>=</mo><mo>-</mo><mfrac><mn>1</mn><mn>2</mn></mfrac><mi>k</mi><mi>x</mi><mo>≥</mo><mn>0</mn><mo>;</mo><msub><mi>v</mi><mtext>sep</mtext></msub><mo>=</mo><mi>π</mi><mi>g</mi><msqrt><mfrac><mi>m</mi><mi>k</mi></mfrac></msqrt></mrow></math>
```

## パラメータと代表値（m = 1.0 kg, k = 40 N/m）

重ねた 2 物体の条件（表の値は固定です）。

| 条件 | 値 |
| --- | --- |
| ばね定数 k | 40 N/m |
| 質量 m (各) | 1.0 kg |

| 代表値 | 値 |
| --- | --- |
| 分離位置 | x = 0 (自然長) |
| 単振動周期 T | 0.99 s |
| 分離初速 v_sep | 4.87 m/s |
| 必要縮み量 d | 1.68 m |

自然長 x = 0 で垂直抗力 N = 0 となり分離し、1 周期後に等質量弾性衝突で速度が入れ替わります。
