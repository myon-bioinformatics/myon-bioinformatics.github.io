# 🚧 ボトルネック通過と滞留の保存則

流入速度がボトルネック通過上限を超えると、超過分がバッファ（手前の車列や在庫）に滞留し、総台数・総量は廃棄されずに保存されます（FFSS [fluidlib/domain_queues.py](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/121)）。

## 流入・バッファ・流出のフロー

```toon
blocks[1]:
  - type: gallery
    label: 流入 → ボトルネック → 流出
    items[3]{art,title,note}:
      🚗,流入車両 (6 台/s),上流から一定レートでボトルネック手前へ到着する。
      🚧,バッファ / ボトルネック (上限 4 台/s),超過分 2 台/s が手前に蓄積し、渋滞・滞留台数が増加する。
      🏁,流出と台数保存,通過率 67% でも廃棄は発生せず、総車両数 = 通過 + 滞留 が常に成立。
```

## ボトルネック手前の滞留推移（DRAgoWing）

```toon
series:
  x[6]: 0,3,6,9,12,14
  y[6]: 0,6,12,18,24,28
  name: 滞留台数 (台)
  x_title: 経過時間 (s)
  y_title: 滞留台数 (台)
  title: 流入 6 台/s・通過上限 4 台/s のときの滞留台数
```

## 離散時間の台数保存則

```toon
math: N_in = N_out + N_queue
```

## パラメータと運転状態

流入・ボトルネック条件（表の値は固定です）。

| 条件 | 値 |
| --- | --- |
| 流入車両 | 6 台/s |
| ボトルネック通過上限 | 4 台/s |

```toon
blocks[2]:
  - type: stats
    items[4]:
      - [2]: 状態,⚠ 渋滞発生
      - [2]: 滞留台数,28 台
      - [2]: 通過率,67%
      - [2]: 台数保存,OK (廃棄なし)
  - type: progress
    id: bottleneck-throughput
    label: 通過率
    value: 67
    maximum: 100
```

流入がボトルネック容量を超えると、手前に車列が滞留します（総車両数 = 通過 + 滞留）。

```toon
blocks[1]:
  - type: pager
    prev: 🐟 流動性ろ材 vs ロールろ材
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/fluidized-filter.md"
    next: 🔌 コンデンサの放電と一次の緩和
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/first-order-relaxation.md"
```
