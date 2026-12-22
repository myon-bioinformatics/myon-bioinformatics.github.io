# 🔋 ダニエル電池の素焼き板（SSIS・FFSS・Markdown＋TOON）

2 つの電解液（$\text{ZnSO}_4$ 水溶液・$\text{CuSO}_4$ 水溶液）を仕切る **素焼き板** の役割を、SSIS（解析基準）・FFSS（整数イオン保存）と対応づけて整理したノートです。

## 3 つの仕切り状態の比較

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "仕切りごとの挙動（SSIS / FFSS）",
    "sections": [{
      "heading": "外部導線への電流とイオン移動",
      "items": [
        {"label": "仕切りなし", "state": "todo", "note": "Cu2+ が Zn 板に直接触れて電子を奪うため、外部に電流を取り出せない。"},
        {"label": "イオンを通さない壁", "state": "doing", "note": "混合は防ぐが、左が正・右が負に帯電してすぐ電流が止まる。"},
        {"label": "素焼き板（多孔質）", "state": "done", "note": "Cu2+ の大量混合を抑えつつ SO4^2- / Zn2+ を通して電荷を中和し、電流が続く。"}
      ]
    }]
  }
}
```

## イオンと電子の流れ

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["zn", "anode", "porous", "cathode", "cu"],
    "edges": [["zn", "cu"], ["zn", "anode"], ["cathode", "porous"], ["porous", "anode"], ["cathode", "cu"]],
    "positions": {"zn": [0, 2], "anode": [1, 0], "porous": [2, 0], "cathode": [3, 0], "cu": [4, 2]},
    "node_labels": {
      "zn": "Zn 負極",
      "anode": "ZnSO4 液",
      "porous": "素焼き板",
      "cathode": "CuSO4 液",
      "cu": "Cu 正極"
    },
    "edge_labels": ["e- (外部導線)", "Zn2+ 溶出", "SO4^2- 移動", "電荷中和", "Cu 析出"],
    "directed": true,
    "margin": {"l": 80, "r": 80, "t": 72, "b": 64},
    "title": "ダニエル電池の電子・イオン経路"
  }
}
```

## E34 の計算履歴（3 条件 × 20 観測点）

FFSS の既定条件（Zn 金属 100、Cu 金属 20、Zn イオン 40、Cu イオン 40 パケット）による離散モデルの計算結果。元の FFSS E34 は [#114 統合版](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/tree/36ff84cdccf934c2b9f26d425bbac4d8ce038a06)、系列の変換は [DRAgoWing #180](https://github.com/myon-bioinformatics/DRAgoWing/pull/180) の `ffss_series_markdown()` の形式。CI では実際の CLI の JSONL から全系列を再生成して原稿と照合する。

横軸 `step` は 1～20 の無次元ステップ（0 は観測点ではない）。`external_electrons` は累積外部電子パケット数、`anode_charge` は素電荷パケットを単位とする符号付き電荷。物理時間（秒）、電流（A）、電荷（C）を表すものではない。各図の縦軸範囲は独立しているため、条件間の量は目盛りと表で比較する。

### 外部電子パケットの累積数

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [
      1,
      2,
      3,
      4,
      5,
      6,
      7,
      8,
      9,
      10,
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20
    ],
    "y": [
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0
    ],
    "name": "none",
    "title": "E34 / none",
    "x_title": "step",
    "y_title": "external_electrons"
  }
}
```

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [
      1,
      2,
      3,
      4,
      5,
      6,
      7,
      8,
      9,
      10,
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20
    ],
    "y": [
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2
    ],
    "name": "impermeable",
    "title": "E34 / impermeable",
    "x_title": "step",
    "y_title": "external_electrons"
  }
}
```

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [
      1,
      2,
      3,
      4,
      5,
      6,
      7,
      8,
      9,
      10,
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20
    ],
    "y": [
      4,
      8,
      12,
      16,
      20,
      24,
      28,
      32,
      36,
      40,
      44,
      48,
      52,
      56,
      60,
      64,
      68,
      72,
      76,
      80
    ],
    "name": "porous",
    "title": "E34 / porous",
    "x_title": "step",
    "y_title": "external_electrons"
  }
}
```

### 負極槽の電荷

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [
      1,
      2,
      3,
      4,
      5,
      6,
      7,
      8,
      9,
      10,
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20
    ],
    "y": [
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0
    ],
    "name": "none",
    "title": "E34 / none",
    "x_title": "step",
    "y_title": "anode_charge"
  }
}
```

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [
      1,
      2,
      3,
      4,
      5,
      6,
      7,
      8,
      9,
      10,
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20
    ],
    "y": [
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2,
      2
    ],
    "name": "impermeable",
    "title": "E34 / impermeable",
    "x_title": "step",
    "y_title": "anode_charge"
  }
}
```

```dragowing-figure
{
  "kind": "series",
  "args": {
    "x": [
      1,
      2,
      3,
      4,
      5,
      6,
      7,
      8,
      9,
      10,
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20
    ],
    "y": [
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0,
      0
    ],
    "name": "porous",
    "title": "E34 / porous",
    "x_title": "step",
    "y_title": "anode_charge"
  }
}
```

正極槽の電荷は全観測点で負極槽と逆符号。同一の計算履歴から、各ステップの電子数、両槽の電荷、Zn・Cu・硫酸イオンの保存も照合する。

| 仕切り | 最終累積電子パケット | 最終負極槽電荷 | 最終正極槽電荷 |
| --- | ---: | ---: | ---: |
| なし (`none`) | 0 | 0 | 0 |
| 不透過 (`impermeable`) | 2 | +2 | -2 |
| 多孔質 (`porous`) | 80 | 0 | 0 |

全60観測点で Zn 140、Cu 60、硫酸イオン 80 パケットが保存される。不透過壁では第1ステップの2パケットで外部電子の移動が止まり、多孔質では第20ステップまで各4パケット移動する。仕切りなしでも局所反応は生じるため、外部電子数が0であることは反応がないことを意味しない。

再生成（両リポジトリの既存 CLI、`records.jsonl` は一時出力）：

```sh
python -S FluidFullSpeedSimulation/ffss.py run E34 --jsonl records.jsonl
python -S DRAgoWing/dragowing.py --ffss records.jsonl --id E34 --x step --y external_electrons --markdown
python -S DRAgoWing/dragowing.py --ffss records.jsonl --id E34 --x step --y anode_charge --markdown
```

## ネルンストの式（SSIS `daniell_cell_reference`）

```toon
math:
  row[7]:
    - E
    - op: =
    - sup[2]:
        - E
        - op: ∘
    - op: −
    - frac[2]:
        - row[2]: R,T
        - row[2]: 2,F
    - ln
    - frac[2]:
        - row[3]:
            - op: "["
            - sup[2]:
                - text: Zn
                - row[2]:
                    - 2
                    - op: +
            - op: "]"
        - row[3]:
            - op: "["
            - sup[2]:
                - text: Cu
                - row[2]:
                    - 2
                    - op: +
            - op: "]"
```

| 区分 | 担当リポジトリ | 役割 |
| --- | --- | --- |
| 解析基準 | `SciSeqInfSuites` | Nernst 起電力・Faraday 物質量・仕切り状態の判定 |
| 整数保存 | `FluidFullSpeedSimulation` | 2 槽間の $\text{Zn}/\text{Cu}/\text{SO}_4^{2-}$ 整数パケット保存 |
| 図・文書 | `DRAgoWing` / `markdown` | 関係図とMarkdown＋TOON 表現 |
