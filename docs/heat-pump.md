# ❄️ エアコンのヒートポンプ（冷媒の循環と熱移動）

エアコンは冷たい空気を新しく作るのではなく、冷媒を 4 段階で循環させて **室内の熱を外へ運ぶ** 仕組みです（FFSS [`fluidlib/heat_pump.py`](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/122)）。

## 冷媒循環の 4 段階

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "ヒートポンプ 4 工程",
    "sections": [{
      "heading": "室内機 ⇄ 室外機",
      "items": [
        {"label": "1. 室内機（蒸発器 5°C）", "state": "done", "note": "冷たい液が気化するとき部屋の熱 Q_L を奪う（結露水はドレンへ）。"},
        {"label": "2. 圧縮機（仕事 W → 65°C）", "state": "doing", "note": "気体を圧縮して外気より熱い高温高圧ガスにする。"},
        {"label": "3. 室外機（凝縮器 40°C）", "state": "done", "note": "外気(35°C)へ熱 Q_H = Q_L + W を放出して液体に戻る。"},
        {"label": "4. 膨張弁（減圧 → 5°C）", "state": "done", "note": "細い穴を通して圧力を下げ、再び 5°C の液へ戻す。"}
      ]
    }]
  }
}
```

## 循環フロー（DRAgoWing）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["evap", "comp", "cond", "valve"],
    "edges": [["evap", "comp"], ["comp", "cond"], ["cond", "valve"], ["valve", "evap"]],
    "positions": {"evap": [0, 1], "comp": [2, 2], "cond": [4, 1], "valve": [2, 0]},
    "node_labels": {
      "evap": "蒸発器 (5°C)",
      "comp": "圧縮機 (65°C)",
      "cond": "凝縮器 (40°C)",
      "valve": "膨張弁 (5°C)"
    },
    "edge_labels": ["低温ガス", "高温高圧ガス", "高圧液", "低温液"],
    "directed": true,
    "margin": {"l": 72, "r": 72, "t": 64, "b": 64},
    "title": "冷媒ヒートポンプの閉鎖循環"
  }
}
```

## 熱収支と成績係数（COP）

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>Q</mi><mi>H</mi></msub><mo>=</mo><msub><mi>Q</mi><mi>L</mi></msub><mo>+</mo><mi>W</mi><mo>;</mo><mtext>COP</mtext><mo>=</mo><mfrac><msub><mi>Q</mi><mi>L</mi></msub><mi>W</mi></mfrac></mrow></math>
```
