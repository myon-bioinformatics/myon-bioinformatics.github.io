# 🔋 ダニエル電池の素焼き板（SSIS・FFSS・リッチMarkdown）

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

## ネルンストの式（SSIS `daniell_cell_reference`）

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><mi>E</mi><mo>=</mo><msup><mi>E</mi><mo>∘</mo></msup><mo>−</mo><mfrac><mrow><mi>R</mi><mi>T</mi></mrow><mrow><mn>2</mn><mi>F</mi></mrow></mfrac><mi>ln</mi><mfrac><mrow><mo>[</mo><msup><mtext>Zn</mtext><mrow><mn>2</mn><mo>+</mo></mrow></msup><mo>]</mo></mrow><mrow><mo>[</mo><msup><mtext>Cu</mtext><mrow><mn>2</mn><mo>+</mo></mrow></msup><mo>]</mo></mrow></mfrac></mrow></math>
```

| 区分 | 担当リポジトリ | 役割 |
| --- | --- | --- |
| 解析基準 | `SciSeqInfSuites` | Nernst 起電力・Faraday 物質量・仕切り状態の判定 |
| 整数保存 | `FluidFullSpeedSimulation` | 2 槽間の $\text{Zn}/\text{Cu}/\text{SO}_4^{2-}$ 整数パケット保存 |
| 図・文書 | `DRAgoWing` / `markdown` | 関係図とリッチ Markdown 表現 |
