# 🔋 ダニエル電池の素焼き板

2 つの電解液（ZnSO₄ 水溶液・CuSO₄ 水溶液）を仕切る **素焼き板** の役割を、式による解析と、イオンを整数で数える計算とを対応づけて整理したノートです。

## 3 つの仕切り状態の比較

```toon
blocks[1]:
  - type: gallery
    label: 仕切りごとの外部導線への電流とイオン移動
    items[3]{art,title,note}:
      ❌,仕切りなし,Cu²⁺ が Zn 板に直接触れて電子を奪うため、外部に電流を取り出せない。
      ⚠️,イオンを通さない壁,混合は防ぐが、左が正・右が負に帯電してすぐ電流が止まる。
      ✅,素焼き板（多孔質）,Cu²⁺ の大量混合を抑えつつ SO₄²⁻ / Zn²⁺ を通して電荷を中和し、電流が続く。
```

## イオンと電子の流れ

```toon
graph:
  nodes[5]: zn,anode,porous,cathode,cu
  edges[5]:
    - [2]: zn,cu
    - [2]: zn,anode
    - [2]: cathode,porous
    - [2]: porous,anode
    - [2]: cathode,cu
  positions:
    zn[2]: 0,2
    anode[2]: 1,0
    porous[2]: 2,0
    cathode[2]: 3,0
    cu[2]: 4,2
  node_labels:
    zn: Zn 負極
    anode: ZnSO4 液
    porous: 素焼き板
    cathode: CuSO4 液
    cu: Cu 正極
  edge_labels[5]: e- (外部導線),Zn2+ 溶出,SO4^2- 移動,電荷中和,Cu 析出
  directed: true
  margin:
    l: 80
    r: 80
    t: 72
    b: 64
  title: ダニエル電池の電子・イオン経路
```

## 計算の履歴（3 条件 × 20 観測点）

既定条件（Zn 金属 100、Cu 金属 20、Zn イオン 40、Cu イオン 40 パケット）で、ステップごとに区切って計算した結果。[元の計算](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/tree/36ff84cdccf934c2b9f26d425bbac4d8ce038a06)の出力を、[図の系列に変換](https://github.com/myon-bioinformatics/DRAgoWing/pull/180)した（[変換後の書式](https://github.com/myon-bioinformatics/DRAgoWing/pull/308)）。図の値は、計算をやり直した結果と自動で照合している。図の題名の E34 はこの計算の番号、none・impermeable・porous は仕切りなし・不透過・多孔質を表す。

横軸 `step` は 1～20 の無次元ステップ（0 は観測点ではない）。`external_electrons` は累積外部電子パケット数、`anode_charge` は素電荷パケットを単位とする符号付き電荷。物理時間（秒）、電流（A）、電荷（C）を表すものではない。各図の縦軸範囲は独立しているため、条件間の量は目盛りと表で比較する。

### 外部電子パケットの累積数

```dragowing-figure
kind: series
args:
  x[20]: 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20
  y[20]: 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
  name: none
  title: E34 / none
  x_title: step
  y_title: external_electrons
```

```dragowing-figure
kind: series
args:
  x[20]: 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20
  y[20]: 2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2
  name: impermeable
  title: E34 / impermeable
  x_title: step
  y_title: external_electrons
```

```dragowing-figure
kind: series
args:
  x[20]: 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20
  y[20]: 4,8,12,16,20,24,28,32,36,40,44,48,52,56,60,64,68,72,76,80
  name: porous
  title: E34 / porous
  x_title: step
  y_title: external_electrons
```

### 負極槽の電荷

```dragowing-figure
kind: series
args:
  x[20]: 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20
  y[20]: 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
  name: none
  title: E34 / none
  x_title: step
  y_title: anode_charge
```

```dragowing-figure
kind: series
args:
  x[20]: 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20
  y[20]: 2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2
  name: impermeable
  title: E34 / impermeable
  x_title: step
  y_title: anode_charge
```

```dragowing-figure
kind: series
args:
  x[20]: 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20
  y[20]: 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
  name: porous
  title: E34 / porous
  x_title: step
  y_title: anode_charge
```

正極槽の電荷は全観測点で負極槽と逆符号。同一の計算履歴から、各ステップの電子数、両槽の電荷、Zn・Cu・硫酸イオンの保存も照合する。

| 仕切り | 最終累積電子（パケット） | 最終負極槽電荷（素電荷パケット） | 最終正極槽電荷（素電荷パケット） |
| --- | ---: | ---: | ---: |
| なし (`none`) | 0 | 0 | 0 |
| 不透過 (`impermeable`) | 2 | +2 | -2 |
| 多孔質 (`porous`) | 80 | 0 | 0 |

全60観測点で Zn 140、Cu 60、硫酸イオン 80 パケットが保存される。不透過壁では第1ステップの2パケットで外部電子の移動が止まり、多孔質では第20ステップまで各4パケット移動する。仕切りなしでも局所反応は生じるため、外部電子数が0であることは反応がないことを意味しない。

同じ計算と図の系列を作り直すコマンド（`records.jsonl` は一時出力）：

```sh
python -S FluidFullSpeedSimulation/ffss.py run E34 --jsonl records.jsonl
python -S DRAgoWing/dragowing.py --ffss records.jsonl --id E34 --x step --y external_electrons --markdown --to toon
python -S DRAgoWing/dragowing.py --ffss records.jsonl --id E34 --x step --y anode_charge --markdown --to toon
```

## ネルンストの式

```toon
E = E^"∘" - (R T)/(2 F) ln "[Zn²⁺]"/"[Cu²⁺]"
```

| 区分 | 計算する内容 |
| --- | --- |
| 式による解析 | Nernst 起電力・Faraday 物質量・仕切り状態の判定 |
| 整数での保存計算 | 2 槽間の Zn / Cu / SO₄²⁻ 整数パケット保存 |

```toon
blocks[1]:
  - type: pager
    prev: 💧 同じ高さの流線と静圧
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/bernoulli-streamline.md"
    next: 🧪 温度変化と一次反応の速度
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/arrhenius-ramp.md"
```
