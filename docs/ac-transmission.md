# ⚡ 交流送電と変圧器（100V のまま送ると熱で逃げる）

同じ電力 $P$ を送るとき、電圧 $V$ を上げて電流 $I = P / V$ を小さくすると送電線のジュール熱 $I^2 R$ を激減させられる仕組みを、SSIS・FFSS・リッチ Markdown で最小限に整理したノートです。

## なぜ昇圧と交流が選ばれるのか

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "100V 直送から高圧交流送電まで",
    "sections": [{
      "heading": "弱点を潰す 3 段階",
      "items": [
        {"label": "1. 100V のまま送電", "state": "todo", "note": "電流 I = P / 100V が大きく、P_loss = I^2 R で熱として逃げる。"},
        {"label": "2. 電圧を k 倍へ昇圧", "state": "doing", "note": "同じ電力でも電流が 1/k、送電損失が 1/k^2 に減る。"},
        {"label": "3. 変圧器で 100V へ降圧", "state": "done", "note": "交流の電磁誘導（N2/N1）により家庭側で安全な 100V に戻せる。"}
      ]
    }]
  }
}
```

## 送電経路（DRAgoWing）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["gen", "stepup", "line", "stepdown", "home"],
    "edges": [["gen", "stepup"], ["stepup", "line"], ["line", "stepdown"], ["stepdown", "home"]],
    "positions": {"gen": [0, 0], "stepup": [1.5, 0], "line": [3, 0], "stepdown": [4.5, 0], "home": [6, 0]},
    "node_labels": {
      "gen": "発電所",
      "stepup": "昇圧変圧器",
      "line": "高圧送電線",
      "stepdown": "降圧変圧器",
      "home": "家庭 (100V)"
    },
    "edge_labels": ["100V〜", "k倍昇圧", "I = P/(kV)", "100V降圧"],
    "directed": true,
    "margin": {"l": 72, "r": 72, "t": 64, "b": 64},
    "title": "交流送電と変圧器の流れ"
  }
}
```

## ジュール熱と変圧器の式（SSIS `ac_transmission_reference`）

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>P</mi><mtext>loss</mtext></msub><mo>=</mo><msup><mrow><mo>(</mo><mfrac><mi>P</mi><mi>V</mi></mfrac><mo>)</mo></mrow><mn>2</mn></msup><mi>R</mi><mo>;</mo><mfrac><msub><mi>V</mi><mn>2</mn></msub><msub><mi>V</mi><mn>1</mn></msub></mfrac><mo>=</mo><mfrac><msub><mi>N</mi><mn>2</mn></msub><msub><mi>N</mi><mn>1</mn></msub></mfrac></mrow></math>
```

| 送電電圧 (P=1000W, R=2Ω) | 電流 I | 送電損失 I²R | 届く電力 |
| --- | --- | --- | --- |
| 100 V（1倍） | 10 A | 200 W | 800 W |
| 1000 V（10倍） | 1 A | 2 W | 998 W |
